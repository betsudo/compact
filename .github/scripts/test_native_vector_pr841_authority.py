#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Synthetic Root policy source controls; a synthetic grant is never issued."""

import copy
import unittest

import native_vector_pr841_authority as authority


def role(path):
    return dict(path=path, bytes=1, sha256='1' * 64)


class NativePr841PolicyTests(unittest.TestCase):
    def setUp(self):
        self.entry = role('.github/scripts/native_vector_pr841_closed_entry.py')
        self.code = {
            '.github/scripts/authorize_native_vector_pr841.py':
                role('.github/scripts/authorize_native_vector_pr841.py'),
            '.github/scripts/native_vector_pr841_driver.py':
                role('.github/scripts/native_vector_pr841_driver.py')}
        self.inputs = {
            name: role(path) for name, path in {
                'cohortContext': authority.COHORT,
                'actorPlan': '.github/vector-native-pr841-v1/actor-plan.json',
                'actorPeer': '.github/vector-native-pr841-v1/actor-peer.json',
                'software': '.github/vector-native-pr841-v1/software.json',
                'runtime': '.github/vector-native-pr841-v1/runtime.json',
                'source430Subject': authority.SOURCE430,
                'source430Signature': authority.SOURCE430 + '.asc',
                'source430ExpectedRoles':
                    '.github/pr841-source430-fixture/expected-roles.json'}.items()}
        self.environment = dict(GITHUB_ACTIONS='true',
            GITHUB_REPOSITORY='betsudo/compact', GITHUB_EVENT_NAME='workflow_dispatch',
            GITHUB_REF='refs/heads/pr841', GITHUB_WORKFLOW_REF=
            'betsudo/compact/' + authority.WORKFLOW + '@refs/heads/pr841')
        self.subject = dict(schema=authority.SCHEMA, profile=authority.PROFILE,
            repository='betsudo/compact', grant='PR841_NATIVE_VECTOR_ORIGINAL_OWNERS_ONLY',
            actions=authority.ACTION, notQualifiedFor=authority.EXCLUDED,
            workflow=role(authority.WORKFLOW),
            events=['pull_request', 'schedule', 'workflow_dispatch'],
            bootstrap=self.entry,
            caller=self.code['.github/scripts/authorize_native_vector_pr841.py'],
            code={k: v for k, v in self.code.items() if k !=
                  '.github/scripts/authorize_native_vector_pr841.py'},
            python={'signed': 'native-x86'}, key={'fixed': 'F885'},
            systemTools={'signed': 'Git/GPGV'}, inputs=self.inputs,
            source69SHA256=authority.SOURCE69,
            runtime120SHA256=authority.RUNTIME120,
            originalOwnerCases={'product': 25, 'literal': 31},
            source430Transfer=authority.TRANSFER,
            source430Schema=
            'root-delegated-pr841-runtime120-source430-hydration-policy/v1')

    def check(self, subject):
        return authority.contract(subject, code=self.code, entry=self.entry,
            python={'signed': 'native-x86'}, key={'fixed': 'F885'},
            tools={'signed': 'Git/GPGV'}, environment=self.environment,
            read=lambda row: b'checked')

    def test_full_source_contract_and_expected_refusals(self):
        self.assertEqual(self.check(self.subject)['originalOwnerCases'],
                         {'product': 25, 'literal': 31})
        for field, value in [('profile', 'pr831-cohort-v1'),
                             ('source69SHA256', '0' * 64),
                             ('originalOwnerCases', {'product': 24, 'literal': 31}),
                             ('bootstrap', role('.github/scripts/native_vector_entry.py'))]:
            with self.subTest(field=field):
                changed = copy.deepcopy(self.subject)
                changed[field] = value
                with self.assertRaises(ValueError):
                    self.check(changed)
        changed = copy.deepcopy(self.subject)
        changed['inputs']['source430Signature'] = role('wrong.asc')
        with self.assertRaisesRegex(ValueError, 'Source430 paths'):
            self.check(changed)
        changed = copy.deepcopy(self.subject)
        changed['workflow'] = role('.github/workflows/other.yml')
        with self.assertRaisesRegex(ValueError, 'workflow audience'):
            self.check(changed)
        changed = copy.deepcopy(self.subject)
        changed['source430Transfer']['artifactNameTemplate'] = 'legacy-{run_id}'
        with self.assertRaisesRegex(ValueError, 'scope or source epoch'):
            self.check(changed)


if __name__ == '__main__':
    unittest.main()
