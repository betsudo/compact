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


if __name__ == "__main__":
    unittest.main()
