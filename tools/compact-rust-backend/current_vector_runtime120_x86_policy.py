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

"""Separate, initially unsigned native x86 Vector56 expectation authority.

The only possible grant is original-output hash expectations on Linux/x86_64.
It never selects a compiler or SDK, invokes an owner, verifies a proof, or
admits a native application. The historical PR831 and ARM authority stay fixed.
"""

import json
import os
from pathlib import Path
import platform

import current_readable_raw_v3_selector as verifier
import current_vector_runtime120_x86_capture as capture

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = 'tools/compact-rust-backend/tests/current-vector-runtime120-x86/output-authority.json'
SIGNATURE = AUTHORITY + '.asc'
CODE = 'tools/compact-rust-backend/current_vector_runtime120_x86_policy.py'
GRANT = 'VECTOR56_NATIVE_X86_ORIGINAL_OUTPUT_EXPECTATIONS_ONLY'
PLATFORMS = ['Linux/x86_64']
EXCLUDED = [
    'SDK_EXECUTION', 'GENERATED_TS_RUST_PARITY',
    'COMPLETE_SDK_OUTPUT_COMPARISON', 'ROOT_BOUND_CURRENT_CHECKOUT_BYTES',
    'VECTOR_PROOFS',
    'SOURCE430', 'SDK_PROOF_VERIFICATION', 'FUNDED_APPLICATION',
    'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
    'NATIVE_LINUX_INTEGRATION', 'NATIVE_X86_RUNTIME120_SDK',
    'PRODUCER_NAR_CONTENT',
]
CODE_CLOSURE = {
    'candidate': 'tools/compact-rust-backend/current_vector_runtime120_x86_capture.py',
    'policy': CODE,
    'physical': 'tools/compact-rust-backend/current_readable_raw.py',
    'runtimeData': 'tools/compact-rust-backend/current_readable_raw_runtime_data.py',
    'runtimeView': 'tools/compact-rust-backend/current_readable_raw_runtime_view.py',
    'vectorSources': 'tools/compact-rust-backend/current_vector_family_sources.py',
    'stableData': 'tools/compact-rust-backend/current_vector_output_data.py',
    'captureTool': 'tools/compact-rust-backend/capture_vector56_runtime120.py',
    'verifier': 'tools/compact-rust-backend/current_readable_raw_v3_selector.py',
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def _physical_file(name):
    return capture.physical._physical_file(name)


def _subject(environment=None):
    need(ROOT == capture.ROOT, 'native Vector policy/source roots differ')
    inspected = capture.inspect_unarmed(environment)
    need(inspected['status'] == 'UNARMED_NATIVE_X86_CAPTURE_EXPECTATION_DATA'
         and inspected['counts'] == capture.COUNTS
         and all(inspected[key] is False for key in (
             'qualified', 'sdkExecuted', 'proofExecuted',
             'source430Issued', 'nativeLinuxQualified')),
         'unarmed native Vector capture inputs required')
    try:
        body, subject_pin = _physical_file(AUTHORITY)
    except OSError as error:
        raise ValueError('native Vector x86 expectation subject required') from error
    need(0 < len(body) <= 65536 and subject_pin['mode'] == '100644',
         'bounded ordinary native Vector expectation subject required')
    subject = capture.decode(body)
    need(type(subject) is dict and set(subject) == {
        'schema', 'repository', 'grant', 'platformScope', 'capture',
        'counts', 'outputAggregates', 'vectorTable', 'sourceView',
        'codeClosure', 'key', 'keyring', 'gpgvBinaries', 'signer',
        'notQualifiedFor', 'qualified', 'sdkExecuted', 'proofExecuted',
        'source430Issued', 'nativeLinuxQualified',
    }, 'exact native Vector expectation subject fields required')
    expected_paths = {name: _physical_file(path)[1]
                      for name, path in CODE_CLOSURE.items()}
    view_pin = _physical_file(capture.view.MANIFEST['path'])[1]
    need(view_pin == capture.view.MANIFEST,
         'pinned unarmed 69+120 source view differs')
    vector_pin = _physical_file(capture.vector.TABLE.relative_to(ROOT).as_posix())[1]
    aggregates = subject['outputAggregates']
    need(type(aggregates) is dict and set(aggregates) == {
        'stableMembersSHA256', 'rootRolesSHA256',
        'capturedRootMembersSHA256', 'capturedOutputFilesSHA256',
    } and subject['schema'] == 'compact-vector-runtime120-native-x86-expectations/v1'
         and subject['repository'] == 'betsudo/compact'
         and subject['grant'] == GRANT
         and subject['platformScope'] == PLATFORMS
         and subject['capture'] == capture.CAPTURE
         and subject['counts'] == capture.COUNTS
         and aggregates['stableMembersSHA256'] == inspected['stableAggregateSHA256']
         and aggregates['rootRolesSHA256'] == inspected['rootRoleAggregateSHA256']
         and aggregates['capturedRootMembersSHA256'] == capture.CAPTURED_ROOT_AGGREGATE
         and aggregates['capturedOutputFilesSHA256'] == capture.CAPTURED_OUTPUT_AGGREGATE
         and subject['vectorTable'] == vector_pin
         and subject['sourceView'] == view_pin
         and subject['codeClosure'] == expected_paths
         and subject['key'] == verifier.KEY
         and subject['keyring'] == verifier.KEYRING
         and subject['gpgvBinaries'] == verifier.GPGV_BINARIES
         and subject['signer'] == verifier.SIGNER
         and subject['notQualifiedFor'] == EXCLUDED
         and all(subject[key] is False for key in (
             'qualified', 'sdkExecuted', 'proofExecuted',
             'source430Issued', 'nativeLinuxQualified')),
         'exact finite native x86 original-output authority required')
    need(capture.physical._physical(verifier.KEY)
         and capture.physical._physical(verifier.KEYRING),
         'pinned native Vector verification key required')
    return body, subject_pin, subject


def inspect_unsigned(environment=None):
    """Review proposed scope without offering signed output expectations."""
    _, _, subject = _subject(environment)
    return {'status': 'UNSIGNED_NATIVE_X86_EXPECTATION_CANDIDATE',
            'proposedGrant': GRANT, 'platformScope': PLATFORMS,
            'captureHead': subject['capture']['head'],
            'counts': subject['counts'], 'qualified': False,
            'sdkExecuted': False, 'proofExecuted': False,
            'source430Issued': False, 'nativeLinuxQualified': False}


def _signed_context(environment=None):
    body, subject_pin, subject = _subject(environment)
    try:
        signature, signature_pin = _physical_file(SIGNATURE)
    except OSError as error:
        raise ValueError('signed native x86 Vector expectation policy required') from error
    need(0 < len(signature) <= 65536 and signature_pin['mode'] == '100644',
         'bounded ordinary native Vector signature required')
    verifier._verify_signature(
        body, signature, capture.physical._physical(verifier.KEYRING))
    return subject_pin, signature_pin, subject


def expected_original_output_hashes(case, *, environment=None):
    """Signed x86-only stable hashes and root roles, never generated SDK input."""
    need(platform.system() + '/' + platform.machine() == 'Linux/x86_64',
         'native x86 Vector expectation selection requires Linux/x86_64')
    _, _, subject = _signed_context(environment)
    _, roles, per_case = capture._expected(environment)
    need(case in per_case, 'case outside signed native Vector56 roster')
    return {'status': 'SIGNED_NATIVE_X86_ORIGINAL_OUTPUT_EXPECTATIONS',
            'grant': GRANT, 'case': case,
            'stableMembers': per_case[case],
            'rootBoundRoles': [name for owner, name in roles if owner == case],
            'capturedRootAggregateSHA256':
                subject['outputAggregates']['capturedRootMembersSHA256'],
            'qualified': False, 'sdkExecuted': False,
            'proofExecuted': False, 'source430Issued': False,
            'nativeLinuxQualified': False}


def execute(*args, **kwargs):
    raise ValueError('separate signed native Vector SDK-execution grant required')


if __name__ == '__main__':
    print(json.dumps(inspect_unsigned(), sort_keys=True))
