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

"""Source-roster controls; no compiler, models, keys or proof execution."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import check_constructor_vector_operands as owner


class ConstructorSourceRosterTests(unittest.TestCase):
    def inputs(self):
        return (json.loads((owner.FIXTURES / "sources.json").read_text()),
                json.loads((owner.FIXTURES / "cases.json").read_text()))

    def isolated(self, directory):
        root = Path(directory)
        fixtures = root / owner.FIXTURES.relative_to(owner.ROOT)
        shutil.copytree(owner.FIXTURES / "sources", fixtures / "sources")
        return root, fixtures

    def test_actual_successor_pins_and_preserved_original(self):
        definitions, cases = self.inputs()
        owner.validate_source_roster(definitions, cases)
        self.assertEqual(len(definitions), 14)
        self.assertEqual(len(cases), 24)
        for spec in definitions:
            self.assertEqual(owner.digest(owner.ROOT / spec["path"]), spec["sha256"])
        nested = next(s for s in definitions if s["role"] == "nested_capture")
        self.assertNotEqual(nested["sha256"], nested["characterized_original_sha256"])
        self.assertEqual(owner.digest(owner.FIXTURES / "sources/nested_capture.compact"),
                         nested["characterized_original_sha256"])

    def test_undeclared_sibling_refuses(self):
        definitions, cases = self.inputs()
        with tempfile.TemporaryDirectory() as directory:
            root, fixtures = self.isolated(directory)
            (fixtures / "sources/unregistered.compact").write_text("export circuit x(): [] {}")
            with self.assertRaisesRegex(ValueError, "uncovered or missing source"):
                owner.validate_source_roster(definitions, cases, fixtures, root)

    def test_semantic_mutations_apply_once_to_each_successor(self):
        definitions, _ = self.inputs()
        sources = {s["role"]: (owner.ROOT / s["path"]).read_text() for s in definitions}
        self.assertEqual(len(owner.SOURCE_MUTATIONS), 4)
        for role, old, new in owner.SOURCE_MUTATIONS:
            with self.subTest(role=role):
                self.assertEqual(sources[role].count(old), 1)
                self.assertNotEqual(sources[role].replace(old, new), sources[role])

    def test_missing_successor_refuses(self):
        definitions, cases = self.inputs()
        with tempfile.TemporaryDirectory() as directory:
            root, fixtures = self.isolated(directory)
            (fixtures / "sources/nested_capture.ledger9.compact").unlink()
            with self.assertRaisesRegex(ValueError, "uncovered or missing source"):
                owner.validate_source_roster(definitions, cases, fixtures, root)

    def test_original_cannot_be_substituted_for_successor(self):
        definitions, cases = self.inputs()
        definitions = copy.deepcopy(definitions)
        nested = next(s for s in definitions if s["role"] == "nested_capture")
        nested["path"] = nested["path"].replace(".ledger9.compact", ".compact")
        nested["sha256"] = nested["characterized_original_sha256"]
        with self.assertRaisesRegex(ValueError, "declared constructor source path differs"):
            owner.validate_source_roster(definitions, cases)

    def test_retained_original_body_change_refuses(self):
        definitions, cases = self.inputs()
        with tempfile.TemporaryDirectory() as directory:
            root, fixtures = self.isolated(directory)
            (fixtures / "sources/nested_capture.compact").write_text("changed")
            with self.assertRaisesRegex(ValueError, "retained nested constructor original differs"):
                owner.validate_source_roster(definitions, cases, fixtures, root)


if __name__ == "__main__":
    unittest.main()
