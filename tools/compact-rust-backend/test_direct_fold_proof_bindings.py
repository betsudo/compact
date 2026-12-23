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

"""Exercise the proof owner's real byte-binding block without running proofs."""
import ast
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock

import check_direct_fold as api
import check_direct_fold_proof as gate


def binding_block():
    tree = ast.parse(Path(gate.__file__).read_text())
    run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
    attempt = next(n for n in run.body if isinstance(n, ast.Try))
    loop = next(n for n in attempt.body if isinstance(n, ast.For)
                and isinstance(n.iter, ast.Name) and n.iter.id == "selected_cases")
    def contains(node, text):
        return any(isinstance(n, ast.Constant) and n.value == text for n in ast.walk(node))
    first = next(i for i, n in enumerate(loop.body) if contains(n, " linked full Rust differs"))
    last = next(i for i, n in enumerate(loop.body) if contains(n, " complete linked programs differ"))
    return compile(ast.Module(body=loop.body[first:last + 1], type_ignores=[]),
                   str(gate.__file__), "exec")


class DirectFoldProofBindingTests(unittest.TestCase):
    def prepare(self, name, destination):
        source = gate.extended_source(gate.SOURCES / (name + ".compact"))
        golden_root, programs = gate.extended_goldens(source)
        contract = destination / "contract"
        contract.mkdir(parents=True)
        for original, output in [("lib.raw.rs", "lib.rs"), ("source-ir.json", "compact-rust-ir.json"),
                                 ("compact-rust-origins.raw.json", "compact-rust-origins.raw.json"),
                                 ("rust-capabilities.json", "rust-capabilities.json")]:
            shutil.copyfile(golden_root / original, contract / output)
        shutil.copytree(programs, contract / "checked-programs")
        return dict(name=name, destination=destination, golden_root=golden_root,
                    golden_programs=programs, require=gate.require,
                    fixture=gate.ROOT / ("tests-rust-backend/direct-fold-" + name + "-source"))

    def test_all_ten_current_capture_groups_pass_actual_owner_bindings(self):
        code = binding_block()
        with tempfile.TemporaryDirectory() as directory:
            for name in gate.CASES:
                with self.subTest(source=name):
                    namespace = self.prepare(name, Path(directory) / name)
                    exec(code, namespace)

    def test_historical_origins_and_changed_complete_assets_refuse(self):
        code = binding_block()
        for kind in ("historical-origins", "capabilities", "ir", "program"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                namespace = self.prepare("counter-local-capture", Path(directory) / "generated")
                contract = namespace["destination"] / "contract"
                if kind == "historical-origins":
                    path = contract / "compact-rust-origins.raw.json"
                    old = namespace["fixture"] / path.name
                    self.assertNotEqual(path.read_bytes(), old.read_bytes())
                    path.write_bytes(old.read_bytes())
                    message = "linked compact-rust-origins.raw.json differs"
                else:
                    member, message = {
                        "capabilities": ("rust-capabilities.json", "linked rust-capabilities.json differs"),
                        "ir": ("compact-rust-ir.json", "complete linked IR differs"),
                        "program": ("checked-programs/program-0.json", "complete linked programs differ"),
                    }[kind]
                    path = contract / member
                    path.write_bytes(path.read_bytes() + b" ")
                with self.assertRaisesRegex(gate.common.GateError, message):
                    exec(code, namespace)


def api_readable_binding_block():
    """Exercise the actual API comparison/route, without generating a contract."""
    tree = ast.parse(Path(api.__file__).read_text())
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    attempt = next(n for n in main.body if isinstance(n, ast.Try))
    loop = next(n for n in attempt.body if isinstance(n, ast.For)
                and isinstance(n.iter, ast.Name) and n.iter.id == "DEFINITIONS")
    block = next(n for n in loop.body if isinstance(n, ast.If)
                 and any(isinstance(child, ast.Constant)
                         and child.value == " readable whole Rust library differs"
                         for child in ast.walk(n)))
    return compile(ast.Module(body=[block], type_ignores=[]), str(api.__file__), "exec")


class DirectFoldReadableOwnerRouteTests(unittest.TestCase):
    def cohorts(self):
        names = [row["source"] for row in api.DEFINITIONS]
        self.assertEqual(len(names), 21)
        self.assertEqual(len(set(names)), 21)
        self.assertEqual(len(api.AUXILIARY_SOURCE_NAMES), 11)
        self.assertEqual(len(gate.CASES), 10)
        self.assertEqual(len(set(gate.CASES)), 10)
        self.assertFalse(api.AUXILIARY_SOURCE_NAMES & set(gate.CASES))
        self.assertEqual(set(names), api.AUXILIARY_SOURCE_NAMES | set(gate.CASES))
        return names

    def namespace(self, name, generated, *, readable, readable_profile=None):
        original = api.SOURCES / (name + ".compact")
        source = api.selected_source(name)
        expected = (api.auxiliary_source(original) if name in api.AUXILIARY_SOURCE_NAMES
                    else api.extended_source(original))
        self.assertEqual(source, expected)
        selected = Mock(wraps=api.extended_goldens)
        return dict(name=name, source=source, generated=generated, readable_sdk=readable,
                    readable_profile=readable_profile,
                    AUXILIARY_SOURCE_NAMES=api.AUXILIARY_SOURCE_NAMES,
                    extended_goldens=selected), selected

    def test_all_twenty_one_api_routes_and_ten_proof_routes_keep_fixed_goldens(self):
        code = api_readable_binding_block()
        with tempfile.TemporaryDirectory() as directory:
            generated = Path(directory)
            for name in self.cohorts():
                with self.subTest(source=name):
                    namespace, selected = self.namespace(name, generated, readable=True)
                    if name not in api.AUXILIARY_SOURCE_NAMES:
                        golden, _ = api.extended_goldens(namespace["source"], readable_sdk=True)
                        contract = generated / name / "contract"
                        contract.mkdir(parents=True)
                        shutil.copyfile(golden / "lib.raw.rs", contract / "lib.rs")
                    # Auxiliary routes intentionally have no generated file here:
                    # the readable16 comparison must neither consult nor read it.
                    exec(code, namespace)
                    if name in api.AUXILIARY_SOURCE_NAMES:
                        selected.assert_not_called()
                    else:
                        selected.assert_called_once_with(namespace["source"], readable_sdk=True, readable_profile=None)

    def test_default_routes_do_not_gain_readable_comparison_and_changed_new_body_refuses(self):
        code = api_readable_binding_block()
        with tempfile.TemporaryDirectory() as directory:
            generated = Path(directory)
            for name in self.cohorts():
                with self.subTest(source=name, mode="original-default"):
                    namespace, selected = self.namespace(name, generated, readable=False)
                    exec(code, namespace)
                    selected.assert_not_called()
            for name in gate.CASES:
                with self.subTest(source=name, mode="changed-readable-body"):
                    namespace, selected = self.namespace(name, generated, readable=True)
                    golden, _ = api.extended_goldens(namespace["source"], readable_sdk=True)
                    contract = generated / name / "contract"
                    contract.mkdir(parents=True)
                    (contract / "lib.rs").write_bytes((golden / "lib.raw.rs").read_bytes() + b" ")
                    with self.assertRaisesRegex(ValueError, name + " readable whole Rust library differs"):
                        exec(code, namespace)
                    selected.assert_called_once_with(namespace["source"], readable_sdk=True, readable_profile=None)

    def test_current_profile_keeps_all_twenty_one_routes_and_exact_golden_forwarding(self):
        code = api_readable_binding_block()
        profile = "pr831-cohort-v1"
        with tempfile.TemporaryDirectory() as directory:
            generated = Path(directory)
            for name in self.cohorts():
                with self.subTest(source=name, profile=profile):
                    namespace, selected = self.namespace(name, generated, readable=True,
                                                         readable_profile=profile)
                    if name not in api.AUXILIARY_SOURCE_NAMES:
                        golden, _ = api.extended_goldens(namespace["source"], readable_sdk=True,
                                                         readable_profile=profile)
                        contract = generated / name / "contract"
                        contract.mkdir(parents=True)
                        shutil.copyfile(golden / "lib.raw.rs", contract / "lib.rs")
                    exec(code, namespace)
                    if name in api.AUXILIARY_SOURCE_NAMES:
                        selected.assert_not_called()
                        self.assertFalse((generated / name).exists())
                    else:
                        selected.assert_called_once_with(namespace["source"], readable_sdk=True,
                                                         readable_profile=profile)

    def test_unknown_names_and_auxiliary_sources_keep_fixed_cohort_refusals(self):
        self.cohorts()
        with self.assertRaisesRegex(ValueError, "outside the fixed extended current cohort"):
            api.selected_source("unknown-direct-fold-source")
        with self.assertRaisesRegex(ValueError, "outside fixed readable16"):
            api.extended_goldens(api.SOURCES / "unknown-direct-fold-source.compact", readable_sdk=True)
        for name in api.AUXILIARY_SOURCE_NAMES:
            with self.subTest(source=name), self.assertRaisesRegex(ValueError, "outside fixed readable16"):
                api.extended_goldens(api.selected_source(name), readable_sdk=True)


if __name__ == "__main__":
    unittest.main()
