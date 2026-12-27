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

"""Focused fail-closed tests for the unarmed Vector 120 native seam."""

import unittest
from unittest import mock

import current_vector_native_120_preflight as preflight


class NativeVector120PreflightTests(unittest.TestCase):
    def test_actual_signed_source_shape_and_frozen_owner_inverse(self):
        result = preflight.inspect_unarmed(preflight.profile.PROFILE, {})
        self.assertEqual(result['state'], 'SOURCE_ONLY_NOT_ADMITTED')
        self.assertEqual(result['descriptor']['runtimeSources'], 120)
        self.assertEqual(result['descriptor']['source69SHA256'], preflight.profile.SOURCE69)
        self.assertEqual({role: row['canonicalOwnerSHA256'] for role, row in result['ownerInverse'].items()}, {
            'product': 'b8a3a1499e150c9d94f9e1777901631a6bafeee0de054f7fef4906277b565adb',
            'literal': '315c1ed4e71ac2af9771f6df4df8309464e6a10f49fba5b70c53452409bc44ad',
        })
        for key in ('qualified', 'nativeLinuxQualified', 'source430Issued', 'proofExecuted'):
            self.assertIs(result[key], False)

    def test_pr831_and_unknown_profiles_refuse_before_sdk(self):
        for requested in ('d2', 'pr831-cohort-v1', '', 'unknown'):
            with self.subTest(requested=requested), mock.patch.object(preflight.profile, 'inspect_unarmed',
                                                                      side_effect=AssertionError('SDK must not run')):
                with self.assertRaisesRegex(ValueError, 'explicit Vector 120 profile required'):
                    preflight.inspect_unarmed(requested, {})

    def test_mixed_current_profile_refuses(self):
        for marker in ('COMPACT_CURRENT_READABLE_RAW_EPOCH', 'COMPACT_VECTOR_QUALIFICATION_PROFILE'):
            with self.subTest(marker=marker):
                with self.assertRaisesRegex(ValueError, 'mixed native Vector 120 profile'):
                    preflight.inspect_unarmed(preflight.profile.PROFILE, {marker: 'pr831-cohort-v1'})

    def test_x86_stays_outside_signed_sdk_scope(self):
        with (mock.patch.object(preflight.profile.platform, 'system', return_value='Linux'),
              mock.patch.object(preflight.profile.platform, 'machine', return_value='x86_64')):
            with self.assertRaisesRegex(ValueError, 'outside signed SDK scope'):
                preflight.inspect_unarmed(preflight.profile.PROFILE, {})

    def test_old_owner_body_and_unknown_role_refuse(self):
        legacy = preflight._legacy_driver()
        spec = preflight.profile.OWNERS['product']
        current = preflight.profile.sdk.historical._physical(spec['code'])
        prior = current.replace(preflight.NEW_OPTIN, legacy.CURRENT_OWNER_OPTIN, 1)
        self.assertNotEqual(prior, current)
        with self.assertRaisesRegex(ValueError, 'whole current Vector 120 owner differs'):
            preflight.inverse_owner(prior, 'product', legacy)
        with self.assertRaisesRegex(ValueError, 'only the two original Vector owners'):
            preflight.inverse_owner(current, 'other', legacy)

    def test_cli_requires_exact_head_before_source_preflight(self):
        with mock.patch.object(preflight, 'inspect_unarmed', side_effect=AssertionError('must not preflight')):
            with self.assertRaisesRegex(ValueError, 'exact clean Vector 120 source HEAD/tree'):
                preflight.main(['--profile', preflight.profile.PROFILE,
                                '--expected-head', '0' * 40, '--expected-tree', '0' * 40])

    def test_cli_refuses_source_change_after_preflight(self):
        head, tree = 'a' * 40, 'b' * 40
        answers = iter((head, tree, '', head, tree, ' M owner.py'))
        with (mock.patch.object(preflight.subprocess, 'check_output',
                                side_effect=lambda *args, **kwargs: next(answers)),
              mock.patch.object(preflight, 'inspect_unarmed', return_value={'state': 'SOURCE_ONLY_NOT_ADMITTED'})):
            with self.assertRaisesRegex(ValueError, 'changed during preflight'):
                preflight.main(['--profile', preflight.profile.PROFILE,
                                '--expected-head', head, '--expected-tree', tree])


if __name__ == '__main__':
    unittest.main()
