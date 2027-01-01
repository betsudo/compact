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

"""Local toolchain preflight positives and fail-closed receipt controls."""

import copy
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import current_readable_sdk_runtime120_toolchain_preflight as producer
import verify_current_readable_sdk_runtime120_preflight as reviewer


FIELDS = {
    'schema', 'status', 'case', 'profile', 'executionProfilePlanned',
    'platform', 'source', 'compiler', 'runtime', 'tools', 'bindings',
    'sourceCounts', 'lockfile', 'plan', 'producerClosure',
    'qualified', 'sdkExecutionGranted', 'sdkExecuted', 'goIssued',
    'receiptAccepted', 'source430Issued', 'proofExecuted',
}


class LocalRuntime120PreflightTests(unittest.TestCase):
    def test_local_rust_node_toolchain_snapshot_when_available(self):
        if (producer.platform.system() + '/' + producer.platform.machine()
                not in producer.PLATFORMS):
            with self.assertRaisesRegex(ValueError, 'local runtime120 preflight platform differs'):
                producer.toolchain_snapshot()
            return
        if not all(shutil.which(name) for name in ('rustup', 'nix', 'node', 'sha256sum')):
            self.skipTest('Docker source/refusal image lacks Nix')
        value = producer.toolchain_snapshot()
        self.assertTrue(value['cargoVersion'].startswith('cargo 1.99.0 '))
        self.assertTrue(value['rustcVersion'].startswith('rustc 1.99.0 '))
        self.assertTrue(value['nodeVersion'].startswith('v24.'))
        self.assertEqual(len(value['cargo']['sha256']), 64)
        self.assertEqual(len(value['sha256sum']['sha256']), 64)

    def test_missing_or_changed_physical_tool_and_runtime_refuse(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-tools-') as temporary:
            path = (Path(temporary) / 'tool').resolve(strict=False)
            path.write_bytes(b'original')
            body = {'path': str(path), 'bytes': 8,
                    'sha256': hashlib.sha256(b'original').hexdigest()}
            self.assertEqual(reviewer._file(body, 'test'), path)
            path.write_bytes(b'changed!')
            with self.assertRaisesRegex(ValueError, 'physical test identity differs'):
                reviewer._file(body, 'test')
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                reviewer._file(body, 'test')
            with self.assertRaises(FileNotFoundError):
                producer._runtime_snapshot(Path(temporary) / 'absent-runtime', path)

    def test_wrong_case_profile_or_platform_refuse_without_tools(self):
        value = dict.fromkeys(FIELDS)
        value.update(schema=producer.SCHEMA, status=producer.STATUS,
                     case=producer.CASE, profile=producer.PROFILE,
                     executionProfilePlanned=producer.EXECUTION_PROFILE,
                     platform='not-a-platform')
        for key in ('qualified', 'sdkExecutionGranted', 'sdkExecuted',
                    'goIssued', 'receiptAccepted', 'source430Issued',
                    'proofExecuted'):
            value[key] = False
        for key, changed in (('platform', 'Linux/unknown'),
                             ('case', 'direct-fold'),
                             ('profile', 'pr831-cohort-v1')):
            other = dict(value)
            other['platform'] = producer.platform.system() + '/' + producer.platform.machine()
            other[key] = changed
            with self.subTest(key=key), self.assertRaisesRegex(
                    ValueError, 'one unarmed same-platform default projection'):
                reviewer.verify(other)
        value['platform'] = producer.platform.system() + '/' + producer.platform.machine()
        value['case'] = producer.INDICES_CASE
        with self.assertRaisesRegex(ValueError, 'one unarmed same-platform default projection'):
            reviewer.verify(value)
        value['schema'] = producer.INDICES_SCHEMA
        value['platform'] = 'Darwin/arm64'
        with mock.patch.object(reviewer.platform, 'system', return_value='Darwin'), \
             mock.patch.object(reviewer.platform, 'machine', return_value='arm64'), \
             mock.patch.object(reviewer, '_source', side_effect=ValueError('next stage reached')):
            with self.assertRaisesRegex(ValueError, 'next stage reached'):
                reviewer.verify(value)
        value['case'] = producer.MAP_CASE
        with self.assertRaisesRegex(ValueError, 'one unarmed same-platform default projection'):
            reviewer.verify(value)
        value['schema'] = producer.MAP_SCHEMA
        with mock.patch.object(reviewer.platform, 'system', return_value='Darwin'), \
             mock.patch.object(reviewer.platform, 'machine', return_value='arm64'), \
             mock.patch.object(reviewer, '_source', side_effect=ValueError('next stage reached')):
            with self.assertRaisesRegex(ValueError, 'next stage reached'):
                reviewer.verify(value)

    def test_second_projection_plan_pins_original_source_argument(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-indices-plan-') as temporary:
            root = Path(temporary).resolve(strict=False)
            compiler = root / 'compactc'
            scheme = root / 'compactc-scheme'
            runtime = root / 'runtime'
            compiler.write_text('compiler')
            scheme.write_text('scheme')
            runtime.mkdir()
            recipe = root / 'recipe.json'
            recipe.write_text('{}')
            tools = {'python': {'path': '/python'}, 'nix': {'path': '/nix'}}
            route = {'status': 'UNARMED_SOURCE_PREFLIGHT_ONLY',
                     'owners': ['constant-valued-vector-indices-source'],
                     'originalGoldens': 7}
            with mock.patch.object(producer, 'source_state', return_value={
                    'head': 'h', 'tree': 't', 'root': str(producer.ROOT)}), \
                 mock.patch.object(producer.provenance, 'compiler_recipe_identity',
                                   return_value={'sha256': 'r'}), \
                 mock.patch.object(producer, 'toolchain_snapshot', return_value=tools), \
                 mock.patch.object(producer, '_runtime_snapshot',
                                   return_value=(runtime, {'identity': 'runtime'})), \
                 mock.patch.object(producer.actor, 'inspect_unarmed', return_value=route), \
                 mock.patch.object(producer.derivation, 'inspect_unarmed', return_value={
                     'status': 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY',
                     'runtimeInputPaths': 838, 'originalGoldens': 108}), \
                 mock.patch.object(producer, '_binding_paths', return_value={}), \
                 mock.patch.object(producer.candidate.physical, '_physical_file',
                                   return_value=(b'', {'sha256': 'lock'})):
                value = producer.snapshot(
                    compiler, recipe, runtime, root / 'output', root / 'target',
                    case=producer.INDICES_CASE)
                self.assertEqual(value['schema'], producer.INDICES_SCHEMA)
                self.assertEqual(value['case'], producer.INDICES_CASE)
                self.assertEqual(value['plan']['argv'][-2:], [
                    '--source', str(producer.ROOT / producer.CASES[
                        producer.INDICES_CASE]['source'])])
                self.assertFalse((root / 'output').exists())
                with self.assertRaisesRegex(ValueError, 'one explicit readable SDK case'):
                    producer.snapshot(compiler, recipe, runtime, root / 'output',
                                      root / 'target', case='unsupported-readable-case')

    def test_map_size_plan_pins_original_checker_and_ten_goldens(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-map-plan-') as temporary:
            root = Path(temporary).resolve(strict=False)
            compiler, scheme = root / 'compactc', root / 'compactc-scheme'
            runtime, recipe = root / 'runtime', root / 'recipe.json'
            compiler.write_text('compiler')
            scheme.write_text('scheme')
            runtime.mkdir()
            recipe.write_text('{}')
            tools = {'python': {'path': '/python'}, 'nix': {'path': '/nix'}}
            route = {'status': 'UNARMED_SOURCE_PREFLIGHT_ONLY',
                     'owners': ['map-size-expression-source'],
                     'originalGoldens': 10}
            with mock.patch.object(producer, 'source_state', return_value={
                    'head': 'h', 'tree': 't', 'root': str(producer.ROOT)}), \
                 mock.patch.object(producer.provenance, 'compiler_recipe_identity',
                                   return_value={'sha256': 'r'}), \
                 mock.patch.object(producer, 'toolchain_snapshot', return_value=tools), \
                 mock.patch.object(producer, '_runtime_snapshot',
                                   return_value=(runtime, {'identity': 'runtime'})), \
                 mock.patch.object(producer.actor, 'inspect_unarmed', return_value=route), \
                 mock.patch.object(producer.map_derivation, 'inspect_unarmed',
                                   return_value={
                     'status': 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY',
                     'runtimeInputPaths': 838, 'originalGoldens': 108}), \
                 mock.patch.object(producer, '_binding_paths', return_value={}), \
                 mock.patch.object(producer.candidate.physical, '_physical_file',
                                   return_value=(b'', {'sha256': 'lock'})):
                value = producer.snapshot(
                    compiler, recipe, runtime, root / 'output', root / 'target',
                    case=producer.MAP_CASE)
                self.assertEqual(value['schema'], producer.MAP_SCHEMA)
                self.assertEqual(value['case'], producer.MAP_CASE)
                self.assertEqual(value['plan']['argv'][2], str(
                    producer.ROOT / producer.map_derivation.DERIVED['path']))
                self.assertNotIn('--source', value['plan']['argv'])
                self.assertFalse((root / 'output').exists())

    def test_field_return_plan_pins_original_checker_and_seven_goldens(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-field-plan-') as temporary:
            root = Path(temporary).resolve(strict=False)
            compiler, scheme = root / 'compactc', root / 'compactc-scheme'
            runtime, recipe = root / 'runtime', root / 'recipe.json'
            compiler.write_text('compiler')
            scheme.write_text('scheme')
            runtime.mkdir()
            recipe.write_text('{}')
            tools = {'python': {'path': '/python'}, 'nix': {'path': '/nix'}}
            route = {'status': 'UNARMED_SOURCE_PREFLIGHT_ONLY',
                     'owners': ['field-return-wrappers-source'],
                     'originalGoldens': 7}
            with mock.patch.object(producer, 'source_state', return_value={
                    'head': 'h', 'tree': 't', 'root': str(producer.ROOT)}), \
                 mock.patch.object(producer.provenance, 'compiler_recipe_identity',
                                   return_value={'sha256': 'r'}), \
                 mock.patch.object(producer, 'toolchain_snapshot', return_value=tools), \
                 mock.patch.object(producer, '_runtime_snapshot',
                                   return_value=(runtime, {'identity': 'runtime'})), \
                 mock.patch.object(producer.actor, 'inspect_unarmed', return_value=route), \
                 mock.patch.object(producer.field_derivation, 'inspect_unarmed',
                                   return_value={
                     'status': 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY',
                     'runtimeInputPaths': 838, 'originalGoldens': 108}), \
                 mock.patch.object(producer, '_binding_paths', return_value={}), \
                 mock.patch.object(producer.candidate.physical, '_physical_file',
                                   return_value=(b'', {'sha256': 'lock'})):
                value = producer.snapshot(
                    compiler, recipe, runtime, root / 'output', root / 'target',
                    case=producer.FIELD_CASE)
                self.assertEqual(value['schema'], producer.FIELD_SCHEMA)
                self.assertEqual(value['case'], producer.FIELD_CASE)
                self.assertEqual(value['plan']['argv'][2], str(
                    producer.ROOT / producer.field_derivation.DERIVED['path']))
                self.assertNotIn('--source', value['plan']['argv'])
                self.assertFalse((root / 'output').exists())

    def test_tuple_return_plan_pins_original_checker_and_ten_goldens(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-tuple-plan-') as temporary:
            root = Path(temporary).resolve(strict=False)
            compiler, scheme = root / 'compactc', root / 'compactc-scheme'
            runtime, recipe = root / 'runtime', root / 'recipe.json'
            compiler.write_text('compiler')
            scheme.write_text('scheme')
            runtime.mkdir()
            recipe.write_text('{}')
            tools = {'python': {'path': '/python'}, 'nix': {'path': '/nix'}}
            route = {'status': 'UNARMED_SOURCE_PREFLIGHT_ONLY',
                     'owners': ['tuple-return-wrappers-source'],
                     'originalGoldens': 10}
            with mock.patch.object(producer, 'source_state', return_value={
                    'head': 'h', 'tree': 't', 'root': str(producer.ROOT)}), \
                 mock.patch.object(producer.provenance, 'compiler_recipe_identity',
                                   return_value={'sha256': 'r'}), \
                 mock.patch.object(producer, 'toolchain_snapshot', return_value=tools), \
                 mock.patch.object(producer, '_runtime_snapshot',
                                   return_value=(runtime, {'identity': 'runtime'})), \
                 mock.patch.object(producer.actor, 'inspect_unarmed', return_value=route), \
                 mock.patch.object(producer.tuple_derivation, 'inspect_unarmed',
                                   return_value={
                     'status': 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY',
                     'runtimeInputPaths': 838, 'originalGoldens': 108}), \
                 mock.patch.object(producer, '_binding_paths', return_value={}), \
                 mock.patch.object(producer.candidate.physical, '_physical_file',
                                   return_value=(b'', {'sha256': 'lock'})):
                value = producer.snapshot(
                    compiler, recipe, runtime, root / 'output', root / 'target',
                    case=producer.TUPLE_CASE)
                self.assertEqual(value['schema'], producer.TUPLE_SCHEMA)
                self.assertEqual(value['case'], producer.TUPLE_CASE)
                self.assertEqual(value['plan']['argv'][2], str(
                    producer.ROOT / producer.tuple_derivation.DERIVED['path']))
                self.assertNotIn('--source', value['plan']['argv'])
                self.assertFalse((root / 'output').exists())

    def test_unit_initializers_plan_pins_original_checker_and_seventeen_goldens(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-unit-plan-') as temporary:
            root = Path(temporary).resolve(strict=False)
            compiler, scheme = root / 'compactc', root / 'compactc-scheme'
            runtime, recipe = root / 'runtime', root / 'recipe.json'
            compiler.write_text('compiler')
            scheme.write_text('scheme')
            runtime.mkdir()
            recipe.write_text('{}')
            tools = {'python': {'path': '/python'}, 'nix': {'path': '/nix'}}
            route = {'status': 'UNARMED_SOURCE_PREFLIGHT_ONLY',
                     'owners': ['unit-mutation-initializers-source'],
                     'originalGoldens': 17}
            with mock.patch.object(producer, 'source_state', return_value={
                    'head': 'h', 'tree': 't', 'root': str(producer.ROOT)}), \
                 mock.patch.object(producer.provenance, 'compiler_recipe_identity',
                                   return_value={'sha256': 'r'}), \
                 mock.patch.object(producer, 'toolchain_snapshot', return_value=tools), \
                 mock.patch.object(producer, '_runtime_snapshot',
                                   return_value=(runtime, {'identity': 'runtime'})), \
                 mock.patch.object(producer.actor, 'inspect_unarmed', return_value=route), \
                 mock.patch.object(producer.unit_derivation, 'inspect_unarmed',
                                   return_value={
                     'status': 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY',
                     'runtimeInputPaths': 838, 'originalGoldens': 108}), \
                 mock.patch.object(producer, '_binding_paths', return_value={}), \
                 mock.patch.object(producer.candidate.physical, '_physical_file',
                                   return_value=(b'', {'sha256': 'lock'})):
                value = producer.snapshot(
                    compiler, recipe, runtime, root / 'output', root / 'target',
                    case=producer.UNIT_CASE)
                self.assertEqual(value['schema'], producer.UNIT_SCHEMA)
                self.assertEqual(value['case'], producer.UNIT_CASE)
                self.assertEqual(value['plan']['argv'][2], str(
                    producer.ROOT / producer.unit_derivation.DERIVED['path']))
                self.assertNotIn('--source', value['plan']['argv'])
                self.assertFalse((root / 'output').exists())

    def test_direct_fold_plan_pins_ten_owners_and_fifty_goldens(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-direct-fold-plan-') as temporary:
            root = Path(temporary).resolve(strict=False)
            compiler, scheme = root / 'compactc', root / 'compactc-scheme'
            runtime, recipe = root / 'runtime', root / 'recipe.json'
            compiler.write_text('compiler')
            scheme.write_text('scheme')
            runtime.mkdir()
            recipe.write_text('{}')
            tools = {'python': {'path': '/python'}, 'nix': {'path': '/nix'}}
            owners = producer.FOLD_OWNERS
            self.assertEqual(len(owners), 10)
            route = {'status': 'UNARMED_SOURCE_PREFLIGHT_ONLY',
                     'owners': owners, 'originalGoldens': 50}
            with mock.patch.object(producer, 'source_state', return_value={
                    'head': 'h', 'tree': 't', 'root': str(producer.ROOT)}), \
                 mock.patch.object(producer.provenance, 'compiler_recipe_identity',
                                   return_value={'sha256': 'r'}), \
                 mock.patch.object(producer, 'toolchain_snapshot', return_value=tools), \
                 mock.patch.object(producer, '_runtime_snapshot',
                                   return_value=(runtime, {'identity': 'runtime'})), \
                 mock.patch.object(producer.actor, 'inspect_unarmed', return_value=route), \
                 mock.patch.object(producer.fold_derivation, 'inspect_unarmed',
                                   return_value={
                     'status': 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY',
                     'runtimeInputPaths': 838, 'originalGoldens': 108}), \
                 mock.patch.object(producer, '_binding_paths', return_value={}), \
                 mock.patch.object(producer.candidate.physical, '_physical_file',
                                   return_value=(b'', {'sha256': 'lock'})):
                value = producer.snapshot(
                    compiler, recipe, runtime, root / 'output', root / 'target',
                    case=producer.FOLD_CASE)
                self.assertEqual(value['schema'], producer.FOLD_SCHEMA)
                self.assertEqual(value['case'], producer.FOLD_CASE)
                self.assertEqual(value['plan']['argv'][2], str(
                    producer.ROOT / producer.fold_derivation.DERIVED['path']))
                self.assertNotIn('--source', value['plan']['argv'])
                self.assertFalse((root / 'output').exists())

    def test_mixed_marker_dirty_source_and_existing_output_refuse_before_receipt(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-preflight-') as temporary:
            root = Path(temporary).resolve(strict=False)
            output, target, receipt = (root / name for name in ('output', 'target', 'receipt.json'))
            with mock.patch.dict(os.environ, {'COMPACT_EXTENDED_READABLE_SDK_PROFILE': 'spoof'}):
                with self.assertRaisesRegex(ValueError, 'mixed inherited selector'):
                    producer.snapshot(root / 'compiler', root / 'recipe', root / 'runtime',
                                      output, target)
            with mock.patch.object(producer.subprocess, 'check_output',
                                   return_value=' M tools/compact-rust-backend/file.py\n'):
                with self.assertRaisesRegex(ValueError, 'clean committed preflight source required'):
                    producer.record(root / 'compiler', root / 'recipe', root / 'runtime',
                                    output, target, receipt)
            self.assertFalse(receipt.exists())
            output.mkdir()
            with self.assertRaisesRegex(ValueError, 'must remain new outside checkout'):
                reviewer._new_destination(output)

    def test_missing_duplicate_or_oversized_receipt_refuse(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-receipt-') as temporary:
            path = Path(temporary) / 'receipt.json'
            with self.assertRaises(FileNotFoundError):
                reviewer.load_receipt(path)
            path.write_text('{"schema":1,"schema":2}')
            with self.assertRaisesRegex(ValueError, 'duplicate preflight receipt field'):
                reviewer.load_receipt(path)
            path.write_bytes(b'{' + b' ' * 1_000_000 + b'}')
            with self.assertRaisesRegex(ValueError, 'ordinary bounded preflight receipt'):
                reviewer.load_receipt(path)

    def test_output_report_target_and_receipt_collisions_refuse(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-destinations-') as temporary:
            root = Path(temporary).resolve(strict=False)
            output, report, target, receipt = (root / name for name in
                                               ('output', 'output.report.json',
                                                'target', 'receipt.json'))
            for destinations in (
                (output, report, output),
                (target / 'output', report, target),
                (output, target / 'report', target),
                (output, report, output / 'target'),
            ):
                with self.subTest(destinations=destinations):
                    with self.assertRaisesRegex(ValueError, 'destinations overlap'):
                        reviewer._separate_destinations(*destinations)
                    with self.assertRaisesRegex(ValueError, 'must be separate'):
                        producer._separate_destinations(*destinations)
            for colliding_receipt in (output, report, target):
                plan = {'output': str(output), 'report': str(report),
                        'cargoTarget': str(target)}
                with self.subTest(receipt=colliding_receipt):
                    with mock.patch.object(producer, 'snapshot', return_value={
                            'plan': plan, 'source': {}}):
                        with self.assertRaisesRegex(ValueError, 'must be separate'):
                            producer.record(root / 'compiler', root / 'recipe',
                                            root / 'runtime', output, target,
                                            colliding_receipt)
                    self.assertFalse(colliding_receipt.exists())
            with self.assertRaisesRegex(ValueError, 'must be separate'):
                producer._separate_destinations(target / 'receipt.json',
                                                output, report, target)

    def test_real_clean_head_receipt_when_supplied(self):
        path = os.environ.get('PR841_RUNTIME120_PREFLIGHT_RECEIPT')
        if not path:
            self.skipTest('exact-head receipt is produced only after reviewed commit')
        value = reviewer.load_receipt(Path(path))
        self.assertEqual(reviewer.verify(value)['status'],
                         'INDEPENDENT_UNARMED_PREFLIGHT_MATCH')
        changed = copy.deepcopy(value)
        changed['compiler']['binary']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'physical compiler identity differs'):
            reviewer.verify(changed)
        changed = copy.deepcopy(value)
        changed['runtime']['identity']['path'] = str(Path(path).parent / 'missing-ts-runtime')
        with self.assertRaises(FileNotFoundError):
            reviewer.verify(changed)
        changed = copy.deepcopy(value)
        changed['plan']['argv'].append('--source')
        with self.assertRaisesRegex(ValueError, 'fixed default projection command'):
            reviewer.verify(changed)


if __name__ == '__main__':
    unittest.main()
