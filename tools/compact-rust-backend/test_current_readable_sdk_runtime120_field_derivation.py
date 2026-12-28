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

"""Exact static Field-return wrappers derivation and pre-execution refusal controls."""

import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import current_extended_sources as historical
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_field_derivation as derived
import current_readable_sdk_runtime120_toolchain_preflight as producer
import verify_current_readable_sdk_runtime120_preflight as verifier


class StaticRuntime120FieldReturnWrappersTests(unittest.TestCase):
    def test_producer_and_independent_verifier_case_tables_match(self):
        self.assertEqual(producer.CASES[producer.FIELD_CASE]['owner'],
                         'field-return-wrappers-source')
        self.assertEqual(producer.CASES[producer.FIELD_CASE]['goldens'], 7)
        self.assertEqual(producer.CASES[producer.FIELD_CASE]['schema'],
                         verifier.CASES[producer.FIELD_CASE]['schema'])
        self.assertEqual(producer._binding_paths(producer.FIELD_CASE),
                         {name: candidate.physical._physical_file(path)[1]
                          for name, path in verifier._binding_paths(
                              producer.FIELD_CASE).items()})

    def test_static_copy_is_exact_and_unarmed_with_signed_inputs(self):
        result = derived.inspect_unarmed(environment={})
        self.assertEqual(result['status'], 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY')
        self.assertEqual((result['importRewrites'], result['argparseChoiceRewrites'],
                          result['runtimeInputPaths'], result['originalGoldens']),
                         (3, 1, 838, 108))
        self.assertEqual(result['originalCheckerSHA256'], derived.ORIGINAL['sha256'])
        self.assertEqual(result['derivedCheckerSHA256'], derived.DERIVED['sha256'])
        for key in ('qualified', 'readableSdkSelected', 'sdkExecuted',
                    'source430Issued', 'proofExecuted'):
            self.assertIs(result[key], False)

    def test_extra_derived_change_and_missing_original_refuse(self):
        original = candidate.physical._physical

        def changed(pin):
            body = original(pin)
            if pin == derived.DERIVED:
                return body + b'\n# unreviewed change\n'
            return body

        with mock.patch.object(candidate.physical, '_physical', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'unreviewed text change'):
                derived._derivation()

        def missing(pin):
            if pin == derived.ORIGINAL:
                raise FileNotFoundError(pin['path'])
            return original(pin)

        with mock.patch.object(candidate.physical, '_physical', side_effect=missing):
            with self.assertRaisesRegex(FileNotFoundError,
                                        'check_field_return_wrappers.py'):
                derived._derivation()

    def test_direct_new_profile_and_historical_profile_refuse_before_output(self):
        script = candidate.ROOT / derived.DERIVED['path']
        with tempfile.TemporaryDirectory(prefix='runtime120-static-refusal-') as temporary:
            root = Path(temporary)
            for profile, expected in (
                ('runtime120-readable16-v1',
                 'separate signed runtime120 SDK-execution grant required'),
                (historical.PR831_PROFILE, 'invalid choice'),
            ):
                with self.subTest(profile=profile):
                    output, report = root / (profile + '-output'), root / (profile + '-report.json')
                    command = [sys.executable, '-B', str(script), '--readable-sdk',
                               '--readable-sdk-profile', profile,
                               '--compiler', str(root / 'compiler-absent'),
                               '--output', str(output), '--report', str(report),
                               '--ts-runtime', str(root / 'runtime-absent')]
                    result = subprocess.run(command, cwd=candidate.ROOT,
                                            capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(expected, result.stderr)
                    self.assertFalse(output.exists())
                    self.assertFalse(report.exists())
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            historical.inputs(readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)


if __name__ == '__main__':
    unittest.main()
