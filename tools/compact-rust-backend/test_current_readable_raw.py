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
import io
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
    def archived_physical(cls, pin):
        if pin['path'] in cls.archived_context_pins:
            if pin != cls.archived_context_pins[pin['path']]:
                raise ValueError('different archived context pin')
            return b''  # These context bodies are not interpreted by the unit.
        return cls.strict_physical(pin)

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="compact-current-raw-authority-")
        cls.root = Path(cls.temporary.name)
        cls.original_root = raw.ROOT
        cls.strict_physical = raw._physical
        cls.base = json.loads(raw.BASE_TABLE.read_bytes())
        cls.wrapper = json.loads(raw.TABLE.read_bytes())
        active = raw._active_view()
        archived_paths = {'compiler/circuit-passes.ss', 'compiler/contract-entry-point.ss',
                          'compiler/rust-ir-passes.ss', 'runtime-rs/src/recording.rs',
                          'runtime-rs/src/transaction.rs'}
        cls.archived_context_pins = {pin['path']: pin for pin in active['contextPins']
                                     if pin['path'] in archived_paths}
        assert set(cls.archived_context_pins) == archived_paths
        assert {pin['path'] for pin in active['contextPins']
                if raw._physical_file(pin['path'])[1] != pin} == archived_paths
        # The accepted RAW authority is historical on this source head. Preserve
        # its exact pin/shape controls in a temporary unit checkout, and test
        # the live physical refusal separately below.
        with mock.patch.object(raw, '_physical', side_effect=cls.archived_physical):
            cls.table = raw._table()
            paths = {path.relative_to(raw.ROOT) for path in raw.authority_inputs()}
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
        cls.base_table_path = cls.root / raw.BASE_TABLE.relative_to(raw.ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.context = mock.patch.multiple(raw, ROOT=self.root, TABLE=self.table_path,
            BASE_TABLE=self.base_table_path,
            __file__=str(self.helper_path), _FIRST=raw._UNSET)
        self.context.start()
        self.archived = mock.patch.object(raw, '_physical', side_effect=self.archived_physical)
        self.archived.start()
        self.environment = mock.patch.dict(os.environ, {}, clear=False)
        self.environment.start()
        os.environ.pop(raw.MARKER, None)

    def tearDown(self):
        self.environment.stop()
        self.archived.stop()
        self.context.stop()

    def test_live_checkout_refuses_archived_raw_context(self):
        with mock.patch.multiple(raw, ROOT=self.original_root,
                TABLE=self.original_root / raw.TABLE.relative_to(self.root),
                BASE_TABLE=self.original_root / raw.BASE_TABLE.relative_to(self.root),
                __file__=str(self.original_root / Path(raw.__file__).relative_to(self.root))), \
                mock.patch.object(raw, '_physical', self.__class__.strict_physical):
            with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
                raw._table()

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
        self.assertIn(self.base_table_path, paths)
        self.assertIn(self.root / raw.DATA_REVIEW_PIN["path"], paths)
        self.assertIn(self.root / raw.CAPTURE_DATA_PIN["path"], paths)
        self.assertTrue(all(path.is_file() for path in paths))

    def test_bridge_changes_only_one_active_context_and_preserves_history(self):
        active = raw._table()
        previous = self.base["contextPins"]
        current = active["contextPins"]
        self.assertEqual([a["path"] for a, b in zip(previous, current) if a != b],
                         ["compiler/rust-ir-passes.ss"])
        restored = copy.deepcopy(active)
        restored["contextPins"] = copy.deepcopy(previous)
        self.assertEqual(restored, self.base)
        self.assertEqual(active["captureContext"], self.base["captureContext"])
        self.assertEqual(raw._compiler_epoch(self.base), raw.OLD_SOURCE69)
        self.assertEqual(raw._compiler_epoch(active), raw.CURRENT_SOURCE69)
        self.assertNotEqual(raw.TABLE_SHA256, raw.BASE_TABLE_SHA256)
        self.assertEqual(hashlib.sha256(self.base_table_path.read_bytes()).hexdigest(),
                         raw.BASE_TABLE_SHA256)
        # Only current physical bytes exist at the old pin's path. Historical
        # row facts cannot silently become a current physical requirement.
        old = next(p for p in previous if p["path"] == "compiler/rust-ir-passes.ss")
        self.assertNotEqual(raw._physical_file(old['path'])[1], old)
        self.assertTrue(raw.authority_inputs())
        self.assertNotIn(raw.MARKER, os.environ)

    def test_old_raw_marker_and_mixed_wrapper_epoch_refuse(self):
        with self.assertRaisesRegex(ValueError, "unknown"):
            raw.cargo_command(["cargo", "check"], {raw.MARKER: raw.BASE_TABLE_SHA256})
        with self.assertRaisesRegex(ValueError, "inherited"):
            raw.activate(True, {raw.MARKER: raw.BASE_TABLE_SHA256})
        os.environ[raw.MARKER] = raw.BASE_TABLE_SHA256
        with self.assertRaisesRegex(ValueError, "unknown"):
            raw.selected()

    def test_forged_unknown_or_multirow_bridge_refuses_even_if_rehashed(self):
        def wrong_epoch(d):
            d["compilerContextBridge"]["currentSource69"] = raw.OLD_SOURCE69
        def extra_row(d):
            d["compilerContextBridge"]["replace"] *= 2
        def wrong_previous(d):
            d["compilerContextBridge"]["replace"][0]["previous"]["sha256"] = "0" * 64
        def wrong_current(d):
            d["compilerContextBridge"]["replace"][0]["current"]["sha256"] = "0" * 64
        def extra_role(d):
            d["compilerContextBridge"]["unknown"] = True
        def wrong_base(d):
            d["baseTable"]["sha256"] = raw.TABLE_SHA256
        def wrong_review(d):
            d["dataReview"]["sha256"] = "0" * 64
        original = self.table_path.read_bytes()
        try:
            for change in [wrong_epoch, extra_row, wrong_previous, wrong_current,
                           extra_role, wrong_base, wrong_review]:
                data = copy.deepcopy(self.wrapper)
                change(data)
                body = json.dumps(data).encode()
                self.table_path.write_bytes(body)
                with self.subTest(change=change.__name__), mock.patch.multiple(raw,
                        TABLE_SHA256=hashlib.sha256(body).hexdigest(), TABLE_BYTES=len(body)):
                    with self.assertRaises(ValueError):
                        raw._table()
        finally:
            self.table_path.write_bytes(original)

    def test_base_capture_and_review_mutations_refuse(self):
        for path in [self.base_table_path, self.root / raw.DATA_REVIEW_PIN["path"],
                     self.root / raw.CAPTURE_DATA_PIN["path"]]:
            original = path.read_bytes()
            try:
                path.write_bytes(original + b"\n")
                with self.subTest(path=path), self.assertRaises(ValueError):
                    raw._table()
            finally:
                path.write_bytes(original)

    def test_inspection_closed_schema_complete_physical_census_does_not_arm(self):
        first = raw._FIRST
        environment = dict(os.environ)
        actual = raw.inspect_authority()
        self.assertEqual(set(actual), {"schema", "table", "inputs"})
        self.assertEqual(actual["schema"], "compact-current-raw-authority-inspection/v1")
        self.assertEqual(actual["table"], raw._table())
        self.assertEqual(len(actual["inputs"]), 1053)
        self.assertEqual([p["path"] for p in actual["inputs"]],
                         sorted({p["path"] for p in actual["inputs"]}))
        self.assertEqual({self.root / p["path"] for p in actual["inputs"]},
                         set(raw.authority_inputs()))
        for pin in actual["inputs"]:
            self.assertEqual(set(pin), {"path", "bytes", "sha256", "mode"})
            actual = raw._physical_file(pin["path"])[1]
            if pin['path'] in self.archived_context_pins:
                self.assertNotEqual(actual, pin)
                self.assertEqual(pin, self.archived_context_pins[pin['path']])
            else:
                self.assertEqual(actual, pin)
        self.assertIs(raw._FIRST, first)
        self.assertEqual(dict(os.environ), environment)

    def test_inspection_refuses_mixed_markers_and_preserves_known_marker(self):
        for marker in ("", "unknown", raw.BASE_TABLE_SHA256):
            with self.subTest(marker=marker), mock.patch.dict(os.environ, {raw.MARKER: marker}):
                with self.assertRaisesRegex(ValueError, "unknown"):
                    raw.inspect_authority()
        with mock.patch.dict(os.environ, {raw.MARKER: raw.TABLE_SHA256}):
            self.assertTrue(raw.inspect_authority()["inputs"])
            self.assertIs(raw._FIRST, raw._UNSET)
            with mock.patch.object(raw, "_FIRST", None):
                with self.assertRaisesRegex(ValueError, "marker changed"):
                    raw.inspect_authority()

    def test_inspection_cli_is_mutually_exclusive_and_emit_route_is_unchanged(self):
        with mock.patch.object(raw, "inspect_authority", return_value={"inspection": True}), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            raw.main(["--inspect-authority-json"])
            self.assertEqual(json.loads(output.getvalue()), {"inspection": True})
        with mock.patch.object(raw, "emit_rust") as emit:
            raw.main(["--emit-rust"])
            emit.assert_called_once_with()
        for argv in ([], ["--emit-rust", "--inspect-authority-json"]):
            with mock.patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit) as error:
                raw.main(argv)
            self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
