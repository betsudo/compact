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

"""Real captured-input tampering and production proof-block UNIT controls.

These do not build a runner or execute a proof. Production blocks are extracted
without replacing their decisions; only their external runtime context is small.
"""
import ast
import copy
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import shutil
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import current_strict_sources as strict
import current_vector_widening_sources as current

ROOT = Path(current.__file__).resolve().parents[2]
PROOFS = {
    "stateful_local_vector_widening": "check_stateful_local_vector_widening_proof.py",
    "stateful_vector_value_widening": "check_stateful_vector_value_widening_proof.py",
}


def require(value, message):
    if not value:
        raise ValueError(message)


class CurrentWideningBindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="current-widening-controls-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name).resolve()
        cls.table_relative = current.TABLE.relative_to(ROOT)
        cls.data = json.loads(current.TABLE.read_bytes())
        # Copy genuine selected source, IR, Program and SDK bodies once. No mocks
        # substitute their contents, hashes, family sizes or captured membership.
        paths = set(current.inputs())
        for family in PROOFS:
            paths.add(ROOT / "tools/compact-rust-backend/tests" / family / "sources.json")
        for source in paths:
            destination = cls.root / source.relative_to(ROOT)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        for module, attribute, value in (
            (strict, "ROOT", self.root), (current, "ROOT", self.root),
            (current, "TABLE", self.root / self.table_relative),
            (current, "__file__", str(self.root / "tools/compact-rust-backend/current_vector_widening_sources.py")),
        ):
            stack.enter_context(patch.object(module, attribute, value))

    def row(self, family="stateful_local_vector_widening", name="proofs"):
        return next(r for r in self.data["entries"] if r["family"] == family and r["name"] == name)

    def change(self, path, body):
        before = path.read_bytes()
        self.addCleanup(path.write_bytes, before)
        path.write_bytes(body)

    def test_selected_sources_match_every_real_pin(self):
        for row in self.data["entries"] + self.data["refusals"]:
            with self.subTest(source=row["original"]["path"]):
                selected = current.source(self.root / row["original"]["path"])
                self.assertEqual(selected, self.root / row["current"]["path"])
                self.assertEqual(hashlib.sha256(selected.read_bytes()).hexdigest(), row["current"]["sha256"])

    def test_changed_current_source_refuses_selection(self):
        row = self.row()
        source = self.root / row["current"]["path"]
        self.change(source, source.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "source changed"):
            current.source(self.root / row["original"]["path"])

    def test_changed_current_ir_refuses_golden_selection(self):
        row = self.row()
        source = self.root / row["currentIR"]["path"]
        self.change(source, source.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "source changed"):
            current.goldens(self.root / row["original"]["path"])

    def test_extra_program_refuses_captured_membership(self):
        row = self.row()
        extra = self.root / row["currentProgramDirectory"] / "unexpected.json"
        self.assertFalse(extra.exists())
        extra.write_bytes(b"{}\n")
        self.addCleanup(extra.unlink)
        with self.assertRaisesRegex(ValueError, "Program membership"):
            current.goldens(self.root / row["original"]["path"])

    def test_missing_current_program_refuses_inputs(self):
        program = self.root / self.row()["currentPrograms"][0]["path"]
        before = program.read_bytes()
        self.addCleanup(program.write_bytes, before)
        program.unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            current.inputs()

    def test_table_body_cannot_be_replaced(self):
        self.change(current.TABLE, current.TABLE.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "table changed"):
            current.inputs()

    def test_every_current_program_and_ir_is_an_admitted_input(self):
        admitted = set(current.inputs())
        for row in self.data["entries"]:
            with self.subTest(source=row["original"]["path"]):
                for pin in [row["currentIR"], row["currentOrigins"], row["currentSDKArtifacts"], *row["currentPrograms"]]:
                    self.assertIn(self.root / pin["path"], admitted)

    def production_blocks(self, family):
        source = ROOT / "tools/compact-rust-backend" / PROOFS[family]
        tree = ast.parse(source.read_bytes())
        dependencies = [n for n in ast.walk(tree) if isinstance(n, ast.For)
                        and isinstance(n.iter, ast.List)
                        and any(isinstance(v, ast.Name) and v.id == "current_ir" for v in n.iter.elts)]
        mutations = [n for n in ast.walk(tree) if isinstance(n, ast.If)
                     and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name)
                     and n.test.left.id == "label" and len(n.test.comparators) == 1
                     and isinstance(n.test.comparators[0], ast.Constant)
                     and n.test.comparators[0].value == "changed-ir"]
        self.assertEqual(len(dependencies), 1)
        self.assertEqual(len(mutations), 1)
        return source, dependencies[0], mutations[0]

    def context(self, family, scratch):
        row = self.row(family)
        ir, programs = current.goldens(self.root / row["original"]["path"])
        generated = scratch / "generated"
        shutil.copytree(ir.parent.parent, generated)
        return dict(ROOT=self.root, require=require, current_ir=ir,
                    current_programs=programs, generated=generated,
                    current_widening=current,
                    main_gate=SimpleNamespace(
                        FIXTURES=self.root / "tools/compact-rust-backend/tests" / family,
                        SOURCES=self.root / "examples/rust_backend" / family))

    def test_actual_proof_dependency_guards_require_current_programs(self):
        for family in PROOFS:
            with self.subTest(family=family), tempfile.TemporaryDirectory() as directory:
                source, block, _ = self.production_blocks(family)
                namespace = self.context(family, Path(directory))
                required = eval(compile(ast.Expression(block.iter), str(source), "eval"), namespace)
                namespace["tracked"] = {str(p.resolve(strict=True)) for p in required}
                code = compile(ast.Module(body=[block], type_ignores=[]), str(source), "exec")
                exec(code, namespace)  # Positive: all actual mandatory includes.
                missing = next(namespace["current_programs"].glob("*.json"))
                namespace["tracked"].remove(str(missing.resolve(strict=True)))
                with self.assertRaisesRegex(ValueError, "runner omitted"):
                    exec(code, namespace)

    def test_actual_changed_ir_branch_mutates_the_generated_current_body(self):
        for family in PROOFS:
            with self.subTest(family=family), tempfile.TemporaryDirectory() as directory:
                source, _, branch = self.production_blocks(family)
                namespace = self.context(family, Path(directory))
                generated_ir = namespace["generated"] / "contract/compact-rust-ir.json"
                expected = json.loads(generated_ir.read_bytes())
                flip = next(c for c in expected["circuits"] if c["name"] == "flip")
                self.assertEqual(flip["body"]["elements"][0]["index"], 1)
                flip["body"]["elements"][0]["index"] = 0
                negative = Path(directory) / "negative"
                (negative / "contract").mkdir(parents=True)
                # The historical body is deliberately unavailable to this branch.
                historical = self.root / self.row(family)["historicalIR"]["path"]
                self.change(historical, b'{"historical_body_must_not_be_used":true}\n')
                namespace.update(copy=copy, json=json, negative=negative)
                exec(compile(ast.Module(body=branch.body, type_ignores=[]), str(source), "exec"), namespace)
                self.assertEqual(json.loads((negative / "contract/compact-rust-ir.json").read_bytes()), expected)
                self.assertNotEqual(json.loads(generated_ir.read_bytes()), expected)

    def test_actual_over_cap_producers_use_the_admitted_typed_donor(self):
        families = (
            "stateful_local_vector_widening", "stateful_vector_value_widening",
            "fold_vector_result_widening", "vector_alias_source_widening",
            "vector_product_elements", "aggregate_literal_projection_widening",
            "struct_member_literal_widening",
        )
        original = self.root / "examples/rust_backend/fold_vector_result_widening/helper.compact"
        selected = current.source(original)
        typed = selected.read_text()
        historical = original.read_text()
        self.assertNotEqual(typed, historical)
        digest = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
        for family in families:
            with self.subTest(family=family), tempfile.TemporaryDirectory() as directory:
                owner = ROOT / "tools/compact-rust-backend" / f"check_{family}_proof.py"
                tree = ast.parse(owner.read_bytes())
                # Execute the real consecutive construction statements, including
                # the source selector, original/selected pins and premise guards.
                candidates = []
                for node in ast.walk(tree):
                    body = getattr(node, "body", None)
                    if not isinstance(body, list):
                        continue
                    starts = [i for i, stmt in enumerate(body) if isinstance(stmt, ast.Assign)
                              and any(isinstance(t, ast.Name) and t.id == "diagnostic_original"
                                      for t in stmt.targets)]
                    for start in starts:
                        end = next(i for i in range(start, len(body))
                                   if isinstance(body[i], ast.Expr)
                                   and isinstance(body[i].value, ast.Call)
                                   and isinstance(body[i].value.func, ast.Attribute)
                                   and isinstance(body[i].value.func.value, ast.Name)
                                   and body[i].value.func.value.id == "source"
                                   and body[i].value.func.attr == "write_text")
                        candidates.append(body[start:end + 1])
                self.assertEqual(len(candidates), 1)
                namespace = dict(ROOT=self.root, current_widening=current,
                                 main_gate=SimpleNamespace(SOURCES=original.parent),
                                 diagnostic=Path(directory), report={}, digest=digest,
                                 require=require)
                code = compile(ast.Module(body=candidates[0], type_ignores=[]), str(owner), "exec")
                exec(code, namespace)
                def transform(text):
                    text = text.replace("input:Vector<2,Uint<8>>", "input:Vector<16,Uint<8>>")
                    name = {"fold_vector_result_widening": "run_checked",
                            "vector_alias_source_widening": "run_reverse"}.get(family, "run_field")
                    return text.replace("run_checked", name)
                actual = namespace["source"].read_text()
                self.assertEqual(actual, transform(typed))
                self.assertNotEqual(actual, transform(historical))
                self.assertEqual(namespace["report"]["over_cap_input_source"], {
                    "path": str(selected), "sha256": digest(selected),
                    "historical_path": str(original), "historical_sha256": digest(original),
                })

    def value_input_blocks(self):
        source = ROOT / "tools/compact-rust-backend" / PROOFS["stateful_vector_value_widening"]
        tree = ast.parse(source.read_bytes())
        merges = [n for n in ast.walk(tree) if isinstance(n, ast.For)
                  and any(isinstance(v, ast.Name) and v.id == "admitted" for v in ast.walk(n.iter))
                  and any(isinstance(v, ast.Constant) and v.value == "inputs" for v in ast.walk(n.iter))]
        guards = [n for n in ast.walk(tree) if isinstance(n, ast.For) and isinstance(n.iter, ast.List)
                  and isinstance(n.target, ast.Name) and n.target.id == "field"
                  and any(isinstance(v, ast.Constant) and v.value == "source_hashes" for v in n.iter.elts)]
        self.assertEqual(len(merges), 1)
        self.assertEqual(len(guards), 1)
        helper = ROOT / "tools/compact-rust-backend/did_proof_gate.py"
        unchanged = next(n for n in ast.parse(helper.read_bytes()).body
                         if isinstance(n, ast.FunctionDef) and n.name == "unchanged")
        digest = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
        namespace = dict(ROOT=self.root, require=require, Path=Path, digest=digest,
                         common=SimpleNamespace(sha256=digest))
        exec(compile(ast.Module(body=[unchanged], type_ignores=[]), str(helper), "exec"), namespace)
        row = self.row("stateful_vector_value_widening")
        paths = [self.root / pin["path"] for pin in
                 [row["currentIR"], row["currentPrograms"][0], row["currentSDKArtifacts"]]]
        namespace["admitted"] = {"inputs": {p.relative_to(self.root).as_posix(): digest(p) for p in paths}}
        namespace["report"] = {field: {} for field in
                               ["source_hashes", "material_hashes", "dust_fixture_hashes", "compiler_tools"]}
        return (compile(ast.Module(body=[merges[0]], type_ignores=[]), str(source), "exec"),
                compile(ast.Module(body=[guards[0]], type_ignores=[]), str(source), "exec"),
                namespace, paths)

    def test_actual_value_proof_retains_admitted_inputs_for_after_use_guard(self):
        merge, guard, namespace, paths = self.value_input_blocks()
        exec(merge, namespace)
        self.assertEqual(set(namespace["report"]["source_hashes"]), {str(p) for p in paths})
        exec(guard, namespace)
        self.change(paths[1], paths[1].read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "frozen input changed"):
            exec(guard, namespace)

    def test_actual_value_proof_refuses_admitted_mutation_before_build(self):
        merge, _, namespace, paths = self.value_input_blocks()
        self.change(paths[0], paths[0].read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "admitted source changed before runner build"):
            exec(merge, namespace)


if __name__ == "__main__":
    unittest.main()
