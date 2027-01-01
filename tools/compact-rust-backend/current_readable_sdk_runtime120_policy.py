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

"""Separate signed runtime120 readable16 golden-expectation policy.

This authority can describe the 108 original whole-file golden expectations.
It does not select readable SDK compilation, run an owner, compare a generated
tree, admit proof/Source430, or modify the historical PR831 routing.
"""

import json
import os
from pathlib import Path

import current_readable_sdk_runtime120_candidate as candidate
import current_readable_raw_v3_selector as verifier

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = 'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json'
SIGNATURE = AUTHORITY + '.asc'
CODE = 'tools/compact-rust-backend/current_readable_sdk_runtime120_policy.py'
GRANT = 'READABLE16_ORIGINAL_GOLDEN_EXPECTATIONS_ONLY'
EXCLUDED = [
    'READABLE_SDK_SELECTION', 'SDK_EXECUTION', 'COMPLETE_SDK_OUTPUT_COMPARISON',
    'VECTOR_PROOFS', 'SOURCE430', 'SDK_PROOF_VERIFICATION',
    'FUNDED_APPLICATION', 'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
    'NATIVE_LINUX_INTEGRATION',
]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def _physical_file(path):
    return candidate.physical._physical_file(path)


def _subject(environment=None):
    env = os.environ if environment is None else environment
    need(ROOT == candidate.ROOT, 'runtime120 readable policy and candidate roots differ')
    observed = candidate.validate(candidate.load_manifest(), environment=env)
    need(observed['status'] == 'UNARMED_SOURCE_AND_CAPTURE_ONLY'
         and observed['readableOwners'] == 16
         and observed['originalGoldens'] == 108
         and observed['auditedGeneratedFiles'] == 286
         and all(observed[key] is False for key in (
             'qualified', 'readableSdkSelected', 'proofExecuted',
             'source430Issued', 'nativeLinuxQualified')),
         'exact unarmed runtime120 readable source candidate required')
    try:
        body, subject_pin = _physical_file(AUTHORITY)
    except OSError as error:
        raise ValueError('runtime120 readable output policy subject required') from error
    need(0 < len(body) <= 65536 and subject_pin['mode'] == '100644',
         'bounded ordinary runtime120 readable policy subject required')
    subject = candidate.decode(body)
    need(type(subject) is dict and set(subject) == {
        'schema', 'repository', 'grant', 'candidateManifest', 'candidateCode',
        'policyCode', 'sourceView', 'readableTable', 'captureCommit', 'captureTree',
        'captureArtifactSHA256', 'reviewIndexSHA256', 'reportSHA256',
        'auditedGoldenAggregateSHA256', 'counts', 'key', 'keyring',
        'verifierCode', 'gpgvBinaries', 'signer', 'notQualifiedFor',
        'qualified', 'readableSdkSelected', 'sdkExecuted', 'proofExecuted',
        'source430Issued',
    }, 'exact runtime120 readable output policy fields required')
    manifest_pin = _physical_file(candidate.MANIFEST)[1]
    candidate_code_pin = _physical_file(
        Path(candidate.__file__).relative_to(ROOT).as_posix())[1]
    policy_code_pin = _physical_file(CODE)[1]
    verifier_code_pin = _physical_file(
        Path(verifier.__file__).relative_to(ROOT).as_posix())[1]
    manifest = candidate.load_manifest()
    hosted = manifest['auditedHostedCapture']
    need(subject['schema'] == 'compact-readable-sdk-runtime120-output-authority/v1'
         and subject['repository'] == 'betsudo/compact'
         and subject['grant'] == GRANT
         and subject['candidateManifest'] == manifest_pin
         and subject['candidateCode'] == candidate_code_pin
         and subject['policyCode'] == policy_code_pin
         and subject['sourceView'] == manifest['sourceView']
         and subject['readableTable'] == manifest['readableTable']
         and subject['captureCommit'] == candidate.CAPTURE_COMMIT
         and subject['captureTree'] == candidate.CAPTURE_TREE
         and subject['captureArtifactSHA256'] == hosted['artifactSHA256']
         and subject['reviewIndexSHA256'] == hosted['reviewIndexSHA256']
         and subject['reportSHA256'] == hosted['reportSHA256']
         and subject['auditedGoldenAggregateSHA256']
             == manifest['auditedGoldenAggregateSHA256']
         and subject['counts'] == manifest['counts']
         and subject['key'] == verifier.KEY
         and subject['keyring'] == verifier.KEYRING
         and subject['verifierCode'] == verifier_code_pin
         and subject['gpgvBinaries'] == verifier.GPGV_BINARIES
         and subject['signer'] == verifier.SIGNER
         and subject['notQualifiedFor'] == EXCLUDED
         and all(subject[key] is False for key in (
             'qualified', 'readableSdkSelected', 'sdkExecuted',
             'proofExecuted', 'source430Issued')),
         'exact finite runtime120 readable golden-expectation authority required')
    candidate.physical._physical(verifier.KEY)
    candidate.physical._physical(verifier.KEYRING)
    return body, subject_pin, subject


def inspect_candidate(environment=None):
    """Inspect an unsigned policy proposal without granting expectations."""
    _, _, subject = _subject(environment)
    return {'schema': subject['schema'], 'status': 'UNSIGNED_UNARMED_POLICY_CANDIDATE',
            'proposedGrant': GRANT, 'readableOwners': 16, 'originalGoldens': 108,
            'qualified': False, 'readableSdkSelected': False,
            'sdkExecuted': False, 'proofExecuted': False,
            'source430Issued': False}


def _signed_context(environment=None):
    body, subject_pin, subject = _subject(environment)
    try:
        signature, signature_pin = _physical_file(SIGNATURE)
    except OSError as error:
        raise ValueError('signed runtime120 readable output policy required') from error
    need(0 < len(signature) <= 65536 and signature_pin['mode'] == '100644',
         'bounded ordinary runtime120 readable policy signature required')
    verifier._verify_signature(
        body, signature, candidate.physical._physical(verifier.KEYRING))
    return subject_pin, signature_pin, subject


def expected_goldens(owner, *, environment=None):
    """Return signed original whole-file hashes for one finite owner only."""
    _signed_context(environment)
    table = candidate.historical._readable_rows()
    need(owner in candidate.historical.READABLE_OWNERS,
         'owner outside signed runtime120 readable16 cohort')
    rows = [dict(generatedPath=path, sha256=digest, bytes=size)
            for name, path, digest, size in candidate._golden_entries(table)
            if name == owner]
    need(rows, 'signed runtime120 owner has no golden expectations')
    return {'status': 'SIGNED_ORIGINAL_GOLDEN_EXPECTATIONS',
            'grant': GRANT, 'owner': owner, 'goldens': rows,
            'qualified': False, 'readableSdkSelected': False,
            'sdkExecuted': False, 'proofExecuted': False,
            'source430Issued': False}


if __name__ == '__main__':
    print(json.dumps(inspect_candidate(), sort_keys=True))
