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

"""Source-only adapter tests; no real signature, GO, checker or SDK work."""

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock

import current_extended_sources_runtime120 as helper
import current_readable_sdk_runtime120_execution_gate as gate


class Runtime120OneCaseAdapterTests(unittest.TestCase):
    def tearDown(self):
        helper._CAPABILITY = None
        helper._CAPABILITY_PID = None

    def test_no_locator_or_missing_signed_claim_refuses(self):
        with self.assertRaisesRegex(ValueError, 'separate signed runtime120 SDK-execution grant'):
            helper.inputs(readable_sdk=True, readable_profile='runtime120-readable16-v1')
        with tempfile.TemporaryDirectory(prefix='runtime120-missing-claim-') as temporary:
            read_fd, write_fd = os.pipe()
            try:
                paths = {key: str(Path(temporary) / key) for key in helper._LOCATORS[:-1]}
                paths[helper._LOCATORS[-1]] = str(read_fd)
                with mock.patch.dict(os.environ, paths), \
                     mock.patch.object(gate, 'inspect_signed', side_effect=ValueError(
                         'fresh finite one-use signed GO or claim differs')):
                    with self.assertRaisesRegex(ValueError, 'claim differs'):
                        helper.readable_sdk_profile(True, 'runtime120-readable16-v1')
            finally:
                os.close(read_fd)
                os.close(write_fd)
        with tempfile.TemporaryDirectory(prefix='runtime120-no-signature-') as temporary:
            root = Path(temporary).resolve(strict=False)
            with self.assertRaises(FileNotFoundError):
                gate.execute(root / 'authority.json', root / 'receipt.json',
                             root / 'go.json')
            self.assertEqual(list(root.iterdir()), [])

    def test_off_main_thread_refuses_before_signature_or_claim(self):
        failures = []
        with mock.patch.object(gate, 'inspect_signed') as signed:
            def off_thread():
                try:
                    gate.execute('/missing/authority', '/missing/receipt', '/missing/go')
                except ValueError as error:
                    failures.append(str(error))
            worker = threading.Thread(target=off_thread)
            worker.start()
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())
            signed.assert_not_called()
        self.assertEqual(failures, [
            'one-case SDK launcher requires the main thread for signal supervision'])

    def test_pipe_claim_nonce_and_second_child_refusals_without_real_go(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-child-claim-') as temporary:
            root = Path(temporary).resolve(strict=False)
            root.chmod(0o700)
            claim_path, go_path = root / 'output.go.claim', root / 'go.json'
            token = b't' * 32
            now = time.time()
            go = {'nonce': 'a' * 32, 'issuedAt': now - 60,
                  'expiresAt': now + 60}
            go_path.write_text(json.dumps(go))
            go_sha = hashlib.sha256(go_path.read_bytes()).hexdigest()
            admission = {'claim': str(claim_path),
                         'case': gate.preflight.CASE,
                         'authority': {'sha256': '1' * 64},
                         'go': {'sha256': go_sha},
                         'preflight': {'sha256': '2' * 64}}
            claim = {'schema': 'compact-runtime120-local-go-claim/v1',
                     'authoritySHA256': '1' * 64,
                     'goSHA256': go_sha, 'preflightSHA256': '2' * 64,
                     'nonce': go['nonce'],
                     'tokenSHA256': hashlib.sha256(token).hexdigest(),
                     'parentPid': os.getppid(), 'startedAt': now}
            claim_path.write_text(json.dumps(claim))
            locators = {'RUNTIME120_LOCAL_AUTHORITY': str(root / 'authority.json'),
                        'RUNTIME120_LOCAL_PREFLIGHT': str(root / 'receipt.json'),
                        'RUNTIME120_LOCAL_GO': str(go_path),
                        'RUNTIME120_LOCAL_CLAIM': str(claim_path)}

            def call_with_token():
                read_fd, write_fd = os.pipe()
                os.write(write_fd, token)
                os.close(write_fd)
                locators['RUNTIME120_LOCAL_CAP_FD'] = str(read_fd)
                try:
                    with mock.patch.dict(os.environ, locators), \
                         mock.patch.object(gate, 'inspect_signed', return_value=admission), \
                         mock.patch.object(gate.receipts, '_source', return_value={'head': '3' * 40}):
                        return helper.readable_sdk_profile(True, 'runtime120-readable16-v1')
                finally:
                    if os.access('/dev/fd/' + str(read_fd), os.F_OK):
                        os.close(read_fd)

            claim['nonce'] = 'b' * 32
            claim_path.write_text(json.dumps(claim))
            with self.assertRaisesRegex(ValueError, 'child claim differs'):
                call_with_token()
            claim['nonce'] = go['nonce']
            claim_path.write_text(json.dumps(claim))
            self.assertEqual(call_with_token(), 'runtime120-readable16-v1')
            self.assertTrue(Path(str(claim_path) + '.child').is_file())
            helper._CAPABILITY = None
            helper._CAPABILITY_PID = None
            with self.assertRaises(FileExistsError):
                call_with_token()

    def test_exact_default_source_environment_and_current_838_inputs(self):
        with mock.patch.object(helper, '_capability', return_value={
                'sourceHead': 'test', 'case': gate.preflight.CASE}):
            original = helper.ROOT / 'examples/rust_backend/constant_vector_projection.compact'
            selected = helper.source(original)
            self.assertTrue(selected.is_file())
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable source'):
                helper.source(helper.ROOT / 'examples/rust_backend/constant_valued_vector_indices.compact')
            with mock.patch.object(helper, 'inspect_unarmed', return_value={}):
                env = {}
                self.assertEqual(helper.current_environment(
                    env, readable_sdk=True, readable_profile='runtime120-readable16-v1'),
                    helper.INPUT_AGGREGATE_SHA256)
                self.assertEqual(env['COMPACT_RUNTIME120_READABLE_SDK_EPOCH'],
                                 helper.INPUT_AGGREGATE_SHA256)
                with self.assertRaisesRegex(ValueError, 'mixed inherited runtime120'):
                    helper.current_environment(env, readable_sdk=True,
                                               readable_profile='runtime120-readable16-v1')
            paths = helper.inputs(readable_sdk=True,
                                  readable_profile='runtime120-readable16-v1')
            relatives = {path.relative_to(helper.ROOT).as_posix() for path in paths}
            self.assertIn('runtime-rs/src/recording/external_call.rs', relatives)
            self.assertIn('runtime-rs/src/transaction/external_call.rs', relatives)
            self.assertEqual(len(relatives), len(paths))
            golden_root, _ = helper.goldens(selected, readable_sdk=True,
                                            readable_profile='runtime120-readable16-v1')
            self.assertTrue((golden_root / 'lib.raw.rs').is_file())

    def test_second_projection_source_and_goldens_are_case_bound(self):
        original = helper.ROOT / 'examples/rust_backend/constant_vector_projection.compact'
        indices = helper.ROOT / 'examples/rust_backend/constant_valued_vector_indices.compact'
        capability = {'sourceHead': 'test', 'case': gate.preflight.INDICES_CASE}
        with mock.patch.object(helper, '_capability', return_value=capability):
            selected = helper.source(indices)
            self.assertTrue(selected.is_file())
            self.assertIn('strict-field-successors', str(selected))
            golden_root, _ = helper.goldens(
                selected, readable_sdk=True, readable_profile='runtime120-readable16-v1')
            self.assertTrue((golden_root / 'lib.raw.rs').is_file())
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable source'):
                helper.source(original)
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable goldens'):
                helper.goldens(helper.ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/examples/rust_backend/constant_vector_projection.compact',
                               readable_sdk=True, readable_profile='runtime120-readable16-v1')

    def test_map_size_source_and_ten_goldens_are_case_bound(self):
        map_source = helper.ROOT / 'examples/rust_backend/map_size_expression.compact'
        indices = helper.ROOT / 'examples/rust_backend/constant_valued_vector_indices.compact'
        capability = {'sourceHead': 'test', 'case': gate.preflight.MAP_CASE}
        with mock.patch.object(helper, '_capability', return_value=capability):
            selected = helper.source(map_source)
            self.assertTrue(selected.is_file())
            signed = helper.policy.expected_goldens('map-size-expression-source')
            self.assertEqual(len(signed['goldens']), 10)
            golden_root, _ = helper.goldens(
                selected, readable_sdk=True,
                readable_profile='runtime120-readable16-v1')
            self.assertTrue((golden_root / 'lib.raw.rs').is_file())
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable source'):
                helper.source(indices)
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable goldens'):
                helper.goldens(helper.ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/examples/rust_backend/constant_valued_vector_indices.compact',
                               readable_sdk=True,
                               readable_profile='runtime120-readable16-v1')

    def test_field_return_source_and_seven_goldens_are_case_bound(self):
        field_source = helper.ROOT / 'examples/rust_backend/field_return_wrappers.compact'
        map_source = helper.ROOT / 'examples/rust_backend/map_size_expression.compact'
        capability = {'sourceHead': 'test', 'case': gate.preflight.FIELD_CASE}
        with mock.patch.object(helper, '_capability', return_value=capability):
            selected = helper.source(field_source)
            self.assertTrue(selected.is_file())
            signed = helper.policy.expected_goldens('field-return-wrappers-source')
            self.assertEqual(len(signed['goldens']), 7)
            golden_root, _ = helper.goldens(
                selected, readable_sdk=True,
                readable_profile='runtime120-readable16-v1')
            self.assertTrue((golden_root / 'lib.raw.rs').is_file())
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable source'):
                helper.source(map_source)
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable goldens'):
                helper.goldens(helper.ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/examples/rust_backend/map_size_expression.compact',
                               readable_sdk=True,
                               readable_profile='runtime120-readable16-v1')

    def test_tuple_return_source_and_ten_goldens_are_case_bound(self):
        field_source = helper.ROOT / 'examples/rust_backend/tuple_return_wrappers.compact'
        map_source = helper.ROOT / 'examples/rust_backend/map_size_expression.compact'
        capability = {'sourceHead': 'test', 'case': gate.preflight.TUPLE_CASE}
        with mock.patch.object(helper, '_capability', return_value=capability):
            selected = helper.source(field_source)
            self.assertTrue(selected.is_file())
            signed = helper.policy.expected_goldens('tuple-return-wrappers-source')
            self.assertEqual(len(signed['goldens']), 10)
            golden_root, _ = helper.goldens(
                selected, readable_sdk=True,
                readable_profile='runtime120-readable16-v1')
            self.assertTrue((golden_root / 'lib.raw.rs').is_file())
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable source'):
                helper.source(map_source)
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable goldens'):
                helper.goldens(helper.ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/examples/rust_backend/map_size_expression.compact',
                               readable_sdk=True,
                               readable_profile='runtime120-readable16-v1')

    def test_unit_initializers_source_and_seventeen_goldens_are_case_bound(self):
        unit_source = helper.ROOT / 'examples/rust_backend/unit_mutation_initializers.compact'
        tuple_source = helper.ROOT / 'examples/rust_backend/tuple_return_wrappers.compact'
        capability = {'sourceHead': 'test', 'case': gate.preflight.UNIT_CASE}
        with mock.patch.object(helper, '_capability', return_value=capability):
            selected = helper.source(unit_source)
            self.assertTrue(selected.is_file())
            signed = helper.policy.expected_goldens('unit-mutation-initializers-source')
            self.assertEqual(len(signed['goldens']), 17)
            golden_root, _ = helper.goldens(
                selected, readable_sdk=True,
                readable_profile='runtime120-readable16-v1')
            self.assertTrue((golden_root / 'lib.raw.rs').is_file())
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable source'):
                helper.source(tuple_source)
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable goldens'):
                helper.goldens(tuple_source, readable_sdk=True,
                               readable_profile='runtime120-readable16-v1')

    def test_direct_fold_ten_sources_and_fifty_goldens_are_case_bound(self):
        rows = [row for row in helper.historical._readable_rows()['entries']
                if row['owner'] in helper.CASE_OWNERS['direct-fold']]
        self.assertEqual(len(rows), 10)
        self.assertEqual(len(helper.CASE_OWNERS['direct-fold']), 10)
        capability = {'sourceHead': 'test', 'case': gate.preflight.FOLD_CASE}
        with mock.patch.object(helper, '_capability', return_value=capability):
            count = 0
            for row in rows:
                original = helper.ROOT / row['originalSource']['path']
                selected = helper.source(original)
                self.assertEqual(selected, helper.ROOT / row['currentSource']['path'])
                signed = helper.policy.expected_goldens(row['owner'])
                self.assertEqual(len(signed['goldens']), 5)
                golden_root, _ = helper.goldens(
                    selected, readable_sdk=True,
                    readable_profile='runtime120-readable16-v1')
                self.assertTrue((golden_root / 'lib.raw.rs').is_file())
                count += len(signed['goldens'])
            self.assertEqual(count, 50)
            unit = helper.ROOT / 'examples/rust_backend/unit_mutation_initializers.compact'
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable source'):
                helper.source(unit)
            with self.assertRaisesRegex(ValueError, 'only signed one-case readable goldens'):
                helper.goldens(unit, readable_sdk=True,
                               readable_profile='runtime120-readable16-v1')

    def _mocked_launch(self, mode):
        with tempfile.TemporaryDirectory(prefix='runtime120-launch-') as temporary:
            root = Path(temporary).resolve(strict=False)
            root.chmod(0o700)
            output, target = root / 'output', root / 'target'
            claim = root / 'output.go.claim'
            receipt = {'case': gate.preflight.CASE, 'plan': {
                'argv': ['/fake/python', '-B', '/fake/checker.py'],
                'output': str(output), 'report': str(root / 'output.report.json'),
                'cargoTarget': str(target),
                'environment': {'COMPACTC_SCHEME': '/fake/compactc-scheme'}},
                'tools': {'cargo': {'path': '/fake/cargo'},
                          'node': {'path': '/fake/node'},
                          'sha256sum': {'path': '/fake/sha256sum'},
                          'python': {'path': '/fake/python'}}}
            receipt_raw = json.dumps(receipt).encode()
            receipt_pin = {'sha256': hashlib.sha256(receipt_raw).hexdigest()}
            go_raw = json.dumps({'nonce': 'a' * 32,
                                 'expiresAt': time.time() + 60}).encode()
            go_pin = {'sha256': hashlib.sha256(go_raw).hexdigest()}
            admission = {'claim': str(claim), 'preflight': receipt_pin,
                         'authority': {'sha256': '1' * 64}, 'go': go_pin,
                         'maxSeconds': 0 if mode == 'timeout' else 5}

            class Checker:
                pid = 12345
                returncode = 0 if mode in ('leader-exits', 'watchdog-triggered') else None

                def wait(self, timeout):
                    if self.returncode is None:
                        self.returncode = -signal.SIGTERM
                    return self.returncode

                def poll(self):
                    return self.returncode

            class Watcher:
                returncode = None

                def poll(self):
                    return self.returncode

                def wait(self, timeout):
                    Path(str(claim) + '.watchdog.json').write_text(json.dumps({
                        'schema': 'compact-runtime120-local-watchdog/v1',
                        'reason': ('PARENT_EOF' if mode == 'watchdog-triggered'
                                   else 'CLEAN_PARENT_RELEASE'),
                        'checkerGroup': 12345, 'qualified': False}))
                    self.returncode = 0
                    return 0

            process = Checker()
            watcher = Watcher()
            ready = ([], [], []) if mode == 'stalled-ready' else ([1], [], [])
            launches = []
            def spawn(*_args, **kwargs):
                launches.append(kwargs)
                if len(launches) == 1:
                    process.held_token_reader = os.dup(kwargs['pass_fds'][0])
                    return process
                return watcher
            actual_external = gate.external
            def external_stub(path, **kwargs):
                if Path(path) == root / 'receipt.json':
                    return receipt_raw, receipt_pin
                if Path(path) == root / 'go.json':
                    return go_raw, go_pin
                return actual_external(path, **kwargs)
            with mock.patch.object(gate, 'inspect_signed', return_value=admission), \
                 mock.patch.object(gate, 'external', side_effect=external_stub), \
                 mock.patch.object(gate.receipts, 'load_receipt', return_value=receipt), \
                 mock.patch.object(gate.receipts, 'verify', return_value={}), \
                 mock.patch.object(gate.shutil, 'which', side_effect=lambda name, path: '/fake/' + name), \
                 mock.patch.object(gate.subprocess, 'Popen', side_effect=spawn), \
                 mock.patch.object(gate.select, 'select', return_value=ready), \
                 mock.patch.object(gate.os, 'read', return_value=b'R'), \
                 mock.patch.object(gate.time, 'sleep'), \
                 mock.patch.object(gate.os, 'killpg') as kill:
                with self.assertRaisesRegex(ValueError, 'retain claim and result evidence'):
                    gate.execute(root / 'authority.json', root / 'receipt.json',
                                 root / 'go.json')
            os.close(process.held_token_reader)
            self.assertEqual([call.args for call in kill.call_args_list], [
                (process.pid, signal.SIGTERM), (process.pid, signal.SIGKILL)])
            self.assertTrue(claim.is_file())
            self.assertTrue(Path(str(claim) + '.stdout').is_file())
            self.assertTrue(Path(str(claim) + '.stderr').is_file())
            result = json.loads(Path(str(claim) + '.result.json').read_text())
            self.assertFalse(result['qualified'])
            return result

    def test_mocked_timeout_retains_claim_logs_and_result_without_sdk(self):
        result = self._mocked_launch('timeout')
        self.assertEqual(result['status'], 'SDK_CHECKER_FAILED_RETAINED', result)
        self.assertTrue(result['timedOut'])

    def test_leader_exits_first_still_kills_descendant_group(self):
        result = self._mocked_launch('leader-exits')
        self.assertFalse(result['timedOut'])
        self.assertEqual(result['status'], 'SDK_EXIT_0_UNVERIFIED_RETAINED')
        self.assertIn('child', result['checkerBindingError'].lower())

    def test_stalled_watchdog_ready_refuses_before_token_release(self):
        result = self._mocked_launch('stalled-ready')
        self.assertEqual(result['status'], 'SDK_LAUNCH_FAILED_RETAINED')
        self.assertIn('watchdog did not arm', result['error'])

    def test_watchdog_kill_cannot_be_reported_as_success(self):
        result = self._mocked_launch('watchdog-triggered')
        self.assertEqual(result['status'], 'SDK_WATCHDOG_TRIGGERED_RETAINED')
        self.assertEqual(result['watchdogReason'], 'PARENT_EOF')

    def test_exit_zero_requires_exact_child_and_passed_report(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-result-binding-') as temporary:
            root = Path(temporary).resolve(strict=False)
            output = root / 'output'
            generated = output / 'generated/contract'
            generated.mkdir(parents=True)
            (generated / 'lib.rs').write_text('generated Rust')
            (generated / 'index.js').write_text('generated TypeScript')
            claim_pin = {'sha256': '1' * 64}
            child = root / 'output.go.claim.child'
            child.write_text(json.dumps({'claimSHA256': claim_pin['sha256'],
                                         'childPid': 12345}))
            bindings = {'inputHelper': {'path': 'helper.py', 'sha256': '2' * 64},
                        'derivedChecker': {'path': 'checker.py', 'sha256': '8' * 64},
                        'producer': {'path': 'producer.py', 'sha256': '3' * 64}}
            receipt = {'case': gate.preflight.CASE,
                       'plan': {'output': str(output),
                                'report': str(root / 'output.report.json')},
                       'bindings': bindings,
                       'lockfile': {'sha256': '4' * 64},
                       'compiler': {
                           'binary': {'path': '/compiler', 'sha256': '5' * 64},
                           'scheme': {'path': '/scheme', 'sha256': '6' * 64}}}
            report = {'status': 'passed', 'source': 'current.compact',
                      'commands': [{'label': 'mock'}], 'typescript': {'capture': 'mock'},
                      'premises': {'current.compact': '7' * 64,
                                   'checker.py': '8' * 64,
                                   'helper.py': '2' * 64,
                                   'producer.py': '3' * 64,
                                   gate.CODE: hashlib.sha256(
                                       (gate.ROOT / gate.CODE).read_bytes()).hexdigest(),
                                   'Cargo.lock': '4' * 64},
                      'tools': {'/compiler': '5' * 64, '/scheme': '6' * 64}}
            report_path = root / 'output.report.json'
            report_path.write_text(json.dumps(report))
            with mock.patch.object(gate.candidate.historical, '_readable_rows',
                                   return_value={'entries': [{
                                       'owner': 'constant-vector-projection-source',
                                       'currentSource': {'path': 'current.compact',
                                                         'sha256': '7' * 64}}]}):
                verified = gate._checker_result(receipt, claim_pin, 12345)
                self.assertEqual(set(verified), {
                    'childClaim', 'checkerReport', 'generatedRust', 'generatedTypeScript'})
                child.write_text(json.dumps({'claimSHA256': claim_pin['sha256'],
                                             'childPid': 12346}))
                with self.assertRaisesRegex(ValueError, 'checker child claim required'):
                    gate._checker_result(receipt, claim_pin, 12345)
                child.write_text(json.dumps({'claimSHA256': claim_pin['sha256'],
                                             'childPid': 12345}))
                report['status'] = 'incomplete'
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['status'] = 'passed'
                report['premises']['checker.py'] = '9' * 64
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['premises']['checker.py'] = '8' * 64
            receipt['case'] = gate.preflight.INDICES_CASE
            report.update(status='passed', source='indices-current.compact')
            report['premises']['indices-current.compact'] = '8' * 64
            report_path.write_text(json.dumps(report))
            with mock.patch.object(gate.candidate.historical, '_readable_rows',
                                   return_value={'entries': [{
                                       'owner': 'constant-valued-vector-indices-source',
                                       'currentSource': {'path': 'indices-current.compact',
                                                         'sha256': '8' * 64}}]}):
                self.assertIn('checkerReport', gate._checker_result(
                    receipt, claim_pin, 12345))
                report['premises']['indices-current.compact'] = '9' * 64
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['premises']['indices-current.compact'] = '8' * 64
                report['source'] = 'current.compact'
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)

            receipt['case'] = gate.preflight.MAP_CASE
            report.pop('source')
            report['premises']['map-current.compact'] = 'a' * 64
            report['rust_consumer_tests'] = 8
            report['typescript']['changed_result_rejected'] = True
            report['source_refusals'] = {'pure_query': 'refused',
                                        'wrong_result': 'refused'}
            report['compile_fail'] = {'wrong_type': ['E0308'],
                                      'double_execute': ['E0382']}
            report_path.write_text(json.dumps(report))
            with mock.patch.object(gate.candidate.historical, '_readable_rows',
                                   return_value={'entries': [{
                                       'owner': 'map-size-expression-source',
                                       'currentSource': {'path': 'map-current.compact',
                                                         'sha256': 'a' * 64}}]}):
                self.assertIn('checkerReport', gate._checker_result(
                    receipt, claim_pin, 12345))
                report['source'] = 'map-current.compact'
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report.pop('source')
                report['premises']['map-current.compact'] = 'b' * 64
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['premises']['map-current.compact'] = 'a' * 64
                report['rust_consumer_tests'] = 7
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'consumer and refusal accounting'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['rust_consumer_tests'] = 8
                report['compile_fail']['wrong_type'] = ['E999']
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'consumer and refusal accounting'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['compile_fail']['wrong_type'] = ['E0308']
                report['typescript']['changed_result_rejected'] = False
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'consumer and refusal accounting'):
                    gate._checker_result(receipt, claim_pin, 12345)

            receipt['case'] = gate.preflight.FIELD_CASE
            report['premises']['field-current.compact'] = 'b' * 64
            report['rust_consumer_tests'] = 1
            report['measured'] = {'cases': 36, 'routes': 135, 'replays': 56}
            report['typescript'] = {'capture': 'mock', 'cases': 36,
                                    'changed_result_rejected': True,
                                    'library_report_controls': {
                                        'unknown_missing_library_refused': True}}
            report['source_refusals'] = {name + '-' + target: ['refused']
                                         for name in ('pure_effect', 'missing_disclose')
                                         for target in ('rust', 'ts')}
            report['compile_fail'] = {'wrong_type': ['E0308'],
                                      'double_execute': ['E0382']}
            report_path.write_text(json.dumps(report))
            with mock.patch.object(gate.candidate.historical, '_readable_rows',
                                   return_value={'entries': [{
                                       'owner': 'field-return-wrappers-source',
                                       'currentSource': {'path': 'field-current.compact',
                                                         'sha256': 'b' * 64}}]}):
                self.assertIn('checkerReport', gate._checker_result(
                    receipt, claim_pin, 12345))
                report['source'] = 'field-current.compact'
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report.pop('source')
                report['premises']['field-current.compact'] = 'a' * 64
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['premises']['field-current.compact'] = 'b' * 64
                report['premises']['checker.py'] = '9' * 64
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'passed report'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['premises']['checker.py'] = '8' * 64
                report['measured']['replays'] = 55
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'consumer and refusal accounting'):
                    gate._checker_result(receipt, claim_pin, 12345)
                report['measured']['replays'] = 56
                report['typescript']['cases'] = 35
                report_path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, 'consumer and refusal accounting'):
                    gate._checker_result(receipt, claim_pin, 12345)

    def test_separate_watchdog_eof_and_clean_release_without_sdk(self):
        for mode in ('eof', 'clean', 'deadline'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(
                    prefix='runtime120-watchdog-') as temporary:
                root = Path(temporary).resolve(strict=False)
                live_read, live_write = os.pipe()
                ready_read, ready_write = os.pipe()
                try:
                    if mode == 'eof':
                        os.close(live_write)
                        live_write = None
                    if mode == 'clean':
                        os.write(live_write, b'C')
                    deadline = time.monotonic() + (0.2 if mode == 'deadline' else 10)
                    with mock.patch.object(gate.os, 'killpg') as kill, \
                         mock.patch.object(gate.time, 'sleep'):
                        reason = gate.watchdog(12345, live_read, ready_write,
                                               deadline, root / 'watchdog.json')
                    live_read = ready_write = None
                    self.assertEqual(os.read(ready_read, 1), b'R')
                    self.assertEqual(reason, {'eof': 'PARENT_EOF',
                                              'clean': 'CLEAN_PARENT_RELEASE',
                                              'deadline': 'DEADLINE_OR_INVALID_RELEASE'}[mode])
                    self.assertEqual(len(kill.call_args_list), 0 if mode == 'clean' else 2)
                    self.assertEqual(json.loads((root / 'watchdog.json').read_text())['reason'],
                                     reason)
                finally:
                    for fd in (live_read, live_write, ready_read, ready_write):
                        if fd is not None:
                            os.close(fd)


if __name__ == '__main__':
    unittest.main()
