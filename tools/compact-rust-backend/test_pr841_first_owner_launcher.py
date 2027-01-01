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

"""Source-only controls for the retained first PR841 proof-owner route."""

import ast
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "tools/compact-rust-backend"
LAUNCHER = BACKEND / "pr841_first_owner_launcher.py"
SELECTOR = BACKEND / "current_readable_raw_proof_runtime120.py"
WORKFLOW = ROOT / ".github/workflows/build-compiler.yml"


def source_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FirstOwnerLauncherSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.launcher = source_module("pr841_first_owner_launcher_test", LAUNCHER)
        cls.selector = source_module("pr841_first_owner_selector_test", SELECTOR)

    def test_branch_owner_retains_historical_signed_raw_policy(self):
        policy = BACKEND / "tests/current-readable-raw-proof-runtime120/selection-authority.json"
        workflow = (ROOT / ".github/workflows/pr841-first-original-owner.yml").read_text()
        historical = "5e8709a872eaaebcd6d2819ae6b730f36dda35a267500e383e969e6bb39ff0fe"
        self.assertNotEqual(hashlib.sha256(policy.read_bytes()).hexdigest(), historical)
        command = ("printf '%s  %s\\n' '" + historical + "' "
                   "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/"
                   "selection-authority.json | /usr/bin/sha256sum --check --strict")
        pinned = [line.strip() for line in workflow.splitlines()
                  if "selection-authority.json | /usr/bin/sha256sum --check --strict" in line]
        self.assertEqual(pinned, [command])

    def test_exact_owner_and_child_argv(self):
        owner = ["--compiler-receipt", "/tmp/recipe.json", "--ts-runtime", "/tmp/runtime",
                 "--zkir", "/tmp/zkir", "--output", "/tmp/proof",
                 "--current-readable-raw", "--current-readable-raw-profile", "pr841-runtime120-v1"]
        child = ["--ts-runtime", "/tmp/runtime", "--compiler-receipt", "/tmp/recipe.json",
                 "--output", "/tmp/protocol"]
        self.launcher.arguments("owner", owner)
        self.launcher.arguments("child", child)
        for action, argv in (("owner", owner), ("child", child)):
            for changed in (argv + ["extra"], argv[::-1], [*argv[:1], "relative", *argv[2:]]):
                with self.subTest(action=action, changed=changed), self.assertRaises(ValueError):
                    self.launcher.arguments(action, changed)

    def test_manifest_rows_require_sorted_distinct_canonical_roles(self):
        good = ("0644\t4\t" + "a" * 64 + "\ta.py\n"
                + "0755\t5\t" + "b" * 64 + "\tb.sh\n").encode()
        self.assertEqual(list(self.launcher.manifest_rows(good)), ["a.py", "b.sh"])
        for changed in (good + good.splitlines(keepends=True)[0],
                        good.replace(b"a.py", b"../a.py"),
                        good.replace(b"a.py", b"z.py"),
                        good.replace(b"0644", b"0666"),
                        good.replace(b"a" * 64, b"g" * 64)):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.launcher.manifest_rows(changed)

    def test_retained_role_refuses_mutation_symlink_and_name_rebind(self):
        with tempfile.TemporaryDirectory(prefix="pr841-first-owner-role-") as tmp:
            root = Path(tmp).resolve()
            path = root / "role.py"
            path.write_bytes(b"print('original')\n")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            role = self.launcher.RetainedRole(path, size=path.stat().st_size, digest=digest)
            try:
                path.write_bytes(b"print('different')\n")
                with self.assertRaisesRegex(ValueError, "leaf rebound"):
                    role.check()
            finally:
                role.close()
            path.write_bytes(b"print('original')\n")
            other = root / "other.py"
            other.write_bytes(path.read_bytes())
            path.unlink()
            path.symlink_to(other)
            with self.assertRaises(OSError):
                self.launcher.RetainedRole(path, digest=digest)

    def test_bootstrap_loads_retained_bytes_and_checks_final_identity(self):
        with tempfile.TemporaryDirectory(prefix="pr841-first-owner-bootstrap-") as tmp:
            root = Path(tmp).resolve()
            path = root / "script.py"
            path.write_text("print('retained-original')\n")
            source = path.read_bytes()
            digest = hashlib.sha256(source).hexdigest()
            command = [sys.executable, "-I", "-S", "-B", "-c",
                       self.selector.FIRST_OWNER_BOOTSTRAP, str(path), digest]
            result = subprocess.run(command, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "retained-original")
            wrong = subprocess.run([*command[:-1], "0" * 64], capture_output=True,
                                   text=True, timeout=15)
            self.assertNotEqual(wrong.returncode, 0)
            path.write_text("from pathlib import Path\nPath(__file__).write_text('rebound')\n")
            changed = path.read_bytes()
            command[-1] = hashlib.sha256(changed).hexdigest()
            rebound = subprocess.run(command, capture_output=True, text=True, timeout=15)
            self.assertNotEqual(rebound.returncode, 0)
            self.assertIn("retained first-owner entry rebound", rebound.stderr)

    def test_workflow_uses_identical_retained_bootstrap_and_root_python(self):
        workflow = WORKFLOW.read_text()
        first = ("env -u LD_LIBRARY_PATH nix develop .#compiler --command "
                 "/usr/bin/env -u LD_LIBRARY_PATH -u NODE_PATH -u NODE_OPTIONS "
                 "/usr/bin/python3.14 -I -S -B -X faulthandler -u -c '\n")
        self.assertEqual(workflow.count(first), 1)
        body = workflow.split(first, 1)[1].split(
            "\n          ' \"$PWD/tools/compact-rust-backend/pr841_first_owner_launcher.py\"", 1)[0]
        self.assertEqual(body.removeprefix("          ").replace("\n          ", "\n") + "\n",
                         self.selector.FIRST_OWNER_BOOTSTRAP)
        self.assertNotIn("--command python3 -X faulthandler -u tools/compact-rust-backend/check_vector_component_products_proof.py", workflow)

    def test_system_exit_still_checks_retained_original_identity(self):
        with tempfile.TemporaryDirectory(prefix="pr841-first-owner-exit-") as tmp:
            root = Path(tmp).resolve()
            path = root / "original.py"
            path.write_text("raise SystemExit(0)\n")
            held = self.launcher.RetainedRole(path, digest=hashlib.sha256(path.read_bytes()).hexdigest())
            class Domain:
                def __init__(self, value):
                    self.held = {"original.py": value}
                    self.checks = 0
                def check(self):
                    self.checks += 1
                    self.held["original.py"].check()
            class Sentinel:
                def __init__(self):
                    self.checks = 0
                def check(self):
                    self.checks += 1
            domain, manifest, source = Domain(held), Sentinel(), Sentinel()
            with patch.object(self.launcher, "ROOT", root):
                try:
                    with self.assertRaises(SystemExit):
                        self.launcher.execute_original(domain, manifest, source,
                                                       "original.py", ["--original"])
                    self.assertEqual((domain.checks, manifest.checks, source.checks), (2, 1, 1))
                    path.write_text("from pathlib import Path\nPath(__file__).write_text('changed')\nraise SystemExit(0)\n")
                finally:
                    held.close()
            changed = self.launcher.RetainedRole(path, digest=hashlib.sha256(path.read_bytes()).hexdigest())
            domain = Domain(changed)
            with patch.object(self.launcher, "ROOT", root):
                try:
                    with self.assertRaisesRegex(ValueError, "leaf rebound"):
                        self.launcher.execute_original(domain, manifest, source,
                                                       "original.py", [])
                finally:
                    changed.close()

    def test_selected_child_command_and_disguised_executable_refusal(self):
        selector = self.selector
        child = str(selector.ROOT / selector.FIRST_OWNER_CHILD)
        output = "/tmp/first-owner-output"
        args = [sys.executable, child, "--ts-runtime", "/tmp/runtime",
                "--compiler-receipt", "/tmp/recipe.json", "--output", output + "/protocol"]
        env = {selector.MARKER: selector.PREFIX + "0" * 64,
               selector.FIRST_OWNER_ROUTE: "owner",
               selector.FIRST_OWNER_MANIFEST: "1" * 64,
               selector.FIRST_OWNER_OUTPUT: output}
        pin = {"sha256": "2" * 64, "mode": "100644"}
        with patch.object(selector, "selected", return_value=True), patch.object(
                selector, "_SELECTED_CODE_PINS", {selector.FIRST_OWNER_LAUNCHER: pin}):
            command = selector.owner_command(args, env)
            self.assertEqual(command[:6], [sys.executable, "-I", "-S", "-B", "-c",
                                           selector.FIRST_OWNER_BOOTSTRAP])
            self.assertEqual(command[-6:], ["--ts-runtime", "/tmp/runtime",
                                            "--compiler-receipt", "/tmp/recipe.json",
                                            "--output", output + "/protocol"])
            for changed in (["/tmp/pyt0n", *args[1:]],
                            [sys.executable, str(selector.ROOT / "evil.py"), *args[2:]],
                            [*args[:-1], "/tmp/attacker-protocol"],
                            ["/tmp/pyt0n", "-c", "print('bad')"],
                            args + ["extra"]):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    selector.owner_command(changed, env)
            self.assertEqual(selector.owner_command(["cargo", "metadata"], env),
                             ["cargo", "metadata"])

    def test_symlinked_owner_output_keeps_original_canonical_child_binding(self):
        selector = self.selector
        with tempfile.TemporaryDirectory(prefix="pr841-owner-output-") as tmp:
            root = Path(tmp).resolve()
            original = root / "first"
            moved = root / "second"
            original.mkdir()
            moved.mkdir()
            link = root / "runner-temp"
            link.symlink_to(original, target_is_directory=True)
            raw = str(link / "proof")
            parent_output = self.launcher.canonical_owner_output(raw)
            self.assertEqual(parent_output, str(original / "proof"))
            child = str(selector.ROOT / selector.FIRST_OWNER_CHILD)
            argv = [sys.executable, child, "--ts-runtime", "/tmp/runtime",
                    "--compiler-receipt", "/tmp/recipe.json", "--output",
                    str(original / "proof/protocol")]
            env = {selector.MARKER: selector.PREFIX + "0" * 64,
                   selector.FIRST_OWNER_ROUTE: "owner",
                   selector.FIRST_OWNER_MANIFEST: "1" * 64,
                   selector.FIRST_OWNER_OUTPUT: parent_output}
            pin = {"sha256": "2" * 64, "mode": "100644"}
            with patch.object(selector, "selected", return_value=True), patch.object(
                    selector, "_SELECTED_CODE_PINS", {selector.FIRST_OWNER_LAUNCHER: pin}):
                self.assertEqual(selector.owner_command(argv, env)[-1], argv[-1])
                link.unlink()
                link.symlink_to(moved, target_is_directory=True)
                rebound = self.launcher.canonical_owner_output(raw)
                self.assertEqual(rebound, str(moved / "proof"))
                with self.assertRaisesRegex(ValueError, "exact first owner protocol child"):
                    selector.owner_command([*argv[:-1], str(moved / "proof/protocol")], env)

    def test_forged_code_closure_refuses_before_original_dispatch(self):
        launcher = self.launcher
        class Selector:
            MARKER = "TEST_RAW_MARKER"
            PROFILE = "test-profile"
            CODE = ("a.py",)
            @staticmethod
            def _signed_selection():
                return None, b"signed", [{"path": "a.py", "bytes": 4,
                                          "sha256": "a" * 64, "mode": "100644"}]
            @staticmethod
            def _epoch(_raw):
                return "test-epoch"
        rows = {"a.py": {"path": "a.py", "bytes": 4,
                         "sha256": "b" * 64, "mode": "0644"}}
        with patch.dict(os.environ, {"TEST_RAW_MARKER": "test-epoch",
                                     "COMPACT_VECTOR_QUALIFICATION_PROFILE": "test-profile"}):
            with self.assertRaisesRegex(ValueError, "signed Code role"):
                launcher.signed_code_rows(Selector, rows)
        # The first owner and child share this order: signature/physical Code
        # comparison must complete before either original __main__ executes.
        tree = ast.parse(LAUNCHER.read_bytes())
        main = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name == "main")
        source = ast.get_source_segment(LAUNCHER.read_text(), main)
        self.assertLess(source.index("signed_code_rows(selector, rows)"),
                        source.index("execute_original(domain, manifest"))
        absent = str(Path(self.selector.POLICY).with_name("absent-selection-authority.json"))
        self.assertFalse((ROOT / absent).exists())
        with patch.object(self.selector, "POLICY", absent):
            with self.assertRaisesRegex(ValueError, "distinct signed PR841 RAW"):
                self.selector._signed_selection()


if __name__ == "__main__":
    unittest.main()
