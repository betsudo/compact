#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Source closure and direct-entry refusal for the separate PR841 caller."""

import ast
import hashlib
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT/'.github/scripts/native_vector_pr841_closed_entry.py'


class Pr841ClosedSourceTests(unittest.TestCase):
    def test_whole_code_roster_and_distinct_dispatch(self):
        tree = ast.parse(ENTRY.read_text())
        rows = ast.literal_eval(next(node.value for node in tree.body
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == 'PINS'
                for target in node.targets)))
        self.assertGreaterEqual(len(rows), 45)
        for path in ('.github/scripts/authorize_native_vector_pr841.py',
                     '.github/scripts/native_vector_pr841_authority.py',
                     '.github/scripts/native_vector_pr841_driver.py',
                     'tools/compact-rust-backend/source430_pr841_reader.py',
                     '.github/scripts/authorize_native_vector.py'):
            self.assertIn(path, rows)
        for name, role in rows.items():
            body = (ROOT/name).read_bytes()
            self.assertEqual(role, dict(path=name, bytes=len(body),
                                        sha256=hashlib.sha256(body).hexdigest()), name)
        body = ENTRY.read_text()
        self.assertIn("name=('authorize_native_vector_pr841'", body)
        self.assertIn("else 'current_vector_pr841_qualification'", body)
        self.assertNotIn("import_module('authorize_native_vector')", body)

    def test_untrusted_direct_entry_refuses_before_any_policy_action(self):
        result = subprocess.run([sys.executable, '-I', '-S', '-B', str(ENTRY), 'run'],
                                capture_output=True, text=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue('native Linuxx86 entry only' in result.stderr or
                        'non-root native Linuxx86 runner required' in result.stderr,
                        result.stderr)


if __name__ == '__main__':
    unittest.main()
