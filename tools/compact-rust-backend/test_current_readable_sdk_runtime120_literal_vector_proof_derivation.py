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

"""Source-only literal Vector proof derivation and no-grant refusals."""

import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import current_extended_sources_literal_vector_proof_runtime120 as helper
import current_readable_sdk_runtime120_literal_vector_proof_derivation as derived
import current_readable_sdk_runtime120_candidate as candidate


class Runtime120LiteralVectorProofSourceTests(unittest.TestCase):
    def test_exact_copy_and_signed_literal_source_are_unarmed(self):
        result = derived.inspect_unarmed(environment={})
        self.assertEqual(result['status'],
                         'UNARMED_LITERAL_VECTOR_PROOF_STATIC_DERIVATION_ONLY')
        self.assertEqual(result['originalCheckerSHA256'], derived.ORIGINAL['sha256'])
        self.assertEqual(result['derivedCheckerSHA256'], derived.DERIVED['sha256'])
        self.assertEqual((result['runtimeInputPaths'], result['originalGoldens'],
                          result['literalOriginalGoldens']), (838, 108, 7))
        self.assertEqual(result['heldCase'], 'constant-valued-vector-indices')
        for field in ('sdkExecuted', 'proofExecuted', 'fundedApplicationQualified'):
            self.assertIs(result[field], False)

    def test_changed_checker_and_mixed_grants_refuse(self):
        original = derived.physical._physical

        def changed(pin):
            body = original(pin)
            return body + b'\n# changed\n' if pin == derived.DERIVED else body

        with mock.patch.object(derived.physical, '_physical', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'unreviewed edit'):
                derived.inspect_unarmed(environment={})
        for environment in (
            {helper.PROOF_MARKER: helper.sources.INPUT_AGGREGATE_SHA256},
            {'RUNTIME120_LOCAL_GO': '/missing/nonproof-go'},
            {'RUNTIME120_MAP_PROOF_GO': '/missing/map-go'},
        ):
            with self.subTest(environment=environment):
                with self.assertRaisesRegex(ValueError, 'cannot arm literal Vector proof'):
                    helper.inspect_unarmed(environment)

    def test_both_checker_cases_refuse_before_output(self):
        script = candidate.ROOT / derived.DERIVED['path']
        with tempfile.TemporaryDirectory(prefix='runtime120-literal-vector-proof-unarmed-') as temporary:
            root = Path(temporary)
            for valued in (False, True):
                for profile, expected in (
                    (helper.PROFILE, 'separate signed one-use literal Vector proof grant required'),
                    ('pr831-cohort-v1', 'invalid choice'),
                ):
                    with self.subTest(valued=valued, profile=profile):
                        output = root / f'{valued}-{profile}-output'
                        argv = [sys.executable, '-B', str(script), '--readable-sdk',
                                '--readable-sdk-profile', profile,
                                '--compiler', str(root / 'absent-compiler'),
                                '--output', str(output)]
                        if valued:
                            argv.append('--constant-valued-indices')
                        result = subprocess.run(argv, cwd=candidate.ROOT,
                                                capture_output=True, text=True,
                                                timeout=30)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(expected, result.stderr)
                        self.assertFalse(output.exists())
        for action in (
            lambda: helper.source(candidate.ROOT /
                                  'examples/rust_backend/constant_vector_projection.compact'),
            lambda: helper.goldens('/absent/golden', readable_sdk=True,
                                   readable_profile=helper.PROFILE),
            lambda: helper.inputs(readable_sdk=True, readable_profile=helper.PROFILE),
            lambda: helper.current_environment({}, readable_sdk=True,
                                               readable_profile=helper.PROFILE),
        ):
            with self.assertRaisesRegex(ValueError,
                                        'separate signed one-use literal Vector proof grant required'):
                action()


if __name__ == '__main__':
    unittest.main()
