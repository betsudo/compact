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


"""One-case Data checks; disposable SDK trees do not qualify an SDK owner."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import current_readable_raw_v3_selector as selector
import current_readable_raw_runtime_view as view
import current_vector_family_sources as vector
import current_vector_output_data as output


class CurrentVectorOutputDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.projection = view.validate(view.load_manifest())

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()

    def generated(self, family, name):
        golden = next(row for row in vector._rows()['goldens']
                      if (row['family'], row['name']) == (family, name))
        raw = next(row['currentRaw'] for row in self.projection['table']['familySDK']['entries']
                   if row['id'] == family + '/' + name)
        root = self.base / 'generated'
        root.mkdir()
        for row in golden['currentSdkFiles'] + golden['currentRootBoundFiles']:
            relative = row['relative']
            body = output._pin(row['pin'])
            if relative == 'contract/lib.rs':
                body = output._pin(raw)
            elif relative == 'compiler/contract-info.json':
                self.assertEqual(body.count(output._METADATA_VERSION_OLD), 1)
                body = body.replace(output._METADATA_VERSION_OLD,
                                    output._METADATA_VERSION_NEW, 1)
            elif relative == 'compiler/rust-compatibility.json':
                body = output._pin(output.runtime_data.METADATA['shared-source'])
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        return root

    def fast_compare(self, family, name, generated):
        with mock.patch.object(output.runtime_view, 'validate',
                               return_value=self.projection):
            return output.compare(family, name, generated)

    def test_changed_original_case_matches_unqualified_data(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        generated = self.generated(family, name)
        report = output.compare(family, name, generated)
        self.assertEqual(report['status'], 'STABLE_MEMBERS_MATCH_UNQUALIFIED_DATA')
        self.assertEqual(report['currentRaw']['sha256'],
                         'd1cce37b6a306de5fa5d7f2d32e7cc239c59b8294c2080d1f92f46f0c9c62f1a')
        self.assertEqual(report['stableMembersMatched'], 10)
        self.assertEqual(report['programsMatched'], 1)
        self.assertFalse(report['olderRustGoldenEqual'])
        self.assertFalse(report['qualified'])
        self.assertFalse(report['sdkQualified'])
        self.assertFalse(report['proofExecuted'])

    def test_unchanged_original_case_matches_unqualified_data(self):
        family, name = 'stateful_product_vector_widening', 'read_only'
        report = output.compare(family, name, self.generated(family, name))
        self.assertTrue(report['olderRustGoldenEqual'])
        self.assertEqual(report['programsMatched'], 1)
        self.assertEqual(len(report['rootBoundObservedSHA256']), 3)
        self.assertFalse(report['source430Issued'])
        self.assertFalse(report['nativeLinuxQualified'])

    def test_stale_original_source_pin_refuses(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        generated = self.generated(family, name)
        source = next(row['current']['path'] for row in vector._rows()['entries']
                      if row['family'] == family and row['name'] == name)
        original = output._pin
        def stale(pin):
            if pin['path'] == source:
                raise ValueError('stale source pin')
            return original(pin)
        with mock.patch.object(output, '_pin', side_effect=stale):
            with self.assertRaisesRegex(ValueError, 'stale source pin'):
                self.fast_compare(family, name, generated)

    def test_changed_member_refuses(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        generated = self.generated(family, name)
        member = generated / 'contract/lib.rs'
        member.write_bytes(member.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'generated Vector member differs: contract/lib.rs'):
            self.fast_compare(family, name, generated)

    def test_changed_program_refuses(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        generated = self.generated(family, name)
        member = generated / 'contract/checked-programs/program-0.json'
        member.write_bytes(member.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'generated Vector member differs'):
            self.fast_compare(family, name, generated)

    def test_extra_contract_member_refuses(self):
        family, name = 'stateful_product_vector_widening', 'read_only'
        generated = self.generated(family, name)
        (generated / 'contract/unreviewed.rs').write_text('extra')
        with self.assertRaisesRegex(ValueError, 'namespace differs'):
            self.fast_compare(family, name, generated)

    def test_hardlinked_generated_member_refuses(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        generated = self.generated(family, name)
        member = generated / 'contract/lib.rs'
        outside = self.base / 'same-inode.rs'
        member.rename(outside)
        os.link(outside, member)
        with self.assertRaisesRegex(ValueError, 'single-link physical'):
            self.fast_compare(family, name, generated)

    def test_root_bound_mutation_after_first_scan_refuses(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        generated = self.generated(family, name)
        original = output._namespace
        calls = 0
        def mutate_after_first(root, expected):
            nonlocal calls
            result = original(root, expected)
            calls += 1
            if calls == 1:
                member = generated / 'compiler/contract-manifest.json'
                member.write_bytes(member.read_bytes() + b' ')
            return result
        with mock.patch.object(output, '_namespace', side_effect=mutate_after_first):
            with self.assertRaisesRegex(ValueError, 'tree changed during comparison'):
                self.fast_compare(family, name, generated)
        self.assertEqual(calls, 2)

    def test_extra_member_after_first_scan_refuses(self):
        family, name = 'stateful_product_vector_widening', 'read_only'
        generated = self.generated(family, name)
        original = output._namespace
        calls = 0
        def add_after_first(root, expected):
            nonlocal calls
            calls += 1
            result = original(root, expected)
            if calls == 1:
                (generated / 'contract/late.rs').write_bytes(b'late')
            return result
        with mock.patch.object(output, '_namespace', side_effect=add_after_first):
            with self.assertRaisesRegex(ValueError, 'namespace differs'):
                self.fast_compare(family, name, generated)
        self.assertEqual(calls, 2)

    def test_v3_marker_still_refuses_sdk_expectation(self):
        with mock.patch.dict(os.environ, {selector.MARKER: selector.V3_RAW_EPOCH}):
            with self.assertRaisesRegex(ValueError, 'excludes readable SDK'):
                selector.expected_sdk_member('source', 'contract/lib.rs', b'', '0.31.227')


if __name__ == '__main__':
    unittest.main()
