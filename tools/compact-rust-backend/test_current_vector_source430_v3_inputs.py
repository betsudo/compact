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

"""Unarmed Vector 120/Source430 input join and refusal controls."""

import gzip
import os
import unittest
from unittest import mock

import current_vector_source430_v3_inputs as inputs


class Source430V3UnarmedInputsTests(unittest.TestCase):
    def test_changed_live_predecessor_refuses_and_historical_join_stays_unarmed(self):
        if (inputs.native.platform.system() == "Linux"
                and inputs.native.platform.machine() == "x86_64"):
            with mock.patch.object(inputs.raw, "_v3_table") as raw_table:
                with self.assertRaisesRegex(ValueError, "outside signed SDK scope"):
                    inputs.inspect_unarmed()
                raw_table.assert_not_called()
            return
        # PR841 has intentionally changed the live compiler workflow. The
        # sealed PR831 predecessor must refuse that byte change. Preserve the
        # original positive join assertions with the historical pin fixture.
        with self.assertRaisesRegex(ValueError,
                                    r"sealed PR831 predecessor bytes differ: \.github/workflows/build-compiler\.yml"):
            inputs.inspect_unarmed()
        workflow = '.github/workflows/build-compiler.yml'
        fixture = (inputs.ROOT / 'tools/compact-rust-backend/tests/pr841-workflow-draft/'
                   'pr831-build-compiler.yml.gz')
        original = inputs.raw.v2._physical_file

        def historical_physical(path):
            if path != workflow:
                return original(path)
            body = gzip.decompress(fixture.read_bytes())
            size, digest = inputs.PREDECESSOR[workflow]
            return body, dict(path=path, bytes=size, sha256=digest, mode='100644')

        with mock.patch.object(inputs.raw.v2, '_physical_file', side_effect=historical_physical):
            # This commit is in the PR branch's reachable ancestry and retains
            # the exact five predecessor blobs, including the workflow fixture.
            historical = inputs._predecessor('ecf003dfd61493fc5f13950a0b5c96f2dab6569d')
        self.assertEqual(set(historical), set(inputs.PREDECESSOR))
        with mock.patch.object(inputs, "_predecessor", return_value=historical):
            result = inputs.inspect_unarmed()
        self.assertEqual(result["status"], "UNARMED_BYTE_INPUT_CANDIDATE")
        self.assertEqual((result["compilerSources"], result["runtimeSources"],
                          result["contextSources"]), (69, 120, 189))
        self.assertEqual(len(result["predecessorBytesOnly"]), 5)
        self.assertEqual(result["acceptedOwnerReceipts"], 0)
        self.assertTrue(all(result[key] is False for key in (
            "qualified", "source430Issued", "proofExecuted",
            "nativeLinuxQualified", "fundedApplicationQualified",
            "publicEntryPointQualified", "twoContractQualified")))

    def test_requested_admission_refuses_before_authority_inspection(self):
        with mock.patch.object(inputs.native, "inspect_unarmed") as native:
            for request in (
                    {"owner_receipts": ("unreviewed",)},
                    {"owner_receipts": []},
                    {"source430_requested": True},
                    {"proof_requested": True},
                    {"native_requested": True}):
                with self.subTest(request=request):
                    with self.assertRaisesRegex(ValueError, "require a new delegation"):
                        inputs.inspect_unarmed(**request)
            native.assert_not_called()

    def test_dirty_tree_refuses_before_authority_inspection(self):
        with mock.patch.object(inputs, "_git", return_value=b" M runtime-rs/src/transaction.rs"):
            with mock.patch.object(inputs.native, "inspect_unarmed") as native:
                with self.assertRaisesRegex(ValueError, "clean source tree"):
                    inputs.inspect_unarmed()
                native.assert_not_called()

    def test_one_bit_predecessor_change_refuses(self):
        name = ".github/pr831-cohort-fixture/delegation.json"
        original = inputs.raw.v2._physical_file

        def changed(path):
            body, pin = original(path)
            return (body[:-1] + bytes([body[-1] ^ 1]), pin) if path == name else (body, pin)

        with mock.patch.object(inputs.raw.v2, "_physical_file", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "sealed PR831 predecessor bytes differ"):
                inputs._predecessor(inputs._identity()[0])

    def test_mixed_and_x86_profiles_refuse(self):
        with mock.patch.dict(os.environ, {"COMPACT_VECTOR_QUALIFICATION_PROFILE": "x"}):
            with self.assertRaisesRegex(ValueError, "mixed native Vector 120 profile"):
                inputs.inspect_unarmed()
        with mock.patch.object(inputs.native.platform, "system", return_value="Linux"), \
                mock.patch.object(inputs.native.platform, "machine", return_value="x86_64"):
            with self.assertRaisesRegex(ValueError, "outside signed SDK scope"):
                inputs.inspect_unarmed()

    def test_alternate_native_descriptor_refuses_before_raw_authority(self):
        with mock.patch.object(inputs, "_identity", return_value=("1" * 40, "2" * 40)), \
                mock.patch.object(inputs.native, "inspect_unarmed", return_value={
                    "profile": "future-native-profile"}), \
                mock.patch.object(inputs.raw, "_v3_table") as raw:
            with self.assertRaisesRegex(ValueError, "must remain unarmed"):
                inputs.inspect_unarmed()
            raw.assert_not_called()

    def test_head_change_during_inspection_refuses(self):
        head, tree = "1" * 40, "2" * 40
        descriptor = {"profile": inputs.native.PROFILE,
                      "state": "UNARMED_SOURCE_DESCRIPTOR",
                      "source69SHA256": inputs.native.SOURCE69,
                      "runtimeSources": 120,
                      "qualified": False, "nativeLinuxQualified": False,
                      "proofExecuted": False, "source430Issued": False,
                      "owners": {"literal": {"sources": 31, "cases": 50},
                                 "product": {"sources": 25, "cases": 32}},
                      "sdkSubject": {"path": inputs.native.sdk.AUTHORITY},
                      "sdkSignature": {"path": inputs.native.sdk.SIGNATURE}}
        raw_table = {"sources": [{}] * 22, "owners": [{}] * 25}
        authority = ({"path": inputs.raw.AUTHORITY},
                     {"path": inputs.raw.SIGNATURE})
        with mock.patch.object(inputs, "_identity", side_effect=[
                (head, tree), ("3" * 40, tree)]), \
                mock.patch.object(inputs.native, "inspect_unarmed", return_value=descriptor), \
                mock.patch.object(inputs.raw, "_v3_table", return_value=(raw_table, authority)), \
                mock.patch.object(inputs, "_predecessor", return_value={}):
            with self.assertRaisesRegex(ValueError, "changed during inspection"):
                inputs.inspect_unarmed()


if __name__ == "__main__":
    unittest.main()
