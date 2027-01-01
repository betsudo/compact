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

"""Authenticate an unarmed runtime120 Unit initializer proof checker derivation.

Only three source-helper imports, one explicit profile choice and the two
pre-key refusal child timeouts change. The derived helper refuses checker-facing calls
without a separate signed one-use grant.
"""

import ast
import hashlib
import json

import current_extended_sources_unit_proof_runtime120 as helper
import current_readable_raw as physical

ORIGINAL = {'path': 'tools/compact-rust-backend/check_unit_mutation_initializers_proof.py',
            'bytes': 14640,
            'sha256': '7f92ef2f997ccf71c0f4a24f0387f5ae63294db643130705288106fe0e30dcae',
            'mode': '100644'}
DERIVED = {'path': 'tools/compact-rust-backend/check_unit_mutation_initializers_proof_runtime120.py',
           'bytes': 14728,
           'sha256': '147865f271e6106bd466dac1e949918a05e31a30dc4f9f06162a2962f4484435',
           'mode': '100644'}
OLD_IMPORT = b'from current_extended_sources import'
NEW_IMPORT = b'from current_extended_sources_unit_proof_runtime120 import'
OLD_CHOICE = b'choices=("pr831-cohort-v1",)'
NEW_CHOICE = b'choices=("runtime120-readable16-unit-proof-v1",)'
OLD_TIMEOUT = b'text=True, timeout=30)'
NEW_TIMEOUT = b'text=True, timeout=180)'


def need(value, message):
    if not value:
        raise ValueError(message)


def inspect_unarmed(environment=None):
    source = physical._physical(ORIGINAL)
    derived = physical._physical(DERIVED)
    need(source.count(OLD_IMPORT) == 3 and source.count(OLD_CHOICE) == 1
         and source.count(OLD_TIMEOUT) == 2,
         'retained Unit initializer proof checker shape changed')
    expected = (source.replace(OLD_IMPORT, NEW_IMPORT)
               .replace(OLD_CHOICE, NEW_CHOICE)
               .replace(OLD_TIMEOUT, NEW_TIMEOUT))
    need(derived == expected and derived.count(NEW_IMPORT) == 3
         and derived.count(NEW_CHOICE) == 1 and derived.count(NEW_TIMEOUT) == 2,
         'runtime120 Unit initializer proof checker has unreviewed edit')
    old_tree = ast.parse(source, filename=ORIGINAL['path'])
    new_tree = ast.parse(derived, filename=DERIVED['path'])
    imports = [node for node in ast.walk(old_tree)
               if isinstance(node, ast.ImportFrom)
               and node.module == 'current_extended_sources']
    need(len(imports) == 3, 'three old source-helper imports required')
    for node in imports:
        node.module = 'current_extended_sources_unit_proof_runtime120'
    choices = [node for node in ast.walk(old_tree)
               if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute)
               and node.func.attr == 'add_argument' and node.args
               and isinstance(node.args[0], ast.Constant)
               and node.args[0].value == '--readable-sdk-profile']
    need(len(choices) == 1, 'one explicit profile argument required')
    keyword = [item for item in choices[0].keywords if item.arg == 'choices']
    need(len(keyword) == 1 and ast.literal_eval(keyword[0].value) == ('pr831-cohort-v1',),
         'retained proof profile choice changed')
    keyword[0].value = ast.parse("('runtime120-readable16-unit-proof-v1',)", mode='eval').body
    refusal_calls = [node for node in ast.walk(old_tree)
                     if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Attribute)
                     and isinstance(node.func.value, ast.Name)
                     and node.func.value.id == 'subprocess'
                     and node.func.attr == 'run'
                     and node.args and isinstance(node.args[0], ast.List)
                     and any(isinstance(item, ast.Constant)
                             and item.value == '--unit-mutation-initializers'
                             for item in node.args[0].elts)]
    need(len(refusal_calls) == 2,
         'two Unit initializer pre-key refusal subprocesses required')
    for call in refusal_calls:
        timeouts = [item for item in call.keywords if item.arg == 'timeout']
        need(len(timeouts) == 1 and isinstance(timeouts[0].value, ast.Constant)
             and timeouts[0].value.value == 30,
             'retained Unit initializer refusal timeout differs')
        timeouts[0].value = ast.Constant(value=180)
    need(ast.dump(old_tree, include_attributes=False)
         == ast.dump(new_tree, include_attributes=False),
         'runtime120 Unit initializer proof checker AST differs beyond fixed derivation')
    context = helper.inspect_unarmed(environment)
    need(context['status'] == 'UNARMED_UNIT_PROOF_SOURCE_ONLY'
         and context['runtimeInputPaths'] == 838
         and context['originalGoldens'] == 108
         and context['unitOriginalGoldens'] == 17
         and context['unitSourceOrdinal'] == 69,
         'signed runtime120 input and golden source review required')
    return {'status': 'UNARMED_UNIT_PROOF_STATIC_DERIVATION_ONLY',
            'originalCheckerSHA256': hashlib.sha256(source).hexdigest(),
            'derivedCheckerSHA256': hashlib.sha256(derived).hexdigest(),
            'profile': helper.PROFILE,
            'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
            'runtimeInputPaths': 838, 'originalGoldens': 108,
            'unitOriginalGoldens': 17, 'unitSourceOrdinal': 69,
            'importRewrites': 3, 'argparseChoiceRewrites': 1,
            'timeoutRewrites': 2, 'changedIRTimeoutSeconds': 180,
            'changedProgramTimeoutSeconds': 180,
            'sdkExecuted': False, 'proofExecuted': False,
            'fundedApplicationQualified': False}


if __name__ == '__main__':
    print(json.dumps(inspect_unarmed(), sort_keys=True))
