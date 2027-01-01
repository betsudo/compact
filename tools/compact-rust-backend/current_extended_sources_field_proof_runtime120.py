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

"""One-case runtime120 Field return wrappers proof source behind a signed child token.

The original checker is retained. Its derived copy can select this signed
source only after a separate proof authority, one-use GO, persistent claim
and inherited child token. The non-proof SDK and other proof grants cannot
authorize this route.
"""

import hashlib
import os
from pathlib import Path
import stat
import time

import current_extended_sources as historical
import current_extended_sources_runtime120 as sources
import current_readable_sdk_runtime120_policy as policy
import current_readable_sdk_runtime120_candidate as candidate

PROFILE = 'runtime120-readable16-field-proof-v1'
CASE = 'field-return-wrappers'
OWNER = 'field-return-wrappers-source'
PROOF_MARKER = 'COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH'
ORIGINAL_SOURCE = {
    'path': 'examples/rust_backend/field_return_wrappers.compact',
    'bytes': 2042,
    'sha256': '73fcc511791bed375eea1d7354703bb47db9646ee08816e2f516d20ada64f1e1',
    'mode': '100644',
}
READABLE_SOURCE = {
    'path': ('tools/compact-rust-backend/tests/strict-field-successors/'
             'api-followup/examples/rust_backend/field_return_wrappers.compact'),
    'bytes': 2165,
    'sha256': '0b286a9eeb63eed0ee8fe3c7534b3866552d6e69b06667ec0dc72874dd652b4d',
    'mode': '100644',
}
PROOF_EPOCH = hashlib.sha256(
    ('runtime120-field-proof-v1\0' + PROFILE + '\0' + OWNER + '\0'
     + sources.INPUT_AGGREGATE_SHA256 + '\0' + ORIGINAL_SOURCE['sha256']
     + '\0' + READABLE_SOURCE['sha256']).encode()
).hexdigest()


def inspect_unarmed(environment=None):
    """Check the distinct original owner without granting any proof action."""
    env = os.environ if environment is None else environment
    if (PROOF_MARKER in env
            or 'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH' in env
            or 'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH' in env
            or 'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH' in env
            or 'COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH' in env
            or 'COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH' in env
            or any(key.startswith(prefix) for key in env for prefix in (
                'RUNTIME120_LOCAL_', 'RUNTIME120_MAP_PROOF_',
                'RUNTIME120_LITERAL_VECTOR_PROOF_', 'RUNTIME120_VALUED_VECTOR_PROOF_',
                'RUNTIME120_DIRECT_FOLD_PROOF_',
                'RUNTIME120_FIELD_PROOF_', 'RUNTIME120_TUPLE_PROOF_'))):
        raise ValueError('proof marker or another SDK grant cannot arm Field return wrappers proof')
    context = sources.inspect_unarmed(env)
    if (context['status'] != 'UNARMED_SOURCE_INPUTS_ONLY'
            or context['runtimeInputPaths'] != 838
            or context['originalGoldens'] != 108
            or context['runtimeInputAggregateSHA256']
            != sources.INPUT_AGGREGATE_SHA256
            or context['proofExecuted'] is not False):
        raise ValueError('reviewed runtime120 source and goldens required')
    rows = [row for row in historical._readable_rows()['entries']
            if row['owner'] == OWNER]
    expected = policy.expected_goldens(OWNER)
    if (len(rows) != 1 or len(expected['goldens']) != 7
            or rows[0]['originalSource'] != ORIGINAL_SOURCE
            or rows[0]['currentSource'] != READABLE_SOURCE):
        raise ValueError('seven signed Field return wrappers proof goldens required')
    return {
        'status': 'UNARMED_FIELD_PROOF_SOURCE_ONLY',
        'case': CASE, 'profile': PROFILE,
        'proofEpoch': PROOF_EPOCH,
        'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
        'runtimeInputPaths': 838, 'originalGoldens': 108,
        'fieldOriginalGoldens': 7,
        'proofGrantIssued': False, 'proofExecuted': False,
        'fundedApplicationQualified': False,
    }


_CAPABILITY = None
_CAPABILITY_PID = None


def _capability():
    """Consume only the proof launcher's inherited one-use child token."""
    global _CAPABILITY, _CAPABILITY_PID
    if _CAPABILITY is not None:
        if _CAPABILITY_PID != os.getpid():
            raise ValueError('Field return wrappers proof capability cannot cross a fork')
        return _CAPABILITY
    ci_keys = {key for key in os.environ if key.startswith('RUNTIME120_CI_')}
    if ci_keys:
        if (ci_keys != {'RUNTIME120_CI_POLICY', 'RUNTIME120_CI_SESSION',
                        'RUNTIME120_CI_CLAIM', 'RUNTIME120_CI_CAP_FD'}
                or any(key.startswith('RUNTIME120_') and key not in ci_keys
                       for key in os.environ)
                or any(key.startswith('COMPACT_RUNTIME120_READABLE_')
                       and key.endswith('_EPOCH') for key in os.environ)):
            raise ValueError('distinct PR841 CI proof capability required')
        from pr841_runtime120_ci_entry import verify_child
        capability = verify_child('proof', CASE)
        if capability.get('case') != CASE:
            raise ValueError('PR841 CI proof case differs')
        _CAPABILITY, _CAPABILITY_PID = capability, os.getpid()
        return _CAPABILITY
    env = os.environ
    if (not any(key.startswith('RUNTIME120_FIELD_PROOF_') for key in env)
            or any(key in env for key in (
                PROOF_MARKER, 'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH',
                'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH',
                'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH',
                'COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH',
                'COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH'))
            or any(key.startswith(prefix) for key in env for prefix in
                   ('RUNTIME120_LOCAL_', 'RUNTIME120_MAP_PROOF_',
                    'RUNTIME120_LITERAL_VECTOR_PROOF_',
                    'RUNTIME120_VALUED_VECTOR_PROOF_',
                    'RUNTIME120_DIRECT_FOLD_PROOF_',
                    'RUNTIME120_TUPLE_PROOF_'))):
        raise ValueError('separate signed one-use Field return wrappers proof grant required')
    import current_readable_sdk_runtime120_field_proof_gate as gate
    if not all(env.get(key) for key in gate.ENV):
        raise ValueError('separate signed one-use Field return wrappers proof grant required')
    admission = gate.inspect_signed(env[gate.ENV[0]], env[gate.ENV[1]],
                                    env[gate.ENV[2]], claim_state='present')
    claim = Path(env[gate.ENV[3]])
    if str(claim) != admission['claim']:
        raise ValueError('Field return wrappers proof claim locator differs')
    claim_raw, claim_pin = gate.external(claim)
    row = gate.decode(claim_raw)
    go_raw, _ = gate.external(env[gate.ENV[2]])
    go = gate.decode(go_raw)
    if (type(row) is not dict or row.get('schema') != gate.CLAIM_SCHEMA
            or row.get('authoritySHA256') != admission['authority']['sha256']
            or row.get('goSHA256') != admission['go']['sha256']
            or row.get('preflightSHA256') != admission['preflight']['sha256']
            or row.get('nonce') != go['nonce']
            or row.get('parentPid') != os.getppid()
            or type(row.get('startedAt')) not in (int, float)
            or not go['issuedAt'] <= row['startedAt'] <= min(go['expiresAt'], time.time())):
        raise ValueError('claimed Field return wrappers proof child differs from signed GO')
    fd_text = env[gate.ENV[4]]
    if not fd_text.isdecimal() or not 2 < int(fd_text) < 1024:
        raise ValueError('inherited Field return wrappers proof capability pipe required')
    fd = int(fd_text)
    if not stat.S_ISFIFO(os.fstat(fd).st_mode):
        raise ValueError('inherited Field return wrappers proof capability pipe required')
    try:
        token = os.read(fd, 33)
    finally:
        os.close(fd)
        os.environ.pop(gate.ENV[4], None)
    if len(token) != 32 or hashlib.sha256(token).hexdigest() != row['tokenSHA256']:
        raise ValueError('Field return wrappers proof capability token differs from signed claim')
    gate.primitives._claim_once(str(claim) + '.child', {
        'schema': gate.CHILD_SCHEMA, 'claimSHA256': claim_pin['sha256'],
        'childPid': os.getpid(), 'tokenConsumed': True})
    _CAPABILITY = {'claim': claim_pin, 'case': gate.preflight.CASE,
                   'sourceHead': admission['sourceHead']}
    _CAPABILITY_PID = os.getpid()
    return _CAPABILITY


def readable_sdk_profile(readable_sdk, profile=None):
    _capability()
    if readable_sdk is not True or profile != PROFILE:
        raise ValueError('explicit runtime120 Field return wrappers proof profile required')
    return profile


def current_environment(environment, *, readable_sdk=False,
                        readable_profile=None):
    _capability()
    if (readable_sdk is not True or readable_profile != PROFILE
            or type(environment) is not dict):
        raise ValueError('explicit runtime120 Field return wrappers proof environment required')
    inspect_unarmed({key: value for key, value in os.environ.items()
                     if not key.startswith('RUNTIME120_FIELD_PROOF_')})
    markers = ('COMPACT_EXTENDED_API_SOURCE_EPOCH',
               'COMPACT_EXTENDED_READABLE_SDK_EPOCH',
               historical.PROFILE_MARKER, PROOF_MARKER)
    if any(key in environment for key in markers):
        raise ValueError('mixed inherited Field return wrappers proof epoch refused')
    environment.update({markers[0]: historical.TABLE_SHA256,
                        markers[1]: historical.READABLE_TABLE_SHA256,
                        markers[2]: PROFILE,
                        markers[3]: PROOF_EPOCH})
    return PROOF_EPOCH


def source(path):
    _capability()
    rows = [row for row in historical._readable_rows()['entries']
            if row['owner'] == 'field-return-wrappers-source']
    if (len(rows) != 1 or Path(path).resolve(strict=True)
            != candidate.ROOT / rows[0]['originalSource']['path']):
        raise ValueError('only signed Field return wrappers proof source granted')
    selected = historical.source(path)
    if selected.relative_to(candidate.ROOT).as_posix() != rows[0]['currentSource']['path']:
        raise ValueError('signed Field return wrappers proof source differs')
    return selected


def goldens(path, *, readable_sdk=False, readable_profile=None):
    _capability()
    if readable_sdk is not True or readable_profile != PROFILE:
        raise ValueError('explicit signed Field return wrappers proof goldens required')
    rows = [row for row in historical._readable_rows()['entries']
            if row['owner'] == 'field-return-wrappers-source']
    if (len(rows) != 1 or Path(path).resolve(strict=True)
            != candidate.ROOT / rows[0]['currentSource']['path']):
        raise ValueError('only signed Field return wrappers proof goldens granted')
    expected = policy.expected_goldens(rows[0]['owner'])
    if len(expected['goldens']) != 7:
        raise ValueError('seven signed Field return wrappers proof goldens required')
    return historical.goldens(path, readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)


def inputs(*, readable_sdk=False, readable_profile=None):
    _capability()
    if readable_sdk is not True or readable_profile != PROFILE:
        raise ValueError('explicit signed Field return wrappers proof inputs required')
    rows, table, _ = sources._project_runtime_inputs()
    retained = historical.inputs(readable_sdk=False)
    companions = [historical.READABLE_TABLE,
                  historical._checked(historical.PR831_AUTHORITY),
                  historical._checked(historical.PR831_HELPER),
                  historical._checked(sources.raw.DATA_REVIEW_PIN),
                  historical._checked(sources.raw.CAPTURE_DATA_PIN),
                  sources.raw.TABLE]
    companions.extend(historical._checked(pin) for pin in table['provenance'])
    companions.extend(historical._checked(row[key]) for row in table['entries']
                      for key in ('sdkManifest', 'sdkLibrary'))
    companions.extend(historical._checked(pair[key]) for row in table['entries']
                      for pair in row['artifacts'] for key in ('original', 'readable'))
    current = [candidate.ROOT / path for path in (
        policy.AUTHORITY, policy.SIGNATURE,
        'tools/compact-rust-backend/current_extended_sources_runtime120.py',
        'tools/compact-rust-backend/current_extended_sources_field_proof_runtime120.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_field_proof_gate.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py',
        'tools/compact-rust-backend/audit_field_return_wrappers_runtime120_proof.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_execution_gate.py',
        'tools/compact-rust-backend/current_readable_raw_v3_selector.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_policy.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_field_proof_preflight.py',
        'tools/compact-rust-backend/current_readable_sdk_runtime120_field_proof_derivation.py',
        'tools/compact-rust-backend/check_field_return_wrappers_proof_runtime120.py')]
    return list(dict.fromkeys([*retained, *companions, *current,
                               *(candidate.ROOT / pin['path'] for pin in rows)]))
