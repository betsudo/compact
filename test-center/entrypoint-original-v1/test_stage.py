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

"""Inert staging controls only: no generated module, SDK or proof is executed."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import stage


class StageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="compact-entrypoint-stage-control-", dir="/private/tmp")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def spec(self):
        contracts = {}
        for role in stage.ROLES:
            bundle = self.root / role
            (bundle / "contract").mkdir(parents=True)
            (bundle / "zkir/nested").mkdir(parents=True)
            for suffix in ("js", "d.ts", "js.map"):
                (bundle / f"contract/index.{suffix}").write_bytes(b"INERT NOT EXECUTABLE " + suffix.encode())
            (bundle / "zkir/nested/opaque").write_bytes(b"\x00\xff\x80\r\n")
            fixture = stage.HERE / "upstream/test-center/composable/EntryPoint" / (role + ".compact")
            contracts[role] = {"bundle": str(bundle), "registeredSources": [
                {"path": "./test-center/composable/EntryPoint/" + role + ".compact", "file": str(fixture)}]}
        spec = {"schema": "compact-original-entrypoint-bundles/v1",
                "sourceProfile": stage.PROFILES[1], "contracts": contracts}
        path = self.root / "inputs.json"
        path.write_text(json.dumps(spec))
        return path, spec

    def test_exact_snapshot_and_current_original_fixtures(self):
        manifest, pins = stage.snapshot()
        self.assertEqual(len(pins), 20)
        workspace = stage.HERE.parents[1]
        for name in ("Callee", "Caller"):
            rel = f"test-center/composable/EntryPoint/{name}.compact"
            self.assertEqual((workspace / rel).read_bytes(), (stage.HERE / "upstream" / rel).read_bytes())
        rel = "test-center/ts/composable/entry-point.ts"
        self.assertEqual((workspace / rel).read_bytes(), (stage.HERE / "upstream" / rel).read_bytes())
        self.assertEqual(manifest["originalOrder"], ["Callee", "Caller"])

    def test_stages_binary_layout_and_unchanged_assertion_fragment(self):
        inputs, _ = self.spec()
        output = self.root / "staged"
        receipt = stage.stage(inputs, output)
        self.assertEqual(receipt["status"], "STAGED_NOT_EXECUTED")
        for role in stage.ROLES:
            base = output / f"compiler/javascript-code/test1/{role}"
            self.assertEqual((base / "zkir/nested/opaque").read_bytes(), b"\x00\xff\x80\r\n")
            self.assertTrue((base / f"src/test-center/composable/EntryPoint/{role}.compact").is_file())
        wrapper = (output / "compiler/javascript-tests.ts").read_bytes()
        original = (stage.HERE / "upstream/test-center/ts/composable/entry-point.ts").read_bytes()
        start = wrapper.index(b"    // This file is part of Compact.")
        extracted = b"\n".join(line[4:] for line in wrapper[start:].splitlines()[:-2]) + b"\n"
        self.assertEqual(extracted, original)
        self.assertLess(wrapper.index(b"import * as _$1calleeCode"), wrapper.index(b"import * as _$1callerCode"))
        template = "test-center/fixtures/verifier-keys/template.verifier"
        self.assertEqual(hashlib.sha256((output / template).read_bytes()).hexdigest(),
                         hashlib.sha256((stage.HERE / "upstream" / template).read_bytes()).hexdigest())
        self.assertEqual((output / "test-center/run-test").stat().st_mode & 0o777, 0o755)
        self.assertFalse((output / "test-center/test.ts").exists())

    def test_unknown_profile_refuses_before_output(self):
        inputs, spec = self.spec()
        spec["sourceProfile"] = "implicit-runtime-default"
        inputs.write_text(json.dumps(spec))
        output = self.root / "staged"
        with self.assertRaisesRegex(ValueError, "recognized source profile"):
            stage.stage(inputs, output)
        self.assertFalse(output.exists())

    def test_snapshot_body_drift_refuses(self):
        copied = self.root / "snapshot"
        shutil.copytree(stage.HERE, copied)
        with (copied / "upstream/test-center/ccc-util.ts").open("ab") as f:
            f.write(b"\n")
        with patch.object(stage, "HERE", copied):
            with self.assertRaisesRegex(ValueError, "snapshot drift"):
                stage.snapshot()

    def test_snapshot_table_drift_refuses(self):
        copied = self.root / "snapshot"
        shutil.copytree(stage.HERE, copied)
        with (copied / "source-provenance.json").open("ab") as f:
            f.write(b"\n")
        with patch.object(stage, "HERE", copied):
            with self.assertRaisesRegex(ValueError, "snapshot table drift"):
                stage.snapshot()

    def test_missing_source_map_and_existing_output_refuse(self):
        inputs, spec = self.spec()
        original_spec = json.loads(inputs.read_text())
        spec["contracts"]["Caller"]["registeredSources"] = []
        inputs.write_text(json.dumps(spec))
        output = self.root / "staged"
        with self.assertRaisesRegex(ValueError, "actual registered source map"):
            stage.stage(inputs, output)
        self.assertFalse(output.exists())
        spec["contracts"]["Caller"]["registeredSources"] = spec["contracts"]["Callee"]["registeredSources"]
        inputs.write_text(json.dumps(spec))
        with self.assertRaisesRegex(ValueError, "registered original fixture missing"):
            stage.stage(inputs, output)
        self.assertFalse(output.exists())
        inputs.write_text(json.dumps(original_spec))
        output.mkdir()
        with self.assertRaises(FileExistsError):
            stage.stage(inputs, output)
        self.assertEqual(list(output.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
