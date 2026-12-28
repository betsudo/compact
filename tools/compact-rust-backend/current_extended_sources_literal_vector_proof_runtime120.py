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

"""Unarmed runtime120 literal Vector proof source projection.

The derived checker retains the original two-branch proof and refusal logic.
This module reviews its signed source inputs, then refuses every checker-facing
call until a separate, literal-case one-use proof grant is implemented.
"""

import os

import current_extended_sources as historical
import current_extended_sources_runtime120 as sources
import current_readable_sdk_runtime120_policy as policy

PROFILE = 'runtime120-readable16-literal-vector-proof-v1'
CASE = 'literal-vector-projection'
OWNER = 'constant-vector-projection-source'
PROOF_MARKER = 'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH'
HELD_CASE = 'constant-valued-vector-indices'


def inspect_unarmed(environment=None):
    env = os.environ if environment is None else environment
    if (any(key in env for key in
            (PROOF_MARKER, 'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH'))
            or any(key.startswith(prefix) for key in env for prefix in
                   ('RUNTIME120_LOCAL_', 'RUNTIME120_MAP_PROOF_',
                    'RUNTIME120_LITERAL_VECTOR_PROOF_'))):
        raise ValueError('proof marker or another SDK grant cannot arm literal Vector proof')
    context = sources.inspect_unarmed(env)
    if (context['status'] != 'UNARMED_SOURCE_INPUTS_ONLY'
            or context['runtimeInputPaths'] != 838
            or context['originalGoldens'] != 108
            or context['runtimeInputAggregateSHA256'] != sources.INPUT_AGGREGATE_SHA256
            or context['proofExecuted'] is not False):
        raise ValueError('reviewed runtime120 source and goldens required')
    rows = [row for row in historical._readable_rows()['entries']
            if row['owner'] == OWNER]
    expected = policy.expected_goldens(OWNER)
    if (len(rows) != 1 or len(expected['goldens']) != 7
            or rows[0]['originalSource']['path']
            != 'examples/rust_backend/constant_vector_projection.compact'):
        raise ValueError('seven signed literal Vector proof goldens required')
    return {'status': 'UNARMED_LITERAL_VECTOR_PROOF_SOURCE_ONLY',
            'case': CASE, 'profile': PROFILE, 'heldCase': HELD_CASE,
            'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
            'runtimeInputPaths': 838, 'originalGoldens': 108,
            'literalOriginalGoldens': 7, 'proofGrantIssued': False,
            'proofExecuted': False, 'fundedApplicationQualified': False}


def _requires_grant():
    raise ValueError('separate signed one-use literal Vector proof grant required')


def readable_sdk_profile(readable_sdk, profile=None):
    _requires_grant()


def current_environment(environment, *, readable_sdk=False,
                        readable_profile=None):
    _requires_grant()


def source(path):
    _requires_grant()


def goldens(path, *, readable_sdk=False, readable_profile=None):
    _requires_grant()


def inputs(*, readable_sdk=False, readable_profile=None):
    _requires_grant()
