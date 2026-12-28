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

"""Unsigned controls before a separately reviewed runtime120 policy signing."""

import json
import unittest
from unittest import mock

import current_extended_sources as historical
import current_readable_raw_runtime_successor as runtime
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_policy as policy


class Runtime120ReadablePolicyTests(unittest.TestCase):
    def test_complete_unsigned_proposal_has_no_execution_grant(self):
        result = policy.inspect_candidate(environment={})
        self.assertEqual((result['readableOwners'], result['originalGoldens']), (16, 108))
        self.assertEqual(result['status'], 'UNSIGNED_UNARMED_POLICY_CANDIDATE')
        self.assertEqual(result['proposedGrant'], policy.GRANT)
        for key in ('qualified', 'readableSdkSelected', 'sdkExecuted',
                    'proofExecuted', 'source430Issued'):
            self.assertIs(result[key], False)
        self.assertFalse(hasattr(policy, 'inputs'))
        self.assertFalse(hasattr(policy, 'activate'))
        self.assertFalse(hasattr(policy, 'compare_signed'))

    def test_unsigned_policy_cannot_return_expectations(self):
        with self.assertRaisesRegex(ValueError, 'signed runtime120 readable output policy required'):
            policy.expected_goldens(historical.READABLE_OWNERS[0], environment={})

    def test_changed_subject_and_code_pin_refused(self):
        original = policy._physical_file

        def changed(path):
            body, pin = original(path)
            if path == policy.AUTHORITY:
                value = json.loads(body)
                value['candidateCode']['sha256'] = '0' * 64
                body = json.dumps(value).encode()
            return body, pin

        with mock.patch.object(policy, '_physical_file', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'finite runtime120 readable golden-expectation'):
                policy.inspect_candidate(environment={})

    def test_runtime_pin_and_golden_membership_refuse_policy(self):
        previous = runtime.previous._physical_file

        def missing(path):
            if path == 'runtime-rs/src/recording.rs':
                raise FileNotFoundError(path)
            return previous(path)

        with mock.patch.object(runtime.previous, '_physical_file', side_effect=missing):
            with self.assertRaisesRegex(FileNotFoundError, 'runtime-rs/src/recording.rs'):
                policy.inspect_candidate(environment={})
        with mock.patch.object(candidate, '_golden_entries', return_value=[]):
            with self.assertRaisesRegex(ValueError, 'audited hosted golden identities'):
                policy.inspect_candidate(environment={})

    def test_mixed_marker_and_historical_pr831_refusal(self):
        with self.assertRaisesRegex(ValueError, 'mixed output/SDK selection'):
            policy.inspect_candidate(environment={
                'COMPACT_EXTENDED_READABLE_SDK_PROFILE': historical.PR831_PROFILE,
            })
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            historical.inputs(readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)


if __name__ == '__main__':
    unittest.main()
