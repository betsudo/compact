#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Same-run compiler/runtime or unchanged compiler-shell inputs, never verdicts."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import tempfile
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]
STORE = re.compile(r'/nix/store/[a-z0-9]{32}-[^/\s]+')
SHELL_TRANSFER_LIMIT = 10_000_000_000
FORWARDER = 'tools/compact-rust-backend/tests/current-emission-native/compiler/compactc'
IMPORT_RECEIPT = 'tools/compact-rust-backend/tests/current-emission-native/import.json'
NATIVE_STORE = re.compile(r'/nix/store/[a-z0-9]{32}-[A-Za-z0-9+._?=-]+')
B4_SHA = 'b4fe21fade2818ea77798033e206a6d03ca5e631'
B4_FLAKE_SHA256 = '00b12a21e720baa6b00af19669e40583b6bbe9f22f000fd38eb87c581a870569'
B4_LOCK_SHA256 = 'f7292ed54052c73f19c5aec4da2772582ca5d9d70dc134fb3d8d94822b8cef66'


def material(args):
    value = getattr(args, 'material', 'compiler')
    require(value in ('compiler', 'compiler-shell', 'compiler-b4'), 'unsupported material')
    return value


def installable(args):
    if material(args) == 'compiler-b4':
        require(args.system == 'x86_64-linux' and sys.platform == 'linux', 'B4 material requires native x86_64 Linux')
        return 'git+' + (ROOT/'.compiler-source-b4').as_uri() + '?rev=' + B4_SHA + '&shallow=1#compactc'
    return '.#compactc' if material(args) == 'compiler' else f'.#devShells.{args.system}.compiler'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(argv, **kwargs):
    if 'stdout' not in kwargs and not kwargs.get('capture_output'):
        kwargs['stdout'] = sys.stderr
    return subprocess.run(argv, cwd=ROOT, check=True, **kwargs)


def text(argv):
    # Keep machine-readable stdout separate while streaming build diagnostics.
    # Capturing stderr here hid the actual Nix error behind CalledProcessError.
    return run(argv, stdout=subprocess.PIPE, text=True).stdout.strip()


def sha(path):
    require(path.is_file() and not path.is_symlink(), 'expected regular artifact: ' + str(path))
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def producer_attempt(current, produced):
    require(isinstance(produced, str) and produced.isdigit() and current.isdigit()
            and 1 <= int(produced) <= int(current), 'invalid producer attempt')
    return produced


def legacy_source_identity():
    """Fixed second checkout: issuer controls never execute from the B4 tree."""
    root = ROOT/'.compiler-source-b4'
    require(root.is_dir() and not root.is_symlink(), 'fixed B4 checkout required')
    require(Path(text(['git', '-C', str(root), 'rev-parse', '--show-toplevel'])) == root,
            'B4 checkout must be its own Git root')
    require(text(['git', '-C', str(root), 'rev-parse', 'HEAD']) == B4_SHA, 'B4 checkout SHA mismatch')
    require(not text(['git', '-C', str(root), 'status', '--porcelain', '--untracked-files=no']),
            'tracked B4 source mutation')
    require(sha(root/'flake.nix') == B4_FLAKE_SHA256 and sha(root/'flake.lock') == B4_LOCK_SHA256,
            'B4 flake/lock mismatch')
    return dict(source_sha=B4_SHA, flake_sha256=B4_FLAKE_SHA256, lock_sha256=B4_LOCK_SHA256)


def artifact_name(args, attempt):
    name = f'{material(args)}-{args.run_id}-{attempt}-{args.system}-{args.source_sha}'
    return name + '-' + B4_SHA if material(args) == 'compiler-b4' else name


def identity(args):
    require(re.fullmatch('[0-9a-f]{40}', args.source_sha), 'invalid source SHA')
    require(args.system in ('x86_64-linux', 'aarch64-darwin'), 'unsupported system')
    require(args.run_id.isdigit() and args.run_attempt.isdigit(), 'invalid run identity')
    require(text(['git', 'rev-parse', 'HEAD']) == args.source_sha, 'checkout SHA mismatch')
    require(not text(['git', 'status', '--porcelain', '--untracked-files=no']), 'tracked source mutation')
    require(text(['nix', 'eval', '--impure', '--raw', '--expr', 'builtins.currentSystem']) == args.system,
            'platform mismatch')
    actual_attempt = producer_attempt(args.run_attempt, getattr(args, 'producer_attempt', None) or args.run_attempt)
    result = dict(source_sha=args.source_sha, system=args.system, run_id=args.run_id,
                run_attempt=actual_attempt, flake_sha256=sha(ROOT/'flake.nix'),
                lock_sha256=sha(ROOT/'flake.lock'))
    if material(args) == 'compiler-b4':
        require(args.system == 'x86_64-linux' and sys.platform == 'linux', 'B4 material requires native x86_64 Linux')
        result = dict(material='compiler-b4', issuer=dict(source_sha=args.source_sha,
            flake_sha256=result['flake_sha256'], lock_sha256=result['lock_sha256']),
            compiler=legacy_source_identity(), system=args.system, run_id=args.run_id, run_attempt=actual_attempt)
    elif material(args) != 'compiler':
        result['material'] = material(args)
    return result


def info(paths):
    rows = json.loads(text(['nix', 'path-info', '--json', *paths]))
    require(isinstance(rows, dict) and set(rows) == set(paths), 'unexpected Nix path-info roster')
    return {p: rows[p]['narHash'] for p in sorted(rows)}


def canonical_sri(value):
    if not isinstance(value, str) or not value.startswith('sha256-'):
        return False
    try:
        raw = base64.b64decode(value[7:], validate=True)
        return len(raw) == 32 and base64.b64encode(raw).decode() == value[7:]
    except ValueError:
        return False


def validate_receipt(value, expected, archive):
    require(set(value) == {'schema', 'identity', 'derivation', 'output', 'closure', 'archive_sha256'},
            'unknown/missing receipt fields')
    schema = 2 if expected.get('material') == 'compiler-b4' else 1
    require(value['schema'] == schema and value['identity'] == expected, 'handoff identity mismatch')
    require(STORE.fullmatch(value['derivation']) and value['derivation'].endswith('.drv'), 'invalid derivation')
    require(STORE.fullmatch(value['output']), 'invalid output')
    closure = value['closure']
    require(isinstance(closure, dict) and value['output'] in closure and 0 < len(closure) <= 10000,
            'invalid closure membership')
    require(all(STORE.fullmatch(p) and canonical_sri(h) for p, h in closure.items()),
            'invalid closure identities')
    require(sha(archive) == value['archive_sha256'], 'archive digest mismatch')


def smoke(output):
    for name in ('compactc', 'compactc-scheme'):
        require(os.access(Path(output)/'bin'/name, os.X_OK), 'missing compiler sibling ' + name)
    for name in ('runtime-rs', 'runtime-rs-macros'):
        require((Path(output)/'share/compactc'/name/'Cargo.toml').is_file(), 'missing packaged runtime ' + name)
    run([output+'/bin/compactc', '--version'])
    run([output+'/bin/compactc', '--help'])
    with tempfile.TemporaryDirectory(prefix='compiler-producer-smoke-') as directory:
        run([output+'/bin/compactc', '--target', 'rust', '--skip-zk',
             str(ROOT/'examples/rust_backend/effect_plan_counter_only.compact'), directory+'/contract'])
        require((Path(directory)/'contract/contract/lib.rs').is_file(), 'fixture source absent')
        require((Path(directory)/'contract/compiler/contract-manifest.json').is_file(), 'fixture manifest absent')


def smoke_material(args, output):
    if material(args) == 'compiler':
        smoke(output)
    elif material(args) == 'compiler-b4':
        smoke_b4(output)
    # A mkShell output is a reference file, not a compiler executable. Consumer
    # tool/version checks still run independently in the original nix develop.


def smoke_b4(output):
    legacy_source_identity()
    root = ROOT/'.compiler-source-b4'
    for name in ('compactc', 'compactc-scheme'):
        require(os.access(Path(output)/'bin'/name, os.X_OK), 'missing B4 compiler sibling ' + name)
    for name in ('runtime-rs', 'runtime-rs-macros'):
        require((Path(output)/'share/compactc'/name/'Cargo.toml').is_file(), 'missing B4 packaged runtime ' + name)
    env = dict(os.environ, COMPACTC_SCHEME=output+'/bin/compactc-scheme',
               COMPACT_RUST_RUNTIME_DIR=output+'/share/compactc', COMPACT_PATH='')
    env.pop('CHEZSCHEMELIBDIRS', None)
    version = run([output+'/bin/compactc', '--version'], stdout=subprocess.PIPE, text=True, env=env).stdout.strip()
    require(version == '0.31.213', 'B4 compiler version mismatch')
    run([output+'/bin/compactc', '--help'], env=env)
    with tempfile.TemporaryDirectory(prefix='compiler-b4-smoke-') as directory:
        run([output+'/bin/compactc', '--target', 'rust', '--skip-zk',
             str(root/'examples/rust_backend/effect_plan_counter_only.compact'), directory+'/contract'], env=env)
        require((Path(directory)/'contract/contract/lib.rs').is_file(), 'B4 fixture source absent')
        require((Path(directory)/'contract/compiler/contract-manifest.json').is_file(), 'B4 fixture manifest absent')
    legacy_source_identity()


def service_artifact(args):
    """Authenticate producer material against current-run GitHub service metadata.

    The caller downloads this exact artifact ID from the same run, never searches
    older runs. The manifest's self-hash is corruption checking, not provenance.
    """
    require(re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', args.repository), 'invalid repository')
    require(args.artifact_id.isdigit(), 'invalid artifact ID')
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    require(token, 'artifact metadata requires a read-only GitHub token')
    request = urllib.request.Request(
        f'https://api.github.com/repos/{args.repository}/actions/artifacts/{args.artifact_id}',
        headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json',
                 'X-GitHub-Api-Version': '2022-11-28'})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read(1024*1024 + 1)
    require(len(raw) <= 1024*1024, 'artifact service metadata too large')
    return json.loads(raw)


def unpack_artifact(args, directory):
    value = service_artifact(args)
    actual_attempt = producer_attempt(args.run_attempt, args.producer_attempt)
    expected_name = artifact_name(args, actual_attempt)
    require(str(value['id']) == args.artifact_id and not value['expired']
            and str(value['workflow_run']['id']) == args.run_id and value['name'] == expected_name,
            'artifact is not the expected same-run platform producer')
    require(value.get('digest') == 'sha256:' + sha(args.artifact_zip), 'service artifact digest mismatch')
    # Only the two fixed material files are accepted; no path extraction API.
    with zipfile.ZipFile(args.artifact_zip) as bundle:
        require(sorted(bundle.namelist()) == ['closure.nar-export', 'manifest.json'], 'artifact ZIP roster mismatch')
        require(bundle.getinfo('manifest.json').file_size <= 4*1024*1024, 'manifest exceeds bound')
        bound = SHELL_TRANSFER_LIMIT if material(args) == 'compiler-shell' else 16*1024**3
        require(bundle.getinfo('closure.nar-export').file_size <= bound, 'closure exceeds transfer bound')
        directory.mkdir(parents=True, exist_ok=False)
        for name in ('manifest.json', 'closure.nar-export'):
            with bundle.open(name) as source, (directory/name).open('xb') as target:
                import shutil
                shutil.copyfileobj(source, target)
    return value


def ordinary_material_bytes(path):
    """Bounded no-follow file custody; no Nix alias or large-file exception."""
    path = Path(path)
    require(path.is_absolute() and str(path) == os.path.normpath(str(path)), 'canonical material path')
    parent = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parent.parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent); parent = child
        file = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
        try:
            before = os.fstat(file)
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 64*1024**2, 'ordinary material size/link')
            with os.fdopen(os.dup(file), 'rb') as stream: body = stream.read(64*1024**2+1)
            after = os.fstat(file); entry = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            stamp = lambda s: (s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
            require(stamp(before) == stamp(after) == stamp(entry) and len(body) == before.st_size, 'material changed')
            return body
        finally: os.close(file)
    finally: os.close(parent)


def native_forwarder_body(output):
    require(NATIVE_STORE.fullmatch(output), 'finite Nix package output')
    quote = shlex.quote
    return ('#!/bin/sh\nexport COMPACTC_SCHEME='+quote(output+'/bin/compactc-scheme')+
            '\nexport COMPACT_RUST_RUNTIME_DIR='+quote(output+'/share/compactc')+
            '\nexport COMPACT_PATH=\nexec '+quote(output+'/bin/compactc')+' "$@"\n').encode()


def write_new_current_material(relative, body, mode):
    """Only two fixed, new ordinary outputs; retain partial failures."""
    require((relative,mode) in ((FORWARDER,0o555),(IMPORT_RECEIPT,0o444)) and len(body) <= 4*1024**2, 'finite material output')
    require(ROOT.is_absolute() and str(ROOT) == os.path.normpath(str(ROOT)), 'canonical declared material Root')
    held=[]; file=None
    directory_identity=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode)
    file_stamp=lambda s:directory_identity(s)+(s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    def hold(parent,name):
        handle=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,**({} if parent is None else dict(dir_fd=parent)))
        try:observed=os.fstat(handle)
        except BaseException:os.close(handle);raise
        held.append((parent,name,handle,directory_identity(observed)))
        return handle
    def recheck():
        for parent,name,handle,identity in held:
            observed=os.fstat(handle)
            entry=os.stat(name,follow_symlinks=False,**({} if parent is None else dict(dir_fd=parent)))
            require(stat.S_ISDIR(entry.st_mode) and directory_identity(observed)==directory_identity(entry)==identity, 'declared Root/ancestor/parent rebound')
    try:
        parent=hold(None,'/')
        for part in ROOT.parts[1:]:
            parent=hold(parent,part)
        recheck()
        for part in Path(relative).parts[:-1]:
            recheck()
            try: os.mkdir(part, 0o755, dir_fd=parent)
            except FileExistsError: pass
            parent=hold(parent,part)
        recheck()
        file = os.open(Path(relative).name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        remaining=memoryview(body)
        while remaining:
            count=os.write(file,remaining);require(count>0,'short material write');remaining=remaining[count:]
        os.fchmod(file,mode);os.fsync(file);before=os.fstat(file)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and stat.S_IMODE(before.st_mode)==mode and before.st_size==len(body),'new material mode/link/size')
        os.lseek(file,0,os.SEEK_SET);observed=bytearray()
        while len(observed)<=len(body):
            chunk=os.read(file,min(1048576,len(body)+1-len(observed)))
            if not chunk:break
            observed.extend(chunk)
        after=os.fstat(file);entry=os.stat(Path(relative).name,dir_fd=parent,follow_symlinks=False)
        require(file_stamp(before)==file_stamp(after)==file_stamp(entry) and bytes(observed)==body,'new material fd/body/named entry rebound')
        recheck()
        return dict(path=relative,bytes=len(observed),sha256=hashlib.sha256(observed).hexdigest())
    finally:
        if file is not None:os.close(file)
        for _,_,handle,_ in reversed(held):os.close(handle)


def emit_current_emission_material(args, expected, value, service):
    """Called only AFTER authenticated same-run import/closure/source checks."""
    require(material(args) == 'compiler' and args.system == 'x86_64-linux' and sys.platform == 'linux', 'native Linux compiler import only')
    context = dict(repository=args.repository, source_sha=args.source_sha, system=args.system,
                   run_id=args.run_id, run_attempt=args.run_attempt, producer_attempt=expected['run_attempt'], artifact_id=args.artifact_id)
    package_files = []
    for relative in ('bin/compactc','bin/compactc-scheme','share/compactc/runtime-rs/Cargo.toml','share/compactc/runtime-rs-macros/Cargo.toml'):
        path = Path(value['output'])/relative; body = ordinary_material_bytes(path)
        package_files.append(dict(path=str(path), bytes=len(body), sha256=hashlib.sha256(body).hexdigest()))
    # This boundary trusts the verified imported Nix store, not copied images.
    for path in value['closure']:
        st = Path(path).lstat()
        require((stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)) and st.st_uid == 0 and not st.st_mode & 0o222, 'immutable ordinary Nix store root required')
    forwarder = write_new_current_material(FORWARDER, native_forwarder_body(value['output']), 0o555)
    command = str(ROOT/FORWARDER)
    run([command, '--version'], timeout=30)
    run([command, '--help'], timeout=30)
    with tempfile.TemporaryDirectory(prefix='current-forwarder-smoke-') as temporary:
        run([command, '--target', 'rust', '--skip-zk', str(ROOT/'examples/rust_backend/effect_plan_counter_only.compact'), temporary+'/contract'], timeout=120)
        require((Path(temporary)/'contract/contract/lib.rs').is_file() and (Path(temporary)/'contract/compiler/contract-manifest.json').is_file(), 'forwarder generation smoke absent')
    require(identity(args) == expected and ordinary_material_bytes(ROOT/FORWARDER) == native_forwarder_body(value['output']), 'source/forwarder changed during material smoke')
    for row in package_files:
        body = ordinary_material_bytes(row['path'])
        require(len(body) == row['bytes'] and hashlib.sha256(body).hexdigest() == row['sha256'], 'package entry changed during forwarder smoke')
    receipt = dict(schema='compact-compiler-import-forwarder/v1', context=context, producer=expected,
        artifact=dict(id=str(service['id']), name=service['name'], run_id=str(service['workflow_run']['id']), digest=service['digest'], zipSHA256=sha(args.artifact_zip)),
        nix=dict(output=value['output'], derivation=value['derivation'], closure=value['closure'], archiveSHA256=value['archive_sha256']),
        packageFiles=package_files, forwarder=forwarder, interpreter='/bin/sh',
        materialScope='VERIFIED_SAME_RUN_NIX_IMPORT_AND_ORDINARY_FORWARDER_SMOKE_ONLY',
        nixTrust='IMPORTED_IMMUTABLE_STORE_SERVICE_BOUNDARY_NOT_CONSUMED_IMAGE_PROOF', qualified=False)
    write_new_current_material(IMPORT_RECEIPT, (json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode(), 0o444)


def consume(args, expected, directory, derivation, expected_output):
    service = unpack_artifact(args, directory)
    archive, receipt = directory/'closure.nar-export', directory/'manifest.json'
    require(receipt.is_file() and not receipt.is_symlink() and receipt.stat().st_size <= 4*1024*1024,
            'invalid manifest file')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate manifest field')
            result[key] = value
        return result
    value = json.loads(receipt.read_text(), object_pairs_hook=unique)
    validate_receipt(value, expected, archive)
    require(value['derivation'] == derivation, 'source derivation mismatch')
    require(value['output'] == expected_output, 'source output mismatch')
    require(identity(args) == expected, 'source changed before import')
    with archive.open('rb') as stream:
        imported = text_import(stream)
    require(len(imported) == len(set(imported)) and set(imported) == set(value['closure']), 'imported closure membership mismatch')
    actual = text(['nix-store', '--query', '--requisites', value['output']]).splitlines()
    require(set(actual) == set(value['closure']), 'runtime requisite roster mismatch')
    require(info(sorted(value['closure'])) == value['closure'], 'NAR identity mismatch')
    # Local evaluation independently produced the exact source derivation;
    # closure-only export does not claim to transfer its build-time dependencies.
    require(text(['nix-store', '--query', '--deriver', value['output']]) == derivation,
            'imported declared deriver mismatch')
    smoke_material(args, value['output'])
    require(identity(args) == expected, 'source changed during consumer import')
    if getattr(args, 'emit_current_emission_material', False):
        emit_current_emission_material(args, expected, value, service)
    print(value['output'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['export', 'import'])
    for name in ('source-sha', 'system', 'run-id', 'run-attempt'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--producer-attempt')
    parser.add_argument('--repository')
    parser.add_argument('--artifact-id')
    parser.add_argument('--artifact-zip', type=Path)
    parser.add_argument('--material', choices=['compiler', 'compiler-shell', 'compiler-b4'], default='compiler')
    parser.add_argument('--emit-current-emission-material', action='store_true', help='after verified native import, create fixed ordinary forwarder and material-only receipt')
    args = parser.parse_args()
    require(not args.emit_current_emission_material or (args.mode == 'import' and material(args) == 'compiler' and args.system == 'x86_64-linux'), 'forwarder requires native compiler import')
    if args.mode == 'import':
        require(all((args.repository, args.artifact_id, args.artifact_zip, args.producer_attempt)), 'import requires same-run service artifact identity and ZIP')
    expected = identity(args)
    directory = args.directory.resolve()
    archive, receipt = directory/'closure.nar-export', directory/'manifest.json'
    target = installable(args)
    lock_flags = ['--no-write-lock-file'] if material(args) == 'compiler-b4' else []
    derivation = text(['nix', 'eval', *lock_flags, '--raw', target+'.drvPath'])
    expected_output = text(['nix', 'eval', *lock_flags, '--raw', target+'.outPath'])
    if args.mode == 'export':
        directory.mkdir(parents=True, exist_ok=False)
        output = text(['nix', 'build', *lock_flags, target, '--no-link', '--print-out-paths'])
        require(STORE.fullmatch(output) and output == expected_output, 'unexpected build output')
        smoke_material(args, output)
        paths = sorted(text(['nix-store', '--query', '--requisites', output]).splitlines())
        closure = info(paths)
        if material(args) == 'compiler-shell':
            sizes = json.loads(text(['nix', 'path-info', '--json', *paths]))
            require(set(sizes) == set(paths), 'shell size roster mismatch')
            total = sum(sizes[p]['narSize'] for p in paths)
            require(total <= SHELL_TRANSFER_LIMIT, 'shell closure exceeds decimal 10GB bound')
            print(f'Compiler shell: {len(paths)} paths, {total} NAR bytes', file=sys.stderr)
        with archive.open('xb') as stream:
            run(['nix-store', '--export', *paths], stdout=stream)
        if material(args) == 'compiler-shell':
            require(archive.stat().st_size <= SHELL_TRANSFER_LIMIT, 'shell export exceeds decimal 10GB bound')
            print(f'Compiler shell export: {archive.stat().st_size} bytes', file=sys.stderr)
        value = dict(schema=2 if material(args) == 'compiler-b4' else 1, identity=expected, derivation=derivation, output=output,
                     closure=closure, archive_sha256=sha(archive))
        receipt.write_text(json.dumps(value, sort_keys=True, indent=2)+'\n')
        require(identity(args) == expected, 'source changed during producer')
    else:
        consume(args, expected, directory, derivation, expected_output)


def text_import(stream):
    return run(['nix-store', '--import'], stdin=stream, stdout=subprocess.PIPE, text=True).stdout.splitlines()


if __name__ == '__main__':
    main()
