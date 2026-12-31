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

"""Unarmed runtime120 projection for the historical readable16 SDK inputs.

This module validates the exact 836 historical runtime input paths after the
three already accepted PR831 successors, then the two runtime120 replacements
and two additions. Checker-facing APIs require the signed one-case local GO,
an inherited capability pipe and a persistent child claim; direct calls refuse.
"""

import hashlib
import json
import os
from pathlib import Path
import stat
import time

import current_extended_sources as historical
import current_readable_raw as raw
import current_readable_raw_runtime_view as view
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_policy as policy

ROOT = candidate.ROOT
PR831_CHANGED = frozenset((
    'runtime-rs/Cargo.toml', 'runtime-rs/compatibility.json',
    'runtime-rs/src/secp256r1_recovery.rs',
))
RUNTIME120_CHANGED = frozenset((
    'runtime-rs/src/recording.rs', 'runtime-rs/src/transaction.rs',
))
RUNTIME120_ADDED = frozenset((
    'runtime-rs/src/recording/external_call.rs',
    'runtime-rs/src/transaction/external_call.rs',
))
INPUT_AGGREGATE_SHA256 = '0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0'
MIXED_MARKERS = (*candidate.MIXED_MARKERS,
                 'COMPACT_RUNTIME120_READABLE_SDK_EPOCH')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def _pin_map(pins, size, role):
    need(type(pins) is list and len(pins) == size
         and all(type(pin) is dict
                 and set(pin) == {'path', 'bytes', 'sha256', 'mode'}
                 and type(pin['path']) is str for pin in pins),
         'complete ordinary ' + role + ' pin roster required')
    result = {pin['path']: pin for pin in pins}
    need(len(result) == size, 'duplicate ' + role + ' input path')
    return result


def _project_runtime_inputs():
    """Return a private 838-pin projection, without selecting an SDK owner."""
    table = historical._readable_rows()
    historical_pins = _pin_map(table['runtime'], 836, 'historical readable')
    accepted = raw._active_view()
    pr831 = _pin_map(accepted['familySDK']['sharedMetadata']['runtimePins'],
                     118, 'PR831 current runtime')
    need(set(pr831) <= set(historical_pins)
         and {path for path in pr831 if pr831[path] != historical_pins[path]}
             == PR831_CHANGED == historical.PR831_RUNTIME_SUCCESSORS,
         'only three accepted PR831 runtime successors required')
    projected = view.validate(view.load_manifest())
    need(projected['status'] == 'UNARMED_DATA_REVIEWED'
         and projected['counts']['compilerSources'] == 69
         and projected['counts']['runtimeSources'] == 120
         and projected['counts']['contextSources'] == 189
         and all(projected[key] is False for key in (
             'qualified', 'rawSelectorArmed', 'source430Issued',
             'proofExecuted', 'nativeLinuxQualified')),
         'unarmed current 69+120 source view required')
    current = _pin_map(projected['table']['familySDK']['sharedMetadata']['runtimePins'],
                       120, 'runtime120 current')
    need(set(current) - set(pr831) == RUNTIME120_ADDED
         and set(pr831) <= set(current)
         and {path for path in pr831 if current[path] != pr831[path]}
             == RUNTIME120_CHANGED
         and len(pr831) - len(RUNTIME120_CHANGED) == 116,
         'only two runtime120 replacements and two additions allowed')
    selected = dict(historical_pins)
    selected.update(pr831)
    selected.update(current)
    need(len(selected) == 838
         and set(selected) == set(historical_pins) | RUNTIME120_ADDED,
         'complete 838 runtime input paths required')
    rows = [selected[path] for path in sorted(selected)]
    aggregate = hashlib.sha256(json.dumps(
        rows, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    need(aggregate == INPUT_AGGREGATE_SHA256,
         'exact runtime120 readable input aggregate differs')
    for pin in rows:
        candidate.physical._physical(pin)
    return rows, table, projected


def inspect_unarmed(environment=None):
    """Authenticate data and signed goldens without returning SDK input paths."""
    env = os.environ if environment is None else environment
    need(not any(key in env for key in MIXED_MARKERS)
         and not any(key.startswith('COMPACT_VECTOR_QUALIFICATION_') for key in env),
         'mixed runtime120 readable source environment refused')
    need(ROOT == historical.ROOT == raw.ROOT,
         'historical and runtime120 source roots differ')
    subject_pin, signature_pin, subject = policy._signed_context(env)
    need(subject['grant'] == policy.GRANT
         and subject['auditedGoldenAggregateSHA256'] == candidate.GOLDEN_AGGREGATE
         and subject['counts']['originalGoldens'] == 108
         and subject['counts']['compilerSources'] == 69
         and subject['counts']['runtimeSources'] == 120,
         'signed original readable golden expectations required')
    rows, table, projected = _project_runtime_inputs()
    goldens = candidate._golden_entries(table)
    need(len(goldens) == 108
         and hashlib.sha256(json.dumps(goldens, separators=(',', ':')).encode()).hexdigest()
             == subject['auditedGoldenAggregateSHA256'],
         'signed 108 original whole-file goldens differ')
    need(subject_pin == candidate.physical._physical_file(policy.AUTHORITY)[1]
         and signature_pin == candidate.physical._physical_file(policy.SIGNATURE)[1],
         'signed runtime120 golden policy changed during source validation')
    return {'status': 'UNARMED_SOURCE_INPUTS_ONLY',
            'sourceCommit': projected['checkedHead'],
            'historicalInputPaths': 836, 'pr831OverlappingPaths': 118,
            'pr831ChangedFromHistorical': 3,
            'runtime120UnchangedOverlaps': 116,
            'runtime120ChangedOverlaps': 2,
            'runtime120AddedPaths': 2,
            'runtimeInputPaths': len(rows),
            'runtimeInputAggregateSHA256': INPUT_AGGREGATE_SHA256,
            'compilerSources': 69, 'runtimeSources': 120,
            'readableOwners': 16, 'originalGoldens': len(goldens),
            'qualified': False, 'readableSdkSelected': False,
            'sdkExecuted': False, 'source430Issued': False,
            'proofExecuted': False}


_CAPABILITY = None
_CAPABILITY_PID = None
_LOCATORS = ('RUNTIME120_LOCAL_AUTHORITY', 'RUNTIME120_LOCAL_PREFLIGHT',
             'RUNTIME120_LOCAL_GO', 'RUNTIME120_LOCAL_CLAIM',
             'RUNTIME120_LOCAL_CAP_FD')
CASE_OWNERS = {
    'constant-vector-projection': 'constant-vector-projection-source',
    'constant-valued-vector-indices': 'constant-valued-vector-indices-source',
    'map-size-expression': 'map-size-expression-source',
    'field-return-wrappers': 'field-return-wrappers-source',
    'tuple-return-wrappers': 'tuple-return-wrappers-source',
    'unit-mutation-initializers': 'unit-mutation-initializers-source',
    'direct-fold': tuple(owner for owner in historical.READABLE_OWNERS
                         if owner.startswith('direct-fold-')),
}
CASE_GOLDENS = {'constant-vector-projection': 7,
                'constant-valued-vector-indices': 7,
                'map-size-expression': 10,
                'field-return-wrappers': 7,
                'tuple-return-wrappers': 10,
                'unit-mutation-initializers': 17,
                'direct-fold': 50}


def _case_rows(case):
    need(case in CASE_OWNERS, 'only signed one-case readable source is granted')
    owners = CASE_OWNERS[case]
    owners = (owners,) if type(owners) is str else owners
    need(type(owners) is tuple and len(owners) == (10 if case == 'direct-fold' else 1),
         'complete signed one-case readable owner set required')
    rows = [row for row in historical._readable_rows()['entries']
            if row['owner'] in owners]
    need(len(rows) == len(owners) and {row['owner'] for row in rows} == set(owners),
         'complete signed one-case readable owner set required')
    return rows


def _capability():
    """Accept only the one signed, claimed child with an inherited pipe FD."""
    global _CAPABILITY, _CAPABILITY_PID
    if _CAPABILITY is not None:
        need(_CAPABILITY_PID == os.getpid(), 'runtime120 capability cannot cross a fork')
        return _CAPABILITY
    env = os.environ
    ci_keys = {key for key in env if key.startswith('RUNTIME120_CI_')}
    if ci_keys:
        need(ci_keys == {'RUNTIME120_CI_POLICY', 'RUNTIME120_CI_SESSION',
                         'RUNTIME120_CI_CLAIM', 'RUNTIME120_CI_CAP_FD'}
             and not any(key.startswith('RUNTIME120_') and key not in ci_keys
                     for key in env)
             and not any(key in env for key in MIXED_MARKERS)
             and not any(key.startswith('COMPACT_VECTOR_QUALIFICATION_') for key in env),
             'mixed runtime120 SDK-execution grants refused')
        import pr841_runtime120_ci_entry as ci
        admitted = ci.verify_child('sdk', None)
        need(type(admitted) is dict and admitted.get('case') in CASE_OWNERS,
             'finite runtime120 CI SDK case required')
        _CAPABILITY, _CAPABILITY_PID = admitted, os.getpid()
        return _CAPABILITY
    need(all(env.get(key) for key in _LOCATORS)
         and not any(key in env for key in MIXED_MARKERS)
         and not any(key.startswith('COMPACT_VECTOR_QUALIFICATION_') for key in env),
         'separate signed runtime120 SDK-execution grant required')
    import current_readable_sdk_runtime120_execution_gate as gate
    admission = gate.inspect_signed(env[_LOCATORS[0]], env[_LOCATORS[1]],
                                    env[_LOCATORS[2]], claim_state='present')
    claim_path = Path(env[_LOCATORS[3]])
    need(claim_path == Path(admission['claim']),
         'runtime120 child claim locator differs from signed GO')
    claim_raw, claim_pin = gate.external(claim_path)
    claim = gate.decode(claim_raw)
    go_raw, go_pin = gate.external(env[_LOCATORS[2]])
    go = gate.decode(go_raw)
    need(type(claim) is dict and set(claim) == {
        'schema', 'authoritySHA256', 'goSHA256', 'preflightSHA256',
        'nonce', 'tokenSHA256', 'parentPid', 'startedAt'}
         and claim['schema'] == 'compact-runtime120-local-go-claim/v1'
         and claim['authoritySHA256'] == admission['authority']['sha256']
         and claim['goSHA256'] == admission['go']['sha256'] == go_pin['sha256']
         and claim['preflightSHA256'] == admission['preflight']['sha256']
         and claim['nonce'] == go['nonce']
         and type(claim['parentPid']) is int
         and claim['parentPid'] == os.getppid()
         and type(claim['startedAt']) in (int, float)
         and go['issuedAt'] <= claim['startedAt'] <= min(go['expiresAt'], time.time()),
         'runtime120 child claim differs from signed one-use GO')
    fd_text = env[_LOCATORS[4]]
    need(fd_text.isdecimal() and 2 < int(fd_text) < 1024,
         'inherited runtime120 capability pipe required')
    fd = int(fd_text)
    need(stat.S_ISFIFO(os.fstat(fd).st_mode),
         'inherited runtime120 capability pipe required')
    try:
        token = os.read(fd, 33)
    finally:
        os.close(fd)
    need(len(token) == 32 and hashlib.sha256(token).hexdigest()
         == claim['tokenSHA256'],
         'runtime120 capability pipe token differs from claimed GO')
    child = Path(str(claim_path) + '.child')
    gate._claim_once(child, {'claimSHA256': claim_pin['sha256'],
                             'childPid': os.getpid()})
    _CAPABILITY = {'claim': claim_pin, 'go': go_pin,
                   'case': admission['case'],
                   'sourceHead': gate.receipts._source()['head']}
    _CAPABILITY_PID = os.getpid()
    return _CAPABILITY


def readable_sdk_profile(*args, **kwargs):
    _capability()
    need(len(args) <= 2 and set(kwargs) <= {'readable_sdk', 'profile'},
         'explicit runtime120 readable profile required')
    readable_sdk = args[0] if args else kwargs.get('readable_sdk')
    profile = args[1] if len(args) == 2 else kwargs.get('profile')
    need(readable_sdk is True and profile == 'runtime120-readable16-v1',
         'explicit runtime120 readable profile required')
    return profile


def current_environment(*args, **kwargs):
    _capability()
    need(len(args) == 1 and set(kwargs) <= {'readable_sdk', 'readable_profile'},
         'explicit runtime120 readable environment required')
    environment = args[0]
    readable_sdk = kwargs.get('readable_sdk', False)
    readable_profile = kwargs.get('readable_profile')
    need(readable_sdk is True and readable_profile == 'runtime120-readable16-v1'
         and type(environment) is dict,
         'explicit runtime120 readable environment required')
    markers = ('COMPACT_EXTENDED_API_SOURCE_EPOCH',
               'COMPACT_EXTENDED_READABLE_SDK_EPOCH',
               historical.PROFILE_MARKER, 'COMPACT_RUNTIME120_READABLE_SDK_EPOCH')
    need(not any(key in environment for key in markers),
         'mixed inherited runtime120 readable epoch refused')
    inspect_unarmed(os.environ)
    environment.update({markers[0]: historical.TABLE_SHA256,
                        markers[1]: historical.READABLE_TABLE_SHA256,
                        markers[2]: readable_profile,
                        markers[3]: INPUT_AGGREGATE_SHA256})
    return INPUT_AGGREGATE_SHA256


def inputs(*, readable_sdk=False, readable_profile=None):
    _capability()
    need(readable_sdk is True and readable_profile == 'runtime120-readable16-v1',
         'explicit runtime120 readable inputs required')
    rows, table, _ = _project_runtime_inputs()
    # The historical PR831 helper's full _table() walks its old runtime pins,
    # which are intentionally replaced in this cohort. Retain its static
    # sources/artifacts without asking it to re-admit stale runtime bytes.
    retained = historical.inputs(readable_sdk=False)
    companions = [historical.READABLE_TABLE,
                  historical._checked(historical.PR831_AUTHORITY),
                  historical._checked(historical.PR831_HELPER),
                  historical._checked(raw.DATA_REVIEW_PIN),
                  historical._checked(raw.CAPTURE_DATA_PIN), raw.TABLE]
    companions.extend(historical._checked(pin) for pin in table['provenance'])
    companions.extend(historical._checked(row[key]) for row in table['entries']
                      for key in ('sdkManifest', 'sdkLibrary'))
    companions.extend(historical._checked(pair[key]) for row in table['entries']
                      for pair in row['artifacts'] for key in ('original', 'readable'))
    current = [ROOT / path for path in (
        policy.AUTHORITY, policy.SIGNATURE,
        'tools/compact-rust-backend/current_readable_sdk_runtime120_candidate.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_policy.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_actor.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_execution_gate.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_toolchain_preflight.py',
        'tools/compact-rust-backend/verify_current_readable_sdk_runtime120_preflight.py',
        'tools/compact-rust-backend/check_map_size_expression_runtime120.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_map_derivation.py',
        'tools/compact-rust-backend/check_field_return_wrappers_runtime120.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_field_derivation.py',
        'tools/compact-rust-backend/check_tuple_return_wrappers_runtime120.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_tuple_derivation.py',
        'tools/compact-rust-backend/check_unit_mutation_initializers_runtime120.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_unit_derivation.py',
        'tools/compact-rust-backend/check_direct_fold_runtime120.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_direct_fold_derivation.py',
        'tools/compact-rust-backend/current_extended_sources_runtime120.py')]
    return list(dict.fromkeys([*retained, *companions, *current,
                               *(ROOT / pin['path'] for pin in rows)]))


def source(*args, **kwargs):
    capability = _capability()
    need(len(args) == 1 and not kwargs,
         'only signed one-case readable source is granted')
    path = args[0]
    rows = _case_rows(capability['case'])
    matches = [row for row in rows
               if Path(path).resolve(strict=True) == ROOT / row['originalSource']['path']]
    need(len(matches) == 1,
         'only signed one-case readable source is granted')
    row = matches[0]
    selected = historical.source(path)
    need(row['currentSource']['path'] == selected.relative_to(ROOT).as_posix(),
         'signed runtime120 readable source differs')
    return selected


def goldens(*args, **kwargs):
    capability = _capability()
    need(len(args) == 1 and set(kwargs) <= {'readable_sdk', 'readable_profile'},
         'explicit runtime120 readable goldens required')
    path = args[0]
    readable_sdk = kwargs.get('readable_sdk', False)
    readable_profile = kwargs.get('readable_profile')
    need(readable_sdk is True and readable_profile == 'runtime120-readable16-v1',
         'explicit runtime120 readable goldens required')
    rows = _case_rows(capability['case'])
    matches = [row for row in rows
               if Path(path).resolve(strict=True) == ROOT / row['currentSource']['path']]
    need(len(matches) == 1,
         'only signed one-case readable goldens granted')
    row = matches[0]
    expected = policy.expected_goldens(row['owner'])
    need(expected['status'] == 'SIGNED_ORIGINAL_GOLDEN_EXPECTATIONS'
         and len(expected['goldens']) == (
             5 if capability['case'] == 'direct-fold'
             else CASE_GOLDENS[capability['case']]),
         'signed one-case readable goldens required')
    return historical.goldens(path, readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)


if __name__ == '__main__':
    print(json.dumps(inspect_unarmed(), sort_keys=True))
