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


"""Pre-sign refusal controls and a future genuine-signature positive gate."""

import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest import mock

import current_vector_output_authority as authority


def missing_x86_verifier():
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        return None
    path = authority.verifier.GPGV_BINARIES['Linux/x86_64']['path']
    binary = Path(path)
    return path if not binary.exists() and not binary.is_symlink() else None


class CurrentVectorOutputAuthorityTests(unittest.TestCase):
    def test_unsigned_candidate_is_only_a_proposal(self):
        before = os.environ.get(authority.verifier.MARKER)
        result = authority.inspect_candidate()
        self.assertEqual(result['status'], 'UNSIGNED_UNARMED_CANDIDATE')
        self.assertEqual(result['grant'], 'VECTOR_STABLE_MEMBER_EXPECTATIONS')
        self.assertEqual(result['selectedCases'], 56)
        self.assertEqual(result['stableMembers'], 565)
        self.assertEqual(result['rootBoundMembersObservedOnly'], 168)
        self.assertFalse(result['sdkQualified'])
        self.assertFalse(result['proofExecuted'])
        self.assertEqual(os.environ.get(authority.verifier.MARKER), before)

    def test_missing_signature_refuses_before_comparator(self):
        with mock.patch.object(authority, 'SIGNATURE',
                               authority.SIGNATURE + '.absent'):
            with mock.patch.object(authority.comparison, 'compare') as compare:
                with self.assertRaisesRegex(ValueError,
                                            'signed Vector stable-member authority required'):
                    authority.compare_signed('family', 'name', '/unused')
                compare.assert_not_called()

    def test_wrong_detached_signature_refuses_before_comparator(self):
        # This genuine signature belongs to the distinct RAW-only subject.
        with mock.patch.object(authority, 'SIGNATURE', authority.verifier.SIGNATURE):
            with mock.patch.object(authority.comparison, 'compare') as compare:
                missing_verifier = missing_x86_verifier()
                if missing_verifier:
                    with self.assertRaises(FileNotFoundError) as refusal:
                        authority.compare_signed('family', 'name', '/unused')
                    self.assertEqual(refusal.exception.filename, missing_verifier)
                else:
                    with self.assertRaisesRegex(ValueError, 'signed v3 RAW-only output authority required'):
                        authority.compare_signed('family', 'name', '/unused')
                compare.assert_not_called()

    def test_changed_comparator_code_pin_refuses(self):
        real = authority._physical_file
        def changed(path):
            raw, pin = real(path)
            if path == authority.COMPARATOR['path']:
                pin = dict(pin, sha256='0' * 64)
            return raw, pin
        with mock.patch.object(authority, '_physical_file', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'exact comparator'):
                authority.inspect_candidate()

    def test_changed_transitive_helper_pin_refuses(self):
        real = authority._physical_file
        dependency = authority.CODE_CLOSURE[0]['path']
        def changed(path):
            raw, pin = real(path)
            if path == dependency:
                pin = dict(pin, sha256='0' * 64)
            return raw, pin
        with mock.patch.object(authority, '_physical_file', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'transitive Vector authority code closure'):
                authority.inspect_candidate()

    def test_changed_view_pin_refuses(self):
        changed = dict(authority.view.MANIFEST, sha256='0' * 64)
        with mock.patch.object(authority.view, 'MANIFEST', changed):
            with self.assertRaises(ValueError):
                authority.inspect_candidate()

    def test_changed_historical_vector_table_pin_refuses(self):
        with mock.patch.object(authority.vector, 'TABLE_SHA256', '0' * 64):
            with self.assertRaisesRegex(ValueError, 'selection table changed'):
                authority.inspect_candidate()

    def test_fake_path_gpgv_cannot_verify(self):
        with tempfile.TemporaryDirectory() as temporary:
            fake = Path(temporary) / 'gpgv'
            fake.write_text('#!/bin/sh\necho "[GNUPG:] VALIDSIG '
                            + authority.verifier.SIGNER + ' fake"\n')
            fake.chmod(0o755)
            keyring = authority.historical._physical(authority.verifier.KEYRING)
            with mock.patch.dict(os.environ, {'PATH': temporary}):
                missing_verifier = missing_x86_verifier()
                if missing_verifier:
                    with self.assertRaises(FileNotFoundError) as refusal:
                        authority.verifier._verify_signature(b'not the subject',
                                                              b'not a signature', keyring)
                    self.assertEqual(refusal.exception.filename, missing_verifier)
                else:
                    with self.assertRaisesRegex(ValueError,
                                                'signed v3 RAW-only output authority required'):
                        authority.verifier._verify_signature(b'not the subject',
                                                              b'not a signature', keyring)

    def test_subject_has_no_sdk_or_proof_admission(self):
        raw, _, subject = authority._subject()
        self.assertTrue(raw)
        self.assertEqual(subject['grant'], 'VECTOR_STABLE_MEMBER_EXPECTATIONS')
        self.assertIn('READABLE_SDK', subject['notQualifiedFor'])
        self.assertIn('ROOT_BOUND_MEMBER_EXPECTATIONS', subject['notQualifiedFor'])
        self.assertIn('VECTOR_PROOFS', subject['notQualifiedFor'])
        self.assertIn('SOURCE430', subject['notQualifiedFor'])
        self.assertIn('NATIVE_LINUX_INTEGRATION', subject['notQualifiedFor'])
        self.assertNotIn('/Users/', raw.decode())

    def test_future_real_signature_can_explicitly_call_comparator(self):
        if not (authority.historical.ROOT / authority.SIGNATURE).is_file():
            self.skipTest('candidate is intentionally unsigned')
        data = {'status': 'STABLE_MEMBERS_MATCH_UNQUALIFIED_DATA',
                'qualified': False, 'sdkQualified': False,
                'source430Issued': False, 'proofExecuted': False,
                'nativeLinuxQualified': False}
        with mock.patch.object(authority.comparison, 'compare', return_value=data) as compare:
            missing_verifier = missing_x86_verifier()
            if missing_verifier:
                with self.assertRaises(FileNotFoundError) as refusal:
                    authority.compare_signed('family', 'case', '/generated')
                self.assertEqual(refusal.exception.filename, missing_verifier)
                compare.assert_not_called()
                return
            report = authority.compare_signed('family', 'case', '/generated')
        compare.assert_called_once_with('family', 'case', '/generated')
        self.assertEqual(report['status'], 'SIGNED_STABLE_MEMBERS_MATCH')
        self.assertFalse(report['qualified'])
        self.assertFalse(report['sdkQualified'])


if __name__ == '__main__':
    unittest.main()
