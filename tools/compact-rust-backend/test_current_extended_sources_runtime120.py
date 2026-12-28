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

"""Runtime120 838-path source projection and closed checker-facing API."""

import copy
import unittest
from unittest import mock

import current_extended_sources as historical
import current_extended_sources_runtime120 as helper
import current_readable_raw as raw
import current_readable_raw_runtime_view as view
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_policy as policy


class Runtime120ExtendedInputsTests(unittest.TestCase):
    def test_exact_signed_838_input_projection_stays_source_only(self):
        result = helper.inspect_unarmed(environment={})
        self.assertEqual(result['status'], 'UNARMED_SOURCE_INPUTS_ONLY')
        self.assertEqual((result['historicalInputPaths'],
                          result['pr831OverlappingPaths'],
                          result['pr831ChangedFromHistorical'],
                          result['runtime120UnchangedOverlaps'],
                          result['runtime120ChangedOverlaps'],
                          result['runtime120AddedPaths'],
                          result['runtimeInputPaths']),
                         (836, 118, 3, 116, 2, 2, 838))
        self.assertEqual(result['runtimeInputAggregateSHA256'],
                         helper.INPUT_AGGREGATE_SHA256)
        self.assertEqual((result['compilerSources'], result['runtimeSources'],
                          result['readableOwners'], result['originalGoldens']),
                         (69, 120, 16, 108))
        for key in ('qualified', 'readableSdkSelected', 'sdkExecuted',
                    'source430Issued', 'proofExecuted'):
            self.assertIs(result[key], False)

    def test_all_checker_facing_routes_refuse_before_execution(self):
        routes = (helper.readable_sdk_profile, helper.current_environment,
                  helper.inputs, helper.source, helper.goldens)
        for route in routes:
            with self.subTest(route=route.__name__), self.assertRaisesRegex(
                    ValueError, 'separate signed runtime120 SDK-execution grant required'):
                route()
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            historical.inputs(readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)

    def test_inherited_mixed_marker_and_missing_signature_refuse(self):
        for env in ({'COMPACT_EXTENDED_READABLE_SDK_PROFILE': helper.__name__},
                    {'COMPACT_RUNTIME120_READABLE_SDK_EPOCH': 'spoof'},
                    {'COMPACT_VECTOR_QUALIFICATION_PROFILE': 'spoof'}):
            with self.subTest(env=env), self.assertRaisesRegex(ValueError, 'mixed'):
                helper.inspect_unarmed(environment=env)
        original = policy._physical_file

        def no_signature(path):
            if path == policy.SIGNATURE:
                raise FileNotFoundError(path)
            return original(path)

        with mock.patch.object(policy, '_physical_file', side_effect=no_signature):
            with self.assertRaisesRegex(ValueError, 'signed runtime120 readable output policy required'):
                helper.inspect_unarmed(environment={})

    def test_old_pr831_and_new_runtime_replacement_sets_are_exact(self):
        old_active = raw._active_view

        def extra_pr831_change():
            data = copy.deepcopy(old_active())
            data['familySDK']['sharedMetadata']['runtimePins'][0]['sha256'] = '0' * 64
            return data

        with mock.patch.object(raw, '_active_view', side_effect=extra_pr831_change):
            with self.assertRaisesRegex(ValueError, 'only three accepted PR831 runtime successors'):
                helper._project_runtime_inputs()
        original_view = view.validate

        def missing_runtime120_change(value):
            data = copy.deepcopy(original_view(value))
            old = {pin['path']: pin for pin in old_active()['familySDK']['sharedMetadata']['runtimePins']}
            pins = data['table']['familySDK']['sharedMetadata']['runtimePins']
            for index, pin in enumerate(pins):
                if pin['path'] == 'runtime-rs/src/recording.rs':
                    pins[index] = old[pin['path']]
            return data

        with mock.patch.object(view, 'validate', side_effect=missing_runtime120_change):
            with self.assertRaisesRegex(ValueError, 'only two runtime120 replacements'):
                helper._project_runtime_inputs()

    def test_missing_noncurrent_input_and_changed_golden_refuse(self):
        historic = {pin['path'] for pin in historical._readable_rows()['runtime']}
        current = {pin['path'] for pin in view.validate(view.load_manifest())[
            'table']['familySDK']['sharedMetadata']['runtimePins']}
        missing = sorted(historic - current)[0]
        original = candidate.physical._physical

        def absent(pin):
            if pin['path'] == missing:
                raise FileNotFoundError(missing)
            return original(pin)

        with mock.patch.object(candidate.physical, '_physical', side_effect=absent):
            with self.assertRaisesRegex(FileNotFoundError, missing):
                helper.inspect_unarmed(environment={})
        with mock.patch.object(candidate, '_golden_entries', return_value=[]):
            with self.assertRaisesRegex(ValueError, 'audited hosted golden identities'):
                helper.inspect_unarmed(environment={})


if __name__ == '__main__':
    unittest.main()
