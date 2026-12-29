#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0

"""Synthetic and refusal controls for the read-only Field proof output audit."""
import copy
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import audit_field_return_wrappers_runtime120_proof as auditor


def summary():
    return {
        'format': 'compact-field-return-wrappers-proof/v2', 'status': 'passed',
        'scope': ('two fresh selected Field-wrapped Set insert functional-derived '
                  'call proofs and funded default-strict local transactions'),
        'constructor_execution_proved': False, 'unselected_branch_proved': False,
        'calls': [dict(key=key, before=1, after=index + 1, proof_bytes=7,
                       transaction_proof_bytes=8, transaction_proof_version=3,
                       positive_fee_dust_spends=1,
                       changed_result_same_geometry=True,
                       changed_binding_rejected=True, changed_result_rejected=True,
                       strict_application='default', replay_refusal='IntentAlreadyExists',
                       replay_unchanged=True)
                  for index, key in enumerate((5, 6))],
    }


class FieldProofAuditTests(unittest.TestCase):
    def test_manifest_roster_and_unsafe_member_refuse(self):
        manifest = {directory: {'type': 'directory'}
                    for directory in ('compiler', 'contract', 'zkir')}
        manifest['zkir']['inferred.zkir'] = {
            'type': 'file', 'hash': '0' * 64, 'size': 1}
        self.assertEqual(auditor.manifest_assets(manifest),
                         {'zkir/inferred.zkir': ('0' * 64, 1)})
        bad = copy.deepcopy(manifest)
        bad['zkir']['../escape'] = bad['zkir'].pop('inferred.zkir')
        with self.assertRaisesRegex(ValueError, 'unsafe generated manifest member'):
            auditor.manifest_assets(bad)

    def test_exact_two_call_semantics_and_refusals(self):
        baseline = summary()
        auditor.validate_summary(baseline)
        for edit in (
                lambda item: item['calls'].pop(),
                lambda item: item['calls'][0].update(key=6),
                lambda item: item['calls'][1].update(after=1),
                lambda item: item['calls'][0].update(changed_binding_rejected=False),
                lambda item: item['calls'][0].update(changed_result_rejected=False),
                lambda item: item['calls'][0].update(changed_result_same_geometry=False),
                lambda item: item['calls'][0].update(positive_fee_dust_spends=0),
                lambda item: item['calls'][0].update(strict_application='lenient'),
                lambda item: item['calls'][0].update(replay_refusal='accepted'),
                lambda item: item['calls'][0].update(replay_unchanged=False),
                lambda item: item.update(unselected_branch_proved=True)):
            changed = copy.deepcopy(baseline)
            edit(changed)
            with self.assertRaises(ValueError):
                auditor.validate_summary(changed)

    def test_physical_artifacts_and_distinct_proofs(self):
        with tempfile.TemporaryDirectory(prefix='field-proof-audit-') as temporary:
            generated = Path(temporary).resolve(strict=True)
            result = summary()
            (generated / 'field-wrappers-proof-result.json').write_text('{}')
            for index in range(2):
                for suffix in auditor.SUFFIXES:
                    path = generated / f'field-wrappers-{index}{suffix}'
                    body = (b'a' * 7 if suffix == '.proof' else
                            b'b' * 8 if suffix == '-transaction.proof' else
                            b'ledger' if suffix in ('-ledger-after.bin', '-ledger-replay.bin')
                            else b'physical') + bytes([index])
                    path.write_bytes(body)
                result['calls'][index]['proof_bytes'] = 8
                result['calls'][index]['transaction_proof_bytes'] = 9
            paths, count = auditor.result_artifacts(generated, result)
            self.assertEqual((len(paths), count), (17, 4))
            proof = generated / 'field-wrappers-1.proof'
            proof.write_bytes((generated / 'field-wrappers-0.proof').read_bytes())
            with self.assertRaisesRegex(ValueError, 'distinct fresh'):
                auditor.result_artifacts(generated, result)
            proof.write_bytes(b'a' * 7 + b'\x01')
            (generated / 'field-wrappers-0-ledger-replay.bin').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'application/replay differ'):
                auditor.result_artifacts(generated, result)
            (generated / 'field-wrappers-0-ledger-replay.bin').write_bytes(b'ledger\x00')
            (generated / 'field-wrappers-extra.proof').write_bytes(b'extra')
            with self.assertRaisesRegex(ValueError, 'unaccounted'):
                auditor.result_artifacts(generated, result)

    def test_strict_runner_source_and_weaker_post_cleanup(self):
        with tempfile.TemporaryDirectory(prefix='field-proof-components-') as temporary:
            root = Path(temporary).resolve(strict=True)
            output = root / 'output'
            (output / 'bin').mkdir(parents=True)
            target = root / 'target'
            components = {}
            for name in ('compactc', 'compactc-scheme', 'zkir', 'runner'):
                body = f'physical-{name}'.encode()
                source = (target / 'proof-checks/compact-rust-proof-smoke'
                          if name == 'runner' else root / name)
                snapshot = output / 'bin' / ('proof-runner' if name == 'runner' else name)
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(body)
                snapshot.write_bytes(body)
                components[name] = dict(source=str(source), snapshot=str(snapshot),
                                        size=len(body),
                                        sha256=hashlib.sha256(body).hexdigest())
            auditor.component_snapshots(components, output, target)
            runner = components['runner']
            original = runner['source']
            runner['source'] = runner['snapshot']
            with self.assertRaisesRegex(ValueError, 'aliases retained output'):
                auditor.component_snapshots(components, output, target)
            runner['source'] = str(output / 'target/proof-checks/compact-rust-proof-smoke')
            with self.assertRaisesRegex(ValueError, 'aliases retained output'):
                auditor.component_snapshots(components, output, target)
            runner['source'] = str(root / 'wrong-profile/compact-rust-proof-smoke')
            with self.assertRaisesRegex(ValueError, 'runner source path differs'):
                auditor.component_snapshots(components, output, target)
            runner['source'] = original
            unrelated = root / 'unrelated-target'
            unrelated.mkdir()
            with self.assertRaisesRegex(ValueError, 'runner source path differs'):
                auditor.component_snapshots(components, output, unrelated)
            Path(original).unlink()
            Path(original).hardlink_to(Path(runner['snapshot']))
            with self.assertRaisesRegex(ValueError, 'physical source changed'):
                auditor.component_snapshots(components, output, target)
            Path(original).unlink()
            Path(original).write_bytes(b'physical-runner')
            with self.assertRaisesRegex(ValueError, 'requires absent Cargo runner source'):
                auditor.component_snapshots(components, output, target,
                                            post_cleanup_data_only=True)
            Path(original).unlink()
            with self.assertRaises(FileNotFoundError):
                auditor.component_snapshots(components, output, target)
            auditor.component_snapshots(components, output, target,
                                        post_cleanup_data_only=True)
            with self.assertRaisesRegex(ValueError, 'runner source path differs'):
                auditor.component_snapshots(components, output, unrelated,
                                            post_cleanup_data_only=True)
            Path(runner['snapshot']).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'physical snapshot changed'):
                auditor.component_snapshots(components, output, target,
                                            post_cleanup_data_only=True)

    def test_json_duplicate_symlink_and_inventory_refuse(self):
        with tempfile.TemporaryDirectory(prefix='field-proof-json-') as temporary:
            root = Path(temporary).resolve(strict=True)
            value = root / 'value.json'
            value.write_text('{"status":"passed","status":"failed"}')
            with self.assertRaisesRegex(ValueError, 'duplicate JSON field'):
                auditor.read_json(value)
            link = root / 'link.json'
            link.symlink_to(value)
            with self.assertRaisesRegex(ValueError, 'bounded ordinary JSON required'):
                auditor.read_json(link)
            with self.assertRaisesRegex(ValueError, 'physical hash inventory membership differs'):
                auditor.inventory({str(value): auditor.sha(value)}, expected=[link])

    def test_cli_blocks_shadow_import_before_bytecode_isolated(self):
        with tempfile.TemporaryDirectory(prefix='field-proof-cli-') as temporary:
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
        self.assertIn('--expected-target-dir', accepted.stdout)
        self.assertIn('--post-cleanup-data-only', accepted.stdout)


if __name__ == '__main__':
    unittest.main()
