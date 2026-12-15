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

"""Regression controls for retained outputs, separate from current-emitter hosts."""

import contextlib
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_fixture_outputs as checker
import fixture_inventory as inventory


class RetainedEmissionTests(unittest.TestCase):
    def run_check(self, root, row, source_bytes, *, update=False, compile_exit=0):
        commands = []

        def execute(command, **kwargs):
            commands.append(command)
            if command[0] == "test-compactc":
                if compile_exit:
                    return subprocess.CompletedProcess(command, compile_exit, "", "compile refused")
                contract = Path(command[-1]) / "contract"
                contract.mkdir()
                (contract / "lib.rs").write_bytes(source_bytes)
                (contract / "rust-capabilities.json").write_text(json.dumps({
                    "schema_version": 3, "circuits": []}))
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch.object(checker, "ROOT", root), \
             patch.object(inventory, "source_registry", return_value=(row,)), \
             patch.object(checker, "run", side_effect=execute), \
             patch.dict(checker.os.environ, {"COMPACTC": "test-compactc"}), \
             patch.object(checker.sys, "argv", ["check_fixture_outputs.py", *(["--update"] if update else [])]), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = checker.main()
        return result, commands

    def registration(self, root):
        source = root / "examples/rust_backend/circuit.compact"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("export pure circuit x(): Boolean { return true; }\n")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        return inventory.SourceRegistration(
            source=source, role=inventory.SourceRole.GENERATED_CONSUMER,
            source_sha256=digest, manifest=None, package=None, library=None,
            generated_library=None, retained_ir=None, retained_ir_sha256=None,
            build_script=None, generated_artifact=None, consumer=None, namespace=None,
            compiler_tests=(), input_fingerprints=((source, digest),),
            frontend_flags=("--feature-zkir-v3",), qualification="Synthetic test input")

    def test_current_output_drift_is_rejected_and_never_updates_the_oracle(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            row = self.registration(root)
            snapshot = inventory.emission_fixture(row, root)
            snapshot.parent.mkdir(parents=True)
            snapshot.write_bytes(b"reviewed emitter output\n")
            self.assertEqual(self.run_check(root, row, snapshot.read_bytes())[0], 0)
            # Even if both frontend and Cargo use this new emitter output, the
            # independent reviewed oracle must still reject its unreviewed drift.
            result, commands = self.run_check(root, row, b"new current-emitter output\n")
            self.assertEqual(result, 1)
            self.assertEqual(snapshot.read_bytes(), b"reviewed emitter output\n")
            self.assertIn("--feature-zkir-v3", commands[0])

    def test_missing_oracle_is_a_failure_until_explicit_update(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            row = self.registration(root)
            snapshot = inventory.emission_fixture(row, root)
            self.assertEqual(self.run_check(root, row, b"fresh output\n")[0], 1)
            self.assertFalse(snapshot.exists())
            self.assertEqual(self.run_check(root, row, b"fresh output\n", update=True)[0], 0)
            self.assertEqual(snapshot.read_bytes(), b"fresh output\n")

    def test_failed_compilation_cannot_replace_an_existing_oracle(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            row = self.registration(root)
            snapshot = inventory.emission_fixture(row, root)
            snapshot.parent.mkdir(parents=True)
            snapshot.write_bytes(b"reviewed output\n")
            self.assertEqual(self.run_check(root, row, b"bad output", update=True, compile_exit=1)[0], 1)
            self.assertEqual(snapshot.read_bytes(), b"reviewed output\n")


class ExactSourceSelectorTests(unittest.TestCase):
    """Selectors choose original identities without claiming compiler compatibility."""

    def run_selection(self, root, selectors, *, lane="registered"):
        prototype = RetainedEmissionTests().registration(root)
        names = (
            "examples/adt/tests/list_field.compact",
            "tools/compact-rust-backend/fixtures/upstream-672/list-field-original/list_field.compact",
            "examples/rust_backend/unique.compact",
        )
        rows = []
        for name in names:
            source = root / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(b"export pure circuit x(): Boolean { return true; }\n")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            row = replace(prototype, source=source, source_sha256=digest,
                          input_fingerprints=((source, digest),))
            snapshot = inventory.emission_fixture(row, root)
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            snapshot.write_bytes(b"reviewed output\n")
            rows.append(row)
        commands = []

        def execute(command, **kwargs):
            commands.append(command)
            if command[0] == "test-compactc":
                contract = Path(command[-1]) / "contract"
                contract.mkdir()
                (contract / "lib.rs").write_bytes(b"reviewed output\n")
                (contract / "rust-capabilities.json").write_text(json.dumps({
                    "schema_version": 3, "circuits": []}))
            return subprocess.CompletedProcess(command, 0, "", "")

        argv = ["check_fixture_outputs.py", "--fixture-source", lane]
        for selector in selectors:
            argv += ["--only", selector]
        with patch.object(checker, "ROOT", root), \
             patch.object(inventory, "source_registry", return_value=tuple(rows)), \
             patch.object(checker, "run", side_effect=execute), \
             patch.dict(checker.os.environ, {"COMPACTC": "test-compactc"}), \
             patch.object(checker.sys, "argv", argv), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                result = checker.main()
            except SystemExit as error:
                result = error
        compiled = [Path(command[-2]).relative_to(root).as_posix()
                    for command in commands if command[0] == "test-compactc"]
        return result, compiled, commands

    def test_basename_preserves_all_collision_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, compiled, _ = self.run_selection(Path(temporary), ["list_field.compact"])
            self.assertEqual(result, 0)
            self.assertEqual(set(compiled), {
                "examples/adt/tests/list_field.compact",
                "tools/compact-rust-backend/fixtures/upstream-672/list-field-original/list_field.compact"})

    def test_exact_paths_make_disjoint_same_basename_partitions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old = "examples/adt/tests/list_field.compact"
            later = "tools/compact-rust-backend/fixtures/upstream-672/list-field-original/list_field.compact"
            result_a, a, _ = self.run_selection(root, [old])
            result_b, b, _ = self.run_selection(root, [later])
            result_all, all_rows, _ = self.run_selection(root, ["list_field.compact"])
            self.assertEqual((result_a, result_b, result_all), (0, 0, 0))
            self.assertEqual(a, [old])
            self.assertEqual(b, [later])
            self.assertFalse(set(a) & set(b))
            self.assertEqual(set(a) | set(b), set(all_rows))

    def test_mixed_basename_and_path_does_not_duplicate_a_row(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, compiled, _ = self.run_selection(Path(temporary), [
                "list_field.compact", "examples/adt/tests/list_field.compact", "list_field.compact"])
            self.assertEqual(result, 0)
            self.assertEqual(len(compiled), 2)
            self.assertEqual(len(set(compiled)), 2)

    def test_unknown_basename_refuses_before_transport(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, compiled, commands = self.run_selection(Path(temporary), ["missing.compact"])
            self.assertIsInstance(result, SystemExit)
            self.assertIn("missing.compact", str(result))
            self.assertEqual((compiled, commands), ([], []))

    def test_mixed_known_and_unknown_path_refuses_before_transport(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, compiled, commands = self.run_selection(Path(temporary), [
                "list_field.compact", "examples/missing/list_field.compact"])
            self.assertIsInstance(result, SystemExit)
            self.assertIn("examples/missing/list_field.compact", str(result))
            self.assertEqual((compiled, commands), ([], []))

    def test_exact_paths_do_not_accept_lexical_aliases(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            name = "examples/adt/tests/list_field.compact"
            for alias in ("./" + name, "examples/adt/../adt/tests/list_field.compact",
                          str(root / name)):
                with self.subTest(alias=alias):
                    result, compiled, commands = self.run_selection(root, [alias])
                    self.assertIsInstance(result, SystemExit)
                    self.assertEqual((compiled, commands), ([], []))

    def test_basename_and_distinct_exact_path_form_a_union(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, compiled, _ = self.run_selection(Path(temporary), [
                "unique.compact", "examples/adt/tests/list_field.compact"])
            self.assertEqual(result, 0)
            self.assertEqual(set(compiled), {"examples/rust_backend/unique.compact",
                                            "examples/adt/tests/list_field.compact"})

    def test_explicit_original_lane_accepts_exact_original_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            name = "tools/compact-rust-backend/fixtures/upstream-672/list-field-original/list_field.compact"
            result, compiled, _ = self.run_selection(Path(temporary), [name], lane="original")
            self.assertEqual(result, 0)
            self.assertEqual(compiled, [name])


if __name__ == "__main__":
    unittest.main()
