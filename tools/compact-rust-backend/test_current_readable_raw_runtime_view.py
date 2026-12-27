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

"""The 120-source projected view is checked Data, never an active RAW epoch."""

import copy
import os
import unittest
from unittest import mock

import current_readable_raw as old
import current_readable_raw_runtime_data as data
import current_readable_raw_runtime_successor as source
import current_readable_raw_runtime_view as view


class RuntimeViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value = view.load_manifest()

    def test_complete_projection_preserves_old_roles_without_arming(self):
        before = os.environ.get(old.MARKER)
        result = view.validate(self.value)
        table = result['table']
        historical = old._active_view()
        candidate = source.load_candidate()
        self.assertEqual(result['status'], 'UNARMED_DATA_REVIEWED')
        self.assertEqual(result['counts'], view.COUNTS)
        self.assertEqual(len(table['contextPins']), 189)
        self.assertEqual(len(table['familySDK']['sharedMetadata']['runtimePins']), 120)
        self.assertEqual(table['familySDK']['sharedMetadata']['runtimePins'],
                         candidate['runtimePins'])
        self.assertEqual(table['sources'], historical['sources'])
        self.assertEqual(table['owners'], historical['owners'])
        self.assertEqual(table['familySDK']['entries'], historical['familySDK']['entries'])
        self.assertEqual({p['path'] for p in table['contextPins']}
                         - {p['path'] for p in historical['contextPins']}, set(source.ADDED))
        self.assertEqual(os.environ.get(old.MARKER), before)
        for name in ('qualified', 'rawSelectorArmed', 'source430Issued',
                     'proofExecuted', 'nativeLinuxQualified'):
            self.assertIs(result[name], False)
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            old._table()

    def test_pinned_provenance_and_scope_mutations_refuse(self):
        mutations = (
            ('status', 'ACCEPTED'), ('predecessor', {}),
            ('runtimeData', {}), ('sourceCandidate', {}),
            ('projectedCounts', {}), ('notQualifiedFor', []),
            ('rawSelectorArmed', True), ('source430Issued', True),
            ('proofExecuted', True), ('qualified', True), ('qualified', 0),
        )
        for key, replacement in mutations:
            changed = copy.deepcopy(self.value)
            changed[key] = replacement
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'exact pinned'):
                view.validate(changed)
        for role, key, replacement in (
            ('macCapture', 'reviewSHA256', '0' * 64),
            ('dockerCapture', 'comparisonSHA256', '0' * 64),
            ('dockerCapture', 'runtimeSourceMountOverride', False),
            ('dockerCapture', 'exactCurrentNixPackageQualified', True),
        ):
            changed = copy.deepcopy(self.value)
            changed[role][key] = replacement
            with self.subTest(role=role, key=key), self.assertRaisesRegex(ValueError, 'exact pinned'):
                view.validate(changed)

    def test_manifest_and_metadata_body_mutations_refuse(self):
        real = old._physical
        for name in (view.MANIFEST['path'], data.METADATA['shared-source']['path'],
                     data.METADATA['bundled-source']['path']):
            def changed(pin):
                raw = real(pin)
                return raw + b'\n' if pin['path'] == name else raw
            with self.subTest(path=name), mock.patch.object(old, '_physical', side_effect=changed):
                with self.assertRaisesRegex(ValueError, 'pin bytes differ'):
                    view.validate(self.value)

    def test_runtime_source_roster_mutation_refuses(self):
        candidate = source.load_candidate()
        for mutate in (
            lambda x: x['runtimePins'].pop(),
            lambda x: x['runtimePins'].append(copy.deepcopy(x['runtimePins'][0])),
            lambda x: x['runtimePins'][0].update(sha256='0' * 64),
        ):
            changed = copy.deepcopy(candidate)
            mutate(changed)
            with self.subTest(size=len(changed['runtimePins'])):
                with mock.patch.object(source, 'load_candidate', return_value=changed):
                    with self.assertRaises(ValueError):
                        view.validate(self.value)

    def test_new_manifest_digest_cannot_be_used_as_old_epoch(self):
        with mock.patch.dict(os.environ, {old.MARKER: view.MANIFEST['sha256']}), \
                mock.patch.object(old, '_FIRST', old._UNSET):
            with self.assertRaisesRegex(ValueError, 'unknown current RAW immutable epoch'):
                old.selected()


if __name__ == '__main__':
    unittest.main()
