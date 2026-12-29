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
import gzip
import json
import os
import re
import shlex
from contextlib import contextmanager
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


# Fixture body comes from merged ecf003dfd61493fc5f13950a0b5c96f2dab6569d.
PR831_WORKFLOW_SHA256 = "6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d"


def historical_pr831_workflow():
    """Read the exact historical workflow body in shallow and offline checkouts."""
    fixture = gate.ROOT / "tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz"
    body = gzip.decompress(fixture.read_bytes())
    if hashlib.sha256(body).hexdigest() != PR831_WORKFLOW_SHA256:
        raise ValueError("historical PR831 workflow body differs")
    return body.decode()


class ReadableSdkWorkflowTests(unittest.TestCase):
    def retained_workflow_commands(self):
        path = gate.ROOT / "tools/compact-rust-backend/tests/readable-sdk-workflow-other-commands-0c405.json"
        body = path.read_bytes()
        self.assertEqual(hashlib.sha256(body).hexdigest(), "dd992adc149584f346e32b6f7fa1c86303e7baeed21fe2aeb13c494029a70a86")
        data = json.loads(body)
        self.assertEqual(data["schema"], "original-readable-sdk-workflow-command-authority/v1")
        self.assertEqual(data["sourceCommit"], "0c4051f499b123f9ea391caa3f5c2bb6153ba4d2")
        return data

    def workflow_step(self, workflow, job, step):
        header = "  " + job + ":\n"
        self.assertEqual(workflow.count(header), 1)
        body = re.split(r"^  [a-z][a-z0-9-]*:\n", workflow.split(header, 1)[1],
                        maxsplit=1, flags=re.M)[0]
        header = "      - name: " + step + "\n"
        self.assertEqual(body.count(header), 1)
        return re.split(r"^      - name: ", body.split(header, 1)[1], maxsplit=1, flags=re.M)[0]

    def assert_other_workflow_commands(self, workflow, scripts):
        data = self.retained_workflow_commands()
        # Keep the exact old whole-command identity; no stripped-flag projection.
        baseline = data["otherCommands"]
        digest = lambda rows: hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(digest(baseline),
                         "332e220ee3af505adc300a307702c192ed9014d7827362ad11d27d0c99460d37")
        expected = list(baseline)
        self.assertEqual([row["index"] for row in data["currentRawCommandChanges"]], [22, 23, 27])
        for row in data["currentRawCommandChanges"]:
            self.assertEqual(expected[row["index"]], row["before"])
            self.assertEqual(row["after"], row["before"] + " --current-readable-raw")
            expected[row["index"]] = row["after"]
        actual = [line.strip() for line in workflow.splitlines()
                  if " tools/compact-rust-backend/check_" in line
                  and not any(script in line for script in scripts)]
        self.assertEqual(actual, expected)
        self.assertEqual(digest(actual),
                         "907d82df6df52f320d383c74a5eb77ae674ed72acc36c98c27ce4ad8d6db2f2a")
        expected_routes = (
            ("product-proofs", "Qualify complete nested-product APIs and selected proofs"),
            ("product-proofs", "Qualify nested component product APIs and four selected proofs"),
            ("product-proofs", "Qualify migrated Ledger 9 Vector proofs"),
            ("component-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("outer-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("native-scenarios", "Run assigned named native scenarios with proofs"),
            ("native-backend", "Check and test native Rust backend"),
        )
        self.assertEqual([(row["job"], row["step"]) for row in data["currentRawRoutes"]],
                         list(expected_routes))
        # Four changed continuation lines are outside the original command-line parser.
        # Check all seven complete step bodies independently, including those lines.
        for row in data["currentRawRoutes"]:
            before, line = row["beforeBody"], row["flagLine"]
            self.assertEqual(before.count(line), 1)
            self.assertNotIn("--current-readable-raw", before)
            after = before.replace(line, line.removesuffix("\n") + " --current-readable-raw\n", 1)
            if (row["job"], row["step"]) == (
                    "component-vector-proof", "Qualify migrated Ledger 9 Vector proofs"):
                # One separately reviewed current-profile route; every other byte stays exact.
                context_line = '            COMPACT_VECTOR_QUALIFICATION_CONTEXT="$VECTOR_ADMISSION" COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256="$VECTOR_ADMISSION_SHA256" \\\n'
                profile_line = '            COMPACT_VECTOR_QUALIFICATION_PROFILE=pr831-cohort-v1 \\\n'
                self.assertEqual(after.count(context_line), 1)
                self.assertNotIn(profile_line, after)
                after = after.replace(context_line, profile_line + context_line, 1)
            self.assertEqual(self.workflow_step(workflow, row["job"], row["step"]), after)

    def assert_selected_workflow_routes(self, workflow):
        # Freeze the original CI modes and argv; explicit routing adds one flag.
        # The old current/default SDK helper and historical fixture paths stay intact.
        families = (
            ("constant_vector_projection", "vector-projection", None),
            ("constant_vector_projection", "constant-valued-vector", "constant"),
            ("map_size_expression", "map-size-expression", None),
            ("direct_fold", "direct-fold", None),
            ("field_return_wrappers", "field-wrappers", None),
            ("tuple_return_wrappers", "tuple-wrappers", None),
            ("unit_mutation_initializers", "unit-initializers", None),
        )
        prefix = ["env", "-u", "LD_LIBRARY_PATH", "nix", "develop", ".#compiler",
                  "--command", "python3", "-X", "faulthandler", "-u"]
        scripts = {"tools/compact-rust-backend/check_" + owner + suffix + ".py"
                   for owner, _, _ in families for suffix in ("", "_proof")}
        selected_lines = []
        for proof, job in ((False, "generated-api"), (True, "build")):
            body = workflow.split("  " + job + ":\n", 1)[1]
            body = body.split("  build:\n" if not proof else "  e2e-tests:\n", 1)[0]
            actual = [shlex.split(line.strip()) for line in body.splitlines()
                      if any(script in line for script in scripts)]
            expected = []
            for owner, output, mode in families:
                suffix = "_proof" if proof else ""
                argv = prefix + ["tools/compact-rust-backend/check_" + owner + suffix + ".py"]
                if proof and mode == "constant":
                    argv += ["--constant-valued-indices"]
                argv += ["--compiler", "$GITHUB_WORKSPACE/result/bin/compactc"]
                if not proof and mode == "constant":
                    argv += ["--source", "examples/rust_backend/constant_valued_vector_indices.compact"]
                if proof and owner in {"direct_fold", "field_return_wrappers",
                                        "tuple_return_wrappers", "unit_mutation_initializers"}:
                    argv += ["--zkir", "$ZKIR"]
                destination = "$RUNNER_TEMP/compact-" + output + ("-proof" if proof else "")
                argv += ["--output", destination]
                if not proof:
                    argv += ["--report", destination + ".json", "--ts-runtime", "$TS_RUNTIME"]
                expected.append(argv + ["--readable-sdk", "--readable-sdk-profile", "pr831-cohort-v1"])
            self.assertEqual(actual, expected)
            selected_lines.extend(line for line in body.splitlines()
                                  if any(script in line for script in scripts))
        self.assertEqual(len(selected_lines), 14)
        self.assertEqual([line.strip() for line in workflow.splitlines() if "--readable-sdk" in line],
                         [line.strip() for line in selected_lines])
        self.assert_other_workflow_commands(workflow, scripts)
        self.assertNotIn("COMPACT_EXTENDED_READABLE_SDK_EPOCH:", workflow)

    def test_live_ci_uses_explicit_readable_sdk_for_exact_fourteen_original_modes(self):
        workflow = historical_pr831_workflow()
        self.assert_selected_workflow_routes(workflow)

    def test_ci_routing_refuses_missing_extra_or_changed_original_arguments(self):
        workflow = historical_pr831_workflow()
        mutations = (
            workflow.replace(" --readable-sdk", "", 1),
            workflow.replace("--source examples/rust_backend/constant_valued_vector_indices.compact",
                             "--source examples/rust_backend/constant_vector_projection.compact", 1),
            workflow.replace("--constant-valued-indices", "--unselected-mode", 1),
            workflow.replace("--case did/timestamp-zero", "--case did/timestamp-zero --readable-sdk", 1),
        )
        for changed in mutations:
            self.assertNotEqual(changed, workflow)
            with self.subTest(changed=hashlib.sha256(changed.encode()).hexdigest()), self.assertRaises(AssertionError):
                self.assert_selected_workflow_routes(changed)


    def test_current_raw_command_authority_refuses_missing_extra_or_unrelated_changes(self):
        workflow = historical_pr831_workflow()
        routes = self.retained_workflow_commands()["currentRawRoutes"]
        line = routes[2]["flagLine"].removesuffix("\n") + " --current-readable-raw\n"
        unsupported = next(line for line in workflow.splitlines()
                           if "check_component_product_vector_proof.py --compiler-receipt" in line)
        profile_line = '            COMPACT_VECTOR_QUALIFICATION_PROFILE=pr831-cohort-v1 \\\n'
        mutations = (
            workflow.replace(profile_line, "", 1),
            workflow.replace(profile_line, profile_line.replace("pr831-cohort-v1", "d2"), 1),
            workflow.replace(profile_line, profile_line + profile_line, 1),
            workflow.replace(line, routes[2]["flagLine"], 1),
            workflow.replace(line, line.removesuffix("\n") + " --current-readable-raw\n", 1),
            workflow.replace(unsupported, unsupported + " --current-readable-raw", 1),
            workflow.replace("check_oracle_acceptance.py", "check_oracle_acceptance.py --unexpected", 1),
        )
        for changed in mutations:
            self.assertNotEqual(changed, workflow)
            with self.subTest(changed=hashlib.sha256(changed.encode()).hexdigest()), self.assertRaises(AssertionError):
                self.assert_selected_workflow_routes(changed)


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


class CurrentReadableCohortAdmissionTests(unittest.TestCase):
    """Current physical refusal and archived runtime/provenance shape controls."""
    table = ReadableSdkSelectionTests.table
    changed_table = ReadableSdkSelectionTests.changed_table

    @contextmanager
    def archived_context(self):
        # The accepted PR831 cohort predates the runtime edits in this
        # checkout. Exercise its downstream shape without treating historical
        # runtime pins as live files.
        import current_readable_raw as raw
        data = raw._active_view()
        archived = {pin['path']: pin for pin in data['contextPins'] if pin['path'] in {
            'runtime-rs/src/recording.rs', 'runtime-rs/src/transaction.rs',
        }}
        self.assertEqual(len(archived), 2)
        self.assertEqual({pin['path'] for pin in data['contextPins']
                          if raw._physical_file(pin['path'])[1] != pin}, set(archived))
        physical = raw._physical

        def historical_only(pin):
            if pin['path'] in archived:
                self.assertEqual(pin, archived[pin['path']])
                return b''  # Context bytes are never interpreted by this unit.
            return physical(pin)

        checked = gate._checked

        def historical_runtime(pin):
            if pin['path'] in {'runtime-rs/src/recording.rs', 'runtime-rs/src/transaction.rs'}:
                self.assertEqual(pin, archived[pin['path']])
                return gate.ROOT / pin['path']
            return checked(pin)

        with patch.object(raw, '_physical', side_effect=historical_only), \
             patch.object(gate, '_checked', side_effect=historical_runtime):
            yield

    def test_pr831_live_checkout_refuses_archived_context(self):
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            gate.inputs(readable_sdk=True, readable_profile='pr831-cohort-v1')

    def test_pr831_archived_complete_shape_and_marker_preserve_historical_goldens(self):
        with self.archived_context():
            paths = gate.inputs(readable_sdk=True, readable_profile="pr831-cohort-v1")
            data = self.table()
            self.assertTrue({gate.ROOT / p["path"] for p in data["runtime"] + data["provenance"]} <= set(paths))
            self.assertIn(gate.ROOT / "tools/compact-rust-backend/tests/current-readable-raw-v1/manifest.json", paths)
            for name in ("manifest.json", "capture-data.json", "data-review.json"):
                self.assertIn(gate.ROOT / "tools/compact-rust-backend/tests/current-readable-raw-v2" / name,
                              paths)
            environment = {}
            gate.current_environment(environment, readable_sdk=True, readable_profile="pr831-cohort-v1")
            self.assertEqual(environment, {"COMPACT_EXTENDED_API_SOURCE_EPOCH": gate.TABLE_SHA256,
                                          "COMPACT_EXTENDED_READABLE_SDK_EPOCH": gate.READABLE_TABLE_SHA256,
                                          "COMPACT_EXTENDED_READABLE_SDK_PROFILE": "pr831-cohort-v1"})
            self.assertNotIn("COMPACT_CURRENT_READABLE_RAW_EPOCH", environment)
            gate.current_environment(environment, readable_sdk=True, readable_profile="pr831-cohort-v1")
            for row in data["entries"]:
                self.assertEqual(gate.goldens(gate.ROOT / row["currentSource"]["path"], readable_sdk=True,
                                              readable_profile="pr831-cohort-v1"),
                                 gate.goldens(gate.ROOT / row["currentSource"]["path"], readable_sdk=True))

    def test_legacy_admission_does_not_implicitly_accept_current_runtime_or_profile(self):
        with self.assertRaisesRegex(ValueError, "source changed: runtime-rs/Cargo.toml"):
            gate.inputs(readable_sdk=True)
        for profile in ("", "d2", "pr831-cohort-v2"):
            with self.subTest(profile=profile), self.assertRaisesRegex(ValueError, "unknown explicit"):
                gate.inputs(readable_sdk=True, readable_profile=profile)
        with self.assertRaisesRegex(ValueError, "requires explicit readable"):
            gate.inputs(readable_profile="pr831-cohort-v1")
        with self.assertRaisesRegex(ValueError, "requires explicit readable"):
            gate.goldens(gate.ROOT, readable_profile="pr831-cohort-v1")
        for selected in (None, "pr831-cohort-v1"):
            value = "pr831-cohort-v1" if selected is None else "d2"
            with self.subTest(selected=selected), self.assertRaisesRegex(ValueError, "conflicting inherited"):
                gate.current_environment({"COMPACT_EXTENDED_READABLE_SDK_PROFILE": value},
                                         readable_sdk=True, readable_profile=selected)

    def test_pr831_only_three_successors_and_all_provenance_remain_mandatory(self):
        with self.archived_context():
            for names in (("runtime-rs/Cargo.toml",),
                          (*gate.PR831_RUNTIME_SUCCESSORS, "runtime-rs/src/lib.rs")):
                with patch.object(gate, "PR831_RUNTIME_SUCCESSORS", frozenset(names)), self.assertRaisesRegex(ValueError, "exact three"):
                    gate.inputs(readable_sdk=True, readable_profile="pr831-cohort-v1")
            bad = dict(gate.PR831_AUTHORITY, sha256="0" * 64)
            with patch.object(gate, "PR831_AUTHORITY", bad), self.assertRaisesRegex(ValueError, "source changed"):
                gate.inputs(readable_sdk=True, readable_profile="pr831-cohort-v1")
            with self.changed_table(lambda d: d["provenance"][0].update(sha256="0" * 64)), self.assertRaisesRegex(ValueError, "source changed"):
                gate.inputs(readable_sdk=True, readable_profile="pr831-cohort-v1")

    def test_every_readable_cli_forwards_explicit_profile_to_all_original_guards(self):
        import ast
        families = ("constant_vector_projection", "map_size_expression", "direct_fold",
                    "field_return_wrappers", "tuple_return_wrappers", "unit_mutation_initializers")
        for family in families:
            for suffix in ("", "_proof"):
                path = gate.ROOT / ("tools/compact-rust-backend/check_" + family + suffix + ".py")
                tree = ast.parse(path.read_text())
                with self.subTest(script=path.name):
                    profile_options = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                                       and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument"
                                       and n.args and isinstance(n.args[0], ast.Constant)
                                       and n.args[0].value == "--readable-sdk-profile"]
                    self.assertEqual(len(profile_options), 1)
                    self.assertEqual(next(ast.literal_eval(k.value) for k in profile_options[0].keywords
                                          if k.arg == "choices"), ("pr831-cohort-v1",))
                    validators = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                                  and isinstance(n.func, ast.Name) and n.func.id == "extended_readable_profile"]
                    self.assertEqual(len(validators), 1)
                    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                             and isinstance(n.func, ast.Name)
                             and n.func.id in {"extended_inputs", "extended_environment", "extended_goldens"}]
                    self.assertTrue(calls)
                    for call in calls:
                        selected = next((k.value for k in call.keywords if k.arg == "readable_profile"), None)
                        self.assertIsInstance(selected, ast.Name)
                        self.assertEqual(selected.id, "readable_profile")


class CurrentReadableCohortWorkflowTests(unittest.TestCase):
    retained_workflow_commands = ReadableSdkWorkflowTests.retained_workflow_commands
    workflow_step = ReadableSdkWorkflowTests.workflow_step
    assert_other_workflow_commands = ReadableSdkWorkflowTests.assert_other_workflow_commands
    assert_selected_workflow_routes = ReadableSdkWorkflowTests.assert_selected_workflow_routes
    def test_profile_workflow_mutants_and_cheap_real_admission_preflight(self):
        workflow = historical_pr831_workflow()
        flag = " --readable-sdk-profile pr831-cohort-v1"
        self.assertEqual(workflow.count(flag), 14)
        step = self.workflow_step(workflow, "source-preflight",
                                  "Check current extended readable SDK admission and original refusal controls")
        self.assertEqual(step, "        run: python3 -B -m unittest discover -s tools/compact-rust-backend -p test_current_readable_sdk.py\n\n")
        for after in (workflow.replace(flag, "", 1),
                      workflow.replace(flag, " --readable-sdk-profile d2", 1),
                      workflow.replace(flag, flag + flag, 1)):
            self.assertNotEqual(after, workflow)
            with self.assertRaises(AssertionError):
                self.assert_selected_workflow_routes(after)


if __name__ == "__main__":
    unittest.main()
