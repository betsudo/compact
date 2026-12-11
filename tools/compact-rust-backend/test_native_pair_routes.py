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

"""Current-pair selection/Code custody controls; no compiler/proof execution."""
import hashlib
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest import mock
from target_checks import native_pair_checks as pairs

ROOT = Path(__file__).resolve().parents[2]


class NativePairRouteTests(unittest.TestCase):
    def test_two_declared_pairs_keep_historical_sources_distinct(self):
        for family in pairs.PAIRS:
            with self.subTest(family=family):
                row = pairs.registration(family)
                self.assertNotEqual(row.source, row.compile_source)
                self.assertNotEqual(row.source_sha256, row.compile_source_sha256)

    def test_witness_compiled_body_is_exact_current_formatted_body(self):
        descriptor = json.loads((ROOT / "tools/compact-rust-backend/tests/witness-vector-action-current-typed-native-artifacts.json").read_bytes())
        self.assertEqual(descriptor["compiledLibrary"]["path"], "tests-rust-backend/witness-vector-action/lib.rs")
        self.assertEqual(hashlib.sha256((ROOT / descriptor["compiledLibrary"]["path"]).read_bytes()).hexdigest(),
                         descriptor["compiledLibrary"]["sha256"])

    def test_callarg_current_package_does_not_replace_historical_ir_owner(self):
        old = (ROOT / "tools/compact-rust-backend/tests/call-arg-declared-type-schema20-ir.json").read_bytes()
        current = (ROOT / "tools/compact-rust-backend/tests/current-typed-scenarios/call-arg/compact-rust-ir.json").read_bytes()
        self.assertNotEqual(json.loads(old), json.loads(current))
        descriptor = json.loads((ROOT / "tools/compact-rust-backend/tests/call-arg-current-typed-native-artifacts.json").read_bytes())
        self.assertEqual(hashlib.sha256(current).hexdigest(), descriptor["artifacts"]["contract/compact-rust-ir.json"])
        self.assertEqual(hashlib.sha256((ROOT / descriptor["compiledLibrary"]["path"]).read_bytes()).hexdigest(), descriptor["compiledLibrary"]["sha256"])

    def test_altered_raw_ir_or_rust_refuses_before_formatter(self):
        archive = ROOT / "tools/compact-rust-backend/tests/current-emission-payload.tar.gz"
        for family, ordinal in (("call-arg", 3), ("witness-vector-action", 72),
                                ("inline-type-scope", 55), ("ternary-cond", 64)):
            selected = pairs.registration(family)
            descriptor = json.loads((ROOT / ("tools/compact-rust-backend/tests/" + family + "-current-typed-native-artifacts.json")).read_bytes())
            with tarfile.open(archive, "r:gz") as retained:
                core = {name: retained.extractfile("tools/compact-rust-backend/tests/current-emission-capture/outputs/fixture-%02d/" % ordinal + name).read()
                        for name in descriptor["artifacts"]}
            for changed in ("contract/compact-rust-ir.json", "contract/lib.rs"):
                with self.subTest(family=family, changed=changed), tempfile.TemporaryDirectory() as temporary:
                    output = Path(temporary) / "generated";output.mkdir()
                    for name, body in core.items():
                        path = output / name;path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(body + (b"foreign\n" if name == changed else b""))
                    run = mock.Mock()
                    with self.assertRaisesRegex(ValueError, "current native pair artifact differs"):
                        pairs.check_artifacts(output, family, selected, run=run)
                    run.assert_not_called()


    def test_inline_schema_and_ternary_artifacts_keep_historical_data_separate(self):
        for family, historical in (("inline-type-scope", "inline-type-scope-schema12-ir.json"),
                                   ("ternary-cond", "ternary-cond-oracle-schema20-ir.json")):
            with self.subTest(family=family):
                directory = ROOT / "tools/compact-rust-backend/tests"
                old = json.loads((directory / historical).read_bytes())
                current = (directory / "current-typed-scenarios" / family / "compact-rust-ir.json").read_bytes()
                descriptor = json.loads((directory / (family + "-current-typed-native-artifacts.json")).read_bytes())
                self.assertNotEqual(old, json.loads(current))
                self.assertEqual(hashlib.sha256(current).hexdigest(), descriptor["artifacts"]["contract/compact-rust-ir.json"])
                self.assertEqual(hashlib.sha256((ROOT / descriptor["compiledLibrary"]["path"]).read_bytes()).hexdigest(), descriptor["compiledLibrary"]["sha256"])
                self.assertEqual(json.loads(current)["schema_version"], 20)
                if family == "inline-type-scope":
                    self.assertEqual(old["schema_version"], 12)


if __name__ == "__main__":
    unittest.main()
