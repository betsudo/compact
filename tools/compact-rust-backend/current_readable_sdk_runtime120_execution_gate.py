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

"""One-case local runtime120 SDK launcher behind signed authority and GO.

The derived checker and runtime120 helper refuse direct unclaimed execution.
This launcher requires a fresh exact-head preflight and both detached Root
signatures before atomically claiming and supervising the single checker.
No signed execution authority or GO is bundled with the source.
The fixed claim path prevents ordinary replay or a second GO for the same
output while retained. Same-user deletion or rollback of local evidence is
outside this local claim guarantee; it is not transaction replay protection.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import select
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time

import current_readable_raw_v3_selector as signatures
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_toolchain_preflight as preflight
import verify_current_readable_sdk_runtime120_preflight as receipts

ROOT = candidate.ROOT
AUTHORITY_SCHEMA = 'compact-runtime120-default-projection-local-sdk-authority/v1'
GO_SCHEMA = 'compact-runtime120-default-projection-local-sdk-go/v1'
GRANT = 'ONE_DARWIN_ARM64_DEFAULT_PROJECTION_SDK_EXECUTION_ONLY'
INDICES_AUTHORITY_SCHEMA = 'compact-runtime120-valued-indices-local-sdk-authority/v1'
INDICES_GO_SCHEMA = 'compact-runtime120-valued-indices-local-sdk-go/v1'
INDICES_GRANT = 'ONE_DARWIN_ARM64_VALUED_INDICES_SDK_EXECUTION_ONLY'
MAP_AUTHORITY_SCHEMA = 'compact-runtime120-map-size-local-sdk-authority/v1'
MAP_GO_SCHEMA = 'compact-runtime120-map-size-local-sdk-go/v1'
MAP_GRANT = 'ONE_DARWIN_ARM64_MAP_SIZE_SDK_EXECUTION_ONLY'
FIELD_AUTHORITY_SCHEMA = 'compact-runtime120-field-return-local-sdk-authority/v1'
FIELD_GO_SCHEMA = 'compact-runtime120-field-return-local-sdk-go/v1'
FIELD_GRANT = 'ONE_DARWIN_ARM64_FIELD_RETURN_SDK_EXECUTION_ONLY'
TUPLE_AUTHORITY_SCHEMA = 'compact-runtime120-tuple-return-local-sdk-authority/v1'
TUPLE_GO_SCHEMA = 'compact-runtime120-tuple-return-local-sdk-go/v1'
TUPLE_GRANT = 'ONE_DARWIN_ARM64_TUPLE_RETURN_SDK_EXECUTION_ONLY'
UNIT_AUTHORITY_SCHEMA = 'compact-runtime120-unit-initializers-local-sdk-authority/v1'
UNIT_GO_SCHEMA = 'compact-runtime120-unit-initializers-local-sdk-go/v1'
UNIT_GRANT = 'ONE_DARWIN_ARM64_UNIT_INITIALIZERS_SDK_EXECUTION_ONLY'
FOLD_AUTHORITY_SCHEMA = 'compact-runtime120-direct-fold-local-sdk-authority/v1'
FOLD_GO_SCHEMA = 'compact-runtime120-direct-fold-local-sdk-go/v1'
FOLD_GRANT = 'ONE_DARWIN_ARM64_DIRECT_FOLD_SDK_EXECUTION_ONLY'
CASE_GRANTS = {
    preflight.CASE: (AUTHORITY_SCHEMA, GO_SCHEMA, GRANT),
    preflight.INDICES_CASE: (INDICES_AUTHORITY_SCHEMA, INDICES_GO_SCHEMA,
                             INDICES_GRANT),
    preflight.MAP_CASE: (MAP_AUTHORITY_SCHEMA, MAP_GO_SCHEMA, MAP_GRANT),
    preflight.FIELD_CASE: (FIELD_AUTHORITY_SCHEMA, FIELD_GO_SCHEMA, FIELD_GRANT),
    preflight.TUPLE_CASE: (TUPLE_AUTHORITY_SCHEMA, TUPLE_GO_SCHEMA,
                           TUPLE_GRANT),
    preflight.UNIT_CASE: (UNIT_AUTHORITY_SCHEMA, UNIT_GO_SCHEMA, UNIT_GRANT),
    preflight.FOLD_CASE: (FOLD_AUTHORITY_SCHEMA, FOLD_GO_SCHEMA, FOLD_GRANT),
}
CODE = 'tools/compact-rust-backend/current_readable_sdk_runtime120_execution_gate.py'
PLATFORM = 'Darwin/arm64'
MAX_SECONDS = 3600
MIN_FREE_BYTES = 30 * 1024 ** 3
NOT_QUALIFIED = ['VECTOR_PROOFS', 'SOURCE430', 'FUNDED_APPLICATION',
                 'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
                 'NATIVE_LINUX_INTEGRATION', 'READABLE16_COHORT_COMPLETE']


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate execution authority field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def external(path, *, max_bytes=65536):
    """Read an ordinary, nonalias local evidence file, never repository policy."""
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not path.is_relative_to(ROOT),
         'absolute outside-checkout authority evidence required')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
         and 0 < info.st_size <= max_bytes and not info.st_mode & 0o022,
         'bounded owned ordinary authority evidence required')
    body = path.read_bytes()
    after = path.lstat()
    def stamp(value):
        return (value.st_dev, value.st_ino, value.st_uid, value.st_mode,
                value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    need(len(body) == info.st_size and stamp(after) == stamp(info),
         'authority evidence changed during read')
    return body, {'path': str(path), 'bytes': len(body), 'sha256': sha(body)}


def _authority(subject, receipt_path):
    need(platform.system() + '/' + platform.machine() == PLATFORM,
         'one-case execution authority is Mac arm64 only')
    receipt_body, receipt_pin = external(receipt_path, max_bytes=1_000_000)
    receipt = receipts.load_receipt(receipt_path)
    need(receipt == decode(receipt_body),
         'preflight receipt changed between pinned and validated reads')
    checked = receipts.verify(receipt)
    need(checked['status'] == 'INDEPENDENT_UNARMED_PREFLIGHT_MATCH'
         and checked['sdkExecuted'] is False and checked['goIssued'] is False,
         'fresh exact-head unarmed toolchain receipt required')
    case = receipt['case']
    need(case in CASE_GRANTS, 'one explicit signed SDK case required')
    authority_schema, _, grant = CASE_GRANTS[case]
    need(type(subject) is dict and set(subject) == {
        'schema', 'repository', 'grant', 'platform', 'case', 'profile',
        'source', 'preflight', 'gateCode', 'checker', 'helper',
        'signedGoldenPolicy', 'runtimeInputAggregateSHA256', 'argv',
        'output', 'report', 'cargoTarget', 'maxSeconds', 'minimumFreeBytes',
        'key', 'keyring', 'signer', 'notQualifiedFor',
    }, 'finite one-case execution authority fields required')
    bindings = receipt['bindings']
    need(subject['schema'] == authority_schema
         and subject['repository'] == 'betsudo/compact'
         and subject['grant'] == grant
         and subject['platform'] == PLATFORM
         and subject['case'] == case
         and subject['profile'] == preflight.EXECUTION_PROFILE
         and subject['source'] == receipt['source']
         and subject['preflight'] == receipt_pin
         and subject['gateCode'] == candidate.physical._physical_file(CODE)[1]
         and subject['checker'] == bindings['derivedChecker']
         and subject['helper'] == bindings['inputHelper']
         and subject['signedGoldenPolicy'] == {
             'subject': bindings['signedPolicySubject'],
             'signature': bindings['signedPolicySignature']}
         and subject['runtimeInputAggregateSHA256']
             == receipt['sourceCounts']['runtimeInputAggregateSHA256']
         and subject['argv'] == receipt['plan']['argv']
         and all(subject[name] == receipt['plan'][name] for name in
                 ('output', 'report', 'cargoTarget'))
         and type(subject['maxSeconds']) is int
         and 0 < subject['maxSeconds'] <= MAX_SECONDS
         and subject['minimumFreeBytes'] == MIN_FREE_BYTES
         and subject['key'] == signatures.KEY
         and subject['keyring'] == signatures.KEYRING
         and subject['signer'] == signatures.SIGNER
         and subject['notQualifiedFor'] == NOT_QUALIFIED,
         'exact one-case Mac authority differs from clean-head receipt')
    output_parent = Path(subject['output']).parent.lstat()
    need(stat.S_ISDIR(output_parent.st_mode)
         and output_parent.st_uid == os.getuid()
         and stat.S_IMODE(output_parent.st_mode) == 0o700,
         'one-case SDK output and GO claim require private owned evidence directory')
    for destination in ('output', 'cargoTarget'):
        need(shutil.disk_usage(Path(subject[destination]).parent).free
             >= MIN_FREE_BYTES,
             'one-case SDK ' + destination + ' disk budget below 30 GiB')
    return receipt_body, receipt_pin, receipt


def inspect_unsigned(authority_path, receipt_path):
    """Validate an unsigned proposal; never interpret it as permission."""
    raw, authority_pin = external(authority_path)
    _, receipt_pin, receipt = _authority(decode(raw), receipt_path)
    return {'status': 'UNSIGNED_SOURCE_ONLY_EXECUTION_CANDIDATE',
            'authority': authority_pin, 'preflight': receipt_pin,
            'head': receipt['source']['head'], 'sdkExecuted': False,
            'goIssued': False, 'qualified': False}


def _signed(path):
    raw, pin = external(path)
    signature, signature_pin = external(str(path) + '.asc')
    signatures._verify_signature(
        raw, signature, candidate.physical._physical(signatures.KEYRING))
    return decode(raw), pin, signature_pin


def inspect_signed(authority_path, receipt_path, go_path, *, now=None,
                   claim_state='absent'):
    """Check both detached Root signatures without consuming the GO."""
    need(claim_state in ('absent', 'present'), 'unknown one-use claim state')
    authority, authority_pin, authority_signature = _signed(authority_path)
    _, receipt_pin, receipt = _authority(authority, receipt_path)
    go, go_pin, go_signature = _signed(go_path)
    case = receipt['case']
    need(case in CASE_GRANTS, 'one explicit signed SDK case required')
    _, go_schema, grant = CASE_GRANTS[case]
    need(type(go) is dict and set(go) == {
        'schema', 'grant', 'platform', 'case', 'authoritySHA256',
        'preflightSHA256', 'sourceHead', 'output', 'claim', 'nonce',
        'issuedAt', 'expiresAt', 'maxSeconds',
    }, 'finite one-use GO fields required')
    moment = time.time() if now is None else now
    claim = Path(go['claim'])
    need(go['schema'] == go_schema and go['grant'] == grant
         and go['platform'] == PLATFORM and go['case'] == case
         and go['authoritySHA256'] == authority_pin['sha256']
         and go['preflightSHA256'] == receipt_pin['sha256']
         and go['sourceHead'] == receipt['source']['head']
         and go['output'] == authority['output']
         and type(go['nonce']) is str
         and re.fullmatch(r'[0-9a-f]{32}', go['nonce'])
         and type(go['issuedAt']) in (int, float)
         and type(go['expiresAt']) in (int, float)
         and type(go['maxSeconds']) is int
         and 0 < go['maxSeconds'] <= authority['maxSeconds']
         and go['issuedAt'] <= moment <= go['expiresAt']
         and 0 < go['expiresAt'] - go['issuedAt'] <= MAX_SECONDS
         and claim == Path(authority['output']).with_name(
             Path(authority['output']).name + '.go.claim')
         and claim.is_absolute() and claim.resolve(strict=False) == claim
         and claim.parent.is_dir() and not claim.is_relative_to(ROOT)
         and ((not claim.exists() and not claim.is_symlink())
              if claim_state == 'absent' else
              (claim.is_file() and not claim.is_symlink())),
         'fresh finite one-use signed GO or claim differs')
    parent = claim.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.getuid()
         and stat.S_IMODE(parent.st_mode) == 0o700,
         'one-use GO claim requires private owned evidence directory')
    return {'status': ('SIGNED_GO_PREFLIGHT_ONLY' if claim_state == 'absent'
                       else 'CLAIMED_GO_PREFLIGHT_ONLY'),
            'authority': authority_pin, 'authoritySignature': authority_signature,
            'preflight': receipt_pin,
            'go': go_pin, 'goSignature': go_signature,
            'claim': str(claim), 'maxSeconds': go['maxSeconds'], 'case': case,
            'sdkExecuted': False, 'qualified': False}


def _claim_once(path, body):
    """Atomically consume one fixed GO; never remove its persistent claim."""
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=False) == path
         and path.parent.is_dir() and not path.is_relative_to(ROOT),
         'fixed outside-checkout GO claim required')
    payload = json.dumps(body, sort_keys=True).encode() + b'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.write(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'path': str(path), 'bytes': len(payload), 'sha256': sha(payload)}


def _kill_group(pgid):
    """Give the entire group a short grace, then KILL even if leader exited."""
    for action in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pgid, action)
        except ProcessLookupError:
            pass
        if action == signal.SIGTERM:
            time.sleep(1)


def watchdog(pgid, live_fd, ready_fd, deadline, result_path):
    """Separate supervisor survives parent or checker interpreter death."""
    need(type(pgid) is int and pgid > 2 and type(live_fd) is int
         and type(ready_fd) is int and live_fd != ready_fd
         and math.isfinite(deadline) and time.monotonic() < deadline,
         'finite separate SDK watchdog required')
    need(stat.S_ISFIFO(os.fstat(live_fd).st_mode)
         and stat.S_ISFIFO(os.fstat(ready_fd).st_mode),
         'inherited watchdog pipes required')
    path = Path(result_path)
    need(path.is_absolute() and path.resolve(strict=False) == path
         and path.parent.is_dir() and not path.is_relative_to(ROOT),
         'private watchdog result path required')
    os.write(ready_fd, b'R')
    os.close(ready_fd)
    remaining = deadline - time.monotonic()
    readable, _, _ = select.select([live_fd], [], [], max(0, remaining))
    message = os.read(live_fd, 1) if readable else b''
    os.close(live_fd)
    reason = 'CLEAN_PARENT_RELEASE' if message == b'C' else (
        'PARENT_EOF' if readable and message == b'' else 'DEADLINE_OR_INVALID_RELEASE')
    if reason != 'CLEAN_PARENT_RELEASE':
        _kill_group(pgid)
    with path.open('x') as stream:
        json.dump({'schema': 'compact-runtime120-local-watchdog/v1',
                   'reason': reason, 'checkerGroup': pgid,
                   'qualified': False}, stream, sort_keys=True)
        stream.write('\n')
    return reason


def _checker_result(receipt, claim_pin, child_pid):
    """Bind a zero exit to the one child and its fixed passed checker report."""
    plan = receipt['plan']
    output, report = Path(plan['output']), Path(plan['report'])
    child = Path(str(output.with_name(output.name + '.go.claim')) + '.child')
    child_raw, child_pin = external(child, max_bytes=4096)
    need(decode(child_raw) == {'claimSHA256': claim_pin['sha256'],
                               'childPid': child_pid},
         'one signed-capability checker child claim required')
    need(output.is_dir() and not output.is_symlink(),
         'fixed checker output directory required')
    report_raw, report_pin = external(report, max_bytes=8 * 1024 * 1024)
    observed = decode(report_raw)
    need(receipt['case'] in preflight.CASES,
         'one explicit checker result case required')
    case = preflight.CASES[receipt['case']]
    owners = case['owners'] if 'owners' in case else [case['owner']]
    selected_rows = [row for row in candidate.historical._readable_rows()['entries']
                     if row['owner'] in owners]
    need(len(selected_rows) == len(owners)
         and {row['owner'] for row in selected_rows} == set(owners),
         'complete signed one-case readable owner rows required')
    selected = selected_rows[0]
    bindings = receipt['bindings']
    need(type(observed) is dict and observed.get('status') == 'passed'
         and ((observed.get('source') == selected['currentSource']['path'])
              if receipt['case'] not in (preflight.MAP_CASE, preflight.FIELD_CASE,
                                         preflight.TUPLE_CASE, preflight.UNIT_CASE,
                                         preflight.FOLD_CASE)
              else 'source' not in observed)
         and type(observed.get('commands')) is list and observed['commands']
         and type(observed.get('typescript')) is dict
         and type(observed.get('premises')) is dict
         and all(observed['premises'].get(row['currentSource']['path'])
                 == row['currentSource']['sha256'] for row in selected_rows)
         and observed['premises'].get(bindings['derivedChecker']['path'])
             == bindings['derivedChecker']['sha256']
         and observed['premises'].get(bindings['inputHelper']['path'])
             == bindings['inputHelper']['sha256']
         and observed['premises'].get(bindings['producer']['path'])
             == bindings['producer']['sha256']
         and observed['premises'].get(CODE)
             == candidate.physical._physical_file(CODE)[1]['sha256']
         and observed['premises'].get('Cargo.lock') == receipt['lockfile']['sha256']
         and observed.get('tools') == {
             receipt['compiler']['binary']['path']:
                 receipt['compiler']['binary']['sha256'],
             receipt['compiler']['scheme']['path']:
                 receipt['compiler']['scheme']['sha256']},
         'fixed one-case checker passed report or source/tool binding differs')
    if receipt['case'] == preflight.MAP_CASE:
        need(observed.get('rust_consumer_tests') == 8
             and observed['typescript'].get('changed_result_rejected') is True
             and set(observed.get('source_refusals', {}))
                 == {'pure_query', 'wrong_result'}
             and type(observed.get('compile_fail')) is dict
             and set(observed['compile_fail']) == {'wrong_type', 'double_execute'}
             and all(type(observed['compile_fail'][name]) is list
                     and observed['compile_fail'][name]
                     and set(observed['compile_fail'][name]) == {code}
                     for name, code in (('wrong_type', 'E0308'),
                                        ('double_execute', 'E0382'))),
             'original Map-size consumer and refusal accounting required')
    if receipt['case'] == preflight.FIELD_CASE:
        need(observed.get('rust_consumer_tests') == 1
             and observed.get('measured') == {'cases': 36, 'routes': 135,
                                               'replays': 56}
             and observed['typescript'].get('changed_result_rejected') is True
             and observed['typescript'].get('cases') == 36
             and set(observed.get('source_refusals', {})) == {
                 'pure_effect-rust', 'pure_effect-ts',
                 'missing_disclose-rust', 'missing_disclose-ts'}
             and observed['typescript'].get('library_report_controls', {}).get(
                 'unknown_missing_library_refused') is True
             and type(observed.get('compile_fail')) is dict
             and set(observed['compile_fail']) == {'wrong_type', 'double_execute'}
             and all(type(observed['compile_fail'][name]) is list
                     and observed['compile_fail'][name]
                     and set(observed['compile_fail'][name]) == {code}
                     for name, code in (('wrong_type', 'E0308'),
                                        ('double_execute', 'E0382'))),
             'original Field-return consumer and refusal accounting required')
    if receipt['case'] == preflight.TUPLE_CASE:
        need(observed.get('rust_consumer_tests') == 1
             and observed.get('measured') == {'cases': 42, 'routes': 159,
                                               'replays': 68}
             and observed['typescript'].get('cases') == 42
             and observed['typescript'].get(
                 'changed_result_components_rejected') == [0, 1]
             and observed['typescript'].get('library_report_controls', {}).get(
                 'unknown_missing_library_refused') is True
             and set(observed.get('source_refusals', {})) == {
                 name + '-' + target
                 for name in ('arity', 'narrow', 'pure_effect', 'missing_disclose')
                 for target in ('rust', 'ts')}
             and type(observed.get('compile_fail')) is dict
             and set(observed['compile_fail']) == {
                 'wrong_type', 'wrong_result', 'wrong_mixed_result',
                 'wrong_fold_vector', 'double_execute'}
             and all(type(observed['compile_fail'][name]) is list
                     and observed['compile_fail'][name]
                     and set(observed['compile_fail'][name]) == {code}
                     for name, code in (
                         ('wrong_type', 'E0308'), ('wrong_result', 'E0308'),
                         ('wrong_mixed_result', 'E0308'),
                         ('wrong_fold_vector', 'E0308'),
                         ('double_execute', 'E0382')))
             and {'consumer', 'consumer-clippy', 'kernel-library-names',
                  'unknown-library-refusal', 'changed-ts-result-0',
                  'changed-ts-result-1'} <= {
                      command.get('label') for command in observed['commands']
                      if type(command) is dict},
             'original Tuple-return consumer and refusal accounting required')
    if receipt['case'] == preflight.UNIT_CASE:
        admissions = observed.get('statement_source_admissions')
        required = {'statement_block', 'unit_trailing_conditional'}
        commands = {command.get('label') for command in observed['commands']
                    if type(command) is dict}
        need(observed.get('source_head') == receipt['source']['head']
             and observed.get('source_dirty') is False
             and observed.get('rust_consumer_tests') == 1
             and observed.get('measured') == {'cases': 95, 'routes': 344,
                                               'replays': 126}
             and observed['typescript'].get('cases') == 95
             and observed['typescript'].get('changed_result_rejected') is True
             and observed['typescript'].get('library_report_controls', {}).get(
                 'unknown_missing_library_refused') is True
             and set(observed.get('source_refusals', {})) == {
                 name + '-' + target
                 for name in ('pure_effect', 'missing_disclose')
                 for target in ('rust', 'ts')}
             and type(admissions) is dict and set(admissions) == required
             and all(type(admissions[name]) is dict
                     and set(admissions[name].get('generated_entries', {}))
                         == {'rust', 'ts'}
                     and admissions[name].get('rust_crate_compilation', {}).get(
                         'status') == 'passed'
                     and admissions[name]['rust_crate_compilation'].get(
                         'strict_clippy') == 'passed'
                     for name in required)
             and type(observed.get('compile_fail')) is dict
             and set(observed['compile_fail']) == {
                 'wrong_type', 'wrong_result', 'double_execute',
                 'wrong_statement_type', 'wrong_statement_result',
                 'double_execute_statement'}
             and all(observed['compile_fail'][name] == [code]
                     for name, code in (
                         ('wrong_type', 'E0308'), ('wrong_result', 'E0308'),
                         ('double_execute', 'E0382'),
                         ('wrong_statement_type', 'E0308'),
                         ('wrong_statement_result', 'E0308'),
                         ('double_execute_statement', 'E0382')))
             and {'consumer', 'consumer-clippy', 'generated-clippy',
                  'kernel-library-names', 'unknown-library-refusal',
                  'changed-ts-result'} <= commands
             and all({name + '-ts-source', name + '-rust-source',
                      name + '-cargo-check', name + '-clippy'} <= commands
                     for name in required),
             'original Unit initializer consumer and refusal accounting required')
    if receipt['case'] == preflight.FOLD_CASE:
        definitions_path = ('tools/compact-rust-backend/tests/direct_fold/'
                            'sources.json')
        definitions_body, definitions_pin = candidate.physical._physical_file(
            definitions_path)
        definitions = decode(definitions_body)
        names = [row['source'] for row in definitions]
        expected_names = {
            'direct', 'empty', 'helper', 'captured', 'guarded', 'ordered',
            'effectful-reducer', 'witness-reducer', 'multiple-inputs',
            'inline-effectful', 'owned', 'unit', 'multi-ordered',
            'inline-branch', 'single', 'empty-ordered', 'owned-capture',
            'shadow', 'shadow-effectful', 'counter-capture',
            'counter-local-capture',
        }
        need(type(definitions) is list and len(definitions) == 21
             and all(type(row) is dict and set(row) == {'source', 'alias'}
                     and type(row['source']) is str and type(row['alias']) is str
                     for row in definitions)
             and len(set(names)) == 21 and set(names) == expected_names
             and len({row['alias'] for row in definitions}) == 21
             and observed['premises'].get(definitions_path)
                 == definitions_pin['sha256'],
             'complete original direct-Fold 21-source definition set required')
        signed_names = {Path(row['originalSource']['path']).stem
                        for row in selected_rows}
        need(len(signed_names) == 10 and signed_names <= set(names)
             and len(observed.get('generated', {})) == 21
             and set(observed['generated']) == set(names),
             'ten signed direct-Fold owners and 21 generated sources required')
        legacy = observed.get('legacy')
        cohorts = legacy.get('measured_cohorts') if type(legacy) is dict else None
        expected_cohorts = {
            'legacy_empty_operand_failures': (8, 16, 2),
            'legacy_two_operand_failures': (8, 16, 1),
        }
        need(observed.get('rust_consumer_tests') == 50
             and observed['typescript'].get('stateful_cases') == 50
             and observed['typescript'].get('successes') == 37
             and observed['typescript'].get('refusals') == 13
             and observed['typescript'].get('changed_result_rejected') is True
             and observed['typescript'].get('library_report_controls', {}).get(
                 'unknown_missing_library_refused') is True
             and type(legacy) is dict and legacy.get('tests') == 2
             and legacy.get('cases') == 16
             and legacy.get('rust_route_executions') == 32
             and legacy.get('successful_recorded_replays') == 3
             and type(cohorts) is list and len(cohorts) == 2
             and {row['name']: (row['cases'], row['routes'], row['replays'])
                  for row in cohorts} == expected_cohorts
             and set(observed.get('source_refusals', {})) == {
                 name + '-' + target
                 for name in ('wrong_accumulator', 'wrong_length',
                              'pure_effect', 'missing_disclose')
                 for target in ('rust', 'ts')},
             'original direct-Fold consumer, legacy and source accounting required')
        expected_failures = {
            'wrong_counter_capture': 'E0308', 'wrong_capture': 'E0308',
            'wrong_second_length': 'E0308', 'wrong_unit_item': 'E0308',
            'bare_string': 'E0308', 'owned_reuse': 'E0382',
            'program_reuse': 'E0382', 'wrong_callback': 'E0053',
            'wrong_empty_witness': 'E0053',
        }
        failures = observed.get('compile_fail')
        commands = {row.get('label') for row in observed['commands']
                    if type(row) is dict}
        need(type(failures) is dict and set(failures) == set(expected_failures)
             and all(type(failures[name]) is list and failures[name]
                     and set(failures[name]) == {code}
                     for name, code in expected_failures.items())
             and {'typescript', 'kernel-library-names',
                  'unknown-library-refusal', 'resolve', 'consumer',
                  'legacy-consumer', 'consumer-clippy', 'changed-ts-result',
                  'render-legacy_empty', 'render-legacy_two'} <= commands
             and {'generate-' + name for name in names} <= commands
             and set(observed['source_refusals']) <= commands
             and set(expected_failures) <= commands,
             'original direct-Fold compile, command and refusal accounting required')
        generated_outputs = {}
        for name in names:
            manifest = observed['generated'][name]
            need(type(manifest) is dict and type(manifest.get('assets')) is dict,
                 'complete direct-Fold generated manifest required')
            generated_outputs[name] = {}
            for label, relative in (('rust', 'contract/lib.rs'),
                                    ('typescript', 'contract/index.js')):
                path = output / 'generated' / name / relative
                body, pin = external(path, max_bytes=32 * 1024 * 1024)
                need(body and manifest['assets'].get(relative) == pin['sha256'],
                     'direct-Fold generated Rust or TypeScript differs from checker manifest')
                generated_outputs[name][label] = pin
        return {'childClaim': child_pin, 'checkerReport': report_pin,
                'generatedRust': generated_outputs['captured']['rust'],
                'generatedTypeScript': generated_outputs['captured']['typescript'],
                'generatedOutputs': generated_outputs}
    rust = output / 'generated/contract/lib.rs'
    ts = output / 'generated/contract/index.js'
    rust_raw, rust_pin = external(rust, max_bytes=32 * 1024 * 1024)
    ts_raw, ts_pin = external(ts, max_bytes=32 * 1024 * 1024)
    need(rust_raw and ts_raw, 'generated Rust and TypeScript output required')
    return {'childClaim': child_pin, 'checkerReport': report_pin,
            'generatedRust': rust_pin, 'generatedTypeScript': ts_pin}


def execute(authority_path=None, receipt_path=None, go_path=None):
    """Consume one signed GO and supervise the sole non-proof SDK checker.

    This entry has no unsigned route. A failed launch consumes the fixed claim
    and retains its logs; neither a zero exit nor this receipt admits a proof.
    """
    need(all((authority_path, receipt_path, go_path)),
         'reviewed checker adapter and signed one-use GO required')
    need(threading.current_thread() is threading.main_thread(),
         'one-case SDK launcher requires the main thread for signal supervision')
    admission = inspect_signed(authority_path, receipt_path, go_path)
    receipt_raw, receipt_pin = external(receipt_path, max_bytes=1_000_000)
    need(receipt_pin == admission['preflight'],
         'preflight receipt changed after signed admission')
    receipt = receipts.load_receipt(receipt_path)
    need(receipt == decode(receipt_raw), 'preflight receipt changed before claim')
    receipts.verify(receipt)
    argv = receipt['plan']['argv']
    tools = receipt['tools']
    path = os.pathsep.join(dict.fromkeys((
        str(Path(tools['cargo']['path']).parent),
        str(Path(tools['node']['path']).parent),
        str(Path(tools['sha256sum']['path']).parent), '/usr/bin', '/bin')))
    need(shutil.which('cargo', path=path) == tools['cargo']['path']
         and shutil.which('node', path=path) == tools['node']['path']
         and shutil.which('sha256sum', path=path) == tools['sha256sum']['path'],
         'child Cargo/Node/sha256sum resolution differs from exact preflight')
    claim = Path(admission['claim'])
    output = Path(receipt['plan']['output'])
    report = Path(receipt['plan']['report'])
    target = Path(receipt['plan']['cargoTarget'])
    need(all(not path.exists() and not path.is_symlink()
             for path in (output, report, target, claim)),
         'planned output, Cargo target or GO claim already exists')
    go_raw, go_pin = external(go_path)
    go = decode(go_raw)
    need(go_pin == admission['go'] and time.time() <= go['expiresAt'],
         'GO changed or expired before claim')
    token = secrets.token_bytes(32)
    claim_body = {'schema': 'compact-runtime120-local-go-claim/v1',
                  'authoritySHA256': admission['authority']['sha256'],
                  'goSHA256': admission['go']['sha256'],
                  'preflightSHA256': receipt_pin['sha256'],
                  'nonce': go['nonce'], 'tokenSHA256': sha(token),
                  'parentPid': os.getpid(), 'startedAt': time.time()}
    log_out = Path(str(claim) + '.stdout')
    log_err = Path(str(claim) + '.stderr')
    result_path = Path(str(claim) + '.result.json')
    watchdog_out = Path(str(claim) + '.watchdog.stdout')
    watchdog_err = Path(str(claim) + '.watchdog.stderr')
    watchdog_result = Path(str(claim) + '.watchdog.json')
    need('HOME' in os.environ
         and all(not path.exists() and not path.is_symlink()
                 for path in (log_out, log_err, result_path,
                              watchdog_out, watchdog_err, watchdog_result)),
         'fresh private launch logs and HOME required before GO claim')
    child_env = {
        'HOME': os.environ['HOME'], 'PATH': path,
        'LANG': 'C', 'LC_ALL': 'C',
        'RUSTUP_TOOLCHAIN': '1.99.0',
        'COMPACTC_SCHEME': receipt['plan']['environment']['COMPACTC_SCHEME'],
        'CARGO_TARGET_DIR': str(target), 'CARGO_BUILD_JOBS': '2',
        'CARGO_INCREMENTAL': '0', 'PYTHONDONTWRITEBYTECODE': '1',
        'RUNTIME120_LOCAL_AUTHORITY': str(authority_path),
        'RUNTIME120_LOCAL_PREFLIGHT': str(receipt_path),
        'RUNTIME120_LOCAL_GO': str(go_path),
        'RUNTIME120_LOCAL_CLAIM': str(claim),
    }
    if 'TMPDIR' in os.environ:
        child_env['TMPDIR'] = os.environ['TMPDIR']
    claim_pin = _claim_once(claim, claim_body)
    result = {'schema': 'compact-runtime120-local-sdk-launch-result/v1',
              'status': 'INCOMPLETE', 'claim': claim_pin,
              'authoritySHA256': admission['authority']['sha256'],
              'goSHA256': admission['go']['sha256'],
              'preflightSHA256': receipt_pin['sha256'],
              'output': str(output), 'report': str(report),
              'stdout': str(log_out), 'stderr': str(log_err),
              'watchdogResult': str(watchdog_result),
              'sdkCheckerExit': None, 'timedOut': False,
              'qualified': False, 'proofExecuted': False}
    token_read = token_write = live_read = live_write = None
    ready_read = ready_write = None
    process = supervisor = None
    previous_term = signal.getsignal(signal.SIGTERM)
    def interrupted(signum, _frame):
        raise InterruptedError('parent received signal ' + str(signum))
    signal.signal(signal.SIGTERM, interrupted)
    try:
        token_read, token_write = os.pipe()
        live_read, live_write = os.pipe()
        ready_read, ready_write = os.pipe()
        child_env['RUNTIME120_LOCAL_CAP_FD'] = str(token_read)
        with log_out.open('xb') as stdout, log_err.open('xb') as stderr:
            process = subprocess.Popen(argv, cwd=ROOT, env=child_env,
                                       stdout=stdout, stderr=stderr,
                                       pass_fds=(token_read,), start_new_session=True)
        os.close(token_read)
        token_read = None
        deadline = time.monotonic() + admission['maxSeconds']
        watchdog_env = dict(child_env)
        watchdog_env.pop('RUNTIME120_LOCAL_CAP_FD')
        with watchdog_out.open('xb') as stdout, watchdog_err.open('xb') as stderr:
            supervisor = subprocess.Popen([
                tools['python']['path'], '-B', str(ROOT / CODE),
                '--watchdog', '--pgid', str(process.pid),
                '--live-fd', str(live_read), '--ready-fd', str(ready_write),
                '--deadline', str(deadline), '--watchdog-result', str(watchdog_result)],
                cwd=ROOT, env=watchdog_env, stdout=stdout, stderr=stderr,
                pass_fds=(live_read, ready_write), start_new_session=True)
        os.close(live_read)
        live_read = None
        os.close(ready_write)
        ready_write = None
        ready, _, _ = select.select([ready_read], [], [],
                                    min(10, max(0, deadline - time.monotonic())))
        need(ready and os.read(ready_read, 1) == b'R'
             and supervisor.poll() is None,
             'separate watchdog did not arm before checker token release')
        os.close(ready_read)
        ready_read = None
        os.write(token_write, token)
        os.close(token_write)
        token_write = None
        while process.poll() is None:
            need(supervisor.poll() is None,
                 'separate watchdog exited while checker remained active')
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                result['timedOut'] = True
                break
            try:
                process.wait(timeout=min(1, remaining))
            except subprocess.TimeoutExpired:
                pass
        result['sdkCheckerExit'] = process.poll()
        result['status'] = ('SDK_CHECKER_EXITED_0_UNQUALIFIED'
                            if result['sdkCheckerExit'] == 0 and not result['timedOut']
                            else 'SDK_CHECKER_FAILED_RETAINED')
    except BaseException as error:
        result['status'] = 'SDK_LAUNCH_FAILED_RETAINED'
        result['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        signal.signal(signal.SIGTERM, previous_term)
        if process is not None:
            _kill_group(process.pid)
            try:
                result['sdkCheckerExit'] = process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                result['status'] = 'SDK_REAP_FAILED_RETAINED'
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
                result['status'] = 'SDK_WATCHDOG_FAILED_RETAINED'
            if result['watchdogExit'] != 0:
                result['status'] = 'SDK_WATCHDOG_FAILED_RETAINED'
            try:
                watchdog_body, _ = external(watchdog_result)
                watchdog_row = decode(watchdog_body)
                need(type(watchdog_row) is dict and watchdog_row == {
                    'schema': 'compact-runtime120-local-watchdog/v1',
                    'reason': watchdog_row.get('reason'),
                    'checkerGroup': process.pid,
                    'qualified': False,
                } and watchdog_row['reason'] in (
                    'CLEAN_PARENT_RELEASE', 'PARENT_EOF',
                    'DEADLINE_OR_INVALID_RELEASE'),
                    'bounded watchdog result differs')
                result['watchdogReason'] = watchdog_row['reason']
                if watchdog_row['reason'] != 'CLEAN_PARENT_RELEASE':
                    result['status'] = 'SDK_WATCHDOG_TRIGGERED_RETAINED'
            except (OSError, ValueError) as error:
                result['watchdogError'] = type(error).__name__ + ': ' + str(error)
                result['status'] = 'SDK_WATCHDOG_FAILED_RETAINED'
        if result['status'] == 'SDK_CHECKER_EXITED_0_UNQUALIFIED':
            try:
                result['checkerBinding'] = _checker_result(
                    receipt, claim_pin, process.pid)
            except (OSError, ValueError, KeyError) as error:
                result['checkerBindingError'] = type(error).__name__ + ': ' + str(error)
                result['status'] = 'SDK_EXIT_0_UNVERIFIED_RETAINED'
        with result_path.open('x') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
    need(result['status'] == 'SDK_CHECKER_EXITED_0_UNQUALIFIED',
         'one-case SDK checker did not complete; retain claim and result evidence')
    return result


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--watchdog':
        parser = argparse.ArgumentParser(description='Local one-case SDK watchdog')
        parser.add_argument('--watchdog', action='store_true', required=True)
        parser.add_argument('--pgid', type=int, required=True)
        parser.add_argument('--live-fd', type=int, required=True)
        parser.add_argument('--ready-fd', type=int, required=True)
        parser.add_argument('--deadline', type=float, required=True)
        parser.add_argument('--watchdog-result', type=Path, required=True)
        args = parser.parse_args()
        print(watchdog(args.pgid, args.live_fd, args.ready_fd,
                       args.deadline, args.watchdog_result))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authority', type=Path, required=True)
    parser.add_argument('--preflight', type=Path, required=True)
    parser.add_argument('--go', type=Path, required=True)
    args = parser.parse_args()
    result = execute(args.authority, args.preflight, args.go)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
