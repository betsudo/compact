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


if __name__ == "__main__":
    unittest.main()
