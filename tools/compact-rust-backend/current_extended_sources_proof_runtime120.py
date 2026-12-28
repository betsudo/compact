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

"""Unarmed runtime120 Map proof source projection.

The retained proof checker accepts only the historical PR831 profile. Its
derived runtime120 copy is deliberately not executable until a separate signed
proof grant and child launcher bind the compiler, runner, keys and output.
The non-proof runtime120 SDK grant cannot be used for proof execution.
"""

import os

import current_extended_sources_runtime120 as sources

PROFILE = 'runtime120-readable16-proof-v1'
PROOF_MARKER = 'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH'


def inspect_unarmed(environment=None):
    env = os.environ if environment is None else environment
    if PROOF_MARKER in env or any(key.startswith('RUNTIME120_LOCAL_') for key in env):
        raise ValueError('proof marker or non-proof SDK grant cannot arm Map proof')
    context = sources.inspect_unarmed(env)
    if (context['status'] != 'UNARMED_SOURCE_INPUTS_ONLY'
            or context['runtimeInputPaths'] != 838
            or context['originalGoldens'] != 108
            or context['runtimeInputAggregateSHA256'] != sources.INPUT_AGGREGATE_SHA256
            or context['proofExecuted'] is not False):
        raise ValueError('reviewed runtime120 source and goldens required')
    return {'status': 'UNARMED_MAP_PROOF_SOURCE_ONLY',
            'profile': PROFILE,
            'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
            'runtimeInputPaths': 838, 'originalGoldens': 108,
            'proofGrantIssued': False, 'proofExecuted': False,
            'fundedApplicationQualified': False}


def _refuse(*args, **kwargs):
    inspect_unarmed()
    raise ValueError('separate signed runtime120 Map proof grant required')


readable_sdk_profile = _refuse
current_environment = _refuse
source = _refuse
inputs = _refuse
goldens = _refuse
