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
"""Review real ZIP bodies and compact receipts without executing their contents."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import warnings
import zipfile

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("compact_review_artifacts", HERE / "review_artifacts.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class ReviewArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / "artifact.zip"
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("results/result.json", '{"passed": 7}\n')
            archive.writestr("diagnostic.txt", "unique-diagnostic-body")
        body = self.archive.read_bytes()
        self.context = dict(repository="betsudo/compact", source_commit="a" * 40,
            execution_commit="b" * 40, tree="c" * 40, run_id=11, run_attempt=1,
            job_id=12, artifact_id=13)
        self.metadata = dict(id=13, expired=False, name="review-inputs", size_in_bytes=len(body),
            digest="sha256:" + hashlib.sha256(body).hexdigest(),
            workflow_run=dict(id=11, head_sha="a" * 40))
        self.descriptor = review.descriptor(self.context, self.metadata)

    def indexed(self):
        return dict(self.descriptor, body_verified=True,
                    zip=review.inspect_zip(self.archive, self.descriptor["artifact"]))

    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", "-B", str(HERE / "review_artifacts.py"), *args],
                              capture_output=True, text=True, timeout=10)

    def test_descriptor_does_not_claim_archive_or_qualification(self):
        self.assertFalse(self.descriptor["body_verified"])
        self.assertIsNone(self.descriptor["zip"])
        self.assertEqual(self.descriptor["qualification"], "index-only")

    def test_complete_cli_describe_create_verify_and_exact_receipt(self):
        context, metadata = self.root / "context.json", self.root / "metadata.json"
        context.write_text(json.dumps(self.context))
        metadata.write_text(json.dumps(self.metadata))
        descriptor, index = self.root / "descriptor.json", self.root / "index.json"
        receipt = self.root / "receipt.json"
        raw = '{ "status": "SUCCESS", "scope": "functional-only" }\n'
        receipt.write_text(raw)
        a = self.cli("describe", "--context", str(context), "--metadata", str(metadata), "--output", str(descriptor))
        self.assertEqual(a.returncode, 0, a.stderr)
        b = self.cli("create", "--manifest", str(descriptor), "--archive", str(self.archive),
                     "--review-json", "owner=" + str(receipt), "--output", str(index))
        self.assertEqual(b.returncode, 0, b.stderr)
        value = review.load_manifest(index)
        self.assertEqual(value["review"][0]["content"], raw)
        self.assertEqual(value["zip"]["members"], 2)
        c = self.cli("verify", "--manifest", str(index), "--archive", str(self.archive))
        self.assertEqual(c.returncode, 0, c.stderr)
        other = self.root / "second.json"
        review.write_manifest(other, value)
        self.assertEqual(index.read_bytes(), other.read_bytes())

    def test_service_context_and_expiry_are_not_substituted(self):
        for key, value in [("id", 14), ("expired", True), ("digest", "unavailable")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                review.descriptor(self.context, dict(self.metadata, **{key: value}))
        for key, value in [("id", 999), ("head_sha", "d" * 40)]:
            changed = copy.deepcopy(self.metadata)
            changed["workflow_run"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                review.descriptor(self.context, changed)
        for key in ("artifact_id", "run_id"):
            context, metadata = copy.deepcopy(self.context), copy.deepcopy(self.metadata)
            context[key] = 1
            if key == "artifact_id":
                metadata["id"] = True
            else:
                metadata["workflow_run"]["id"] = True
            with self.subTest(boolean_service_id=key), self.assertRaises(ValueError):
                review.descriptor(context, metadata)

    def test_producer_can_embed_receipts_without_bulk_archive_and_create_preserves_them(self):
        context, metadata = self.root / "context.json", self.root / "metadata.json"
        context.write_text(json.dumps(self.context))
        metadata.write_text(json.dumps(self.metadata))
        receipt = self.root / "receipt.json"
        receipt.write_text('{"status":"SUCCESS","scope":"owner-only"}\n')
        descriptor, indexed = self.root / "descriptor.json", self.root / "indexed.json"
        result = self.cli("describe", "--context", str(context), "--metadata", str(metadata),
                          "--review-json", "owner=" + str(receipt), "--output", str(descriptor))
        self.assertEqual(result.returncode, 0, result.stderr)
        prior = review.load_manifest(descriptor)
        self.assertFalse(prior["body_verified"])
        self.assertEqual(prior["review"][0]["content"], receipt.read_text())
        result = self.cli("create", "--manifest", str(descriptor), "--archive", str(self.archive),
                          "--output", str(indexed))
        self.assertEqual(result.returncode, 0, result.stderr)
        after = review.load_manifest(indexed)
        self.assertTrue(after["body_verified"])
        self.assertEqual(after["review"], prior["review"])

    def test_invalid_id_digest_or_scope_refuses(self):
        for section, key, value in [("context", "run_id", True), ("context", "tree", "short"),
                                     ("artifact", "bytes", -1), ("artifact", "sha256", "F" * 64)]:
            changed = copy.deepcopy(self.descriptor)
            changed[section][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                review.validate_manifest(changed)
        with self.assertRaises(ValueError):
            review.validate_manifest(dict(self.descriptor, qualification="PROOF_PASSED"))
        with self.assertRaises(ValueError):
            review.validate_manifest(dict(self.descriptor, body_verified=True))

    def test_duplicate_and_nonfinite_json_refuse(self):
        for raw in [b'{"id":1,"id":2}', b'{"x":NaN}', b'{"x":Infinity}']:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                review.parse_json(raw)

    def test_zip_whole_size_and_sha_must_match(self):
        for key, value in [("bytes", 1), ("sha256", "0" * 64)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                review.inspect_zip(self.archive, dict(self.descriptor["artifact"], **{key: value}))

    def test_crc_failure_refuses_even_with_matching_whole_digest(self):
        raw = bytearray(self.archive.read_bytes())
        position = raw.index(b"unique-diagnostic-body")
        raw[position] ^= 1
        self.archive.write_bytes(raw)
        artifact = dict(self.descriptor["artifact"], sha256=hashlib.sha256(raw).hexdigest())
        with self.assertRaises(zipfile.BadZipFile):
            review.inspect_zip(self.archive, artifact)

    def test_zip_traversal_duplicate_symlink_and_expansion_refuse(self):
        for names in [["../outside"], ["/outside"], ["a\\b"], ["a", "a"]]:
            with self.subTest(names=names):
                with warnings.catch_warnings(), zipfile.ZipFile(self.archive, "w") as archive:
                    warnings.simplefilter("ignore")
                    for name in names:
                        archive.writestr(name, "data")
                with self.assertRaises(ValueError):
                    review.inspect_zip(self.archive)
        link = zipfile.ZipInfo("link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr(link, "elsewhere")
        with self.assertRaises(ValueError):
            review.inspect_zip(self.archive)
        self.setUpSmallZip()
        with mock.patch.object(review, "MAX_EXPANDED", 1), self.assertRaises(ValueError):
            review.inspect_zip(self.archive)
        with mock.patch.object(review, "MAX_MEMBERS", 0), self.assertRaises(ValueError):
            review.inspect_zip(self.archive)

    def setUpSmallZip(self):
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("small", "body")

    def test_manifest_review_body_tamper_and_receipt_caps_refuse(self):
        p = self.root / "receipt.json"
        p.write_text('{"passed":true}')
        indexed = review.add_receipts(self.indexed(), [("owner", p)])
        indexed["review"][0]["content"] = '{"passed":false}'
        with self.assertRaises(ValueError):
            review.validate_manifest(indexed)
        with self.assertRaises(ValueError):
            review.add_receipts(self.indexed(), [("owner", p), ("owner", p)])
        p.write_text(json.dumps("x" * review.MAX_RECEIPT))
        with self.assertRaises(ValueError):
            review.add_receipts(self.indexed(), [("owner", p)])

    def test_existing_output_and_input_alias_are_preserved(self):
        output = self.root / "output.json"
        output.write_text("do not replace")
        with self.assertRaises(FileExistsError):
            review.write_manifest(output, self.descriptor)
        self.assertEqual(output.read_text(), "do not replace")
        alias = self.root / "alias"
        alias.symlink_to(output)
        with self.assertRaises(ValueError):
            review.read_regular(alias, 100)

    def test_inspection_deadline_and_finite_cli_budget(self):
        with self.assertRaises(ValueError):
            review.inspect_zip(self.archive, deadline=time.monotonic() - 1)
        descriptor = self.root / "descriptor.json"
        review.write_manifest(descriptor, self.descriptor)
        for budget in ["nan", "inf", "0", "-1"]:
            with self.subTest(budget=budget):
                result = self.cli("create", "--manifest", str(descriptor), "--archive", str(self.archive),
                                  "--output", str(self.root / "missing.json"), "--seconds", budget)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "missing.json").exists())

    def test_verify_rejects_fabricated_index_and_descriptor_only(self):
        p = self.root / "manifest.json"
        review.write_manifest(p, self.descriptor)
        result = self.cli("verify", "--manifest", str(p), "--archive", str(self.archive))
        self.assertNotEqual(result.returncode, 0)
        indexed = self.indexed()
        indexed["zip"]["entries"][0]["crc32"] ^= 1
        p.unlink()
        review.write_manifest(p, indexed)
        result = self.cli("verify", "--manifest", str(p), "--archive", str(self.archive))
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
