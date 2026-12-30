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

"""Fixed Unit proof grant and original owner refusal controls."""

import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_extended_sources_unit_proof_runtime120 as helper
import current_readable_sdk_runtime120_unit_proof_gate as gate
import current_readable_sdk_runtime120_unit_proof_preflight as preflight


def passed_receipt():
    calls = [('conditional', 5, 1), ('conditional', 6, 2),
             ('statement_field', 5, 1), ('statement_field', 6, 2)]
    selected = ('conditional', 'statement_field')
    return {
        'format': 'compact-unit-mutation-initializers-proof-gate/v3',
        'status': 'passed', 'source_head': 'a' * 40, 'source_dirty': False,
        'constructor_execution_proved': False, 'full_integration_acceptance': 'OPEN',
        'scope': 'four source-bound return/statement call proofs and independently proved default-strict funded local transactions',
        'commands': [{} for _ in range(23)],
        'models': {name: {'k': k, 'rows': rows, 'selected': name in selected}
                   for name, (k, rows) in preflight.GEOMETRY.items()},
        'keygen': [{'mode': 'fresh direct native', 'circuit': name,
                    'k': preflight.GEOMETRY[name][0], 'rows': preflight.GEOMETRY[name][1]}
                   for name in selected],
        'changed_ir_refusal': {'exit_code': 1, 'before_keys_or_state': True},
        'changed_program_refusal': {'exit_code': 1, 'before_keys_or_state': True},
        'proof_result': {
            'format': 'compact-unit-mutation-initializers-proof/v3',
            'status': 'passed',
            'scope': 'four fresh selected return/statement Unit-initializer Set insert functional-derived proofs and independently proved funded default-strict local transactions',
            'constructor_execution_proved': False,
            'prestate_setup_proved': False, 'all_exports_proved': False,
            'unselected_branch_proved': False,
            'calls': [{'circuit': circuit, 'key': key, 'before': 1, 'after': after,
                       'strict_application': 'default',
                       'proof_bytes': 100, 'transaction_bytes': 2000,
                       'transaction_proof_bytes': 3000,
                       'transaction_proof_version': 3,
                       'positive_fee_dust_spends': 1,
                       'standalone_proof': f'unit-initializers-{index}.proof',
                       'applied_transaction': f'unit-initializers-{index}-transaction.bin',
                       'transaction_proof_relationship': 'independently proved',
                       'changed_result_same_geometry': True,
                       'replay_refusal': 'IntentAlreadyExists',
                       'replay_unchanged': True,
                       'changed_binding_rejected': True,
                       'changed_result_rejected': True}
                      for index, (circuit, key, after) in enumerate(calls)]},
    }


class UnitProofGateTests(unittest.TestCase):
    def test_owner_and_rust_admission_are_distinct(self):
        self.assertEqual(gate.CASE, 'unit-mutation-initializers')
        self.assertEqual(gate.PROFILE, helper.PROFILE)
        self.assertEqual(gate.PROOF_EPOCH, helper.PROOF_EPOCH)
        self.assertEqual(gate.MODES, {'unit': ('generated', 'changed-ir', 'changed-program'),
                                      'verify': ('generated',), 'material': ('generated',)})
        self.assertEqual(len(preflight.GEOMETRY), 13)
        self.assertEqual(preflight.GEOMETRY['conditional'], (7, 61))
        self.assertEqual(preflight.GEOMETRY['statement_field'], (7, 61))
        self.assertEqual(len(preflight._owner_pins()['originalGoldens']), 17)
        self.assertIn('proofAuditor', preflight._source_paths())
        build = (gate.ROOT / 'tools/compact-rust-proof-smoke/build.rs').read_text()
        runner = (gate.ROOT / 'tools/compact-rust-proof-smoke/src/current_extended.rs').read_text()
        self.assertEqual(build.count('"' + gate.BUILD_SCHEMA + '"'), 1)
        self.assertEqual(runner.count('"' + gate.RUNNER_SCHEMA + '"'), 1)
        self.assertIn('verify_unit_proof_runner_grant(&mode, &requested_root, &generated)', runner)
        self.assertIn('cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_GATE=', build)

    def test_bytecode_refused_before_imports(self):
        path = gate.ROOT / gate.CODE
        blocked = subprocess.run([sys.executable, '-B', str(path), '--help'],
                                 capture_output=True, text=True, timeout=10,
                                 env={**os.environ, 'PYTHONPYCACHEPREFIX': ''})
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn('requires pycache_prefix=/dev/null', blocked.stderr)
        admitted = subprocess.run([sys.executable, '-B', '-X',
                                   'pycache_prefix=/dev/null', str(path), '--help'],
                                  capture_output=True, text=True, timeout=10)
        self.assertEqual(admitted.returncode, 0, admitted.stderr)

    def test_original_receipt_and_each_refusal(self):
        gate.check_checker_receipt(passed_receipt(), 'a' * 40)
        mutations = (
            lambda row: row.update(source_dirty=True),
            lambda row: row['commands'].pop(),
            lambda row: row['models']['statement_field'].update(rows=62),
            lambda row: row['keygen'][0].update(k=8),
            lambda row: row['proof_result']['calls'].pop(),
            lambda row: row['proof_result']['calls'][0].update(replay_unchanged=False),
            lambda row: row['changed_ir_refusal'].update(before_keys_or_state=False),
            lambda row: row['changed_program_refusal'].update(before_keys_or_state=False),
        )
        for mutation in mutations:
            body = copy.deepcopy(passed_receipt())
            mutation(body)
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, 'receipt differs'):
                gate.check_checker_receipt(body, 'a' * 40)

    def test_no_grant_refuses_before_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve(strict=True)
            authority = directory / 'authority.json'
            authority.write_text('{}\n')
            authority.chmod(0o600)
            before = sorted(p.name for p in directory.iterdir())
            for call in (
                    lambda: gate.inspect_unsigned(authority, directory / 'missing-preflight'),
                    lambda: gate.verify_build_grant(authority, directory / 'missing-preflight',
                                                    directory / 'missing-go', directory / 'claim'),
                    lambda: gate.verify_runner_grant(authority, directory / 'missing-preflight',
                                                     directory / 'missing-go', directory / 'claim',
                                                     'unit', directory / 'generated'),
                    lambda: gate.execute(authority, directory / 'missing-preflight',
                                         directory / 'missing-go')):
                with self.assertRaises((ValueError, OSError)):
                    call()
            self.assertEqual(sorted(p.name for p in directory.iterdir()), before)

    def test_cross_owner_selector_refused_before_tool_use(self):
        with patch.dict(os.environ, {'RUNTIME120_TUPLE_PROOF_GO': '/absent'}, clear=True), \
             patch('platform.system', return_value='Darwin'), \
             patch('platform.machine', return_value='arm64'):
            with self.assertRaisesRegex(ValueError, 'mixed proof selector'):
                preflight.snapshot('/absent/compiler', '/absent/recipe',
                                   '/absent/zkir', '/absent/params',
                                   '/absent/output', '/absent/target')
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'locked Unit k7 parameter differs'):
                preflight.verified_k7(Path(directory).resolve(strict=True))


if __name__ == '__main__':
    unittest.main()
