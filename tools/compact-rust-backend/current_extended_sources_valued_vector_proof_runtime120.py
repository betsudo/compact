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

"""Source-only runtime120 constant-valued Vector proof owner.

The original proof checker is retained. Its derived copy can inspect signed
source and golden bindings, but no SDK, proof or transaction call is admitted
until this case receives its own finite one-use authority and runner profile.
"""

import hashlib
import os

import current_extended_sources as historical
import current_extended_sources_runtime120 as sources
import current_readable_sdk_runtime120_policy as policy

PROFILE = 'runtime120-readable16-valued-vector-proof-v1'
CASE = 'constant-valued-vector-indices'
OWNER = 'constant-valued-vector-indices-source'
PROOF_MARKER = 'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH'
HELD_CASE = 'literal-vector-projection'
ORIGINAL_SOURCE = {
    'path': 'examples/rust_backend/constant_valued_vector_indices.compact',
    'bytes': 2837,
    'sha256': '299cc0462b10dc7f7a25f4586437fa3c4f6ada26bd136691cb2949e0044949e6',
    'mode': '100644',
}
READABLE_SOURCE = {
    'path': ('tools/compact-rust-backend/tests/strict-field-successors/'
             'api-followup/examples/rust_backend/constant_valued_vector_indices.compact'),
    'bytes': 2855,
    'sha256': '2d1239a2c1a98a16766bb4aae0dbea3f03a234255995bd905d5bc4e791901f97',
    'mode': '100644',
}
PROOF_EPOCH = hashlib.sha256(
    ('runtime120-valued-vector-proof-v1\0' + PROFILE + '\0' + OWNER + '\0'
     + sources.INPUT_AGGREGATE_SHA256 + '\0' + ORIGINAL_SOURCE['sha256']
     + '\0' + READABLE_SOURCE['sha256']).encode()
).hexdigest()


def inspect_unarmed(environment=None):
    """Check the distinct original owner without granting any proof action."""
    env = os.environ if environment is None else environment
    if (PROOF_MARKER in env
            or 'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH' in env
            or 'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH' in env
            or any(key.startswith(prefix) for key in env for prefix in (
                'RUNTIME120_LOCAL_', 'RUNTIME120_MAP_PROOF_',
                'RUNTIME120_LITERAL_VECTOR_PROOF_',
                'RUNTIME120_VALUED_VECTOR_PROOF_'))):
        raise ValueError('proof marker or another SDK grant cannot arm valued Vector proof')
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
        raise ValueError('seven signed valued Vector proof goldens required')
    return {
        'status': 'UNARMED_VALUED_VECTOR_PROOF_SOURCE_ONLY',
        'case': CASE, 'profile': PROFILE, 'heldCase': HELD_CASE,
        'proofEpoch': PROOF_EPOCH,
        'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
        'runtimeInputPaths': 838, 'originalGoldens': 108,
        'valuedOriginalGoldens': 7,
        'proofGrantIssued': False, 'proofExecuted': False,
        'fundedApplicationQualified': False,
    }


def _capability():
    raise ValueError('separate signed one-use valued Vector proof grant required')


def readable_sdk_profile(readable_sdk, profile=None):
    _capability()


def current_environment(environment, *, readable_sdk=False,
                        readable_profile=None):
    _capability()


def source(path):
    _capability()


def goldens(path, *, readable_sdk=False, readable_profile=None):
    _capability()


def inputs(*, readable_sdk=False, readable_profile=None):
    _capability()
