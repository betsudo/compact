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

"""Synthetic and refusal controls for the read-only Field proof output audit."""
import copy
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import json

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
    def test_real_f10_receipt_derived_closure_and_nested_material(self):
        fixture = json.loads((Path(__file__).with_name('tests') /
                              'field_return_wrappers/real_proof_receipt_projection_f10a5f9b.json').read_text())
        self.assertEqual(fixture['source_head'], 'f10a5f9b7631e20a3dc466a842dd9d44ac869e82')
        self.assertEqual((fixture['source_hash_count'], fixture['recorded_commands']),
                         (4168, 14))
        self.assertFalse(fixture['retained_original_checker_in_source_hashes'])
        retained = Path('/Users/ysh/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/'
                        'pr841-field-proof-final-f10a5f9b-20261229/proof-output/receipt.json')
        if retained.is_file():
            self.assertEqual(auditor.sha(retained), fixture['receipt_sha256'])
            actual = auditor.read_json(retained)
            self.assertEqual(len(actual['source_hashes']), fixture['source_hash_count'])
            self.assertEqual(len(actual['commands']), fixture['recorded_commands'])
            actual_root = Path(next(path for path in actual['source_hashes']
                                    if path.endswith('/check_field_return_wrappers_proof_runtime120.py'))).parents[2]
            self.assertEqual({relative: actual['source_hashes'][str(actual_root / relative)]
                              for relative in fixture['source_hashes']},
                             fixture['source_hashes'])
            auditor.checker_closure(actual['source_hashes'], actual_root,
                                    auditor.owner_row())
        hashes = {str(auditor.ROOT / relative): digest
                  for relative, digest in fixture['source_hashes'].items()}
        owner = auditor.owner_row()
        auditor.checker_closure(hashes, auditor.ROOT, owner)
        self.assertEqual(auditor.sha(auditor.CHECKER), auditor.CHECKER_SHA256)
        derived = auditor.derivation.inspect_unarmed(environment={})
        self.assertEqual(derived['originalCheckerSHA256'], auditor.CHECKER_SHA256)
        self.assertEqual(derived['derivedCheckerSHA256'], auditor.DERIVED_SHA256)
        removed = dict(hashes)
        removed.pop(str(auditor.DERIVED))
        with self.assertRaisesRegex(ValueError, 'omits derived checker'):
            auditor.checker_closure(removed, auditor.ROOT, owner)
        changed = dict(hashes)
        changed[str(auditor.DERIVATION)] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'omits derived checker'):
            auditor.checker_closure(changed, auditor.ROOT, owner)
        with tempfile.TemporaryDirectory(prefix='field-proof-material-') as temporary:
            cache = Path(temporary).resolve(strict=True)
            for category in ('assets', 'parameters'):
                for name in fixture['proof_material_names'][category]:
                    path = cache / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b'physical')
                    self.assertEqual(auditor.material_member(
                        cache, name, parameter=category == 'parameters'), path)
            for name in ('../escape', 'zswap//10/spend.prover',
                         'zswap/./spend.prover', 'zswap/../spend.prover',
                         '/absolute', 'zswap\\10\\spend.prover'):
                with self.assertRaisesRegex(ValueError, 'unsafe official proof material'):
                    auditor.material_member(cache, name)
            with self.assertRaisesRegex(ValueError, 'unsafe official proof material'):
                auditor.material_member(cache, 'zswap/10/spend.prover', parameter=True)
            (cache / 'alias').symlink_to(cache / 'zswap/10/spend.prover')
            with self.assertRaisesRegex(ValueError, 'physical path outside expected root'):
                auditor.material_member(cache, 'alias')

    def test_material_row_metadata_binds_physical_asset_and_receipt(self):
        with tempfile.TemporaryDirectory(prefix='field-proof-material-metadata-') as temporary:
            cache = Path(temporary).resolve(strict=True)
            asset = cache / 'zswap/10/spend.prover'
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b'asset')
            parameter = cache / 'bls_midnight_2p7'
            parameter.write_bytes(b'parameter')
            digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
            material = {
                'assets': [{'name': 'zswap/10/spend.prover', 'bytes': 5,
                            'sha256': digest(asset)}],
                'parameters': [{'name': 'bls_midnight_2p7', 'k': 7, 'bytes': 9}],
            }
            inventory = {str(path): digest(path) for path in (asset, parameter)}
            self.assertEqual(auditor.material_rows(material, cache, inventory),
                             [asset, parameter])
            for category, field, value in (
                    ('assets', 'sha256', '0' * 64),
                    ('assets', 'bytes', 6),
                    ('parameters', 'bytes', 8)):
                changed = copy.deepcopy(material)
                changed[category][0][field] = value
                with self.assertRaises(ValueError):
                    auditor.material_rows(changed, cache, inventory)
            changed_inventory = dict(inventory)
            changed_inventory[str(asset)] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'receipt hash differs'):
                auditor.material_rows(material, cache, changed_inventory)
            duplicate = copy.deepcopy(material)
            duplicate['assets'].append(copy.deepcopy(duplicate['assets'][0]))
            with self.assertRaisesRegex(ValueError, 'duplicate official'):
                auditor.material_rows(duplicate, cache, inventory)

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
