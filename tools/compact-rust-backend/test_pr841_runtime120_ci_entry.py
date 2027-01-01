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


class ContextTopologyTests(unittest.TestCase):
    def test_depth_one_pr_merge_retains_exact_commit_parents_and_refuses_wrong_event(self):
        with tempfile.TemporaryDirectory(prefix='pr841-shallow-merge-') as tmp:
            root = Path(tmp)
            source = root / 'source'
            source.mkdir()

            def git(repo, *args):
                return subprocess.check_output(
                    ['/usr/bin/git', '-C', str(repo), *args],
                    text=True, stderr=subprocess.STDOUT).strip()

            git(source, 'init', '-b', 'main')
            git(source, 'config', 'user.name', 'CI topology test')
            git(source, 'config', 'user.email', 'ci-topology@example.invalid')
            (source / 'common').write_text('common\n')
            git(source, 'add', '.')
            git(source, 'commit', '-m', 'common')
            git(source, 'branch', 'feature')
            (source / 'base').write_text('base\n')
            git(source, 'add', '.')
            git(source, 'commit', '-m', 'base')
            base = git(source, 'rev-parse', 'HEAD')
            git(source, 'checkout', 'feature')
            (source / 'feature').write_text('feature\n')
            git(source, 'add', '.')
            git(source, 'commit', '-m', 'feature')
            feature = git(source, 'rev-parse', 'HEAD')
            git(source, 'checkout', 'main')
            git(source, 'merge', '--no-ff', '-m', 'merge', 'feature')
            merge = git(source, 'rev-parse', 'HEAD')
            tree = git(source, 'rev-parse', 'HEAD^{tree}')
            shallow = root / 'shallow'
            subprocess.run(['/usr/bin/git', 'clone', '--quiet', '--depth', '1',
                            source.as_uri(), str(shallow)], check=True)
            self.assertEqual(git(shallow, 'rev-list', '--parents', '-n', '1', 'HEAD'),
                             merge)
            event = {'pull_request': {'head': {'sha': feature},
                                      'base': {'sha': base}}}
            ref = 'refs/pull/841/merge'
            env = {'RUNNER_OS': 'Linux', 'RUNNER_ARCH': 'X64',
                   'GITHUB_ACTIONS': 'true', 'GITHUB_REPOSITORY': 'betsudo/compact',
                   'GITHUB_JOB': gate.JOBS['sdk'], 'GITHUB_EVENT_NAME': 'pull_request',
                   'GITHUB_WORKFLOW_REF': 'betsudo/compact/' + gate.WORKFLOW + '@' + ref,
                   'GITHUB_REF': ref, 'GITHUB_RUN_ID': '1', 'GITHUB_RUN_ATTEMPT': '1',
                   'GITHUB_SHA': merge}
            with mock.patch.object(gate, 'ROOT', shallow), \
                 mock.patch.object(gate.sys, 'platform', 'linux'), \
                 mock.patch.object(gate.platform, 'machine', return_value='x86_64'), \
                 mock.patch.object(gate.os, 'geteuid', return_value=1000), \
                 mock.patch.object(gate, '_event', return_value=event) as selected:
                self.assertEqual(gate.commit_parents(merge, tree), [base, feature])
                self.assertEqual(gate.context('sdk', env)['prHeadSHA'], feature)
                selected.return_value = {'pull_request': {
                    'head': {'sha': base}, 'base': {'sha': feature}}}
                with self.assertRaisesRegex(ValueError, 'exact base/head parents'):
                    gate.context('sdk', env)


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
