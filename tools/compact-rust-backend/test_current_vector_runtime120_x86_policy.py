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

"""Unsigned native x86 Vector56 expectation scope and refusal controls."""

import copy
import json
import subprocess
import unittest
from unittest import mock

import current_vector_runtime120_x86_capture as capture
import current_vector_runtime120_x86_policy as policy


class NativeVectorExpectationTests(unittest.TestCase):
    def test_capture_commit_must_remain_exact_ancestor(self):
        original = subprocess.run

        def detached(command, *args, **kwargs):
            if command[3] == 'merge-base':
                return subprocess.CompletedProcess(command, 1)
            return original(command, *args, **kwargs)

        with mock.patch.object(capture.subprocess, 'run', side_effect=detached):
            with self.assertRaisesRegex(ValueError, 'exact ancestor/tree'):
                capture._captured_commit()

    def test_unarmed_subject_has_exact_finite_capture_and_no_execution(self):
        result = policy.inspect_unsigned(environment={})
        self.assertEqual(result['status'], 'UNSIGNED_NATIVE_X86_EXPECTATION_CANDIDATE')
        self.assertEqual(result['platformScope'], ['Linux/x86_64'])
        self.assertEqual(result['counts'], capture.COUNTS)
        subject = capture.decode(policy._physical_file(policy.AUTHORITY)[0])
        self.assertEqual(subject['capture'], capture.CAPTURE)
        self.assertFalse(subject['capture']['producerNARIndependentlyAudited'])
        self.assertEqual(subject['outputAggregates']['stableMembersSHA256'],
                         capture.STABLE_AGGREGATE)
        self.assertEqual(subject['outputAggregates']['capturedRootMembersSHA256'],
                         capture.CAPTURED_ROOT_AGGREGATE)
        for key in ('qualified', 'sdkExecuted', 'proofExecuted',
                    'source430Issued', 'nativeLinuxQualified'):
            self.assertIs(result[key], False)

    def test_mixed_selector_and_changed_report_bytes_refuse(self):
        with self.assertRaisesRegex(ValueError, 'mixed'):
            capture.inspect_unarmed(environment={
                'COMPACT_VECTOR_QUALIFICATION_PROFILE': 'pr831-cohort-v1'})
        with self.assertRaisesRegex(ValueError, 'exact audited native Vector report'):
            capture.inspect_retained_report(b'{}', environment={})

    def test_unsigned_and_wrong_platform_expectation_selection_refuse(self):
        with mock.patch.object(policy.platform, 'system', return_value='Darwin'), \
             mock.patch.object(policy.platform, 'machine', return_value='arm64'):
            with self.assertRaisesRegex(ValueError, 'requires Linux/x86_64'):
                policy.expected_original_output_hashes(
                    'stateful_product_vector_widening/aliases', environment={})
        with mock.patch.object(policy.platform, 'system', return_value='Linux'), \
             mock.patch.object(policy.platform, 'machine', return_value='x86_64'):
            with self.assertRaisesRegex(ValueError, 'signed native x86 Vector expectation policy required'):
                policy.expected_original_output_hashes(
                    'stateful_product_vector_widening/aliases', environment={})
        with self.assertRaisesRegex(ValueError, 'separate signed native Vector SDK-execution grant'):
            policy.execute()

    def test_changed_aggregate_and_code_pin_refuse_before_signing(self):
        body, pin = policy._physical_file(policy.AUTHORITY)
        original = policy._physical_file
        for change in ('aggregate', 'code'):
            subject = copy.deepcopy(capture.decode(body))
            if change == 'aggregate':
                subject['outputAggregates']['capturedOutputFilesSHA256'] = '0' * 64
            else:
                subject['codeClosure']['candidate']['sha256'] = '0' * 64
            modified = json.dumps(subject, indent=2, sort_keys=True).encode() + b'\n'

            def replaced(name):
                return (modified, pin) if name == policy.AUTHORITY else original(name)

            with self.subTest(change=change), \
                 mock.patch.object(policy, '_physical_file', side_effect=replaced):
                with self.assertRaisesRegex(ValueError, 'exact finite native x86'):
                    policy.inspect_unsigned(environment={})


if __name__ == '__main__':
    unittest.main()
