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


"""Focused signed RAW-only checker controls; compiler execution is mocked."""

import copy
import json
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

import check_current_raw_v3_outputs as checker
import current_readable_raw as historical
import current_readable_raw_v3_selector as selector


def missing_x86_verifier():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        return None
    path = selector.GPGV_BINARIES["Linux/x86_64"]["path"]
    binary = Path(path)
    return path if not binary.exists() and not binary.is_symlink() else None


class SignedRawOutputCheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.projection = checker.view.validate(checker.view.load_manifest())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="compact-raw-v3-checker-")
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name).resolve() / "output"
        self.environment = mock.patch.dict(os.environ, {}, clear=False)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        os.environ.pop(checker.MARKER, None)
        self.first = mock.patch.object(selector, "_FIRST", selector._UNSET)
        self.first.start()
        self.addCleanup(self.first.stop)
        self.old_first = mock.patch.object(historical, "_FIRST", historical._UNSET)
        self.old_first.start()
        self.addCleanup(self.old_first.stop)

    def context(self):
        head = "1" * 40
        tree = "2" * 40
        return (mock.patch.object(checker, "source_identity", return_value=(head, tree)),
                mock.patch.object(checker, "bound_compiler", return_value=(
                    Path("/fake/compactc"), {"path": "/fake/receipt.json",
                                             "sha256": "3" * 64,
                                             "compilerSHA256": "4" * 64})))

    def test_all_22_original_source_commands_have_closed_no_proof_shape(self):
        sources = self.projection["table"]["sources"]
        self.assertEqual(len(sources), 22)
        for source in sources:
            with self.subTest(source=source["id"]):
                command = checker.source_command(source, Path("/fake/compactc"), self.output)
                self.assertEqual(command[0], "/fake/compactc")
                self.assertEqual(command[-1], str(self.output))
                self.assertIn("--skip-zk", command)
                self.assertNotIn("--proof", command)
        changed = copy.deepcopy(sources[0])
        changed["argv"].insert(-2, "--proof")
        with self.assertRaisesRegex(ValueError, "exact no-proof RAW capture command required"):
            checker.source_command(changed, Path("/fake/compactc"), self.output)

    def test_signed_one_source_matches_original_descriptor_without_downstream_children(self):
        source = next(row for row in self.projection["table"]["sources"]
                      if row["id"] == "current75-03")
        raw = historical._physical(source["currentRaw"])
        for name in ("COMPACT_EXTENDED_API_SOURCE_EPOCH",
                     "COMPACT_EXTENDED_READABLE_SDK_EPOCH",
                     "COMPACT_STRICT_API_SOURCE_EPOCH",
                     "COMPACT_VECTOR_FAMILY_SOURCE_EPOCH",
                     "COMPACT_RUST_PROOF_PROFILE",
                     "COMPACT_VECTOR_QUALIFICATION_PROFILE"):
            os.environ[name] = "inherited-profile"
        def fake_compiler(command, child_env, output):
            self.assertEqual(command[0], "/fake/compactc")
            self.assertFalse(any(name.startswith("COMPACT_") for name in child_env))
            self.assertNotIn("--proof", command)
            self.assertNotIn("cargo", command)
            (output / "compiler.stdout").write_bytes(b"")
            (output / "compiler.stderr").write_bytes(b"")
            library = output / "generated/contract/lib.rs"
            library.parent.mkdir(parents=True)
            library.write_bytes(raw)
            return 0
        identity, compiler = self.context()
        with identity, compiler, mock.patch.object(checker, "invoke_compiler", side_effect=fake_compiler) as invoked, \
                mock.patch.object(selector, "expected_formatted", side_effect=AssertionError), \
                mock.patch.object(selector, "expected_sdk_member", side_effect=AssertionError), \
                mock.patch.object(selector, "cargo_command", side_effect=AssertionError), \
                mock.patch.object(selector, "owner_command", side_effect=AssertionError):
            missing_verifier = missing_x86_verifier()
            if missing_verifier:
                with self.assertRaises(FileNotFoundError) as refusal:
                    checker.run(source["id"], Path("/fake/receipt.json"), self.output)
                self.assertEqual(refusal.exception.filename, missing_verifier)
                invoked.assert_not_called()
                self.assertFalse(self.output.exists())
                self.assertNotIn(checker.MARKER, os.environ)
                return
            report = checker.run(source["id"], Path("/fake/receipt.json"), self.output)
        self.assertEqual(report["status"], "PASS_RAW_OUTPUT_ONLY")
        self.assertEqual(report["scope"], checker.SCOPE)
        self.assertEqual(report["selectedOwnerRows"], 1)
        self.assertEqual(report["totalOwnerRows"], 25)
        self.assertEqual(report["totalSourceRows"], 22)
        self.assertEqual(report["generatedRawSHA256"], checker.sha(raw))
        self.assertEqual(report["authorityPins"][selector.AUTHORITY]["path"], selector.AUTHORITY)
        self.assertEqual(report["compilerLogs"]["compiler.stderr"]["bytes"], 0)
        self.assertTrue((self.output / "receipt.json").is_file())
        self.assertFalse(report["sdkQualified"] or report["vectorProofExecuted"])
        self.assertNotIn(checker.MARKER, os.environ)

    def test_signed_raw_library_baseline_uses_original_whole_bytes(self):
        source = next(row for row in self.projection["table"]["sources"]
                      if row["id"] == "nested-inner_product_single")
        raw = historical._physical(source["currentRaw"])
        def fake_compiler(command, child_env, output):
            self.assertNotIn(checker.MARKER, child_env)
            self.assertIn("--skip-zk", command)
            (output / "compiler.stdout").write_bytes(b"")
            (output / "compiler.stderr").write_bytes(b"")
            library = output / "generated/contract/lib.rs"
            library.parent.mkdir(parents=True)
            library.write_bytes(raw)
            return 0
        identity, compiler = self.context()
        with identity, compiler, mock.patch.object(checker, "invoke_compiler", side_effect=fake_compiler) as invoked, \
                mock.patch.object(selector, "expected_artifacts", side_effect=AssertionError):
            missing_verifier = missing_x86_verifier()
            if missing_verifier:
                with self.assertRaises(FileNotFoundError) as refusal:
                    checker.run(source["id"], Path("/fake/receipt.json"), self.output)
                self.assertEqual(refusal.exception.filename, missing_verifier)
                invoked.assert_not_called()
                self.assertFalse(self.output.exists())
                self.assertNotIn(checker.MARKER, os.environ)
                return
            report = checker.run(source["id"], Path("/fake/receipt.json"), self.output)
        self.assertEqual(report["status"], "PASS_RAW_OUTPUT_ONLY")
        self.assertEqual(report["selectedOwnerRows"], 1)
        self.assertEqual(report["generatedRawSHA256"], checker.sha(raw))
        self.assertEqual(report["authorityPins"][selector.SIGNATURE]["path"], selector.SIGNATURE)
        self.assertEqual(report["compilerLogs"]["compiler.stdout"]["sha256"], checker.sha(b""))

    def test_inherited_marker_refuses_before_recipe_or_compiler(self):
        for marker in (selector.V3_RAW_EPOCH, historical.TABLE_SHA256, "unknown"):
            with self.subTest(marker=marker), mock.patch.dict(os.environ,
                    {checker.MARKER: marker}), mock.patch.object(checker, "bound_compiler") as bound:
                with self.assertRaisesRegex(ValueError, "inherited current RAW marker"):
                    checker.run("current75-03", Path("/fake/receipt.json"), self.output)
                bound.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_stale_compiler_receipt_refuses_before_binary_use(self):
        receipt = Path(self.temp.name) / "receipt.json"
        receipt.write_text(json.dumps({"head": "0" * 40, "tree": "1" * 40}))
        with self.assertRaisesRegex(ValueError, "stale compiler recipe source identity"):
            checker.bound_compiler(receipt, "2" * 40, "3" * 40)

    def test_missing_and_wrong_signature_refuse_before_compiler_launch(self):
        original = historical._physical_file
        for missing in (True, False):
            def signature(path):
                if path == selector.SIGNATURE:
                    if missing:
                        raise FileNotFoundError(path)
                    return b"wrong signature", {"path": path, "bytes": 15,
                                                "sha256": "0" * 64, "mode": "100644"}
                return original(path)
            identity, compiler = self.context()
            with self.subTest(missing=missing), identity, compiler, \
                    mock.patch.object(historical, "_physical_file", side_effect=signature), \
                    mock.patch.object(checker, "invoke_compiler") as invoked:
                missing_verifier = missing_x86_verifier()
                if missing_verifier and not missing:
                    with self.assertRaises(FileNotFoundError) as refusal:
                        checker.run("current75-03", Path("/fake/receipt.json"), self.output)
                    self.assertEqual(refusal.exception.filename, missing_verifier)
                else:
                    with self.assertRaisesRegex(ValueError, "signed v3 RAW-only output authority required"):
                        checker.run("current75-03", Path("/fake/receipt.json"), self.output)
                invoked.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_mutated_source_pin_refuses_before_compiler_launch(self):
        source = next(row for row in self.projection["table"]["sources"]
                      if row["id"] == "current75-03")
        original = historical._physical
        def changed(pin):
            if pin == source["sourcePin"]:
                raise ValueError("physical current RAW pin identity differs")
            return original(pin)
        identity, compiler = self.context()
        with identity, compiler, mock.patch.object(checker.view, "validate",
                return_value=self.projection), mock.patch.object(historical, "_physical",
                side_effect=changed), mock.patch.object(checker, "invoke_compiler") as invoked:
            with self.assertRaisesRegex(ValueError, "physical current RAW pin identity differs"):
                checker.run("current75-03", Path("/fake/receipt.json"), self.output)
            invoked.assert_not_called()
            self.assertFalse(self.output.exists())

    def test_output_budget_refuses_links_and_oversize(self):
        generated = Path(self.temp.name) / "generated"
        generated.mkdir()
        (generated / "alias").symlink_to(self.temp.name)
        with self.assertRaisesRegex(ValueError, "special or linked output"):
            checker._output_budget(generated)

    def test_runner_refuses_timeout_and_surviving_child_group(self):
        self.output.mkdir()
        with mock.patch.object(checker.subprocess, "Popen") as launch, \
                mock.patch.object(checker, "_stop_group", return_value=True) as stop, \
                mock.patch.object(checker, "_live_budget"):
            process = launch.return_value
            process.pid = 789
            process.wait.return_value = 0
            with self.assertRaisesRegex(ValueError, "left live child processes"):
                checker.invoke_compiler(["/fake/compactc"], {}, self.output)
            stop.assert_called_with(789)
        (self.output / "compiler.stdout").unlink()
        (self.output / "compiler.stderr").unlink()
        with mock.patch.object(checker.subprocess, "Popen") as launch, \
                mock.patch.object(checker, "_stop_group", return_value=True) as stop, \
                mock.patch.object(checker, "_live_budget"), \
                mock.patch.object(checker.time, "monotonic", side_effect=[0, 301]):
            process = launch.return_value
            process.pid = 790
            process.wait.return_value = 0
            with self.assertRaisesRegex(ValueError, "timed out"):
                checker.invoke_compiler(["/fake/compactc"], {}, self.output)
            stop.assert_called_with(790)
            process.wait.assert_called_once_with(timeout=3)

    def test_runner_reaps_direct_child_even_if_group_cleanup_raises(self):
        self.output.mkdir()
        with mock.patch.object(checker.subprocess, "Popen") as launch, \
                mock.patch.object(checker, "_stop_group", side_effect=RuntimeError("group failed")), \
                mock.patch.object(checker, "_live_budget"):
            process = launch.return_value
            process.pid = 791
            process.wait.return_value = 0
            with self.assertRaisesRegex(RuntimeError, "group failed"):
                checker.invoke_compiler(["/fake/compactc"], {}, self.output)
            self.assertEqual(process.wait.call_count, 2)

    def test_live_budget_refuses_log_output_and_data_pressure(self):
        self.output.mkdir()
        (self.output / "compiler.stdout").write_bytes(b"")
        (self.output / "compiler.stderr").write_bytes(b"")
        with mock.patch.object(checker.shutil, "disk_usage",
                return_value=SimpleNamespace(free=checker.MIN_FREE - 1)):
            with self.assertRaisesRegex(ValueError, "Data free space fell below"):
                checker._live_budget(self.output)
        with (self.output / "compiler.stdout").open("r+b") as stream:
            stream.truncate(checker.MAX_LOG + 1)
        with self.assertRaisesRegex(ValueError, "compiler log exceeded"):
            checker._live_budget(self.output)

    def test_interrupt_after_output_creation_keeps_typed_refusal(self):
        identity, compiler = self.context()
        def arm(enabled, environment, *, raw_v3):
            environment[checker.MARKER] = selector.V3_RAW_EPOCH
        with identity, compiler, mock.patch.object(checker.view, "validate",
                return_value=self.projection), mock.patch.object(selector, "activate",
                side_effect=arm), mock.patch.object(checker, "invoke_compiler",
                side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                checker.run("current75-03", Path("/fake/receipt.json"), self.output)
        refusal = json.loads((self.output / "refusal.json").read_text())
        self.assertEqual(refusal["errorType"], "KeyboardInterrupt")
        self.assertFalse(refusal["qualified"])
        self.assertNotIn(checker.MARKER, os.environ)


if __name__ == "__main__":
    unittest.main()
