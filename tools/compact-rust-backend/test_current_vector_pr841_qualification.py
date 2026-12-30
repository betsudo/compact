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

"""Source-only PR841 cohort projection and fail-closed qualification tests."""
import json
import hashlib
import sys
import tempfile
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import patch

import current_vector_family_sources as family
import current_vector_pr841_family_sources as native_family
import current_vector_pr841_qualification as native


class Pr841Qualification(unittest.TestCase):
    def test_original_native120_family_source_is_byte_sealed(self):
        path = native.ROOT / 'tools/compact-rust-backend/current_vector_family_sources.py'
        self.assertEqual(len(path.read_bytes()), 24549)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         '120a24b5880a97bd2a1b10774c2e6d200067b103161eb94e1679080cb110fb83')
        self.assertEqual(native_family.TABLE_SHA256, family.TABLE_SHA256)

    def cohort(self):
        historical = json.loads((native.ROOT / '.github/vector-native-pr841-v1/' /
            'cohort-context.UNARMED.json').read_text())
        return dict(schema=native.COHORT_SCHEMA, profile=native.PROFILE,
            qualified=False, source69SHA256=historical['source69SHA256'],
            runtime120SHA256=historical['runtime120SHA256'],
            counts=historical['counts'], sourceCandidate=historical['sourceCandidate'],
            sourceView=historical['sourceView'], tsRuntime=historical['tsRuntime'],
            vectorTable=historical['vectorTable'],
            originalOwnerSources=historical['originalOwnerSources'],
            expectations=historical['expectations'],
            source430={name: dict(path='.github/pr841-source430-fixture/' + path,
                                  bytes=1, sha256='a' * 64, mode='100644')
                for name, path in [('subject', 'delegation.json'),
                                   ('signature', 'delegation.json.asc'),
                                   ('expectedRoles', 'expected-roles.json')]},
            refusalTable=native.old.CURRENT_REFUSAL)

    def test_exact_original_56_and_fourteen_refusal_projection(self):
        cohort = native.cohort_shape(self.cohort())
        self.assertEqual(sum(row['originalCases'] for row in
                             cohort['originalOwnerSources'].values()), 56)
        base = family._rows()
        slots = dict(freshProducerDescriptor={'unqualified': 'synthetic'},
                     freshSource69Epoch=native.SOURCE69,
                     nativeLegacyWorkflowBinding={'unqualified': 'synthetic'})
        view = dict(schema=native.VIEW_SCHEMA, profile=native.PROFILE,
                    invocationAdmissionSHA256='b' * 64, slots=slots)
        data, epoch = native.effective_data(base, view, cohort, 'b' * 64)
        self.assertEqual(data['activation']['currentRefusalTable'],
                         native.old.CURRENT_REFUSAL)
        self.assertEqual(data['activation']['freshSource69Epoch'], native.SOURCE69)
        self.assertEqual(len(epoch), 64)
        self.assertIsNone(base['activation']['freshProducerDescriptor'])

    def test_changed_owner_count_and_refusal_body_are_rejected(self):
        for mutation in ('owner', 'refusal'):
            with self.subTest(mutation=mutation):
                cohort = self.cohort()
                if mutation == 'owner':
                    cohort['originalOwnerSources']['literal']['originalCases'] = 30
                else:
                    cohort['refusalTable'] = dict(cohort['refusalTable'], sha256='0' * 64)
                with self.assertRaisesRegex(ValueError, 'original owner|14-refusal'):
                    native.cohort_shape(cohort)

    def test_source430_cross_job_authority_requires_closed_transport(self):
        cohort = self.cohort()
        roles = dict(cohort['source430'], callerReceipt=dict(path='receipt.json',
            bytes=1, sha256='b' * 64, mode='100644'))
        roles.update({name: dict(path=name + '.json', bytes=1,
                   sha256='c' * 64, mode='100644')
                      for name in ('admission', 'reproduction', 'map')})
        admission = dict(source430Authority=roles)
        with self.assertRaisesRegex(ValueError, 'closed PR841 Root entry'):
            native._source430_authority(native.ROOT, admission, cohort)
        with patch.object(native, '__current75_bootstrap__',
                          SimpleNamespace(isolated=lambda: True), create=True):
            with self.assertRaisesRegex(ValueError, 'physical Source430 transfer'):
                native._source430_authority(native.ROOT, admission, cohort)

    def test_closed_transfer_joins_exact_receipt_and_seven_roles(self):
        cohort = self.cohort()
        roles = dict(cohort['source430'], callerReceipt=dict(path='receipt.json',
            bytes=1, sha256='b' * 64, mode='100644'))
        roles.update({name: dict(path=name + '.json', bytes=1,
            sha256='c' * 64, mode='100644')
            for name in ('admission', 'reproduction', 'map')})
        context=dict(repository='betsudo/compact', source_sha='a'*40,
            system='x86_64-linux', run_id='1', run_attempt='1', producer_attempt='1',
            artifact_id='2')
        index_body=b'{"static":"fixed"}'
        current_body=b'{"rows":[{"path":"compiler/source.ss"}]}'
        current_pin=dict(path='output5.json', bytes=len(current_body),
                         sha256=hashlib.sha256(current_body).hexdigest())
        retained = dict(schema='pr841-source430-cross-job-transfer-receipt/v1',
            context=context, artifact=dict(id='42', sha256='d' * 64),
            outputs={'output5.json':current_pin}, qualified=False)
        body = json.dumps(retained, sort_keys=True, separators=(',', ':')).encode()
        cohort_pin=dict(path=native.COHORT_PATH, bytes=1, sha256='e'*64,
                        mode='100644')
        admission = dict(source430Authority=roles, source430Transfer=dict(
            path='transfer.json', bytes=len(body), sha256=hashlib.sha256(body).hexdigest(),
            mode='100444'), cohortContext=cohort_pin, context=context)
        files={'transfer.json':body, 'source430-static-index.json':index_body,
               'output5.json':current_body}
        class Evidence:
            def __init__(self, root): pass
            def obj(self, role): return json.loads(self.read(role))
            def read(self, role):
                raw=files[role['path']]
                if len(raw)!=role['bytes'] or hashlib.sha256(raw).hexdigest()!=role['sha256']:
                    raise ValueError('qualification body differs')
                return raw
            def final(self): pass
        class Session:
            def check(self): pass
            def finish_metadata(self): pass
            def close(self): pass
        signed_inputs={'cohortContext': {key: cohort_pin[key] for key in
                       ('path', 'bytes', 'sha256')}}
        signed_inputs.update({signed: {key: roles[role][key] for key in
                             ('path', 'bytes', 'sha256')}
                             for role, signed in (
                                 ('subject', 'source430Subject'),
                                 ('signature', 'source430Signature'),
                                 ('expectedRoles', 'source430ExpectedRoles'))})
        policy={'source430Transfer': {'staticIndex':dict(
            path='source430-static-index.json', bytes=len(index_body),
            sha256=hashlib.sha256(index_body).hexdigest())}, 'inputs': signed_inputs}
        caller = SimpleNamespace(previous=SimpleNamespace(Session=lambda seconds: Session(),
            api=lambda path, token, check: {}, data=lambda value: json.dumps(
                value, sort_keys=True, separators=(',', ':')).encode()),
            authenticated_policy=lambda session, context, environment: (
                policy,
                {'verificationMethod': 'GPGV_EXACT_PINNED_PUBLIC_KEYRING'}))
        def candidate(root, request, policy, context, *, api, check):
            self.assertEqual(request['artifactID'], '42')
            self.assertEqual(request['artifactDigest'], 'sha256:' + 'd'*64)
            self.assertEqual(policy['source430Transfer']['staticIndex']['path'],
                             'source430-static-index.json')
            return dict(roles=roles, transfer=retained)
        environment = dict(COMPACT_PR841_SOURCE430_INPUTS_ROOT='/tmp/pr841-inputs',
            COMPACT_PR841_SOURCE430_ARTIFACT_ZIP='target/current-vector-qualification/source430.zip',
            GH_TOKEN='synthetic-read-only')
        static = SimpleNamespace(CONTROLS={'controls/check.json'},
            index_rows=lambda body: ({}, {'controls/check.json': {},
                                          'tools/static.json': {}}))
        render = SimpleNamespace(FUTURE=tuple('output'+str(i)+'.json'
                                              for i in range(7)),
                                 decode=lambda body: {'rows':[{'path':'compiler/source.ss'}]})
        transfer = SimpleNamespace(candidate=candidate, static=static, render=render,
            STATIC=('source430-static.tar.gz','source430-static-index.json',
                    'controls/check.json'), RECEIPT='caller-receipt.json',
            SUBJECT='subject.json', SIGNATURE='signature.asc', KEY='key.asc',
            ROLES='roles.json')
        modules = {'authorize_native_vector_pr841': caller,
                   'source430_pr841_transfer': transfer}
        with patch.object(native, '__current75_bootstrap__',
                          SimpleNamespace(isolated=lambda: True), create=True), \
             patch.dict('os.environ', environment), \
             patch.dict(sys.modules, modules), \
             patch.object(native.old, 'Evidence', Evidence):
            dependencies = native._source430_authority(native.ROOT, admission, cohort)
            self.assertIn(native.ROOT / environment['COMPACT_PR841_SOURCE430_ARTIFACT_ZIP'],
                          dependencies)
            self.assertIn(Path('/tmp/pr841-inputs/controls/check.json'), dependencies)
            self.assertIn(Path('/tmp/pr841-inputs/caller-receipt.json'), dependencies)
            self.assertIn(native.ROOT / 'output5.json', dependencies)
            policy['inputs']['source430Subject']['sha256']='0'*64
            with self.assertRaisesRegex(ValueError, 'signed PR841 Root input'):
                native._source430_authority(native.ROOT, admission, cohort)
            policy['inputs']['source430Subject']['sha256']=roles['subject']['sha256']
            files['source430-static-index.json']=b'changed static index'
            with self.assertRaisesRegex(ValueError, 'qualification body differs'):
                native._source430_authority(native.ROOT, admission, cohort)
            files['source430-static-index.json']=index_body
            files['output5.json']=b'changed current roster'
            with self.assertRaisesRegex(ValueError, 'qualification body differs'):
                native._source430_authority(native.ROOT, admission, cohort)
            files['output5.json']=current_body
            with patch.object(modules['source430_pr841_transfer'], 'candidate',
                              return_value=dict(roles=dict(roles, map=dict(roles['map'],
                                  sha256='0'*64)), transfer=retained)):
                with self.assertRaisesRegex(ValueError, 'transfer differs'):
                    native._source430_authority(native.ROOT, admission, cohort)

    def test_completed_admission_requires_all_seven_source430_and_service_roles(self):
        context = dict(repository='betsudo/compact', source_sha='a' * 40,
                       system='x86_64-linux', run_id='1', run_attempt='1',
                       producer_attempt='1', artifact_id='2')
        whole = dict(path='target/current-vector-qualification/fixture.json',
                     bytes=1, sha256='b' * 64, mode='100644')
        value = dict(schema=native.ADMISSION_SCHEMA, profile=native.PROFILE,
                     context=context, cohortContext=dict(whole, path=native.COHORT_PATH),
                     source430Authority={name: dict(whole, path=name + '.json')
                         for name in native.ROLES},
                     source430Transfer=dict(whole, path='source430-transfer.json'),
                     producer=dict(whole), nativeLegacy=dict(whole),
                     workflow={name: dict(whole, path=name + '.json')
                         for name in ('source', 'run', 'jobs', 'inputs')})
        self.assertEqual(native.admission_shape(value), value)
        del value['source430Authority']['callerReceipt']
        with self.assertRaisesRegex(ValueError, 'seven independent Source430'):
            native.admission_shape(value)

    def test_unclosed_issuance_refuses_before_output(self):
        output = native.ROOT / 'target/current-vector-qualification/pr841-test-no-output'
        self.assertFalse(output.exists())
        with self.assertRaisesRegex(ValueError, 'closed PR841 Root entry required'):
            native.issue_pair({}, output, root=native.ROOT, admission={}, admission_sha='0' * 64)
        self.assertFalse(output.exists())

    def test_changed_source_after_issuance_write_removes_qualified_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            parent=root/native.old.RUNTIME_PREFIX
            parent.mkdir(parents=True)
            output=parent/'issued'
            role=lambda path: dict(path=path, bytes=1, sha256='a'*64,
                                   mode='100444')
            admission=dict(producer=role('producer'), nativeLegacy=role('legacy'),
                           cohortContext=role('cohort'))
            request=dict(producer=admission['producer'],
                         nativeLegacy=admission['nativeLegacy'])
            class Evidence:
                def obj(self, pin): return {'cohort': 'synthetic'} if pin['path']=='cohort' else {}
                def final(self): pass
            with patch.object(native, '__current75_bootstrap__', object(), create=True), \
                 patch.object(native, 'admission_shape'), \
                 patch.object(native, 'validate_completed',
                              side_effect=[set(), ValueError('transfer changed after write')]) as checked, \
                 patch.object(native.old, 'Evidence', return_value=Evidence()), \
                 patch.object(native, 'cohort_shape', return_value={}), \
                 patch.object(native, 'view_shape'), \
                 patch.object(native, 'issued_records'):
                with self.assertRaisesRegex(ValueError, 'transfer changed after write'):
                    native.issue_pair(request, output, root=root, admission=admission,
                                      admission_sha='b'*64)
            self.assertEqual(checked.call_count, 2)
            self.assertFalse(output.exists())

    def test_changed_qualified_record_body_cannot_inherit_owner_receipt(self):
        context = dict(repository='betsudo/compact', source_sha='a' * 40,
                       system='x86_64-linux', run_id='1', run_attempt='1',
                       producer_attempt='1', artifact_id='2')
        def role(path):
            return dict(path=path, bytes=1, sha256='b' * 64, mode='100644')
        original_producer = dict(schema=native.old.SCHEMAS['producer'], qualified=False,
            scope=native.old.SCOPES['producer'], context=context,
            source69SHA256=native.SOURCE69,
            materials={name: role(name) for name in native.old.MATERIALS})
        original_legacy = dict(schema=native.old.SCHEMAS['native-legacy'], qualified=False,
            scope=native.old.SCOPES['native-legacy'], context=context,
            source69SHA256=native.SOURCE69, producer=role('unqualified-producer'),
            owners={name: role(name) for name in ('product', 'literal')},
            workflow={name: role(name) for name in ('source', 'run', 'jobs', 'inputs')})
        issued_producer = dict(original_producer, qualified=True)
        issued_legacy = dict(original_legacy, qualified=True, producer=role('qualified-producer'))
        bodies = {'unqualified-producer': original_producer,
                  'unqualified-legacy': original_legacy,
                  'qualified-producer': issued_producer,
                  'qualified-legacy': issued_legacy}
        class Evidence:
            def obj(self, value):
                return bodies[value['path']]
        view = {'slots': {'freshProducerDescriptor': role('qualified-producer'),
                          'nativeLegacyWorkflowBinding': role('qualified-legacy')}}
        admission = dict(context=context, producer=role('unqualified-producer'),
                         nativeLegacy=role('unqualified-legacy'))
        native.issued_records(Evidence(), view, admission)
        bodies['qualified-producer'] = dict(issued_producer, source69SHA256='0' * 64)
        with self.assertRaisesRegex(ValueError, 'issued records differ'):
            native.issued_records(Evidence(), view, admission)


if __name__ == '__main__':
    unittest.main()
