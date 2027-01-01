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
"""CI proof child routing tests; the signed entry verifies the real token."""

import importlib
import os
import sys
import types
import unittest
from unittest.mock import patch


CASES = {
    'current_extended_sources_literal_vector_proof_runtime120':
        'literal-vector-projection',
    'current_extended_sources_valued_vector_proof_runtime120':
        'constant-valued-vector-indices',
    'current_extended_sources_proof_runtime120':
        'map-size-expression',
    'current_extended_sources_direct_fold_proof_runtime120': 'direct-fold',
    'current_extended_sources_field_proof_runtime120':
        'field-return-wrappers',
    'current_extended_sources_tuple_proof_runtime120':
        'tuple-return-wrappers',
    'current_extended_sources_unit_proof_runtime120':
        'unit-mutation-initializers',
}
LOCATORS = {
    'RUNTIME120_CI_POLICY': '/unit/policy',
    'RUNTIME120_CI_SESSION': '/unit/session',
    'RUNTIME120_CI_CLAIM': '/unit/claim',
    'RUNTIME120_CI_CAP_FD': '7',
}


class CIProofBridgeTests(unittest.TestCase):
    def exercise(self, module_name, environment, *, returned_case=None):
        module = importlib.import_module(module_name)
        calls = []
        entry = types.ModuleType('pr841_runtime120_ci_entry')

        def verify_child(kind, case):
            calls.append((kind, case))
            return {'claim': {'path': '/unit/claim', 'bytes': 32,
                              'sha256': 'a' * 64},
                    'case': case if returned_case is None else returned_case,
                    'sourceHead': 'b' * 40}

        entry.verify_child = verify_child
        with (patch.dict(sys.modules, {'pr841_runtime120_ci_entry': entry}),
              patch.dict(os.environ, environment, clear=True),
              patch.object(module, '_CAPABILITY', None),
              patch.object(module, '_CAPABILITY_PID', None)):
            yield module, calls

    def test_exact_case_routes_once_and_forked_cache_refuses(self):
        for name, case in CASES.items():
            with self.subTest(case=case):
                for module, calls in self.exercise(name, LOCATORS):
                    capability = module._capability()
                    self.assertEqual(capability['case'], case)
                    self.assertIs(module._capability(), capability)
                    self.assertEqual(calls, [('proof', case)])
                    actual_pid = os.getpid()
                    with patch.object(module.os, 'getpid',
                                      return_value=actual_pid + 1):
                        with self.assertRaisesRegex(ValueError, 'fork'):
                            module._capability()

    def test_partial_extra_and_mixed_grants_refuse_before_verifier(self):
        mutations = (
            {key: value for key, value in LOCATORS.items()
             if key != 'RUNTIME120_CI_CAP_FD'},
            dict(LOCATORS, RUNTIME120_CI_EXTRA='wrong'),
            dict(LOCATORS, RUNTIME120_LOCAL_GO='wrong'),
            dict(LOCATORS, RUNTIME120_FIELD_PROOF_GO='wrong'),
            dict(LOCATORS,
                 COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH='wrong'),
        )
        for name, case in CASES.items():
            for environment in mutations:
                with self.subTest(case=case, environment=environment):
                    for module, calls in self.exercise(name, environment):
                        with self.assertRaisesRegex(ValueError,
                                                    'distinct PR841 CI proof'):
                            module._capability()
                        self.assertEqual(calls, [])

    def test_wrong_verifier_case_refuses_without_caching(self):
        for name, case in CASES.items():
            with self.subTest(case=case):
                for module, calls in self.exercise(name, LOCATORS,
                                                   returned_case='sibling'):
                    with self.assertRaisesRegex(ValueError, 'case differs'):
                        module._capability()
                    self.assertIsNone(module._CAPABILITY)
                    self.assertEqual(calls, [('proof', case)])


if __name__ == '__main__':
    unittest.main()
