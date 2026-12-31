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
"""Bounded synthetic tests for the separate PR841 native CI capability."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import pr841_runtime120_ci_entry as gate


class CaseRosterTests(unittest.TestCase):
    def test_exact_seven_each_and_original_checker_arguments(self):
        self.assertEqual(len(gate.SDK), 7)
        self.assertEqual(len(gate.PROOF), 7)
        self.assertEqual(set(gate.SDK) - {'constant-vector-projection'},
                         set(gate.PROOF) - {'literal-vector-projection'})
        self.assertEqual(gate.case_seconds('sdk', 'direct-fold'), 3600)
        self.assertEqual(gate.case_seconds('proof', 'field-return-wrappers'), 5400)
        self.assertEqual(gate.case_seconds('proof', 'direct-fold'), 10800)
        base = Path('/tmp/pr841-synthetic-output')
        sdk = gate.checker_argv('sdk', 'constant-valued-vector-indices',
                                '/tmp/compactc', base, Path('/tmp/target'),
                                '/tmp/runtime')
        self.assertEqual(sdk[sdk.index('--source') + 1],
                         'examples/rust_backend/constant_valued_vector_indices.compact')
        self.assertEqual(sdk[sdk.index('--report') + 1], str(base) + '.json')
        proof = gate.checker_argv('proof', 'constant-valued-vector-indices',
                                  '/tmp/compactc', base, Path('/tmp/target'),
                                  zkir='/tmp/zkir')
        self.assertIn('--constant-valued-indices', proof)
        self.assertEqual(proof[proof.index('--target-dir') + 1], '/tmp/target')

    def test_isolated_runner_preserves_script_argv(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'script.py'
            path.write_text('import json,sys\nprint(json.dumps(sys.argv))\n')
            completed = subprocess.run(
                [sys.executable, '-I', '-S', '-B', '-c', gate.RUNNER_CODE,
                 str(path), '--fixed', 'case'],
                capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(completed.stdout),
                             [str(path), '--fixed', 'case'])

    def test_mixed_or_missing_capability_refused(self):
        clean = {name: 'x' for name in gate.LOCATORS}
        gate._mixed_grants(clean)
        for extra in ('RUNTIME120_LOCAL_GO',
                      'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH',
                      'COMPACT_VECTOR_QUALIFICATION_GO'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                gate._mixed_grants(dict(clean, **{extra: 'x'}))
        with self.assertRaises(ValueError):
            gate._mixed_grants({name: 'x' for name in gate.LOCATORS[:-1]})


class ChildClaimTests(unittest.TestCase):
    def test_exact_token_claim_consumed_and_replay_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp).resolve(strict=True) / 'case'
            policy = {'path': 'synthetic', 'bytes': 1, 'sha256': 'a' * 64}
            context = {'sourceHead': 'b' * 40}
            token = bytes(range(32))
            session = {'kind': 'proof', 'case': 'map-size-expression',
                       'policy': policy, 'output': str(output),
                       'parentPid': os.getppid(), 'startedAt': time.time(),
                       'maxSeconds': 30, 'target': '/tmp/target',
                       'nonce': '0' * 32, 'tokenSHA256': gate.sha(token),
                       'compiler': {'scheme': {'path': '/tmp/compactc-scheme'}}}
            session_path = Path(str(output) + '.ci.session.json')
            session_pin = gate._new_file(session_path, gate.canonical(session))
            claim = {'schema': 'compact-pr841-runtime120-ci-claim/v1',
                     'sessionSHA256': session_pin['sha256'],
                     'policySHA256': policy['sha256'], 'nonce': '0' * 32,
                     'tokenSHA256': gate.sha(token),
                     'parentPid': os.getppid()}
            claim_path = Path(str(output) + '.go.claim')
            claim_pin = gate._new_file(claim_path, gate.canonical(claim))
            read_fd, write_fd = os.pipe()
            os.write(write_fd, token)
            os.close(write_fd)
            env = {'RUNTIME120_CI_POLICY': str(gate.ROOT / gate.POLICIES['proof']),
                   'RUNTIME120_CI_SESSION': str(session_path),
                   'RUNTIME120_CI_CLAIM': str(claim_path),
                   'RUNTIME120_CI_CAP_FD': str(read_fd),
                   'CARGO_TARGET_DIR': '/tmp/target',
                   'CARGO_INCREMENTAL': '0',
                   'RUSTUP_TOOLCHAIN': '1.99.0',
                   'COMPACTC_SCHEME': '/tmp/compactc-scheme'}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(gate, 'signed_policy', return_value=({}, policy, {})), \
                 mock.patch.object(gate, 'context', return_value=context), \
                 mock.patch.object(gate, 'source_scope'), \
                 mock.patch.object(gate, '_session_material', return_value=['checker']), \
                 mock.patch.object(gate.sys, 'argv', ['checker']):
                result = gate.verify_child('proof', 'map-size-expression')
                self.assertEqual(result, {'claim': claim_pin,
                                          'case': 'map-size-expression',
                                          'sourceHead': 'b' * 40})
                self.assertNotIn('RUNTIME120_CI_CAP_FD', os.environ)
            self.assertEqual(json.loads(Path(str(claim_path) + '.child').read_text()),
                             {'claimSHA256': claim_pin['sha256'],
                              'childPid': os.getpid()})
            read_fd, write_fd = os.pipe()
            os.write(write_fd, token)
            os.close(write_fd)
            env['RUNTIME120_CI_CAP_FD'] = str(read_fd)
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(gate, 'signed_policy', return_value=({}, policy, {})), \
                 mock.patch.object(gate, 'context', return_value=context), \
                 mock.patch.object(gate, 'source_scope'), \
                 mock.patch.object(gate, '_session_material', return_value=['checker']), \
                 mock.patch.object(gate.sys, 'argv', ['checker']), \
                 self.assertRaises(ValueError):
                gate.verify_child('proof', 'map-size-expression')


if __name__ == '__main__':
    unittest.main()
