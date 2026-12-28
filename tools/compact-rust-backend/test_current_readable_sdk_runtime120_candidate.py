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

"""Focused source/capture and historical-refusal controls for runtime120."""

import unittest
from unittest import mock

import current_extended_sources as historical
import current_readable_raw_runtime_successor as runtime
import current_readable_sdk_runtime120_candidate as candidate


class Runtime120ReadableCandidateTests(unittest.TestCase):
    def test_complete_source_and_original_golden_candidate_stays_unarmed(self):
        result = candidate.validate(candidate.load_manifest(), environment={})
        self.assertEqual((result['compilerSources'], result['runtimeSources'],
                          result['readableOwners'], result['originalGoldens']),
                         (69, 120, 16, 108))
        self.assertEqual(result['capturedCommit'],
                         '22030293fb7bddd004dd39d054857400e2f345ab')
        self.assertEqual(result['status'], 'UNARMED_SOURCE_AND_CAPTURE_ONLY')
        self.assertEqual(result['auditedGeneratedFiles'], 286)
        for key in ('qualified', 'readableSdkSelected', 'proofExecuted',
                    'source430Issued', 'nativeLinuxQualified',
                    'retainedReportChecked'):
            self.assertIs(result[key], False)
        self.assertFalse(hasattr(candidate, 'inputs'))
        self.assertFalse(hasattr(candidate, 'activate'))

    def test_historical_pr831_profile_still_refuses_live_runtime120(self):
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            historical.inputs(readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)

    def test_mismatched_live_runtime_pin_refuses_candidate(self):
        original = runtime.previous._physical_file

        def changed(path):
            body, pin = original(path)
            if path == 'runtime-rs/src/recording.rs':
                pin = dict(pin, sha256='0' * 64)
            return body, pin

        with mock.patch.object(runtime.previous, '_physical_file', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'runtime source|pin identity|live committed'):
                candidate.validate(candidate.load_manifest(), environment={})

    def test_missing_live_runtime_pin_refuses_candidate(self):
        original = runtime.previous._physical_file

        def missing(path):
            if path == 'runtime-rs/src/recording.rs':
                raise FileNotFoundError(path)
            return original(path)

        with mock.patch.object(runtime.previous, '_physical_file', side_effect=missing):
            with self.assertRaisesRegex(FileNotFoundError, 'runtime-rs/src/recording.rs'):
                candidate.validate(candidate.load_manifest(), environment={})

    def test_mixed_selector_and_unreviewed_report_refuse(self):
        manifest = candidate.load_manifest()
        with self.assertRaisesRegex(ValueError, 'mixed output/SDK selection'):
            candidate.validate(manifest, environment={
                'COMPACT_EXTENDED_READABLE_SDK_PROFILE': historical.PR831_PROFILE,
            })
        with self.assertRaisesRegex(ValueError, 'retained hosted report bytes differ'):
            candidate.validate(manifest, environment={}, report_body=b'{}')


if __name__ == '__main__':
    unittest.main()
