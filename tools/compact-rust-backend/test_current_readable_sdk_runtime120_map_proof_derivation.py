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

"""Source-only Map proof derivation and no-grant refusals."""

import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import current_extended_sources_proof_runtime120 as helper
import current_readable_sdk_runtime120_map_proof_derivation as derived
import current_readable_sdk_runtime120_candidate as candidate


class Runtime120MapProofSourceTests(unittest.TestCase):
    def test_exact_copy_and_signed_source_are_unarmed(self):
        result = derived.inspect_unarmed(environment={})
        self.assertEqual(result['status'], 'UNARMED_MAP_PROOF_STATIC_DERIVATION_ONLY')
        self.assertEqual(result['originalCheckerSHA256'], derived.ORIGINAL['sha256'])
        self.assertEqual(result['derivedCheckerSHA256'], derived.DERIVED['sha256'])
        self.assertEqual((result['runtimeInputPaths'], result['originalGoldens']),
                         (838, 108))
        for field in ('sdkExecuted', 'proofExecuted', 'fundedApplicationQualified'):
            self.assertIs(result[field], False)

    def test_changed_checker_and_mixed_marker_refuse(self):
        original = derived.physical._physical

        def changed(pin):
            body = original(pin)
            return body + b'\n# changed\n' if pin == derived.DERIVED else body

        with mock.patch.object(derived.physical, '_physical', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'unreviewed edit'):
                derived.inspect_unarmed(environment={})
        with self.assertRaisesRegex(ValueError, 'cannot arm Map proof'):
            helper.inspect_unarmed({helper.PROOF_MARKER: helper.sources.INPUT_AGGREGATE_SHA256})
        with self.assertRaisesRegex(ValueError, 'cannot arm Map proof'):
            helper.inspect_unarmed({'RUNTIME120_LOCAL_GO': '/missing/nonproof-go'})

    def test_direct_attempts_refuse_before_output(self):
        script = candidate.ROOT / derived.DERIVED['path']
        with tempfile.TemporaryDirectory(prefix='runtime120-map-proof-unarmed-') as temporary:
            root = Path(temporary)
            for profile, expected in ((helper.PROFILE, 'separate signed runtime120 Map proof grant required'),
                                      ('pr831-cohort-v1', 'invalid choice')):
                with self.subTest(profile=profile):
                    output = root / (profile + '-output')
                    result = subprocess.run([
                        sys.executable, '-B', str(script), '--readable-sdk',
                        '--readable-sdk-profile', profile,
                        '--compiler', str(root / 'absent-compiler'),
                        '--output', str(output),
                    ], cwd=candidate.ROOT, capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(expected, result.stderr)
                    self.assertFalse(output.exists())
        with self.assertRaisesRegex(ValueError, 'separate signed runtime120 Map proof grant required'):
            helper.source(candidate.ROOT / 'examples/rust_backend/map_size_expression.compact')


if __name__ == '__main__':
    unittest.main()
