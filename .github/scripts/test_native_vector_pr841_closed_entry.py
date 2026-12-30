#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Source closure and direct-entry refusal for the separate PR841 caller."""

import ast
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT/'.github/scripts/native_vector_pr841_closed_entry.py'


class Pr841ClosedSourceTests(unittest.TestCase):
    def test_all_workflow_code_manifest_literals_match_current_closure(self):
        manifest = ROOT/'tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv'
        digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
        for name, count in (('.github/workflows/build-compiler.yml', 9),
                            ('.github/workflows/pr841-first-original-owner.yml', 3)):
            lines = (ROOT/name).read_text().splitlines()
            checked = 0
            for index, line in enumerate(lines):
                if ('code-closure.pr841.tsv' in line and 'code_manifest=' not in line
                        and not line.strip().startswith('test -f ')):
                    literals = re.findall(r"'([a-f0-9]{64})'", '\n'.join(lines[max(0,index-2):index+1]))
                elif '"$code_manifest"' in line and 'sha256sum --check' in line:
                    literals = re.findall(r"'([a-f0-9]{64})'", line)
                elif " owner '" in line and 'pr841_first_owner_launcher.py' in line:
                    literals = re.findall(r"'([a-f0-9]{64})'", line)[-1:]
                else:
                    continue
                self.assertIn(digest, literals, (name, index+1))
                checked += 1
            self.assertEqual(checked, count, name)

    def test_all_workflow_closed_entry_literals_match_current_bootstrap(self):
        digest = hashlib.sha256(ENTRY.read_bytes()).hexdigest()
        for name, count in (('.github/workflows/build-compiler.yml', 9),
                            ('.github/workflows/pr841-first-original-owner.yml', 1)):
            body = (ROOT/name).read_text()
            self.assertEqual(body.count(digest), count, name)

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
        for module in ('current_readable_raw.py', 'current_readable_raw_runtime_view.py',
                       'current_readable_raw_runtime_data.py',
                       'current_readable_raw_runtime_successor.py',
                       'current_readable_raw_v3_selector.py'):
            self.assertIn('tools/compact-rust-backend/' + module, rows)
        for name, role in rows.items():
            body = (ROOT/name).read_bytes()
            self.assertEqual(role, dict(path=name, bytes=len(body),
                                        sha256=hashlib.sha256(body).hexdigest()), name)
        body = ENTRY.read_text()
        self.assertIn("else 'authorize_native_vector_pr841'", body)
        self.assertIn("else 'current_vector_pr841_qualification'", body)
        self.assertIn("if action=='raw-inspect'", body)
        self.assertIn("module.inspect_authority()", body)
        self.assertIn("action in ('run','completed')", body)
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
