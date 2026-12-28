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
"""Whole SDK predicate controls; these fixtures do not grant recipe/API admission."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import current_readable_raw as raw
import current_vector_family_sources as family


_SEALED_RUNTIME_PATHS = {
    "runtime-rs/src/recording.rs", "runtime-rs/src/transaction.rs",
}
_RUNTIME_INVERSE = (Path(__file__).resolve().parents[2] / '.github/scripts/test-fixtures/'
    'native-vector-legacy/pre-pr839-runtime-source-inverse-v1.json')
_RUNTIME_INVERSE_SHA256 = '0e91776563f6b97953eed240e60907c35b36e58dd3a8f552a2439e58b1918099'


def historical_runtime_body(relative):
    fixture = _RUNTIME_INVERSE.read_bytes()
    if raw._sha(fixture) != _RUNTIME_INVERSE_SHA256:
        raise ValueError('sealed runtime test inverse differs')
    value = json.loads(fixture)
    if (value['schema'] != 'test-only-pre-pr839-runtime-source-inverse/v1'
            or value['baseCommit'] != 'ecf003dfd61493fc5f13950a0b5c96f2dab6569d'
            or set(value['sources']) != _SEALED_RUNTIME_PATHS):
        raise ValueError('runtime test inverse owner differs')
    projection = value['sources'][relative]
    body = (family.ROOT / relative).read_bytes()
    if len(body) != projection['currentBytes'] or raw._sha(body) != projection['currentSHA256']:
        raise ValueError('live runtime test source differs before inverse')
    text = body.decode()
    for edit in projection['predecessorReconstruction']:
        if not edit['current'] or text.count(edit['current']) != 1:
            raise ValueError('unique runtime test predecessor edit required')
        text = text.replace(edit['current'], edit['previous'], 1)
    previous = text.encode()
    if len(previous) != projection['previousBytes'] or raw._sha(previous) != projection['previousSHA256']:
        raise ValueError('whole runtime test predecessor differs')
    return previous


class FamilySdkReadableControls(unittest.TestCase):
    def setUp(self):
        self.addCleanup(patch.stopall)
        patch.dict(os.environ).start()
        os.environ.pop(raw.MARKER, None)
        os.environ.pop("COMPACT_VECTOR_FAMILY_SOURCE_EPOCH", None)
        patch.object(raw, "_FIRST", raw._UNSET).start()
        patch.object(family, "_RAW_COMPANION", None).start()
        self.live_physical = raw._physical_file
        def sealed_physical(relative):
            relative = Path(relative).as_posix()
            if relative not in _SEALED_RUNTIME_PATHS:
                return self.live_physical(relative)
            body = historical_runtime_body(relative)
            return body, {"path": relative, "bytes": len(body), "sha256": raw._sha(body), "mode": "100644"}
        patch.object(raw, "_physical_file", side_effect=sealed_physical).start()
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.output = Path(self.directory.name).resolve()
        self.sequence = 0

    def activate(self):
        raw.activate(True, os.environ)
        data = raw._table()
        return data["familySDK"]

    def source(self, entry):
        return family.ROOT / entry["original"]["path"]

    def generate(self, entry, *, current, version):
        """Copy retained SDK members into a disposable root, never tracked goldens."""
        self.sequence += 1
        target = self.output / str(self.sequence)
        target.mkdir()
        group = family._group(self.source(entry))
        for row in group["currentSdkFiles"] + group["currentRootBoundFiles"]:
            relative = row["relative"]
            body = family._checked(row["pin"]).read_bytes()
            if version is not None:
                body = family._metadata_expected_body(relative, body, version)
            if current and relative == "contract/lib.rs":
                body = (family.ROOT / entry["currentRaw"]["path"]).read_bytes()
            if current and relative == "compiler/rust-compatibility.json":
                body = (family.ROOT / self.companion["sharedMetadata"]["current"]["path"]).read_bytes()
            if relative == "contract/Cargo.toml":
                text = body.decode()
                old = tomllib.loads(text)["dependencies"]["midnight-compact-runtime"]["path"]
                before, after = json.dumps(old), json.dumps(str(family.ROOT / "runtime-rs"))
                self.assertEqual(text.count(before), 1)
                body = text.replace(before, after, 1).encode()
            if current and relative == "contract/Cargo.toml":
                text = body.decode()
                cohort = self.companion["cargoPatch"]
                self.assertEqual(tomllib.loads(text)["patch"], cohort["historical"])
                revisions = {(old["rev"], cohort["current"]["crates-io"][name]["rev"])
                             for name, old in cohort["historical"]["crates-io"].items()}
                for before, after in revisions:
                    text = text.replace(json.dumps(before), json.dumps(after))
                body = text.encode()
                self.assertEqual(tomllib.loads(text)["patch"], cohort["current"])
            if relative == "contract/index.js.map":
                value = json.loads(body)
                value["sourceRoot"] = str(family.ROOT) + "/"
                body = json.dumps(value).encode()
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
        return target

    def first(self):
        self.companion = self.activate()
        return next(row for row in self.companion["entries"]
                    if row["id"] == "stateful_product_vector_widening/aliases")

    def test_complete_56_authority_and_snapshot_inputs(self):
        self.companion = self.activate()
        rows = self.companion["entries"]
        original = family._rows()
        self.assertEqual(len(rows), 56)
        self.assertEqual({row["id"] for row in rows},
                         {g["family"] + "/" + g["name"] for g in original["goldens"]})
        self.assertEqual(self.companion["baseTableSHA256"], family.TABLE_SHA256)
        inputs = set(raw.inputs())
        self.assertIn(raw.TABLE, inputs)
        for row in rows:
            self.assertIn(family.ROOT / row["currentRaw"]["path"], inputs)
        for pin in self.companion["sharedMetadata"]["runtimePins"]:
            self.assertIn(family.ROOT / pin["path"], inputs)
        metadata = json.loads((family.ROOT / self.companion["sharedMetadata"]["current"]["path"]).read_bytes())
        self.assertEqual(metadata["source_sha256"],
                         {p["path"]: p["sha256"] for p in self.companion["sharedMetadata"]["runtimePins"]})

    def test_live_compiler_epoch_refuses_sealed_raw_authority(self):
        with patch.object(raw, "_physical_file", self.live_physical):
            with self.assertRaisesRegex(ValueError, "physical current RAW pin identity differs"):
                raw.activate(True, os.environ)

    def test_all_56_current_whole_sdk_predicates(self):
        self.companion = self.activate()
        for entry in self.companion["entries"]:
            with self.subTest(source=entry["id"]):
                target = self.generate(entry, current=True, version="0.31.227")
                family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_current_cargo_keeps_complete_cohort_and_nonpatch_fields(self):
        entry = self.first()
        for mutation in ("historical-revision", "wrong-git", "missing-patch", "extra-patch",
                         "package-name", "runtime-root"):
            with self.subTest(mutation=mutation):
                target = self.generate(entry, current=True, version="0.31.227")
                path = target / "contract/Cargo.toml"
                body = path.read_text()
                cohort = self.companion["cargoPatch"]
                before = cohort["current"]["crates-io"]["midnight-base-crypto"]
                if mutation == "historical-revision":
                    body = body.replace(before["rev"], cohort["historical"]["crates-io"]["midnight-base-crypto"]["rev"])
                elif mutation == "wrong-git":
                    body = body.replace(before["git"], "https://example.invalid/ledger", 1)
                elif mutation == "missing-patch":
                    body = "\n".join(line for line in body.splitlines() if not line.startswith("midnight-base-crypto =")) + "\n"
                elif mutation == "extra-patch":
                    body += '\nunexpected-package = { version = "1.0.0" }\n'
                elif mutation == "package-name":
                    body = body.replace('name = "', 'name = "changed-', 1)
                else:
                    body = body.replace(str(family.ROOT / "runtime-rs"), "/wrong/runtime-rs")
                path.write_text(body)
                with self.assertRaisesRegex(ValueError, "complete manifest structure changed"):
                    family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_cargo_patch_selector_keeps_default_and_authenticates_original(self):
        with patch.object(raw, "_table", side_effect=AssertionError("default read new authority")), patch.object(raw, "_FIRST", raw._UNSET):
            captured = {"unchanged": "historical"}
            self.assertIs(raw.expected_cargo_patch(captured), captured)
        self.first()
        with self.assertRaisesRegex(ValueError, "original complete captured Cargo patch"):
            raw.expected_cargo_patch({"crates-io": {}})

    def test_historical_default_never_imports_companion(self):
        table = family._rows()
        row = table["entries"][0]
        entry = dict(original=row["original"])
        target = self.generate(entry, current=False, version=None)
        with patch.dict(sys.modules, {"current_readable_raw": None}):
            family._validate_sdk(self.source(entry), target)
        self.assertIsNone(family._RAW_COMPANION)

    def test_current_bytes_do_not_satisfy_historical_default(self):
        entry = self.first()
        target = self.generate(entry, current=True, version="0.31.227")
        os.environ.pop(raw.MARKER)
        with patch.object(family, "_RAW_COMPANION", None):
            with self.assertRaisesRegex(ValueError, "complete captured SDK member differs"):
                family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_old_whole_library_refuses_in_current_mode(self):
        entry = self.first()
        target = self.generate(entry, current=True, version="0.31.227")
        old = entry["originalMemberPins"]["contract/lib.rs"]
        (target / "contract/lib.rs").write_bytes(family._checked(old).read_bytes())
        with self.assertRaisesRegex(ValueError, "contract/lib.rs"):
            family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_old_metadata_version_projection_is_insufficient(self):
        entry = self.first()
        target = self.generate(entry, current=True, version="0.31.227")
        old = entry["originalMemberPins"]["compiler/rust-compatibility.json"]
        projected = family._metadata_expected_body("compiler/rust-compatibility.json",
                                                  family._checked(old).read_bytes(), "0.31.227")
        (target / "compiler/rust-compatibility.json").write_bytes(projected)
        with self.assertRaisesRegex(ValueError, "compiler/rust-compatibility.json"):
            family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_fixed_non_library_member_still_refuses(self):
        entry = self.first()
        target = self.generate(entry, current=True, version="0.31.227")
        path = target / "contract/compact-rust-ir.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "contract/compact-rust-ir.json"):
            family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_extra_contract_member_still_refuses(self):
        entry = self.first()
        target = self.generate(entry, current=True, version="0.31.227")
        (target / "contract/unexpected.txt").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "complete captured SDK contract namespace"):
            family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_alias_library_still_refuses(self):
        entry = self.first()
        target = self.generate(entry, current=True, version="0.31.227")
        path = target / "contract/lib.rs"
        body = path.read_bytes()
        path.unlink()
        ordinary = self.output / "aliased-library.rs"
        ordinary.write_bytes(body)
        path.symlink_to(ordinary)
        with self.assertRaisesRegex(ValueError, "contract/lib.rs"):
            family._validate_sdk(self.source(entry), target, compiler_version="0.31.227")

    def test_selected_marker_cannot_disappear_before_final_snapshot(self):
        self.first()
        self.assertIsNotNone(family._readable_raw_authority())
        os.environ.pop(raw.MARKER)
        with self.assertRaisesRegex(ValueError, "marker changed"):
            family._readable_raw_authority()

    def test_api_owner_requires_explicit_flag_before_recipe_or_output(self):
        for name in ("check_stateful_product_vector_widening.py",
                     "check_direct_stateful_vector_literal_returns.py"):
            output = self.output / name
            env = dict(os.environ, **{raw.MARKER: "untrusted-inherited-marker"})
            result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name(name)),
                                     "--compiler-receipt", str(self.output / "missing-receipt"),
                                     "--ts-runtime", str(self.output / "missing-runtime"),
                                     "--output", str(output)], env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"explicit --current-readable-raw required", result.stderr)
            self.assertFalse(output.exists())

    def test_new_mode_still_refuses_wrong_recipe_head(self):
        self.activate()
        receipt = self.output / "invalid-recipe.json"
        receipt.write_text(json.dumps(dict(format="compact-original-existing-compiler-recipe/v1",
                                          status="passed", head="wrong", tree="wrong")))
        with self.assertRaisesRegex(ValueError, "exact clean owner HEAD/tree"):
            family.api_binding(receipt, head="1" * 40, tree="2" * 40)


if __name__ == "__main__":
    unittest.main()
