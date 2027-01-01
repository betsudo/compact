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

"""Exact direct-Fold derivation and source-only report refusal controls."""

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
import current_readable_sdk_runtime120_direct_fold_derivation as derived
import current_readable_sdk_runtime120_toolchain_preflight as producer
import current_readable_sdk_runtime120_execution_gate as gate
import verify_current_readable_sdk_runtime120_preflight as verifier


class StaticRuntime120DirectFoldTests(unittest.TestCase):
    def test_producer_and_verifier_bind_ten_owners_and_fifty_goldens(self):
        selected = producer.CASES[producer.FOLD_CASE]
        self.assertEqual(selected['schema'], verifier.CASES[producer.FOLD_CASE]['schema'])
        self.assertEqual(selected['owners'], verifier.CASES[producer.FOLD_CASE]['owners'])
        self.assertEqual(len(selected['owners']), 10)
        self.assertEqual(selected['goldens'], 50)
        self.assertEqual(producer._binding_paths(producer.FOLD_CASE),
                         {name: candidate.physical._physical_file(path)[1]
                          for name, path in verifier._binding_paths(
                              producer.FOLD_CASE).items()})

    def test_static_copy_is_exact_and_unarmed(self):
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

    def test_unreviewed_derivation_and_missing_original_refuse(self):
        original = candidate.physical._physical

        def changed(pin):
            body = original(pin)
            return body + b'\n# changed\n' if pin == derived.DERIVED else body

        with mock.patch.object(candidate.physical, '_physical', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'unreviewed text change'):
                derived._derivation()

        def missing(pin):
            if pin == derived.ORIGINAL:
                raise FileNotFoundError(pin['path'])
            return original(pin)

        with mock.patch.object(candidate.physical, '_physical', side_effect=missing):
            with self.assertRaisesRegex(FileNotFoundError, 'check_direct_fold.py'):
                derived._derivation()

    def test_direct_profiles_refuse_before_output(self):
        script = candidate.ROOT / derived.DERIVED['path']
        with tempfile.TemporaryDirectory(prefix='runtime120-fold-refusal-') as temporary:
            root = Path(temporary)
            for profile, expected in (
                ('runtime120-readable16-v1',
                 'separate signed runtime120 SDK-execution grant required'),
                (historical.PR831_PROFILE, 'invalid choice'),
            ):
                with self.subTest(profile=profile):
                    output = root / (profile + '-output')
                    report = root / (profile + '-report.json')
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

    def test_report_requires_all_generations_legacy_and_refusals(self):
        rows = [row for row in historical._readable_rows()['entries']
                if row['owner'] in producer.FOLD_OWNERS]
        definitions_path = ('tools/compact-rust-backend/tests/direct_fold/'
                            'sources.json')
        definitions = json.loads((candidate.ROOT / definitions_path).read_text())
        names = [row['source'] for row in definitions]
        self.assertEqual((len(rows), len(names)), (10, 21))
        with tempfile.TemporaryDirectory(prefix='runtime120-fold-report-') as temporary:
            root = Path(temporary).resolve(strict=False)
            output, report = root / 'output', root / 'output.report.json'
            generated = output / 'generated'
            generated.mkdir(parents=True)
            assets = {}
            for name in names:
                folder = generated / name / 'contract'
                folder.mkdir(parents=True)
                values = {}
                for relative, body in (('contract/lib.rs', 'rust ' + name),
                                       ('contract/index.js', 'ts ' + name)):
                    path = generated / name / relative
                    path.write_text(body)
                    values[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
                assets[name] = {'assets': values}
            child = root / 'output.go.claim.child'
            claim_pin = {'sha256': 'a' * 64}
            child_pid = 123
            child.write_text(json.dumps({'claimSHA256': claim_pin['sha256'],
                                         'childPid': child_pid}))
            checker = {'path': derived.DERIVED['path'],
                       'sha256': derived.DERIVED['sha256']}
            helper = {'path': 'tools/compact-rust-backend/current_extended_sources_runtime120.py',
                      'sha256': 'b' * 64}
            producer_pin = {'path': 'tools/compact-rust-backend/current_readable_sdk_runtime120_toolchain_preflight.py',
                            'sha256': 'c' * 64}
            gate_pin = candidate.physical._physical_file(gate.CODE)[1]
            receipt = {'case': producer.FOLD_CASE,
                       'plan': {'output': str(output), 'report': str(report)},
                       'bindings': {'derivedChecker': checker,
                                    'inputHelper': helper, 'producer': producer_pin},
                       'lockfile': {'sha256': 'e' * 64},
                       'compiler': {'binary': {'path': '/compiler', 'sha256': 'f' * 64},
                                    'scheme': {'path': '/scheme', 'sha256': '1' * 64}}}
            legacy = {'tests': 2, 'cases': 16, 'rust_route_executions': 32,
                      'successful_recorded_replays': 3,
                      'measured_cohorts': [
                          {'name': 'legacy_empty_operand_failures',
                           'cases': 8, 'routes': 16, 'replays': 2},
                          {'name': 'legacy_two_operand_failures',
                           'cases': 8, 'routes': 16, 'replays': 1}]}
            negatives = {'wrong_counter_capture': 'E0308',
                         'wrong_capture': 'E0308',
                         'wrong_second_length': 'E0308',
                         'wrong_unit_item': 'E0308', 'bare_string': 'E0308',
                         'owned_reuse': 'E0382', 'program_reuse': 'E0382',
                         'wrong_callback': 'E0053',
                         'wrong_empty_witness': 'E0053'}
            refusals = {name + '-' + target: ['refused']
                        for name in ('wrong_accumulator', 'wrong_length',
                                     'pure_effect', 'missing_disclose')
                        for target in ('rust', 'ts')}
            commands = {*(('generate-' + name) for name in names),
                        'typescript', 'kernel-library-names',
                        'unknown-library-refusal', 'resolve', 'consumer',
                        'legacy-consumer', 'consumer-clippy',
                        'changed-ts-result', 'render-legacy_empty',
                        'render-legacy_two', *refusals, *negatives}
            observed = {
                'status': 'passed',
                'premises': {
                    **{row['currentSource']['path']: row['currentSource']['sha256']
                       for row in rows},
                    definitions_path: candidate.physical._physical_file(
                        definitions_path)[1]['sha256'],
                    checker['path']: checker['sha256'],
                    helper['path']: helper['sha256'],
                    producer_pin['path']: producer_pin['sha256'],
                    gate.CODE: gate_pin['sha256'], 'Cargo.lock': 'e' * 64},
                'tools': {'/compiler': 'f' * 64, '/scheme': '1' * 64},
                'commands': [{'label': name} for name in sorted(commands)],
                'generated': assets, 'rust_consumer_tests': 50,
                'typescript': {'stateful_cases': 50, 'successes': 37,
                               'refusals': 13, 'changed_result_rejected': True,
                               'library_report_controls': {
                                   'unknown_missing_library_refused': True}},
                'legacy': legacy, 'source_refusals': refusals,
                'compile_fail': {name: [code] for name, code in negatives.items()},
            }

            def check(value):
                report.write_text(json.dumps(value))
                return gate._checker_result(receipt, claim_pin, child_pid)

            pins = check(observed)
            self.assertEqual(len(pins['generatedOutputs']), 21)
            self.assertEqual(pins['generatedRust'],
                             pins['generatedOutputs']['captured']['rust'])
            for mutation in ('missing-signed-source', 'missing-generation',
                             'wrong-asset', 'wrong-legacy', 'wrong-ts-count',
                             'missing-refusal', 'wrong-compile',
                             'missing-command', 'top-source'):
                changed = json.loads(json.dumps(observed))
                if mutation == 'missing-signed-source':
                    changed['premises'].pop(rows[-1]['currentSource']['path'])
                elif mutation == 'missing-generation':
                    changed['generated'].pop('counter-local-capture')
                elif mutation == 'wrong-asset':
                    changed['generated']['captured']['assets']['contract/index.js'] = '0' * 64
                elif mutation == 'wrong-legacy':
                    changed['legacy']['successful_recorded_replays'] = 2
                elif mutation == 'wrong-ts-count':
                    changed['typescript']['refusals'] = 12
                elif mutation == 'missing-refusal':
                    changed['source_refusals'].pop('wrong_length-ts')
                elif mutation == 'wrong-compile':
                    changed['compile_fail']['wrong_callback'] = ['E0308']
                elif mutation == 'missing-command':
                    changed['commands'] = [row for row in changed['commands']
                                           if row['label'] != 'legacy-consumer']
                else:
                    changed['source'] = rows[0]['currentSource']['path']
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    check(changed)


if __name__ == '__main__':
    unittest.main()
