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

"""Unarmed ten-case direct Fold proof source route for runtime120.

The derived checker retains the original proof body and complete default
family. This module authenticates its ten signed source rows and 50 original
goldens, but deliberately refuses selection until a distinct one-use Fold
proof grant is implemented. Non-proof SDK and other proof grants cannot arm it.
"""

import hashlib
import os

import current_extended_sources as historical
import current_extended_sources_runtime120 as sources
import current_readable_sdk_runtime120_candidate as candidate

PROFILE = 'runtime120-readable16-direct-fold-proof-v1'
PROOF_MARKER = 'COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH'
CASES = ('counter-local-capture', 'counter-capture', 'single',
         'empty-ordered', 'captured', 'multiple-inputs',
         'effectful-reducer', 'witness-reducer', 'inline-effectful',
         'inline-branch')
OWNERS = frozenset('direct-fold-' + case + '-source' for case in CASES)
PROOF_EPOCH = hashlib.sha256(
    ('runtime120-direct-fold-proof-v1\0' + PROFILE + '\0'
     + sources.INPUT_AGGREGATE_SHA256 + '\0'
     + historical.READABLE_TABLE_SHA256).encode()
).hexdigest()

_OTHER_PROOF_MARKERS = (
    'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH',
    'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH',
    'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH',
)
_GRANT_PREFIXES = (
    'RUNTIME120_LOCAL_', 'RUNTIME120_MAP_PROOF_',
    'RUNTIME120_LITERAL_VECTOR_PROOF_', 'RUNTIME120_VALUED_VECTOR_PROOF_',
    'RUNTIME120_DIRECT_FOLD_PROOF_',
)


def inspect_unarmed(environment=None):
    """Validate the fixed original Fold owner without granting execution."""
    env = os.environ if environment is None else environment
    if (PROOF_MARKER in env
            or any(marker in env for marker in _OTHER_PROOF_MARKERS)
            or any(key.startswith(prefix) for key in env
                   for prefix in _GRANT_PREFIXES)):
        raise ValueError('proof marker or another SDK grant cannot arm direct Fold proof')
    context = sources.inspect_unarmed(env)
    if (context['status'] != 'UNARMED_SOURCE_INPUTS_ONLY'
            or context['runtimeInputPaths'] != 838
            or context['originalGoldens'] != 108
            or context['runtimeInputAggregateSHA256']
            != sources.INPUT_AGGREGATE_SHA256
            or context['proofExecuted'] is not False):
        raise ValueError('reviewed runtime120 source and goldens required')
    table = historical._readable_rows()
    rows = [row for row in table['entries']
            if row['owner'] in OWNERS]
    if (len(rows) != len(CASES)
            or {row['owner'] for row in rows} != OWNERS
            or set(sources.CASE_OWNERS['direct-fold']) != OWNERS
            or sources.CASE_GOLDENS['direct-fold'] != 50):
        raise ValueError('complete ten-case direct Fold source roster required')
    signed_goldens = candidate._golden_entries(table)
    expected_paths = {
        'contract/lib.rs', 'contract/compact-rust-ir.json',
        'contract/compact-rust-origins.raw.json',
        'contract/rust-capabilities.json',
        'contract/checked-programs/program-0.json',
    }
    count = 0
    for row in rows:
        case = row['owner'].removeprefix('direct-fold-').removesuffix('-source')
        original = 'examples/rust_backend/direct_fold/' + case + '.compact'
        readable = ('tools/compact-rust-backend/tests/strict-field-successors/'
                    'api-followup/examples/rust_backend/direct_fold/'
                    + case + '.compact')
        if (case not in CASES
                or row['originalSource']['path'] != original
                or row['currentSource']['path'] != readable):
            raise ValueError('direct Fold original/readable source mapping differs')
        paths = {entry[1] for entry in signed_goldens
                 if entry[0] == row['owner']}
        if paths != expected_paths:
            raise ValueError('five signed direct Fold goldens per case required')
        count += len(paths)
    if count != 50:
        raise ValueError('fifty signed direct Fold goldens required')
    return {
        'status': 'UNARMED_DIRECT_FOLD_PROOF_SOURCE_ONLY',
        'profile': PROFILE, 'proofEpoch': PROOF_EPOCH,
        'cases': list(CASES), 'selectedCases': len(CASES),
        'originalGoldens': 108, 'foldOriginalGoldens': count,
        'runtimeInputPaths': 838,
        'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
        'expectedCommands': 64, 'expectedCallProofs': 11,
        'proofGrantIssued': False, 'proofExecuted': False,
        'fundedApplicationQualified': False,
    }


def _refuse():
    raise ValueError('separate signed one-use direct Fold proof grant required')


def readable_sdk_profile(readable_sdk, profile=None):
    _refuse()


def current_environment(environment, *, readable_sdk=False,
                        readable_profile=None):
    _refuse()


def source(path):
    _refuse()


def goldens(path, *, readable_sdk=False, readable_profile=None):
    _refuse()


def inputs(*, readable_sdk=False, readable_profile=None):
    _refuse()
