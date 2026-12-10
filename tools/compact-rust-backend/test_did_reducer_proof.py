# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Data-only current fixture guards; no compiler, build, prover or chain is run."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import did_reducer_proof as reducer
import current_fixture_test_support as data


class CurrentFixtureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.fixture = "tests-rust-backend/did-digest-read-reducer"
        self.source = "examples/rust_backend/did_digest_read_reducer/contract.compact"
        self.package = "compact-rust-did-digest-read-reducer-fixture"
        self.target = self.root / "target"
        expected = data.fixture_data(self.root, self.fixture, self.source, self.package)
        mock = patch.dict(reducer.CURRENT_FIXTURES, {self.fixture: expected})
        mock.start()
        self.addCleanup(mock.stop)

    def binding(self):
        return reducer.current_fixture_binding(self.root, self.fixture, self.source, self.package)

    def test_current_old_source_sdk_and_actual_normal_roles_bind(self):
        binding = self.binding()
        self.assertNotEqual(binding["source_hashes"][binding["current_source"]],
                            binding["source_hashes"][binding["historical_source"]])
        events = data.cargo_events(self.target, [binding])
        path = self.root / "cargo.jsonl"
        data.put(path, "\n".join(json.dumps(row) for row in events) + "\n")
        units = reducer.compiled_fixture_binding(path, [binding], self.target)
        self.assertEqual(set(units), {binding["current_source"], binding["SDK_source"]})
        self.assertTrue(all(unit["artifact_hashes"] for unit in units.values()))
        output = self.root / "generated"
        data.put(output / "contract/compact-rust-ir.json", "full IR")
        data.put(output / "compiler/rust-compatibility.json", {"compatibility": {"runtime_abi": 50}})
        self.assertEqual(set(reducer.current_output_binding(self.root, output, binding)),
                         {str(output / "contract/compact-rust-ir.json"), str(output / "compiler/rust-compatibility.json")})

    def test_multiple_selected_families_share_one_exact_sdk_unit(self):
        fixture = "tests-rust-backend/did-point-guard-reducer"
        source = "tools/compact-rust-backend/tests/point-composition/point_guard.compact"
        package = "compact-rust-did-point-guard-reducer-fixture"
        expected = data.fixture_data(self.root, fixture, source, package)
        with patch.dict(reducer.CURRENT_FIXTURES, {fixture: expected}):
            bindings = [self.binding(), reducer.current_fixture_binding(self.root, fixture, source, package)]
            path = self.root / "cargo.jsonl"
            data.put_cargo_events(path, self.target, bindings)
            units = reducer.compiled_fixture_binding(path, bindings, self.target)
            self.assertEqual(len(units), 3)
            self.assertEqual(set(units), {binding["current_source"] for binding in bindings} | {bindings[0]["SDK_source"]})

    def test_wrong_current_historical_source_or_selected_manifest_refuses(self):
        for relative in (self.fixture + "/current_generated.rs", self.fixture + "/lib.rs", self.source):
            path = self.root / relative
            original = path.read_bytes()
            with self.subTest(path=relative):
                path.write_bytes(b"changed")
                with self.assertRaises(reducer.common.GateError):
                    self.binding()
                path.write_bytes(original)
        path = self.root / self.fixture / "Cargo.toml"
        original = path.read_text()
        path.write_text(original.replace('path="current_generated.rs"', 'path="lib.rs"'))
        with self.assertRaisesRegex(reducer.common.GateError, "Cargo library"):
            self.binding()

    def test_unreviewed_fixture_wrong_source_or_package_refuses(self):
        for fixture, source, package in (("unknown", self.source, self.package),
                (self.fixture, "other.compact", self.package), (self.fixture, self.source, "other")):
            with self.subTest(fixture=fixture, source=source, package=package), self.assertRaises(reducer.common.GateError):
                reducer.current_fixture_binding(self.root, fixture, source, package)

    def test_proof_dependency_feature_and_sdk_divergence_refuse(self):
        path = self.root / "tools/compact-rust-proof-smoke/Cargo.toml"
        original = path.read_text()
        for changed in (original.replace('features=["ledger-transaction"]', 'features=[]'),
                        original.replace('path="../../runtime-rs"', 'path="../../other-sdk"'),
                        original.replace('path="../../' + self.fixture + '"', 'path="../../other-fixture"')):
            with self.subTest(changed=changed), self.assertRaises(reducer.common.GateError):
                path.write_text(changed)
                self.binding()
        path.write_text(original)

    def test_normal_missing_duplicate_historical_profile_feature_package_and_artifact_refuse(self):
        binding = self.binding()
        baseline = data.cargo_events(self.target, [binding])
        cases = []
        cases.append(baseline[1:])
        cases.append([baseline[0], *baseline])
        for field, value in (("target.src_path", binding["historical_source"]),
                             ("target.kind", ["bin"]), ("target.crate_types", ["rlib"]),
                             ("target.name", "different"), ("profile.test", True),
                             ("profile.debug_assertions", False), ("features", []),
                             ("package_id", "registry+unrelated"), ("manifest_path", "/other/Cargo.toml"),
                             ("filenames", []), ("fresh", "true")):
            events = copy.deepcopy(baseline)
            keys = field.split(".")
            target = events[0]
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = value
            cases.append(events)
        cases.append([*baseline[:-1], {"reason": "build-finished", "success": False}])
        path = self.root / "cargo.jsonl"
        for index, events in enumerate(cases):
            data.put(path, "\n".join(json.dumps(row) for row in events) + "\n")
            with self.subTest(case=index), self.assertRaises(reducer.common.GateError):
                reducer.compiled_fixture_binding(path, [binding], self.target)
        Path(baseline[0]["filenames"][0]).write_bytes(b"")
        data.put(path, "\n".join(json.dumps(row) for row in baseline) + "\n")
        with self.assertRaises(reducer.common.GateError):
            reducer.compiled_fixture_binding(path, [binding], self.target)

    def test_current_ir_and_sdk_metadata_are_not_historical_aliases(self):
        binding = self.binding()
        output = self.root / "generated"
        ir = output / "contract/compact-rust-ir.json"
        metadata = output / "compiler/rust-compatibility.json"
        data.put(ir, "historical IR")
        data.put(metadata, {"compatibility": {"runtime_abi": 50}})
        with self.assertRaisesRegex(reducer.common.GateError, "whole IR"):
            reducer.current_output_binding(self.root, output, binding)
        data.put(ir, "full IR")
        data.put(metadata, {"compatibility": {"runtime_abi": 49}})
        with self.assertRaisesRegex(reducer.common.GateError, "compatibility"):
            reducer.current_output_binding(self.root, output, binding)

    def test_post_binding_source_and_artifact_drift_are_detectable(self):
        binding = self.binding()
        path = self.root / "cargo.jsonl"
        data.put_cargo_events(path, self.target, [binding])
        units = reducer.compiled_fixture_binding(path, [binding], self.target)
        artifacts = {name: digest for unit in units.values() for name, digest in unit["artifact_hashes"].items()}
        Path(next(iter(artifacts))).write_bytes(b"changed")
        with self.assertRaises(reducer.common.GateError):
            reducer.did.unchanged(artifacts)
        Path(binding["historical_source"]).write_bytes(b"changed historical preimage")
        with self.assertRaises(reducer.common.GateError):
            reducer.compiled_fixture_binding(path, [binding], self.target)


    def test_selected_workspace_normal_units_require_opt_level_zero(self):
        binding = self.binding()
        baseline = data.cargo_events(self.target, [binding])
        path = self.root / "cargo.jsonl"
        for index in (0, 1):
            for level in ("3", 0, None):
                events = copy.deepcopy(baseline)
                events[index]["profile"]["opt_level"] = level
                data.put(path, "\n".join(json.dumps(row) for row in events) + "\n")
                with self.subTest(unit=index, opt_level=level), self.assertRaises(reducer.common.GateError):
                    reducer.compiled_fixture_binding(path, [binding], self.target)

    def test_selected_units_cannot_share_artifact_paths_aliases_or_hardlinks(self):
        binding = self.binding()
        baseline = data.cargo_events(self.target, [binding])
        artifact = Path(baseline[0]["filenames"][0])
        alias = str(artifact.parent / ".." / artifact.parent.name / artifact.name)
        hardlink = artifact.with_name("hardlinked-other-unit.rlib")
        hardlink.hardlink_to(artifact)
        cases = []
        shared = copy.deepcopy(baseline)
        shared[1]["filenames"] = [str(artifact)]
        cases.append(shared)
        within_unit = copy.deepcopy(baseline)
        within_unit[0]["filenames"] = [str(artifact), alias]
        cases.append(within_unit)
        across_units = copy.deepcopy(baseline)
        across_units[1]["filenames"] = [alias]
        cases.append(across_units)
        across_hardlinks = copy.deepcopy(baseline)
        across_hardlinks[1]["filenames"] = [str(hardlink)]
        cases.append(across_hardlinks)
        within_hardlinks = copy.deepcopy(baseline)
        within_hardlinks[0]["filenames"] = [str(artifact), str(hardlink)]
        cases.append(within_hardlinks)
        path = self.root / "cargo.jsonl"
        for index, events in enumerate(cases):
            data.put(path, "\n".join(json.dumps(row) for row in events) + "\n")
            with self.subTest(case=index), self.assertRaisesRegex(reducer.common.GateError, "normal artifact is shared"):
                reducer.compiled_fixture_binding(path, [binding], self.target)

    def test_build_completion_requires_one_exact_boolean_true(self):
        binding = self.binding()
        baseline = data.cargo_events(self.target, [binding])
        path = self.root / "cargo.jsonl"
        for success in (1, False, "true", None):
            events = copy.deepcopy(baseline)
            events[-1]["success"] = success
            data.put(path, "\n".join(json.dumps(row) for row in events) + "\n")
            with self.subTest(success=success), self.assertRaises(reducer.common.GateError):
                reducer.compiled_fixture_binding(path, [binding], self.target)
        data.put(path, "\n".join(json.dumps(row) for row in [*baseline, baseline[-1]]) + "\n")
        with self.assertRaises(reducer.common.GateError):
            reducer.compiled_fixture_binding(path, [binding], self.target)


if __name__ == "__main__":
    unittest.main()
