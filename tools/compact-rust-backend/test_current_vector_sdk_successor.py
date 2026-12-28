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

"""Unsigned SDK candidate and exact root-bound projection controls."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import current_vector_sdk_successor as sdk


class VectorSdkSuccessorCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.projection = sdk.runtime_view.validate(sdk.runtime_view.load_manifest())

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='compact-vector-sdk-candidate-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.sequence = 0

    @staticmethod
    def generic_linux_x86():
        return sdk.platform.system() == 'Linux' and sdk.platform.machine() == 'x86_64'

    @staticmethod
    def missing_pinned_x86_verifier():
        verifier = Path(sdk.stable.verifier.GPGV_BINARIES['Linux/x86_64']['path'])
        return not (verifier.exists() or verifier.is_symlink())

    def assert_missing_pinned_x86_verifier(self, inspect):
        verifier = sdk.stable.verifier.GPGV_BINARIES['Linux/x86_64']['path']
        self.assertTrue(self.missing_pinned_x86_verifier())
        with self.assertRaises(FileNotFoundError) as caught:
            inspect()
        self.assertEqual(caught.exception.filename, verifier)

    def generated(self, family, name):
        golden, _, _ = sdk._source_group(family, name)
        raw = next(row['currentRaw'] for row in self.projection['table']['familySDK']['entries']
                   if row['id'] == family + '/' + name)
        rows = {row['relative']: row['pin']
                for row in golden['currentSdkFiles'] + golden['currentRootBoundFiles']}
        self.sequence += 1
        output = self.root / ('generated-' + str(self.sequence))
        output.mkdir()
        for relative, pin in rows.items():
            body = sdk._pin(pin)
            if relative == 'contract/lib.rs':
                body = sdk._pin(raw)
            elif relative == 'compiler/contract-info.json':
                old = b'"compiler-version": "0.31.225"'
                self.assertEqual(body.count(old), 1)
                body = body.replace(old, b'"compiler-version": "0.31.227"', 1)
            elif relative == 'compiler/rust-compatibility.json':
                body = sdk._pin(sdk.runtime_data.METADATA['shared-source'])
            elif relative == 'contract/Cargo.toml':
                body = sdk._cargo(body, self.projection['table']['familySDK']['cargoPatch'])
            elif relative == 'contract/index.js.map':
                body = sdk._map(body)
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        files = {relative: (path.read_bytes(), None, sdk.sha(path.read_bytes()))
                 for relative in rows if relative != 'compiler/contract-manifest.json'
                 for path in (output / relative,)}
        old = sdk._pin(rows['compiler/contract-manifest.json'])
        (output / 'compiler/contract-manifest.json').write_bytes(sdk._manifest(old, files))
        return output

    def data_only_positive(self, family, name, generated):
        # The proposed successor is intentionally unsigned. The stable-member
        # predecessor still performs its genuine detached signature checks.
        with mock.patch.object(sdk, '_signed_context', return_value=('unsigned-test',)), \
                mock.patch.object(sdk.runtime_view, 'validate',
                                  return_value=self.projection):
            return sdk.validate_signed(family, name, generated)

    def fast_root_refusal(self, family, name, generated):
        predecessor = {'status': 'SIGNED_STABLE_MEMBERS_MATCH',
                       'qualified': False, 'sdkQualified': False}
        with mock.patch.object(sdk, '_signed_context', return_value=('unsigned-test',)), \
                mock.patch.object(sdk.stable, 'compare_signed', return_value=predecessor), \
                mock.patch.object(sdk.runtime_view, 'validate',
                                  return_value=self.projection):
            return sdk.validate_signed(family, name, generated)

    def test_candidate_subject_is_unarmed_and_excludes_native_x86(self):
        subject = json.loads((sdk.ROOT / sdk.AUTHORITY).read_bytes())
        self.assertEqual(subject['grant'], 'VECTOR_READABLE_SDK_EXPECTATIONS_ONLY')
        self.assertIn('LINUX_X86_64', subject['notQualifiedFor'])
        self.assertIn('SOURCE430', subject['notQualifiedFor'])
        self.assertNotIn('/Users/', (sdk.ROOT / sdk.AUTHORITY).read_text())
        if self.generic_linux_x86() and self.missing_pinned_x86_verifier():
            self.assert_missing_pinned_x86_verifier(sdk.inspect_candidate)
            return
        result = sdk.inspect_candidate()
        self.assertEqual(result['status'], 'UNSIGNED_UNARMED_SDK_CANDIDATE')
        self.assertEqual(result['selectedCases'], 56)
        self.assertEqual(result['rootBoundMembers'], 168)
        self.assertEqual(result['platformScope'], ['Darwin/arm64', 'Linux/aarch64'])
        self.assertFalse(result['sdkQualified'] or result['proofExecuted'])

    def test_missing_new_signature_refuses_before_stable_comparison(self):
        with mock.patch.object(sdk, 'SIGNATURE', sdk.SIGNATURE + '.absent'), \
                mock.patch.object(sdk.stable, 'compare_signed') as compared:
            refusal = ('platform outside signed scope' if self.generic_linux_x86()
                       else 'signed Vector readable SDK successor required')
            with self.assertRaisesRegex(ValueError, refusal):
                sdk.validate_signed('direct_stateful_vector_literal_returns', 'empty', '/unused')
            compared.assert_not_called()

    def test_linux_x86_platform_refuses_before_comparison(self):
        with mock.patch.object(sdk.platform, 'system', return_value='Linux'), \
                mock.patch.object(sdk.platform, 'machine', return_value='x86_64'), \
                mock.patch.object(sdk.stable, 'compare_signed') as compared:
            with self.assertRaisesRegex(ValueError, 'platform outside signed scope'):
                sdk.validate_signed('direct_stateful_vector_literal_returns', 'empty', '/unused')
            compared.assert_not_called()

    def test_wrong_new_signature_refuses_before_stable_comparison(self):
        with mock.patch.object(sdk, 'SIGNATURE', sdk.stable.SIGNATURE), \
                mock.patch.object(sdk.stable, 'compare_signed') as compared:
            refusal = ('platform outside signed scope' if self.generic_linux_x86()
                       else 'signed v3 RAW-only output authority required')
            with self.assertRaisesRegex(ValueError, refusal):
                sdk.validate_signed('direct_stateful_vector_literal_returns', 'empty', '/unused')
            compared.assert_not_called()

    def test_changed_sdk_code_pin_refuses(self):
        real = sdk.historical._physical_file
        def changed(path):
            body, pin = real(path)
            if path == sdk.CODE:
                pin = dict(pin, sha256='0' * 64)
            return body, pin
        with mock.patch.object(sdk.historical, '_physical_file', side_effect=changed):
            if self.generic_linux_x86() and self.missing_pinned_x86_verifier():
                # This negative source-pin control is independent of the host's
                # unavailable pinned verifier; no signed result is accepted.
                with mock.patch.object(sdk.stable, '_signed_context', return_value=()):
                    with self.assertRaisesRegex(ValueError, 'exact finite Vector readable SDK subject'):
                        sdk.inspect_candidate()
            else:
                with self.assertRaisesRegex(ValueError, 'exact finite Vector readable SDK subject'):
                    sdk.inspect_candidate()

    def test_changed_view_or_vector_table_refuses(self):
        with mock.patch.object(sdk.runtime_view, 'MANIFEST',
                               dict(sdk.runtime_view.MANIFEST, sha256='0' * 64)):
            with self.assertRaises(ValueError):
                sdk.inspect_candidate()
        with mock.patch.object(sdk.vector, 'TABLE_SHA256', '0' * 64):
            with self.assertRaisesRegex(ValueError, 'selection table changed'):
                sdk.inspect_candidate()

    def test_changed_and_unchanged_original_cases_match_only_mocked_sdk_candidate(self):
        for family, name, changed in (
                ('direct_stateful_vector_literal_returns', 'empty', True),
                ('stateful_product_vector_widening', 'read_only', False)):
            with self.subTest(case=family + '/' + name):
                generated = self.generated(family, name)
                if self.generic_linux_x86():
                    with mock.patch.object(sdk.stable, 'compare_signed') as compared:
                        with self.assertRaisesRegex(ValueError, 'platform outside signed scope'):
                            sdk.validate_signed(family, name, generated)
                        compared.assert_not_called()
                    continue
                result = self.data_only_positive(family, name, generated)
                self.assertEqual(result['status'], 'SIGNED_SDK_EXPECTATIONS_MATCH')
                self.assertIs(result['stableComparison']['comparison']
                              ['olderRustGoldenEqual'], not changed)
                self.assertEqual(len(result['rootBoundSHA256']), 3)
                self.assertFalse(result['qualified'] or result['sdkQualified']
                                 or result['proofExecuted'] or result['source430Issued'])

    def test_wrong_cargo_patch_and_runtime_path_refuse(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        for old, replacement in (('054aaad9a514bc2716fbf19649d4831395608738', '0' * 40),
                                 (str(sdk.ROOT / 'runtime-rs'), '/wrong/runtime-rs')):
            generated = self.generated(family, name)
            cargo = generated / 'contract/Cargo.toml'
            text = cargo.read_text()
            self.assertIn(old, text)
            cargo.write_text(text.replace(old, replacement, 1))
            with self.assertRaisesRegex(ValueError, 'Cargo root/patch bytes differ'):
                self.fast_root_refusal(family, name, generated)

    def test_wrong_map_root_and_manifest_leaf_refuse(self):
        family, name = 'stateful_product_vector_widening', 'read_only'
        generated = self.generated(family, name)
        mapped = generated / 'contract/index.js.map'
        mapped.write_bytes(mapped.read_bytes().replace(str(sdk.ROOT).encode(), b'/wrong/root'))
        with self.assertRaisesRegex(ValueError, 'source-map root bytes differ'):
            self.fast_root_refusal(family, name, generated)
        generated = self.generated(family, name)
        manifest = generated / 'compiler/contract-manifest.json'
        manifest.write_bytes(manifest.read_bytes().replace(b'"compiler-version": "0.31.227"',
                                                         b'"compiler-version": "0.31.999"'))
        with self.assertRaisesRegex(ValueError, 'compiler manifest differs'):
            self.fast_root_refusal(family, name, generated)

    def test_extra_member_refuses_full_sdk_namespace(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        generated = self.generated(family, name)
        (generated / 'contract/extra.rs').write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError, 'namespace differs'):
            self.fast_root_refusal(family, name, generated)

    def test_future_genuine_signature_positive(self):
        if self.generic_linux_x86():
            with mock.patch.object(sdk.stable, 'compare_signed') as compared:
                with self.assertRaisesRegex(ValueError, 'platform outside signed scope'):
                    sdk.validate_signed('direct_stateful_vector_literal_returns', 'empty', '/unused')
                compared.assert_not_called()
            return
        if not (sdk.ROOT / sdk.SIGNATURE).is_file():
            self.skipTest('SDK successor is intentionally unsigned')
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        result = sdk.validate_signed(family, name, self.generated(family, name))
        self.assertEqual(result['status'], 'SIGNED_SDK_EXPECTATIONS_MATCH')
        self.assertFalse(result['sdkQualified'])


if __name__ == '__main__':
    unittest.main()
