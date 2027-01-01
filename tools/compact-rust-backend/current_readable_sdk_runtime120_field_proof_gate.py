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

"""Field proof authority and one-use launcher; no grant is bundled."""

import sys

# A CLI admission must reject local bytecode before importing any local module.
# -B prevents writes, but Python can still read an existing __pycache__ file.
if __name__ == '__main__' and sys.pycache_prefix != '/dev/null':
    raise SystemExit('Field proof gate requires pycache_prefix=/dev/null')

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess

import current_readable_raw_v3_selector as signatures
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_field_proof_preflight as preflight
import current_readable_sdk_runtime120_proof_grant_core as core
import current_readable_sdk_runtime120_execution_gate as primitives

ROOT = candidate.ROOT
CODE = 'tools/compact-rust-backend/current_readable_sdk_runtime120_field_proof_gate.py'
CASE = preflight.CASE
PROFILE = preflight.PROFILE
PROOF_EPOCH = preflight.PROOF_EPOCH
GRANT = preflight.GRANT
AUTHORITY_SCHEMA = preflight.AUTHORITY_SCHEMA
GO_SCHEMA = preflight.GO_SCHEMA
PLATFORM = 'Darwin/arm64'
MAX_SECONDS = preflight.MAX_SECONDS
COMMAND = preflight.BUILD_ADMISSION_COMMAND
ENV = ('RUNTIME120_FIELD_PROOF_AUTHORITY',
       'RUNTIME120_FIELD_PROOF_PREFLIGHT',
       'RUNTIME120_FIELD_PROOF_GO',
       'RUNTIME120_FIELD_PROOF_CLAIM',
       'RUNTIME120_FIELD_PROOF_CAP_FD')
CLAIM_SCHEMA = 'compact-runtime120-field-return-wrappers-proof-claim/v1'
CHILD_SCHEMA = 'compact-runtime120-field-return-wrappers-proof-child/v1'
BUILD_SCHEMA = 'compact-runtime120-field-return-wrappers-build-admission/v1'
RUNNER_SCHEMA = 'compact-runtime120-field-return-wrappers-runner-admission/v1'
RESULT_SCHEMA = 'compact-runtime120-field-return-wrappers-proof-launch-result/v1'
UNSIGNED_STATUS = 'UNSIGNED_FIELD_PROOF_CANDIDATE_ONLY'
SIGNED_STATUS = 'SIGNED_FIELD_PROOF_GO_PREFLIGHT_ONLY'
CLAIMED_STATUS = 'CLAIMED_FIELD_PROOF_GO_PREFLIGHT_ONLY'
AUDIT_PENDING_STATUS = 'ORIGINAL_FIELD_PROOF_CHECKER_EXITED_0_AUDIT_PENDING'
AUTHORITY_EXCLUDED = ['LITERAL_VECTOR_PROOF', 'VALUED_VECTOR_PROOF',
                      'MAP_PROOF', 'DIRECT_FOLD_PROOF', 'PR831_PROOF',
                      'SOURCE430', 'PUBLIC_ENTRYPOINT',
                      'TWO_CONTRACT_FINALIZATION', 'NATIVE_LINUX_INTEGRATION',
                      'READABLE16_COHORT_COMPLETE']
MODES = {'field': ('generated', 'changed-ir'),
         'verify': ('generated',), 'material': ('generated',)}

need = core.need
external = core.external
decode = core.decode


def checked_receipt(path, *, before_execution):
    """Recompute immutable source and tool pins before and during the run."""
    body, pin = external(path, max_bytes=1_000_000)
    value = decode(body)
    need(type(value) is dict and value.get('schema') == preflight.SCHEMA
         and value.get('status') == preflight.STATUS
         and value.get('case') == CASE
         and value.get('owner') == preflight.OWNER
         and value.get('profile') == PROFILE
         and value.get('proofEpoch') == PROOF_EPOCH
         and value.get('grantSchemaPlanned') == AUTHORITY_SCHEMA
         and value.get('goSchemaPlanned') == GO_SCHEMA
         and value.get('grantPlanned') == GRANT
         and value.get('buildAdmissionCommandPlanned') == COMMAND
         and value.get('platform') == PLATFORM
         and all(value.get(key) is False for key in (
             'proofGrantIssued', 'goIssued', 'runnerBuilt', 'proofExecuted',
             'fundedApplicationQualified')),
         'exact unarmed Field proof preflight required')
    need(value['source'] == preflight.source_state()
         and value['bindings'] == preflight._source_paths()
         and value['fieldOwnerPins'] == preflight._owner_pins()
         and value['sourceCounts'] == {
             'runtimeInputPaths': 838, 'runtimeSources': 120,
             'originalGoldens': 108,
             'runtimeInputAggregateSHA256': preflight.source_helper.sources.INPUT_AGGREGATE_SHA256,
             'goldenAggregateSHA256': candidate.GOLDEN_AGGREGATE},
         'proof preflight source, runtime or original golden pins differ')
    plan = value['plan']
    need(value['notQualifiedFor'] == preflight.EXCLUDED
         and set(plan) == {'argv', 'auditArgv', 'output', 'cargoTarget', 'maxSeconds',
                           'minimumFreeBytes', 'environment',
                           'expectedCommands', 'expectedCallProofs',
                           'expectedCalls', 'expectedGeometry'}
         and plan['expectedCommands'] == 14
         and plan['expectedCallProofs'] == 2
         and plan['expectedCalls'] == [{'key': 5, 'before': 1, 'after': 1},
                                       {'key': 6, 'before': 1, 'after': 2}]
         and plan['expectedGeometry'] == {
             'inferred': {'k': 7, 'rows': 61},
             'allModels': {'checked': [9, 77], 'explicit': [7, 61],
                           'inferred': [7, 61], 'nested': [7, 98],
                           'ordered': [7, 65]}}
         and plan['maxSeconds'] == MAX_SECONDS
         and plan['minimumFreeBytes'] == preflight.MIN_FREE_BYTES
         and plan['environment'] == {
             'MIDNIGHT_PP': value['parameters']['directory'],
             'RUSTUP_TOOLCHAIN': '1.99.0',
             'COMPACTC_SCHEME': value['tools']['scheme']['path'],
             'CARGO_TARGET_DIR': plan['cargoTarget'],
             'MIDNIGHT_PROOF_SERVER': 'ABSENT',
             'LD_LIBRARY_PATH': 'ABSENT'},
         'fixed Field wrapper proof plan differs')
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
        'directory': value['parameters']['directory'],
        'k': 7,
        'lockedK7': preflight.verified_k7(value['parameters']['directory'])},
         'locked Field k7 SRS differs')
    tools = value['tools']
    need(Path(sys.executable).resolve(strict=True)
             == Path(tools['rust']['python']['path']).resolve(strict=True)
         and all(tools[name] == preflight.sdk_preflight.pin(tools[name]['path'])
             for name in ('compiler', 'scheme', 'zkir'))
         and tools['zkirVersion'] == 'midnight-zkir 3.2.0'
         and tools['recipe'] == preflight.provenance.compiler_recipe_identity(
             Path(tools['recipe']['path']), value['source'],
             Path(tools['compiler']['path']), Path(tools['scheme']['path']))
         and all(tools['rust'][name] == preflight.sdk_preflight.pin(
             tools['rust'][name]['path']) for name in
             ('python', 'cargo', 'rustc', 'sha256sum'))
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
            '--readable-sdk', '--readable-sdk-profile', PROFILE,
            '--compiler', tools['compiler']['path'],
            '--zkir', tools['zkir']['path'],
            '--target-dir', plan['cargoTarget'], '--output', plan['output']]
    need(plan['argv'] == argv and '--only' not in argv,
         'unfiltered Field wrapper proof checker argv differs')
    need(plan['auditArgv'] == [tools['rust']['python']['path'], '-B', '-X',
                              'pycache_prefix=/dev/null',
                              str(ROOT / 'tools/compact-rust-backend/audit_field_return_wrappers_runtime120_proof.py'),
                              '--output', plan['output'],
                              '--expected-head', value['source']['head'],
                              '--parameter-cache', value['parameters']['directory'],
                              '--expected-target-dir', plan['cargoTarget']],
         'strict Field proof auditor must bind signed Cargo target')
    if before_execution:
        need(preflight.snapshot(
            tools['compiler']['path'], tools['recipe']['path'],
            tools['zkir']['path'], value['parameters']['directory'],
            plan['output'], plan['cargoTarget']) == value,
             'fresh proof preflight recomputation differs')
    return value, pin


def authority(subject, receipt_path, *, before_execution):
    need(platform.system() + '/' + platform.machine() == PLATFORM,
         'Field proof authority is Darwin arm64 only')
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
         and subject['case'] == CASE
         and subject['profile'] == PROFILE
         and subject['proofEpoch'] == PROOF_EPOCH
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
         'signed Field authority differs from exact preflight')
    parent_path = Path(plan['output']).parent
    parent = parent_path.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.getuid()
         and stat.S_IMODE(parent.st_mode) == 0o700,
         'proof output parent must be private and owned')
    need(shutil.disk_usage(parent_path).free >= preflight.MIN_FREE_BYTES
         and shutil.disk_usage(Path(plan['cargoTarget']).parent).free
             >= preflight.MIN_FREE_BYTES,
         'proof destination budget below 50 GiB')
    return receipt, receipt_pin


def check_checker_receipt(observed, source_head):
    need(type(observed) is dict and observed.get('status') == 'passed'
         and observed.get('format') == 'compact-field-return-wrappers-proof-gate/v2'
         and observed.get('source_head') == source_head
         and observed.get('source_dirty') is False
         and observed.get('constructor_execution_proved') is False
         and observed.get('full_integration_acceptance') == 'OPEN'
         and type(observed.get('commands')) is list
         and len(observed['commands']) == 14
         and observed.get('scope') ==
             'two source-bound functional-derived call proofs and default-strict funded local transactions'
         and observed.get('models') == {
             name: {'k': geometry[0], 'rows': geometry[1], 'selected': name == 'inferred'}
             for name, geometry in {'checked': (9, 77), 'explicit': (7, 61),
                                    'inferred': (7, 61), 'nested': (7, 98),
                                    'ordered': (7, 65)}.items()}
         and observed.get('keygen') == [{
             'mode': 'fresh direct native', 'circuit': 'inferred', 'k': 7, 'rows': 61}],
         'original Field checker receipt differs')
    result = observed.get('proof_result')
    refusal = observed.get('changed_ir_refusal')
    need(type(result) is dict and type(refusal) is dict
         and result.get('format') == 'compact-field-return-wrappers-proof/v2'
         and result.get('status') == 'passed'
         and result.get('constructor_execution_proved') is False
         and result.get('unselected_branch_proved') is False
         and [row.get('key') for row in result.get('calls', [])] == [5, 6]
         and [row.get('before') for row in result['calls']] == [1, 1]
         and [row.get('after') for row in result['calls']] == [1, 2]
         and all(type(row.get('proof_bytes')) is int and row['proof_bytes'] > 0
                 and type(row.get('transaction_proof_bytes')) is int
                 and row['transaction_proof_bytes'] > 0
                 and row.get('transaction_proof_version') == 3
                 and row.get('positive_fee_dust_spends') == 1
                 and row.get('changed_result_same_geometry') is True
                 and row.get('strict_application') == 'default'
                 and row.get('replay_refusal') == 'IntentAlreadyExists'
                 and row.get('replay_unchanged') is True
                 and row.get('changed_binding_rejected') is True
                 and row.get('changed_result_rejected') is True
                 for row in result['calls'])
         and type(refusal.get('exit_code')) is int
         and refusal['exit_code'] != 0
         and refusal.get('before_keys_or_state') is True,
         'original two-call Field proof/application/refusal receipt differs')


def _case():
    return sys.modules[__name__]


def inspect_unsigned(authority_path, receipt_path):
    return core.inspect_unsigned(_case(), authority_path, receipt_path)


def inspect_signed(authority_path, receipt_path, go_path, *,
                   claim_state='absent', now=None):
    return core.inspect_signed(_case(), authority_path, receipt_path, go_path,
                               claim_state=claim_state, now=now)


def claimed_child(admission, go_path, claim_path):
    return core.claimed_child(_case(), admission, go_path, claim_path)


def verify_build_grant(authority_path, receipt_path, go_path, claim_path):
    return core.verify_build_grant(_case(), authority_path, receipt_path,
                                   go_path, claim_path)


def verify_runner_grant(authority_path, receipt_path, go_path, claim_path,
                        mode, generated):
    return core.verify_runner_grant(_case(), authority_path, receipt_path,
                                    go_path, claim_path, mode, generated)


def execute(authority_path, receipt_path, go_path):
    return core.execute(_case(), authority_path, receipt_path, go_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command')
    build = sub.add_parser(COMMAND)
    for argument in ('authority', 'preflight', 'go', 'claim'):
        build.add_argument('--' + argument, required=True)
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
