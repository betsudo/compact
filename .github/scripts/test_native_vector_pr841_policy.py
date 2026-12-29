#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

import native_vector_pr841_policy as policy

ROOT = Path(__file__).absolute().parents[2]
ENTRY = ROOT / ".github/scripts/native_vector_pr841_entry.py"


class Pr841UnarmedSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = policy.decode((ROOT / policy.COHORT).read_bytes())

    def test_current_69_plus_120_and_three_separate_expectation_roles(self):
        observed = policy.inspect(ROOT)
        self.assertEqual(observed["status"], "UNARMED_SOURCE_ONLY")
        self.assertEqual(observed["runtimeSourcesChecked"], 120)
        self.assertEqual(observed["expectationSubjectsPinned"], ["raw", "sdk", "vectorX86"])
        self.assertFalse(observed["source430Issued"])
        self.assertFalse(observed["nativeLinuxQualified"])

    def test_runtime_source_and_expectation_mix_refuse(self):
        changed = copy.deepcopy(self.cohort)
        changed["runtime120SHA256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "armed, mixed or outside scope"):
            policy.inspect(ROOT, changed)
        changed = copy.deepcopy(self.cohort)
        changed["expectations"]["raw"] = changed["expectations"]["sdk"]
        with self.assertRaises(ValueError):
            policy.inspect(ROOT, changed)
        changed = copy.deepcopy(self.cohort)
        changed["source430Future"]["state"] = "ISSUED"
        with self.assertRaisesRegex(ValueError, "armed, mixed or outside scope"):
            policy.inspect(ROOT, changed)

    def test_historical_pr831_entry_policy_cannot_be_rebound(self):
        changed = copy.deepcopy(self.cohort)
        changed["historicalPR831"]["entry"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "role bytes or mode differ"):
            policy.inspect(ROOT, changed)

    def test_unarmed_entry_refuses_native_actions_even_with_isolated_python(self):
        for action in ("run", "completed"):
            result = subprocess.run([sys.executable, "-I", "-S", "-B", str(ENTRY), action],
                                    capture_output=True, text=True, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unarmed", result.stderr)
        with self.assertRaisesRegex(ValueError, "unarmed"):
            policy.require_native_authority()

    def test_isolated_inspection_is_explicitly_unqualified(self):
        result = subprocess.run([sys.executable, "-I", "-S", "-B", str(ENTRY), "inspect"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), policy.inspect(ROOT))
        ordinary = subprocess.run([sys.executable, "-B", str(ENTRY), "inspect"],
                                  capture_output=True, text=True, timeout=15)
        self.assertNotEqual(ordinary.returncode, 0)
        self.assertIn("-I -S -B", ordinary.stderr)


if __name__ == "__main__":
    unittest.main()
