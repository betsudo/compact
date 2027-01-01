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

"""Source-only retained Node entry and receipt refusal controls."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from check_vector_component_products import RetainedCapture, admit_capture_record


SOURCE = (
    "import {readFileSync} from 'node:fs';"
    "import {createHash} from 'node:crypto';"
    "const hash=p=>createHash('sha256').update(readFileSync(p)).digest('hex');"
    "console.log(JSON.stringify({capture:{path:process.argv[1],sha256:hash(process.argv[1])},"
    "url:import.meta.url,fixture:JSON.parse(readFileSync(new URL('./cases.json',import.meta.url)))}));\n"
)


class RetainedNodeCaptureTests(unittest.TestCase):
    def setUp(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node is required for retained ESM behavior")
        self.node = Path(node).resolve(strict=True)
        self.temporary = tempfile.TemporaryDirectory(prefix="pr841-node-capture-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.capture = self.root / "capture.mjs"
        self.capture.write_text(SOURCE)
        (self.root / "cases.json").write_text('{"original":true}\n')
        self.digest = hashlib.sha256(SOURCE.encode()).hexdigest()
        self.environment = {key: value for key, value in os.environ.items()
                            if key not in {"NODE_OPTIONS", "NODE_PATH"}}

    def held(self):
        return RetainedCapture(self.capture, len(SOURCE.encode()), self.digest)

    def run_capture(self, held, *, main=None, prepared=None):
        command, environment = prepared or held.node_command(self.node, self.environment)
        if main is not None:
            command[-1] = str(main)
        completed = subprocess.run(command, cwd=self.root, env=environment,
                                   capture_output=True, text=True, timeout=15)
        record = json.loads(completed.stdout) if completed.stdout.strip() else None
        return completed, record

    def test_original_url_argv_fixture_and_receipt(self):
        with self.held() as held:
            result, record = self.run_capture(held)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(record["url"], self.capture.as_uri())
            self.assertEqual(record["capture"]["path"], str(self.capture))
            self.assertEqual(record["fixture"], {"original": True})
            admit_capture_record(record, held)
            held.check()

    def test_mutated_live_source_executes_retained_body_but_refuses_receipt(self):
        with self.held() as held:
            prepared = held.node_command(self.node, self.environment)
            self.capture.write_text('throw Error("mutable checkout body executed")\n')
            result, record = self.run_capture(held, prepared=prepared)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(record["fixture"], {"original": True})
            with self.assertRaisesRegex(ValueError, "pinned original Code"):
                admit_capture_record(record, held)
            with self.assertRaisesRegex(ValueError, "path rebound"):
                held.check()

    def test_symlink_replacement_refuses_before_entry(self):
        with self.held() as held:
            prepared = held.node_command(self.node, self.environment)
            other = self.root / "other.mjs"
            other.write_text('throw Error("wrong module")\n')
            self.capture.unlink()
            self.capture.symlink_to(other)
            result, record = self.run_capture(held, prepared=prepared)
            self.assertNotEqual(result.returncode, 0)
            self.assertIsNone(record)
            with self.assertRaisesRegex(ValueError, "path rebound"):
                held.check()

    def test_wrong_main_url_refuses_before_entry(self):
        with self.held() as held:
            other = self.root / "other.mjs"
            other.write_text('throw Error("wrong module")\n')
            result, record = self.run_capture(held, main=other)
            self.assertNotEqual(result.returncode, 0)
            self.assertIsNone(record)

    def test_initial_symlink_and_wrong_pin_refuse(self):
        with self.assertRaisesRegex(ValueError, "SHA256 differs"):
            RetainedCapture(self.capture, len(SOURCE.encode()), "0" * 64)
        with self.assertRaisesRegex(ValueError, "exact ordinary capture"):
            RetainedCapture(self.capture, len(SOURCE.encode()) + 1, self.digest)
        other = self.root / "other.mjs"
        other.write_text(SOURCE)
        self.capture.unlink()
        self.capture.symlink_to(other)
        with self.assertRaises(OSError):
            self.held()

    def test_unexpected_node_options_and_result_refuse(self):
        with self.held() as held:
            for key in ("NODE_OPTIONS", "NODE_PATH"):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "ambient Node"):
                    held.node_command(self.node, dict(self.environment, **{key: "unexpected"}))
            for record in ({"capture": {"path": str(self.capture), "sha256": "0" * 64}},
                           {"capture": {"path": str(self.root / "other.mjs"), "sha256": self.digest}},
                           {"capture": {"path": str(self.capture), "sha256": self.digest, "extra": True}},
                           {}):
                with self.subTest(record=record), self.assertRaisesRegex(ValueError, "pinned original Code"):
                    admit_capture_record(record, held)

    def test_original_capture_file_pin(self):
        from check_vector_component_products import CAPTURE_SHA256, CAPTURE_SIZE, FIXTURES
        with RetainedCapture(FIXTURES / "capture.mjs", CAPTURE_SIZE, CAPTURE_SHA256) as held:
            self.assertEqual(len(held.source), CAPTURE_SIZE)
            held.check()

    def test_selected_node_has_synchronous_entry_hooks(self):
        result = subprocess.run([str(self.node), "--input-type=module", "-e",
                                 "import {registerHooks} from 'node:module';"
                                 "if(typeof registerHooks!=='function')process.exit(1)"],
                                cwd=self.root, env=self.environment,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
