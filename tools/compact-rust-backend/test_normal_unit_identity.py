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
"""Data-only shared admission controls; no Cargo, compiler, proof or VM."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import normal_unit_identity as normal


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class NormalUnitIdentityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.target = self.root / "target"
        self.capture = self.root / "cargo.jsonl"
        self.expected = []
        self.events = []
        for name, folder, features in (
                ("current-fixture", "fixture", ["ledger-transaction"]),
                ("midnight-compact-runtime", "sdk", ["experimental-functional", "ledger-transaction"])):
            manifest = self.root / folder / "Cargo.toml"
            source = self.root / folder / "src/lib.rs"
            put(manifest, f'[package]\nname="{name}"\nversion="0.2.0"\n')
            put(source, "whole source: " + name)
            digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
            self.expected.append({"source": str(source), "source_sha256": digest(source),
                                  "manifest": str(manifest), "manifest_sha256": digest(manifest),
                                  "package": name, "version": "0.2.0", "features": features})
            artifact = self.target / "proof-checks/deps" / ("lib" + name.replace("-", "_") + ".rlib")
            put(artifact, "ordinary mock artifact: " + name)
            self.events.append({"reason": "compiler-artifact", "package_id": f"path+{manifest.parent.as_uri()}#{name}@0.2.0",
                                "manifest_path": str(manifest), "target": {"src_path": str(source),
                                "kind": ["lib"], "crate_types": ["lib"], "name": name.replace("-", "_")},
                                "profile": {"opt_level": "0", "debuginfo": 0, "debug_assertions": True,
                                            "overflow_checks": True, "test": False},
                                "features": features, "fresh": False, "filenames": [str(artifact)]})
        self.events.append({"reason": "build-finished", "success": True})

    def admit(self, events=None, expected=None):
        selected = self.events if events is None else events
        put(self.capture, "\n".join(json.dumps(value) for value in selected) + "\n")
        return normal.bind_selected_normal_units(
            self.capture, self.expected if expected is None else expected, self.target)

    def test_exact_two_roles_and_repeated_identical_sdk_expectation_pass(self):
        units = self.admit(expected=[*self.expected, self.expected[1]])
        self.assertEqual(set(units), {value["source"] for value in self.expected})
        self.assertEqual(units[self.expected[1]["source"]]["features"],
                         ["experimental-functional", "ledger-transaction"])
        self.assertTrue(all(value["artifact_hashes"] for value in units.values()))

    def test_fresh_true_is_recorded_and_unrelated_units_are_not_a_fullgraph_claim(self):
        events = copy.deepcopy(self.events)
        events[0]["fresh"] = True
        events.insert(0, {"reason": "compiler-artifact", "manifest_path": "/unrelated/Cargo.toml",
                          "target": {"src_path": "/unrelated/src/lib.rs"}})
        self.assertIs(self.admit(events)[self.expected[0]["source"]]["fresh"], True)

    def test_each_nominal_identity_and_typed_freshness_field_refuses(self):
        fields = (("manifest_path", str(self.root / "other/Cargo.toml")),
                  ("package_id", "registry+unrelated"), ("target.name", "other"),
                  ("target.crate_types", ["rlib"]), ("target.kind", ["test"]),
                  ("target.src_path", str(self.root / "historical.rs")),
                  ("target.src_path", None), ("manifest_path", []),
                  ("fresh", "true"), ("fresh", 0), ("fresh", None))
        for index in (0, 1):
            for field, value in fields:
                events = copy.deepcopy(self.events)
                keys = field.split("."); target = events[index]
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = value
                with self.subTest(unit=index, field=field, value=value), self.assertRaises(normal.NormalUnitIdentityError):
                    self.admit(events)

    def test_exact_profile_and_field_types_refuse_for_both_units(self):
        for index in (0, 1):
            for field, value in (("opt_level", "3"), ("opt_level", 0), ("opt_level", None),
                    ("debug_assertions", False), ("overflow_checks", False),
                    ("debuginfo", 2), ("debuginfo", False), ("test", True), ("unknown", True)):
                events = copy.deepcopy(self.events); events[index]["profile"][field] = value
                with self.subTest(unit=index, field=field, value=value), self.assertRaises(normal.NormalUnitIdentityError):
                    self.admit(events)

    def test_feature_sets_are_exact_not_minimum_membership(self):
        for index in (0, 1):
            for value in ([], "ledger-transaction", ["ledger-transaction", "ledger-transaction"],
                          [*self.expected[index]["features"], "unmodeled"], ["experimental-functional"]):
                events = copy.deepcopy(self.events); events[index]["features"] = value
                with self.subTest(unit=index, features=value), self.assertRaises(normal.NormalUnitIdentityError):
                    self.admit(events)
        events = copy.deepcopy(self.events); events[1]["features"] = ["ledger-transaction"]
        with self.assertRaises(normal.NormalUnitIdentityError):
            self.admit(events)

    def test_terminal_row_requires_one_exact_true(self):
        cases = [self.events[:-1], [*self.events, self.events[-1]]]
        for value in (False, 1, "true", None):
            events = copy.deepcopy(self.events); events[-1]["success"] = value; cases.append(events)
        for index, events in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(normal.NormalUnitIdentityError):
                self.admit(events)

    def test_missing_duplicate_and_unexpected_owned_sources_refuse(self):
        for events in (self.events[1:], [self.events[0], *self.events]):
            with self.assertRaises(normal.NormalUnitIdentityError):
                self.admit(events)
        events = copy.deepcopy(self.events)
        extra = copy.deepcopy(events[0]); extra["target"]["src_path"] = str(self.root / "historical.rs")
        events.insert(0, extra)
        with self.assertRaises(normal.NormalUnitIdentityError):
            self.admit(events)

    def test_artifacts_must_be_nonempty_ordinary_absolute_and_inside_target(self):
        outside = self.root / "outside.rlib"; put(outside, "outside")
        empty = self.target / "proof-checks/empty.rlib"; put(empty, "")
        linked = self.target / "proof-checks/linked.rlib"; linked.symlink_to(outside)
        for value in ([], [str(outside)], [str(empty)], [str(linked)],
                      [str(self.root / "missing.rlib")], ["relative.rlib"]):
            events = copy.deepcopy(self.events); events[0]["filenames"] = value
            with self.subTest(filenames=value), self.assertRaises(normal.NormalUnitIdentityError):
                self.admit(events)

    def test_canonical_and_physical_artifact_owners_cannot_alias(self):
        artifact = Path(self.events[0]["filenames"][0])
        alias = str(artifact.parent / ".." / artifact.parent.name / artifact.name)
        hardlink = artifact.with_name("other.rlib"); hardlink.hardlink_to(artifact)
        cases = []
        for destination in (str(artifact), alias, str(hardlink)):
            events = copy.deepcopy(self.events); events[1]["filenames"] = [destination]; cases.append(events)
        for duplicate in (str(artifact), alias, str(hardlink)):
            events = copy.deepcopy(self.events); events[0]["filenames"].append(duplicate); cases.append(events)
        for index, events in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(normal.NormalUnitIdentityError):
                self.admit(events)

    def test_whole_admitted_source_and_manifest_drift_refuses(self):
        for row in self.expected:
            for field in ("source", "manifest"):
                path = Path(row[field]); original = path.read_bytes(); path.write_bytes(b"changed")
                with self.subTest(source=row["source"], field=field), self.assertRaises(normal.NormalUnitIdentityError):
                    self.admit()
                path.write_bytes(original)

    def test_conflicting_shared_sdk_expectations_refuse(self):
        other = copy.deepcopy(self.expected[1]); other["features"] = ["ledger-transaction"]
        with self.assertRaises(normal.NormalUnitIdentityError):
            self.admit(expected=[*self.expected, other])

    def test_malformed_stream_rows_and_empty_capture_refuse(self):
        for text in ("", "not JSON\n", "[]\n", "null\n"):
            put(self.capture, text)
            with self.subTest(text=text), self.assertRaises(normal.NormalUnitIdentityError):
                normal.bind_selected_normal_units(self.capture, self.expected, self.target)


if __name__ == "__main__":
    unittest.main()
