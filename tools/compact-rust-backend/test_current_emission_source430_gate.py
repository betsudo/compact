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

"""Synthetic refusal controls; no qualification or generated workload."""
import copy
import hashlib
import io,json,os,stat,subprocess,zipfile
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import current_emission_source430_gate as gate

class Source430Controls(unittest.TestCase):
    def raw(self):
        old={p:dict(path=gate.history.RAW_ROOT+'/'+p,bytes=v['oldBytes'],sha256=v['oldSHA256'])for p,v in gate.OVERRIDES.items()}
        for n in range(10086-len(old)):
            p='outputs/fixture-control/checked-programs/program-%05d.json'%n
            old[p]=dict(path=gate.history.RAW_ROOT+'/'+p,bytes=1,sha256='a'*64)
        patches={p:dict(path=gate.PREFIX+'raw/'+p,bytes=v['bytes'],sha256=v['sha256'])for p,v in gate.OVERRIDES.items()}
        return old,patches,{p:patches.get(p,v)['sha256']for p,v in old.items()}
    def test_four_case42_only_and_base_unchanged(self):
        old,patches,fresh=self.raw();before=copy.deepcopy(old);merged=gate.merge_raw(old,patches,fresh)
        self.assertEqual(old,before);self.assertEqual(sum(merged[p]!=old[p]for p in old),4)
        self.assertTrue(all('/fixture-42/'in p for p in patches))
    def test_operand_and_program_drift_refuse(self):
        old,patches,fresh=self.raw();path=next(p for p in old if p not in patches);fresh[path]='b'*64
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        old,patches,fresh=self.raw();path=next(iter(patches));fresh[path]='b'*64
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
    def test_missing_extra_namespace_and_physical_alias_refuse(self):
        old,patches,fresh=self.raw();fresh.pop(next(iter(fresh)))
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        old,patches,fresh=self.raw();patches['outputs/fixture-40/extra']=next(iter(patches.values()))
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        old,patches,fresh=self.raw();p=next(iter(patches));patches[p]['path']=old[p]['path']
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
    def test_null_qualification_refuses_before_historical_loading(self):
        with mock.patch.object(gate.history,'load_bindings')as old:
            with self.assertRaisesRegex(ValueError,'UNARMED'):
                gate.load_bindings('/unused',gate.ADMISSION,'a'*64,'compiler',reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context={})
            old.assert_not_called()
    def test_wrong_source_and_native_relabel_refuse(self):
        value=dict(schema='compact-source430-local-paired-capture-index/v1',sourceHead=gate.SOURCE_HEAD,source69=gate.SOURCE69,source69Issued=False,nativeCapture=False,qualified=False,commands=150,SDKCommands=75,rawCommands=75,ordinals=list(range(75)),fullIRPairsEqual=75,fullOriginsPairsEqual=75)
        gate.capture_index(value);value['source69']='f'*64
        with self.assertRaises(ValueError):gate.capture_index(value)
        value['source69']=gate.SOURCE69;value['nativeCapture']=True
        with self.assertRaises(ValueError):gate.capture_index(value)
    def test_bulk_artifact_streams_and_refuses_body_or_alias_drift(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();artifact=root/'artifact';body=b'x'*(2*1024**2+3);artifact.write_bytes(body)
            pin=dict(path='artifact',bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
            with mock.patch.object(gate.safe,'read',side_effect=AssertionError('bulk must not buffer through metadata reader')):
                gate.bulk_pin(root,pin)
            artifact.write_bytes(b'y'+body[1:])
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin)
            artifact.unlink();(root/'target').write_bytes(body);artifact.symlink_to(root/'target')
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin)
    def qualification_pins(self):
        return {key:dict(path=gate.PREFIX+'evidence/'+key+'.json',bytes=1,sha256='a'*64)for key in gate.ACTIVATION}

    def test_explicit_v2_refuses_missing_external_map_before_history_or_source_reads(self):
        kwargs=dict(reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context={},
            current_sources=None,expected_roles={},archived_capture=None)
        with mock.patch.object(gate.history,'load_bindings')as old:
            with self.assertRaises(TypeError):gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs)
            for pins in (None,{},dict(self.qualification_pins(),extra=None),dict(self.qualification_pins(),rootPolicy=None)):
                with self.subTest(pins=pins),self.assertRaises(ValueError):
                    gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs,qualification_pins=pins)
            old.assert_not_called()
        self.assertEqual(gate.ACTIVATION,dict.fromkeys(['originalSeven','nativeSourceV2','rootPolicy','issuance']))
        self.assertIsNone(gate.ORIGINAL_SEVEN_DATA_VERDICT)
        with self.assertRaisesRegex(ValueError,'UNARMED'):gate.activation_required()

    def test_v2_map_and_admission_are_independent_exact_and_do_not_embed_current_hashes_in_code(self):
        pins=self.qualification_pins();external=gate.v2_qualification_pins(pins)
        self.assertEqual(gate.admission_qualification(copy.deepcopy(external),external),external)
        pins['rootPolicy']['sha256']='f'*64
        with self.assertRaises(ValueError):gate.admission_qualification(pins,external)
        for change in (None,dict(external,issuance=None),dict(external,extra={})):
            with self.subTest(change=change),self.assertRaises(ValueError):gate.admission_qualification(change,external)
        for bad in (dict(path='/absolute',bytes=1,sha256='a'*64),dict(path='relative',bytes=True,sha256='a'*64),
                    dict(path='relative',bytes=4*1024**2+1,sha256='a'*64),dict(path='relative',bytes=1,sha256=None)):
            with self.subTest(bad=bad),self.assertRaises(ValueError):gate.v2_qualification_pins(dict(external,rootPolicy=bad))
        # Runtime policy identity is invocation data. Actual gate/helper Code can remain in the full current roster.
        first=copy.deepcopy(external);second=copy.deepcopy(external);second['rootPolicy']['sha256']='b'*64
        self.assertNotEqual(gate.v2_qualification_pins(first),gate.v2_qualification_pins(second))
        self.assertTrue(all(v is None for v in gate.ACTIVATION.values()))

    def test_explicit_v2_requires_complete_roles_and_separate_whole_source_pins(self):
        kwargs=dict(reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context={},
            current_sources=None,expected_roles={},archived_capture=None,qualification_pins=self.qualification_pins())
        with mock.patch.object(gate,'activation_required'),mock.patch.object(gate,'load_bindings')as old:
            for change in ({},{'expected_roles':{'one':'consumer'}},{'expected_roles':{'one':'consumer','two':'verifier'}}):
                with self.subTest(change=change),self.assertRaises(ValueError):
                    gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**dict(kwargs,**change))
            old.assert_not_called()

    def test_v2_archived_current_context_refuses_before_loading_and_explicit_valid_route_forwards(self):
        pin=dict(path=gate.PREFIX+'evidence/source.json',bytes=1,sha256='a'*64)
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id=gate.v2.ARCHIVED_RUN,
            run_attempt='1',producer_attempt='1',artifact_id='1')
        kwargs=dict(reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context=context,
            current_sources=pin,expected_roles={'a.py':'consumer','b.py':'verifier'},archived_capture=dict(pin,path=gate.PREFIX+'evidence/archived239.zip'),qualification_pins=self.qualification_pins())
        with mock.patch.object(gate,'activation_required'),mock.patch.object(gate,'load_bindings',return_value='explicit-adapter')as old:
            with self.assertRaisesRegex(ValueError,'archived'):
                gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs)
            old.assert_not_called();context['run_id']='999'
            self.assertEqual(gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs),'explicit-adapter')
            self.assertEqual(old.call_args.kwargs['_v2_inputs']['expected_roles'],kwargs['expected_roles'])
            self.assertIs(old.call_args.kwargs['compiler_import_context'],context)

    def test_explicit_v2_bulk_over64_streams_without_metadata_and_rechecks_after_interpretation(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();artifact=root/'large'
            with artifact.open('wb')as f:f.truncate(65*1024**2)
            with artifact.open('rb')as f:hs=hashlib.file_digest(f,'sha256').hexdigest()
            pin=dict(path='large',bytes=artifact.stat().st_size,sha256=hs)
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin)
            seen=[]
            with mock.patch.object(gate.safe,'read',side_effect=AssertionError('bulk metadata buffering')):
                gate.bulk_pin(root,pin,limit=gate.v2.V2_BULK_FILE_BYTES,reader=lambda f:seen.append(len(f.read(7))))
            self.assertEqual(seen,[7]);self.assertEqual(gate.v2.V2_BULK_BYTES,163753574)
            def mutate(stream):
                artifact.unlink();artifact.write_bytes(b'else')
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin,limit=gate.v2.V2_BULK_FILE_BYTES,reader=mutate)
            with self.assertRaises(ValueError):gate.bulk_pin(root,dict(pin,bytes=gate.v2.V2_BULK_FILE_BYTES+1),limit=gate.v2.V2_BULK_FILE_BYTES)

    def boundary_fixture(self,root):
        # Synthetic boundary fixtures exercise production validation, never authenticate real evidence.
        roles={'consumer.py':'consumer','verifier.py':'verifier'}
        for path in roles:(root/path).write_bytes(('current '+path).encode())
        def git(*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL).decode().strip()
        git('init','-q');git('-c','user.name=Control','-c','user.email=control@example.invalid','add','.')
        git('-c','user.name=Control','-c','user.email=control@example.invalid','commit','-qm','synthetic Source control')
        head=git('rev-parse','HEAD')
        current=dict(schema='original7-current-source/v1',executionCommit=head,trackedSourceClean=True,
            rows=[dict(path=p,bytes=(root/p).stat().st_size,sha256=hashlib.sha256((root/p).read_bytes()).hexdigest(),mode=0o644,role=r)for p,r in roles.items()])
        sources=[dict(path='compiler/%02d'%i,bytes=1,sha256=hashlib.sha256(b'x').hexdigest())for i in range(69)]
        sources +=[dict(path='consumer.py'if i==0 else 'archive/%03d'%i,bytes=1,sha256=hashlib.sha256(b'x').hexdigest())for i in range(170)]
        for r in sources:r['state']=[0,0,0,0,stat.S_IFREG|0o644,1,1,0,0]
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w')as z:
            manifest=json.dumps(sources).encode()
            for path,body in [('observations/inputs-before.json',manifest),('observations/inputs-after.json',manifest),
                              *[('observations/source-inputs/'+r['path'],b'x')for r in sources]]:
                info=zipfile.ZipInfo(path);info.external_attr=(stat.S_IFREG|0o644)<<16;z.writestr(info,body)
        body=raw.getvalue();archive=root/'archive.zip';archive.write_bytes(body)
        pin=dict(path='archive.zip',bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
        compiler=[{k:r[k]for k in ('path','bytes','sha256')}for r in sources[:69]]
        source69=hashlib.sha256(gate.canonical(compiler)).hexdigest()
        def stream(p,reader):gate.bulk_pin(root,p,limit=gate.v2.V2_BULK_FILE_BYTES,reader=reader)
        return pin,compiler,current,head,roles,source69,stream

    def test_archived239_current_roles_and_physical69_have_separate_boundaries(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();pin,compiler,current,head,roles,source69,stream=self.boundary_fixture(root)
            with mock.patch.multiple(gate.v2,ARCHIVE239_SHA=pin['sha256'],ARCHIVE239_BYTES=pin['bytes'],SOURCE69=source69):
                rows,archived=gate.v2.source_boundary(pin,stream,compiler,current,head,roles)
                self.assertEqual(rows,current['rows']);self.assertEqual(len(archived),239)
                self.assertNotEqual(next(r['sha256']for r in archived if r['path']=='consumer.py'),rows[0]['sha256'])
                gate.v2.authenticate_current(root,current,head)
                for mutate in ('missing-role','wrong-head','unclean','compiler-drift','archive-drift'):
                    c=copy.deepcopy(current);cs=copy.deepcopy(compiler);p=dict(pin)
                    if mutate=='missing-role':c['rows'].pop()
                    elif mutate=='wrong-head':c['executionCommit']='a'*40
                    elif mutate=='unclean':c['trackedSourceClean']=False
                    elif mutate=='compiler-drift':cs[0]['sha256']='b'*64
                    else:p['sha256']='f'*64
                    with self.subTest(mutate=mutate),self.assertRaises(ValueError):gate.v2.source_boundary(p,stream,cs,c,head,roles)
                # A boolean and matching manifest cannot mask a dirty actual host.
                (root/'consumer.py').write_bytes(b'dirty')
                with self.assertRaisesRegex(ValueError,'clean commit'):gate.v2.authenticate_current(root,current,head)
                with self.assertRaises(ValueError):gate.v2.authenticate_current(root,current,head,history_overlay=True)

    def test_old_domain_cannot_select_new_reader(self):
        with self.assertRaises(ValueError):gate.load_bindings('/unused','old-domain/admission.json','a'*64,'compiler',reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64)
class ProductionD2CaptureDomainControls(unittest.TestCase):
    """Synthetic UNIT graph through map/v2/load; no native/GPG qualification.

    Historical native75/runtime/source239 prerequisites and fixed observation
    digests are substituted. The nested capture, exact domain, ordinary/nofollow
    physical pin reads, typed D2 predecessor and Source430 barriers stay real.
    No giant fixture, compiler, artifact generation or external evidence is used.
    """
    def historical_d2_rows(self,repo):
        # Fixed retained D2 input; live current.json belongs to the PR831 source domain.
        raw=(repo/'tools/compact-rust-backend/tests/d2-historical-source69.json').read_bytes()
        self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(12788,'20be92f37ec8d300ac1e0685e85b73093f1df2c1389d430c1f894a22bec3f563'))
        rows=json.loads(raw)['source69']
        self.assertEqual(len(rows),69)
        self.assertTrue(all(set(row)=={'path','bytes','sha256','mode'}and row['mode']in (0o644,0o755)for row in rows))
        native=[{key:row[key]for key in ('path','bytes','sha256')}for row in rows]
        self.assertEqual(hashlib.sha256(json.dumps(sorted(native,key=lambda row:row['path']),sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                         'd2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f')
        return rows

    def fixture(self,root):
        import types
        h=gate.hydration;repo=Path(h.__file__).resolve().parents[2];sha=hashlib.sha256(b'x').hexdigest()
        pins={}
        def put(path,value):
            raw=value if isinstance(value,bytes)else h.data(value)
            p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);p.chmod(0o644)
            result=h.pin(path,raw);pins[path]=result;return result
        def observation(name,value):return put(gate.PREFIX+'observations/'+name+'.json',value)
        # Explicit pre-bridge132 unitgraph; never infer legacy input from livepolicy.
        # Exact c5 metadata is fixturedata, not current signature/native authority.
        frozen=repo/'tools/compact-rust-backend/tests/source430-d2-pre-bridge-v1'
        historical={}
        for name,size,digest in (
            ('delegation.json',14469,'7b5da5a0b7120303c322f0063237d46650c52995e102a233d37fcce3d245cffd'),
            ('expected-roles.json',7581,'eb067a09b92ae7db51abe23fda09b2e4cf0b95386e8fe5d1d3b463e3eefd6c51'),
        ):
            raw=(frozen/name).read_bytes()
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(size,digest))
            historical[name]=raw
        roles=json.loads(historical['expected-roles.json'])
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id='2',run_attempt='1',producer_attempt='1',artifact_id='3')
        source69=h.digest(h.canonical([]))
        source=observation('source69',dict(commit=gate.SOURCE_HEAD,rows=[]))
        compiler=self.historical_d2_rows(repo)
        native=put(h.v2.TOOLS+'tests/current-emission-native/ci-reproduction.json',dict(schema=gate.history.NIX_SOURCE_REPRODUCTION,
            compilerBuildCommit=context['source_sha'],compilerSource=[{k:r[k]for k in ('path','bytes','sha256')}for r in compiler]))
        history=put(h.v2.TOOLS+'tests/current-emission-native/ci-staging-admission.json',{})
        cohort=[];entries=[];formats=[];raw={};bindings={}
        for i in range(75):
            original='unit-source-%02d.compact'%i;cohort.append(dict(original=original,currentSHA256=sha))
            rust=put(gate.PREFIX+'golden/fixture-42/lib.rs',b'x')if i==42 else dict(path='unit-history/rust-%02d'%i,bytes=1,sha256=sha)
            programs=[dict(path='unit-history/program-%02d'%i,bytes=1,sha256=sha)]if i<67 else[]
            entries.append(dict(ordinal=i,original=original,currentSHA256=sha,rust=rust,programs=programs))
            formats.append(dict(ordinal=i,rawRust=dict(bytes=1,sha256=sha),bytes=1,sha256=sha,
                actualAttemptOrdinal=i if i<69 else i-69,sourceData=dict(sha256=sha)))
            raw['outputs/fixture-%02d/contract/lib.rs'%i]=sha
            raw['outputs/fixture-%02d/contract/compact-rust-ir.json'%i]=sha
            bindings[root/original]=types.SimpleNamespace(pins_bytes=gate.canonical([rust,*programs]),rust=rust['path'],
                programs=tuple(p['path']for p in programs))
        for i in range(10086-len(raw)):raw['unit-raw-%05d'%i]=sha
        oldpins=[dict(path=gate.history.RAW_ROOT+'/'+p,bytes=1,sha256=s)for p,s in raw.items()]
        snapshot=types.SimpleNamespace(pins_bytes=gate.canonical(oldpins))
        for binding in bindings.values():binding.snapshot=snapshot
        put(gate.history.legacy.COHORT,cohort)
        sidecar=put(gate.SIDECAR,dict(schema=gate.SIDECAR_SCHEMA,entries=entries))
        fmtrows=observation('formatterRows',formats)
        index=observation('captureIndex',dict(schema='compact-source430-local-paired-capture-index/v1',sourceHead=gate.SOURCE_HEAD,source69=source69,
            source69Issued=False,nativeCapture=False,qualified=False,commands=150,SDKCommands=75,rawCommands=75,ordinals=list(range(75)),
            fullIRPairsEqual=75,fullOriginsPairsEqual=75,freshFiles=raw))
        audit=observation('captureAudit',dict(verdict='ACCEPT_LOCAL_ABC150_CAPTURE_OBSERVATIONS_AND_CUSTODY_ONLY',findings=[]))
        comparison=observation('comparisonAudit',dict(verdict='ACCEPT_SCOPED_CURRENT75_OFFLINE_EQUALITY_AND_DELTA_DATA_ONLY',findings=[]))
        formatted=observation('formatterAudit',dict(schema='independent-fresh430-format75-scoped-data-join/v1',
            verdict='ACCEPT_FRESH430_FORMAT75_SCOPED_DATA_JOIN_ONLY',findings=[],sourceHead=gate.SOURCE_HEAD,source69=source69,
            source69Issued=False,successfulDistinct=75,totalAttempts=76,completedOrdinals=list(range(75)),originalWorkerRemainsFAILED=True,
            all75WholeBodiesEqualHistoricalFormatted=True,allOwnedProjectLedgersClosed=True,qualified=False,
            prefixData=dict(sha256=sha),suffixData=dict(sha256=sha)))
        wrapper=put(gate.PREFIX+'evidence/runtime-wrapper.json',dict(roles={},compiledRust=dict(owned_calls=sha,owned_values=sha),ir=dict(owned_calls=sha,owned_values=sha)))
        current=put(h.FUTURE[5],{})
        subject=json.loads(historical['delegation.json'])
        subject['inputs'].update(captureIndex=index,runtimeWrapper=wrapper,sidecar=sidecar)
        roster=put(subject['inputs']['expectedRoles']['path'],historical['expected-roles.json'])
        for p in h.D2_PREDECESSOR.values():put(p['path'],(repo/p['path']).read_bytes())
        subject_pin=put('.github/d2-fixture/delegation.json',subject)
        signature=put('.github/d2-fixture/delegation.json.asc',b'SYNTHETIC UNIT SIGNATURE; no GPG verification')
        copied=put(h.FUTURE[4],(root/signature['path']).read_bytes());put(h.KEY['path'],(repo/h.KEY['path']).read_bytes())
        attestation=h.d2_bridge_contract(subject['semanticBridge'])
        policy=put(h.FUTURE[2],dict(schema='root-d2-current75-input-policy/v1',source69=source69,sourceHead=gate.SOURCE_HEAD,
            qualifiedFor=h.QUALIFIED,notQualifiedFor=h.EXCLUDED,captureIndexSHA256=index['sha256'],formatterAuditSHA256=formatted['sha256'],
            originalSevenAuditSHA256=wrapper['sha256'],archivedEvidenceRoles={},currentInvocationContext=context,
            archivedCapture=subject['inputs']['archivedCapture'],currentConsumerSources=current,currentConsumerRolesSHA256=h.digest(h.canonical(roles)),**attestation))
        issuance=put(h.FUTURE[3],dict(schema=h.D2_ISSUANCE_SCHEMA,policySHA256=policy['sha256'],source69=h.v2.SOURCE69,sourceHead=h.v2.REFERENCE_HEAD,
            admittedRawRosterSHA256=h.digest(h.canonical(raw)),expectedRust75SHA256=h.digest(h.canonical({e['ordinal']:e['rust']for e in entries})),
            signaturePurpose='ROOT_DELEGATION',signedSubject=subject_pin,delegationSignature=signature,key=h.KEY,signature=copied,
            qualifiedFor=h.QUALIFIED,notQualifiedFor=h.EXCLUDED,**attestation))
        qualification=dict(originalSeven=wrapper,nativeSourceV2=native,rootPolicy=policy,issuance=issuance)
        s=root.stat()
        put(h.FUTURE[0],dict(schema='compact-current-emission-d2-corpus/v1',fixedProfile='d2',rootIdentity=[s.st_dev,s.st_ino,s.st_uid,s.st_mode],
            historyAdmission=history,captureIndex=index,captureAudit=audit,comparisonAudit=comparison,source69=source,overrides={},
            formatterAudit=formatted,formatterRows=fmtrows,sidecar=sidecar,qualification=qualification))
        put(h.FUTURE[1],dict(schema='compact-current-emission-d2-reproduction/v1',admissionSHA256=pins[h.FUTURE[0]]['sha256'],historyReproduction=native,context=context))
        put(h.FUTURE[6],dict(schema='d2-explicit-v2-input-map/v1',current_sources=current,expected_roles=roles,
            archived_capture=subject['inputs']['archivedCapture'],qualification_pins=qualification))
        return dict(put=put,pins=pins,context=context,roles=roles,bindings=bindings,constants=dict(SOURCE69=source69,OVERRIDES={},
            CAPTURE_INDEX=index['sha256'],CAPTURE_AUDIT=audit['sha256'],COMPARISON_AUDIT=comparison['sha256'],FORMAT_AUDIT=formatted['sha256'],FORMAT_ROWS=fmtrows['sha256']))

    def load(self,root,f,*,profile='d2',rows=()):
        import contextlib
        # All qualification substitutions are explicit here; no safe reader,
        # capture, domain rule, predecessor parser or Source430 barrier is mocked.
        with contextlib.ExitStack()as stack:
            stack.enter_context(mock.patch.multiple(gate,**f['constants']))
            stack.enter_context(mock.patch.object(gate.history,'load_bindings',return_value=f['bindings']))
            stack.enter_context(mock.patch.object(gate.history,'finish_batch'))
            stack.enter_context(mock.patch.object(gate.history,'unchanged'))
            stack.enter_context(mock.patch.object(gate.v2,'wrapper_contract',return_value=[]))
            stack.enter_context(mock.patch.object(gate.v2,'runtime_contract'))
            stack.enter_context(mock.patch.object(gate.v2,'bulk_roles',return_value=[]))
            stack.enter_context(mock.patch.object(gate.v2,'source_boundary',return_value=(list(rows),[])))
            stack.enter_context(mock.patch.object(gate.v2,'authenticate_current'))
            if profile!='d2':stack.enter_context(mock.patch.object(gate,'current_compiler_source'))
            h=gate.hydration;p=f['pins']
            yield gate.load_bindings_v2_map(root,h.FUTURE[0],p[h.FUTURE[0]]['sha256'],'UNIT-NO-COMPILER',
                reproduction_path=h.FUTURE[1],reproduction_sha256=p[h.FUTURE[1]]['sha256'],compiler_import_context=f['context'],
                authority_map_path=h.FUTURE[6],authority_map_sha256=p[h.FUTURE[6]]['sha256'],fixed_profile=profile)

    def invoke(self,root,f,**kwargs):
        import contextlib
        return contextlib.contextmanager(self.load)(root,f,**kwargs)

    def rewrite_issuance(self,root,f,change):
        h=gate.hydration;put=f['put'];value=json.loads((root/h.FUTURE[3]).read_bytes());change(value);p=put(h.FUTURE[3],value)
        a=json.loads((root/h.FUTURE[0]).read_bytes());a['qualification']['issuance']=p;put(h.FUTURE[0],a)
        r=json.loads((root/h.FUTURE[1]).read_bytes());r['admissionSHA256']=f['pins'][h.FUTURE[0]]['sha256'];put(h.FUTURE[1],r)
        m=json.loads((root/h.FUTURE[6]).read_bytes());m['qualification_pins']['issuance']=p;put(h.FUTURE[6],m)

    def test_exact_frozen_predecessors_cross_actual_map_consumer_and_final_barrier(self):
        h=gate.hydration
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();f=self.fixture(root)
            with self.invoke(root,f)as bindings:
                self.assertEqual(len(bindings),75)
                snap=json.loads(next(iter(bindings.values())).snapshot.pins)
                self.assertEqual({p['path']:p for p in snap if p['path']in h.D2_PREDECESSOR_ROLES},{p['path']:p for p in h.D2_PREDECESSOR.values()})
                self.assertEqual(len(f['roles']),132);self.assertFalse(set(h.D2_PREDECESSOR_ROLES)&set(f['roles']))
                self.assertFalse(gate.finish_batch(bindings)['qualified'])
                (root/h.D2_PREDECESSOR['subject']['path']).chmod(0o600)
                with self.assertRaisesRegex(ValueError,'Source430 final identity changed'):gate.finish_batch(bindings)

    def test_unknown_path_and_changed_whole_predecessor_pin_refuse_actual_capture(self):
        h=gate.hydration
        for mutation in ('unknown','bytes','sha256'):
            with self.subTest(mutation=mutation),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp).resolve();f=self.fixture(root)
                if mutation=='unknown':
                    p=f['put']('.github/undeclared/delegation.json',(root/'.github/d2-fixture/delegation.json').read_bytes())
                    sig=dict(f['pins']['.github/d2-fixture/delegation.json.asc'],path=p['path']+'.asc')
                else:
                    p=dict(h.D2_PREDECESSOR['subject']);p[mutation]=p[mutation]+1 if mutation=='bytes'else '0'*64;sig=h.D2_PREDECESSOR['signature']
                self.rewrite_issuance(root,f,lambda x:x.update(signedSubject=p,delegationSignature=sig))
                with self.assertRaisesRegex(ValueError,'Source430 pin outside domain'),self.invoke(root,f):pass

    def test_fixed_predecessor_does_not_open_other_profile_domains(self):
        h=gate.hydration
        for profile in ('e08','source430'):
            with self.subTest(profile=profile),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp).resolve();f=self.fixture(root);put=f['put']
                a=json.loads((root/h.FUTURE[0]).read_bytes());a['schema']='compact-current-emission-'+profile+'-corpus/v1'
                if profile=='source430':a.pop('fixedProfile')
                else:a['fixedProfile']=profile
                put(h.FUTURE[0],a)
                r=json.loads((root/h.FUTURE[1]).read_bytes());r.update(schema='compact-current-emission-'+profile+'-reproduction/v1',admissionSHA256=f['pins'][h.FUTURE[0]]['sha256']);put(h.FUTURE[1],r)
                m=json.loads((root/h.FUTURE[6]).read_bytes());m['schema']=profile+'-explicit-v2-input-map/v1';put(h.FUTURE[6],m)
                with self.assertRaisesRegex(ValueError,'Source430 pin outside domain'),self.invoke(root,f,profile=profile,rows=[dict(**h.D2_PREDECESSOR['subject'],mode=0o644)]):pass

    def test_physical_predecessor_body_size_and_aliases_remain_strict(self):
        h=gate.hydration
        for mutation in ('body','size','symlink','hardlink'):
            with self.subTest(mutation=mutation),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp).resolve();f=self.fixture(root);p=root/h.D2_PREDECESSOR['subject']['path'];raw=p.read_bytes()
                if mutation=='body':p.write_bytes(bytes([raw[0]^1])+raw[1:])
                elif mutation=='size':p.write_bytes(raw+b'\n')
                else:
                    p.unlink();other=root/'unit-alias';other.write_bytes(raw)
                    if mutation=='symlink':p.symlink_to(other)
                    else:os.link(other,p)
                with self.assertRaisesRegex(ValueError,'Software pin changed'if mutation in ('body','size')else'Software input alias'),self.invoke(root,f):pass

class ProductionMetadataBudgetControls(unittest.TestCase):
    """Small synthetic input graph through the actual nested production guards.

    The full native/map/GPG prerequisites are not simulated. Extracting only
    trusted production statements keeps these cheap boundary tests independent
    of compiler/SDK artifacts; the retained actual257-pin replay is separate.
    """
    def parts(self):
        import ast,inspect
        source=inspect.getsource(gate.load_bindings);node=ast.parse(source).body[0]
        def contains(n,message):return any(isinstance(x,ast.Constant)and x.value==message for x in ast.walk(n))
        capture=next(n for n in node.body if isinstance(n,ast.FunctionDef)and n.name=='capture')
        initial=next((n for n in node.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='metadata_pin_limit'for t in n.targets)),None)
        transition=next((n for n in ast.walk(node)if isinstance(n,ast.If)and any(isinstance(x,ast.Expr)and contains(x,'exact pr831115 Source430 namespace required')for x in n.body)),None)
        union=next((n for n in ast.walk(node)if isinstance(n,ast.If)and any(isinstance(x,ast.Expr)and contains(x,'exact pr831142 current and115 Source430 pin union required')for x in n.body)),None)
        namespace=next(n for n in ast.walk(node)if isinstance(n,ast.Expr)and contains(n,'Source430 namespace has missing/extra evidence'))
        return source,node,capture,initial,transition,namespace,union

    def reader(self,root,roles,profile='pr831-cohort-v1',*,reuse=False):
        import ast,textwrap
        source,_,capture,initial,transition,namespace,union=self.parts()
        segment=lambda n:ast.get_source_segment(source,n)if n is not None else'pass'
        # These are the actual initialization, capture, transition and final
        # union predicates, not copied implementations or mocked safe readers.
        code='def make(root,profile,live_roles,_v2_inputs,current_reuse):\n    pins={};states={};cache={};cached=0;bulk_paths=set();bulk_bytes=0;metadata_pin_limit=None\n    bulk_limit=v2.V2_BULK_FILE_BYTES;bulk_budget=v2.V2_BULK_BYTES\n'
        code+=textwrap.indent(textwrap.dedent(segment(initial)),'    ')+'\n'
        code+=textwrap.indent(textwrap.dedent(segment(capture)),'    ')+'\n'
        code+='    def activate():\n        nonlocal metadata_pin_limit\n'+textwrap.indent(textwrap.dedent(segment(transition)),'        ')+'\n'
        code+='    def finish():\n        namespace=set(history.legacy.directory_files(root,PREFIX.rstrip("/")))\n'
        code+=textwrap.indent(textwrap.dedent(segment(namespace)),'        ')+'\n'+textwrap.indent(textwrap.dedent(segment(union)),'        ')+'\n'
        code+='    def snapshot():return len(pins),cached,metadata_pin_limit\n    return capture,activate,finish,snapshot\n'
        env={k:getattr(gate,k)for k in ('history','hydration','safe','require','bulk_pin','PREFIX','SIDECAR','v2')}
        exec(compile(code,gate.__file__+':metadata-boundary-unit','exec'),env)
        return env['make'](root,profile,set(roles)|gate.safe.COMPILER_PATHS,dict(expected_roles=roles),{}if reuse else None)

    def put(self,root,path,body=b'x'):
        p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
        return dict(path=path,bytes=len(body),sha256=hashlib.sha256(body).hexdigest())

    def inputs(self,root,*,reuse=False):
        import current_emission_history_bridge as bridge
        repo=Path(gate.hydration.__file__).resolve().parents[2]
        roles=json.loads((repo/'.github/pr831-cohort-fixture/expected-roles.json').read_bytes())
        if not reuse:roles={n:r for n,r in roles.items()if n not in gate.v2.CURRENT_REUSE_ROLE_ADDITIONS}
        self.assertEqual(len(roles),146 if reuse else 142)
        if not reuse:self.assertEqual(hashlib.sha256(gate.canonical(roles)).hexdigest(),
                         '485948bdbc7af2da75adc92c81a7e68c9ab1b03c064f54124c8506474869caaf')
        self.assertEqual(gate.v2.fixed_current_role_limit(roles,history_bridge=bridge.activation(),fixed_profile='pr831-cohort-v1',current_compiler_reuse=reuse),146 if reuse else 142)
        current=[self.put(root,path)for path in roles]
        static=[self.put(root,gate.PREFIX+'unit-metadata/%03d'%i)for i in range(114)]
        copied=self.put(root,gate.PREFIX+'authority/issuance.json.asc')
        return roles,current,static,copied

    def complete(self,root,inputs,profile='pr831-cohort-v1',*,reuse=False):
        roles,current,static,copied=inputs;capture,activate,finish,snapshot=self.reader(root,roles,profile,reuse=reuse)
        for pin in static:capture(pin)
        activate()
        for pin in current:capture(pin)
        self.assertEqual(snapshot()[0],len(roles)+114)
        capture(copied);finish()
        return capture,activate,finish,snapshot

    def test_pr831257_accepts_exact142_plus115_and_final_union_refuses_same_count_substitution(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();inputs=self.inputs(root);capture,_,finish,snapshot=self.complete(root,inputs)
            self.assertEqual(snapshot(),(257,257,257))
            capture(inputs[3]);self.assertEqual(snapshot(),(257,257,257)) # repeated whole pin is counted once
            roles=inputs[0];name=next(iter(roles));roles['different-current-path.py']=roles.pop(name)
            with self.assertRaisesRegex(ValueError,'exact pr831142 current and115 Source430 pin union required'):finish()

    def test_current_reuse261_accepts_exact146_plus115_and_refuses262(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();inputs=self.inputs(root,reuse=True);capture,_,finish,snapshot=self.complete(root,inputs,reuse=True)
            self.assertEqual(snapshot(),(261,261,261));capture(inputs[3]);self.assertEqual(snapshot(),(261,261,261))
            extra=self.put(root,gate.PREFIX+'authority/extra.json')
            with self.assertRaisesRegex(ValueError,'finite Source430 metadata budget exceeded'):capture(extra)
            roles=inputs[0];name=next(iter(roles));roles['different-current-path.py']=roles.pop(name)
            with self.assertRaises(ValueError):finish()

    def test_pr831258_and_namespace114_or116_refuse(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();inputs=self.inputs(root);capture,_,_,_=self.complete(root,inputs)
            extra=self.put(root,gate.PREFIX+'authority/extra.json')
            with self.assertRaisesRegex(ValueError,'finite Source430 metadata budget exceeded'):capture(extra)
        for count in (114,116):
            with self.subTest(count=count),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp).resolve();inputs=self.inputs(root)
                if count==114:(root/inputs[3]['path']).unlink()
                else:self.put(root,gate.PREFIX+'authority/extra.json')
                _,activate,_,_=self.reader(root,inputs[0])
                with self.assertRaisesRegex(ValueError,'exact pr831115 Source430 namespace required'):activate()

    def test_historical_profiles_keep256_and_wrong142_role_domains_refuse(self):
        import current_emission_history_bridge as bridge
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();inputs=self.inputs(root);roles,current,static,copied=inputs
            for profile in ('source430','e08','d2'):
                with self.subTest(profile=profile):
                    capture,activate,_,snapshot=self.reader(root,roles,profile)
                    for pin in static:capture(pin)
                    activate()
                    for pin in current:capture(pin)
                    self.assertEqual(snapshot()[:2],(256,256))
                    with self.assertRaisesRegex(ValueError,'finite Source430 metadata budget exceeded'):capture(copied)
            for change in ('missing','extra','mixed'):
                bad=dict(roles)
                if change=='missing':bad.pop('.github/pr831-cohort-fixture/delegation.json')
                elif change=='extra':bad['extra.py']='verifier'
                else:bad['different-current-path.py']=bad.pop('.github/pr831-cohort-fixture/delegation.json')
                with self.subTest(change=change),self.assertRaises(ValueError):
                    gate.v2.fixed_current_role_limit(bad,history_bridge=bridge.activation(),fixed_profile='pr831-cohort-v1')

    def test_metadata32MiB_bound_and_conflicting_rebound_or_outside_pins_remain_strict(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();capture,_,_,_=self.reader(root,{})
            pin=self.put(root,gate.PREFIX+'authority/control.json');capture(pin)
            with self.assertRaisesRegex(ValueError,'conflicting Source430 pin/role'):capture(dict(pin,sha256='0'*64))
            path=root/pin['path'];path.unlink();path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'conflicting Source430 pin/role'):capture(pin)
            outside=self.put(root,'outside.json')
            with self.assertRaisesRegex(ValueError,'Source430 pin outside domain'):capture(outside)
            big=root/(gate.PREFIX+'authority/byte-bound');big.parent.mkdir(parents=True,exist_ok=True)
            with big.open('wb')as stream:stream.truncate(32*1024**2+1)
            with big.open('rb')as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
            fresh,_,_,_=self.reader(root,{})
            with self.assertRaisesRegex(ValueError,'finite Source430 metadata budget exceeded'):
                fresh(dict(path=big.relative_to(root).as_posix(),bytes=32*1024**2+1,sha256=digest))

    def test_budget_transition_remains_after_both_current_authentication_calls(self):
        import ast
        _,node,_,_,transition,_,union=self.parts()
        self.assertIsNotNone(transition);self.assertIsNotNone(union)
        for name in ('source_boundary','authenticate_current'):
            calls=[n for n in ast.walk(node)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr==name]
            self.assertEqual(len(calls),1);self.assertLess(calls[0].lineno,transition.lineno)

if __name__=='__main__':unittest.main()
