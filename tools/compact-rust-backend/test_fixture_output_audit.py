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

"""Evidence-integrity controls; mocked commands are not compiler qualification."""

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
import fixture_output_audit as auditing


class FixtureAuditTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        # macOS /var is a symlink; use the actual path for the audited destination.
        self.root = Path(temporary.name).resolve()
        self.source = self.root / "examples/original.compact"
        self.source.parent.mkdir()
        self.source.write_bytes(b"original contract")
        self.fixture = self.root / "fixtures/lib.rs"
        self.fixture.parent.mkdir()
        self.fixture.write_bytes(b"reviewed output")
        self.audit = self.root / "audit"
        self.commands = []

    def invoke(self, *, update=False, compile_exit=0, format_exit=0, invalid_json=False,
               emitted_symlink=False, compile_exception=None, destination=None, functional=False,
               compiler_launcher=None, rustfmt="rustfmt", extra_arguments=(),
               mutate_source=False):
        source_sha256 = hashlib.sha256(self.source.read_bytes()).hexdigest()
        row = checker.fixture_inventory.SourceRegistration(
            source=self.source,
            role=checker.fixture_inventory.SourceRole.FLAT_LIBRARY,
            source_sha256=source_sha256,
            manifest=None, package=None, library=self.fixture,
            generated_library=self.fixture, retained_ir=None,
            retained_ir_sha256=None, build_script=None, generated_artifact=None,
            consumer=None, namespace=None, compiler_tests=(),
            input_fingerprints=((self.source, source_sha256),),
            frontend_flags=(("--rust-functional-ledger9",) if functional
                            else ("--feature-zkir-v3",)),
            qualification="Synthetic audit fixture; no compiler or proof qualification.",
        )

        def execute(command, **kwargs):
            self.commands.append(command)
            compiler_command = command[1:] if compiler_launcher and command[0] == compiler_launcher else command
            if compiler_command[0] == "audit-test-compiler":
                contract = Path(command[-1]) / "contract"
                contract.mkdir()
                (contract / "lib.rs").write_bytes(b"raw compiler bytes")
                (contract / "rust-capabilities.json").write_text(
                    "invalid" if invalid_json else '{"schema_version":3,"circuits":[]}')
                (contract / "compact-rust-ir.json").write_bytes(b"original raw IR")
                (contract / "checked-programs").mkdir()
                (contract / "checked-programs/program-0.json").write_bytes(b"new complete program")
                (contract / "runtime/empty").mkdir(parents=True)
                (contract / "runtime/lib.rs").write_bytes(b"runtime bytes")
                if emitted_symlink:
                    (contract / "alias").symlink_to(self.source)
                if compile_exception:
                    raise compile_exception
                if mutate_source:
                    self.source.write_bytes(b"changed during compiler execution")
                return subprocess.CompletedProcess(command, compile_exit, "compiler stdout", "compiler stderr")
            self.assertEqual(command[0], rustfmt)
            Path(command[-1]).write_bytes(b"formatted compiler bytes")
            return subprocess.CompletedProcess(command, format_exit, "formatter stdout", "formatter stderr")

        arguments = ["checker", "--retain-output", str(destination or self.audit)]
        if update:
            arguments.append("--update")
        if compiler_launcher:
            arguments += ["--compiler-launcher", compiler_launcher]
        if rustfmt != "rustfmt":
            arguments += ["--rustfmt", rustfmt]
        arguments.extend(extra_arguments)
        self.stderr = io.StringIO()
        with patch.object(checker, "ROOT", self.root), \
             patch.object(checker.fixture_inventory, "source_registry", return_value=[row]), \
             patch.object(checker.fixture_inventory, "emission_fixture", return_value=self.fixture), \
             patch.object(checker, "run", side_effect=execute), \
             patch.dict(checker.os.environ, {"COMPACTC": "audit-test-compiler"}), \
             patch.object(checker.sys, "argv", arguments), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.stderr):
            return checker.main()

    def result(self):
        return json.loads((self.audit / "0000/result.json").read_bytes())

    def test_stale_retains_full_raw_and_formatted_trees_without_accepting_drift(self):
        self.assertEqual(self.invoke(), 1)
        result = self.result()
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")
        self.assertEqual((self.audit / "0000/raw/contract/lib.rs").read_bytes(), b"raw compiler bytes")
        self.assertEqual((self.audit / "0000/final/contract/lib.rs").read_bytes(), b"formatted compiler bytes")
        self.assertEqual(result["raw"]["files"]["contract/lib.rs"]["sha256"],
                         hashlib.sha256(b"raw compiler bytes").hexdigest())
        for phase in ("raw", "final"):
            self.assertEqual((self.audit / f"0000/{phase}/contract/runtime/lib.rs").read_bytes(), b"runtime bytes")
            self.assertTrue((self.audit / f"0000/{phase}/contract/runtime/empty").is_dir())
            self.assertEqual((self.audit / f"0000/{phase}/contract/compact-rust-ir.json").read_bytes(), b"original raw IR")
        self.assertEqual([x["argv"] for x in result["commands"]], self.commands)
        self.assertIn("--feature-zkir-v3", self.commands[0])
        self.assertEqual(result["commands"][0]["stderr"], "compiler stderr")
        self.assertEqual(result["comparison"]["changed"], ["fixtures/lib.rs"])
        self.assertEqual(json.loads((self.audit / "run.json").read_bytes())["result"]["exit_code"], 1)

    def test_compile_refusal_retains_partial_tree_and_cannot_update_oracle(self):
        self.assertEqual(self.invoke(update=True, compile_exit=7), 1)
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")
        result = self.result()
        self.assertEqual([x["phase"] for x in result["commands"]], ["compiler"])
        self.assertEqual(result["commands"][0]["exit_code"], 7)
        self.assertEqual(result["raw"], result["final"])
        self.assertEqual(result["comparison"]["failures"], ["original.compact: compiler stderr"])

    def test_parse_exception_retains_outputs_and_preserves_exception(self):
        with self.assertRaises(json.JSONDecodeError):
            self.invoke(invalid_json=True)
        result = self.result()
        self.assertEqual(result["exception"]["type"], "JSONDecodeError")
        self.assertEqual(result["raw"], result["final"])
        self.assertEqual(len(result["commands"]), 1)
        run = json.loads((self.audit / "run.json").read_bytes())
        self.assertIsNone(run["result"])
        self.assertEqual(run["exception"]["type"], "JSONDecodeError")

    def test_formatter_failure_retains_changed_final_tree_but_never_updates(self):
        self.assertEqual(self.invoke(update=True, format_exit=3), 1)
        result = self.result()
        self.assertEqual(result["commands"][1]["exit_code"], 3)
        self.assertEqual((self.audit / "0000/final/contract/lib.rs").read_bytes(), b"formatted compiler bytes")
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")

    def test_update_keeps_original_fixture_and_complete_program_predecessor_hashes(self):
        programs = self.fixture.parent / "checked-programs"
        programs.mkdir()
        (programs / "old.json").write_bytes(b"reviewed complete program")
        self.assertEqual(self.invoke(update=True, functional=True), 0)
        result = self.result()
        self.assertEqual(result["fixture_predecessor"]["sha256"], hashlib.sha256(b"reviewed output").hexdigest())
        self.assertEqual(result["program_predecessors"]["old.json"]["sha256"],
                         hashlib.sha256(b"reviewed complete program").hexdigest())
        self.assertEqual(self.fixture.read_bytes(), b"formatted compiler bytes")
        self.assertFalse((programs / "old.json").exists())
        self.assertEqual((programs / "program-0.json").read_bytes(), b"new complete program")
        self.assertEqual(self.commands[0][-2], "examples/original.compact")

    def test_spawn_exception_is_not_a_successful_or_missing_command(self):
        with self.assertRaisesRegex(OSError, "spawn failure"):
            self.invoke(compile_exception=OSError("spawn failure"))
        result = self.result()
        self.assertIsNone(result["commands"][0]["exit_code"])
        self.assertEqual(result["exception"]["message"], "spawn failure")
        self.assertIn("contract/lib.rs", result["raw"]["files"])

    def test_existing_or_symlink_destinations_fail_before_invoking_compiler(self):
        destinations = [self.fixture.parent, Path("relative-audit")]
        alias = self.root / "alias"
        alias.symlink_to(self.fixture.parent, target_is_directory=True)
        destinations += [alias, alias / "new"]
        for destination in destinations:
            with self.subTest(destination=destination):
                with self.assertRaises((ValueError, FileExistsError)):
                    self.invoke(destination=destination)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")

    def test_emitted_symlink_forces_audit_failure_without_following_or_updating(self):
        with self.assertRaisesRegex(ValueError, "not a regular file/directory"):
            self.invoke(update=True, emitted_symlink=True)
        result = self.result()
        self.assertEqual(result["archive_error"]["type"], "ValueError")
        self.assertFalse((self.audit / "0000/raw/contract/alias").exists())
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")

    def test_final_archive_failure_prevents_oracle_update_and_retains_primary_error(self):
        copy_tree = auditing.copy_tree

        def copy(source, destination):
            if destination.name == "final":
                raise OSError("audit disk full")
            return copy_tree(source, destination)

        with patch.object(auditing, "copy_tree", side_effect=copy):
            with self.assertRaisesRegex(OSError, "audit disk full"):
                self.invoke(update=True)
        result = self.result()
        self.assertIn("contract/lib.rs", result["raw"]["files"])
        self.assertIsNone(result["final"])
        self.assertEqual(result["archive_error"]["message"], "audit disk full")
        self.assertEqual(result["exception"]["message"], "audit disk full")
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")

    def test_explicit_interpreter_keeps_original_compiler_arguments_and_actual_audit(self):
        interpreter = "/installed tools/Python"
        self.assertEqual(self.invoke(compiler_launcher=interpreter), 1)
        command = self.commands[0]
        self.assertEqual(command[:-1], [interpreter, "audit-test-compiler", "--target", "rust",
                                       "--skip-zk", "--feature-zkir-v3", str(self.source)])
        self.assertEqual(self.result()["commands"][0]["argv"], command)
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")

    def test_registered_source_change_refuses_update_and_retains_raw_evidence(self):
        self.assertEqual(self.invoke(update=True, mutate_source=True), 1)
        result = self.result()
        self.assertEqual([row["phase"] for row in result["commands"]], ["compiler"])
        self.assertEqual(result["comparison"]["changed"], [])
        self.assertEqual(result["comparison"]["failures"], [
            f"original.compact: registered consumer input changed: {self.source}",
        ])
        self.assertEqual(result["source_identity"]["sha256"],
                         hashlib.sha256(b"original contract").hexdigest())
        self.assertEqual((self.audit / "0000/raw/contract/lib.rs").read_bytes(), b"raw compiler bytes")
        self.assertEqual(result["raw"], result["final"])
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")

    def test_current_admission_refuses_unbound_launcher_before_execution_or_binding(self):
        schemas = ("legacy-v1", "derived-audit-v2", "corpus-epoch-v1",
                   "corpus-source430-v1", "corpus-source430-v2",
                   "corpus-e08-v2", "corpus-d2-v2")
        for schema in schemas:
            destination = self.root / f"refused-{schema}"
            with self.subTest(schema=schema), \
                 patch.object(checker.current_emission_gate, "load_bindings") as bindings, \
                 patch.object(checker.current_emission_derived_gate, "load_bindings") as derived, \
                 patch.object(checker.current_emission_source430_gate, "load_bindings_v2_map") as mapped:
                with self.assertRaises(SystemExit) as refusal:
                    self.invoke(
                        compiler_launcher="/installed tools/Python", destination=destination,
                        extra_arguments=("--fixture-source", "current",
                                         "--current-emission-admission", "unread-admission.json",
                                         "--current-emission-admission-sha256", "a" * 64,
                                         "--current-emission-schema", schema),
                    )
                self.assertEqual(refusal.exception.code, 2)
                self.assertIn("current emission admission forbids an unbound compiler launcher",
                              self.stderr.getvalue())
                bindings.assert_not_called()
                derived.assert_not_called()
                mapped.assert_not_called()
                run = json.loads((destination / "run.json").read_bytes())
                self.assertEqual(run["exception"], {"type": "SystemExit", "message": "2"})
                self.assertEqual(run["fixtures"], [])
                self.assertIsNone(run["result"])
        self.assertEqual(self.commands, [])
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")
        self.assertEqual(self.source.read_bytes(), b"original contract")

    def test_explicit_formatter_preserves_its_exit_status_and_never_updates_on_failure(self):
        formatter = "/installed tools/rustfmt"
        self.assertEqual(self.invoke(update=True, rustfmt=formatter, format_exit=9), 1)
        result = self.result()
        self.assertEqual(result["commands"][1]["argv"][:3], [formatter, "--edition", "2024"])
        self.assertEqual(result["commands"][1]["exit_code"], 9)
        self.assertEqual(self.fixture.read_bytes(), b"reviewed output")


if __name__ == "__main__":
    unittest.main()
