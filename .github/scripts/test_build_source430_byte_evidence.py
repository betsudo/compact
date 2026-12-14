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

"""Pure contract/refusal controls, never native execution or input issuance."""
import copy
import ast
import inspect
import hashlib,io,json,tarfile
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import build_source430_byte_evidence as builder
import source430_v2_evidence as v2


def fixtures():
    seven=dict(schema=builder.SEVEN_SCHEMA,verdict=builder.SEVEN_VERDICT,findings=[],
        sourceHead=builder.EXECUTION_HEAD,captureProducerHead=builder.CAPTURE_HEAD,
        nativeCaptureScheme=builder.SCHEME,source69=builder.SOURCE69,source69Issued=False,
        qualified=False,nativeCapture=False,current52Activated=False,compactCompilerInvoked=False,
        keysOrProofs=False,testsPassed=7,testsFailed=0,testsIgnored=0,testsFiltered=0,
        actualTestNames=sum(builder.TEST_NAMES.values(),[]),normalBuildCrates=2,
        normalRlibsRetained=2,normalRmetaRetained=2,testELFsRetained=4,
        twoActualMetadataDomains=True,rootLockExternalIdentitiesChecksumsExact=True,
        sourceAndSoftwareBeforeAfterExact=True,unchangedOriginalTestsFixturesSupportAndManifests=True,
        sourceGuardPrerequisites72=True,cid='c'*64,owner='owner')
    cleanup=dict(schema=builder.CLEANUP_SCHEMA,status='COMPLETE',cid='c'*64,owner='owner',
        acceptedDataReviewSHA256=builder.HASHES['seven'],exactCIDAbsent=True,targetDeleted=True,
        outputsDeleted=True,ledgerAfter=[],originalEvidencePreserved=True)
    readback=dict(schema=builder.READBACK_SCHEMA,verdict=builder.READBACK_VERDICT,cid='c'*64,
        owner='owner',exactCIDAbsent=True,linkedLedgerAfter=[],
        cleanupReceipt=dict(sha256=builder.HASHES['cleanup']),
        acceptedDataReview=dict(sha256=builder.HASHES['seven']))
    formatter=dict(schema=builder.FORMAT_SCHEMA,verdict=builder.FORMAT_VERDICT,
        verifierHead=builder.VERIFIER_HEAD,source69=builder.SOURCE69,source69Issued=False,
        qualified=False,executions={k:dict(wholeRustMatches=75,wholeCurrentProgramMatches=67,
            completeOrdinals=list(range(75)))for k in ('host','docker')})
    native=dict(schema=builder.NATIVE_SCHEMA,verdict=builder.NATIVE_VERDICT,
        sourceHead=builder.CAPTURE_HEAD,source69=builder.SOURCE69,source69Issued=False,
        qualified=False,runID=builder.ARCHIVED_RUN,runAttempt=1,
        actualProducerAndMaterial=dict(actualNewScheme=dict(sha256=builder.SCHEME)))
    return seven,cleanup,readback,formatter,native


def typed_wrapper():
    def pin(name,hs='a'*64):return dict(path=builder.PREFIX+'evidence/'+name,bytes=1,sha256=hs)
    value=dict(schema=builder.WRAPPER_SCHEMA,armed=False,qualified=False,source69Issued=False,
        source69=builder.SOURCE69,scope='CURRENT75_BYTE_EQUALITY_INPUTS_ONLY',tests=builder.TEST_NAMES,
        archivedNativeContextIsNotCurrentInvocation=True,productionReaderAdapterAndRootIssuanceRequired=True,
        roles=builder.evidence_contract(*fixtures()),inputReviews={k:pin('reviews/'+k,v)for k,v in builder.HASHES.items()},
        normalArtifacts=[pin('normal/'+str(i))for i in range(4)],testArtifacts=[pin('tests/'+str(i))for i in range(4)],
        sourceInputs=[pin('source/'+str(i))for i in range(72)],privateLocks=[pin('locks/'+str(i))for i in range(2)],
        rootLock=pin('root-lock'),privateLockCensus=pin('lock-census'),artifactCensus=pin('artifact-census'),
        wholeOutputsArchive=pin('whole-outputs'),dependencyCustody=pin('dependency-custody'),dependencyCustodyVerified=True,
        compiledRust={k:'a'*64 for k in builder.TEST_NAMES},ir={k:'b'*64 for k in builder.TEST_NAMES},
        archivedNativeProvenance={k:pin('archived/'+k)for k in ('sourceSnapshot','reproduction','stagingAdmission')})
    return value


def copy_slice(out,tick,opener):
    # Exercise the exact nested production function; no payload builder or native checker runs.
    tree=ast.parse(inspect.getsource(builder.build_evidence))
    node=next(n for n in ast.walk(tree)if isinstance(n,ast.FunctionDef)and n.name=='save_file')
    factory=ast.parse('def factory():\n total=0\n index=[]\n').body[0]
    factory.body.extend([node,ast.parse('return save_file,index').body[0]])
    space=dict(vars(builder),out=out,tick=tick,physical_open=opener)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[factory],type_ignores=[])),'production-copy-slice','exec'),space)
    return space['factory']()


class ByteEvidenceControls(unittest.TestCase):
    def test_local_seven_supports_only_byte_inputs_with_separate_heads(self):
        roles=builder.evidence_contract(*fixtures())
        self.assertEqual(roles['referenceCaptureHead'],builder.REFERENCE_HEAD)
        self.assertEqual(roles['captureProducerHead'],builder.CAPTURE_HEAD)
        self.assertEqual(roles['consumerExecutionHead'],builder.EXECUTION_HEAD)
        self.assertNotEqual(roles['referenceCaptureHead'],roles['consumerExecutionHead'])
    def test_relabelled_execution_capture_and_verifier_refuse(self):
        for index,key in [(0,'sourceHead'),(0,'captureProducerHead'),(3,'verifierHead'),(4,'sourceHead')]:
            args=list(fixtures());args[index][key]='f'*40
            with self.subTest(key=key,index=index),self.assertRaises(ValueError):builder.evidence_contract(*args)
    def test_missing_skipped_failed_or_nonoriginal_tests_refuse(self):
        for key,value in [('testsPassed',6),('testsIgnored',1),('testsFailed',1),('testsFiltered',1),('actualTestNames',['replacement'])]:
            args=list(fixtures());args[0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):builder.evidence_contract(*args)
    def test_missing_normal_test_source_and_dependency_custody_refuse(self):
        for key,value in [('normalRmetaRetained',0),('testELFsRetained',3),('sourceGuardPrerequisites72',0),('rootLockExternalIdentitiesChecksumsExact',False)]:
            args=list(fixtures());args[0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):builder.evidence_contract(*args)
    def test_cleanup_cycles_identity_and_false_completion_refuse(self):
        for key,value in [('acceptedDataReviewSHA256',builder.HASHES['readback']),('cid','b'*64),('ledgerAfter',[1]),('exactCIDAbsent',False)]:
            args=list(fixtures());args[1][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):builder.evidence_contract(*args)
    def test_native_or_proof_grant_and_missing_formatter_refuse(self):
        for i,k,v in [(0,'qualified',True),(0,'nativeCapture',True),(0,'keysOrProofs',True),(3,'qualified',True),(3,'executions',{})]:
            args=list(fixtures());args[i][k]=v
            with self.subTest(key=k),self.assertRaises(ValueError):builder.evidence_contract(*args)
    def test_policy_is_unsigned_unarmed_and_byte_scope_only(self):
        pin=dict(path=builder.PREFIX+'evidence/runtime-wrapper.UNARMED.json',bytes=1,sha256='a'*64)
        policy=builder.policy_descriptor(pin)
        self.assertFalse(policy['armed']);self.assertFalse(policy['issued'])
        self.assertEqual(policy['qualifiedFor'],['CURRENT75_BYTE_EQUALITY_INPUTS'])
        self.assertIn('NATIVE_LINUX_RESULT',policy['notQualifiedFor'])
        with self.assertRaises(ValueError):builder.policy_descriptor(None)
    def test_archived_context_refuses_before_live_checker_or_output(self):
        context=dict(repository='betsudo/compact',source_sha=builder.CAPTURE_HEAD,system='x86_64-linux',
            run_id=builder.ARCHIVED_RUN,run_attempt='1',producer_attempt='1',artifact_id='16705930120')
        with mock.patch.object(builder,'check_live_invocation')as checker:
            with self.assertRaisesRegex(ValueError,'archived'):
                builder.current_invocation_contract(context,{}, {}, {}, builder.CAPTURE_HEAD)
            checker.assert_not_called()
    def test_missing_or_mixed_current_native_roles_refuse(self):
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',
            run_id='999',run_attempt='1',producer_attempt='1',artifact_id='999')
        with self.assertRaises(ValueError):builder.current_invocation_contract(context,None,None,None,'a'*40)
        with self.assertRaises(ValueError):builder.current_invocation_contract(dict(context,source_sha='b'*40),{}, {}, {},'a'*40)
    def test_archived_native_roles_exact_missing_empty_extra_refuse(self):
        builder.wrapper_contract(typed_wrapper())
        for roles in (None,[],{},{'sourceSnapshot':typed_wrapper()['archivedNativeProvenance']['sourceSnapshot']},
                      dict(typed_wrapper()['archivedNativeProvenance'],extra=typed_wrapper()['archivedNativeProvenance']['sourceSnapshot'])):
            value=typed_wrapper();value['archivedNativeProvenance']=roles
            with self.subTest(roles=repr(roles)),self.assertRaisesRegex(ValueError,'exact archived native roles'):
                builder.wrapper_contract(value)
        for key in ('sourceSnapshot','reproduction','stagingAdmission'):
            value=typed_wrapper();value['archivedNativeProvenance'].pop(key)
            with self.subTest(missing=key),self.assertRaisesRegex(ValueError,'exact archived native roles'):
                builder.wrapper_contract(value)
    def test_stream_copy_uses_nofollow_fd_and_refuses_alias_or_hardlink(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();source=root/'input';body=b'x'*(1024**2+3);source.write_bytes(body)
            pin=builder.file_ref(source);opener=mock.Mock(wraps=builder.physical_open)
            save,index=copy_slice(root/'result',lambda:None,opener)
            result=save('copy',pin);opener.assert_called_once_with(pin['path'])
            self.assertEqual((root/'result'/result['path']).read_bytes(),body);self.assertEqual(index,[result])
            with self.assertRaisesRegex(ValueError,'stable copy source'):save('wrong-size',dict(pin,bytes=pin['bytes']+1))
            source.unlink();target=root/'target';target.write_bytes(body);source.symlink_to(target)
            with self.assertRaises((ValueError,OSError)):save('symlink',pin)
            source.unlink();source.hardlink_to(target)
            with self.assertRaisesRegex(ValueError,'single-link'):save('hardlink',pin)
    def test_stream_copy_refuses_body_or_identity_change_during_copy(self):
        for replace in (False,True):
            with self.subTest(replace=replace),tempfile.TemporaryDirectory()as tmp:
                root=Path(tmp).resolve();source=root/'input';source.write_bytes(b'body');pin=builder.file_ref(source)
                def mutate():
                    if replace:source.unlink()
                    source.write_bytes(b'body'if replace else b'else')
                save,_=copy_slice(root/'result',mutate,builder.physical_open)
                with self.assertRaisesRegex(ValueError,'changed'):save('copy',pin)
    def test_old_context_cli_refuses_before_file_reads_or_output(self):
        context=dict(repository='betsudo/compact',source_sha=builder.CAPTURE_HEAD,system='x86_64-linux',
            run_id=builder.ARCHIVED_RUN,run_attempt='1',producer_attempt='1',artifact_id='16705930120')
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();p=root/'context.json';p.write_bytes(builder.canonical(context));pin=builder.file_ref(p)
            args=SimpleNamespace(root=root,context=p,context_sha256=pin['sha256'],expected_source_sha=builder.CAPTURE_HEAD,output=root/'out')
            with mock.patch.object(builder,'check_live_invocation')as checker,self.assertRaisesRegex(ValueError,'archived'):
                builder.invocation_template(args)
            checker.assert_not_called();self.assertFalse(args.output.exists())
    def test_current_repository_alias_refuses(self):
        context=dict(repository='../x',source_sha='a'*40,system='x86_64-linux',run_id='999',run_attempt='1',producer_attempt='1',artifact_id='999')
        with self.assertRaises(ValueError):builder.current_context(context,'a'*40)
    def test_exact_ten_v2_bulk_roles_sum_count_and_individual_bounds(self):
        value=typed_wrapper();value['wholeOutputsArchive']['bytes']=49609728
        for pin in value['normalArtifacts']+value['testArtifacts']:pin['bytes']=5524805
        archive=dict(path=builder.PREFIX+'evidence/archived239.zip',bytes=v2.ARCHIVE239_BYTES,sha256=v2.ARCHIVE239_SHA)
        pins=v2.bulk_roles(value,archive)
        self.assertEqual(len(pins),10);self.assertEqual(sum(p['bytes']for p in pins),163753574)
        for mutate in ('sdk-size','artifact-sum','extra-artifact','missing-artifact','duplicate-archive','wrong-archive'):
            w=copy.deepcopy(value);a=dict(archive)
            if mutate=='sdk-size':w['wholeOutputsArchive']['bytes']+=1
            elif mutate=='artifact-sum':w['normalArtifacts'][0]['bytes']+=1
            elif mutate=='extra-artifact':w['testArtifacts'].append(w['testArtifacts'][0])
            elif mutate=='missing-artifact':w['normalArtifacts'].pop()
            elif mutate=='duplicate-archive':a['path']=w['wholeOutputsArchive']['path']
            else:a['sha256']='f'*64
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):v2.bulk_roles(w,a)

    def test_shared_runtime_join_accepts_full_custody_and_refuses_each_independent_gap(self):
        # Typed synthetic metadata; no file/Root authentication or execution is substituted.
        w=typed_wrapper();reviews=list(fixtures());objects={}
        local={'/scratch/source/'+str(i):dict(bytes=1,sha256='a'*64)for i in range(72)}
        inv=dict(rawDepfiles=337,fingerprintFiles=734,physicalPrerequisites={**local,
            **{'/cache/'+str(i):dict(bytes=1,sha256='c'*64)for i in range(4580)}})
        w['sourceInputs']=[dict(path=builder.PREFIX+'evidence/source-inputs/'+str(i),bytes=1,sha256='a'*64)for i in range(72)]
        invbody=json.dumps(inv).encode();w['dependencyCustody'].update(bytes=len(invbody),sha256=builder.digest(invbody))
        census=[];bodies={}
        for i,pin in enumerate(w['normalArtifacts']+w['testArtifacts']):
            body=('artifact '+str(i)).encode();pin.update(bytes=len(body),sha256=builder.digest(body))
            member='outputs/'+pin['path'].removeprefix(builder.PREFIX+'evidence/');bodies[member]=body
            census.append(dict(retained='/scratch/'+member,bytes=len(body),sha256=builder.digest(body),kind=('rlib'if i<2 else 'rmeta'if i<4 else 'ELF')))
        reviews[0]['wholeOutputs']=dict(w['wholeOutputsArchive']);reviews[0]['artifactCensus']=dict(w['artifactCensus'])
        reviews[0]['privateReconciledLockWholeBodiesRetained']=dict(w['privateLockCensus'])
        selected={k:dict(dockerRust=dict(sha256=w['compiledRust'][k]),nativeIR=dict(sha256=w['ir'][k]))for k in builder.TEST_NAMES}
        reviews[0]['freshFormattedSourceAndIRBinding']=dict(selectedOriginal7=selected)
        reviews[4]['nativeSourceV2']={k:dict(pin)for k,pin in w['archivedNativeProvenance'].items()}
        objects.update({w['inputReviews'][k]['path']:obj for k,obj in zip(builder.HASHES,reviews)})
        objects.update({w['artifactCensus']['path']:census,w['dependencyCustody']['path']:inv,
            w['privateLockCensus']['path']:[dict(pin)for pin in w['privateLocks']]})
        def archive(pin,reader):
            raw=io.BytesIO()
            with tarfile.open(fileobj=raw,mode='w')as t:
                for name,body in {'outputs/dependency-custody/inventory.json':invbody,**bodies}.items():
                    info=tarfile.TarInfo(name);info.size=len(body);t.addfile(info,io.BytesIO(body))
            raw.seek(0);reader(raw)
        obj=lambda pin:objects[pin['path']]
        v2.runtime_contract(w,obj,archive)
        for mutate in ('census','source','lock','archived-native','compiled-ir','dependency-count','archive-body'):
            value=copy.deepcopy(w);data=copy.deepcopy(objects)
            if mutate=='census':data[w['artifactCensus']['path']].pop()
            elif mutate=='source':value['sourceInputs'][0]['sha256']='b'*64
            elif mutate=='lock':value['privateLocks'][0]['sha256']='b'*64
            elif mutate=='archived-native':value['archivedNativeProvenance']['sourceSnapshot']['sha256']='b'*64
            elif mutate=='compiled-ir':value['ir']['owned_calls']='f'*64
            elif mutate=='dependency-count':data[w['dependencyCustody']['path']]['rawDepfiles']-=1
            else:value['dependencyCustody']['sha256']='b'*64
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):v2.runtime_contract(value,lambda pin:data[pin['path']],archive)

    def test_shared_contract_refuses_extra_shadow_roles_and_duplicate_custody(self):
        value=typed_wrapper();value['sourceHead']=builder.REFERENCE_HEAD
        with self.assertRaises(ValueError):builder.wrapper_contract(value)
        value=typed_wrapper();value['rootLock']=value['privateLocks'][0]
        with self.assertRaises(ValueError):builder.wrapper_contract(value)

    def test_nil_wrapper_cannot_become_invocation_admission(self):
        with self.assertRaises((ValueError,KeyError)):builder.wrapper_contract(dict(schema=builder.WRAPPER_SCHEMA,armed=False))
    def test_physical_pin_refuses_symlink_hardlink_and_changed_body(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();p=root/'body';p.write_bytes(b'body');pin=builder.file_ref(p)
            builder.read_pin(pin);p.write_bytes(b'changed')
            with self.assertRaises(ValueError):builder.read_pin(pin)
            p.unlink();(root/'target').write_bytes(b'body');p.symlink_to(root/'target')
            with self.assertRaises(ValueError):builder.file_ref(p)
            p.unlink();p.hardlink_to(root/'target')
            with self.assertRaises(ValueError):builder.file_ref(p)
    def test_tar_closure_rejects_traversal_alias_and_duplicate(self):
        import io,tarfile
        for name,kind in [('../escape',tarfile.REGTYPE),('alias',tarfile.SYMTYPE)]:
            raw=io.BytesIO()
            with tarfile.open(fileobj=raw,mode='w')as t:
                m=tarfile.TarInfo(name);m.type=kind;m.size=0;t.addfile(m)
            raw.seek(0)
            with tarfile.open(fileobj=raw)as t,self.assertRaises(ValueError):builder.tar_members(t)
        raw=io.BytesIO()
        with tarfile.open(fileobj=raw,mode='w')as t:
            for _ in range(2):t.addfile(tarfile.TarInfo('duplicate'))
        raw.seek(0)
        with tarfile.open(fileobj=raw)as t,self.assertRaises(ValueError):builder.tar_members(t)

if __name__=='__main__':unittest.main()
