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

"""Source-only controls for the original ten-case direct Fold proof owner."""

import ast
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import current_extended_sources_direct_fold_proof_runtime120 as fold

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / 'tools/compact-rust-backend'
ORIGINAL = TOOLS / 'check_direct_fold_proof.py'
DERIVED = TOOLS / 'check_direct_fold_proof_runtime120.py'


class DirectFoldProofSourceTests(unittest.TestCase):
    def test_original_checker_body_is_retained(self):
        original = ORIGINAL.read_text()
        expected = original.replace(
            'from current_extended_sources import ',
            'from current_extended_sources_direct_fold_proof_runtime120 import '
        ).replace(
            'choices=("pr831-cohort-v1",)',
            'choices=("runtime120-readable16-direct-fold-proof-v1",)'
        ).replace(
            'capture_output=True, text=True, timeout=30)',
            'capture_output=True, text=True, timeout=180)'
        )
        self.assertEqual(DERIVED.read_text(), expected)
        self.assertEqual(original.count('timeout=30'), 1)
        self.assertEqual(DERIVED.read_text().count('timeout=180'), 1)
        module = ast.parse(original)
        cases = next(node.value for node in module.body
                     if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == 'CASES'
                             for target in node.targets))
        self.assertEqual(tuple(ast.literal_eval(cases)), fold.CASES)
        self.assertEqual(len(fold.CASES), 10)

    def test_signed_unarmed_full_owner(self):
        result = fold.inspect_unarmed({})
        self.assertEqual(result['status'], 'UNARMED_DIRECT_FOLD_PROOF_SOURCE_ONLY')
        self.assertEqual(result['selectedCases'], 10)
        self.assertEqual(result['foldOriginalGoldens'], 50)
        self.assertEqual(result['expectedCommands'], 64)
        self.assertEqual(result['expectedCallProofs'], 11)
        self.assertEqual(result['runtimeInputPaths'], 838)
        self.assertFalse(result['proofGrantIssued'])
        self.assertFalse(result['proofExecuted'])
        self.assertFalse(result['fundedApplicationQualified'])

    def test_other_markers_and_grants_refuse(self):
        for environment in ({fold.PROOF_MARKER: 'x'},
                            {'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH': 'x'},
                            {'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH': 'x'},
                            {'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH': 'x'},
                            {'RUNTIME120_LOCAL_GO': 'x'},
                            {'RUNTIME120_MAP_PROOF_GO': 'x'},
                            {'RUNTIME120_LITERAL_VECTOR_PROOF_GO': 'x'},
                            {'RUNTIME120_VALUED_VECTOR_PROOF_GO': 'x'},
                            {'RUNTIME120_DIRECT_FOLD_PROOF_GO': 'x'}):
            with self.subTest(environment=environment):
                with self.assertRaisesRegex(ValueError, 'cannot arm'):
                    fold.inspect_unarmed(environment)

    def test_checker_refuses_before_output_without_fold_grant(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'proof-output'
            run = subprocess.run(
                [sys.executable, '-B', str(DERIVED), '--readable-sdk',
                 '--readable-sdk-profile', fold.PROFILE,
                 '--compiler', '/bin/true', '--output', str(output)],
                cwd=ROOT, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn('separate signed one-use direct Fold proof grant required',
                          run.stderr)
            self.assertFalse(output.exists())

    def test_direct_helper_selection_refuses_without_grant(self):
        for call in (lambda: fold.readable_sdk_profile(True, fold.PROFILE),
                     lambda: fold.current_environment({}, readable_sdk=True,
                                                      readable_profile=fold.PROFILE),
                     lambda: fold.source(ORIGINAL),
                     lambda: fold.goldens(ORIGINAL, readable_sdk=True,
                                          readable_profile=fold.PROFILE),
                     lambda: fold.inputs(readable_sdk=True,
                                         readable_profile=fold.PROFILE)):
            with self.subTest(call=call):
                with self.assertRaisesRegex(ValueError, 'separate signed one-use'):
                    call()


if __name__ == '__main__':
    unittest.main()
