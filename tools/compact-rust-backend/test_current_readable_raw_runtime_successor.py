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

"""Source-only successor checks; no RAW output, SDK, or proof admission."""

import copy
import subprocess
import unittest
from unittest import mock

import current_readable_raw as previous
import current_readable_raw_runtime_successor as successor


class RuntimeSourceSuccessorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value = successor.load_candidate()

    def test_exact_live_source_candidate_is_unqualified(self):
        result = successor.validate(self.value)
        self.assertEqual(result["runtimeSourceCount"], 120)
        self.assertEqual(result["contextSourceCount"], 189)
        self.assertEqual(result["compilerSource69"], previous.CURRENT_SOURCE69)
        self.assertEqual(result["sourceCommit"], subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=successor.ROOT, text=True).strip())
        self.assertFalse(result["qualified"])
        self.assertFalse(result["rawOutputsReused"])
        self.assertEqual(result["status"], "SOURCE_ONLY_UNQUALIFIED")

    def test_sealed_v2_still_refuses_changed_live_runtime(self):
        with self.assertRaisesRegex(ValueError, "physical current RAW pin identity differs"):
            previous._table()
        self.assertEqual(previous.TABLE_SHA256,
                         self.value["predecessor"]["sha256"])

    def test_added_removed_duplicate_and_extra_runtime_paths_refuse(self):
        for change in ("missing", "duplicate", "extra", "reorder"):
            value = copy.deepcopy(self.value)
            if change == "missing":
                value["runtimePins"].pop()
            elif change == "duplicate":
                value["runtimePins"][-1] = value["runtimePins"][0]
            elif change == "extra":
                value["runtimePins"].append(value["runtimePins"][-1])
            else:
                value["runtimePins"].reverse()
            with self.subTest(change=change), self.assertRaises(ValueError):
                successor.validate(value)

    def test_only_exact_two_replacements_and_two_additions_are_allowed(self):
        for change in ("extra replacement", "old replacement", "added mode"):
            value = copy.deepcopy(self.value)
            rows = {pin["path"]: pin for pin in value["runtimePins"]}
            if change == "extra replacement":
                rows["runtime-rs/Cargo.toml"]["sha256"] = "0" * 64
            elif change == "old replacement":
                rows[successor.CHANGED[0]] = next(pin for pin in
                    previous._active_view()["familySDK"]["sharedMetadata"]["runtimePins"]
                    if pin["path"] == successor.CHANGED[0])
                value["runtimePins"] = [rows[pin["path"]] for pin in value["runtimePins"]]
            else:
                rows[successor.ADDED[0]]["mode"] = "100755"
            with self.subTest(change=change), self.assertRaises(ValueError):
                successor.validate(value)

    def test_scope_or_predecessor_mutation_refuses(self):
        for name, replacement in (
            ("status", "QUALIFIED"),
            ("compilerSource69", "0" * 64),
            ("runtimeSourceCount", 118),
            ("notQualifiedFor", []),
            ("changedRuntimePaths", []),
        ):
            value = copy.deepcopy(self.value)
            value[name] = replacement
            with self.subTest(name=name), self.assertRaises(ValueError):
                successor.validate(value)

    def test_physical_or_committed_body_mutation_refuses(self):
        path = successor.ADDED[0]
        physical = previous._physical_file
        def altered(name):
            body, pin = physical(name)
            return (body + b"\n", pin) if name == path else (body, pin)
        with self.assertRaisesRegex(ValueError, "live committed compiler/runtime source differs"):
            successor.validate(self.value, physical=altered)
        def altered_commit(root, revision, name):
            body = successor.committed(root, revision, name)
            return body + b"\n" if name == path else body
        with self.assertRaisesRegex(ValueError, "live committed compiler/runtime source differs"):
            successor.validate(self.value, git_read=altered_commit)

    def test_changed_live_compiler_body_refuses_current69_claim(self):
        physical = previous._physical_file
        def altered(name):
            body, pin = physical(name)
            return (body + b"\n", pin) if name == "compiler/rust-ir-passes.ss" else (body, pin)
        with self.assertRaisesRegex(ValueError, "live committed compiler/runtime source differs"):
            successor.validate(self.value, physical=altered)

    def test_manifest_byte_pin_refuses_substitution(self):
        body, pin = previous._physical_file(successor.MANIFEST)
        with mock.patch.object(previous, "_physical_file", return_value=(body + b"\n", pin)):
            with self.assertRaisesRegex(ValueError, "manifest bytes differ"):
                successor.load_candidate()


if __name__ == "__main__":
    unittest.main()
