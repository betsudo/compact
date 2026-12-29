#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Static refusal and route inventory for the unarmed PR841 workflow draft."""

import hashlib
import gzip
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/build-compiler.yml"
# Fixture body comes from merged ecf003dfd61493fc5f13950a0b5c96f2dab6569d.
OLD_SHA = "6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d"


def step(workflow, job, name):
    body = workflow.split("  " + job + ":\n", 1)[1]
    body = re.split(r"(?m)^  [a-z][a-z0-9-]*:\n", body, maxsplit=1)[0]
    body = body.split("      - name: " + name + "\n", 1)[1]
    return re.split(r"(?m)^      - name: ", body, maxsplit=1)[0]


class WorkflowDraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text()

    def test_historical_workflow_is_still_exact(self):
        fixture = ROOT / "tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz"
        body = gzip.decompress(fixture.read_bytes())
        self.assertEqual(hashlib.sha256(body).hexdigest(), OLD_SHA)
        self.assertNotEqual(WORKFLOW.read_bytes(), body)

    def test_unarmed_preflight_blocks_all_expensive_jobs(self):
        guard = step(self.workflow, "source-preflight",
                     "Require signed PR841 workflow successor before expensive builds")
        for path in (
            ".github/pr841-source430-fixture/delegation.json.asc",
            ".github/vector-native-pr841-v1/delegation.json.asc",
            ".github/vector-native-pr841-v1/cohort-context.json",
        ):
            self.assertIn("test -f " + path, guard)
            self.assertFalse((ROOT / path).exists())
        self.assertEqual(self.workflow.count("0" * 64 + "  .github/scripts/source430_pr841_entry.py"), 1)
        self.assertEqual(self.workflow.count("0" * 64 + "  .github/scripts/native_vector_pr841_entry.py"), 2)

    def test_readable_owner_roster_has_seven_api_and_seven_proof_calls(self):
        lines = [line.strip() for line in self.workflow.splitlines()
                 if "--readable-sdk-profile " in line]
        self.assertEqual(len(lines), 14)
        self.assertEqual(sum("--readable-sdk-profile runtime120-readable16-v1" in line
                             for line in lines), 7)
        proof_profiles = (
            "literal-vector", "valued-vector", "", "direct-fold", "field", "tuple", "unit"
        )
        for name in proof_profiles:
            profile = "runtime120-readable16-" + (name + "-" if name else "") + "proof-v1"
            self.assertEqual(sum("--readable-sdk-profile " + profile in line
                                 for line in lines), 1)
        self.assertEqual(sum("check_constant_vector_projection_runtime120.py" in line
                             for line in lines), 2)
        self.assertEqual(sum("check_constant_valued_vector_indices_proof_runtime120.py" in line
                             for line in lines), 1)
        self.assertNotIn("--readable-sdk-profile pr831-cohort-v1", self.workflow)

    def test_all_seven_shared_raw_routes_refuse_before_old_selector(self):
        routes = (
            ("product-proofs", "Qualify complete nested-product APIs and selected proofs"),
            ("product-proofs", "Qualify nested component product APIs and four selected proofs"),
            ("product-proofs", "Qualify migrated Ledger 9 Vector proofs"),
            ("component-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("outer-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("native-scenarios", "Run assigned named native scenarios with proofs"),
            ("native-backend", "Check and test native Rust backend"),
        )
        for job, name in routes:
            with self.subTest(job=job, name=name):
                body = step(self.workflow, job, name)
                self.assertLess(body.index("exit 1"), body.index("--current-readable-raw"))
        self.assertEqual(self.workflow.count("--current-readable-raw"), 7)
        self.assertNotIn("--current-readable-raw-profile", self.workflow)


if __name__ == "__main__":
    unittest.main()
