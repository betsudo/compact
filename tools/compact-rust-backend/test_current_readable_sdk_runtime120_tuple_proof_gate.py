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

"""Source and refusal checks for the distinct one-use Tuple proof grant."""

import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_extended_sources_tuple_proof_runtime120 as helper
import current_readable_sdk_runtime120_tuple_proof_gate as gate
import current_readable_sdk_runtime120_tuple_proof_preflight as preflight
import current_readable_sdk_runtime120_proof_grant_core as core


def passed_receipt():
    geometry = {'checked_first': (9, 99), 'checked_second': (9, 99),
                'explicit': (7, 83), 'folded': (7, 99),
                'inferred': (7, 83), 'mixed': (7, 83),
                'nested': (7, 101), 'ordered': (7, 73)}
    selected = ('inferred', 'mixed', 'folded')
    calls = [('inferred', 5, 1), ('inferred', 6, 2),
             ('mixed', 6, 2), ('folded', 0, 2)]
    return {
        'format': 'compact-tuple-return-wrappers-proof-gate/v3',
        'status': 'passed', 'source_head': 'a' * 40, 'source_dirty': False,
        'constructor_execution_proved': False, 'full_integration_acceptance': 'OPEN',
        'scope': 'four source-bound inferred/mixed/Fold functional-derived call proofs and default-strict funded local transactions',
        'commands': [{} for _ in range(19)],
        'models': {name: {'k': k, 'rows': rows, 'selected': name in selected}
                   for name, (k, rows) in geometry.items()},
        'keygen': [{'mode': 'fresh direct native', 'circuit': name,
                    'k': geometry[name][0], 'rows': geometry[name][1]}
                   for name in selected],
        'changed_ir_refusal': {'exit_code': 1, 'before_keys_or_state': True},
        'proof_result': {
            'format': 'compact-tuple-return-wrappers-proof/v3',
            'status': 'passed',
            'scope': 'four fresh selected inferred/mixed/Fold tuple call proofs and funded default-strict local transactions; Fold input [1,0]',
            'constructor_execution_proved': False,
            'inferred_false_branch_proved': False,
            'mixed_false_branch_proved': False,
            'calls': [{'circuit': circuit, 'key': key, 'before': 1, 'after': after,
                       'strict_application': 'default',
                       'proof_bytes': 100, 'transaction_proof_bytes': 3000,
                       'transaction_proof_version': 3,
                       'positive_fee_dust_spends': 1,
                       'output_type': 'uint8_field' if circuit == 'mixed' else 'field_field',
                       'fold_input': [1, 0] if circuit == 'folded' else None,
                       'changed_result_components_rejected': [0, 1],
                       'changed_result_same_geometry': True,
                       'replay_refusal': 'IntentAlreadyExists',
                       'replay_unchanged': True,
                       'changed_binding_rejected': True,
                       'changed_result_rejected': True}
                      for circuit, key, after in calls]},
    }


class TupleProofGateTests(unittest.TestCase):
    def test_rust_build_and_runner_accept_exact_tuple_gate_schemas(self):
        build = (gate.ROOT / 'tools/compact-rust-proof-smoke/build.rs').read_text()
        runner = (gate.ROOT / 'tools/compact-rust-proof-smoke/src/current_extended.rs').read_text()
        self.assertEqual(build.count('"' + gate.BUILD_SCHEMA + '"'), 1)
        self.assertEqual(runner.count('"' + gate.RUNNER_SCHEMA + '"'), 1)
        self.assertIn('cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_GATE=', build)
        self.assertIn('verify_tuple_proof_runner_grant(&mode, &requested_root, &generated)', runner)

    def test_profile_owner_geometry_and_modes_are_distinct(self):
        self.assertEqual(gate.CASE, 'tuple-return-wrappers')
        self.assertEqual(gate.PROFILE, helper.PROFILE)
        self.assertEqual(gate.PROOF_EPOCH, helper.PROOF_EPOCH)
        self.assertEqual(gate.BUILD_SCHEMA, 'compact-runtime120-tuple-return-wrappers-build-admission/v1')
        self.assertEqual(gate.RUNNER_SCHEMA, 'compact-runtime120-tuple-return-wrappers-runner-admission/v1')
        self.assertEqual(gate.MODES, {'tuple': ('generated', 'changed-ir'),
                                      'verify': ('generated',), 'material': ('generated',)})
        self.assertEqual(set(preflight._owner_pins()),
                         {'originalSource', 'readableSource', 'originalGoldens'})
        self.assertEqual(len(preflight._owner_pins()['originalGoldens']), 10)
        self.assertEqual(preflight.K7_SHA256,
                         'e82ae890c080188355f37feaffe91372584cd810615082d9143d4dec0453fd9d')
        self.assertEqual(preflight.MIN_FREE_BYTES, 50 * 1024 ** 3)
        self.assertEqual(preflight.MAX_SECONDS, 10800)
        self.assertIn('proofAuditor', preflight._source_paths())

    def test_bytecode_rejected_before_imports(self):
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
        with tempfile.TemporaryDirectory() as directory:
            copied = Path(directory) / path.name
            copied.write_bytes(path.read_bytes())
            (Path(directory) / 'argparse.py').write_text("raise RuntimeError('SHADOW_RAN')\n")
            refused = subprocess.run([sys.executable, '-B', str(copied), '--help'],
                                     capture_output=True, text=True, timeout=10,
                                     env={**os.environ, 'PYTHONPYCACHEPREFIX': ''})
            self.assertIn('requires pycache_prefix=/dev/null', refused.stderr)
            self.assertNotIn('SHADOW_RAN', refused.stderr)

    def test_original_complete_receipt_and_mutations(self):
        gate.check_checker_receipt(passed_receipt(), 'a' * 40)
        for mutation in (
                lambda row: row.update(source_dirty=True),
                lambda row: row['commands'].pop(),
                lambda row: row['models']['inferred'].update(rows=62),
                lambda row: row['keygen'][0].update(k=8),
                lambda row: row['proof_result']['calls'].pop(),
                lambda row: row['proof_result']['calls'][0].update(replay_unchanged=False),
                lambda row: row['changed_ir_refusal'].update(before_keys_or_state=False)):
            body = copy.deepcopy(passed_receipt())
            mutation(body)
            with self.assertRaisesRegex(ValueError, 'receipt differs'):
                gate.check_checker_receipt(body, 'a' * 40)

    def test_no_grant_and_cross_owner_refuse(self):
        with patch.dict(os.environ, {}, clear=True):
            for call in (
                    lambda: helper.readable_sdk_profile(True, helper.PROFILE),
                    lambda: helper.source('/absent/source'),
                    lambda: helper.goldens('/absent/source', readable_sdk=True,
                                           readable_profile=helper.PROFILE),
                    lambda: helper.inputs(readable_sdk=True,
                                          readable_profile=helper.PROFILE)):
                with self.assertRaisesRegex(ValueError, 'separate signed one-use'):
                    call()
        for marker in ('RUNTIME120_MAP_PROOF_GO', 'RUNTIME120_LITERAL_VECTOR_PROOF_GO',
                       'RUNTIME120_VALUED_VECTOR_PROOF_GO', 'RUNTIME120_DIRECT_FOLD_PROOF_GO',
                       'RUNTIME120_FIELD_PROOF_GO'):
            with patch.dict(os.environ, {marker: '/absent'}, clear=True):
                with self.assertRaisesRegex(ValueError, 'cross-proof grant'):
                    helper.inspect_unarmed()
        for module in ('current_extended_sources_proof_runtime120',
                       'current_extended_sources_literal_vector_proof_runtime120',
                       'current_extended_sources_valued_vector_proof_runtime120',
                       'current_extended_sources_direct_fold_proof_runtime120',
                       'current_extended_sources_field_proof_runtime120'):
            imported = __import__(module)
            with self.subTest(module=module), patch.dict(
                    os.environ, {'RUNTIME120_TUPLE_PROOF_GO': '/absent'}, clear=True):
                with self.assertRaises(ValueError):
                    imported.inspect_unarmed()

    def test_wrong_authority_go_claim_and_root_refuse_before_output(self):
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
                                                     'tuple', directory / 'generated'),
                    lambda: gate.execute(authority, directory / 'missing-preflight',
                                         directory / 'missing-go')):
                with self.assertRaises((ValueError, OSError)):
                    call()
            self.assertEqual(sorted(p.name for p in directory.iterdir()), before)
            output = directory / 'proof'
            claim = output.with_name('proof.go.claim')
            admission = {'claim': str(claim), 'sourceHead': 'a' * 40,
                         'authority': {'sha256': 'b' * 64},
                         'preflight': {'sha256': 'c' * 64}, 'go': {'sha256': 'd' * 64}}
            with patch.object(core, 'inspect_signed', return_value=admission), \
                 patch.object(core, 'claimed_child', return_value=({}, {'sha256': 'e' * 64}, {})), \
                 patch.object(gate, 'checked_receipt',
                              return_value=({'plan': {'output': str(output)}}, {})):
                gate.verify_runner_grant('/a', '/p', '/g', str(claim),
                                         'tuple', str(output / 'changed-ir'))
                for mode, path in (('verify', output / 'changed-ir'),
                                   ('tuple', output / 'generated/other'),
                                   ('material', output / 'changed-ir')):
                    with self.assertRaisesRegex(ValueError, 'root differs'):
                        gate.verify_runner_grant('/a', '/p', '/g', str(claim), mode, str(path))
                with self.assertRaisesRegex(ValueError, 'unknown proof runner mode'):
                    gate.verify_runner_grant('/a', '/p', '/g', str(claim),
                                             'fold-single', str(output / 'generated'))

    def test_signed_go_expiry_wrong_owner_and_reuse_refuse(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve(strict=True)
            output = directory / 'proof'
            claim = directory / 'proof.go.claim'
            receipt = {'source': {'head': 'a' * 40},
                       'plan': {'output': str(output)}}
            authority_pin = {'sha256': 'b' * 64}
            preflight_pin = {'sha256': 'c' * 64}
            go = {'schema': gate.GO_SCHEMA, 'grant': gate.GRANT,
                  'platform': gate.PLATFORM, 'case': gate.CASE,
                  'authoritySHA256': authority_pin['sha256'],
                  'preflightSHA256': preflight_pin['sha256'],
                  'sourceHead': 'a' * 40, 'output': str(output),
                  'claim': str(claim), 'nonce': 'd' * 32,
                  'issuedAt': 100, 'expiresAt': 200, 'maxSeconds': 100}

            def signed(path):
                return (({}, authority_pin, {}) if path == 'authority'
                        else (go, {'sha256': 'e' * 64}, {}))

            with patch.object(core, 'signed', side_effect=signed), \
                 patch.object(gate, 'authority', return_value=(receipt, preflight_pin)):
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=201)
                go['case'] = 'direct-fold'
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=150)
                go['case'] = gate.CASE
                claim.write_text('spent\n')
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=150)

    def test_preflight_refuses_foreign_selector_before_tool_use(self):
        with patch.dict(os.environ, {'RUNTIME120_DIRECT_FOLD_PROOF_GO': '/absent'}, clear=True), \
             patch('platform.system', return_value='Darwin'), \
             patch('platform.machine', return_value='arm64'):
            with self.assertRaisesRegex(ValueError, 'mixed proof selector'):
                preflight.snapshot('/absent/compiler', '/absent/recipe',
                                   '/absent/zkir', '/absent/params',
                                   '/absent/output', '/absent/target')
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'locked Tuple k7 parameter differs'):
                preflight.verified_k7(Path(directory).resolve(strict=True))


if __name__ == '__main__':
    unittest.main()
