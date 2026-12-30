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

"""Offline source controls for the unarmed PR841 Source430 successor."""

from pathlib import Path
import subprocess
import sys
import unittest

import source430_pr841_policy as policy

ARCHIVE = Path('/Users/ysh/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/pr841-pr831-archive-control')
ENTRY = policy.ROOT / '.github/scripts/source430_pr841_entry.py'


class Source430Pr841Policy(unittest.TestCase):
    def test_existing_archive_checkout_preserves_signed_pr831_bytes(self):
        if not ARCHIVE.is_dir():
            self.skipTest('retained independent archive checkout unavailable')
        report = policy.inspect(ARCHIVE)
        self.assertEqual(report['status'], 'SEALED_PR831_SOURCE_CONTROL')
        self.assertEqual(report['head'], '4ac997b99088aace9b6588b1a406d561f98e8400')
        self.assertEqual(report['workflow']['sha256'], policy.LEGACY_WORKFLOW[1])
        self.assertFalse(report['source430Issued'])
        self.assertFalse(report['cryptographicVerificationPerformed'])

    def test_new_workflow_refuses_sealed_profile(self):
        changed = dict(path=policy.WORKFLOW, bytes=policy.LEGACY_WORKFLOW[0] + 1,
                       sha256='1' * 64, mode='100644')
        with self.assertRaisesRegex(ValueError, 'PR831 workflow pin refuses new head'):
            policy.legacy_workflow(changed)
        policy.successor_workflow(changed)
        with self.assertRaisesRegex(ValueError, 'changed committed workflow'):
            policy.successor_workflow(dict(changed, bytes=policy.LEGACY_WORKFLOW[0],
                                           sha256=policy.LEGACY_WORKFLOW[1]))

    def test_successor_requires_exact_audience(self):
        changed = dict(path=policy.WORKFLOW, bytes=policy.LEGACY_WORKFLOW[0] + 1,
                       sha256='1' * 64, mode='100644')
        head = '2' * 40
        env = dict(GITHUB_ACTIONS='true', GITHUB_REPOSITORY=policy.REPOSITORY,
                   GITHUB_JOB=policy.JOB, GITHUB_EVENT_NAME='pull_request',
                   GITHUB_SHA=head, GITHUB_REF='refs/pull/841/merge',
                   GITHUB_WORKFLOW_REF=policy.REPOSITORY + '/' + policy.WORKFLOW + '@refs/pull/841/merge')
        policy.audience(env, changed, head)
        for key, value in (('GITHUB_JOB', 'native-vector'), ('GITHUB_EVENT_NAME', 'push'),
                           ('GITHUB_SHA', '3' * 40), ('GITHUB_WORKFLOW_REF', 'other/workflow@refs/pull/841/merge')):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'audience differs'):
                policy.audience(dict(env, **{key: value}), changed, head)

    def test_new_subject_paths_and_schema_are_distinct(self):
        self.assertEqual(policy.PROFILE, 'pr841-runtime120-v1')
        self.assertEqual(policy.SUBJECT_SCHEMA,
                         'root-delegated-pr841-runtime120-source430-hydration-policy/v1')
        self.assertNotIn(policy.FUTURE_SUBJECT, policy.PREDECESSOR)
        self.assertEqual(policy.FUTURE_SIGNATURE, policy.FUTURE_SUBJECT + '.asc')
        self.assertEqual(policy.SOURCE69,
                         '8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c')

    def test_entry_refuses_hydration_before_reading_checkout(self):
        result = subprocess.run([sys.executable, '-I', '-S', '-B', str(ENTRY), 'hydrate',
                                 '--root', '/definitely/absent'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('UNARMED: no pr841 Source430 Root delegation', result.stderr)

    def test_entry_requires_isolated_python(self):
        for command in ([sys.executable, str(ENTRY), 'hydrate'],
                        [sys.executable, '-O', '-I', '-S', '-B', str(ENTRY), 'hydrate']):
            with self.subTest(command=command):
                result = subprocess.run(command, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('python -I -S -B', result.stderr)


if __name__ == '__main__':
    unittest.main()
