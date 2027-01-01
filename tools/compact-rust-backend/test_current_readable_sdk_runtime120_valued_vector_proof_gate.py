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

"""Source/refusal checks for the valued-index signed proof grant."""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_extended_sources_valued_vector_proof_runtime120 as helper
import current_readable_sdk_runtime120_valued_vector_proof_gate as gate
import current_readable_sdk_runtime120_valued_vector_proof_preflight as preflight
import current_readable_sdk_runtime120_proof_grant_core as core


class ValuedVectorProofGrantTests(unittest.TestCase):
    def test_cli_requires_unreadable_bytecode_prefix(self):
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
        with tempfile.TemporaryDirectory() as root:
            copied = Path(root) / path.name
            copied.write_bytes(path.read_bytes())
            shadow = Path(root) / 'argparse.py'
            shadow.write_text("raise RuntimeError('SHADOW_ARGPARSE_RAN')\n")
            refused = subprocess.run(
                [sys.executable, '-B', str(copied), '--help'],
                capture_output=True, text=True, timeout=10,
                env={**os.environ, 'PYTHONPYCACHEPREFIX': ''})
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn('requires pycache_prefix=/dev/null', refused.stderr)
            self.assertNotIn('SHADOW_ARGPARSE_RAN', refused.stderr)

    def test_static_case_and_source_closure(self):
        self.assertEqual(gate.CASE, 'constant-valued-vector-indices')
        self.assertEqual(gate.PROFILE, helper.PROFILE)
        self.assertEqual(gate.BUILD_SCHEMA,
                         'compact-runtime120-valued-vector-build-admission/v1')
        self.assertEqual(gate.RUNNER_SCHEMA,
                         'compact-runtime120-valued-vector-runner-admission/v1')
        self.assertEqual(set(gate.MODES), {'valued-vector', 'material', 'verify'})
        self.assertNotIn('literal-vector', gate.MODES)
        self.assertNotEqual(gate.GRANT, gate.primitives.MAP_GRANT)
        self.assertNotEqual(gate.GRANT, preflight.source_helper.PROFILE)
        self.assertTrue(all(key.startswith('RUNTIME120_VALUED_VECTOR_PROOF_')
                            for key in gate.ENV))
        paths = preflight._source_paths()
        self.assertIn('proofGrantCore', paths)
        self.assertIn('proofAuditor', paths)
        self.assertEqual(paths['proofAuditor']['sha256'],
                         '93fb66b81f83711be02d6e2bdbaf231f1f52ac5fdd4b000d0db377dd4a14ab73')
        self.assertEqual(len(preflight._owner_pins()['originalGoldens']), 7)

    def test_original_valued_result_requires_both_funded_calls_and_refusals(self):
        fixture = (gate.ROOT / 'tools/compact-rust-backend/tests/'
                   'runtime120-valued-vector-auditor/'
                   'legacy-pr831-valued-vector-proof-result.json')
        original = json.loads(fixture.read_text())
        head = 'a' * 40
        observed = {'status': 'passed', 'source_head': head,
                    'source_dirty': False, 'source_label': gate.CASE,
                    'selector': '--constant-valued-vector-indices',
                    'keygen': {'mode': 'fresh direct native v3',
                               'circuit': 'witnessed', 'k': 7, 'rows': 71},
                    'proof_result': original,
                    'changed_ir_refusal': {'before_keys_or_state': True},
                    'changed_index_refusal': {'before_keys_or_state': True},
                    'changed_program_refusal': {'before_keys_or_state': True}}
        gate.check_checker_receipt(observed, head)
        for changed in (
                lambda row: row['proof_result']['calls'][0].update(expected=17),
                lambda row: row.update(selector='--constant-vector-projection'),
                lambda row: row['changed_index_refusal'].update(
                    before_keys_or_state=False)):
            candidate = copy.deepcopy(observed)
            changed(candidate)
            with self.assertRaisesRegex(ValueError, 'receipt differs'):
                gate.check_checker_receipt(candidate, head)

    def test_unarmed_and_literal_source_refuse_before_output(self):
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
        literal = gate.ROOT / 'examples/rust_backend/constant_vector_projection.compact'
        with patch.object(helper, '_capability', return_value={'case': gate.CASE}):
            with self.assertRaisesRegex(ValueError, 'only signed valued Vector proof source'):
                helper.source(literal)
        with patch.dict(os.environ, {'RUNTIME120_MAP_PROOF_GO': '/absent'}, clear=True):
            with self.assertRaisesRegex(ValueError, 'another SDK grant'):
                helper.inspect_unarmed()
        with patch.dict(os.environ, {'RUNTIME120_LITERAL_VECTOR_PROOF_GO': '/absent'}, clear=True):
            with self.assertRaisesRegex(ValueError, 'another SDK grant'):
                helper.inspect_unarmed()

    def test_invalid_authority_go_and_claim_do_not_launch(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root).resolve(strict=True)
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
                                                 'valued-vector', directory / 'generated'),
                lambda: gate.execute(authority, directory / 'missing-preflight',
                                     directory / 'missing-go')):
                with self.assertRaises((ValueError, OSError)):
                    call()
            self.assertEqual(sorted(p.name for p in directory.iterdir()), before)

    def test_go_expiry_reuse_and_wrong_case_refuse(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root).resolve(strict=True)
            output = directory / 'proof-output'
            claim = directory / 'proof-output.go.claim'
            receipt = {'source': {'head': 'a' * 40}, 'plan': {'output': str(output)}}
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
                go['case'] = 'literal-vector-projection'
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=150)
                go['case'] = gate.CASE
                claim.write_text('spent\n')
                with self.assertRaisesRegex(ValueError, 'signed proof GO or claim differs'):
                    gate.inspect_signed('authority', 'preflight', 'go', now=150)

    def test_runner_mode_and_root_are_finite(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root).resolve(strict=True) / 'proof'
            claim = output.with_name('proof.go.claim')
            admission = {'claim': str(claim), 'sourceHead': 'a' * 40,
                         'authority': {'sha256': 'b' * 64},
                         'preflight': {'sha256': 'c' * 64},
                         'go': {'sha256': 'd' * 64}}
            with patch.object(core, 'inspect_signed', return_value=admission), \
                 patch.object(core, 'claimed_child', return_value=(
                     {}, {'sha256': 'e' * 64}, {})), \
                 patch.object(gate, 'checked_receipt', return_value=(
                     {'plan': {'output': str(output)}}, {})):
                row = gate.verify_runner_grant(
                    '/abs/a', '/abs/p', '/abs/g', str(claim),
                    'valued-vector', str(output / 'changed-index'))
                self.assertEqual(row['schema'], gate.RUNNER_SCHEMA)
                self.assertEqual(row['mode'], 'valued-vector')
                self.assertEqual(row['generated'], str(output / 'changed-index'))
                for mode, path in (
                    ('verify', output / 'changed-index'),
                    ('material', output / 'changed-program'),
                    ('valued-vector', output / 'unrelated')):
                    with self.assertRaisesRegex(ValueError, 'root differs'):
                        gate.verify_runner_grant('/a', '/p', '/g', str(claim),
                                                 mode, str(path))
                with self.assertRaisesRegex(ValueError, 'unknown proof runner mode'):
                    gate.verify_runner_grant('/a', '/p', '/g', str(claim),
                                             'literal-vector', str(output / 'generated'))


if __name__ == '__main__':
    unittest.main()
