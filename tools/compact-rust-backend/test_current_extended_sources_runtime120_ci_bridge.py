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
"""Bridge controls only; the signed CI entry has separate execution tests."""

import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import current_extended_sources_runtime120 as sources

LOCATORS = {'RUNTIME120_CI_POLICY': '/unit/policy',
            'RUNTIME120_CI_SESSION': '/unit/session',
            'RUNTIME120_CI_CLAIM': '/unit/claim',
            'RUNTIME120_CI_CAP_FD': '7'}


class CIBridgeTests(unittest.TestCase):
    def setUp(self):
        old = (sources._CAPABILITY, sources._CAPABILITY_PID)
        self.addCleanup(setattr, sources, '_CAPABILITY', old[0])
        self.addCleanup(setattr, sources, '_CAPABILITY_PID', old[1])
        sources._CAPABILITY = None
        sources._CAPABILITY_PID = None
        self.calls = []

        def verify_child(kind, case):
            self.calls.append((kind, case))
            return {'claim': {'path': '/unit/claim', 'bytes': 1, 'sha256': '0' * 64},
                    'case': 'constant-vector-projection', 'sourceHead': 'a' * 40}

        mock = patch.dict(sys.modules, {
            'pr841_runtime120_ci_entry': SimpleNamespace(verify_child=verify_child)})
        mock.start()
        self.addCleanup(mock.stop)

    def test_ci_sdk_bridge_is_case_bounded_and_cached_in_one_process(self):
        with patch.dict(os.environ, LOCATORS, clear=True):
            self.assertEqual(sources.readable_sdk_profile(True, 'runtime120-readable16-v1'),
                             'runtime120-readable16-v1')
            self.assertEqual(sources.readable_sdk_profile(True, 'runtime120-readable16-v1'),
                             'runtime120-readable16-v1')
        self.assertEqual(self.calls, [('sdk', None)])

    def test_ci_sdk_bridge_refuses_mixed_local_and_vector_grants(self):
        for marker in ('RUNTIME120_CI_EXTRA', 'RUNTIME120_LOCAL_GO',
                       'RUNTIME120_MAP_PROOF_GO',
                       'COMPACT_VECTOR_QUALIFICATION_GO',
                       'COMPACT_RUNTIME120_READABLE_SDK_EPOCH'):
            with self.subTest(marker=marker), patch.dict(os.environ,
                    dict(LOCATORS, **{marker: 'injected'}), clear=True):
                with self.assertRaisesRegex(ValueError, 'mixed runtime120 SDK-execution grants'):
                    sources._capability()
        with patch.dict(os.environ, {'RUNTIME120_CI_POLICY': '/unit/policy'}, clear=True):
            with self.assertRaisesRegex(ValueError, 'mixed runtime120 SDK-execution grants'):
                sources._capability()
        self.assertEqual(self.calls, [])

    def test_ci_sdk_bridge_refuses_unknown_case_and_forked_cache(self):
        with patch.dict(sys.modules, {'pr841_runtime120_ci_entry':
                        SimpleNamespace(verify_child=lambda *_: {'case': 'sibling'})}), \
             patch.dict(os.environ, LOCATORS, clear=True):
            with self.assertRaisesRegex(ValueError, 'finite runtime120 CI SDK case'):
                sources._capability()
        self.assertIsNone(sources._CAPABILITY)
        sources._CAPABILITY = {'case': 'constant-vector-projection'}
        sources._CAPABILITY_PID = os.getpid() + 1
        with self.assertRaisesRegex(ValueError, 'cannot cross a fork'):
            sources._capability()


if __name__ == '__main__':
    unittest.main()
