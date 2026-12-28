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


"""The reviewed 189-source Data cannot itself arm RAW or downstream owners."""

import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import current_readable_raw as v2
import current_readable_raw_runtime_view as view
import current_readable_raw_v3_selector as selector


def missing_x86_verifier():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        return None
    path = selector.GPGV_BINARIES["Linux/x86_64"]["path"]
    binary = Path(path)
    return path if not binary.exists() and not binary.is_symlink() else None


class CandidateV3SelectorTests(unittest.TestCase):
    def setUp(self):
        self.environment = mock.patch.dict(os.environ, {}, clear=False)
        self.environment.start()
        os.environ.pop(selector.MARKER, None)
        self.first = mock.patch.object(selector, "_FIRST", selector._UNSET)
        self.first.start()
        self.old_first = mock.patch.object(v2, "_FIRST", v2._UNSET)
        self.old_first.start()

    def tearDown(self):
        self.old_first.stop()
        self.first.stop()
        self.environment.stop()

    def test_candidate_authenticates_189_source_data_without_selection(self):
        report = selector.inspect_v3_candidate()
        self.assertEqual(report["status"], "UNARMED_DATA_REVIEWED")
        self.assertEqual(report["counts"], view.COUNTS)
        self.assertEqual(report["counts"]["contextSources"], 189)
        self.assertEqual(report["counts"]["rawLibraries"], 76)
        self.assertFalse(report["rawSelectorArmed"])
        self.assertFalse(report["qualified"])
        self.assertNotIn(selector.MARKER, os.environ)
        self.assertIs(selector._FIRST, selector._UNSET)

    def test_candidate_activation_refuses_without_mutating_environment(self):
        original = v2._physical_file
        def missing_signature(path):
            if path == selector.SIGNATURE:
                raise FileNotFoundError(path)
            return original(path)
        with mock.patch.object(v2, "_physical_file", side_effect=missing_signature):
            for inherited in (None, selector.V3_RAW_EPOCH):
                environment = {} if inherited is None else {selector.MARKER: inherited}
                before = dict(environment)
                with self.subTest(inherited=inherited), self.assertRaisesRegex(
                        ValueError, "signed v3 RAW-only output authority required"):
                    selector.activate(True, environment, raw_v3=True)
                self.assertEqual(environment, before)
        with self.assertRaisesRegex(ValueError, "inherited current RAW epoch differs"):
            selector.activate(True, {selector.MARKER: v2.TABLE_SHA256}, raw_v3=True)
        with self.assertRaisesRegex(ValueError, "requires explicit selection"):
            selector.activate(False, {}, raw_v3=True)

    def test_candidate_marker_refuses_every_output_and_downstream_api(self):
        os.environ[selector.MARKER] = selector.V3_RAW_EPOCH
        calls = (
            lambda: selector.selected(),
            lambda: selector.expected_artifacts("owner", b"original", {}),
            lambda: selector.expected_library("owner", b"original"),
            lambda: selector.inputs(),
            lambda: selector.authority_inputs(),
            lambda: selector.inspect_authority(),
        )
        original = v2._physical_file
        def missing_signature(path):
            if path == selector.SIGNATURE:
                raise FileNotFoundError(path)
            return original(path)
        with mock.patch.object(v2, "_physical_file", side_effect=missing_signature):
            for call in calls:
                with self.subTest(call=call), self.assertRaisesRegex(
                        ValueError, "signed v3 RAW-only output authority required"):
                    call()
        exclusions = (
            (lambda: selector.expected_formatted("owner", b"original", {}), "formatted"),
            (lambda: selector.expected_sdk_member("path", "contract/lib.rs", b"", "0"), "readable SDK"),
            (lambda: selector.expected_cargo_patch({}), "Cargo"),
            (lambda: selector.cargo_command(["cargo", "check"], os.environ), "Cargo"),
            (lambda: selector.owner_command(["python", "owner.py"], os.environ), "proof"),
            (lambda: selector.emit_rust(), "generated Rust"),
        )
        for call, scope in exclusions:
            with self.subTest(scope=scope), self.assertRaisesRegex(ValueError, "excludes " + scope):
                call()

    def test_unknown_and_changed_markers_refuse(self):
        for marker in ("", "unknown", "v3-signed-raw-only:wrong"):
            with self.subTest(marker=marker), mock.patch.object(
                    selector, "_FIRST", selector._UNSET):
                os.environ[selector.MARKER] = marker
                with self.assertRaisesRegex(ValueError, "unknown current RAW"):
                    selector.selected()
        os.environ.pop(selector.MARKER)
        self.assertFalse(selector.selected())
        os.environ[selector.MARKER] = selector.V3_RAW_EPOCH
        with self.assertRaisesRegex(ValueError, "marker changed"):
            selector.selected()

    def test_v2_default_and_historical_live_refusal_stay_delegated(self):
        self.assertFalse(selector.selected())
        self.assertEqual(selector.expected_artifacts("unused", b"", {}), {})
        command = ["cargo", "check"]
        self.assertEqual(selector.cargo_command(command, {}), command)
        with mock.patch.object(selector, "_FIRST", selector._UNSET), \
                mock.patch.object(v2, "_FIRST", v2._UNSET):
            os.environ[selector.MARKER] = v2.TABLE_SHA256
            with self.assertRaisesRegex(ValueError, "physical current RAW pin identity differs"):
                selector.selected()

    def test_mutated_candidate_view_cannot_become_authority(self):
        with mock.patch.object(view, "load_manifest", return_value={}):
            with self.assertRaisesRegex(ValueError, "runtime view predecessor, context, or unarmed scope differs"):
                selector.inspect_v3_candidate()

    def test_signed_route_selects_only_exact_raw_expectations(self):
        original = v2._physical_file
        def simulated_signature(path):
            if path == selector.SIGNATURE:
                return b"unit signature", {"path": path, "bytes": 14,
                                           "sha256": "unit", "mode": "100644"}
            return original(path)
        # The production route requires a real detached signature. This unit
        # substitutes only its verifier to exercise the post-verification RAW
        # expectation code; it is not evidence of signed admission.
        with mock.patch.object(v2, "_physical_file", side_effect=simulated_signature), \
                mock.patch.object(selector, "_verify_signature") as verified:
            table, _ = selector._v3_table()
            verified.assert_called_once()
        owner = next(row for row in table["owners"]
                     if row["baseline"]["sha256"] == row["historicalLibrarySHA256"])
        source = next(row for row in table["sources"] if row["id"] == owner["sourceID"])
        original_library = v2._physical(owner["baseline"])
        os.environ[selector.MARKER] = selector.V3_RAW_EPOCH
        with mock.patch.object(selector, "_v3_table", return_value=(table, ())):
            self.assertTrue(selector.selected())
            artifacts = {"contract/lib.rs": owner["historicalLibrarySHA256"],
                         "contract/compact-rust-ir.json": "7" * 64}
            result = selector.expected_artifacts(owner["id"], original_library, artifacts)
            self.assertEqual(result["contract/lib.rs"], source["currentRaw"]["sha256"])
            self.assertEqual(result["contract/compact-rust-ir.json"], artifacts["contract/compact-rust-ir.json"])
            self.assertEqual(selector.expected_library(owner["id"], original_library),
                             v2._physical(source["currentRaw"]))
            with self.assertRaisesRegex(ValueError, "original RAW library descriptor differs"):
                selector.expected_artifacts(owner["id"], original_library, {})
            with self.assertRaisesRegex(ValueError, "original descriptor differs"):
                selector.expected_library(owner["id"], b"wrong")
            with self.assertRaisesRegex(ValueError, "excludes formatted"):
                selector.expected_formatted(owner["id"], original_library, owner["baseline"])

    def test_keyring_is_exact_ascii_dearmor_and_wrong_signature_refuses(self):
        key = v2._physical(selector.KEY)
        keyring = v2._physical(selector.KEYRING)
        gpg = shutil.which("gpg")
        if gpg is not None:
            converted = subprocess.run([gpg, "--no-options", "--batch", "--no-autostart",
                                        "--output", "-", "--dearmor"], input=key,
                                       capture_output=True, timeout=30, check=False)
            self.assertEqual(converted.returncode, 0)
            self.assertEqual(converted.stdout, keyring)
        previous_signature = (v2.ROOT / ".github/vector-native-pr831-v1/delegation.json.asc").read_bytes()
        subject = (v2.ROOT / selector.AUTHORITY).read_bytes()
        missing_verifier = missing_x86_verifier()
        if missing_verifier:
            with self.assertRaises(FileNotFoundError) as refusal:
                selector._verify_signature(subject, previous_signature, keyring)
            self.assertEqual(refusal.exception.filename, missing_verifier)
        else:
            with self.assertRaisesRegex(ValueError, "signed v3 RAW-only output authority required"):
                selector._verify_signature(subject, previous_signature, keyring)

    def test_fake_path_gpgv_cannot_issue_raw_authority(self):
        keyring = v2._physical(selector.KEYRING)
        subject = (v2.ROOT / selector.AUTHORITY).read_bytes()
        previous_signature = (v2.ROOT / ".github/vector-native-pr831-v1/delegation.json.asc").read_bytes()
        with tempfile.TemporaryDirectory(prefix="compact-fake-gpgv-") as temporary:
            fake = Path(temporary) / "gpgv"
            marker = Path(temporary) / "called"
            fake.write_text("#!/bin/sh\ntouch " + str(marker) + "\necho '[GNUPG:] VALIDSIG "
                            + selector.SIGNER + " forged'\n")
            fake.chmod(0o755)
            with mock.patch.dict(os.environ, {"PATH": temporary + os.pathsep + os.environ["PATH"]}):
                missing_verifier = missing_x86_verifier()
                if missing_verifier:
                    with self.assertRaises(FileNotFoundError) as refusal:
                        selector._verify_signature(subject, previous_signature, keyring)
                    self.assertEqual(refusal.exception.filename, missing_verifier)
                else:
                    with self.assertRaisesRegex(ValueError, "signed v3 RAW-only output authority required"):
                        selector._verify_signature(subject, previous_signature, keyring)
            self.assertFalse(marker.exists())

    def test_real_signed_subject_admits_only_raw_when_signature_is_present(self):
        if not (v2.ROOT / selector.SIGNATURE).is_file():
            self.skipTest("v3 RAW-only subject has not been signed")
        missing_verifier = missing_x86_verifier()
        if missing_verifier:
            child = {}
            with self.assertRaises(FileNotFoundError) as refusal:
                selector.activate(True, child, raw_v3=True)
            self.assertEqual(refusal.exception.filename, missing_verifier)
            self.assertEqual(child, {})
            self.assertNotIn(selector.MARKER, os.environ)
            return
        table, roles = selector._v3_table()
        self.assertEqual(len(table["contextPins"]), 189)
        self.assertEqual(len(table["owners"]), 25)
        self.assertIn(selector.SIGNATURE, {pin["path"] for pin in roles})
        child = {}
        selector.activate(True, child, raw_v3=True)
        self.assertEqual(child[selector.MARKER], selector.V3_RAW_EPOCH)
        os.environ[selector.MARKER] = selector.V3_RAW_EPOCH
        self.assertTrue(selector.selected())
        with self.assertRaisesRegex(ValueError, "excludes readable SDK"):
            selector.expected_sdk_member("path", "contract/lib.rs", b"", "0")


if __name__ == "__main__":
    unittest.main()
