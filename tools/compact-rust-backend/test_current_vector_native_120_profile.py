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

"""Source-only tests for the unarmed native Vector 120 descriptor."""

import ast
import copy
import hashlib
import json
import stat
import unittest
from unittest import mock

import current_vector_native_120_profile as profile
import current_vector_qualification as legacy_qualification


class NativeVector120ProfileTests(unittest.TestCase):
    def test_sealed_native_code_pins_match_live_files(self):
        # Source-only preflight: the isolated native entry cannot be imported here.
        root = profile.ROOT
        entry = ast.parse((root / '.github/scripts/native_vector_entry.py').read_bytes())
        pins = next(ast.literal_eval(node.value) for node in entry.body
                    if isinstance(node, ast.Assign) and any(
                        isinstance(target, ast.Name) and target.id == 'PINS'
                        for target in node.targets))
        actor = json.loads((root / '.github/vector-native-pr831-v1/actor-plan.json').read_bytes())
        delegation = json.loads((root / '.github/vector-native-pr831-v1/delegation.json').read_bytes())
        self.assertEqual(pins, actor['code'])
        self.assertTrue({
            'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns.py',
            'tools/compact-rust-backend/check_stateful_product_vector_widening.py',
        } <= set(delegation['code']))
        for path, pin in delegation['code'].items():
            self.assertEqual(pin, pins[path])
        for path, pin in pins.items():
            with self.subTest(path=path):
                physical = root / path
                role = physical.lstat()
                self.assertTrue(stat.S_ISREG(role.st_mode))
                self.assertEqual(role.st_nlink, 1)
                self.assertEqual(role.st_size, pin['bytes'])
                self.assertEqual(hashlib.sha256(physical.read_bytes()).hexdigest(),
                                 pin['sha256'])

    def test_actual_signed_sdk_and_original_owners_are_source_only(self):
        if profile.platform.system() == 'Linux' and profile.platform.machine() == 'x86_64':
            with mock.patch.object(profile.sdk, '_signed_context') as signed:
                with self.assertRaisesRegex(ValueError, 'outside signed SDK scope'):
                    profile.inspect_unarmed({})
                signed.assert_not_called()
            return
        result = profile.inspect_unarmed({})
        self.assertEqual(result['profile'], profile.PROFILE)
        self.assertEqual(result['state'], 'UNARMED_SOURCE_DESCRIPTOR')
        self.assertEqual(result['runtimeSources'], 120)
        self.assertEqual(result['source69SHA256'], profile.SOURCE69)
        self.assertEqual(profile.SOURCE69, legacy_qualification.CURRENT_SOURCE69)
        self.assertEqual({key: (row['sources'], row['cases']) for key, row in result['owners'].items()},
                         {'product': (25, 32), 'literal': (31, 50)})
        for key in ('qualified', 'nativeLinuxQualified', 'proofExecuted', 'source430Issued'):
            self.assertIs(result[key], False)

    def test_mixed_profile_markers_refuse_before_signed_sdk(self):
        for marker in (*profile.MIXED_MARKERS, 'COMPACT_VECTOR_QUALIFICATION_PROFILE'):
            with self.subTest(marker=marker), mock.patch.object(profile.sdk, '_signed_context',
                                                                  side_effect=AssertionError('SDK must not run')):
                with self.assertRaisesRegex(ValueError, 'mixed native Vector 120'):
                    profile.inspect_unarmed({marker: 'x'})

    def test_x86_refuses_before_signed_sdk(self):
        with (mock.patch.object(profile.platform, 'system', return_value='Linux'),
              mock.patch.object(profile.platform, 'machine', return_value='x86_64'),
              mock.patch.object(profile.sdk, '_signed_context',
                                side_effect=AssertionError('SDK must not run'))):
            with self.assertRaisesRegex(ValueError, 'outside signed SDK scope'):
                profile.inspect_unarmed({})

    def test_original_manifest_roster_drift_refuses(self):
        spec = profile.OWNERS['product']
        read = profile.sdk.historical._physical

        def changed(pin):
            body = read(pin)
            if pin == spec['sourcesManifest']:
                rows = json.loads(body)
                rows[0]['source'] = 'different'
                return json.dumps(rows).encode()
            return body

        with mock.patch.object(profile.sdk.historical, '_physical', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'consumer cases differ'):
                profile._owner('product', spec)

    def test_original_source_byte_drift_refuses(self):
        spec = profile.OWNERS['literal']
        read = profile.sdk.historical._physical_file

        def changed(path):
            body, pin = read(path)
            if path.endswith('/alias.compact'):
                pin = dict(pin, sha256='0' * 64)
            return body, pin

        with mock.patch.object(profile.sdk.historical, '_physical_file', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'source bytes differ'):
                profile._owner('literal', spec)

    def test_compiler69_epoch_comes_from_current_source_pins(self):
        projection = profile.sdk.runtime_view.validate(profile.sdk.runtime_view.load_manifest())
        changed = copy.deepcopy(projection)
        runtime = {pin['path'] for pin in changed['table']['familySDK']['sharedMetadata']['runtimePins']}
        compiler = next(pin for pin in changed['table']['contextPins'] if pin['path'] not in runtime)
        compiler['sha256'] = '0' * 64
        with mock.patch.object(profile.sdk.runtime_view, 'validate', return_value=changed):
            with self.assertRaisesRegex(ValueError, 'compiler69 epoch differs'):
                profile._compiler_epoch()


if __name__ == '__main__':
    unittest.main()
