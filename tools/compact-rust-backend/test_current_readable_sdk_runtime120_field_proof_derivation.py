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

"""Source-only Field proof derivation, exact owner, and no-grant refusals."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import current_extended_sources_field_proof_runtime120 as helper
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_field_proof_derivation as derived


class Runtime120FieldProofSourceTests(unittest.TestCase):
    def test_exact_copy_and_signed_owner_are_unarmed(self):
        result = derived.inspect_unarmed(environment={})
        self.assertEqual(result['status'],
                         'UNARMED_FIELD_PROOF_STATIC_DERIVATION_ONLY')
        self.assertEqual(result['originalCheckerSHA256'], derived.ORIGINAL['sha256'])
        self.assertEqual(result['derivedCheckerSHA256'], derived.DERIVED['sha256'])
        self.assertEqual((result['runtimeInputPaths'], result['originalGoldens'],
                          result['fieldOriginalGoldens']), (838, 108, 7))
        self.assertEqual((result['importRewrites'], result['argparseChoiceRewrites'],
                          result['changedIRTimeoutSeconds']), (3, 1, 180))
        self.assertEqual(result['proofEpoch'], helper.PROOF_EPOCH)
        self.assertEqual(helper.CASE, 'field-return-wrappers')
        self.assertEqual(helper.OWNER, 'field-return-wrappers-source')
        for field in ('sdkExecuted', 'proofExecuted', 'fundedApplicationQualified'):
            self.assertIs(result[field], False)

    def test_changed_copy_and_foreign_grants_refuse(self):
        physical = derived.physical._physical

        def changed(pin):
            body = physical(pin)
            return body + b'\n# changed\n' if pin == derived.DERIVED else body

        with mock.patch.object(derived.physical, '_physical', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'unreviewed edit'):
                derived.inspect_unarmed(environment={})
        for environment in (
            {helper.PROOF_MARKER: helper.PROOF_EPOCH},
            {'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH': '/missing/map'},
            {'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH': '/missing/literal'},
            {'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH': '/missing/valued'},
            {'COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH': '/missing/fold'},
            {'RUNTIME120_LOCAL_GO': '/missing/local-go'},
            {'RUNTIME120_MAP_PROOF_GO': '/missing/map-go'},
            {'RUNTIME120_LITERAL_VECTOR_PROOF_GO': '/missing/literal-go'},
            {'RUNTIME120_VALUED_VECTOR_PROOF_GO': '/missing/valued-go'},
            {'RUNTIME120_DIRECT_FOLD_PROOF_GO': '/missing/fold-go'},
            {'RUNTIME120_FIELD_PROOF_GO': '/missing/field-go'},
        ):
            with self.subTest(environment=environment):
                with self.assertRaisesRegex(ValueError, 'cannot arm Field return wrappers proof'):
                    helper.inspect_unarmed(environment)

    def test_selectors_refuse_before_output_or_keys(self):
        script = candidate.ROOT / derived.DERIVED['path']
        with tempfile.TemporaryDirectory(prefix='runtime120-field-proof-unarmed-') as temp:
            root = Path(temp)
            for profile, expected in (
                (helper.PROFILE, 'separate signed one-use Field return wrappers proof grant required'),
                ('pr831-cohort-v1', 'invalid choice'),
            ):
                with self.subTest(profile=profile):
                    output = root / (profile + '-output')
                    target = root / (profile + '-target')
                    environment = {key: value for key, value in os.environ.items()
                                   if not key.startswith('RUNTIME120_')
                                   and not key.startswith('COMPACT_RUNTIME120_')}
                    run = subprocess.run([
                        sys.executable, '-B', str(script), '--readable-sdk',
                        '--readable-sdk-profile', profile,
                        '--compiler', str(root / 'absent-compiler'),
                        '--target-dir', str(target), '--output', str(output),
                    ], cwd=candidate.ROOT, env=environment,
                        capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(run.returncode, 0)
                    self.assertIn(expected, run.stderr)
                    self.assertFalse(output.exists())
                    self.assertFalse(target.exists())
            self.assertEqual(sorted(root.iterdir()), [])
        for action in (
            lambda: helper.source(candidate.ROOT / helper.ORIGINAL_SOURCE['path']),
            lambda: helper.goldens(candidate.ROOT / helper.READABLE_SOURCE['path'],
                                   readable_sdk=True, readable_profile=helper.PROFILE),
            lambda: helper.inputs(readable_sdk=True, readable_profile=helper.PROFILE),
            lambda: helper.current_environment({}, readable_sdk=True,
                                               readable_profile=helper.PROFILE),
            lambda: helper.readable_sdk_profile(True, helper.PROFILE),
        ):
            with self.assertRaisesRegex(ValueError,
                                        'separate signed one-use Field return wrappers proof grant required'):
                action()


if __name__ == '__main__':
    unittest.main()
