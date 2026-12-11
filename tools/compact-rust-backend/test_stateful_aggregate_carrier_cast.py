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


"""Opt-in genuine Scheme/Rust carrier regression; no Cargo, keys or proofs.

Root must supply COMPACTC_SCHEME (new Scheme source epoch) and COMPACTC,
materialize the already reviewed typed fixture, then set
COMPACT_STATEFUL_CARRIER_COMPILER_CHECKS=1. Source-only/default runs skip.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tools/compact-rust-backend/tests/strict-field-successors/functional/vector_map_fixture/vector_map_composition.compact"
FIXTURE_SHA256 = "5825cb9237d12826208ea8ee6305eee5edb1471de64c7999394cfaa43e5b9b15"


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


@unittest.skipUnless(os.environ.get("COMPACT_STATEFUL_CARRIER_COMPILER_CHECKS") == "1",
                     "requires explicitly admitted new Scheme/Rust compiler pair")
class StatefulAggregateCarrierCompilerTests(unittest.TestCase):
    def run_compiler(self, compiler, arguments):
        return subprocess.run([compiler, *arguments], cwd=ROOT, env=os.environ.copy(),
                              capture_output=True, text=True, timeout=120, check=False)

    def compile_positive(self, source, output):
        scheme = self.run_compiler(os.environ["COMPACTC_SCHEME"],
            ["--emit-rust-ir", "--feature-zkir-v3", "--skip-ts", "--skip-zk", str(source), str(output / "scheme")])
        self.assertEqual(scheme.returncode, 0, scheme.stderr)
        candidates = list((output / "scheme").rglob("compact-rust-ir.json"))
        self.assertEqual(len(candidates), 1)
        ir = json.loads(candidates[0].read_text())
        nested_maps = [node for node in nodes(ir) if node.get("kind") == "if" and
            any(child.get("kind") == "vector_map" for arm in ("then", "otherwise")
                for child in nodes(node.get(arm)))]
        self.assertTrue(nested_maps, "nested map conditional must remain in genuine IR")
        for branch in nested_maps:
            then, otherwise = branch["then"], branch["otherwise"]
            self.assertEqual(then.get("kind"), "coerce")
            self.assertEqual(otherwise.get("kind"), "coerce")
            self.assertEqual(then["ty"], otherwise["ty"])
        self.assertIn("map body denied", json.dumps(ir))
        nested = [circuit for circuit in ir["stateful_circuits"]
                  if circuit["name"] == "nested"]
        self.assertEqual(len(nested), 1)
        returned = nested[0]["return_value"]
        self.assertEqual(returned["kind"], "expression")
        self.assertEqual(returned["value"]["kind"], "coerce")
        self.assertEqual(returned["value"]["ty"], nested[0]["result"])
        self.assertEqual(returned["value"]["value"],
                         {"kind": "parameter", "name": "mapped"})
        rust = self.run_compiler(os.environ["COMPACTC"],
            ["--target", "rust", "--skip-zk", "--rust-functional-ledger9",
             "--rust-require-recording", "--rust-runtime-root", str(ROOT), str(source), str(output / "rust")])
        self.assertEqual(rust.returncode, 0, rust.stderr)
        self.assertEqual(len(list((output / "rust").rglob("lib.rs"))), 1)
        # Distinct captures keep the actual source names and origins; no normalizing.

    def source(self):
        data = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), FIXTURE_SHA256)
        return data.decode()

    def test_exact_typed_nested_map_source_emits_both_carriers(self):
        self.source()
        with tempfile.TemporaryDirectory(prefix="compact-carrier-positive-") as temporary:
            self.compile_positive(FIXTURE, Path(temporary))

    def test_reversed_conditional_carriers_emit_without_a_common_type_waiver(self):
        source = self.source()
        original = '''  const mapped = selected ? map((x: Field): Vector<2, Field> => {
    assert(permit, "map body denied");
    const inner: Vector<2, Field> = [x, x + 1];
    return map((y: Field): Field => bump(y), inner);
  }, values) : [[7 as Field, 7 as Field], [7 as Field, 7 as Field]];'''
        reversed_branches = '''  const mapped = selected ? [[7 as Field, 7 as Field], [7 as Field, 7 as Field]] : map((x: Field): Vector<2, Field> => {
    assert(permit, "map body denied");
    const inner: Vector<2, Field> = [x, x + 1];
    return map((y: Field): Field => bump(y), inner);
  }, values);'''
        self.assertEqual(source.count(original), 1)
        with tempfile.TemporaryDirectory(prefix="compact-carrier-reversed-") as temporary:
            directory = Path(temporary)
            path = directory / "reversed_carriers.compact"
            path.write_text(source.replace(original, reversed_branches))
            self.compile_positive(path, directory)

    def require_frontend_refusal(self, source, diagnostic):
        with tempfile.TemporaryDirectory(prefix="compact-carrier-refusal-") as temporary:
            directory = Path(temporary)
            path = directory / "invalid_carriers.compact"
            path.write_text(source)
            result = self.run_compiler(os.environ["COMPACTC_SCHEME"],
                ["--emit-rust-ir", "--feature-zkir-v3", "--skip-ts", "--skip-zk", str(path), str(directory / "out")])
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(diagnostic, result.stderr)

    def test_variable_uint_to_field_stays_an_explicit_conversion(self):
        self.require_frontend_refusal(
            "export pure circuit invalid(value: Uint<8>): Field { return value; }\n",
            "mismatch between actual return type")

    def test_incompatible_conditional_dimension_is_not_coerced(self):
        self.require_frontend_refusal(
            "export pure circuit invalid(pick: Boolean, values: Vector<2, Field>): Vector<2, Field> { return pick ? values : [0 as Field]; }\n",
            "condition branches")


if __name__ == "__main__":
    unittest.main()
