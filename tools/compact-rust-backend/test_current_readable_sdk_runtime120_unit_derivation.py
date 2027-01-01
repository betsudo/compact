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

"""Exact static Unit mutation initializers derivation and pre-execution refusal controls."""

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
import current_readable_sdk_runtime120_unit_derivation as derived
import current_readable_sdk_runtime120_toolchain_preflight as producer
import current_readable_sdk_runtime120_execution_gate as gate
import verify_current_readable_sdk_runtime120_preflight as verifier


class StaticRuntime120UnitMutationInitializersTests(unittest.TestCase):
    def test_producer_and_independent_verifier_case_tables_match(self):
        self.assertEqual(producer.CASES[producer.UNIT_CASE]['owner'],
                         'unit-mutation-initializers-source')
        self.assertEqual(producer.CASES[producer.UNIT_CASE]['goldens'], 17)
        self.assertEqual(producer.CASES[producer.UNIT_CASE]['schema'],
                         verifier.CASES[producer.UNIT_CASE]['schema'])
        self.assertEqual(producer._binding_paths(producer.UNIT_CASE),
                         {name: candidate.physical._physical_file(path)[1]
                          for name, path in verifier._binding_paths(
                              producer.UNIT_CASE).items()})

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
                                        'check_unit_mutation_initializers.py'):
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

    def test_unit_report_requires_original_admissions_refusals_and_premises(self):
        row = next(row for row in historical._readable_rows()['entries']
                   if row['owner'] == 'unit-mutation-initializers-source')
        with tempfile.TemporaryDirectory(prefix='runtime120-unit-report-') as temporary:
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
            receipt = {'case': producer.UNIT_CASE,
                       'source': {'head': 'd' * 40},
                       'plan': {'output': str(output), 'report': str(report)},
                       'bindings': {'derivedChecker': checker,
                                    'inputHelper': helper, 'producer': producer_pin},
                       'lockfile': {'sha256': 'e' * 64},
                       'compiler': {'binary': {'path': '/compiler', 'sha256': 'f' * 64},
                                    'scheme': {'path': '/scheme', 'sha256': '1' * 64}}}
            admissions = {
                name: {'generated_entries': {'rust': {}, 'ts': {}},
                       'rust_crate_compilation': {'status': 'passed',
                                                  'strict_clippy': 'passed'}}
                for name in ('statement_block', 'unit_trailing_conditional')}
            observed = {
                'status': 'passed', 'source_head': receipt['source']['head'],
                'source_dirty': False,
                'premises': {
                    row['currentSource']['path']: row['currentSource']['sha256'],
                    checker['path']: checker['sha256'], helper['path']: helper['sha256'],
                    producer_pin['path']: producer_pin['sha256'],
                    gate.CODE: gate_pin['sha256'], 'Cargo.lock': 'e' * 64},
                'tools': {'/compiler': 'f' * 64, '/scheme': '1' * 64},
                'commands': [{'label': name} for name in (
                    'consumer', 'consumer-clippy', 'generated-clippy',
                    'kernel-library-names', 'unknown-library-refusal',
                    'changed-ts-result',
                    *(name + '-' + suffix
                      for name in admissions
                      for suffix in ('ts-source', 'rust-source',
                                     'cargo-check', 'clippy')))],
                'rust_consumer_tests': 1,
                'measured': {'cases': 95, 'routes': 344, 'replays': 126},
                'typescript': {'cases': 95, 'changed_result_rejected': True,
                               'library_report_controls': {
                                   'unknown_missing_library_refused': True}},
                'source_refusals': {name + '-' + target: ['refused']
                                    for name in ('pure_effect', 'missing_disclose')
                                    for target in ('rust', 'ts')},
                'statement_source_admissions': admissions,
                'compile_fail': {name: [code] for name, code in (
                    ('wrong_type', 'E0308'), ('wrong_result', 'E0308'),
                    ('double_execute', 'E0382'),
                    ('wrong_statement_type', 'E0308'),
                    ('wrong_statement_result', 'E0308'),
                    ('double_execute_statement', 'E0382'))}}

            def check(value):
                report.write_text(json.dumps(value))
                return gate._checker_result(receipt, claim_pin, child_pid)

            pins = check(observed)
            self.assertEqual(pins['checkerReport']['sha256'],
                             hashlib.sha256(report.read_bytes()).hexdigest())
            for mutation in ('wrong-head', 'missing-premise', 'missing-clippy',
                             'wrong-compile-code', 'missing-statement', 'top-source'):
                changed = json.loads(json.dumps(observed))
                if mutation == 'wrong-head':
                    changed['source_head'] = '0' * 40
                elif mutation == 'missing-premise':
                    changed['premises'].pop(checker['path'])
                elif mutation == 'missing-clippy':
                    changed['commands'] = [command for command in changed['commands']
                                           if command['label'] != 'generated-clippy']
                elif mutation == 'wrong-compile-code':
                    changed['compile_fail']['wrong_statement_result'] = ['E0382']
                elif mutation == 'missing-statement':
                    changed['statement_source_admissions'].pop('statement_block')
                else:
                    changed['source'] = row['currentSource']['path']
                with self.subTest(mutation=mutation), self.assertRaisesRegex(
                        ValueError, 'checker passed report|Unit initializer consumer'):
                    check(changed)


if __name__ == '__main__':
    unittest.main()
