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

def historical_pr831_roles():
    roles=json.loads((ROOT/'.github/pr831-cohort-fixture/expected-roles.json').read_bytes())
    return {n:r for n,r in roles.items()if n not in h.v2.CURRENT_REUSE_ROLE_ADDITIONS}

def historical_pr831_compiler_rows():
    raw=(ROOT/'tools/compact-rust-backend/tests/current-readable-raw-v1/manifest.json').read_bytes()
    assert h.digest(raw)=='eafdcd207786236179f27a4f51e6778ed341ef16e8163e10d9b07d8f0665c222'
    table=json.loads(raw);runtime={p['path']for p in table['familySDK']['sharedMetadata']['runtimePins']}
    return sorted([{k:p[k]for k in ('path','bytes','sha256')}for p in table['contextPins']if p['path']not in runtime],key=lambda p:p['path'])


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
    def test_exact132_current_rows_accept_and133_refuse_in_both_consumers(self):
        self.assertEqual(h.v2.MAX_CURRENT_ROLES,132)
        for count in (132,133):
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
            if count==132:self.assertEqual(len(h.render_hydration(**args)['expected_roles']),132)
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
                if count==132:self.assertEqual(len(call()[0]),132)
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



class Pr831FixedFixtureControls(unittest.TestCase):
    """Synthetic UNIT source framing only; actual formatter authority stays NULL."""
    def test_literal_profile_and_original_profile_selection(self):
        for name in ('source430','e08','d2','pr831-cohort-v1'):
            self.assertEqual(h.require_fixed_profile(name),name)
        for name in ('pr831','pr831-cohort-v2','d2-current','',None):
            with self.subTest(name=name),self.assertRaises(ValueError):h.require_fixed_profile(name)

    def test_current69_frame_accepts_exact_new_rows_and_refuses_old_or_mixed(self):
        recipe_rows=historical_pr831_compiler_rows()
        rows=[{k:r[k]for k in ('path','bytes','sha256')}for r in recipe_rows]
        self.assertEqual(h.digest(h.canonical(sorted(rows,key=lambda r:r['path']))),
                         '352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc')
        context=fixture()['current_context']
        native=dict(schema='compact-current-emission-nix-forwarder-reproduction/v2',
                    compilerBuildCommit=context['source_sha'],compilerSource=rows)
        self.assertEqual(h.pr831_current_source(native,context),rows)
        self.assertEqual(gate.current_compiler_source('pr831-cohort-v1',native,context,[]),rows)
        with self.assertRaises(ValueError):h.d2_current_source(native,context)
        for mutation in ('member','duplicate','head','v1'):
            bad=copy.deepcopy(native)
            if mutation=='member':bad['compilerSource'][0]['bytes']+=1
            elif mutation=='duplicate':bad['compilerSource'][-1]=bad['compilerSource'][0]
            elif mutation=='head':bad['compilerBuildCommit']='d'*40
            else:bad['schema']='compact-current-emission-nix-forwarder-reproduction/v1'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):h.pr831_current_source(bad,context)

    def test_accepted_raw_review_keeps_failed_batch_and_cannot_be_retagged(self):
        raw=(ROOT/'tools/compact-rust-backend/tests/pr831-cohort-v1/raw-data-review.json').read_bytes()
        self.assertEqual((len(raw),h.digest(raw)),
                         (12646,'be763253574e853ebfa03c1dd0fb35196a07ebe04b5f386e7d1216130c7ed1fd'))
        value=dict(bytes=len(raw),sha256=h.digest(raw),utf8=raw.decode())
        result=h.pr831_raw_contract(value)
        self.assertEqual(result['originalBatchStatus'],'FAILED_RETAINED')
        self.assertFalse(result['grants']['format75']);self.assertFalse(result['grants']['semanticBridge'])
        bad=copy.deepcopy(value);bad['utf8']=bad['utf8'].replace('FAILED_RETAINED','PASSED',1)
        with self.assertRaises(ValueError):h.pr831_raw_contract(bad)

    def actual_bridge(self):
        root=ROOT/'tools/compact-rust-backend/tests/pr831-cohort-v1'
        inline=lambda name:(root/name).read_bytes()
        def review(name):
            raw=inline(name);return dict(bytes=len(raw),sha256=h.digest(raw),utf8=raw.decode())
        return dict(profile='pr831-cohort-v1',purpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',
            historicalOracleSource69=h.v2.SOURCE69,predecessorCompilerSource69=h.D2_SOURCE69,
            currentCompilerSource69=h.PR831_SOURCE69,rawDataReview=review('raw-data-review.json'),
            formatterDataReview=review('format-data-review.json'))

    def pr831_args(self,*,reuse=False):
        import current_emission_history_bridge as history
        args=fixture();roles=historical_pr831_roles()
        if reuse:roles.update(h.v2.CURRENT_REUSE_ROLE_ADDITIONS)
        role_pair=pair('.github/pr831-cohort-fixture/expected-roles.json',roles)
        subject=json.loads(args['delegation_policy'][1]);subject.update(schema=h.PR831_SUBJECT_SCHEMA,
            historicalSignedSubject=h.E08_HISTORICAL_SUBJECT,predecessor=h.PR831_PREDECESSOR,
            semanticBridge=self.actual_bridge(),historyBridge=history.activation(),
            currentReadableRust75=history.readable75_contract())
        if reuse:subject['currentCompilerReuse']=dict(schema='compact-pr831-compiler-reuse/v1',purpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',previousSource69=h.PR831_SOURCE69,currentSource69=h.CURRENT_SOURCE69,**copy.deepcopy(h.CURRENT_REUSE_PINS))
        subject['inputs']['expectedRoles']=role_pair[0]
        policy=pair('.github/pr831-cohort-fixture/delegation.json',subject)
        # Deliberately opaque UNIT bytes, as in fixture(); never a verified signature.
        signature=pair(policy[0]['path']+'.asc',b'UNIT ONLY not GPGV or Root delegation')
        args.update(delegation_policy=policy,delegation_signature=signature,expected_roles=role_pair,
            fixed_profile='pr831-cohort-v1',history_bridge=history.activation(),
            predecessor={p['path']:(ROOT/p['path']).read_bytes()for p in h.PR831_PREDECESSOR.values()})
        source_bodies={name:(ROOT/name).read_bytes()for name in roles if (ROOT/name).is_file()}
        source_bodies.update({p['path']:raw for p,raw in (policy,signature,role_pair)})
        self.assertEqual(set(source_bodies),set(roles))
        args['current_sources']=pair(h.FUTURE[5],dict(schema='original7-current-source/v1',
            executionCommit=args['current_context']['source_sha'],trackedSourceClean=True,
            rows=[dict(path=name,bytes=len(raw),sha256=h.digest(raw),mode=0o755 if (ROOT/name).is_file()
                  and (ROOT/name).stat().st_mode&0o111 else 0o644,role=roles[name])
                  for name,raw in source_bodies.items()]))
        if reuse:args['compiler_reuse_inputs']={p['path']:(ROOT/p['path']).read_bytes()for p in h.compiler_reuse_pins()}
        recipe_rows=json.loads((ROOT/'.github/scheme-ci/current.json').read_bytes())['source69']if reuse else historical_pr831_compiler_rows()
        args['native_source_v2']=pair(args['native_source_v2'][0]['path'],dict(
            schema='compact-current-emission-nix-forwarder-reproduction/v2',
            compilerBuildCommit=args['current_context']['source_sha'],
            compilerSource=[{k:r[k]for k in ('path','bytes','sha256')}for r in recipe_rows]))
        return args

    def test_exact142_role_profile_renders_unqualified_seven_body_unit_frame(self):
        args=self.pr831_args();roles=historical_pr831_roles();result=h.render_hydration(**args)
        self.assertEqual(result['status'],'UNQUALIFIED_CANDIDATE_BYTES_ONLY')
        self.assertFalse(result['cryptographicVerificationPerformed'])
        self.assertEqual(set(result['bodies']),set(h.FUTURE))
        self.assertEqual(result['profileAttestation']['fixedProfile'],'pr831-cohort-v1')
        self.assertEqual(len(result['expected_roles']),142)
        mapping=json.loads(result['bodies'][h.FUTURE[6]])
        self.assertEqual(mapping['schema'],'pr831-cohort-history-domain-input-map/v1')
        self.assertEqual(mapping['base']['expected_roles'],roles)

    def test_actual_raw_format_bridge_accepts_data_only_and_refuses_retag(self):
        value=self.actual_bridge()
        self.assertEqual((value['formatterDataReview']['bytes'],value['formatterDataReview']['sha256']),
            (10313,'9b9ce1294fda081ea301c43152a56e29d7ab2d9ec28d8d2f1c34fc47fe2a1794'))
        result=h.pr831_bridge_contract(value)
        self.assertEqual(result['fixedProfile'],'pr831-cohort-v1')
        self.assertEqual(result['rawRosterScope'],'HISTORICAL_SOURCE430_ORACLE_NOT_CURRENT_METADATA')
        self.assertEqual(result['currentCompilerSource69'],h.PR831_SOURCE69)
        for key,new in [('profile','d2'),('predecessorCompilerSource69',h.E08_SOURCE69),
                        ('historicalOracleSource69',h.D2_SOURCE69),('currentCompilerSource69',h.D2_SOURCE69)]:
            bad=copy.deepcopy(value);bad[key]=new
            with self.subTest(key=key),self.assertRaises(ValueError):h.pr831_bridge_contract(bad)
        bad=copy.deepcopy(value);bad['formatterDataReview']['utf8']+='\n'
        with self.assertRaises(ValueError):h.pr831_bridge_contract(bad)

    def test_missing_actual_formatter_still_refuses_before_admission(self):
        with mock.patch.object(h,'PR831_FORMATTER_DATA_REVIEW',None):
            for value in (None,{},self.actual_bridge()):
                with self.subTest(value=value),self.assertRaisesRegex(ValueError,'UNARMED pr831'):
                    h.pr831_bridge_contract(value)
            with self.assertRaisesRegex(ValueError,'UNARMED pr831'):
                h.render_hydration(**fixture(),fixed_profile='pr831-cohort-v1')
            with self.assertRaisesRegex(ValueError,'UNARMED pr831'):
                h.provenance_pins({},fixed_profile='pr831-cohort-v1')
            with self.assertRaisesRegex(ValueError,'UNARMED pr831'):
                gate.load_bindings_v2_map(ROOT,'absent','0'*64,'absent',reproduction_path='absent',
                    reproduction_sha256='0'*64,compiler_import_context=fixture()['current_context'],
                    authority_map_path='absent',authority_map_sha256='0'*64,fixed_profile='pr831-cohort-v1')

    def test_exact_sibling142_roster_and_old137_132_domains(self):
        import current_emission_history_bridge as history
        roles=historical_pr831_roles()
        old=json.loads((ROOT/'.github/d2-fixture/expected-roles.json').read_bytes())
        activation=history.activation();limit=h.v2.fixed_current_role_limit
        self.assertEqual(len(roles),142);self.assertEqual(len(old),137)
        self.assertEqual(h.v2.MAX_CURRENT_ROLES,132)
        self.assertEqual(limit(roles,history_bridge=activation,fixed_profile='pr831-cohort-v1'),142)
        self.assertEqual(limit(old,history_bridge=activation,fixed_profile='d2'),137)
        self.assertEqual({n:r for n,r in roles.items()if n not in h.v2.PR831_ROLE_ADDITIONS},old)
        for profile in ('source430','e08','d2','unknown','pr831-cohort-v2'):
            with self.subTest(profile=profile),self.assertRaises(ValueError):
                limit(roles,history_bridge=activation,fixed_profile=profile)
        with self.assertRaises(ValueError):limit(old,history_bridge=activation,fixed_profile='pr831-cohort-v1')
        with self.assertRaises(ValueError):limit(roles,fixed_profile='pr831-cohort-v1')
        for mutation in ('missing','extra','wrong-role','mixed-path'):
            bad=copy.deepcopy(roles)
            if mutation=='missing':bad.pop('.github/pr831-cohort-fixture/delegation.json')
            elif mutation=='extra':bad['unit-extra.py']='verifier'
            elif mutation=='wrong-role':bad['.github/pr831-cohort-fixture/delegation.json']='consumer'
            else:bad['.github/other-fixture/delegation.json']=bad.pop('.github/pr831-cohort-fixture/delegation.json')
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                limit(bad,history_bridge=activation,fixed_profile='pr831-cohort-v1')

    def test_original_d2_bridge_remains_exact_historical_data(self):
        subject=json.loads((ROOT/'.github/d2-fixture/delegation.json').read_bytes())
        result=h.d2_bridge_contract(subject['semanticBridge'])
        self.assertEqual(result['fixedProfile'],'d2')
        self.assertEqual(result['currentCompilerSource69'],
                         'd2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f')
        self.assertEqual(result['historicalOracleSource69'],h.v2.SOURCE69)


class CurrentCompilerReuseControls(unittest.TestCase):
    pr831_args=Pr831FixedFixtureControls.pr831_args
    actual_bridge=Pr831FixedFixtureControls.actual_bridge
    """New explicit Data reuse; old142/source352 framing remains a separate branch."""
    def test_current_clause_is_exact_and_new_source_never_inferred(self):
        args=self.pr831_args(reuse=True);subject=h.decode(args['delegation_policy'][1]);reuse=subject['currentCompilerReuse'];native=h.decode(args['native_source_v2'][1]);context=args['current_context']
        with self.assertRaises(ValueError):h.pr831_current_source(native,context)
        self.assertEqual(h.pr831_current_source(native,context,current_compiler_reuse=reuse),native['compilerSource'])
        self.assertEqual(gate.current_compiler_source(h.PR831_PROFILE,native,context,[],current_compiler_reuse=reuse),native['compilerSource'])
        for change in ['epoch','purpose','pin','extra','missing']:
            bad=copy.deepcopy(reuse)
            if change=='epoch':bad['previousSource69']=h.D2_SOURCE69
            elif change=='purpose':bad['purpose']='PROOF'
            elif change=='pin':bad['currentTable']['sha256']='0'*64
            elif change=='extra':bad['qualified']=True
            else:del bad['baseTable']
            with self.subTest(change=change),self.assertRaises(ValueError):h.current_compiler_reuse_contract(bad)
        with self.assertRaises(ValueError):gate.current_compiler_source('d2',native,context,[],current_compiler_reuse=reuse)

    def test_exact146_roles_need_explicit_current_clause(self):
        import current_emission_history_bridge as history
        old=historical_pr831_roles();roles=dict(old,**h.v2.CURRENT_REUSE_ROLE_ADDITIONS);activation=history.activation();limit=h.v2.fixed_current_role_limit
        self.assertEqual(limit(roles,history_bridge=activation,fixed_profile=h.PR831_PROFILE,current_compiler_reuse=True),146)
        with self.assertRaises(ValueError):limit(roles,history_bridge=activation,fixed_profile=h.PR831_PROFILE)
        with self.assertRaises(ValueError):limit(old,history_bridge=activation,fixed_profile=h.PR831_PROFILE,current_compiler_reuse=True)
        for change in ['missing','extra','role','old-role']:
            bad=copy.deepcopy(roles)
            if change=='missing':bad.pop(next(iter(h.v2.CURRENT_REUSE_ROLE_ADDITIONS)))
            elif change=='extra':bad['unit-extra.py']='verifier'
            elif change=='role':bad[next(iter(h.v2.CURRENT_REUSE_ROLE_ADDITIONS))]='consumer'
            else:bad[next(k for k,v in old.items()if v=='consumer')]='verifier'
            with self.subTest(change=change),self.assertRaises(ValueError):limit(bad,history_bridge=activation,fixed_profile=h.PR831_PROFILE,current_compiler_reuse=True)

    def test_current_render_preserves_history_but_uses_closed_successor_issuance(self):
        args=self.pr831_args(reuse=True);subject=h.decode(args['delegation_policy'][1]);result=h.render_hydration(**args);att=result['profileAttestation'];issuance=h.decode(result['bodies'][h.FUTURE[3]])
        self.assertEqual(len(result['expected_roles']),146);self.assertEqual(att['predecessorCompilerSource69'],h.PR831_SOURCE69);self.assertEqual(att['currentCompilerSource69'],h.CURRENT_SOURCE69)
        self.assertEqual(att['semanticBridgeSHA256'],h.digest(h.canonical(subject['semanticBridge'])))
        self.assertEqual(att['currentCompilerReuseSHA256'],h.digest(h.canonical(subject['currentCompilerReuse'])))
        self.assertEqual(issuance['schema'],h.CURRENT_REUSE_ISSUANCE_SCHEMA);self.assertEqual(h.decode(result['bodies'][h.FUTURE[2]])['schema'],h.CURRENT_REUSE_POLICY_SCHEMA)
        self.assertEqual(len(h.provenance_pins(issuance,fixed_profile=h.PR831_PROFILE)),10)
        for change in ['old-schema','missing-extra','retag-source']:
            bad=copy.deepcopy(issuance)
            if change=='old-schema':bad['schema']=h.PR831_ISSUANCE_SCHEMA
            elif change=='missing-extra':bad.pop('currentCompilerReuseSHA256')
            else:bad['currentCompilerReuseSHA256']='0'*64
            if change=='retag-source':
                # A typed shape alone cannot authenticate a changed reuse digest.
                provenance={p['path']:raw for p,raw in (args['delegation_policy'],args['delegation_signature'],args['expected_roles'],args['key'])}
                provenance.update(args['predecessor']);provenance.update(args['compiler_reuse_inputs']);provenance[h.FUTURE[4]]=args['delegation_signature'][1]
                with self.assertRaises(ValueError):h.check_delegated_issuance(bad,policy_sha=issuance['policySHA256'],raw_roster_sha=issuance['admittedRawRosterSHA256'],rust75_sha=issuance['expectedRust75SHA256'],expected_roles=result['expected_roles'],bodies=provenance,fixed_profile=h.PR831_PROFILE,history_bridge=True)
            else:
                with self.subTest(change=change),self.assertRaises(ValueError):h.provenance_pins(bad,fixed_profile=h.PR831_PROFILE)
        self.assertFalse(result['cryptographicVerificationPerformed']);self.assertEqual(set(result['bodies']),set(h.FUTURE))

    def test_reuse_premises_and_historical_semantic_bridge_are_not_optional(self):
        for change in ['missing','tampered','old-source','old-bridge','no-clause','mode']:
            args=self.pr831_args(reuse=True)
            if change=='missing':args['compiler_reuse_inputs'].pop(next(iter(args['compiler_reuse_inputs'])))
            elif change=='tampered':
                name=next(iter(args['compiler_reuse_inputs']));args['compiler_reuse_inputs'][name]+=b' '
            elif change=='mode':
                value=h.decode(args['current_sources'][1]);next(r for r in value['rows']if r['path']==h.CURRENT_REUSE_PINS['baseTable']['path'])['mode']=0o755;args['current_sources']=pair(args['current_sources'][0]['path'],value)
            elif change=='old-source':
                native=h.decode(args['native_source_v2'][1]);native['compilerSource']=historical_pr831_compiler_rows();args['native_source_v2']=pair(args['native_source_v2'][0]['path'],native)
            else:
                subject=h.decode(args['delegation_policy'][1])
                if change=='old-bridge':subject['semanticBridge']['currentCompilerSource69']=h.CURRENT_SOURCE69
                else:subject.pop('currentCompilerReuse')
                args['delegation_policy']=pair(args['delegation_policy'][0]['path'],subject)
            with self.subTest(change=change),self.assertRaises(ValueError):h.render_hydration(**args)


if __name__=='__main__':unittest.main()
