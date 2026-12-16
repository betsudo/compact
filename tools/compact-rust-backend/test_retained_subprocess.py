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

"""Real-child checks of the exact direct-fold command adapter and helper."""
import ast
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from retained_subprocess import run_retained

HERE = Path(__file__).resolve().parent


class RetainedSubprocessTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.commands = []
        self.env = dict(os.environ, RETAINED_CASE="present")
        tree = ast.parse((HERE / "check_direct_fold.py").read_text())
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        self.adapter = next(n for n in main.body if isinstance(n, ast.FunctionDef) and n.name == "run")

    def run_adapter(self, label, body, *, success=True, stdin=None, timeout=None):
        helper = run_retained if timeout is None else lambda *a, **k: run_retained(*a, timeout=timeout, **k)
        scope = dict(run_retained=helper, ROOT=self.root, output=self.root,
                     environment=self.env, report={"commands": self.commands})
        exec(compile(ast.Module(body=[self.adapter], type_ignores=[]), "exact-afterimage-adapter", "exec"), scope)
        return scope["run"](label, [sys.executable, "-u", "-c", body], success=success, stdin=stdin)

    def test_success_preserves_text_stdin_cwd_env_and_premise_bindings(self):
        result = self.run_adapter("success", "import os,sys,json;print(json.dumps([os.getcwd(),os.environ['RETAINED_CASE'],sys.stdin.read()]));print('err',file=sys.stderr)", stdin="input")
        self.assertIsInstance(result, subprocess.CompletedProcess)
        self.assertEqual(json.loads(result.stdout), [str(self.root), "present", "input"])
        self.assertEqual(result.stderr, "err\n")
        self.assertEqual((self.root / "success.stdout").read_text(), result.stdout)
        self.assertEqual(self.commands[0]["exit_code"], 0)
        self.assertEqual(inspect.signature(run_retained).parameters["timeout"].default, 300)
        for name in ("check_direct_fold.py", "check_direct_fold_proof.py"):
            self.assertIn('retained_subprocess.py', (HERE / name).read_text())

    def test_expected_nonzero_refusal_returns_completed_process(self):
        result = self.run_adapter("refused", "import sys;print('refused out');print('ENOENT expected refusal',file=sys.stderr);sys.exit(7)", success=False)
        self.assertEqual(result.returncode, 7)
        self.assertIn("ENOENT expected refusal", result.stderr)
        self.assertEqual((self.root / "refused.stderr").read_text(), result.stderr)
        self.assertEqual(self.commands[0]["exit_code"], 7)
        self.assertFalse((self.root / "refused.timeout.json").exists())

    def test_real_timeout_retains_partial_bytes_and_reaps_direct_child(self):
        began = time.monotonic()
        body = "import os,time;os.write(1,('pid:%d\\n'%os.getpid()).encode()+b'partial-out\\xff\\n');os.write(2,b'partial-err\\n');time.sleep(30)"
        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            self.run_adapter("timeout", body, success=False, timeout=.3)
        error = caught.exception
        self.assertEqual(error.timeout, .3)
        self.assertLess(time.monotonic() - began, 3)
        self.assertIn(b"partial-out\xff\n", error.stdout)
        self.assertEqual(error.stderr, b"partial-err\n")
        self.assertEqual((self.root / "timeout.stdout").read_bytes(), error.stdout)
        self.assertEqual((self.root / "timeout.stderr").read_bytes(), error.stderr)
        row = json.loads((self.root / "timeout.timeout.json").read_text())
        self.assertEqual(row, self.commands[0])
        self.assertTrue(row["timed_out"])
        self.assertEqual(row["error_type"], "subprocess.TimeoutExpired")
        self.assertIsNone(row["exit_code"])
        self.assertEqual(len(self.commands), 1)
        pid = int(error.stdout.splitlines()[0].split(b":")[1])
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_unexpected_failure_raises_only_after_evidence(self):
        with self.assertRaisesRegex(RuntimeError, "unexpected failed; retained stdout/stderr"):
            self.run_adapter("unexpected", "import sys;print('before failure');print('reason',file=sys.stderr);sys.exit(7)")
        self.assertEqual((self.root / "unexpected.stdout").read_bytes(), b"before failure\n")
        self.assertEqual((self.root / "unexpected.stderr").read_bytes(), b"reason\n")
        self.assertEqual(self.commands[0]["exit_code"], 7)


if __name__ == "__main__":
    unittest.main()
