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

"""Synthetic UNIT contexts only: no GPGV, invocation, issuer or compiler qualification."""
import copy
import io
import json
from pathlib import Path
import stat
import sys
import unittest
from unittest import mock
import zipfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/compact-rust-backend'))
import source430_hydration as h
import current_emission_source430_gate as gate

def pair(path,value):
    raw=value if isinstance(value,bytes)else h.data(value)
    return h.pin(path,raw),raw
def fake(name,hs='a'*64):return dict(path=h.PREFIX+name,bytes=1,sha256=hs)
def fixture(key_bytes=None):
    v=h.v2
    wrapper=dict(schema=v.WRAPPER_SCHEMA,armed=False,qualified=False,source69Issued=False,source69=v.SOURCE69,
        scope='CURRENT75_BYTE_EQUALITY_INPUTS_ONLY',roles=dict(referenceCaptureHead=v.REFERENCE_HEAD,captureProducerHead=v.CAPTURE_HEAD,
        captureSchemeSHA256=v.SCHEME,consumerExecutionHead=v.EXECUTION_HEAD,formatterVerifierHead=v.VERIFIER_HEAD),tests=v.TEST_NAMES,
        inputReviews={k:fake('evidence/review-'+k+'.json',hs)for k,hs in v.HASHES.items()},
        normalArtifacts=[fake('evidence/normal-'+str(i))for i in range(4)],testArtifacts=[fake('evidence/test-'+str(i))for i in range(4)],
        sourceInputs=[fake('evidence/source-'+str(i))for i in range(72)],privateLocks=[fake('evidence/lock-'+str(i))for i in range(2)],
        rootLock=fake('evidence/root-lock'),privateLockCensus=fake('evidence/locks'),artifactCensus=fake('evidence/artifacts'),
        wholeOutputsArchive=fake('evidence/outputs.tar'),dependencyCustody=fake('evidence/dependencies'),dependencyCustodyVerified=True,
        compiledRust=dict(owned_calls='a'*64,owned_values='a'*64),ir=dict(owned_calls='b'*64,owned_values='b'*64),
        archivedNativeProvenance={k:fake('evidence/'+k+'.json')for k in ('sourceSnapshot','reproduction','stagingAdmission')},
        archivedNativeContextIsNotCurrentInvocation=True,productionReaderAdapterAndRootIssuanceRequired=True)
    side=pair(gate.SIDECAR,dict(schema=gate.SIDECAR_SCHEMA,entries=[dict(ordinal=i,original='unit-'+str(i),currentSHA256='c'*64,
        rust=fake('golden/'+str(i)),programs=[fake('program/'+str(i))]if i<67 else[])for i in range(75)]))
    fresh={'outputs/unit-'+str(i):'a'*64 for i in range(10084)}
    fresh.update({'outputs/fixture-%02d/contract/compact-rust-ir.json'%i:'b'*64 for i in (40,42)})
    index=pair(h.PREFIX+'observations/captureIndex.json',dict(source69=v.SOURCE69,qualified=False,nativeCapture=False,freshFiles=fresh))
    runtime=pair(h.PREFIX+'evidence/runtime-wrapper.UNARMED.json',wrapper)
    template=pair('controls/template.json',dict(schema=gate.SCHEMA,rootIdentity=None,historyAdmission=None,
        captureIndex=index[0],captureAudit=fake('capture-audit'),comparisonAudit=fake('comparison'),source69=fake('source69'),
        overrides={},formatterAudit=fake('formatter-audit'),formatterRows=fake('formatter-rows'),sidecar=side[0],qualification=dict.fromkeys(gate.ACTIVATION)))
    policy_path='.github/unit-source430/delegation.json';sig_path=policy_path+'.asc';role_path='.github/unit-source430/roles.json'
    roles={'consumer.py':'consumer','verifier.py':'verifier',policy_path:'verifier',sig_path:'verifier',role_path:'verifier',h.KEY['path']:'verifier'}
    role_pair=pair(role_path,roles);archive=dict(path=h.PREFIX+'evidence/archived239.zip',bytes=v.ARCHIVE239_BYTES,sha256=v.ARCHIVE239_SHA)
    static=dict(staticArchive=fake('static.tar'),staticIndex=fake('static-index'),staticTemplate=template[0],expectedRoles=role_pair[0],
        archivedCapture=archive,captureIndex=index[0],runtimeWrapper=runtime[0],sidecar=side[0])
    policy=pair(policy_path,dict(schema=h.SUBJECT_SCHEMA,purpose='CURRENT75_BYTE_EQUALITY_INPUTS_HYDRATION_ONLY',qualifiedFor=h.QUALIFIED,
        notQualifiedFor=h.EXCLUDED,authorizedActions=['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS'],source69SHA256=v.SOURCE69,key=h.KEY,
        caller=fake('caller'),bootstrap=fake('bootstrap'),code={'unit':fake('code')},repository='betsudo/compact',workflow={},events=['workflow_dispatch'],
        inputs=static,systemTools={},python={}))
    signature=pair(sig_path,b'UNIT-ONLY opaque delegation signature; intentionally not a GPGV result')
    key=pair(h.KEY['path'],key_bytes if key_bytes is not None else(ROOT/h.KEY['path']).read_bytes())
    bodies={policy_path:policy[1],sig_path:signature[1],role_path:role_pair[1],h.KEY['path']:key[1],'consumer.py':b'unit','verifier.py':b'unit'}
    current=pair(h.FUTURE[5],dict(schema='original7-current-source/v1',executionCommit='c'*40,trackedSourceClean=True,
        rows=[dict(path=name,bytes=len(raw),sha256=h.digest(raw),mode=0o644,role=roles[name])for name,raw in bodies.items()]))
    context=dict(repository='betsudo/compact',source_sha='c'*40,system='x86_64-linux',run_id='2',run_attempt='1',producer_attempt='1',artifact_id='3')
    return dict(root_identity=[1,2,501,stat.S_IFDIR|0o700],history_admission=dict(path=v.TOOLS+'tests/current-emission-native/ci-staging-admission.json',bytes=1,sha256='a'*64),
        native_source_v2=pair(v.TOOLS+'tests/current-emission-native/ci-reproduction.json',dict(schema=gate.history.NIX_SOURCE_REPRODUCTION,compilerBuildCommit='c'*40)),
        current_context=context,current_sources=current,expected_roles=role_pair,archived_capture=archive,static_template=template,sidecar=side,
        capture_index=index,runtime_wrapper=runtime,delegation_policy=policy,delegation_signature=signature,key=key)

def provenance(args,result):
    return {p['path']:raw for p,raw in (args[k]for k in ('delegation_policy','delegation_signature','key','expected_roles'))}|{h.FUTURE[4]:result['bodies'][h.FUTURE[4]]}
def check(args,result,issuance=None,bodies=None):
    issuance=issuance or json.loads(result['bodies'][h.FUTURE[3]])
    return h.check_delegated_issuance(issuance,policy_sha=result['pins'][h.FUTURE[2]]['sha256'],
        raw_roster_sha=issuance['admittedRawRosterSHA256'],rust75_sha=issuance['expectedRust75SHA256'],
        expected_roles=result['expected_roles'],bodies=bodies or provenance(args,result))

class DelegatedHydrationControls(unittest.TestCase):
    def test_exact130_current_rows_accept_and131_refuse_in_both_consumers(self):
        self.assertEqual(h.v2.MAX_CURRENT_ROLES,130)
        for count in (130,131):
            args=fixture();roles=json.loads(args['expected_roles'][1]);manifest=json.loads(args['current_sources'][1])
            for i in range(count-len(roles)):
                path='unit-extra-%03d.py'%i;roles[path]='verifier'
                manifest['rows'].append(dict(path=path,bytes=1,sha256=h.digest(b'x'),mode=0o644,role='verifier'))
            args['expected_roles']=pair(args['expected_roles'][0]['path'],roles)
            subject=json.loads(args['delegation_policy'][1]);subject['inputs']['expectedRoles']=args['expected_roles'][0]
            args['delegation_policy']=pair(args['delegation_policy'][0]['path'],subject)
            for row in manifest['rows']:
                for key in ('expected_roles','delegation_policy'):
                    if row['path']==args[key][0]['path']:row.update(bytes=args[key][0]['bytes'],sha256=args[key][0]['sha256'])
            args['current_sources']=pair(h.FUTURE[5],manifest)
            if count==130:self.assertEqual(len(h.render_hydration(**args)['expected_roles']),130)
            else:
                with self.assertRaises(ValueError):h.render_hydration(**args)
            archived=[dict(path='compiler/%03d'%i,bytes=1,sha256=h.digest(b'x'),state=[0,0,0,0,stat.S_IFREG|0o644])for i in range(239)]
            compiler=[{k:r[k]for k in ('path','bytes','sha256')}for r in archived[:69]];buffer=io.BytesIO()
            with zipfile.ZipFile(buffer,'w')as z:
                for name in ('inputs-before.json','inputs-after.json'):z.writestr('observations/'+name,json.dumps(archived))
                for row in archived:
                    info=zipfile.ZipInfo('observations/source-inputs/'+row['path']);info.external_attr=(stat.S_IFREG|0o644)<<16;z.writestr(info,b'x')
            raw=buffer.getvalue();archive=dict(path='unit.zip',bytes=len(raw),sha256=h.digest(raw))
            with mock.patch.multiple(h.v2,ARCHIVE239_SHA=archive['sha256'],ARCHIVE239_BYTES=archive['bytes'],SOURCE69=h.digest(h.canonical(compiler))):
                call=lambda:h.v2.source_boundary(archive,lambda p,reader:reader(io.BytesIO(raw)),compiler,manifest,'c'*40,roles)
                if count==130:self.assertEqual(len(call()[0]),130)
                else:
                    with self.assertRaises(ValueError):call()

    def test_exact_seven_dag_unchanged_inputs_and_no_authority_claim(self):
        args=fixture();before=copy.deepcopy(args);result=h.render_hydration(**args)
        self.assertEqual(args,before);self.assertEqual(set(result['bodies']),set(h.FUTURE))
        self.assertEqual(result['status'],'UNQUALIFIED_CANDIDATE_BYTES_ONLY');self.assertFalse(result['cryptographicVerificationPerformed'])
        admission=json.loads(result['bodies'][h.FUTURE[0]]);repro=json.loads(result['bodies'][h.FUTURE[1]]);mapping=json.loads(result['bodies'][h.FUTURE[6]])
        self.assertEqual(admission['qualification'],mapping['qualification_pins']);self.assertEqual(repro['admissionSHA256'],result['pins'][h.FUTURE[0]]['sha256'])
        self.assertEqual(result['bodies'][h.FUTURE[4]],args['delegation_signature'][1]);self.assertEqual(result['bodies'][h.FUTURE[5]],args['current_sources'][1])
        self.assertFalse(check(args,result)['cryptographicVerificationPerformed']);self.assertTrue(all(v is None for v in gate.ACTIVATION.values()))

    def test_typed_fields_key_purpose_and_legacy_signature_cannot_be_substituted(self):
        args=fixture();result=h.render_hydration(**args);original=json.loads(result['bodies'][h.FUTURE[3]])
        for field,value in [('schema','root-source430-current75-input-issuance/v1'),('signaturePurpose','PER_RUN_ISSUANCE'),('qualifiedFor',['PROOF']),('extra',True),('key',dict(h.KEY,fingerprint='0'*40))]:
            bad=copy.deepcopy(original);bad[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):check(args,result,bad)

    def test_signature_copy_and_signed_subject_body_must_join(self):
        args=fixture();result=h.render_hydration(**args)
        for path in (h.FUTURE[4],args['delegation_policy'][0]['path'],h.KEY['path']):
            bodies=provenance(args,result);bodies[path]+=b'changed'
            with self.subTest(path=path),self.assertRaises(ValueError):check(args,result,bodies=bodies)

    def test_cycle_extra_scope_and_unarmed_template_refusals(self):
        for mutation in ('cycle','scope','armed'):
            args=fixture()
            if mutation=='armed':
                obj=json.loads(args['static_template'][1]);obj['rootIdentity']=[1,2,3,4];args['static_template']=pair(args['static_template'][0]['path'],obj)
            else:
                obj=json.loads(args['delegation_policy'][1])
                if mutation=='cycle':obj['inputs']['currentSources']=args['current_sources'][0]
                else:obj['authorizedActions']=['ISSUE_NATIVE_OR_PROOFS']
                args['delegation_policy']=pair(args['delegation_policy'][0]['path'],obj)
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):h.render_hydration(**args)

    def test_archived_context_missing_roles_and_wrong_native_frame_refuse(self):
        for mutation in ('archive','roles','native','manifest','provenance'):
            args=fixture()
            if mutation=='archive':args['current_context']['run_id']=h.v2.ARCHIVED_RUN
            if mutation=='roles':
                roles=json.loads(args['expected_roles'][1]);roles.pop(h.KEY['path']);args['expected_roles']=pair(args['expected_roles'][0]['path'],roles)
            if mutation=='native':args['native_source_v2']=pair(args['native_source_v2'][0]['path'],dict(schema='v1',compilerBuildCommit='c'*40))
            if mutation=='manifest':
                obj=json.loads(args['current_sources'][1]);obj['executionCommit']='d'*40;args['current_sources']=pair(h.FUTURE[5],obj)
            if mutation=='provenance':
                obj=json.loads(args['current_sources'][1]);obj['rows'][0]['sha256']='e'*64;args['current_sources']=pair(h.FUTURE[5],obj)
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):h.render_hydration(**args)

    def test_complete75_67_and_actual_original7_byte_joins_remain_required(self):
        for mutation in ('75','67','compiled'):
            args=fixture();side=json.loads(args['sidecar'][1])
            if mutation=='75':side['entries'].pop()
            if mutation=='67':side['entries'][0]['programs']=[]
            if mutation=='compiled':side['entries'][40]['rust']['sha256']='e'*64
            args['sidecar']=pair(args['sidecar'][0]['path'],side)
            template=json.loads(args['static_template'][1]);template['sidecar']=args['sidecar'][0];args['static_template']=pair(args['static_template'][0]['path'],template)
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):h.render_hydration(**args)


if __name__=='__main__':unittest.main()
