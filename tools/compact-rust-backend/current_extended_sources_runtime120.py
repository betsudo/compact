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
and two additions. It deliberately supplies no checker-facing selection API;
a separate signed SDK-execution authority must admit any future route.
"""

import hashlib
import json
import os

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


def _execution_refusal():
    raise ValueError('separate signed runtime120 SDK-execution grant required')


def readable_sdk_profile(*args, **kwargs):
    _execution_refusal()


def current_environment(*args, **kwargs):
    _execution_refusal()


def inputs(*args, **kwargs):
    _execution_refusal()


def source(*args, **kwargs):
    _execution_refusal()


def goldens(*args, **kwargs):
    _execution_refusal()


if __name__ == '__main__':
    print(json.dumps(inspect_unarmed(), sort_keys=True))
