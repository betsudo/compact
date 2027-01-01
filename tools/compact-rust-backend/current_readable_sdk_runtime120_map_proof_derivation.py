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

"""Authenticate an unarmed, exact-copy runtime120 Map proof checker.

Only three source-helper imports and one explicit profile choice change. The
derived helper refuses all checker-facing calls, so this review cannot produce
keys, proofs, transactions or a passed proof receipt.
"""

import ast
import hashlib
import json

import current_extended_sources_proof_runtime120 as helper
import current_readable_raw as physical

ORIGINAL = {'path': 'tools/compact-rust-backend/check_map_size_expression_proof.py',
            'bytes': 16266,
            'sha256': '9e6e64b8b89f76ed1191d2b719762cdd0773cff9b6d0b40d29d2274ef9f8c6b4',
            'mode': '100644'}
DERIVED = {'path': 'tools/compact-rust-backend/check_map_size_expression_proof_runtime120.py',
           'bytes': 16332,
           'sha256': '559df19a25f7591e4d606f071257cb58d63a6d862ed66389b07775eb98e28a29',
           'mode': '100644'}
OLD_IMPORT = b'from current_extended_sources import'
NEW_IMPORT = b'from current_extended_sources_proof_runtime120 import'
OLD_CHOICE = b'choices=("pr831-cohort-v1",)'
NEW_CHOICE = b'choices=("runtime120-readable16-proof-v1",)'


def need(value, message):
    if not value:
        raise ValueError(message)


def inspect_unarmed(environment=None):
    source = physical._physical(ORIGINAL)
    derived = physical._physical(DERIVED)
    need(source.count(OLD_IMPORT) == 3 and source.count(OLD_CHOICE) == 1,
         'retained Map proof checker shape changed')
    expected = source.replace(OLD_IMPORT, NEW_IMPORT).replace(OLD_CHOICE, NEW_CHOICE)
    need(derived == expected and derived.count(NEW_IMPORT) == 3
         and derived.count(NEW_CHOICE) == 1,
         'runtime120 Map proof checker has unreviewed edit')
    old_tree = ast.parse(source, filename=ORIGINAL['path'])
    new_tree = ast.parse(derived, filename=DERIVED['path'])
    imports = [node for node in ast.walk(old_tree)
               if isinstance(node, ast.ImportFrom)
               and node.module == 'current_extended_sources']
    need(len(imports) == 3, 'three old source-helper imports required')
    for node in imports:
        node.module = 'current_extended_sources_proof_runtime120'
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
    keyword[0].value = ast.parse("('runtime120-readable16-proof-v1',)", mode='eval').body
    need(ast.dump(old_tree, include_attributes=False)
         == ast.dump(new_tree, include_attributes=False),
         'runtime120 Map proof checker AST differs beyond fixed source selection')
    context = helper.inspect_unarmed(environment)
    need(context['status'] == 'UNARMED_MAP_PROOF_SOURCE_ONLY'
         and context['runtimeInputPaths'] == 838
         and context['originalGoldens'] == 108,
         'signed runtime120 input and golden source review required')
    return {'status': 'UNARMED_MAP_PROOF_STATIC_DERIVATION_ONLY',
            'originalCheckerSHA256': hashlib.sha256(source).hexdigest(),
            'derivedCheckerSHA256': hashlib.sha256(derived).hexdigest(),
            'profile': helper.PROFILE,
            'runtimeInputAggregateSHA256': context['runtimeInputAggregateSHA256'],
            'runtimeInputPaths': 838, 'originalGoldens': 108,
            'sdkExecuted': False, 'proofExecuted': False,
            'fundedApplicationQualified': False}


if __name__ == '__main__':
    print(json.dumps(inspect_unarmed(), sort_keys=True))
