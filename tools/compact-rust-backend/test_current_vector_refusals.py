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
"""Current14 role boundaries. Synthetic review fixtures never admit real Data."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from contextlib import contextmanager
from unittest import mock

import current_vector_refusals as refusal

REPO = refusal.ROOT
PRODUCTION_TABLE_SHA256 = refusal.TABLE_SHA256


def digest(body):
    return hashlib.sha256(body).hexdigest()


class CurrentRefusalBridgeTests(unittest.TestCase):
    @contextmanager
    def archived_source_epoch(self):
        # These exact fourteen diagnostics were captured against the sealed
        # pre-#839 compiler Source69. Simulate only that historical aggregate
        # for unit shape checks; a separate test requires live refusal.
        recipe = json.loads((refusal.ROOT / '.github/scheme-ci/current.json').read_bytes())
        rows = []
        for pin in recipe['source69']:
            body = (refusal.ROOT / pin['path']).read_bytes()
            self.assertEqual((len(body), digest(body)), (pin['bytes'], pin['sha256']))
            rows.append(dict(path=pin['path'], bytes=len(body), sha256=digest(body)))
        canonical = json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(digest(canonical), 'c3d02e2607d21e09ff60582b5f731f95314ea876f52e99909c5c18100e64ba0b')
        sha = refusal._sha
        with mock.patch.object(refusal, '_sha', side_effect=lambda body:
                               refusal.CURRENT_SOURCE69 if body == canonical else sha(body)):
            yield

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        base = json.loads((REPO / refusal.BASE_TABLE).read_bytes())
        recipe = json.loads((REPO / ".github/scheme-ci/current.json").read_bytes())
        names = {refusal.BASE_TABLE, refusal.TABLE, refusal.DATA, refusal.REVIEW,
                 ".github/scheme-ci/current.json", "tools/compact-rust-backend/src/bin/compactc.rs"}
        names.update(row["path"] for row in recipe["source69"])
        names.update(row[key] for row in base["rows"] for key in ("original", "current"))
        for row in base["rows"]:
            if "historicalLicense" in row:
                names.update(row["historicalLicense"][key]
                             for key in ("rawPath", "manifestPath", "helperPath"))
        names.add("tools/compact-rust-backend/tests/stateful_product_vector_widening/frontend-refusals.json")
        for name in names:
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / name, destination)
        self.patch = mock.patch.object(refusal, "ROOT", self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.pin_patch = mock.patch.object(refusal, "TABLE_SHA256", refusal.TABLE_SHA256)
        self.pin_patch.start()
        self.addCleanup(self.pin_patch.stop)
        # Closed temporary fixture tests the admission gate independently of
        # the separately reviewed real production Data.
        pending = self.read(refusal.REVIEW)
        pending.update(status="PENDING_INDEPENDENT_DATA_REVIEW", actual14DiagnosticsVerified=False,
                       independentEvidenceSHA256=None)
        self.repin(review=pending, state="UNBOUND")

    def read(self, path):
        return json.loads((self.root / path).read_bytes())

    def write(self, path, value):
        (self.root / path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")

    def pin(self, path):
        body = (self.root / path).read_bytes()
        return dict(path=path, bytes=len(body), sha256=digest(body))

    def repin(self, data=None, review=None, state=None, bridge_edit=None):
        """Test-only temporary role closure; no product pin or authority mutation."""
        bridge = self.read(refusal.TABLE)
        if data is not None:
            self.write(refusal.DATA, data)
        if review is None:
            review = self.read(refusal.REVIEW)
        review["producerDataSHA256"] = self.pin(refusal.DATA)["sha256"]
        self.write(refusal.REVIEW, review)
        bridge["captureData"] = self.pin(refusal.DATA)
        bridge["independentDataReview"] = self.pin(refusal.REVIEW)
        bridge["qualification"]["captureDataSHA256"] = bridge["captureData"]["sha256"]
        bridge["qualification"]["independentReviewSHA256"] = bridge["independentDataReview"]["sha256"]
        if state is not None:
            bridge["state"] = bridge["qualification"]["status"] = state
        if bridge_edit is not None:
            bridge_edit(bridge)
        self.write(refusal.TABLE, bridge)
        refusal.TABLE_SHA256 = self.pin(refusal.TABLE)["sha256"]

    def synthetic_accepted_review(self):
        review = self.read(refusal.REVIEW)
        review.update(status="ACCEPT_FRESH14_TYPED_DATA_ONLY", actual14DiagnosticsVerified=True,
                      independentEvidenceSHA256="f" * 64, qualified=False)
        self.repin(review=review, state="BOUND")

    def test_immutable_v2_rows_remain_exact_under_current_unbound_view(self):
        body = (self.root / refusal.BASE_TABLE).read_bytes()
        self.assertEqual((len(body), digest(body)), (41303, refusal.BASE_TABLE_SHA256))
        base = json.loads(body)
        current = refusal._table()
        self.assertEqual(current["rows"], base["rows"])
        self.assertEqual(base["qualification"]["source69SHA256"],
                         "352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc")
        self.assertEqual(current["qualification"]["source69SHA256"], refusal.CURRENT_SOURCE69)
        self.assertEqual(current["qualification"]["status"], "UNBOUND")

    def test_capture_transport_works_while_all_whole_owner_entries_refuse(self):
        for row in self.read(refusal.BASE_TABLE)["rows"]:
            self.assertEqual(refusal.source(self.root / row["original"]), self.root / row["current"])
            with self.assertRaisesRegex(ValueError, "UNBOUND"):
                refusal.expected(self.root / row["original"])
        with self.assertRaisesRegex(ValueError, "UNBOUND"):
            refusal.inputs()

    def test_wrapper_or_data_tamper_without_repin_refuses(self):
        for path in (refusal.TABLE, refusal.DATA, refusal.REVIEW, refusal.BASE_TABLE):
            original = (self.root / path).read_bytes()
            (self.root / path).write_bytes(original + b" ")
            with self.subTest(path=path), self.assertRaises(ValueError):
                refusal._table()
            (self.root / path).write_bytes(original)

    def test_bridge_cannot_retag_or_relocate_historical_base(self):
        for field, value in (("path", refusal.DATA), ("bytes", 41302), ("sha256", "f" * 64)):
            self.repin(bridge_edit=lambda b: b["baseTable"].__setitem__(field, value))
            with self.subTest(field=field), self.assertRaises(ValueError):
                refusal._table()
            self.write(refusal.TABLE, json.loads((REPO / refusal.TABLE).read_bytes()))

    def test_all14_data_ids_order_and_exact_diagnostic_laws_are_required(self):
        original = self.read(refusal.DATA)
        mutants = []
        value = copy.deepcopy(original); value["observations"].pop(); mutants.append(value)
        value = copy.deepcopy(original); value["observations"].append(value["observations"][0]); mutants.append(value)
        value = copy.deepcopy(original); value["observations"].reverse(); mutants.append(value)
        for field, changed in (("stderrSHA256", "f" * 64), ("stdoutSHA256", "f" * 64),
                               ("sourceSHA256", "f" * 64), ("exit", 0),
                               ("originalPurposePassed", False), ("outputDestinationAbsent", False),
                               ("profileFlags", ["--skip-zk"])):
            value = copy.deepcopy(original); value["observations"][0][field] = changed; mutants.append(value)
        for value in mutants:
            self.repin(data=value)
            with self.subTest(value=value["observations"][0]), self.assertRaises(ValueError):
                refusal._table()

    def test_mixed_epoch_or_incomplete_observation_guards_refuse(self):
        original = self.read(refusal.DATA)
        for field, changed in (("source69SHA256", "352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc"),
                               ("publicCLISHA256", "f" * 64), ("qualified", True),
                               ("sourceInstallCacheUnchanged", False),
                               ("allClientsReapedAndContainerStopped", False),
                               ("architecture", {"CLI": "native-linux-x86_64", "Scheme": "native-linux-x86_64"})):
            value = copy.deepcopy(original); value[field] = changed; self.repin(data=value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                refusal._table()

    def test_bound_flag_alone_cannot_replace_fresh_independent_review(self):
        self.repin(state="BOUND")
        with self.assertRaisesRegex(ValueError, "review UNBOUND"):
            refusal.inputs()
        self.synthetic_accepted_review()
        for field, value in (("status", "PENDING_INDEPENDENT_DATA_REVIEW"),
                             ("actual14DiagnosticsVerified", False), ("qualified", True),
                             ("independentEvidenceSHA256", "not-a-sha")):
            review = self.read(refusal.REVIEW); review[field] = value
            self.repin(review=review, state="BOUND")
            with self.subTest(field=field), self.assertRaises(ValueError):
                refusal.inputs()
            self.synthetic_accepted_review()

    def test_synthetic_review_fixture_exercises_complete_input_dependency_closure(self):
        self.synthetic_accepted_review()
        data = refusal._table()
        with self.archived_source_epoch():
            for row in data["rows"]:
                self.assertEqual(refusal.expected(self.root / row["original"]), row["typedDiagnostic"])
            paths = set(refusal.inputs())
        self.assertTrue({self.root / p for p in (refusal.TABLE, refusal.BASE_TABLE, refusal.DATA,
                                                refusal.REVIEW)} <= paths)
        for row in data["rows"]:
            self.assertTrue({self.root / row["original"], self.root / row["current"]} <= paths)
            if "historicalLicense" in row:
                self.assertIn(self.root / row["historicalLicense"]["rawPath"], paths)
        self.assertTrue({self.root / row["path"] for row in self.read(".github/scheme-ci/current.json")["source69"]} <= paths)

    def test_source_inverse_and_physical_role_aliases_refuse(self):
        row = self.read(refusal.BASE_TABLE)["rows"][0]
        target = self.root / row["current"]
        target.write_bytes(target.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "source identity"):
            refusal.source(self.root / row["original"])
        shutil.copyfile(REPO / row["current"], target)
        data = self.root / refusal.DATA; original = data.read_bytes(); other = data.with_suffix(".saved")
        other.write_bytes(original); data.unlink(); data.symlink_to(other.name)
        with self.assertRaisesRegex(ValueError, "physical refusal"):
            refusal._table()

    def test_public_role_summaries_are_small_and_have_no_local_evidence_paths(self):
        folder = REPO / Path(refusal.TABLE).parent
        for name in ("refusals-current-v3.data.json", "refusals-current-v3.review.json",
                     "formatter-current-v1.data.json", "formatter-current-v1.review.json"):
            body = (folder / name).read_bytes()
            self.assertLess(len(body), 32 * 1024)
            for token in (b"/Users/", b"/work/", b"local-evidence"):
                self.assertNotIn(token, body)

    def test_actual_reviewed_current_data_is_bound_without_retagging_base(self):
        with mock.patch.object(refusal, "ROOT", REPO), \
                mock.patch.object(refusal, "TABLE_SHA256", PRODUCTION_TABLE_SHA256):
            current = refusal._table()
            self.assertEqual(current["qualification"]["status"], "BOUND")
            with self.assertRaisesRegex(ValueError, 'fresh diagnostic frontend source context differs'):
                refusal.inputs()
            with self.archived_source_epoch():
                for row in current["rows"]:
                    self.assertEqual(refusal.expected(REPO / row["original"]), row["typedDiagnostic"])
                self.assertTrue({REPO / path for path in (refusal.TABLE, refusal.BASE_TABLE,
                                                         refusal.DATA, refusal.REVIEW)} <= set(refusal.inputs()))


if __name__ == "__main__":
    unittest.main()
