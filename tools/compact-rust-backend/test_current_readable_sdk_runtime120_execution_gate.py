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

"""Source-only one-case authority shape and ordinary local replay refusals."""

import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import current_extended_sources_runtime120 as helper
import current_readable_sdk_runtime120_execution_gate as gate


class Runtime120ExecutionGateTests(unittest.TestCase):
    def test_checker_and_gate_still_refuse_without_signed_go(self):
        with self.assertRaisesRegex(ValueError, 'signed one-use GO required'):
            gate.execute()
        for function in (helper.readable_sdk_profile, helper.current_environment,
                         helper.inputs, helper.source, helper.goldens):
            with self.subTest(function=function.__name__):
                with self.assertRaisesRegex(ValueError, 'signed runtime120 SDK-execution grant required'):
                    function()

    def test_external_evidence_and_duplicate_json_refuse(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-execution-') as temporary:
            root = Path(temporary).resolve(strict=False)
            ordinary = root / 'subject.json'
            ordinary.write_text('{}')
            body, pin = gate.external(ordinary)
            self.assertEqual(body, b'{}')
            self.assertEqual(pin['sha256'], hashlib.sha256(body).hexdigest())
            alias = root / 'alias.json'
            alias.symlink_to(ordinary)
            with self.assertRaisesRegex(ValueError, 'outside-checkout authority evidence'):
                gate.external(alias)
            with self.assertRaisesRegex(ValueError, 'duplicate execution authority field'):
                gate.decode(b'{"grant":1,"grant":2}')
            with self.assertRaises(FileNotFoundError):
                gate._signed(ordinary)

    def test_atomic_claim_refuses_ordinary_replay(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-claim-') as temporary:
            root = Path(temporary).resolve(strict=False)
            claim = root / 'fixed-go.claim'
            pin = gate._claim_once(claim, {'goSHA256': 'a' * 64})
            self.assertEqual(pin['sha256'], hashlib.sha256(claim.read_bytes()).hexdigest())
            self.assertEqual(claim.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                gate._claim_once(claim, {'goSHA256': 'a' * 64})
            self.assertEqual(pin['sha256'], hashlib.sha256(claim.read_bytes()).hexdigest())

    def test_fixed_signed_go_shape_and_stale_refusals_without_real_signatures(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-go-shape-') as temporary:
            root = Path(temporary).resolve(strict=False)
            root.chmod(0o700)
            output = root / 'future-output'
            nonce = 'a' * 32
            authority_pin = {'sha256': '1' * 64}
            receipt_pin = {'sha256': '2' * 64}
            authority = {'output': str(output), 'maxSeconds': 600}
            receipt = {'case': gate.preflight.CASE,
                       'source': {'head': '3' * 40}}
            go = {'schema': gate.GO_SCHEMA, 'grant': gate.GRANT,
                  'platform': gate.PLATFORM, 'case': gate.preflight.CASE,
                  'authoritySHA256': authority_pin['sha256'],
                  'preflightSHA256': receipt_pin['sha256'],
                  'sourceHead': receipt['source']['head'],
                  'output': str(output),
                  'claim': str(root / 'future-output.go.claim'),
                  'nonce': nonce, 'issuedAt': 100, 'expiresAt': 200,
                  'maxSeconds': 300}

            def inspect(candidate, *, claim_state='absent'):
                signed = [(authority, authority_pin, {}), (candidate, {}, {})]
                with mock.patch.object(gate, '_signed', side_effect=signed), \
                     mock.patch.object(gate, '_authority', return_value=(b'', receipt_pin, receipt)):
                    return gate.inspect_signed(root / 'authority.json', root / 'receipt.json',
                                               root / 'go.json', now=150,
                                               claim_state=claim_state)

            self.assertEqual(inspect(go)['status'], 'SIGNED_GO_PREFLIGHT_ONLY')
            self.assertEqual(inspect(go)['preflight'], receipt_pin)
            indices = copy.deepcopy(go)
            receipt['case'] = gate.preflight.INDICES_CASE
            indices.update(schema=gate.INDICES_GO_SCHEMA,
                           grant=gate.INDICES_GRANT,
                           case=gate.preflight.INDICES_CASE)
            self.assertEqual(inspect(indices)['case'], gate.preflight.INDICES_CASE)
            mismatched = copy.deepcopy(indices)
            mismatched['grant'] = gate.GRANT
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(mismatched)
            mismatched = copy.deepcopy(indices)
            mismatched['case'] = gate.preflight.CASE
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(mismatched)
            receipt['case'] = gate.preflight.MAP_CASE
            map_go = copy.deepcopy(go)
            map_go.update(schema=gate.MAP_GO_SCHEMA,
                          grant=gate.MAP_GRANT,
                          case=gate.preflight.MAP_CASE)
            self.assertEqual(inspect(map_go)['case'], gate.preflight.MAP_CASE)
            map_go['grant'] = gate.INDICES_GRANT
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(map_go)
            receipt['case'] = gate.preflight.FIELD_CASE
            field_go = copy.deepcopy(go)
            field_go.update(schema=gate.FIELD_GO_SCHEMA,
                            grant=gate.FIELD_GRANT,
                            case=gate.preflight.FIELD_CASE)
            self.assertEqual(inspect(field_go)['case'], gate.preflight.FIELD_CASE)
            field_go['grant'] = gate.MAP_GRANT
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(field_go)
            receipt['case'] = gate.preflight.TUPLE_CASE
            tuple_go = copy.deepcopy(go)
            tuple_go.update(schema=gate.TUPLE_GO_SCHEMA,
                            grant=gate.TUPLE_GRANT,
                            case=gate.preflight.TUPLE_CASE)
            self.assertEqual(inspect(tuple_go)['case'], gate.preflight.TUPLE_CASE)
            tuple_go['grant'] = gate.FIELD_GRANT
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(tuple_go)
            receipt['case'] = gate.preflight.UNIT_CASE
            unit_go = copy.deepcopy(go)
            unit_go.update(schema=gate.UNIT_GO_SCHEMA,
                           grant=gate.UNIT_GRANT,
                           case=gate.preflight.UNIT_CASE)
            self.assertEqual(inspect(unit_go)['case'], gate.preflight.UNIT_CASE)
            unit_go['grant'] = gate.TUPLE_GRANT
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(unit_go)
            receipt['case'] = gate.preflight.FOLD_CASE
            fold_go = copy.deepcopy(go)
            fold_go.update(schema=gate.FOLD_GO_SCHEMA,
                           grant=gate.FOLD_GRANT,
                           case=gate.preflight.FOLD_CASE)
            self.assertEqual(inspect(fold_go)['case'], gate.preflight.FOLD_CASE)
            fold_go['grant'] = gate.UNIT_GRANT
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(fold_go)
            receipt['case'] = gate.preflight.CASE
            for key, value in (('authoritySHA256', '0' * 64),
                               ('preflightSHA256', '0' * 64),
                               ('sourceHead', '0' * 40),
                               ('output', str(root / 'other-output')),
                               ('platform', 'Linux/aarch64'),
                               ('expiresAt', 100),
                               ('claim', str(root / 'other.claim')),
                               ('nonce', 'not-a-nonce'),
                               ('maxSeconds', 601)):
                changed = copy.deepcopy(go)
                changed[key] = value
                with self.subTest(field=key), self.assertRaisesRegex(
                        ValueError, 'fresh finite one-use signed GO'):
                    inspect(changed)
            (root / 'future-output.go.claim').write_text('used')
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(go)
            self.assertEqual(inspect(go, claim_state='present')['status'],
                             'CLAIMED_GO_PREFLIGHT_ONLY')
            (root / 'future-output.go.claim').unlink()
            with self.assertRaisesRegex(ValueError, 'fresh finite one-use signed GO'):
                inspect(go, claim_state='present')

    def test_authority_binds_exact_preflight_and_refuses_mixed_context(self):
        with tempfile.TemporaryDirectory(prefix='runtime120-authority-') as temporary:
            root = Path(temporary).resolve(strict=False)
            root.chmod(0o700)
            receipt_pin = {'path': str(root / 'receipt.json'),
                           'bytes': 0, 'sha256': '2' * 64}
            code_pin = {'path': gate.CODE, 'bytes': 1, 'sha256': '4' * 64,
                        'mode': '100644'}
            output = root / 'output'
            bindings = {'derivedChecker': {'sha256': '5' * 64},
                        'inputHelper': {'sha256': '6' * 64},
                        'signedPolicySubject': {'sha256': '7' * 64},
                        'signedPolicySignature': {'sha256': '8' * 64}}
            receipt = {'case': gate.preflight.CASE,
                       'source': {'head': '3' * 40}, 'bindings': bindings,
                       'sourceCounts': {'runtimeInputAggregateSHA256': '9' * 64},
                       'plan': {'argv': ['fixed', 'argv'], 'output': str(output),
                                'report': str(root / 'output.report.json'),
                                'cargoTarget': str(root / 'target')}}
            body = json.dumps(receipt).encode()
            receipt_pin['bytes'], receipt_pin['sha256'] = len(body), gate.sha(body)
            subject = {'schema': gate.AUTHORITY_SCHEMA, 'repository': 'betsudo/compact',
                       'grant': gate.GRANT, 'platform': gate.PLATFORM,
                       'case': gate.preflight.CASE,
                       'profile': gate.preflight.EXECUTION_PROFILE,
                       'source': receipt['source'], 'preflight': receipt_pin,
                       'gateCode': code_pin, 'checker': bindings['derivedChecker'],
                       'helper': bindings['inputHelper'],
                       'signedGoldenPolicy': {
                           'subject': bindings['signedPolicySubject'],
                           'signature': bindings['signedPolicySignature']},
                       'runtimeInputAggregateSHA256': '9' * 64,
                       'argv': receipt['plan']['argv'],
                       **{key: receipt['plan'][key] for key in
                          ('output', 'report', 'cargoTarget')},
                       'maxSeconds': 600, 'minimumFreeBytes': gate.MIN_FREE_BYTES,
                       'key': gate.signatures.KEY,
                       'keyring': gate.signatures.KEYRING,
                       'signer': gate.signatures.SIGNER,
                       'notQualifiedFor': gate.NOT_QUALIFIED}

            def check(proposal, checked_body=body, target_free=None):
                target_free = gate.MIN_FREE_BYTES if target_free is None else target_free
                with mock.patch.object(gate.platform, 'system', return_value='Darwin'), \
                     mock.patch.object(gate.platform, 'machine', return_value='arm64'), \
                     mock.patch.object(gate, 'external', return_value=(checked_body, receipt_pin)), \
                     mock.patch.object(gate.receipts, 'load_receipt', return_value=receipt), \
                     mock.patch.object(gate.receipts, 'verify', return_value={
                         'status': 'INDEPENDENT_UNARMED_PREFLIGHT_MATCH',
                         'sdkExecuted': False, 'goIssued': False}), \
                     mock.patch.object(gate.candidate.physical, '_physical_file',
                                       return_value=(b'', code_pin)), \
                     mock.patch.object(gate.shutil, 'disk_usage', side_effect=(
                         SimpleNamespace(free=gate.MIN_FREE_BYTES),
                         SimpleNamespace(free=target_free))):
                    return gate._authority(proposal, root / 'receipt.json')

            self.assertEqual(check(subject)[1], receipt_pin)
            for key, changed in (('profile', 'pr831-cohort-v1'),
                                 ('source', {'head': '0' * 40}),
                                 ('preflight', {'sha256': '0' * 64}),
                                 ('argv', ['mixed', 'argv']),
                                 ('maxSeconds', gate.MAX_SECONDS + 1)):
                other = copy.deepcopy(subject)
                other[key] = changed
                with self.subTest(field=key), self.assertRaisesRegex(
                        ValueError, 'exact one-case Mac authority differs'):
                    check(other)
            with self.assertRaisesRegex(ValueError, 'receipt changed'):
                check(subject, checked_body=b'{}')
            with self.assertRaisesRegex(ValueError, 'cargoTarget disk budget below 30 GiB'):
                check(subject, target_free=gate.MIN_FREE_BYTES - 1)
            receipt['case'] = gate.preflight.INDICES_CASE
            body_indices = json.dumps(receipt).encode()
            receipt_pin['bytes'], receipt_pin['sha256'] = (
                len(body_indices), gate.sha(body_indices))
            indices = copy.deepcopy(subject)
            indices.update(schema=gate.INDICES_AUTHORITY_SCHEMA,
                           grant=gate.INDICES_GRANT,
                           case=gate.preflight.INDICES_CASE)
            indices['preflight'] = receipt_pin
            self.assertEqual(check(indices, checked_body=body_indices)[1], receipt_pin)
            indices['grant'] = gate.GRANT
            with self.assertRaisesRegex(ValueError, 'exact one-case Mac authority differs'):
                check(indices, checked_body=body_indices)
            receipt['case'] = gate.preflight.MAP_CASE
            body_map = json.dumps(receipt).encode()
            receipt_pin['bytes'], receipt_pin['sha256'] = (
                len(body_map), gate.sha(body_map))
            map_subject = copy.deepcopy(subject)
            map_subject.update(schema=gate.MAP_AUTHORITY_SCHEMA,
                               grant=gate.MAP_GRANT,
                               case=gate.preflight.MAP_CASE)
            map_subject['preflight'] = receipt_pin
            self.assertEqual(check(map_subject, checked_body=body_map)[1], receipt_pin)
            map_subject['grant'] = gate.INDICES_GRANT
            with self.assertRaisesRegex(ValueError, 'exact one-case Mac authority differs'):
                check(map_subject, checked_body=body_map)
            receipt['case'] = gate.preflight.TUPLE_CASE
            body_tuple = json.dumps(receipt).encode()
            receipt_pin['bytes'], receipt_pin['sha256'] = (
                len(body_tuple), gate.sha(body_tuple))
            tuple_subject = copy.deepcopy(subject)
            tuple_subject.update(schema=gate.TUPLE_AUTHORITY_SCHEMA,
                                 grant=gate.TUPLE_GRANT,
                                 case=gate.preflight.TUPLE_CASE)
            tuple_subject['preflight'] = receipt_pin
            self.assertEqual(check(tuple_subject, checked_body=body_tuple)[1], receipt_pin)
            tuple_subject['grant'] = gate.FIELD_GRANT
            with self.assertRaisesRegex(ValueError, 'exact one-case Mac authority differs'):
                check(tuple_subject, checked_body=body_tuple)
            receipt['case'] = gate.preflight.UNIT_CASE
            body_unit = json.dumps(receipt).encode()
            receipt_pin['bytes'], receipt_pin['sha256'] = (
                len(body_unit), gate.sha(body_unit))
            unit_subject = copy.deepcopy(subject)
            unit_subject.update(schema=gate.UNIT_AUTHORITY_SCHEMA,
                                grant=gate.UNIT_GRANT,
                                case=gate.preflight.UNIT_CASE)
            unit_subject['preflight'] = receipt_pin
            self.assertEqual(check(unit_subject, checked_body=body_unit)[1], receipt_pin)
            unit_subject['grant'] = gate.TUPLE_GRANT
            with self.assertRaisesRegex(ValueError, 'exact one-case Mac authority differs'):
                check(unit_subject, checked_body=body_unit)
            receipt['case'] = gate.preflight.CASE
            receipt_pin['bytes'], receipt_pin['sha256'] = len(body), gate.sha(body)
            root.chmod(0o755)
            with self.assertRaisesRegex(ValueError, 'private owned evidence directory'):
                check(subject)

    def test_platform_and_missing_receipt_refuse(self):
        with mock.patch.object(gate.platform, 'system', return_value='Linux'), \
             mock.patch.object(gate.platform, 'machine', return_value='aarch64'):
            with self.assertRaisesRegex(ValueError, 'Mac arm64 only'):
                gate._authority({}, '/nonexistent/receipt.json')
        with tempfile.TemporaryDirectory(prefix='runtime120-unsigned-') as temporary:
            root = Path(temporary).resolve(strict=False)
            authority = root / 'authority.json'
            authority.write_text('{}')
            if gate.platform.system() == 'Darwin':
                with self.assertRaises(FileNotFoundError):
                    gate.inspect_unsigned(authority, root / 'missing-receipt.json')


if __name__ == '__main__':
    unittest.main()
