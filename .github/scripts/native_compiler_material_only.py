# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""One fixed native compiler handoff. No owner, corpus, epoch or proof qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parents[2]
MAX_ZIP = 1024**3
GLOBAL_SECONDS = 600


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    need(path.is_file() and not path.is_symlink(), 'ordinary input required')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def request_environment(env):
    need(env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch', 'manual material-only event required')
    source = env.get('GITHUB_SHA', '')
    need(re.fullmatch('[0-9a-f]{40}', source) and env.get('EXPECTED_SHA') == source, 'exact expected SHA required')
    need(re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', env.get('GITHUB_REPOSITORY', '')), 'repository identity required')
    for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'ARTIFACT_ID', 'COMPILER_PRODUCER_ATTEMPT'):
        need(env.get(key, '').isdigit() and int(env[key]) > 0, 'numeric same-run identity required: ' + key)
    need(int(env['COMPILER_PRODUCER_ATTEMPT']) <= int(env['GITHUB_RUN_ATTEMPT']), 'future producer attempt')
    return dict(repository=env['GITHUB_REPOSITORY'], sourceSHA=source, runID=env['GITHUB_RUN_ID'],
                runAttempt=env['GITHUB_RUN_ATTEMPT'], producerAttempt=env['COMPILER_PRODUCER_ATTEMPT'],
                artifactID=env['ARTIFACT_ID'], system='x86_64-linux')


def validate_service(value, context):
    need(str(value.get('id')) == context['artifactID'] and value.get('expired') is False, 'artifact ID/expiry')
    run = value.get('workflow_run', {})
    need(str(run.get('id')) == context['runID'] and run.get('head_sha') == context['sourceSHA'], 'same-run service source mismatch')
    name = 'compiler-{runID}-{producerAttempt}-x86_64-linux-{sourceSHA}'.format(**context)
    need(value.get('name') == name, 'fixed producer/platform/attempt artifact required')
    need(re.fullmatch('sha256:[0-9a-f]{64}', value.get('digest', '')), 'service digest required')
    need(type(value.get('size_in_bytes')) is int and 0 < value['size_in_bytes'] <= MAX_ZIP, 'bounded ZIP size required')


def inspect_zip(path):
    need(path.stat().st_size <= MAX_ZIP, 'ZIP exceeds bound')
    with zipfile.ZipFile(path) as archive:
        rows = archive.infolist()
        need(sorted(r.filename for r in rows) == ['closure.nar-export', 'manifest.json'], 'exact ZIP roster required')
        for row in rows:
            mode = row.external_attr >> 16
            need(not row.is_dir() and not stat.S_ISLNK(mode) and not row.flag_bits & 1, 'ordinary unencrypted ZIP members required')
            need(row.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), 'unsupported ZIP compression')
            limit = 4*1024**2 if row.filename == 'manifest.json' else 16*1024**3
            need(0 < row.file_size <= limit, 'decoded member exceeds existing import bound')
        # compiler_closure.unpack_artifact reauthenticates service metadata/digest,
        # streams both members without extract(), and verifies CRC on complete reads.
        return [dict(path=r.filename, bytes=r.file_size, compressedBytes=r.compress_size, crc32=r.CRC)
                for r in rows]


def source_snapshot():
    run = lambda *a: subprocess.check_output(a, cwd=ROOT, timeout=15).decode().strip()
    recipe = json.loads((ROOT/'.github/scheme-ci/current.json').read_bytes())
    need(recipe['schema'] == 'scheme-fixed-owner-recipe/v1' and recipe['owner'] == 'current', 'current recipe required')
    rows = []
    for row in recipe['source69']:
        p = ROOT/row['path']; st = p.lstat()
        need(stat.S_ISREG(st.st_mode) and not p.is_symlink(), 'ordinary physical69 source required')
        actual = dict(path=row['path'], bytes=st.st_size, sha256=sha(p), mode=row['mode'])
        need(actual == row and st.st_mode & 0o111 == row['mode'] & 0o111, 'physical69 recipe pin mismatch')
        rows.append(actual)
    need(len(rows) == 69 and len({r['path'] for r in rows}) == 69, 'exact physical69 roster')
    return dict(sourceSHA=run('git', 'rev-parse', 'HEAD'), sourceTree=run('git', 'rev-parse', 'HEAD^{tree}'),
                trackedStatus=run('git', 'status', '--porcelain', '--untracked-files=no'),
                flakeSHA256=sha(ROOT/'flake.nix'), lockSHA256=sha(ROOT/'flake.lock'),
                recipeSHA256=sha(ROOT/'.github/scheme-ci/current.json'), physicalSource69=rows,
                physicalSource69RowsSHA256=hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
                source69Issued=False)


def seal_result(output, result, start, clock=time.monotonic):
    """Receipt-only seam: never leave PASS if final hashing/custody fails."""
    need(result['qualified'] is False and result['source69Issued'] is False, 'material receipt must stay unqualified')
    requested, prior_error = result['status'], result.get('error')
    result['status'], result['error'] = 'FAILED', prior_error or 'receipt sealing incomplete'
    def write_result():
        (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    write_result()
    known = {}
    try:
        raw = {}
        for key, name in [('serviceMetadata', 'service-artifact.stdout'), ('artifactZIP', 'artifact-zip.stdout')]:
            p = output/name
            raw[key] = (dict(path=name, bytes=p.stat().st_size, sha256=sha(p)) if p.exists() else dict(path=name, absent=True))
        result['rawMaterial'] = raw
        for p in sorted(output.iterdir()):
            if p.is_file() and p.name not in ('SHA256SUMS', 'result.json'):
                known[p.name] = sha(p)
        need(clock()-start < GLOBAL_SECONDS, 'global import deadline after final receipt hashing')
        result['status'], result['error'] = requested, prior_error
        write_result(); known['result.json'] = sha(output/'result.json')
        (output/'SHA256SUMS').write_text(''.join(f'{digest}  {name}\n' for name,digest in sorted(known.items())))
        need(clock()-start < GLOBAL_SECONDS, 'global import deadline after final receipt hashing')
    except BaseException as ex:
        result['status'], result['error'] = 'FAILED', repr(ex)
        result['seconds'] = clock()-start
        write_result()
        # Failure bodies remain untouched; retain even a partial hash census without
        # retrying the failed read or laundering incomplete custody as PASS.
        known['result.json'] = hashlib.sha256((output/'result.json').read_bytes()).hexdigest()
        (output/'SHA256SUMS').write_text(''.join(f'{digest}  {name}\n' for name,digest in sorted(known.items())))
    return result['status']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    need(__debug__, 'assertions must remain enabled')
    context = request_environment(os.environ)
    need(platform.system() == 'Linux' and platform.machine() == 'x86_64' and
         os.environ.get('RUNNER_OS') == 'Linux' and os.environ.get('RUNNER_ARCH') == 'X64', 'native Linux X64 only')
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=False)
    start = time.monotonic(); outcome = 'FAILED'; error = None
    steps = []; before = None; service = None; ziprows = None; receipt = None

    def capture(label, argv, seconds, bound=64*1024**2):
        left = GLOBAL_SECONDS - (time.monotonic()-start)
        need(left > 0, 'global import deadline')
        limit = min(seconds, left)
        out = output/(label+'.stdout'); err = output/(label+'.stderr')
        began = time.monotonic(); child = None; reason = None
        try:
            with out.open('xb') as stdout, err.open('xb') as stderr:
                child = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
                while child.poll() is None:
                    if time.monotonic()-began >= limit:
                        reason = 'deadline'; break
                    if out.stat().st_size > bound or err.stat().st_size > 64*1024**2:
                        reason = 'output bound'; break
                    time.sleep(0.05)
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGTERM)
                    try: child.wait(timeout=5)
                    except subprocess.TimeoutExpired: os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=5)
                code = child.wait(timeout=5)
        finally:
            if child is not None:
                try: os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                child.wait(timeout=5)
        elapsed = time.monotonic()-began
        steps.append(dict(label=label, argv=argv, exit=code, seconds=elapsed, reason=reason,
                          stdoutSHA256=sha(out), stderrSHA256=sha(err)))
        need(reason is None and code == 0 and elapsed < limit and
             out.stat().st_size <= bound and err.stat().st_size <= 64*1024**2, 'bounded command failed: ' + label)
        return out

    try:
        before = source_snapshot()
        need(before['sourceSHA'] == context['sourceSHA'] and not before['trackedStatus'], 'clean exact source required')
        (output/'source-before.json').write_text(json.dumps(before, indent=2)+'\n')
        for label, command in [('nix-version', ['nix', '--version']), ('python-version', ['python3', '--version']),
                               ('native-uname', ['uname', '-a'])]:
            capture(label, command, 15, 1024**2)
        api = 'repos/{repository}/actions/artifacts/{artifactID}'.format(**context)
        raw = capture('service-artifact', ['gh', 'api', api], 30, 1024**2)
        service = json.loads(raw.read_bytes()); validate_service(service, context)
        artifact_zip = capture('artifact-zip', ['gh', 'api', api+'/zip'], 180, MAX_ZIP)
        need(artifact_zip.stat().st_size == service['size_in_bytes'] and
             'sha256:'+sha(artifact_zip) == service['digest'], 'service ZIP size/digest mismatch')
        ziprows = inspect_zip(artifact_zip)
        # Keep the already-authenticated raw ZIP, not a second NAR upload.
        imported = output.parent/(output.name+'-nix-import')
        capture('authenticated-import', ['python3', '-B', '.github/scripts/compiler_closure.py', 'import',
            '--material', 'compiler', '--emit-current-emission-material', '--source-sha', context['sourceSHA'],
            '--system', 'x86_64-linux', '--run-id', context['runID'], '--run-attempt', context['runAttempt'],
            '--producer-attempt', context['producerAttempt'], '--repository', context['repository'],
            '--artifact-id', context['artifactID'], '--artifact-zip', str(artifact_zip), '--directory', str(imported)], 480)
        forwarder = ROOT/'tools/compact-rust-backend/tests/current-emission-native/compiler/compactc'
        import_receipt = ROOT/'tools/compact-rust-backend/tests/current-emission-native/import.json'
        receipt = json.loads(import_receipt.read_bytes())
        need(receipt['schema'] == 'compact-compiler-import-forwarder/v1' and receipt['qualified'] is False,
             'ordinary material-only receipt required')
        need(receipt['context'] == dict(repository=context['repository'], source_sha=context['sourceSHA'],
             system='x86_64-linux', run_id=context['runID'], run_attempt=context['runAttempt'],
             producer_attempt=context['producerAttempt'], artifact_id=context['artifactID']), 'forwarder context mismatch')
        for p, name in [(import_receipt, 'forwarder-import.json'), (forwarder, 'compactc-forwarder'),
                        (imported/'manifest.json', 'producer-manifest.json')]:
            need(p.is_file() and not p.is_symlink(), 'ordinary retained material required'); shutil.copyfile(p, output/name)
        after = source_snapshot(); (output/'source-after.json').write_text(json.dumps(after, indent=2)+'\n')
        need(before == after, 'source changed during material import')
        need(time.monotonic()-start < GLOBAL_SECONDS, 'global import deadline after custody')
        outcome = 'NATIVE_COMPILER_MATERIAL_IMPORTED_NOT_QUALIFIED'
    except BaseException as ex:
        error = repr(ex); (output/'failure-traceback.txt').write_text(traceback.format_exc())
    # Keep raw ZIP/service/manifest/stdio/forwarder receipts even on failure. Imported
    # NAR bodies remain same-run producer material; this is not a full owner lane.
    result = dict(schema='native-compiler-material-only/v1', status=outcome, error=error,
                  context=context, steps=steps, zipMembers=ziprows, qualified=False, source69Issued=False,
                  seconds=time.monotonic()-start,
                  scope='Same-run native current compiler import and ordinary forwarder smoke only; no corpus or legacy owner, default current52/current75 admission, keys/proofs/application, full CI or merge qualification.')
    outcome = seal_result(output, result, start)
    if outcome == 'FAILED':
        raise SystemExit(1)

if __name__ == '__main__':
    main()
