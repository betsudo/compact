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

"""Synthetic and refusal controls for the read-only Tuple proof output audit."""
import copy
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import audit_tuple_return_wrappers_runtime120_proof as auditor


def summary():
    return {
        'format': 'compact-tuple-return-wrappers-proof/v3', 'status': 'passed',
        'scope': ('four fresh selected inferred/mixed/Fold tuple call proofs and funded '
                  'default-strict local transactions; Fold input [1,0]'),
        'constructor_execution_proved': False,
        'inferred_false_branch_proved': False, 'mixed_false_branch_proved': False,
        'calls': [dict(circuit=circuit, key=key, before=1,
                       after=1 if key == 5 else 2, proof_bytes=7,
                       transaction_proof_bytes=8, transaction_proof_version=3,
                       positive_fee_dust_spends=1,
                       output_type='uint8_field' if circuit == 'mixed' else 'field_field',
                       changed_result_components_rejected=[0, 1],
                       fold_input=[1, 0] if circuit == 'folded' else None,
                       changed_result_same_geometry=True,
                       changed_binding_rejected=True, changed_result_rejected=True,
                       strict_application='default', replay_refusal='IntentAlreadyExists',
                       replay_unchanged=True)
                  for circuit, key in (('inferred', 5), ('inferred', 6),
                                       ('mixed', 6), ('folded', 0))],
    }


class TupleProofAuditTests(unittest.TestCase):
    def test_locked_static_is_reresolved_and_fixture_roster_exact(self):
        with tempfile.TemporaryDirectory(prefix='tuple-locked-static-') as temporary:
            root = Path(temporary).resolve(strict=True)
            static = root / 'static'
            static.mkdir()
            fixture = static / 'dust.bin'
            fixture.write_bytes(b'locked')
            digest = auditor.sha(fixture)
            locked = {'static_directory': str(static), 'package': 'midnight-ledger-v9'}
            receipt = {'ledger_static': dict(locked),
                       'dust_fixture_hashes': {str(fixture): digest}}
            with (mock.patch.object(auditor, 'read_json', return_value={'packages': []}),
                  mock.patch.object(auditor.ledger_static, 'resolve', return_value=locked) as resolver,
                  mock.patch.object(auditor, 'dust_fixture_inventory',
                                    return_value={str(fixture): digest}) as dust):
                self.assertEqual(auditor.locked_static_receipt(receipt, root), static)
                resolver.assert_called_once()
                dust.assert_called_once_with(static)
                changed = copy.deepcopy(receipt)
                changed['ledger_static']['static_directory'] = str(root / 'redirected')
                with self.assertRaisesRegex(ValueError, 'independently locked checkout'):
                    auditor.locked_static_receipt(changed, root)
                changed = copy.deepcopy(receipt)
                changed['dust_fixture_hashes'] = {}
                with self.assertRaisesRegex(ValueError, 'Dust fixture roster differs'):
                    auditor.locked_static_receipt(changed, root)

    def test_official_material_independent_roster_and_counterfeit_refusals(self):
        with tempfile.TemporaryDirectory(prefix='tuple-official-material-') as temporary:
            cache = Path(temporary).resolve(strict=True)
            asset = cache / 'zswap/10/spend.prover'
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b'asset')
            parameter = cache / 'bls_midnight_2p7'
            parameter.write_bytes(b'parameter')
            assets = (("zswap/10/spend.prover", 5, auditor.sha(asset)),)
            parameters = ((7, 'bls_midnight_2p7', 9, auditor.sha(parameter)),)
            material = {'asset_count': 1, 'parameter_count': 1,
                        'assets': [{'name': assets[0][0], 'bytes': 5,
                                    'sha256': assets[0][2]}],
                        'parameters': [{'name': 'bls_midnight_2p7', 'k': 7,
                                        'bytes': 9}]}
            pinned = dict(assets=assets, parameters=parameters, builtin_k={})
            receipt = {str(asset): auditor.sha(asset),
                       str(parameter): auditor.sha(parameter)}
            auditor.official_material_roster(material, cache, **pinned)
            auditor.material_rows(material, cache, receipt)
            counterfeit = copy.deepcopy(material)
            asset.write_bytes(b'other')
            counterfeit['assets'][0]['sha256'] = auditor.sha(asset)
            forged_receipt = {str(asset): auditor.sha(asset),
                              str(parameter): auditor.sha(parameter)}
            auditor.material_rows(counterfeit, cache, forged_receipt)
            with self.assertRaisesRegex(ValueError, 'locked official proof material roster'):
                auditor.official_material_roster(counterfeit, cache, **pinned)
            asset.write_bytes(b'asset')
            extra = copy.deepcopy(material)
            extra['parameters'].append({'name': 'bls_midnight_2p8', 'k': 8, 'bytes': 1})
            extra['parameter_count'] = 2
            with self.assertRaisesRegex(ValueError, 'official proof material counts'):
                auditor.official_material_roster(extra, cache, **pinned)
            parameter.write_bytes(b'forged!!!')
            with self.assertRaisesRegex(ValueError, 'locked official parameter'):
                auditor.official_material_roster(material, cache, **pinned)

    def test_finite_command_and_model_rosters(self):
        self.assertEqual(len(auditor.LABELS), 19)
        self.assertEqual(len(auditor.GEOMETRY), 8)
        self.assertEqual(auditor.GEOMETRY['folded'], (7, 99))
        self.assertEqual(auditor.LABELS[-5:],
                         ['keygen-inferred', 'keygen-mixed', 'keygen-folded',
                          'prove-verify-apply', 'independent-standalone-verification'])

    def test_ten_whole_original_goldens_and_physical_provenance(self):
        owner = auditor.owner_row()
        with tempfile.TemporaryDirectory(prefix='tuple-proof-goldens-') as temporary:
            generated = Path(temporary).resolve(strict=True)
            selected = []
            for pair in owner['artifacts']:
                pin = pair['readable']
                relative = Path(pin['path']).relative_to(owner['root'])
                destination = (generated / 'contract' /
                               ('lib.rs' if relative.as_posix() == 'lib.raw.rs' else
                                'compact-rust-ir.json' if relative.as_posix() == 'source-ir.json'
                                else relative))
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(auditor.ROOT / pin['path'], destination)
                selected.append(destination)
            self.assertEqual(len(auditor.original_goldens(generated, owner)), 10)
            selected[-1].write_bytes(b'forged')
            with self.assertRaisesRegex(ValueError, 'whole Tuple wrapper golden differs'):
                auditor.original_goldens(generated, owner)

    @unittest.skipUnless(auditor.DERIVED.is_file() and
                         (auditor.ROOT / 'tools/compact-rust-backend/current_readable_sdk_runtime120_tuple_proof_gate.py').is_file(),
                         'requires integrated runtime120 Tuple proof source closure')
    def test_derived_closure_original_owner_and_nested_material(self):
        owner = auditor.owner_row()
        self.assertEqual(len(owner['artifacts']), 10)
        self.assertEqual(auditor.sha(auditor.CHECKER), auditor.CHECKER_SHA256)
        required = (auditor.DERIVED, auditor.DERIVATION,
                    auditor.SOURCE_HELPER, auditor.HELPER)
        hashes = {str(path): auditor.sha(path) for path in required}
        hashes.update({str(auditor.ROOT / owner[name]['path']): owner[name]['sha256']
                       for name in ('originalSource', 'currentSource')})
        for relative in (
                'tools/compact-rust-backend/current_readable_sdk_runtime120_tuple_proof_gate.py',
                'tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py',
                'tools/compact-rust-backend/audit_tuple_return_wrappers_runtime120_proof.py',
                'tools/compact-rust-backend/current_readable_sdk_runtime120_execution_gate.py',
                'tools/compact-rust-backend/current_readable_sdk_runtime120_tuple_proof_preflight.py',
                'tools/compact-rust-backend/current_readable_sdk_runtime120_policy.py',
                'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json',
                'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json.asc'):
            path = auditor.ROOT / relative
            hashes[str(path)] = auditor.sha(path)
        auditor.checker_closure(hashes, auditor.ROOT, owner)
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
        with tempfile.TemporaryDirectory(prefix='tuple-proof-material-') as temporary:
            cache = Path(temporary).resolve(strict=True)
            for category, name in (('assets', 'zswap/10/spend.prover'),
                                   ('parameters', 'bls_midnight_2p7')):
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
        with tempfile.TemporaryDirectory(prefix='tuple-proof-material-metadata-') as temporary:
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

    def test_exact_four_call_semantics_and_refusals(self):
        baseline = summary()
        auditor.validate_summary(baseline)
        for edit in (
                lambda item: item['calls'].pop(),
                lambda item: item['calls'][0].update(key=6),
                lambda item: item['calls'][1].update(after=1),
                lambda item: item['calls'][2].update(circuit='inferred'),
                lambda item: item['calls'][3].update(fold_input=None),
                lambda item: item['calls'][2].update(output_type='field_field'),
                lambda item: item['calls'][0].update(changed_result_components_rejected=[0]),
                lambda item: item['calls'][0].update(changed_binding_rejected=False),
                lambda item: item['calls'][0].update(changed_result_rejected=False),
                lambda item: item['calls'][0].update(changed_result_same_geometry=False),
                lambda item: item['calls'][0].update(positive_fee_dust_spends=0),
                lambda item: item['calls'][0].update(strict_application='lenient'),
                lambda item: item['calls'][0].update(replay_refusal='accepted'),
                lambda item: item['calls'][0].update(replay_unchanged=False),
                lambda item: item.update(scope='generic success'),
                lambda item: item.update(mixed_false_branch_proved=True)):
            changed = copy.deepcopy(baseline)
            edit(changed)
            with self.assertRaises(ValueError):
                auditor.validate_summary(changed)

    def test_physical_artifacts_and_distinct_proofs(self):
        with tempfile.TemporaryDirectory(prefix='tuple-proof-audit-') as temporary:
            generated = Path(temporary).resolve(strict=True)
            result = summary()
            (generated / 'tuple-wrappers-proof-result.json').write_text('{}')
            for index in range(4):
                for suffix in auditor.SUFFIXES:
                    path = generated / f'tuple-wrappers-{index}{suffix}'
                    body = (b'a' * 7 if suffix == '.proof' else
                            b'b' * 8 if suffix == '-transaction.proof' else
                            b'ledger' if suffix in ('-ledger-after.bin', '-ledger-replay.bin')
                            else b'physical') + bytes([index])
                    path.write_bytes(body)
                result['calls'][index]['proof_bytes'] = 8
                result['calls'][index]['transaction_proof_bytes'] = 9
            paths, count = auditor.result_artifacts(generated, result)
            self.assertEqual((len(paths), count), (33, 8))
            proof = generated / 'tuple-wrappers-1.proof'
            proof.write_bytes((generated / 'tuple-wrappers-0.proof').read_bytes())
            with self.assertRaisesRegex(ValueError, 'distinct fresh'):
                auditor.result_artifacts(generated, result)
            proof.write_bytes(b'a' * 7 + b'\x01')
            (generated / 'tuple-wrappers-0-ledger-replay.bin').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'application/replay differ'):
                auditor.result_artifacts(generated, result)
            (generated / 'tuple-wrappers-0-ledger-replay.bin').write_bytes(b'ledger\x00')
            (generated / 'tuple-wrappers-extra.proof').write_bytes(b'extra')
            with self.assertRaisesRegex(ValueError, 'unaccounted'):
                auditor.result_artifacts(generated, result)

    def test_strict_runner_source_and_weaker_post_cleanup(self):
        with tempfile.TemporaryDirectory(prefix='tuple-proof-components-') as temporary:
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
        with tempfile.TemporaryDirectory(prefix='tuple-proof-json-') as temporary:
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
        with tempfile.TemporaryDirectory(prefix='tuple-proof-cli-') as temporary:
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
