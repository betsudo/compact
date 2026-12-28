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

"""Fixed seven-route runtime120 preflight and mandatory execution refusals."""

import ast
import copy
import unittest
from unittest import mock

import current_extended_sources as historical
import current_readable_raw_runtime_successor as runtime
import current_readable_sdk_runtime120_actor as actor
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_policy as policy


class Runtime120ReadableActorTests(unittest.TestCase):
    def test_recorded_source_arguments_match_unchanged_projection_checker_cli(self):
        manifest = actor.load_manifest()
        projection = manifest['checkers']['constant-vector-projection']
        tree = ast.parse(candidate.physical._physical(projection))
        source_assignment = next(node.value for node in tree.body
                                 if isinstance(node, ast.Assign)
                                 and any(isinstance(target, ast.Name) and target.id == 'SOURCE'
                                         for target in node.targets))
        self.assertIsInstance(source_assignment, ast.BinOp)
        self.assertIsInstance(source_assignment.left, ast.Name)
        self.assertEqual(source_assignment.left.id, 'ROOT')
        self.assertEqual(source_assignment.right.value,
                         'examples/rust_backend/constant_vector_projection.compact')
        source_option = [node for node in ast.walk(tree)
                         if isinstance(node, ast.Call)
                         and isinstance(node.func, ast.Attribute)
                         and node.func.attr == 'add_argument' and node.args
                         and isinstance(node.args[0], ast.Constant)
                         and node.args[0].value == '--source']
        self.assertEqual(len(source_option), 1)
        self.assertTrue(any(keyword.arg == 'default'
                            and isinstance(keyword.value, ast.Name)
                            and keyword.value.id == 'SOURCE'
                            for keyword in source_option[0].keywords))
        rows = {row['owner']: row for row in historical._readable_rows()['entries']}
        invocations = {row['case']: row for row in manifest['invocations']}
        self.assertIsNone(invocations['constant-vector-projection']['sourceArgument'])
        constant = invocations['constant-valued-vector-indices']
        self.assertEqual(constant['sourceArgument'],
                         rows[constant['owners'][0]]['originalSource']['path'])
        self.assertIn(constant['sourceArgument'],
                      {node.value for node in ast.walk(tree)
                       if isinstance(node, ast.Constant) and isinstance(node.value, str)})
        for row in manifest['invocations'][2:]:
            self.assertIsNone(row['sourceArgument'])

    def test_seven_source_only_routes_cover_six_checkers_and_sixteen_owners(self):
        manifest = actor.load_manifest()
        first = manifest['invocations'][0]['case']
        # The first route performs a real detached-signature and source walk.
        initial = actor.inspect_unarmed(actor.PROFILE, first, environment={})
        with mock.patch.object(policy, '_signed_context',
                               return_value=(manifest['signedPolicySubject'],
                                             manifest['signedPolicySignature'],
                                             {'grant': policy.GRANT,
                                              'counts': {'compilerSources': 69,
                                                         'runtimeSources': 120,
                                                         'originalGoldens': 108},
                                              'auditedGoldenAggregateSHA256': candidate.GOLDEN_AGGREGATE})):
            results = [initial] + [actor.inspect_unarmed(actor.PROFILE, row['case'],
                                                          environment={})
                                   for row in manifest['invocations'][1:]]
        self.assertEqual(len(results), 7)
        self.assertEqual(len({row['checker'] for row in results}), 6)
        self.assertEqual(sum(row['originalGoldens'] for row in results), 108)
        self.assertEqual(sorted(owner for row in results for owner in row['owners']),
                         sorted(historical.READABLE_OWNERS))
        for row in results:
            self.assertEqual(row['status'], 'UNARMED_SOURCE_PREFLIGHT_ONLY')
            for key in ('qualified', 'sdkExecutionGranted', 'receiptAccepted',
                        'source430Issued', 'proofExecuted'):
                self.assertIs(row[key], False)

    def test_unknown_old_profile_receipt_grant_and_execution_refuse(self):
        case = 'constant-vector-projection'
        for profile, selected in ((historical.PR831_PROFILE, case),
                                  (actor.PROFILE, 'unknown-case')):
            with self.subTest(profile=profile, selected=selected), self.assertRaises(ValueError):
                actor.inspect_unarmed(profile, selected, environment={})
        for payload in (b'', b'{}'):
            with self.assertRaisesRegex(ValueError, 'no signed SDK-execution grant or receipt'):
                actor.inspect_unarmed(actor.PROFILE, case, environment={},
                                      receipt_body=payload)
        with self.assertRaisesRegex(ValueError, 'no signed SDK-execution grant or receipt'):
            actor.inspect_unarmed(actor.PROFILE, case, environment={},
                                  execution_grant={})
        with self.assertRaisesRegex(ValueError, 'separate signed runtime120 SDK-execution grant required'):
            actor.execute()

    def test_mixed_markers_and_retained_direct_pr831_refusal(self):
        for environment in ({'COMPACT_EXTENDED_READABLE_SDK_PROFILE': actor.PROFILE},
                            {'COMPACT_VECTOR_QUALIFICATION_PROFILE': 'current'},
                            {'COMPACT_RUNTIME120_READABLE_SDK_EPOCH': 'spoof'}):
            with self.subTest(environment=environment), self.assertRaisesRegex(
                    ValueError, 'mixed'):
                actor.inspect_unarmed(actor.PROFILE, 'direct-fold',
                                      environment=environment)
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            historical.inputs(readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)

    def test_changed_checker_pin_and_import_shape_refuse(self):
        manifest = actor.load_manifest()
        changed = copy.deepcopy(manifest)
        changed['checkers']['direct-fold']['sha256'] = '0' * 64
        with mock.patch.object(actor, 'load_manifest', return_value=changed):
            with self.assertRaisesRegex(ValueError, 'physical|identity|changed'):
                actor.inspect_unarmed(actor.PROFILE, 'direct-fold', environment={})
        pinned = manifest['checkers']['direct-fold']
        original = candidate.physical._physical

        def changed_import(pin):
            body = original(pin)
            return body.replace(b'current_extended_sources', b'current_extension_sources') \
                if pin == pinned else body

        with mock.patch.object(candidate.physical, '_physical', side_effect=changed_import):
            with self.assertRaisesRegex(ValueError, 'import shape differs'):
                actor._checker_shape(pinned)

    def test_missing_runtime_golden_signature_and_receipt_refuse(self):
        previous = runtime.previous._physical_file

        def missing_runtime(path):
            if path == 'runtime-rs/src/recording.rs':
                raise FileNotFoundError(path)
            return previous(path)

        with mock.patch.object(runtime.previous, '_physical_file', side_effect=missing_runtime):
            with self.assertRaisesRegex(FileNotFoundError, 'runtime-rs/src/recording.rs'):
                actor.inspect_unarmed(actor.PROFILE, 'direct-fold', environment={})
        with mock.patch.object(candidate, '_golden_entries', return_value=[]):
            with self.assertRaisesRegex(ValueError, 'audited hosted golden identities'):
                actor.inspect_unarmed(actor.PROFILE, 'direct-fold', environment={})
        original = policy._physical_file

        def no_signature(path):
            if path == policy.SIGNATURE:
                raise FileNotFoundError(path)
            return original(path)

        with mock.patch.object(policy, '_physical_file', side_effect=no_signature):
            with self.assertRaisesRegex(ValueError, 'signed runtime120 readable output policy required'):
                actor.inspect_unarmed(actor.PROFILE, 'direct-fold', environment={})


if __name__ == '__main__':
    unittest.main()
