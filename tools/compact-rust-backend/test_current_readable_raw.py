#!/usr/bin/env python3

# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Original byte authority refusal controls; no native/recipe/proof execution."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import current_readable_raw as raw


class CurrentRawAuthorityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="compact-current-raw-authority-")
        cls.root = Path(cls.temporary.name)
        cls.original_root = raw.ROOT
        cls.table = json.loads(raw.TABLE.read_bytes())
        paths = {raw.TABLE.relative_to(raw.ROOT), Path(raw.__file__).relative_to(raw.ROOT)}
        def pins(value):
            if isinstance(value, dict):
                if {"path", "bytes", "sha256", "mode"} <= value.keys():
                    paths.add(Path(value["path"]))
                for child in value.values():
                    pins(child)
            elif isinstance(value, list):
                for child in value:
                    pins(child)
        pins(cls.table)
        for relative in paths:
            destination = cls.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(raw.ROOT / relative, destination)
        cls.helper_path = cls.root / Path(raw.__file__).relative_to(raw.ROOT)
        cls.table_path = cls.root / raw.TABLE.relative_to(raw.ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.context = mock.patch.multiple(raw, ROOT=self.root, TABLE=self.table_path,
            __file__=str(self.helper_path), _FIRST=raw._UNSET)
        self.context.start()
        self.environment = mock.patch.dict(os.environ, {}, clear=False)
        self.environment.start()
        os.environ.pop(raw.MARKER, None)

    def tearDown(self):
        self.environment.stop()
        self.context.stop()

    def arm(self):
        raw.activate(True, os.environ)
        self.assertTrue(raw.selected())

    def test_default_and_feature_availability_keep_all_original_maps(self):
        with mock.patch.object(raw, "_table", side_effect=AssertionError("default read new authority")):
            self.assertFalse(raw.selected())
            self.assertEqual(raw.inputs(), [])
            command = ["cargo", "build", "-p", "compact-rust-proof-smoke", "--all-features"]
            self.assertEqual(raw.cargo_command(command, {}), command)
            for owner in self.table["owners"]:
                baseline = (self.root / owner["baseline"]["path"]).read_bytes()
                old = {"contract/lib.rs": owner["historicalLibrarySHA256"], "other": "0" * 64}
                self.assertIs(raw.expected_artifacts(owner["id"], baseline, old), old)

    def test_all_twenty_five_explicit_owners_choose_only_current_library(self):
        self.arm()
        for owner in self.table["owners"]:
            with self.subTest(owner=owner["id"]):
                baseline = (self.root / owner["baseline"]["path"]).read_bytes()
                old = {"contract/lib.rs": owner["historicalLibrarySHA256"], "contract/compact-rust-ir.json": "7" * 64}
                result = raw.expected_artifacts(owner["id"], baseline, old)
                source = next(row for row in self.table["sources"] if row["id"] == owner["sourceID"])
                self.assertEqual(result["contract/lib.rs"], source["currentRaw"]["sha256"])
                self.assertEqual(result["contract/compact-rust-ir.json"], old["contract/compact-rust-ir.json"])
                self.assertNotEqual(id(result), id(old))

    def test_unknown_empty_inherited_and_changed_epochs_refuse(self):
        for value in ["", "0" * 64, "historical"]:
            with self.subTest(value=value), mock.patch.object(raw, "_FIRST", raw._UNSET):
                os.environ[raw.MARKER] = value
                with self.assertRaises(ValueError):
                    raw.selected()
        os.environ.pop(raw.MARKER, None)
        self.arm()
        os.environ.pop(raw.MARKER)
        with self.assertRaisesRegex(ValueError, "marker changed"):
            raw.selected()
        with self.assertRaises(ValueError):
            raw.activate(False, {raw.MARKER: raw.TABLE_SHA256})

    def test_wrong_owner_descriptor_or_old_library_hash_refuses(self):
        self.arm()
        owner = self.table["owners"][0]
        baseline = (self.root / owner["baseline"]["path"]).read_bytes()
        pins = {"contract/lib.rs": owner["historicalLibrarySHA256"]}
        for name, body, expected in [("unknown", baseline, pins),
                (owner["id"], baseline + b"\n", pins),
                (owner["id"], baseline, {"contract/lib.rs": "0" * 64})]:
            with self.subTest(name=name, changed=body != baseline), self.assertRaises(ValueError):
                raw.expected_artifacts(name, body, expected)

    def test_whole_raw_body_mutation_refuses_before_selection(self):
        path = self.root / self.table["sources"][0]["currentRaw"]["path"]
        original = path.read_bytes()
        try:
            path.write_bytes(original + b"\n")
            with self.assertRaises(ValueError):
                raw.activate(True, os.environ)
        finally:
            path.write_bytes(original)

    def test_table_mutation_source_mutation_and_file_alias_refuse(self):
        for path in [self.table_path, self.root / self.table["sources"][0]["sourcePin"]["path"]]:
            original = path.read_bytes()
            try:
                path.write_bytes(original + b"\n")
                with self.assertRaises(ValueError):
                    raw.activate(True, os.environ)
            finally:
                path.write_bytes(original)
        path = self.root / self.table["sources"][0]["currentRaw"]["path"]
        original = path.read_bytes()
        sibling = path.with_name(path.name + ".ordinary")
        try:
            path.rename(sibling)
            path.symlink_to(sibling.name)
            with self.assertRaises(ValueError):
                raw.activate(True, os.environ)
        finally:
            path.unlink()
            sibling.rename(path)
        self.assertEqual(path.read_bytes(), original)

    def test_sdk_metadata_keeps_whole_abi_and_runtime_body(self):
        self.arm()
        family = self.table["familySDK"]
        row = family["entries"][0]
        baseline = (self.root / row["originalMemberPins"]["compiler/rust-compatibility.json"]["path"]).read_bytes()
        version = family["sharedMetadata"]["compilerVersion"]
        actual = raw.expected_sdk_member(self.root / row["original"]["path"],
            "compiler/rust-compatibility.json", baseline, version)
        self.assertEqual(actual, (self.root / family["sharedMetadata"]["current"]["path"]).read_bytes())
        for old, v in [(baseline + b"\n", version), (baseline, "wrong")]:
            with self.assertRaises(ValueError):
                raw.expected_sdk_member(self.root / row["original"]["path"],
                    "compiler/rust-compatibility.json", old, v)
        expected = json.loads(baseline)["compatibility"]
        cohort = family["cargoPatch"]
        self.assertEqual(expected["ledger_git_sources"], cohort["historical"]["crates-io"])
        expected["ledger_git_sources"] = cohort["current"]["crates-io"]
        self.assertEqual(json.loads(actual)["compatibility"], expected)

    def test_five_formatted_native_assertions_are_separate_from_raw(self):
        self.arm()
        selected = [row for row in self.table["sources"] if row["currentFormatted"] is not None]
        self.assertEqual(len(selected), 5)
        for source in selected:
            with self.subTest(source=source["id"]):
                raw_body = (self.root / source["currentRaw"]["path"]).read_bytes()
                formatted = (self.root / source["currentFormatted"]["path"]).read_bytes()
                self.assertNotEqual(raw_body, formatted)
                self.assertEqual(hashlib.sha256(formatted).hexdigest(), source["currentFormatted"]["sha256"])

    def test_explicit_flags_features_and_complete_input_set_are_visible(self):
        self.arm()
        command = ["cargo", "run", "-p", "compact-rust-proof-smoke", "--", "--coracle-start", "sdk"]
        expanded = raw.cargo_command(command, os.environ)
        self.assertEqual(expanded[:expanded.index("--")][-2:], ["--features", "current-readable-raw"])
        self.assertEqual(expanded[expanded.index("--") + 1:], command[command.index("--") + 1:])
        api = ["python3", "check_stateful_product_vector_widening.py"]
        self.assertEqual(raw.owner_command(api, os.environ), api + ["--current-readable-raw"])
        other = ["cargo", "build", "-p", "some-other-package"]
        self.assertEqual(raw.cargo_command(other, os.environ), other)
        paths = set(raw.inputs())
        self.assertIn(self.helper_path, paths)
        self.assertIn(self.table_path, paths)
        self.assertTrue(all(path.is_file() for path in paths))


if __name__ == "__main__":
    unittest.main()
