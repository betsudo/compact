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

"""Authenticate an unarmed runtime120 Field return wrappers proof checker.

The retained two-call checker is copied byte-for-byte except for its three
source-helper imports, explicit proof profile, and one changed-IR child timeout.
The Field helper refuses all checker-facing calls without a separate signed
one-use proof grant. Static inspection creates no proof or transaction.
"""

import ast
import hashlib
import json

import current_extended_sources_field_proof_runtime120 as helper
import current_readable_raw as physical

ORIGINAL = {
    'path': 'tools/compact-rust-backend/check_field_return_wrappers_proof.py',
    'bytes': 12438,
    'sha256': 'b7bdde4c0f0329b0cc489809d67b7f4547fcb4ea3b9f3a9c69a8f0e463b23101',
    'mode': '100644',
}
DERIVED = {
    'path': 'tools/compact-rust-backend/check_field_return_wrappers_proof_runtime120.py',
    'bytes': 12529,
    'sha256': '055a5e501ebb2aa37fe16f4543ffc71dbf2ea1044a56a79337b6e4d9aa40829d',
    'mode': '100644',
}
OLD_IMPORT = b'from current_extended_sources import'
NEW_IMPORT = b'from current_extended_sources_field_proof_runtime120 import'
OLD_CHOICE = b'choices=("pr831-cohort-v1",)'
NEW_CHOICE = b'choices=("runtime120-readable16-field-proof-v1",)'
OLD_TIMEOUT = b'text=True, timeout=30)'
NEW_TIMEOUT = b'text=True, timeout=180)'


def need(value, message):
    if not value:
        raise ValueError(message)


def _changed_ir_call(tree):
    calls = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Attribute)
             and isinstance(node.func.value, ast.Name)
             and node.func.value.id == 'subprocess'
             and node.func.attr == 'run'
             and node.args and isinstance(node.args[0], ast.List)
             and any(isinstance(item, ast.Constant)
                     and item.value == '--field-return-wrappers'
                     for item in node.args[0].elts)]
    need(len(calls) == 1, 'one changed-IR subprocess required')
    return calls[0]


def inspect_unarmed(environment=None):
    source = physical._physical(ORIGINAL)
    derived = physical._physical(DERIVED)
    need(source.count(OLD_IMPORT) == 3 and source.count(OLD_CHOICE) == 1
         and source.count(OLD_TIMEOUT) == 1,
         'retained Field proof checker shape changed')
    expected = (source.replace(OLD_IMPORT, NEW_IMPORT)
               .replace(OLD_CHOICE, NEW_CHOICE)
               .replace(OLD_TIMEOUT, NEW_TIMEOUT))
    need(derived == expected and derived.count(NEW_IMPORT) == 3
         and derived.count(NEW_CHOICE) == 1
         and derived.count(NEW_TIMEOUT) == 1,
         'runtime120 Field proof checker has unreviewed edit')
    old_tree = ast.parse(source, filename=ORIGINAL['path'])
    new_tree = ast.parse(derived, filename=DERIVED['path'])
    imports = [node for node in ast.walk(old_tree)
               if isinstance(node, ast.ImportFrom)
               and node.module == 'current_extended_sources']
    need(len(imports) == 3, 'three old source-helper imports required')
    for node in imports:
        node.module = 'current_extended_sources_field_proof_runtime120'
    choices = [node for node in ast.walk(old_tree)
               if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute)
               and node.func.attr == 'add_argument' and node.args
               and isinstance(node.args[0], ast.Constant)
               and node.args[0].value == '--readable-sdk-profile']
    need(len(choices) == 1, 'one explicit proof profile argument required')
    keyword = [item for item in choices[0].keywords if item.arg == 'choices']
    need(len(keyword) == 1
         and ast.literal_eval(keyword[0].value) == ('pr831-cohort-v1',),
         'retained proof profile choice changed')
    keyword[0].value = ast.parse(
        "('runtime120-readable16-field-proof-v1',)", mode='eval').body
    changed_ir = _changed_ir_call(old_tree)
    timeout = [item for item in changed_ir.keywords if item.arg == 'timeout']
    need(len(timeout) == 1 and isinstance(timeout[0].value, ast.Constant)
         and timeout[0].value.value == 30,
         'retained changed-IR subprocess timeout differs')
    timeout[0].value = ast.Constant(value=180)
    need(ast.dump(old_tree, include_attributes=False)
         == ast.dump(new_tree, include_attributes=False),
         'runtime120 Field proof checker AST differs beyond fixed adaptations')
    context = helper.inspect_unarmed(environment)
    need(context['status'] == 'UNARMED_FIELD_PROOF_SOURCE_ONLY'
         and context['case'] == helper.CASE
         and context['profile'] == helper.PROFILE
         and context['proofEpoch'] == helper.PROOF_EPOCH
         and context['runtimeInputPaths'] == 838
         and context['originalGoldens'] == 108
         and context['fieldOriginalGoldens'] == 7,
         'signed runtime120 Field input and golden source review required')
    return {'status': 'UNARMED_FIELD_PROOF_STATIC_DERIVATION_ONLY',
            'originalCheckerSHA256': hashlib.sha256(source).hexdigest(),
            'derivedCheckerSHA256': hashlib.sha256(derived).hexdigest(),
            'profile': helper.PROFILE, 'proofEpoch': helper.PROOF_EPOCH,
            'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
            'runtimeInputPaths': 838, 'originalGoldens': 108,
            'fieldOriginalGoldens': 7, 'importRewrites': 3,
            'argparseChoiceRewrites': 1, 'changedIRTimeoutSeconds': 180,
            'sdkExecuted': False, 'proofExecuted': False,
            'fundedApplicationQualified': False}


if __name__ == '__main__':
    print(json.dumps(inspect_unarmed(), sort_keys=True))
