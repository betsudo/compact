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

"""Exact static Tuple-return wrappers derivation and pre-execution refusal controls."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import current_extended_sources as historical
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_tuple_derivation as derived
import current_readable_sdk_runtime120_toolchain_preflight as producer
import current_readable_sdk_runtime120_execution_gate as gate
import verify_current_readable_sdk_runtime120_preflight as verifier


class StaticRuntime120TupleReturnWrappersTests(unittest.TestCase):
    def test_producer_and_independent_verifier_case_tables_match(self):
        self.assertEqual(producer.CASES[producer.TUPLE_CASE]['owner'],
                         'tuple-return-wrappers-source')
        self.assertEqual(producer.CASES[producer.TUPLE_CASE]['goldens'], 10)
        self.assertEqual(producer.CASES[producer.TUPLE_CASE]['schema'],
                         verifier.CASES[producer.TUPLE_CASE]['schema'])
        self.assertEqual(producer._binding_paths(producer.TUPLE_CASE),
                         {name: candidate.physical._physical_file(path)[1]
                          for name, path in verifier._binding_paths(
                              producer.TUPLE_CASE).items()})

    def test_static_copy_is_exact_and_unarmed_with_signed_inputs(self):
        result = derived.inspect_unarmed(environment={})
        self.assertEqual(result['status'], 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY')
        self.assertEqual((result['importRewrites'], result['argparseChoiceRewrites'],
                          result['runtimeInputPaths'], result['originalGoldens']),
                         (3, 1, 838, 108))
        self.assertEqual(result['originalCheckerSHA256'], derived.ORIGINAL['sha256'])
        self.assertEqual(result['derivedCheckerSHA256'], derived.DERIVED['sha256'])
        for key in ('qualified', 'readableSdkSelected', 'sdkExecuted',
                    'source430Issued', 'proofExecuted'):
            self.assertIs(result[key], False)

    def test_extra_derived_change_and_missing_original_refuse(self):
        original = candidate.physical._physical

        def changed(pin):
            body = original(pin)
            if pin == derived.DERIVED:
                return body + b'\n# unreviewed change\n'
            return body

        with mock.patch.object(candidate.physical, '_physical', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'unreviewed text change'):
                derived._derivation()

        def missing(pin):
            if pin == derived.ORIGINAL:
                raise FileNotFoundError(pin['path'])
            return original(pin)

        with mock.patch.object(candidate.physical, '_physical', side_effect=missing):
            with self.assertRaisesRegex(FileNotFoundError,
                                        'check_tuple_return_wrappers.py'):
                derived._derivation()

    def test_direct_new_profile_and_historical_profile_refuse_before_output(self):
        script = candidate.ROOT / derived.DERIVED['path']
        with tempfile.TemporaryDirectory(prefix='runtime120-static-refusal-') as temporary:
            root = Path(temporary)
            for profile, expected in (
                ('runtime120-readable16-v1',
                 'separate signed runtime120 SDK-execution grant required'),
                (historical.PR831_PROFILE, 'invalid choice'),
            ):
                with self.subTest(profile=profile):
                    output, report = root / (profile + '-output'), root / (profile + '-report.json')
                    command = [sys.executable, '-B', str(script), '--readable-sdk',
                               '--readable-sdk-profile', profile,
                               '--compiler', str(root / 'compiler-absent'),
                               '--output', str(output), '--report', str(report),
                               '--ts-runtime', str(root / 'runtime-absent')]
                    result = subprocess.run(command, cwd=candidate.ROOT,
                                            capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(expected, result.stderr)
                    self.assertFalse(output.exists())
                    self.assertFalse(report.exists())
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            historical.inputs(readable_sdk=True,
                              readable_profile=historical.PR831_PROFILE)

    def test_tuple_report_requires_both_components_original_controls_and_premises(self):
        row = next(row for row in historical._readable_rows()['entries']
                   if row['owner'] == 'tuple-return-wrappers-source')
        with tempfile.TemporaryDirectory(prefix='runtime120-tuple-report-') as temporary:
            root = Path(temporary).resolve(strict=False)
            output, report = root / 'output', root / 'output.report.json'
            generated = output / 'generated/contract'
            generated.mkdir(parents=True)
            (generated / 'lib.rs').write_text('rust')
            (generated / 'index.js').write_text('ts')
            claim = Path(str(output) + '.go.claim.child')
            claim_pin = {'sha256': 'a' * 64}
            child_pid = 123
            claim.write_text(json.dumps({'claimSHA256': claim_pin['sha256'],
                                         'childPid': child_pid}))
            checker = {'path': derived.DERIVED['path'],
                       'sha256': derived.DERIVED['sha256']}
            helper = {'path': 'tools/compact-rust-backend/current_extended_sources_runtime120.py',
                      'sha256': 'b' * 64}
            producer_pin = {'path': 'tools/compact-rust-backend/current_readable_sdk_runtime120_toolchain_preflight.py',
                            'sha256': 'c' * 64}
            gate_pin = candidate.physical._physical_file(gate.CODE)[1]
            receipt = {'case': producer.TUPLE_CASE,
                       'plan': {'output': str(output), 'report': str(report)},
                       'bindings': {'derivedChecker': checker,
                                    'inputHelper': helper, 'producer': producer_pin},
                       'lockfile': {'sha256': 'd' * 64},
                       'compiler': {'binary': {'path': '/compiler', 'sha256': 'e' * 64},
                                    'scheme': {'path': '/scheme', 'sha256': 'f' * 64}}}
            observed = {
                'status': 'passed',
                'premises': {
                    row['currentSource']['path']: row['currentSource']['sha256'],
                    checker['path']: checker['sha256'], helper['path']: helper['sha256'],
                    producer_pin['path']: producer_pin['sha256'],
                    gate.CODE: gate_pin['sha256'], 'Cargo.lock': 'd' * 64},
                'tools': {'/compiler': 'e' * 64, '/scheme': 'f' * 64},
                'commands': [{'label': name} for name in (
                    'consumer', 'consumer-clippy', 'kernel-library-names',
                    'unknown-library-refusal', 'changed-ts-result-0',
                    'changed-ts-result-1')],
                'rust_consumer_tests': 1,
                'measured': {'cases': 42, 'routes': 159, 'replays': 68},
                'typescript': {'cases': 42,
                               'changed_result_components_rejected': [0, 1],
                               'library_report_controls': {
                                   'unknown_missing_library_refused': True}},
                'source_refusals': {name + '-' + target: ['refused']
                                    for name in ('arity', 'narrow', 'pure_effect',
                                                 'missing_disclose')
                                    for target in ('rust', 'ts')},
                'compile_fail': {name: [code] for name, code in (
                    ('wrong_type', 'E0308'), ('wrong_result', 'E0308'),
                    ('wrong_mixed_result', 'E0308'), ('wrong_fold_vector', 'E0308'),
                    ('double_execute', 'E0382'))}}

            def check(value):
                report.write_text(json.dumps(value))
                return gate._checker_result(receipt, claim_pin, child_pid)

            pins = check(observed)
            self.assertEqual(pins['checkerReport']['sha256'],
                             hashlib.sha256(report.read_bytes()).hexdigest())
            for mutation in ('first-component-only', 'missing-premise',
                             'missing-clippy', 'wrong-compile-code', 'top-source'):
                changed = json.loads(json.dumps(observed))
                if mutation == 'first-component-only':
                    changed['typescript']['changed_result_components_rejected'] = [0]
                elif mutation == 'missing-premise':
                    changed['premises'].pop(checker['path'])
                elif mutation == 'missing-clippy':
                    changed['commands'] = [command for command in changed['commands']
                                           if command['label'] != 'consumer-clippy']
                elif mutation == 'wrong-compile-code':
                    changed['compile_fail']['wrong_result'] = ['E0382']
                else:
                    changed['source'] = row['currentSource']['path']
                with self.subTest(mutation=mutation), self.assertRaisesRegex(
                        ValueError, 'checker passed report|Tuple-return consumer'):
                    check(changed)


if __name__ == '__main__':
    unittest.main()
