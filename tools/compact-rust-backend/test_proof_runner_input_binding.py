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

"""Finite input-binding controls for Cargo proof runners."""

import hashlib
import ast
import os
import shutil
from types import SimpleNamespace
import proof_runner_input_binding as binding
import json
from pathlib import Path
import tempfile
import unittest

from did_proof_gate import hashes
from proof_runner_input_binding import (depfile_prerequisites, prepare_generated_inputs,
                                        qualify_dependency_inputs)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class RunnerInputBindingTests(unittest.TestCase):
    def test_depfile_skips_target_and_resolves_escaped_prerequisites(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            first = root / "input one.rs"
            second = root / "other.rs"
            first.write_text("one\n")
            second.write_text("two\n")
            rule = "target/proof-checks/runner: input\\ one.rs \\\n other.rs\n"
            self.assertEqual(depfile_prerequisites(rule, root), {str(first), str(second)})
            with self.assertRaisesRegex(ValueError, "invalid actual runner dependency rule"):
                depfile_prerequisites("target/proof-checks/runner:\n", root)
            with self.assertRaises(FileNotFoundError):
                depfile_prerequisites("target/proof-checks/runner: missing.rs\n", root)

    def test_generated_target_input_is_prepared_and_source_owned(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            output = root / "evidence"
            output.mkdir()
            owner = root / "fixture/build.rs"
            owner.parent.mkdir()
            owner.write_text("fn main() {}\n")
            manifest = root / "fixture/Cargo.toml"
            manifest.write_text('[package]\nname = "fixture"\nversion = "1.0.0"\n')
            rerun = root / "fixture/source.txt"
            rerun.write_text("original source\n")
            (root / "Cargo.lock").write_text('[[package]]\nname = "fixture"\nversion = "1.0.0"\n')
            generated = root / "target/proof-checks/build/fixture/out/contract.rs"
            generated.parent.mkdir(parents=True)
            generated.write_text("pub const PINNED: u8 = 1;\n")
            script_log = generated.parent.parent / "output"
            script_log.write_text("cargo:rerun-if-changed=source.txt\n")
            package = {"id": "fixture 1.0.0", "name": "fixture", "version": "1.0.0",
                       "source": None, "manifest_path": str(manifest),
                       "targets": [{"kind": ["custom-build"], "src_path": str(owner)}]}
            report = {"source_hashes": hashes([owner, manifest, rerun, root / "Cargo.lock"]),
                      "generated_input_hashes": {}}
            calls = []

            def execute(label, command, stdout=None):
                calls.append((label, command))
                if label == "locked-build-metadata":
                    stdout.write_text(json.dumps({"packages": [package],
                                                  "target_directory": str(root / "target")}))
                elif label == "prepare-runner-inputs":
                    stdout.write_text(json.dumps({"reason": "build-script-executed",
                                                  "package_id": package["id"],
                                                  "out_dir": str(generated.parent)}) + "\n")

            prepare_generated_inputs(root, output, report, execute,
                                     "stateful-local-vector-widening", digest)
            self.assertEqual([call[0] for call in calls],
                             ["locked-build-metadata", "prepare-runner-inputs"])
            self.assertEqual(report["generated_build_inputs_before_compile"],
                             hashes([generated, script_log]))
            self.assertEqual(report["prepared_build_scripts"][0]
                             ["rerun_inputs_before_preparation"], hashes([rerun]))
            qualified, origins = qualify_dependency_inputs({str(owner), str(generated)},
                {"source_hashes": report["source_hashes"],
                 "generated_build_inputs_before_compile": report["generated_build_inputs_before_compile"]},
                digest)
            self.assertEqual(qualified[str(generated)], digest(generated))
            self.assertEqual(origins[str(generated)], ["generated_build_inputs_before_compile"])

            unknown = root / "target/proof-checks/build/fixture/out/unknown.rs"
            unknown.write_text("not pinned\n")
            with self.assertRaisesRegex(ValueError, "missing or inconsistent"):
                qualify_dependency_inputs({str(unknown)},
                    {"source_hashes": report["source_hashes"],
                     "generated_build_inputs_before_compile": report["generated_build_inputs_before_compile"]},
                    digest)
            generated.write_text("changed after preparation\n")
            with self.assertRaisesRegex(ValueError, "changed after physical prebuild binding"):
                qualify_dependency_inputs({str(generated)},
                    {"generated_build_inputs_before_compile": report["generated_build_inputs_before_compile"]},
                    digest)
            generated.write_text("pub const PINNED: u8 = 1;\n")
            rerun.write_text("changed after source pin\n")
            changed_report = {"source_hashes": report["source_hashes"].copy(),
                              "generated_input_hashes": {}}
            changed_output = root / "changed-evidence"
            changed_output.mkdir()
            with self.assertRaisesRegex(ValueError, "local generated-input rerun member absent"):
                prepare_generated_inputs(root, changed_output, changed_report, execute,
                                         "stateful-product-vector-widening", digest)
            rerun.write_text("original source\n")
            untracked_report = {"source_hashes": hashes([owner, manifest, root / "Cargo.lock"]),
                                "generated_input_hashes": {}}
            untracked_output = root / "untracked-evidence"
            untracked_output.mkdir()
            with self.assertRaisesRegex(ValueError, "local generated-input rerun member absent"):
                prepare_generated_inputs(root, untracked_output, untracked_report, execute,
                                         "stateful-product-vector-widening", digest)

    def test_conflicting_authorities_and_empty_depfile_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "input.rs"
            path.write_text("one\n")
            with self.assertRaisesRegex(ValueError, "empty actual runner dependency"):
                qualify_dependency_inputs(set(), {"source_hashes": hashes([path])}, digest)
            with self.assertRaisesRegex(ValueError, "missing or inconsistent"):
                qualify_dependency_inputs({str(path)},
                    {"source_hashes": hashes([path]), "generated": {str(path): "0" * 64}}, digest)


    def test_opt_in_file_resolution_matches_original_across_symlink_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            repo, outside = base / "repo", base / "outside"
            repo.mkdir()
            (outside / "deep").mkdir(parents=True)
            (repo / "file.rs").write_text("wrong lexical file")
            physical = outside / "file.rs"
            physical.write_text("actual physical file")
            (repo / "jump").symlink_to(outside / "deep", target_is_directory=True)
            raw = "runner: jump/../file.rs\n"
            self.assertEqual(depfile_prerequisites(raw, repo), {str(physical)})
            self.assertEqual(depfile_prerequisites(raw, repo,
                prepared_directories={}, digest=digest), {str(physical)})

    def test_symlink_parent_traversal_cannot_mask_an_aliased_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            repo, outside = base / "repo", base / "outside"
            (repo / "watched").mkdir(parents=True)
            (outside / "deep").mkdir(parents=True)
            (outside / "watched").mkdir()
            (repo / "jump").symlink_to(outside / "deep", target_is_directory=True)
            # Both destinations exist, so a lexical-first implementation could
            # silently bind the in-repository directory instead of refusing.
            declared = repo / "jump/../watched"
            lexical = repo / "watched"
            snapshot = binding._directory_snapshot(lexical, {}, digest)
            with self.assertRaisesRegex(ValueError, "aliased prepared directory"):
                binding._directory_snapshot(declared, {}, digest)
            with self.assertRaisesRegex(ValueError, "non-physical"):
                depfile_prerequisites("runner: jump/../watched\n", repo,
                    prepared_directories={str(lexical): snapshot}, digest=digest)

    def test_only_prepared_directories_expand_to_already_bound_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            watched = root / "programs"
            watched.mkdir()
            member = watched / "program-0.json"
            member.write_text("{}\n")
            snapshot = binding._directory_snapshot(watched, hashes([member]), digest)
            rule = "runner: " + str(watched) + " " + str(member) + "\n"
            with self.assertRaisesRegex(ValueError, "non-file runner prerequisite"):
                depfile_prerequisites(rule, root)
            with self.assertRaisesRegex(ValueError, "unprepared"):
                depfile_prerequisites(rule, root, prepared_directories={}, digest=digest)
            prepared = {str(watched): snapshot}
            self.assertEqual(depfile_prerequisites(rule, root,
                prepared_directories=prepared, digest=digest), {str(member)})
            binding.unchanged_directories({"prepared_directory_inputs": prepared}, digest)
            unknown = watched / "unbound.json"
            unknown.write_text("{}\n")
            with self.assertRaisesRegex(ValueError, "pre-preparation map"):
                binding._directory_snapshot(watched, hashes([member]), digest)

    def test_prepared_directory_refuses_membership_identity_body_and_alias_drift(self):
        mutations = {
            "added": lambda root, leaf: (root / "added.json").write_text("{}"),
            "removed": lambda root, leaf: leaf.unlink(),
            "renamed": lambda root, leaf: leaf.rename(root / "renamed.json"),
            "empty-directory": lambda root, leaf: (root / "new-empty").mkdir(),
            "body": lambda root, leaf: leaf.write_text("changed"),
            "file-alias": lambda root, leaf: (root / "alias.json").symlink_to(leaf),
            "directory-alias": lambda root, leaf: (root / "alias-dir").symlink_to(root, target_is_directory=True),
            "mode": lambda root, leaf: leaf.chmod(0o600),
            "root-replaced": lambda root, leaf: (root.rename(root.with_name("old-root")),
                root.mkdir(), (root / "program-0.json").write_text("{}\n")),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve() / "watched"
                root.mkdir()
                member = root / "program-0.json"
                member.write_text("{}\n")
                snapshot = binding._directory_snapshot(root, hashes([member]), digest)
                report = {"prepared_directory_inputs": {str(root): snapshot}}
                mutate(root, member)
                with self.assertRaises((ValueError, FileNotFoundError)):
                    binding.unchanged_directories(report, digest)

    def test_empty_prepared_directory_is_watched_and_alias_roots_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            watched = root / "empty"
            watched.mkdir()
            source = root / "source.rs"
            source.write_text("fn main() {}\n")
            snapshot = binding._directory_snapshot(watched, {}, digest)
            rule = "runner: " + str(watched) + " " + str(source) + "\n"
            self.assertEqual(depfile_prerequisites(rule, root,
                prepared_directories={str(watched): snapshot}, digest=digest), {str(source)})
            alias = root / "alias"
            alias.symlink_to(watched, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "aliased"):
                binding._directory_snapshot(alias, {}, digest)
            with self.assertRaisesRegex(ValueError, "non-physical"):
                depfile_prerequisites(rule.replace(str(watched), str(alias)), root,
                    prepared_directories={str(watched): snapshot}, digest=digest)

    def test_every_direct_pre_key_runner_checks_before_after_and_on_exception(self):
        for name in ("check_stateful_product_vector_widening_proof.py",
                     "check_direct_stateful_vector_literal_returns_proof.py"):
            tree = ast.parse(Path(__file__).with_name(name).read_text())
            blocks = []
            for parent in ast.walk(tree):
                for _, value in ast.iter_fields(parent):
                    if not isinstance(value, list):
                        continue
                    for index, node in enumerate(value):
                        if not isinstance(node, ast.Try) or not node.body:
                            continue
                        call = node.body[0]
                        if (isinstance(call, ast.Assign) and isinstance(call.value, ast.Call)
                                and isinstance(call.value.func, ast.Attribute)
                                and isinstance(call.value.func.value, ast.Name)
                                and call.value.func.value.id == "subprocess" and call.value.func.attr == "run"):
                            blocks.append([value[index-1], node])
            self.assertEqual(len(blocks), 2)
            for index, block in enumerate(blocks):
                for mode in ("unchanged", "preexisting-drift", "command-drift", "exception-drift"):
                    with self.subTest(owner=name, site=index, mode=mode), tempfile.TemporaryDirectory() as directory:
                        root = Path(directory).resolve()
                        watched = root / "watched"
                        watched.mkdir()
                        leaf = watched / "input.json"
                        leaf.write_text("{}")
                        report = {"prepared_directory_inputs": {str(watched):
                            binding._directory_snapshot(watched, hashes([leaf]), digest)}}
                        calls = []
                        def controlled(*args, **kwargs):
                            calls.append((args, kwargs))
                            if mode in ("command-drift", "exception-drift"):
                                (watched / "new-empty").mkdir()
                            if mode == "exception-drift":
                                raise RuntimeError("controlled subprocess failure")
                            return SimpleNamespace(returncode=1, stderr="original refusal", stdout="")
                        if mode == "preexisting-drift":
                            (watched / "new-empty").mkdir()
                        namespace = dict(runner_inputs=binding, report=report, digest=digest,
                            subprocess=SimpleNamespace(run=controlled), runner="/actual/runner",
                            negative=root / "negative", excessive=root / "over-cap", ROOT=root, env={})
                        code = compile(ast.Module(body=block, type_ignores=[]), name, "exec")
                        if mode == "unchanged":
                            exec(code, namespace)
                            self.assertEqual(len(calls), 1)
                            self.assertTrue(calls[0][1]["capture_output"])
                            self.assertTrue(calls[0][1]["text"])
                        else:
                            with self.assertRaises((ValueError, FileNotFoundError)):
                                exec(code, namespace)
                            self.assertEqual(len(calls), 0 if mode == "preexisting-drift" else 1)

    def test_actual_proof_callers_guard_after_commands_final_and_retain_raw_before_parse(self):
        for name in ("check_stateful_product_vector_widening_proof.py",
                     "check_direct_stateful_vector_literal_returns_proof.py"):
            tree = ast.parse(Path(__file__).with_name(name).read_text())
            run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
            block = next(n for n in run.body if isinstance(n, ast.Try))
            execute = next(n for n in block.body if isinstance(n, ast.FunctionDef) and n.name == "execute")
            with self.subTest(owner=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                watched = root / "watched"
                watched.mkdir()
                leaf = watched / "input.json"
                leaf.write_text("{}")
                report = {"prepared_directory_inputs": {str(watched):
                    binding._directory_snapshot(watched, hashes([leaf]), digest)}}
                def changed(*args, **kwargs):
                    (watched / "new-empty").mkdir()
                namespace = dict(runner_inputs=binding, report=report, digest=digest,
                    admitted={"rust_tools": {}}, unchanged=lambda files: None,
                    common=SimpleNamespace(run=changed), output=root, env={})
                exec(compile(ast.Module(body=[execute], type_ignores=[]), name, "exec"), namespace)
                with self.assertRaises((ValueError, FileNotFoundError)):
                    namespace["execute"]("controlled-mutation", ["runner"])
                with self.assertRaises((ValueError, FileNotFoundError)):
                    exec(compile(ast.Module(body=block.finalbody, type_ignores=[]), name, "exec"),
                         dict(namespace, json=json))
                saved = json.loads((root / "receipt.json").read_text())
                self.assertEqual(saved["status"], "failed")
                self.assertIn("directory_error", saved)
                # Execute the production raw-copy block before the deliberately bad parse.
                start = next(i for i, n in enumerate(block.body) if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "retained_depfile" for t in n.targets))
                finish = next(i for i in range(start, len(block.body)) if isinstance(block.body[i], ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "tracked" for t in block.body[i].targets))
                raw = ("runner: " + str(watched) + "\n").encode()
                depfile = root / "original.d"
                depfile.write_bytes(raw)
                report = {"prepared_directory_inputs": {}}
                with self.assertRaisesRegex(ValueError, "unprepared"):
                    exec(compile(ast.Module(body=block.body[start:finish+1], type_ignores=[]), name, "exec"),
                         dict(runner_inputs=binding, report=report, digest=digest,
                              output=root, depfile=depfile, shutil=shutil, ROOT=root))
                self.assertEqual((root / "runner.d").read_bytes(), raw)
                self.assertEqual(report["runner_depfile"]["sha256"], digest(depfile))
                self.assertFalse(report["runner_depfile"]["parsed"])


if __name__ == "__main__":
    unittest.main()
