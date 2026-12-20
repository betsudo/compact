#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Explicit readable SDK selection and fixed companion/body refusal coverage."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import current_extended_sources as gate


class ReadableSdkSelectionTests(unittest.TestCase):
    def table(self):
        return json.loads(gate.READABLE_TABLE.read_bytes())

    def changed_table(self, change):
        data = self.table()
        change(data)
        body = json.dumps(data).encode()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        table = Path(temporary.name) / "sources.json"
        table.write_bytes(body)
        # Only the temporary table path is outside the checkout; every source/artifact
        # pin still uses the real strict physical-file verifier.
        check = gate._file_stat
        return patch.multiple(gate, READABLE_TABLE=table,
                              READABLE_TABLE_SHA256=hashlib.sha256(body).hexdigest(),
                              _file_stat=lambda p: p.stat() if p == table else check(p))

    def test_original_default_never_selects_readable(self):
        with patch.object(gate, "_readable_rows", side_effect=AssertionError("implicit readable selection")):
            environment = {}
            self.assertEqual(gate.current_environment(environment), gate.TABLE_SHA256)
            self.assertEqual(environment, {"COMPACT_EXTENDED_API_SOURCE_EPOCH": gate.TABLE_SHA256})

    def test_explicit_selection_binds_both_epochs(self):
        environment = {}
        gate.current_environment(environment, readable_sdk=True)
        self.assertEqual(environment, {"COMPACT_EXTENDED_API_SOURCE_EPOCH": gate.TABLE_SHA256,
                                      "COMPACT_EXTENDED_READABLE_SDK_EPOCH": gate.READABLE_TABLE_SHA256})
        gate.current_environment(environment, readable_sdk=True)
        self.assertEqual(len(gate._readable_rows()["entries"]), 16)

    def test_marker_without_explicit_selection_refused(self):
        for value in ("", "historical", gate.READABLE_TABLE_SHA256):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "explicit readable"):
                gate.current_environment({"COMPACT_EXTENDED_READABLE_SDK_EPOCH": value})

    def test_stale_readable_and_source_markers_refused(self):
        for key in ("COMPACT_EXTENDED_READABLE_SDK_EPOCH", "COMPACT_EXTENDED_API_SOURCE_EPOCH"):
            for value in ("", "old-epoch", "0" * 64):
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, "conflicting inherited"):
                    gate.current_environment({key: value}, readable_sdk=True)

    def test_complete_golden_roots_and_nonrust_bytes_preserved(self):
        for row in self.table()["entries"]:
            root, programs = gate.goldens(gate.ROOT / row["currentSource"]["path"], readable_sdk=True)
            self.assertEqual(root, gate.ROOT / row["root"])
            self.assertEqual(programs, root / "checked-programs")
            for pair in row["artifacts"]:
                if not pair["changed"]:
                    self.assertEqual((gate.ROOT / pair["original"]["path"]).read_bytes(),
                                     (gate.ROOT / pair["readable"]["path"]).read_bytes())

    def test_nested_old_four_do_not_gain_readable_sdk_scope(self):
        source = next(g["currentSource"]["path"] for g in gate._rows()["goldens"]
                      if "/goldens/nested/" in g["artifacts"][0]["current"]["path"])
        old, _ = gate.goldens(gate.ROOT / source)
        self.assertIn("/goldens/nested/", str(old) + "/")
        with self.assertRaisesRegex(ValueError, "outside fixed readable16"):
            gate.goldens(gate.ROOT / source, readable_sdk=True)

    def test_missing_owner_and_duplicate_owner_refused(self):
        for change in (lambda d: d["entries"].pop(),
                       lambda d: d["entries"][0].update(owner=d["entries"][1]["owner"])):
            with self.changed_table(change), self.assertRaisesRegex(ValueError, "cohort|membership"):
                gate._readable_rows()

    def test_stale_sdk_and_companion_pin_refused(self):
        changes = (lambda d: d["entries"][0]["sdkLibrary"].update(sha256="0" * 64),
                   lambda d: d["entries"][0]["artifacts"][0]["readable"].update(sha256="0" * 64))
        for change in changes:
            with self.changed_table(change), self.assertRaisesRegex(ValueError, "source changed"):
                gate._readable_rows()

    def test_changed_nonrust_declaration_and_stale_capture_source_refused(self):
        changes = (lambda d: d["entries"][0]["artifacts"][0].update(changed=True),
                   lambda d: d["entries"][0]["captureSource"].update(sha256="0" * 64))
        for change in changes:
            with self.changed_table(change), self.assertRaisesRegex(ValueError, "whole Rust|source mismatch"):
                gate._readable_rows()


class ReadableGoldenNamespaceTests(unittest.TestCase):
    def ordinary_root(self, directory):
        root = Path(directory)
        golden = root / "goldens"
        (golden / "checked-programs").mkdir(parents=True)
        (golden / "source-ir.json").write_text("{}")
        (golden / "checked-programs/program-0.json").write_text("{}")
        return root, golden

    def test_ordinary_nested_files_have_exact_namespace(self):
        with tempfile.TemporaryDirectory() as directory:
            root, golden = self.ordinary_root(directory)
            with patch.object(gate, "ROOT", root):
                self.assertEqual(gate._readable_members(golden),
                                 {"source-ir.json", "checked-programs/program-0.json"})

    def test_extra_directory_alias_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root, golden = self.ordinary_root(directory)
            (golden / "extra-alias").symlink_to(golden / "checked-programs", target_is_directory=True)
            with patch.object(gate, "ROOT", root), self.assertRaisesRegex(ValueError, "directory alias"):
                gate._readable_members(golden)

    def test_extra_file_and_dangling_aliases_refused(self):
        for destination in ("source-ir.json", "missing.json"):
            with self.subTest(destination=destination), tempfile.TemporaryDirectory() as directory:
                root, golden = self.ordinary_root(directory)
                (golden / "extra-alias").symlink_to(golden / destination)
                with patch.object(gate, "ROOT", root), self.assertRaisesRegex(ValueError, "file alias"):
                    gate._readable_members(golden)

    def test_golden_root_directory_alias_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root, golden = self.ordinary_root(directory)
            alias = root / "alias"
            alias.symlink_to(golden, target_is_directory=True)
            with patch.object(gate, "ROOT", root), self.assertRaisesRegex(ValueError, "directory alias"):
                gate._readable_members(alias)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires FIFO support")
    def test_special_member_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root, golden = self.ordinary_root(directory)
            os.mkfifo(golden / "extra-fifo")
            with patch.object(gate, "ROOT", root), self.assertRaisesRegex(ValueError, "special member"):
                gate._readable_members(golden)


if __name__ == "__main__":
    unittest.main()
