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

"""Verify one additive, still-unarmed unit-mutation-initializer wrappers checker derivation.

The original checker and historical PR831 route remain byte-identical. This
static same-directory copy changes three import-module references and one
argparse choice. Its runtime120 helper refuses every checker-facing call, so
verifying the copy does not grant SDK execution or output qualification.
"""

import ast
import json

import current_readable_sdk_runtime120_actor as actor
import current_extended_sources_runtime120 as helper
import current_readable_sdk_runtime120_candidate as candidate

ORIGINAL = {
    'path': 'tools/compact-rust-backend/check_unit_mutation_initializers.py',
    'bytes': 22575,
    'sha256': '55f00348321929c5f506d93f53a040df8faf57d4c9ad456c635538bdfb6ce949',
    'mode': '100644',
}
DERIVED = {
    'path': 'tools/compact-rust-backend/check_unit_mutation_initializers_runtime120.py',
    'bytes': 22617,
    'sha256': 'aeec3d2ca55d7569f1ccbbea160f717b76cb744d0991bd1c40c552af5b308fcd',
    'mode': '100644',
}
OLD_IMPORT = b'from current_extended_sources import'
NEW_IMPORT = b'from current_extended_sources_runtime120 import'
OLD_CHOICE = b'choices=("pr831-cohort-v1",)'
NEW_CHOICE = b'choices=("runtime120-readable16-v1",)'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def _derivation():
    need(actor.load_manifest()['checkers']['unit-mutation-initializers'] == ORIGINAL,
         'original unit-mutation-initializer wrappers checker differs from reviewed actor allowlist')
    original = candidate.physical._physical(ORIGINAL)
    derived = candidate.physical._physical(DERIVED)
    need(original.count(OLD_IMPORT) == 3 and original.count(OLD_CHOICE) == 1
         and original.count(NEW_IMPORT) == 0
         and original.count(NEW_CHOICE) == 0,
         'exact three imports and one old profile choice required')
    expected = original.replace(OLD_IMPORT, NEW_IMPORT).replace(OLD_CHOICE, NEW_CHOICE)
    need(derived == expected and derived.count(NEW_IMPORT) == 3
         and derived.count(NEW_CHOICE) == 1
         and derived.count(OLD_IMPORT) == 0
         and derived.count(OLD_CHOICE) == 0,
         'runtime120 checker has unreviewed text change')
    old_ast = ast.parse(original, filename=ORIGINAL['path'])
    new_ast = ast.parse(derived, filename=DERIVED['path'])
    imports = [node for node in ast.walk(old_ast)
               if isinstance(node, ast.ImportFrom)
               and node.module == 'current_extended_sources']
    need(len(imports) == 3,
         'exact original checker import-module AST shape required')
    for node in imports:
        node.module = 'current_extended_sources_runtime120'
    choices = [node for node in ast.walk(old_ast)
               if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute)
               and node.func.attr == 'add_argument'
               and node.args and isinstance(node.args[0], ast.Constant)
               and node.args[0].value == '--readable-sdk-profile']
    need(len(choices) == 1, 'one explicit readable profile argument required')
    choice = [keyword for keyword in choices[0].keywords if keyword.arg == 'choices']
    need(len(choice) == 1
         and ast.literal_eval(choice[0].value) == ('pr831-cohort-v1',),
         'original checker profile choices differ')
    choice[0].value = ast.parse("('runtime120-readable16-v1',)", mode='eval').body
    need(ast.dump(old_ast, include_attributes=False)
         == ast.dump(new_ast, include_attributes=False),
         'runtime120 checker has unreviewed AST change')
    return derived


def inspect_unarmed(environment=None):
    """Bind the static derivation to signed 838-input source context only."""
    derived = _derivation()
    context = helper.inspect_unarmed(environment)
    need(context['status'] == 'UNARMED_SOURCE_INPUTS_ONLY'
         and context['runtimeInputPaths'] == 838
         and context['originalGoldens'] == 108
         and context['sdkExecuted'] is False,
         'unarmed runtime120 readable source context required')
    return {'status': 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY',
            'originalCheckerSHA256': ORIGINAL['sha256'],
            'derivedCheckerSHA256': DERIVED['sha256'],
            'derivedBytes': len(derived), 'importRewrites': 3,
            'argparseChoiceRewrites': 1,
            'runtimeInputPaths': 838, 'originalGoldens': 108,
            'qualified': False, 'readableSdkSelected': False,
            'sdkExecuted': False, 'source430Issued': False,
            'proofExecuted': False}


if __name__ == '__main__':
    print(json.dumps(inspect_unarmed(), sort_keys=True))
