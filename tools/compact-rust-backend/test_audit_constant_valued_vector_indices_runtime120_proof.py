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

"""Refusal controls for the read-only valued Vector proof-data auditor.

The small result fixture is an exact copy of the PR831 valued proof output at
source head 54fb1fab0d71040ed653498e992f112f928c19fd. It is historical
shape evidence, not a runtime120 proof or a signed execution grant.
"""

import copy
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import audit_constant_valued_vector_indices_runtime120_proof as auditor


FIXTURE = (Path(__file__).resolve().parent / 'tests/runtime120-valued-vector-auditor/'
           'legacy-pr831-valued-vector-proof-result.json')
FIXTURE_SHA256 = '8c1b112ab2384700bb4bc2512edad0223c8bb5f878c5c73b5107a81c5ad370c9'


class ValuedVectorProofAuditorTests(unittest.TestCase):
    def test_cli_refuses_cached_bytecode_before_shadow_import(self):
        with tempfile.TemporaryDirectory(prefix='valued-vector-audit-cli-') as temporary:
            root = Path(temporary).resolve(strict=True)
            script = root / 'audit.py'
            shutil.copyfile(auditor.__file__, script)
            marker = root / 'shadow-ran'
            (root / 'argparse.py').write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('bad')\n")
            run = subprocess.run([sys.executable, '-B', str(script), '--help'],
                                 capture_output=True, text=True, timeout=30)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn('requires pycache_prefix=/dev/null', run.stderr)
            self.assertFalse(marker.exists())
        help_run = subprocess.run(
            [sys.executable, '-B', '-X', 'pycache_prefix=/dev/null',
             str(auditor.__file__), '--help'],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(help_run.returncode, 0, help_run.stderr)
        self.assertIn('--post-cleanup-data-only', help_run.stdout)

    def test_historical_result_shape_and_semantic_tampering(self):
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(), FIXTURE_SHA256)
        original = auditor.read_json(FIXTURE)
        auditor.validate_summary(original)
        for edit in (
                lambda row: row.update(source='literal-vector-projection'),
                lambda row: row['calls'][0].update(expected=17),
                lambda row: row['calls'][1].update(changed_input_rejected=False),
                lambda row: row['calls'][0].update(replay_refusal='accepted'),
                lambda row: row['calls'].reverse()):
            with self.subTest(edit=edit.__code__.co_firstlineno):
                changed = copy.deepcopy(original)
                edit(changed)
                with self.assertRaises(ValueError):
                    auditor.validate_summary(changed)

    def test_original_seven_goldens_whole_equal_and_tamper_refuses(self):
        table = auditor.read_json(auditor.TABLE)
        rows = [row for row in table['entries']
                if row.get('owner') == 'constant-valued-vector-indices-source']
        self.assertEqual(len(rows), 1)
        row = rows[0]
        with tempfile.TemporaryDirectory(prefix='valued-vector-golden-audit-') as temporary:
            generated = Path(temporary).resolve(strict=True)
            for pair in row['artifacts']:
                source = auditor.ROOT / pair['readable']['path']
                relative = source.relative_to(auditor.ROOT / row['root']).as_posix()
                selected = ('contract/lib.rs' if relative == 'lib.raw.rs' else
                            'contract/compact-rust-ir.json' if relative == 'source-ir.json'
                            else 'contract/' + relative)
                target = generated / selected
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            self.assertEqual(len(auditor.original_goldens(generated)), 7)
            program = generated / 'contract/checked-programs/program-0.json'
            program.write_bytes(program.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'whole original golden differs'):
                auditor.original_goldens(generated)

    def test_duplicate_json_and_symlink_refuse(self):
        with tempfile.TemporaryDirectory(prefix='valued-vector-json-audit-') as temporary:
            root = Path(temporary).resolve(strict=True)
            value = root / 'value.json'
            value.write_text('{"status":"passed","status":"failed"}')
            with self.assertRaisesRegex(ValueError, 'duplicate JSON field'):
                auditor.read_json(value)
            link = root / 'link.json'
            link.symlink_to(FIXTURE)
            with self.assertRaisesRegex(ValueError, 'bounded ordinary JSON required'):
                auditor.read_json(link)

    def test_runner_snapshot_requires_full_source_or_explicit_post_cleanup_mode(self):
        with tempfile.TemporaryDirectory(prefix='valued-vector-components-') as temporary:
            root = Path(temporary).resolve(strict=True)
            output = root / 'output'
            output.mkdir()
            components = {}
            for name in ('compactc', 'compactc-scheme', 'zkir', 'runner'):
                source = root / name
                snapshot = output / name
                body = f'physical-{name}'.encode()
                source.write_bytes(body)
                snapshot.write_bytes(body)
                components[name] = {
                    'source': str(source), 'snapshot': str(snapshot),
                    'size': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
            auditor.component_snapshots(components, output)
            with self.assertRaisesRegex(ValueError, 'requires absent Cargo runner source'):
                auditor.component_snapshots(
                    components, output, post_cleanup_data_only=True)
            (root / 'runner').unlink()
            with self.assertRaises(FileNotFoundError):
                auditor.component_snapshots(components, output)
            auditor.component_snapshots(components, output, post_cleanup_data_only=True)
            (output / 'runner').write_bytes(b'changed snapshot')
            with self.assertRaisesRegex(ValueError, 'runner physical snapshot changed'):
                auditor.component_snapshots(
                    components, output, post_cleanup_data_only=True)


if __name__ == '__main__':
    unittest.main()
