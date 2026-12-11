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

"""Fixed existing pair selection and historical/current artifact separation."""
import hashlib
import json
import tarfile
import tempfile
from unittest import mock
from target_checks import recording_checks
from pathlib import Path
import unittest
import source_consumer_gate as gate

ROOT = Path(__file__).resolve().parents[2]


class CurrentScenarioPairTests(unittest.TestCase):
    def test_existing_two_pairs_are_selected_and_originals_stay_distinct(self):
        for original in ("test-center/test-contracts/coracle.compact",
                         "examples/rust_backend/field_observation_oracle.compact"):
            with self.subTest(original=original):
                current = original.replace(".compact", ".ledger9.compact")
                row = gate.paired_current_registration(ROOT, original, current)
                self.assertEqual(row.source, ROOT / original)
                self.assertEqual(row.compile_source, ROOT / current)
                self.assertNotEqual(row.source_sha256, row.compile_source_sha256)

    def test_original_or_unrelated_companion_cannot_be_substituted(self):
        original = "test-center/test-contracts/coracle.compact"
        for bad in (original, "examples/rust_backend/field_observation_oracle.ledger9.compact"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "explicit paired current input required"):
                gate.paired_current_registration(ROOT, original, bad)

    def test_descriptor_ir_epochs_are_separate_and_exact(self):
        directory = ROOT / "tools/compact-rust-backend/tests"
        for name, family in (("field-observation", "field-observation"),
                             ("coracle-guess", "coracle"), ("coracle-start", "coracle"),
                             ("coracle-concede", "coracle"), ("coracle-withdraw", "coracle")):
            with self.subTest(name=name):
                old = json.loads((directory / (name + "-ledger9-artifacts.json")).read_bytes())
                new = json.loads((directory / (name + "-current-typed-ledger9-artifacts.json")).read_bytes())
                expected = hashlib.sha256((directory / "current-typed-scenarios" / family / "compact-rust-ir.json").read_bytes()).hexdigest()
                self.assertEqual(new["contract/compact-rust-ir.json"], expected)
                self.assertNotEqual(old["contract/compact-rust-ir.json"], expected)
                self.assertEqual({k:v for k,v in old.items() if k != "contract/compact-rust-ir.json"},
                                 {k:v for k,v in new.items() if k != "contract/compact-rust-ir.json"})


    def test_effectful_uses_only_its_explicit_existing_pair(self):
        original = ROOT / "examples/rust_backend/effectful_return_oracle.compact"
        row = recording_checks._effectful_current_registration(original)
        self.assertEqual(row.source, original)
        self.assertEqual(row.compile_source, ROOT / "examples/rust_backend/effectful_return_oracle.ledger9.compact")
        with self.assertRaisesRegex(ValueError, "exact historical effectful-return owner required"):
            recording_checks._effectful_current_registration(row.compile_source)

    def test_effectful_current_ir_and_raw_core_keep_separate_authority(self):
        directory = ROOT / "tools/compact-rust-backend/tests"
        descriptor = json.loads((directory / "effectful-return-current-typed-ledger9-artifacts.json").read_bytes())
        current = (directory / "current-typed-scenarios/effectful-return/compact-rust-ir.json").read_bytes()
        original = (directory / "effectful-return-schema20-ir.json").read_bytes()
        self.assertEqual(hashlib.sha256(current).hexdigest(), descriptor["artifacts"]["contract/compact-rust-ir.json"])
        self.assertNotEqual(json.loads(current), json.loads(original))
        self.assertEqual(descriptor["formattedRustSHA256"], hashlib.sha256(
            (ROOT / "tests-rust-backend/effectful-return-oracle/lib.rs").read_bytes()).hexdigest())
        self.assertNotIn("keys/choose.verifier", descriptor["artifacts"])

    def test_effectful_wrong_raw_ir_rust_or_program_refuses_before_formatter(self):
        original = ROOT / "examples/rust_backend/effectful_return_oracle.compact"
        registration = recording_checks._effectful_current_registration(original)
        archive = ROOT / "tools/compact-rust-backend/tests/current-emission-payload.tar.gz"
        with tarfile.open(archive, "r:gz") as retained:
            core = {name: retained.extractfile(
                "tools/compact-rust-backend/tests/current-emission-capture/outputs/fixture-52/" + name).read()
                for name in ("contract/compact-rust-ir.json", "contract/lib.rs", "zkir/choose.zkir")}
        for changed in core:
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / "generated";output.mkdir()
                for name, body in core.items():
                    path = output / name;path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(body + (b"foreign\n" if name == changed else b""))
                run = mock.Mock()
                with self.assertRaisesRegex(ValueError, "effectful current artifact differs"):
                    recording_checks._check_effectful_current_artifacts(output, registration, run=run)
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
