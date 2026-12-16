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
"""Command lifecycle/budget controls; no model, SDK or proof qualification."""
import ast
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import check_constructor_equality_models as models
import check_passport_current_profile as process_owner


class ModelCommandBudgetTests(unittest.TestCase):
    def test_invalid_budget_refuses_before_spawn(self):
        for value in (True, False, 0, -1, 900.1, float("nan"), float("inf"),
                      -float("inf"), "900", [], {}):
            with self.subTest(value=value), patch.object(process_owner.subprocess, "Popen") as spawn:
                with self.assertRaises(ValueError):
                    process_owner.bounded_command(["never-spawn"], dict(os.environ), timeout_seconds=value)
                spawn.assert_not_called()

    def test_explicit_budget_and_unchanged_dynamic_default(self):
        command = [sys.executable, "-u", "-c", "import time;print('started',flush=True);time.sleep(.2);print('finished')"]
        with patch.object(process_owner, "COMMAND_TIMEOUT_SECONDS", .05):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                process_owner.bounded_command(command, dict(os.environ))
            self.assertEqual(caught.exception.timeout, .05)
            result = process_owner.bounded_command(command, dict(os.environ), timeout_seconds=.6)
            self.assertEqual(result.returncode, 0)
            self.assertIn("finished", result.stdout)

    def test_completed_and_nonzero_commands_retain_exact_rows(self):
        for status in (0, 7):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary).resolve(); receipt = {"commands": [], "key_generation": False, "proof_execution": False}
                command = [sys.executable, "-u", "-c", "import sys;print('stdout');print('stderr',file=sys.stderr);raise SystemExit(" + str(status) + ")"]
                result, out, row = models._owned_model_command("build", command, dict(os.environ), output, receipt,
                                                              timeout=1, started=time.monotonic())
                self.assertEqual(result.returncode, status)
                self.assertEqual(json.loads((output / "receipt.json").read_bytes()), receipt)
                self.assertEqual(row["argv"], command); self.assertEqual(row["exit"], status)
                self.assertEqual(row["timeout_seconds"], 1); self.assertNotIn("timed_out", row)
                for stream in ("stdout", "stderr"):
                    body = Path(row[stream]).read_bytes()
                    self.assertEqual(hashlib.sha256(body).hexdigest(), row[stream + "_sha256"])
                    self.assertEqual(body, (stream + "\n").encode())

    @unittest.skipUnless(os.name == "posix", "owned POSIX process group")
    def test_timeout_saves_streams_and_receipt_and_stops_descendant_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary).resolve(); marker = output / "late-child-write"
            child = "import os,time;from pathlib import Path;print('child '+str(os.getpid()),flush=True);time.sleep(.7);Path(" + repr(str(marker)) + ").write_text('must not happen')"
            parent = "import os,subprocess,sys,time;print('parent '+str(os.getpid()),flush=True);subprocess.Popen([sys.executable,'-u','-c'," + repr(child) + "]);time.sleep(10)"
            command = [sys.executable, "-u", "-c", parent]; receipt = {"commands": [], "key_generation": False, "proof_execution": False}
            start = time.monotonic()
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                models._owned_model_command("build", command, dict(os.environ), output, receipt,
                                            timeout=.25, started=start)
            self.assertEqual(caught.exception.timeout, .25)
            self.assertLess(time.monotonic() - start, 3)
            recorded = json.loads((output / "receipt.json").read_bytes()); self.assertEqual(recorded, receipt)
            self.assertFalse(recorded["key_generation"]); self.assertFalse(recorded["proof_execution"])
            row = recorded["commands"][0]; self.assertTrue(row["timed_out"]); self.assertIsNone(row["exit"])
            self.assertEqual(row["timeout_seconds"], .25); self.assertEqual(row["argv"], command)
            text = (output / "build.stdout").read_text(); self.assertIn("parent ", text); self.assertIn("child ", text)
            for stream in ("stdout", "stderr"):
                self.assertEqual(hashlib.sha256(Path(row[stream]).read_bytes()).hexdigest(), row[stream + "_sha256"])
            leader = int(next(line.split()[1] for line in text.splitlines() if line.startswith("parent ")))
            with self.assertRaises(ChildProcessError): os.waitpid(leader, os.WNOHANG)
            time.sleep(.8); self.assertFalse(marker.exists(), "owned descendant wrote after timeout returned")

    @unittest.skipUnless(os.name == "posix", "escaped-session pipe control")
    def test_escaped_pipe_drain_is_bounded_without_claiming_unowned_kill(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary).resolve(); pidfile = output / "escaped.pid"
            child = "import os,time;from pathlib import Path;Path(" + repr(str(pidfile)) + ").write_text(str(os.getpid()));print('escaped ready',flush=True);time.sleep(10)"
            parent = "import subprocess,sys,time;subprocess.Popen([sys.executable,'-u','-c'," + repr(child) + "],start_new_session=True);time.sleep(10)"
            receipt = {"commands": []}; start = time.monotonic()
            try:
                with patch.object(process_owner, "TIMEOUT_DRAIN_SECONDS", .2):
                    with self.assertRaises(subprocess.TimeoutExpired):
                        models._owned_model_command("build", [sys.executable, "-u", "-c", parent], dict(os.environ), output, receipt,
                                                    timeout=.25, started=start)
                self.assertLess(time.monotonic() - start, 3)
                self.assertIn("escaped ready", (output / "build.stdout").read_text())
                self.assertTrue(json.loads((output / "receipt.json").read_bytes())["commands"][0]["timed_out"])
                pid = int(pidfile.read_text()); self.assertEqual(os.getpgid(pid), pid)
            finally:
                if pidfile.exists():
                    try: os.killpg(int(pidfile.read_text()), signal.SIGKILL)
                    except ProcessLookupError: pass

    def test_only_shared_equality_model_build_has_nine_hundred_seconds(self):
        tree = ast.parse(Path(models.__file__).read_text())
        main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
        run = next(node for node in main.body if isinstance(node, ast.FunctionDef) and node.name == "run")
        self.assertEqual(run.args.defaults[-1].value, 600)
        calls = [node for node in ast.walk(main) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "run"]
        build = [node for node in calls if node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "build"]
        self.assertEqual(len(build), 1)
        self.assertEqual(ast.literal_eval(build[0].args[1]), ["cargo", "build", "--profile", "proof-checks", "--locked", "--offline", "-p", "compact-rust-proof-smoke", "--features", "constructor-vector-models", "--message-format", "json"])
        self.assertEqual(models.MODEL_BUILD_TIMEOUT_SECONDS, 900)
        self.assertEqual(next(keyword.value.id for keyword in build[0].keywords if keyword.arg == "timeout"), "MODEL_BUILD_TIMEOUT_SECONDS")
        changed = [node for node in calls if any(keyword.arg == "timeout" and isinstance(keyword.value, ast.Name)
                                                  and keyword.value.id == "MODEL_BUILD_TIMEOUT_SECONDS" for keyword in node.keywords)]
        self.assertEqual(changed, build)
        source = Path(models.__file__).read_text()
        self.assertIn("observation_timeout = 600 if extended else 120", source)
        self.assertIn("CARGO_BUILD_JOBS=os.environ.get('CARGO_BUILD_JOBS','2')", source)
        self.assertEqual(process_owner.COMMAND_TIMEOUT_SECONDS, 600)
        self.assertEqual(process_owner.MAX_COMMAND_TIMEOUT_SECONDS, 900)


if __name__ == "__main__":
    unittest.main()
