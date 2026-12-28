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

"""Proof-only signed authority, one-use GO and supervised Map proof launcher.

No authority or GO is bundled here. The old PR831 checker and the non-proof
runtime120 SDK authority never select this route.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import select
import shutil
import stat
import subprocess
import sys

# -B prevents bytecode writes, but permits reads from an existing __pycache__.
# Reject an unisolated CLI before importing any local proof module.
if __name__ == '__main__' and sys.pycache_prefix != '/dev/null':
    raise SystemExit('Map proof gate requires pycache_prefix=/dev/null')

import threading
import time

import current_readable_raw_v3_selector as signatures
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_execution_gate as primitives
import current_readable_sdk_runtime120_map_proof_preflight as preflight

COMMAND = preflight.BUILD_ADMISSION_COMMAND
AUTHORITY_SCHEMA = preflight.AUTHORITY_SCHEMA
GO_SCHEMA = preflight.GO_SCHEMA
GRANT = preflight.GRANT
ENV = ('RUNTIME120_MAP_PROOF_AUTHORITY', 'RUNTIME120_MAP_PROOF_PREFLIGHT',
       'RUNTIME120_MAP_PROOF_GO', 'RUNTIME120_MAP_PROOF_CLAIM',
       'RUNTIME120_MAP_PROOF_CAP_FD')
ROOT = candidate.ROOT
CODE = 'tools/compact-rust-backend/current_readable_sdk_runtime120_map_proof_gate.py'
PLATFORM = 'Darwin/arm64'
CLAIM_SCHEMA = 'compact-runtime120-map-size-proof-claim/v1'
CHILD_SCHEMA = 'compact-runtime120-map-size-proof-child/v1'
BUILD_SCHEMA = 'compact-runtime120-map-size-build-admission/v1'
RUNNER_SCHEMA = 'compact-runtime120-map-size-runner-admission/v1'
RESULT_SCHEMA = 'compact-runtime120-map-size-proof-launch-result/v1'
AUTHORITY_EXCLUDED = ['SOURCE430', 'PUBLIC_ENTRYPOINT',
                      'TWO_CONTRACT_FINALIZATION', 'NATIVE_LINUX_INTEGRATION',
                      'READABLE16_COHORT_COMPLETE']


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def external(path, *, max_bytes=65536):
    return primitives.external(path, max_bytes=max_bytes)


def decode(body):
    return primitives.decode(body)


def checked_receipt(path, *, before_execution):
    """Recheck immutable receipt pins even after the proof output is created."""
    body, pin = external(path, max_bytes=1_000_000)
    value = decode(body)
    need(type(value) is dict and value.get('schema') == preflight.SCHEMA
         and value.get('status') == preflight.STATUS
         and value.get('case') == preflight.CASE
         and value.get('owner') == preflight.OWNER
         and value.get('profile') == preflight.PROFILE
         and value.get('proofEpoch') == preflight.PROOF_EPOCH
         and value.get('grantSchemaPlanned') == AUTHORITY_SCHEMA
         and value.get('goSchemaPlanned') == GO_SCHEMA
         and value.get('grantPlanned') == GRANT
         and value.get('buildAdmissionCommandPlanned') == COMMAND
         and value.get('platform') == PLATFORM
         and all(value.get(key) is False for key in (
             'proofGrantIssued', 'goIssued', 'runnerBuilt', 'proofExecuted',
             'fundedApplicationQualified')),
         'exact unarmed Map proof preflight required')
    need(value['source'] == preflight.source_state()
         and value['bindings'] == preflight._source_paths()
         and value['mapOwnerPins'] == preflight._owner_pins()
         and value['sourceCounts'] == {
             'runtimeInputPaths': 838, 'runtimeSources': 120,
             'originalGoldens': 108,
             'runtimeInputAggregateSHA256': preflight.PROOF_EPOCH,
             'goldenAggregateSHA256': candidate.GOLDEN_AGGREGATE},
         'proof preflight source, 838 runtime or 108 golden pins differ')
    plan = value['plan']
    need(value['notQualifiedFor'] == preflight.EXCLUDED
         and set(plan) == {'argv', 'output', 'cargoTarget', 'maxSeconds',
                           'minimumFreeBytes', 'environment', 'expectedCalls',
                           'expectedGeometry'}
         and plan['expectedCalls'] == [{'key': 1}, {'key': 2}]
         and plan['expectedGeometry'] == {'k': 7, 'rows': 119}
         and plan['maxSeconds'] == preflight.MAX_SECONDS
         and plan['minimumFreeBytes'] == preflight.MIN_FREE_BYTES
         and plan['environment']['MIDNIGHT_PP'] == value['parameters']['directory']
         and plan['environment']['CARGO_TARGET_DIR'] == plan['cargoTarget']
         and plan['environment']['RUSTUP_TOOLCHAIN'] == '1.99.0'
         and plan['environment']['MIDNIGHT_PROOF_SERVER'] == 'ABSENT'
         and plan['environment']['LD_LIBRARY_PATH'] == 'ABSENT',
         'fixed two-call Map proof plan differs')
    for role in ('output', 'cargoTarget'):
        selected = Path(plan[role])
        need(selected.is_absolute() and selected.resolve(strict=False) == selected
             and selected.parent.is_dir() and not selected.is_relative_to(ROOT),
             'outside-checkout proof destination required')
        if before_execution:
            need(not selected.exists() and not selected.is_symlink(),
                 'proof output or target already exists')
    need(not Path(plan['output']).is_relative_to(Path(plan['cargoTarget']))
         and not Path(plan['cargoTarget']).is_relative_to(Path(plan['output'])),
         'proof output and target must be separate')
    need(value['parameters'] == {
        'directory': value['parameters']['directory'], 'k': 7,
        'lockedK7': preflight.verified_k7(value['parameters']['directory'])},
         'locked k7 SRS differs')
    tools = value['tools']
    need(Path(sys.executable).resolve(strict=True)
             == Path(tools['rust']['python']['path']).resolve(strict=True)
         and all(tools[name] == preflight.sdk_preflight.pin(tools[name]['path'])
             for name in ('compiler', 'scheme', 'zkir'))
         and tools['zkirVersion'] == 'midnight-zkir 3.2.0'
         and tools['recipe'] == preflight.provenance.compiler_recipe_identity(
             Path(tools['recipe']['path']), value['source'],
             Path(tools['compiler']['path']), Path(tools['scheme']['path']))
         and tools['rust']['python'] == preflight.sdk_preflight.pin(
             tools['rust']['python']['path'])
         and tools['rust']['cargo'] == preflight.sdk_preflight.pin(
             tools['rust']['cargo']['path'])
         and tools['rust']['rustc'] == preflight.sdk_preflight.pin(
             tools['rust']['rustc']['path'])
         and tools['rust']['sha256sum'] == preflight.sdk_preflight.pin(
             tools['rust']['sha256sum']['path'])
         and tools['rust']['cargoVersion'].startswith('cargo 1.99.0 ')
         and tools['rust']['rustcVersion'].startswith('rustc 1.99.0 '),
         'compiler, Scheme, ZKIR or Rust toolchain differs')
    checksum = subprocess.run(
        [tools['rust']['sha256sum']['path'], '-b', '-z', '--', '/dev/null'],
        capture_output=True, timeout=30, check=False)
    need(checksum.returncode == 0 and checksum.stdout ==
         b'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 */dev/null\x00'
         and not checksum.stderr, 'pinned sha256sum protocol differs')
    argv = [tools['rust']['python']['path'], '-B',
            str(ROOT / preflight.derivation.DERIVED['path']),
            '--readable-sdk', '--readable-sdk-profile', preflight.PROFILE,
            '--compiler', tools['compiler']['path'],
            '--zkir', tools['zkir']['path'],
            '--target-dir', plan['cargoTarget'], '--output', plan['output']]
    need(plan['argv'] == argv, 'proof checker argv differs')
    if before_execution:
        need(preflight.snapshot(
            tools['compiler']['path'], tools['recipe']['path'],
            tools['zkir']['path'], value['parameters']['directory'],
            plan['output'], plan['cargoTarget']) == value,
             'fresh proof preflight recomputation differs')
    return value, pin


def _signed(path):
    body, pin = external(path)
    signature, signature_pin = external(str(path) + '.asc')
    signatures._verify_signature(
        body, signature, candidate.physical._physical(signatures.KEYRING))
    return decode(body), pin, signature_pin


def _authority(subject, receipt_path, *, before_execution):
    need(platform.system() + '/' + platform.machine() == PLATFORM,
         'Map proof authority is Darwin arm64 only')
    receipt, receipt_pin = checked_receipt(
        receipt_path, before_execution=before_execution)
    need(type(subject) is dict and set(subject) == {
        'schema', 'repository', 'grant', 'platform', 'case', 'profile',
        'proofEpoch', 'source', 'preflight', 'bindings', 'tools',
        'parameters', 'argv', 'output', 'cargoTarget', 'maxSeconds',
        'minimumFreeBytes', 'key', 'keyring', 'signer', 'notQualifiedFor'},
        'finite proof authority fields required')
    plan = receipt['plan']
    need(subject['schema'] == AUTHORITY_SCHEMA
         and subject['repository'] == 'betsudo/compact'
         and subject['grant'] == GRANT
         and subject['platform'] == PLATFORM
         and subject['case'] == preflight.CASE
         and subject['profile'] == preflight.PROFILE
         and subject['proofEpoch'] == preflight.PROOF_EPOCH
         and subject['source'] == receipt['source']
         and subject['preflight'] == receipt_pin
         and subject['bindings'] == receipt['bindings']
         and subject['tools'] == receipt['tools']
         and subject['parameters'] == receipt['parameters']
         and subject['argv'] == plan['argv']
         and all(subject[key] == plan[key] for key in (
             'output', 'cargoTarget', 'maxSeconds', 'minimumFreeBytes'))
         and subject['key'] == signatures.KEY
         and subject['keyring'] == signatures.KEYRING
         and subject['signer'] == signatures.SIGNER
         and subject['notQualifiedFor'] == AUTHORITY_EXCLUDED,
         'signed Map proof authority differs from exact-head preflight')
    parent_path = Path(plan['output']).parent
    parent = parent_path.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.getuid()
         and stat.S_IMODE(parent.st_mode) == 0o700,
         'proof output parent must be private and owned')
    need(shutil.disk_usage(parent_path).free >= preflight.MIN_FREE_BYTES
         and shutil.disk_usage(Path(plan['cargoTarget']).parent).free
             >= preflight.MIN_FREE_BYTES,
         'proof destination budget below 30 GiB')
    return receipt, receipt_pin


def inspect_unsigned(authority_path, receipt_path):
    """Review a proposed authority without signing or launching."""
    body, pin = external(authority_path)
    receipt, receipt_pin = _authority(decode(body), receipt_path,
                                      before_execution=True)
    return {'status': 'UNSIGNED_MAP_PROOF_CANDIDATE_ONLY',
            'authority': pin, 'preflight': receipt_pin,
            'sourceHead': receipt['source']['head'],
            'goIssued': False, 'proofExecuted': False}


def inspect_signed(authority_path, receipt_path, go_path, *,
                   claim_state='absent', now=None):
    need(claim_state in ('absent', 'present'), 'unknown proof claim state')
    authority, authority_pin, authority_signature = _signed(authority_path)
    receipt, receipt_pin = _authority(
        authority, receipt_path, before_execution=claim_state == 'absent')
    go, go_pin, go_signature = _signed(go_path)
    need(type(go) is dict and set(go) == {
        'schema', 'grant', 'platform', 'case', 'authoritySHA256',
        'preflightSHA256', 'sourceHead', 'output', 'claim', 'nonce',
        'issuedAt', 'expiresAt', 'maxSeconds'},
        'finite signed Map proof GO fields required')
    claim = Path(go['claim'])
    moment = time.time() if now is None else now
    need(go['schema'] == GO_SCHEMA and go['grant'] == GRANT
         and go['platform'] == PLATFORM and go['case'] == preflight.CASE
         and go['authoritySHA256'] == authority_pin['sha256']
         and go['preflightSHA256'] == receipt_pin['sha256']
         and go['sourceHead'] == receipt['source']['head']
         and go['output'] == receipt['plan']['output']
         and type(go['nonce']) is str
         and re.fullmatch('[0-9a-f]{32}', go['nonce']) is not None
         and type(go['issuedAt']) in (int, float)
         and type(go['expiresAt']) in (int, float)
         and type(go['maxSeconds']) is int
         and 0 < go['maxSeconds'] <= preflight.MAX_SECONDS
         and go['issuedAt'] <= moment <= go['expiresAt']
         and 0 < go['expiresAt'] - go['issuedAt'] <= preflight.MAX_SECONDS
         and claim == Path(go['output']).with_name(
             Path(go['output']).name + '.go.claim')
         and claim.is_absolute() and claim.resolve(strict=False) == claim
         and claim.parent.is_dir() and not claim.is_relative_to(ROOT)
         and ((not claim.exists() and not claim.is_symlink())
              if claim_state == 'absent' else
              (claim.is_file() and not claim.is_symlink())),
         'fresh short-lived signed GO or claim differs')
    return {'status': ('SIGNED_MAP_PROOF_GO_PREFLIGHT_ONLY'
                       if claim_state == 'absent' else
                       'CLAIMED_MAP_PROOF_GO_PREFLIGHT_ONLY'),
            'authority': authority_pin, 'authoritySignature': authority_signature,
            'preflight': receipt_pin, 'go': go_pin,
            'goSignature': go_signature, 'claim': str(claim),
            'maxSeconds': go['maxSeconds'],
            'sourceHead': receipt['source']['head'],
            'proofExecuted': False}


def claimed_child(admission, go_path, claim_path):
    need(str(claim_path) == admission['claim'], 'proof claim locator differs')
    raw, claim_pin = external(claim_path)
    row = decode(raw)
    go_raw, _ = external(go_path)
    go = decode(go_raw)
    need(type(row) is dict and set(row) == {
        'schema', 'authoritySHA256', 'goSHA256', 'preflightSHA256',
        'nonce', 'tokenSHA256', 'parentPid', 'startedAt'}
         and row['schema'] == CLAIM_SCHEMA
         and row['authoritySHA256'] == admission['authority']['sha256']
         and row['goSHA256'] == admission['go']['sha256']
         and row['preflightSHA256'] == admission['preflight']['sha256']
         and row['nonce'] == go['nonce']
         and type(row['parentPid']) is int and row['parentPid'] > 2
         and type(row['startedAt']) in (int, float)
         and go['issuedAt'] <= row['startedAt'] <= go['expiresAt']
         and type(row['tokenSHA256']) is str
         and re.fullmatch('[0-9a-f]{64}', row['tokenSHA256']) is not None,
         'claimed proof GO differs from signed authority')
    child_raw, child_pin = external(str(claim_path) + '.child')
    child = decode(child_raw)
    need(type(child) is dict and child == {
        'schema': CHILD_SCHEMA, 'claimSHA256': claim_pin['sha256'],
        'childPid': child.get('childPid'), 'tokenConsumed': True}
         and type(child['childPid']) is int and child['childPid'] > 2,
         'proof checker child did not consume inherited claim token')
    try:
        os.kill(child['childPid'], 0)
        os.kill(row['parentPid'], 0)
    except ProcessLookupError as error:
        raise ValueError('claimed proof checker or launcher is no longer live') from error
    # Build admission is for the Cargo build-script descendant of the claimed
    # Python checker, not another process that knows the local evidence paths.
    ancestor = os.getppid()
    for _ in range(12):
        if ancestor == child['childPid']:
            break
        observed = subprocess.run(['/bin/ps', '-o', 'ppid=', '-p', str(ancestor)],
                                  capture_output=True, text=True, timeout=5)
        need(observed.returncode == 0 and observed.stdout.strip().isdigit(),
             'proof build process ancestry unavailable')
        ancestor = int(observed.stdout.strip())
        need(ancestor > 1, 'proof build process escaped checker ancestry')
    else:
        raise ValueError('proof build process is not a checker descendant')
    return row, claim_pin, child_pin


def verify_build_grant(authority, receipt, go, claim):
    """Return one finite JSON admission only to the claimed live checker."""
    admission = inspect_signed(authority, receipt, go, claim_state='present')
    _, claim_pin, _ = claimed_child(admission, go, Path(claim))
    return {'schema': BUILD_SCHEMA, 'status': 'SIGNED_CLAIMED_BUILD_ADMITTED',
            'sourceHead': admission['sourceHead'],
            'authoritySHA256': admission['authority']['sha256'],
            'preflightSHA256': admission['preflight']['sha256'],
            'goSHA256': admission['go']['sha256'],
            'claimSHA256': claim_pin['sha256'],
            'proofExecutionGranted': True, 'proofExecuted': False}


def verify_runner_grant(authority, receipt, go, claim, mode, generated):
    """Admit one fixed runner invocation while its signed checker is live.

    The Rust selector maps its actual process argv to the finite mode/root pair
    before calling this command. Rechecking the signed GO on every process also
    makes a retained proof runner unusable after expiry or outside its checker.
    """
    need(mode in ('map', 'material', 'verify'), 'unknown Map proof runner mode')
    admission = inspect_signed(authority, receipt, go, claim_state='present')
    _, claim_pin, _ = claimed_child(admission, go, Path(claim))
    checked, _ = checked_receipt(receipt, before_execution=False)
    output = Path(checked['plan']['output'])
    root = Path(generated)
    need(root.is_absolute() and root.resolve(strict=False) == root,
         'physical absolute Map proof runner root required')
    permitted = {output / 'generated'}
    if mode == 'map':
        permitted.update((output / 'changed-ir', output / 'changed-program'))
    need(root in permitted, 'Map proof runner root differs from signed output')
    return {'schema': RUNNER_SCHEMA, 'status': 'SIGNED_CLAIMED_RUNNER_ADMITTED',
            'sourceHead': admission['sourceHead'],
            'authoritySHA256': admission['authority']['sha256'],
            'preflightSHA256': admission['preflight']['sha256'],
            'goSHA256': admission['go']['sha256'],
            'claimSHA256': claim_pin['sha256'],
            'output': str(output), 'generated': str(root), 'mode': mode,
            'proofExecutionGranted': True, 'proofExecuted': False}


def execute(authority_path, receipt_path, go_path):
    """Atomically claim one signed GO, then supervise the original checker."""
    need(threading.current_thread() is threading.main_thread(),
         'Map proof launcher requires main-thread supervision')
    admission = inspect_signed(authority_path, receipt_path, go_path)
    receipt, _ = checked_receipt(receipt_path, before_execution=True)
    claim = Path(admission['claim'])
    output = Path(receipt['plan']['output'])
    target = Path(receipt['plan']['cargoTarget'])
    stdout_path = Path(str(claim) + '.stdout')
    stderr_path = Path(str(claim) + '.stderr')
    result_path = Path(str(claim) + '.result.json')
    watchdog_path = Path(str(claim) + '.watchdog.json')
    watchdog_stdout = Path(str(claim) + '.watchdog.stdout')
    watchdog_stderr = Path(str(claim) + '.watchdog.stderr')
    need(all(not path.exists() and not path.is_symlink() for path in (
        claim, output, target, stdout_path, stderr_path, result_path,
        watchdog_path, watchdog_stdout, watchdog_stderr,
        Path(str(claim) + '.child'))),
        'proof claim, output, target or launch evidence already exists')
    need('HOME' in os.environ, 'launcher HOME required')
    go_raw, _ = external(go_path)
    go = decode(go_raw)
    token = secrets.token_bytes(32)
    claim_pin = primitives._claim_once(claim, {
        'schema': CLAIM_SCHEMA,
        'authoritySHA256': admission['authority']['sha256'],
        'goSHA256': admission['go']['sha256'],
        'preflightSHA256': admission['preflight']['sha256'],
        'nonce': go['nonce'], 'tokenSHA256': sha(token),
        'parentPid': os.getpid(), 'startedAt': time.time()})
    tools = receipt['tools']
    path = os.pathsep.join(dict.fromkeys([
        str(Path(tools['rust']['python']['path']).parent),
        str(Path(tools['rust']['cargo']['path']).parent),
        str(Path(tools['rust']['rustc']['path']).parent),
        str(Path(tools['rust']['sha256sum']['path']).parent),
        '/usr/bin', '/bin']))
    need(Path(shutil.which('python3', path=path)).resolve(strict=True)
         == Path(tools['rust']['python']['path']).resolve(strict=True)
         and Path(shutil.which('cargo', path=path)).resolve(strict=True)
             == Path(tools['rust']['cargo']['path']).resolve(strict=True)
         and Path(shutil.which('sha256sum', path=path)).resolve(strict=True)
             == Path(tools['rust']['sha256sum']['path']).resolve(strict=True),
         'restricted proof child PATH differs from exact toolchain')
    env = {'HOME': os.environ['HOME'], 'PATH': path, 'LANG': 'C', 'LC_ALL': 'C',
           'RUSTUP_TOOLCHAIN': '1.99.0', 'CARGO_INCREMENTAL': '0',
           'CARGO_BUILD_JOBS': '2', 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTHONPYCACHEPREFIX': '/dev/null',
           'CARGO_TARGET_DIR': str(target),
           'MIDNIGHT_PP': receipt['parameters']['directory'],
           'COMPACTC_SCHEME': tools['scheme']['path'],
           ENV[0]: str(authority_path), ENV[1]: str(receipt_path),
           ENV[2]: str(go_path), ENV[3]: str(claim)}
    if 'TMPDIR' in os.environ:
        env['TMPDIR'] = os.environ['TMPDIR']
    result = {'schema': RESULT_SCHEMA, 'status': 'INCOMPLETE',
              'sourceHead': admission['sourceHead'], 'claim': claim_pin,
              'authoritySHA256': admission['authority']['sha256'],
              'preflightSHA256': admission['preflight']['sha256'],
              'goSHA256': admission['go']['sha256'],
              'stdout': str(stdout_path), 'stderr': str(stderr_path),
              'output': str(output), 'cargoTarget': str(target),
              'watchdogResult': str(watchdog_path),
              'checkerExit': None, 'proofExecuted': False,
              'fundedApplicationQualified': False}
    token_read = token_write = live_read = live_write = None
    ready_read = ready_write = None
    checker = supervisor = None
    try:
        token_read, token_write = os.pipe()
        live_read, live_write = os.pipe()
        ready_read, ready_write = os.pipe()
        env[ENV[4]] = str(token_read)
        with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
            checker = subprocess.Popen(receipt['plan']['argv'], cwd=ROOT,
                                       env=env, stdout=stdout, stderr=stderr,
                                       pass_fds=(token_read,), start_new_session=True)
        os.close(token_read)
        token_read = None
        deadline = time.monotonic() + admission['maxSeconds']
        watchdog_env = dict(env)
        watchdog_env.pop(ENV[4])
        with watchdog_stdout.open('xb') as stdout, \
             watchdog_stderr.open('xb') as stderr:
            supervisor = subprocess.Popen([
                tools['rust']['python']['path'], '-B', str(ROOT / CODE),
                '--watchdog', '--pgid', str(checker.pid),
                '--live-fd', str(live_read), '--ready-fd', str(ready_write),
                '--deadline', str(deadline), '--watchdog-result',
                str(watchdog_path)], cwd=ROOT, env=watchdog_env,
                stdout=stdout, stderr=stderr,
                pass_fds=(live_read, ready_write), start_new_session=True)
        os.close(live_read)
        live_read = None
        os.close(ready_write)
        ready_write = None
        ready, _, _ = select.select([ready_read], [], [], 10)
        need(ready and os.read(ready_read, 1) == b'R'
             and supervisor.poll() is None,
             'separate proof watchdog did not arm before child token release')
        os.close(ready_read)
        ready_read = None
        os.write(token_write, token)
        os.close(token_write)
        token_write = None
        while checker.poll() is None:
            need(supervisor.poll() is None,
                 'proof watchdog exited while checker remained active')
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                result['status'] = 'PROOF_DEADLINE_RETAINED'
                break
            try:
                checker.wait(timeout=min(1, remaining))
            except subprocess.TimeoutExpired:
                pass
        result['checkerExit'] = checker.poll()
        if result['status'] == 'INCOMPLETE':
            result['status'] = ('PROOF_CHECKER_EXITED_0_UNVERIFIED'
                                if result['checkerExit'] == 0 else
                                'PROOF_CHECKER_FAILED_RETAINED')
    except BaseException as error:
        result['status'] = 'PROOF_LAUNCH_FAILED_RETAINED'
        result['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        if checker is not None:
            primitives._kill_group(checker.pid)
            try:
                result['checkerExit'] = checker.wait(timeout=10)
            except subprocess.TimeoutExpired:
                result['status'] = 'PROOF_REAP_FAILED_RETAINED'
        if live_write is not None:
            try:
                os.write(live_write, b'C')
            except BrokenPipeError:
                pass
        for fd in (token_read, token_write, live_read, live_write,
                   ready_read, ready_write):
            if fd is not None:
                os.close(fd)
        if supervisor is not None:
            try:
                result['watchdogExit'] = supervisor.wait(timeout=10)
            except subprocess.TimeoutExpired:
                supervisor.kill()
                result['watchdogExit'] = supervisor.wait(timeout=10)
                result['status'] = 'PROOF_WATCHDOG_FAILED_RETAINED'
            try:
                watchdog_raw, _ = external(watchdog_path)
                watchdog = decode(watchdog_raw)
                need(result['watchdogExit'] == 0
                     and watchdog['reason'] == 'CLEAN_PARENT_RELEASE'
                     and watchdog['checkerGroup'] == checker.pid
                     and watchdog['qualified'] is False,
                     'proof watchdog did not release cleanly')
            except (OSError, ValueError, KeyError) as error:
                result['watchdogError'] = str(error)
                result['status'] = 'PROOF_WATCHDOG_FAILED_RETAINED'
        if result['status'] == 'PROOF_CHECKER_EXITED_0_UNVERIFIED':
            try:
                checker_raw, checker_pin = external(output / 'receipt.json',
                                                    max_bytes=4_000_000)
                observed = decode(checker_raw)
                need(observed['status'] == 'passed'
                     and observed['source_head'] == admission['sourceHead']
                     and observed['source_dirty'] is False
                     and observed['keygen'] == {
                         'mode': 'fresh direct native v3', 'circuit': 'put',
                         'k': 7, 'rows': 119}
                     and len(observed['proof_result']['calls']) == 2
                     and observed['proof_result']['status'] == 'passed'
                     and [row['key'] for row in
                          observed['proof_result']['calls']] == [1, 2],
                     'original two-call Map proof checker receipt differs')
                _, child_pin = external(str(claim) + '.child')
                result['checkerReceipt'] = checker_pin
                result['childClaim'] = child_pin
                result['status'] = 'ORIGINAL_MAP_PROOF_CHECKER_EXITED_0_AUDIT_PENDING'
            except (OSError, ValueError, KeyError, TypeError) as error:
                result['status'] = 'PROOF_EXIT_0_UNVERIFIED_RETAINED'
                result['checkerBindingError'] = str(error)
        with result_path.open('x') as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write('\n')
    need(result['status'] == 'ORIGINAL_MAP_PROOF_CHECKER_EXITED_0_AUDIT_PENDING',
         'Map proof checker incomplete; retain claim, logs and receipts')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command')
    check = sub.add_parser(COMMAND)
    for argument in ('authority', 'preflight', 'go', 'claim'):
        check.add_argument('--' + argument, required=True)
    runner = sub.add_parser('verify-runner-grant')
    for argument in ('authority', 'preflight', 'go', 'claim', 'mode', 'generated'):
        runner.add_argument('--' + argument, required=True)
    candidate_cli = sub.add_parser('inspect-unsigned')
    candidate_cli.add_argument('--authority', required=True)
    candidate_cli.add_argument('--preflight', required=True)
    launch = sub.add_parser('execute')
    launch.add_argument('--authority', required=True)
    launch.add_argument('--preflight', required=True)
    launch.add_argument('--go', required=True)
    parser.add_argument('--watchdog', action='store_true')
    parser.add_argument('--pgid', type=int)
    parser.add_argument('--live-fd', type=int)
    parser.add_argument('--ready-fd', type=int)
    parser.add_argument('--deadline', type=float)
    parser.add_argument('--watchdog-result')
    args = parser.parse_args()
    if args.watchdog:
        primitives.watchdog(args.pgid, args.live_fd, args.ready_fd,
                            args.deadline, args.watchdog_result)
    elif args.command == COMMAND:
        print(json.dumps(verify_build_grant(args.authority, args.preflight,
                                            args.go, args.claim), sort_keys=True))
    elif args.command == 'verify-runner-grant':
        print(json.dumps(verify_runner_grant(
            args.authority, args.preflight, args.go, args.claim,
            args.mode, args.generated), sort_keys=True))
    elif args.command == 'inspect-unsigned':
        print(json.dumps(inspect_unsigned(args.authority, args.preflight),
                         sort_keys=True))
    elif args.command == 'execute':
        print(json.dumps(execute(args.authority, args.preflight, args.go),
                         sort_keys=True))
    else:
        parser.error('proof command required')


if __name__ == '__main__':
    main()
