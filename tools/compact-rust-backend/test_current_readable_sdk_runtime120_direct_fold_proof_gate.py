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

"""Unarmed direct Fold proof grant contract and refusal tests."""

import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_extended_sources_direct_fold_proof_runtime120 as helper
import current_readable_sdk_runtime120_direct_fold_proof_derivation as derivation
import current_readable_sdk_runtime120_direct_fold_proof_gate as gate
import current_readable_sdk_runtime120_direct_fold_proof_preflight as preflight
import current_readable_sdk_runtime120_proof_grant_core as core


class DirectFoldProofGrantTests(unittest.TestCase):
    def test_signed_owner_pins_survive_admitted_sdk_environment(self):
        with patch.dict(os.environ, {
                'COMPACT_EXTENDED_READABLE_SDK_PROFILE': helper.PROFILE}):
            pins = preflight._owner_pins()
        self.assertEqual(set(pins), set(helper.CASES))
        self.assertTrue(all(len(pins[case]['originalGoldens']) == 5
                            for case in helper.CASES))

    def test_bytecode_rejected_before_local_imports(self):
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
            (Path(directory) / 'argparse.py').write_text(
                "raise RuntimeError('SHADOW_ARGPARSE_RAN')\n")
            refused = subprocess.run(
                [sys.executable, '-B', str(copied), '--help'],
                capture_output=True, text=True, timeout=10,
                env={**os.environ, 'PYTHONPYCACHEPREFIX': ''})
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn('requires pycache_prefix=/dev/null', refused.stderr)
            self.assertNotIn('SHADOW_ARGPARSE_RAN', refused.stderr)

    def test_fixed_ten_owner_profile_geometry_and_material(self):
        self.assertEqual(gate.CASE, 'direct-fold')
        self.assertEqual(gate.PROFILE, helper.PROFILE)
        self.assertEqual(gate.PROOF_EPOCH, helper.PROOF_EPOCH)
        self.assertEqual(gate.BUILD_SCHEMA,
                         'compact-runtime120-direct-fold-build-admission/v1')
        self.assertEqual(gate.RUNNER_SCHEMA,
                         'compact-runtime120-direct-fold-runner-admission/v1')
        self.assertEqual(set(gate.MODES),
                         {'material', *(f'fold-{case}' for case in helper.CASES),
                          *(f'verify-{case}' for case in helper.CASES)})
        self.assertEqual(gate.MODES['material'], ('generated',))
        self.assertNotEqual(gate.GRANT, gate.primitives.MAP_GRANT)
        self.assertTrue(all(key.startswith('RUNTIME120_DIRECT_FOLD_PROOF_')
                            for key in gate.ENV))
        self.assertEqual(preflight.MIN_FREE_BYTES, 50 * 1024 ** 3)
        self.assertEqual(preflight.MAX_SECONDS, 10800)
        self.assertEqual(set(preflight.K_SHA256), {6, 7, 8})
        self.assertEqual(list(preflight.EXPECTED_GEOMETRY), list(helper.CASES))
        self.assertEqual(sum(map(len, preflight.EXPECTED_CALLS.values())), 11)
        self.assertEqual(len(preflight._owner_pins()), 10)
        self.assertIn('proofGrantCore', preflight._source_paths())
        self.assertIn('proofAuditor', preflight._source_paths())
        self.assertEqual(derivation.inspect_unarmed({})['expectedCommands'], 64)

    def test_original_receipt_requires_full_unfiltered_proof_family(self):
        head = 'a' * 40
        observed = {
            'format': 'compact-direct-fold-proof-gate/v2', 'status': 'passed',
            'source_head': head, 'source_dirty_paths': [],
            'selected_cases': list(helper.CASES),
            'complete_selected_family': True,
            'constructor_execution_proved': False,
            'full_integration_acceptance': 'OPEN',
            'commands': [{} for _ in range(64)],
            'models': preflight.EXPECTED_GEOMETRY,
            'keygen': {case: {'mode': 'fresh direct native', 'circuit': 'run',
                             **preflight.EXPECTED_GEOMETRY[case]}
                       for case in helper.CASES},
            'changed_ir_refusals': {
                case: {'before_keys_or_state': True} for case in helper.CASES},
            'proof_results': {
                case: {'status': 'passed', 'case': case,
                       'calls': [{'expected': expected,
                                  'strict_application': 'default',
                                  'replay_refusal': 'IntentAlreadyExists',
                                  'replay_unchanged': True}
                                 for expected in preflight.EXPECTED_CALLS[case]]}
                for case in helper.CASES},
        }
        gate.check_checker_receipt(observed, head)
        for alter in (
                lambda row: row.update(complete_selected_family=False),
                lambda row: row['selected_cases'].pop(),
                lambda row: row['commands'].pop(),
                lambda row: row['proof_results']['inline-branch']['calls'].pop(),
                lambda row: row['changed_ir_refusals']['single'].update(
                    before_keys_or_state=False),
                lambda row: row['proof_results']['captured']['calls'][0].update(
                    replay_unchanged=False)):
            candidate = copy.deepcopy(observed)
            alter(candidate)
            with self.assertRaisesRegex(ValueError, 'receipt differs'):
                gate.check_checker_receipt(candidate, head)

    def test_no_grant_and_other_owner_sources_refuse_before_output(self):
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
        other = gate.ROOT / 'examples/rust_backend/constant_vector_projection.compact'
        with patch.object(helper, '_capability', return_value={'case': gate.CASE}):
            with self.assertRaisesRegex(ValueError, 'only ten signed'):
                helper.source(other)
        for marker in ('RUNTIME120_MAP_PROOF_GO',
                       'RUNTIME120_LITERAL_VECTOR_PROOF_GO',
                       'RUNTIME120_VALUED_VECTOR_PROOF_GO'):
            with patch.dict(os.environ, {marker: '/absent'}, clear=True):
                with self.assertRaisesRegex(ValueError, 'another SDK grant'):
                    helper.inspect_unarmed()

    def test_capability_limited_source_selection_covers_all_ten(self):
        with patch.object(helper, '_capability', return_value={'case': gate.CASE}):
            environment = {}
            self.assertEqual(
                helper.current_environment(
                    environment, readable_sdk=True,
                    readable_profile=helper.PROFILE), helper.PROOF_EPOCH)
            self.assertEqual(environment[helper.PROOF_MARKER], helper.PROOF_EPOCH)
            self.assertEqual(
                environment['COMPACT_EXTENDED_READABLE_SDK_PROFILE'],
                helper.PROFILE)
            for case in helper.CASES:
                original = (gate.ROOT / 'examples/rust_backend/direct_fold'
                            / f'{case}.compact')
                selected = helper.source(original)
                self.assertEqual(
                    selected.relative_to(gate.ROOT).as_posix(),
                    ('tools/compact-rust-backend/tests/strict-field-successors/'
                     'api-followup/examples/rust_backend/direct_fold/'
                     f'{case}.compact'))
                golden_root, programs = helper.goldens(
                    selected, readable_sdk=True, readable_profile=helper.PROFILE)
                self.assertTrue((golden_root / 'source-ir.json').is_file())
                self.assertEqual({p.name for p in programs.iterdir()},
                                 {'program-0.json'})
            source_inputs = helper.inputs(readable_sdk=True,
                                          readable_profile=helper.PROFILE)
            names = {p.relative_to(gate.ROOT).as_posix()
                     for p in source_inputs if p.is_relative_to(gate.ROOT)}
            self.assertIn(gate.CODE, names)
            self.assertIn(derivation.DERIVED['path'], names)
            self.assertEqual(len(source_inputs), len(set(source_inputs)))

    def test_invalid_authority_go_and_claim_do_not_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve(strict=True)
            authority = directory / 'authority.json'
            authority.write_text('{}\n')
            authority.chmod(0o600)
            before = sorted(p.name for p in directory.iterdir())
            for call in (
                    lambda: gate.inspect_unsigned(authority, directory / 'missing-preflight'),
                    lambda: gate.verify_build_grant(
                        authority, directory / 'missing-preflight',
                        directory / 'missing-go', directory / 'claim'),
                    lambda: gate.verify_runner_grant(
                        authority, directory / 'missing-preflight',
                        directory / 'missing-go', directory / 'claim',
                        'fold-single', directory / 'generated/single'),
                    lambda: gate.execute(authority, directory / 'missing-preflight',
                                         directory / 'missing-go')):
                with self.assertRaises((ValueError, OSError)):
                    call()
            self.assertEqual(sorted(p.name for p in directory.iterdir()), before)

    def test_signed_go_expiry_wrong_case_and_reuse_refuse(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve(strict=True)
            output = directory / 'proof-output'
            claim = directory / 'proof-output.go.claim'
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
                 patch.object(gate, 'authority',
                              return_value=(receipt, preflight_pin)):
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=201)
                go['case'] = 'constant-valued-vector-indices'
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=150)
                go['case'] = gate.CASE
                claim.write_text('spent\n')
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=150)

    def test_runner_modes_and_roots_are_per_case(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary).resolve(strict=True) / 'proof'
            claim = output.with_name('proof.go.claim')
            admission = {'claim': str(claim), 'sourceHead': 'a' * 40,
                         'authority': {'sha256': 'b' * 64},
                         'preflight': {'sha256': 'c' * 64},
                         'go': {'sha256': 'd' * 64}}
            with patch.object(core, 'inspect_signed', return_value=admission), \
                 patch.object(core, 'claimed_child',
                              return_value=({}, {'sha256': 'e' * 64}, {})), \
                 patch.object(gate, 'checked_receipt',
                              return_value=({'plan': {'output': str(output)}}, {})):
                row = gate.verify_runner_grant(
                    '/a', '/p', '/g', str(claim), 'fold-single',
                    str(output / 'changed-ir-single'))
                self.assertEqual(row['mode'], 'fold-single')
                for mode, path in (
                        ('verify-single', output / 'changed-ir-single'),
                        ('material', output / 'generated/single'),
                        ('fold-single', output / 'generated/captured'),
                        ('fold-single', output / 'changed-ir-captured')):
                    with self.assertRaisesRegex(ValueError, 'root differs'):
                        gate.verify_runner_grant('/a', '/p', '/g', str(claim),
                                                 mode, str(path))
                with self.assertRaisesRegex(ValueError, 'unknown proof runner mode'):
                    gate.verify_runner_grant('/a', '/p', '/g', str(claim),
                                             'valued-vector',
                                             str(output / 'generated/single'))


if __name__ == '__main__':
    unittest.main()
