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

"""Focused source/refusal checks for the read-only direct Fold proof auditor."""

import copy
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import audit_direct_fold_runtime120_proof as auditor


def summary(case):
    calls = []
    for index, expected in enumerate(auditor.EXPECTED[case]):
        calls.append({
            'variant': index, 'expected': expected, 'proof_bytes': 100,
            'transaction_proof_bytes': 120, 'transaction_proof_version': 3,
            'positive_fee_dust_spends': 1,
            'private_state': 9 if case in {'witness-reducer', 'empty-ordered'} else 7,
            'witness_calls': 2 if case in {'witness-reducer', 'empty-ordered'} else 0,
            'changed_result_same_geometry': True,
            'changed_binding_rejected': True, 'changed_result_rejected': True,
            'strict_application': 'default',
            'replay_refusal': 'IntentAlreadyExists', 'replay_unchanged': True,
        })
    return {
        'format': 'compact-direct-fold-proof/v2', 'status': 'passed',
        'case': case, 'constructor_execution_proved': False,
        'unselected_sources_proved': False,
        'scope': ('selected Field-returning source-bound functional-derived call proofs '
                  'and funded default-strict local transactions'),
        'calls': calls,
    }


class DirectFoldProofAuditorTests(unittest.TestCase):
    def test_complete_original_owner_set_and_whole_file_goldens(self):
        rows = auditor.owner_rows()
        self.assertEqual(tuple(rows), auditor.CASES)
        with tempfile.TemporaryDirectory(prefix='fold-audit-goldens-') as temporary:
            generated = Path(temporary).resolve(strict=True)
            for case, row in rows.items():
                for pair in row['artifacts']:
                    source = auditor.ROOT / pair['readable']['path']
                    relative = source.relative_to(auditor.ROOT / row['root']).as_posix()
                    selected = ('contract/lib.rs' if relative == 'lib.raw.rs' else
                                'contract/compact-rust-ir.json' if relative == 'source-ir.json'
                                else 'contract/' + relative)
                    target = generated / case / selected
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, target)
            self.assertEqual(sum(map(len, auditor.original_goldens(generated, rows).values())), 50)
            changed = generated / 'inline-branch/contract/checked-programs/program-0.json'
            changed.write_bytes(changed.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'whole original golden differs'):
                auditor.original_goldens(generated, rows)

    def test_original_all_case_schedule_and_semantic_refusals(self):
        labels = auditor.expected_labels()
        self.assertEqual(len(labels), 64)
        self.assertEqual(labels.count('prove-verify-apply-inline-branch'), 1)
        for case in auditor.CASES:
            auditor.validate_summary(summary(case), case)
        self.assertEqual(sum(len(auditor.EXPECTED[case]) for case in auditor.CASES), 11)
        for edit in (
                lambda result: result['calls'].pop(),
                lambda result: result['calls'][0].update(changed_result_rejected=False),
                lambda result: result['calls'][0].update(strict_application='lenient'),
                lambda result: result['calls'][0].update(replay_refusal='accepted'),
                lambda result: result.update(unselected_sources_proved=True),
                lambda result: result['calls'][0].update(expected=999)):
            changed = copy.deepcopy(summary('inline-branch'))
            edit(changed)
            with self.assertRaises(ValueError):
                auditor.validate_summary(changed, 'inline-branch')

    def test_requested_fold_parameters_allow_verified_builtin_geometry(self):
        material = {
            'requested_parameter_k': [6, 7, 8],
            'parameters': [
                {'k': k, 'name': f'bls_midnight_2p{k}'}
                for k in (6, 7, 8, 13, 14, 15)],
        }
        auditor.require_parameter_coverage(material)
        missing = copy.deepcopy(material)
        missing['parameters'] = [row for row in missing['parameters'] if row['k'] != 8]
        with self.assertRaisesRegex(ValueError, 'parameter coverage differs'):
            auditor.require_parameter_coverage(missing)
        changed = copy.deepcopy(material)
        changed['parameters'][0]['name'] = 'unreviewed-parameter'
        with self.assertRaisesRegex(ValueError, 'k6 parameter entry differs'):
            auditor.require_parameter_coverage(changed)
        changed = copy.deepcopy(material)
        changed['requested_parameter_k'] = [6, 7]
        with self.assertRaisesRegex(ValueError, 'parameter coverage differs'):
            auditor.require_parameter_coverage(changed)

    def test_original_fold_proof_has_nine_rust_only_generated_assets(self):
        # The original proof checker requests only --target rust. The separate
        # non-proof SDK route requests Rust+TS and has three additional assets.
        golden = {
            'contract/lib.rs', 'contract/compact-rust-ir.json',
            'contract/compact-rust-origins.raw.json',
            'contract/rust-capabilities.json',
            'contract/checked-programs/program-0.json',
        }
        snapshot = {'assets': {name: '0' * 64 for name in (
            'compiler/contract-info.json', 'compiler/rust-compatibility.json',
            'contract/Cargo.toml', 'contract/checked-programs/program-0.json',
            'contract/compact-rust-ir.json',
            'contract/compact-rust-origins.raw.json', 'contract/lib.rs',
            'contract/rust-capabilities.json', 'zkir/run.zkir')}}
        auditor.require_rust_only_assets(snapshot, golden, 'captured')
        with_ts = copy.deepcopy(snapshot)
        with_ts['assets']['contract/index.js'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'Rust-only generated assets required'):
            auditor.require_rust_only_assets(with_ts, golden, 'captured')
        missing = copy.deepcopy(snapshot)
        missing['assets'].pop('zkir/run.zkir')
        with self.assertRaisesRegex(ValueError, 'Rust-only generated assets required'):
            auditor.require_rust_only_assets(missing, golden, 'captured')

    def test_runner_source_or_explicit_weaker_post_cleanup_mode(self):
        with tempfile.TemporaryDirectory(prefix='fold-audit-components-') as temporary:
            root = Path(temporary).resolve(strict=True)
            output = root / 'output'
            output.mkdir()
            components = {}
            for name in ('compactc', 'compactc-scheme', 'zkir', 'runner'):
                source, snapshot = root / name, output / name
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
            (output / 'runner').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'runner: physical snapshot changed'):
                auditor.component_snapshots(
                    components, output, post_cleanup_data_only=True)

    def test_duplicate_json_and_symlink_refuse(self):
        with tempfile.TemporaryDirectory(prefix='fold-audit-json-') as temporary:
            root = Path(temporary).resolve(strict=True)
            value = root / 'value.json'
            value.write_text('{"status":"passed","status":"failed"}')
            with self.assertRaisesRegex(ValueError, 'duplicate JSON field'):
                auditor.read_json(value)
            link = root / 'link.json'
            link.symlink_to(value)
            with self.assertRaisesRegex(ValueError, 'bounded ordinary JSON required'):
                auditor.read_json(link)

    def test_cli_blocks_shadow_import_before_bytecode_isolated(self):
        with tempfile.TemporaryDirectory(prefix='fold-audit-cli-') as temporary:
            root = Path(temporary).resolve(strict=True)
            script = root / 'audit.py'
            shutil.copyfile(auditor.__file__, script)
            marker = root / 'shadow-ran'
            (root / 'argparse.py').write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('bad')\n")
            denied = subprocess.run([sys.executable, '-B', str(script), '--help'],
                                    capture_output=True, text=True, timeout=30)
            self.assertNotEqual(denied.returncode, 0)
            self.assertIn('requires pycache_prefix=/dev/null', denied.stderr)
            self.assertFalse(marker.exists())
        accepted = subprocess.run(
            [sys.executable, '-B', '-X', 'pycache_prefix=/dev/null',
             str(auditor.__file__), '--help'],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertIn('--post-cleanup-data-only', accepted.stdout)


if __name__ == '__main__':
    unittest.main()
