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

"""Synthetic custody and refusal controls for the Unit proof output auditor."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import audit_unit_mutation_initializers_runtime120_proof as auditor


def summary():
    return {
        'format': 'compact-unit-mutation-initializers-proof/v3',
        'status': 'passed',
        'scope': ('four fresh selected return/statement Unit-initializer Set insert '
                  'functional-derived proofs and independently proved funded '
                  'default-strict local transactions'),
        'constructor_execution_proved': False,
        'prestate_setup_proved': False,
        'all_exports_proved': False,
        'unselected_branch_proved': False,
        'calls': [dict(circuit=name, key=key, before=1,
                       after=1 if key == 5 else 2, proof_bytes=7,
                       transaction_bytes=9, transaction_proof_bytes=8,
                       transaction_proof_version=3,
                       positive_fee_dust_spends=1,
                       standalone_proof=f'unit-initializers-{i}.proof',
                       applied_transaction=f'unit-initializers-{i}-transaction.bin',
                       transaction_proof_relationship='independently proved',
                       changed_result_same_geometry=True,
                       changed_binding_rejected=True,
                       changed_result_rejected=True,
                       strict_application='default',
                       replay_refusal='IntentAlreadyExists',
                       replay_unchanged=True)
                  for i, (name, key) in enumerate((('conditional', 5),
                                                    ('conditional', 6),
                                                    ('statement_field', 5),
                                                    ('statement_field', 6)))],
    }


class UnitProofAuditTests(unittest.TestCase):
    def test_exact_rosters_and_original_goldens(self):
        self.assertEqual(len(auditor.LABELS), 23)
        self.assertEqual(len(auditor.GEOMETRY), 13)
        self.assertEqual(auditor.GEOMETRY['statement_shadowed'], (8, 124))
        self.assertEqual(auditor.LABELS[-4:],
                         ['keygen-conditional', 'keygen-statement_field',
                          'prove-verify-apply', 'independent-standalone-verification'])
        row = auditor.owner_row()
        self.assertEqual(len(row['artifacts']), 17)
        with tempfile.TemporaryDirectory(prefix='unit-proof-goldens-') as temporary:
            generated = Path(temporary).resolve(strict=True)
            selected = []
            for pair in row['artifacts']:
                pin = pair['readable']
                relative = Path(pin['path']).relative_to(row['root'])
                target = generated / 'contract' / (
                    'lib.rs' if relative.as_posix() == 'lib.raw.rs' else
                    'compact-rust-ir.json' if relative.as_posix() == 'source-ir.json' else relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(auditor.ROOT / pin['path'], target)
                selected.append(target)
            self.assertEqual(len(auditor.original_goldens(generated, row)), 17)
            selected[-1].write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'whole Unit initializer golden differs'):
                auditor.original_goldens(generated, row)

    def test_exact_four_call_summary_refuses_mutation(self):
        base = summary()
        auditor.validate_summary(base)
        for edit in (
                lambda value: value['calls'].pop(),
                lambda value: value['calls'][2].update(circuit='conditional'),
                lambda value: value['calls'][1].update(after=1),
                lambda value: value['calls'][0].update(standalone_proof='wrong.proof'),
                lambda value: value['calls'][0].update(transaction_proof_relationship='reused'),
                lambda value: value['calls'][0].update(positive_fee_dust_spends=0),
                lambda value: value['calls'][0].update(changed_binding_rejected=False),
                lambda value: value['calls'][0].update(changed_result_rejected=False),
                lambda value: value['calls'][0].update(changed_result_same_geometry=False),
                lambda value: value['calls'][0].update(strict_application='lenient'),
                lambda value: value['calls'][0].update(replay_refusal='accepted'),
                lambda value: value['calls'][0].update(replay_unchanged=False),
                lambda value: value.update(unselected_branch_proved=True),
                lambda value: value.update(prestate_setup_proved=True),
                lambda value: value.update(scope='generic')):
            changed = copy.deepcopy(base)
            edit(changed)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                auditor.validate_summary(changed)

    def test_locked_static_receipt_refuses_redirect_and_dust_change(self):
        with tempfile.TemporaryDirectory(prefix='unit-locked-static-') as temporary:
            root = Path(temporary).resolve(strict=True)
            static = root / 'static'
            static.mkdir()
            fixture = static / 'dust.bin'
            fixture.write_bytes(b'locked')
            locked = {'static_directory': str(static), 'package': 'midnight-ledger-v9'}
            receipt = {'ledger_static': dict(locked),
                       'dust_fixture_hashes': {str(fixture): auditor.sha(fixture)}}
            with (mock.patch.object(auditor, 'read_json', return_value={'packages': []}),
                  mock.patch.object(auditor.ledger_static, 'resolve', return_value=locked),
                  mock.patch.object(auditor, 'dust_fixture_inventory',
                                    return_value={str(fixture): auditor.sha(fixture)})):
                self.assertEqual(auditor.locked_static_receipt(receipt, root), static)
                changed = copy.deepcopy(receipt)
                changed['ledger_static']['static_directory'] = str(root / 'redirected')
                with self.assertRaisesRegex(ValueError, 'independently locked checkout'):
                    auditor.locked_static_receipt(changed, root)
                changed = copy.deepcopy(receipt)
                changed['dust_fixture_hashes'] = {}
                with self.assertRaisesRegex(ValueError, 'Dust fixture roster differs'):
                    auditor.locked_static_receipt(changed, root)

    def test_official_material_counterfeit_and_extra_parameter_refuse(self):
        with tempfile.TemporaryDirectory(prefix='unit-proof-material-') as temporary:
            cache = Path(temporary).resolve(strict=True)
            asset = cache / 'dust/10/spend.prover'
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b'asset')
            parameter = cache / 'bls_midnight_2p7'
            parameter.write_bytes(b'parameter')
            assets = (("dust/10/spend.prover", 5, auditor.sha(asset)),)
            parameters = ((7, 'bls_midnight_2p7', 9, auditor.sha(parameter)),)
            material = {'asset_count': 1, 'parameter_count': 1,
                        'assets': [{'name': assets[0][0], 'bytes': 5,
                                    'sha256': assets[0][2]}],
                        'parameters': [{'name': 'bls_midnight_2p7', 'k': 7, 'bytes': 9}]}
            pins = {'assets': assets, 'parameters': parameters, 'builtin_k': {}}
            receipts = {str(path): auditor.sha(path) for path in (asset, parameter)}
            auditor.official_material_roster(material, cache, **pins)
            auditor.material_rows(material, cache, receipts)
            asset.write_bytes(b'other')
            forged = copy.deepcopy(material)
            forged['assets'][0]['sha256'] = auditor.sha(asset)
            receipts[str(asset)] = auditor.sha(asset)
            auditor.material_rows(forged, cache, receipts)
            with self.assertRaisesRegex(ValueError, 'locked official proof material roster'):
                auditor.official_material_roster(forged, cache, **pins)
            extra = copy.deepcopy(material)
            extra['parameters'].append({'name': 'bls_midnight_2p8', 'k': 8, 'bytes': 1})
            extra['parameter_count'] = 2
            with self.assertRaisesRegex(ValueError, 'official proof material counts'):
                auditor.official_material_roster(extra, cache, **pins)

    def test_result_artifact_replay_and_distinct_proof_custody(self):
        with tempfile.TemporaryDirectory(prefix='unit-proof-results-') as temporary:
            root = Path(temporary).resolve(strict=True)
            result = summary()
            (root / 'unit-initializers-proof-result.json').write_text('{}')
            for index in range(4):
                stem = root / f'unit-initializers-{index}'
                for suffix in auditor.SUFFIXES:
                    payload = (b'a' * 7 if suffix == '.proof' else
                               b'b' * 8 if suffix == '-transaction.proof' else
                               b'c' * 9 if suffix == '-transaction.bin' else
                               b'ledger' + bytes([index]) if suffix in
                               ('-ledger-after.bin', '-ledger-replay.bin') else
                               b'x' + bytes([index, len(suffix)]))
                    Path(str(stem) + suffix).write_bytes(payload)
            # Reused proof bodies must not pass as four fresh proofs.
            with self.assertRaisesRegex(ValueError, 'eight distinct fresh'):
                auditor.result_artifacts(root, result)
            for index in range(4):
                stem = root / f'unit-initializers-{index}'
                Path(str(stem) + '.proof').write_bytes(bytes([index]) * 7)
                Path(str(stem) + '-transaction.proof').write_bytes(bytes([index + 4]) * 8)
            paths, count = auditor.result_artifacts(root, result)
            self.assertEqual((len(paths), count), (33, 8))
            (root / 'unit-initializers-0-ledger-replay.bin').write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'application/replay differ'):
                auditor.result_artifacts(root, result)

    def test_changed_program_refusal_requires_exact_mutation_and_no_outputs(self):
        with tempfile.TemporaryDirectory(prefix='unit-changed-program-') as temporary:
            output = Path(temporary).resolve(strict=True)
            generated = output / 'generated'
            actual = generated / 'contract/checked-programs'
            actual.mkdir(parents=True)
            negative = output / 'changed-program/contract/checked-programs'
            negative.mkdir(parents=True)
            ir = generated / 'contract/compact-rust-ir.json'
            ir.write_bytes(b'{}')
            (negative.parent / ir.name).write_bytes(ir.read_bytes())
            for index in range(15):
                body = f'{{"index":{index}}}'.encode()
                (actual / f'program-{index}.json').write_bytes(body)
                (negative / f'program-{index}.json').write_bytes(
                    body + (b' ' if index == 0 else b''))
            (output / 'changed-program.stderr').write_text(
                'Unit initializer checked-program bytes differ')
            receipt = {'changed_program_refusal':
                       {'exit_code': 1, 'before_keys_or_state': True}}
            auditor.changed_program_refusal(generated, output, receipt)
            (negative / 'program-1.json').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'did not refuse before keys/state'):
                auditor.changed_program_refusal(generated, output, receipt)
            (negative / 'program-1.json').write_bytes(b'{"index":1}')
            (negative.parent.parent / 'keys').mkdir()
            with self.assertRaisesRegex(ValueError, 'did not refuse before keys/state'):
                auditor.changed_program_refusal(generated, output, receipt)


if __name__ == '__main__':
    unittest.main()
