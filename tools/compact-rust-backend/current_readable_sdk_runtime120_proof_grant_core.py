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

"""Proof-only signed one-use child and runner controls for finite local cases.

The caller supplies a code-owned case with immutable schemas, environment
names and validation functions. No authority file can select a case, runner
mode or root. The historical Map gate remains independent of this successor.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import stat
import subprocess
import sys
import threading
import time

import current_readable_raw_v3_selector as signatures
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_execution_gate as primitives


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def external(path, *, max_bytes=65536):
    return primitives.external(path, max_bytes=max_bytes)


def decode(body):
    return primitives.decode(body)


def signed(path):
    body, pin = external(path)
    signature, signature_pin = external(str(path) + '.asc')
    signatures._verify_signature(
        body, signature, candidate.physical._physical(signatures.KEYRING))
    return decode(body), pin, signature_pin


def inspect_unsigned(case, authority_path, receipt_path):
    """Validate an unsigned exact-head proposal without issuing a GO."""
    body, pin = external(authority_path)
    receipt, receipt_pin = case.authority(decode(body), receipt_path,
                                          before_execution=True)
    return {'status': case.UNSIGNED_STATUS,
            'authority': pin, 'preflight': receipt_pin,
            'sourceHead': receipt['source']['head'],
            'goIssued': False, 'proofExecuted': False}


def inspect_signed(case, authority_path, receipt_path, go_path, *,
                   claim_state='absent', now=None):
    need(claim_state in ('absent', 'present'), 'unknown proof claim state')
    authority, authority_pin, authority_signature = signed(authority_path)
    receipt, receipt_pin = case.authority(
        authority, receipt_path, before_execution=claim_state == 'absent')
    go, go_pin, go_signature = signed(go_path)
    need(type(go) is dict and set(go) == {
        'schema', 'grant', 'platform', 'case', 'authoritySHA256',
        'preflightSHA256', 'sourceHead', 'output', 'claim', 'nonce',
        'issuedAt', 'expiresAt', 'maxSeconds'},
        'finite signed proof GO fields required')
    claim = Path(go['claim'])
    moment = time.time() if now is None else now
    need(go['schema'] == case.GO_SCHEMA and go['grant'] == case.GRANT
         and go['platform'] == case.PLATFORM and go['case'] == case.CASE
         and go['authoritySHA256'] == authority_pin['sha256']
         and go['preflightSHA256'] == receipt_pin['sha256']
         and go['sourceHead'] == receipt['source']['head']
         and go['output'] == receipt['plan']['output']
         and type(go['nonce']) is str
         and re.fullmatch('[0-9a-f]{32}', go['nonce']) is not None
         and type(go['issuedAt']) in (int, float)
         and type(go['expiresAt']) in (int, float)
         and type(go['maxSeconds']) is int
         and 0 < go['maxSeconds'] <= case.MAX_SECONDS
         and go['issuedAt'] <= moment <= go['expiresAt']
         and 0 < go['expiresAt'] - go['issuedAt'] <= case.MAX_SECONDS
         and claim == Path(go['output']).with_name(
             Path(go['output']).name + '.go.claim')
         and claim.is_absolute() and claim.resolve(strict=False) == claim
         and claim.parent.is_dir() and not claim.is_relative_to(case.ROOT)
         and ((not claim.exists() and not claim.is_symlink())
              if claim_state == 'absent' else
              (claim.is_file() and not claim.is_symlink())),
         'fresh short-lived signed proof GO or claim differs')
    return {'status': (case.SIGNED_STATUS if claim_state == 'absent'
                       else case.CLAIMED_STATUS),
            'authority': authority_pin, 'authoritySignature': authority_signature,
            'preflight': receipt_pin, 'go': go_pin,
            'goSignature': go_signature, 'claim': str(claim),
            'maxSeconds': go['maxSeconds'],
            'sourceHead': receipt['source']['head'], 'proofExecuted': False}


def claimed_child(case, admission, go_path, claim_path):
    need(str(claim_path) == admission['claim'], 'proof claim locator differs')
    raw, claim_pin = external(claim_path)
    row = decode(raw)
    go_raw, _ = external(go_path)
    go = decode(go_raw)
    need(type(row) is dict and set(row) == {
        'schema', 'authoritySHA256', 'goSHA256', 'preflightSHA256',
        'nonce', 'tokenSHA256', 'parentPid', 'startedAt'}
         and row['schema'] == case.CLAIM_SCHEMA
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
        'schema': case.CHILD_SCHEMA, 'claimSHA256': claim_pin['sha256'],
        'childPid': child.get('childPid'), 'tokenConsumed': True}
         and type(child['childPid']) is int and child['childPid'] > 2,
         'proof checker child did not consume inherited claim token')
    try:
        os.kill(child['childPid'], 0)
        os.kill(row['parentPid'], 0)
    except ProcessLookupError as error:
        raise ValueError('claimed proof checker or launcher is no longer live') from error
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


def verify_build_grant(case, authority, receipt, go, claim):
    admission = inspect_signed(case, authority, receipt, go, claim_state='present')
    _, claim_pin, _ = claimed_child(case, admission, go, Path(claim))
    return {'schema': case.BUILD_SCHEMA, 'status': 'SIGNED_CLAIMED_BUILD_ADMITTED',
            'sourceHead': admission['sourceHead'],
            'authoritySHA256': admission['authority']['sha256'],
            'preflightSHA256': admission['preflight']['sha256'],
            'goSHA256': admission['go']['sha256'],
            'claimSHA256': claim_pin['sha256'],
            'proofExecutionGranted': True, 'proofExecuted': False}


def verify_runner_grant(case, authority, receipt, go, claim, mode, generated):
    need(mode in case.MODES, 'unknown proof runner mode')
    admission = inspect_signed(case, authority, receipt, go,
                               claim_state='present')
    _, claim_pin, _ = claimed_child(case, admission, go, Path(claim))
    checked, _ = case.checked_receipt(receipt, before_execution=False)
    output = Path(checked['plan']['output'])
    root = Path(generated)
    need(root.is_absolute() and root.resolve(strict=False) == root,
         'physical absolute proof runner root required')
    need(root in {output / suffix for suffix in case.MODES[mode]},
         'proof runner root differs from signed output')
    return {'schema': case.RUNNER_SCHEMA, 'status': 'SIGNED_CLAIMED_RUNNER_ADMITTED',
            'sourceHead': admission['sourceHead'],
            'authoritySHA256': admission['authority']['sha256'],
            'preflightSHA256': admission['preflight']['sha256'],
            'goSHA256': admission['go']['sha256'],
            'claimSHA256': claim_pin['sha256'],
            'output': str(output), 'generated': str(root), 'mode': mode,
            'proofExecutionGranted': True, 'proofExecuted': False}


def restricted_environment(case, receipt, authority_path, receipt_path,
                           go_path, claim, target):
    tools = receipt['tools']
    path = os.pathsep.join(dict.fromkeys([
        str(Path(tools['rust'][name]['path']).parent)
        for name in ('python', 'cargo', 'rustc', 'sha256sum')
    ] + ['/usr/bin', '/bin']))
    for name in ('python3', 'cargo', 'sha256sum'):
        pin = tools['rust']['python' if name == 'python3' else name]
        selected = shutil.which(name, path=path)
        need(selected is not None and Path(selected).resolve(strict=True)
             == Path(pin['path']).resolve(strict=True),
             'restricted proof child PATH differs from exact toolchain')
    need('HOME' in os.environ, 'launcher HOME required')
    env = {'HOME': os.environ['HOME'], 'PATH': path, 'LANG': 'C', 'LC_ALL': 'C',
           'RUSTUP_TOOLCHAIN': '1.99.0', 'CARGO_INCREMENTAL': '0',
           'CARGO_BUILD_JOBS': '2', 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTHONPYCACHEPREFIX': '/dev/null',
           'CARGO_TARGET_DIR': str(target),
           'MIDNIGHT_PP': receipt['parameters']['directory'],
           'COMPACTC_SCHEME': tools['scheme']['path'],
           case.ENV[0]: str(authority_path), case.ENV[1]: str(receipt_path),
           case.ENV[2]: str(go_path), case.ENV[3]: str(claim)}
    if 'TMPDIR' in os.environ:
        env['TMPDIR'] = os.environ['TMPDIR']
    return env


def execute(case, authority_path, receipt_path, go_path):
    """Claim one GO, supervise the original checker, then retain all evidence."""
    need(threading.current_thread() is threading.main_thread(),
         'proof launcher requires main-thread supervision')
    admission = inspect_signed(case, authority_path, receipt_path, go_path)
    receipt, _ = case.checked_receipt(receipt_path, before_execution=True)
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
    go_raw, _ = external(go_path)
    go = decode(go_raw)
    tools = receipt['tools']
    env = restricted_environment(case, receipt, authority_path, receipt_path,
                                 go_path, claim, target)
    token = secrets.token_bytes(32)
    claim_pin = primitives._claim_once(claim, {
        'schema': case.CLAIM_SCHEMA,
        'authoritySHA256': admission['authority']['sha256'],
        'goSHA256': admission['go']['sha256'],
        'preflightSHA256': admission['preflight']['sha256'],
        'nonce': go['nonce'], 'tokenSHA256': sha(token),
        'parentPid': os.getpid(), 'startedAt': time.time()})
    result = {'schema': case.RESULT_SCHEMA, 'status': 'INCOMPLETE',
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
        env[case.ENV[4]] = str(token_read)
        with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
            checker = subprocess.Popen(receipt['plan']['argv'], cwd=case.ROOT,
                                       env=env, stdout=stdout, stderr=stderr,
                                       pass_fds=(token_read,), start_new_session=True)
        os.close(token_read)
        token_read = None
        deadline = time.monotonic() + admission['maxSeconds']
        watchdog_env = dict(env)
        watchdog_env.pop(case.ENV[4])
        with watchdog_stdout.open('xb') as stdout, \
             watchdog_stderr.open('xb') as stderr:
            supervisor = subprocess.Popen([
                tools['rust']['python']['path'], '-B', str(case.ROOT / case.CODE),
                '--watchdog', '--pgid', str(checker.pid),
                '--live-fd', str(live_read), '--ready-fd', str(ready_write),
                '--deadline', str(deadline), '--watchdog-result',
                str(watchdog_path)], cwd=case.ROOT, env=watchdog_env,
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
                case.check_checker_receipt(decode(checker_raw), admission['sourceHead'])
                _, child_pin = external(str(claim) + '.child')
                result['checkerReceipt'] = checker_pin
                result['childClaim'] = child_pin
                result['status'] = case.AUDIT_PENDING_STATUS
            except (OSError, ValueError, KeyError, TypeError) as error:
                result['status'] = 'PROOF_EXIT_0_UNVERIFIED_RETAINED'
                result['checkerBindingError'] = str(error)
        with result_path.open('x') as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write('\n')
    need(result['status'] == case.AUDIT_PENDING_STATUS,
         'proof checker incomplete; retain claim, logs and receipts')
    return result
