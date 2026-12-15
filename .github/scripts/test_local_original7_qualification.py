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

"""Cheap default contracts; explicit Docker control tests Linux results permissions only."""
import ast
import copy
import hashlib
import importlib.util
import json
import re
import stat
import uuid
from pathlib import Path
import sys
import tempfile
import subprocess
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

MODULES=Path(__file__).resolve().parents[1]/'local-ci/original7'
sys.path.insert(0,str(MODULES))
import common
import host
import cleanup_host
import runtime
import custody


def results_ownership_function():
    source=(MODULES/'stage.py').read_text();node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)and n.name=='prepare_results_directory')
    return ast.get_source_segment(source,node)


def docker_results_ownership_control(image):
    """Explicit Linux DAC control only; no SDK, Cargo, compiler, host mounts or pulls."""
    assert re.fullmatch('sha256:[a-f0-9]{64}',image);started=time.monotonic();steps=[];cid=None
    def call(label,argv,allowed=(0,),closure=False):
        remaining=60-(time.monotonic()-started);assert closure or remaining>0
        q=subprocess.run(argv,capture_output=True,timeout=10 if closure else min(10,remaining))
        assert len(q.stdout)+len(q.stderr)<=64*1024
        steps.append(dict(label=label,argv=argv,exit=q.returncode,stdout=q.stdout.decode(errors='replace'),stderr=q.stderr.decode(errors='replace')))
        assert q.returncode in allowed,label;return q
    inspected=json.loads(call('image',['docker','image','inspect',image]).stdout)[0]
    assert inspected['Id']==image and inspected['Os']=='linux' and inspected['Architecture']in ('arm64','amd64')
    owner='compact-original7-results-test-'+uuid.uuid4().hex[:16]
    call('fresh',['docker','inspect',owner],(1,))
    try:
        cid=call('create',['docker','create','--name',owner,'--label','org.compact.owner='+owner,'--network','none','--cpus','1','--memory','128m','--memory-swap','128m','--pids-limit','64',image,'sleep','90']).stdout.decode().strip()
        assert re.fullmatch('[a-f0-9]{64}',cid);call('start',['docker','start',cid])
        setup="import os;from pathlib import Path;p=Path('/results');p.mkdir();os.chown(p,1001,1001);p.chmod(0o755);[(Path('/'+n).mkdir(),os.chown('/'+n,1001,1001))for n in ('source-canary','cache-canary','host-evidence')]"
        call('setup',['docker','exec',cid,'python3','-B','-c',setup])
        negative=call('negative501',['docker','exec','--user','501:20',cid,'python3','-B','-c',"from pathlib import Path;Path('/results/worker.txt').write_text('worker')"],(1,))
        assert 'PermissionError'in negative.stderr.decode()
        prefix="import os,stat;from pathlib import Path\n"+results_ownership_function()+"\nprint(prepare_results_directory())"
        call('production-prefix',['docker','exec',cid,'python3','-B','-c',prefix])
        call('positive501',['docker','exec','--user','501:20',cid,'python3','-B','-c',"from pathlib import Path;Path('/results/worker.txt').write_text('worker')"])
        host="from pathlib import Path;assert Path('/results/worker.txt').read_text()=='worker';p=Path('/results/host-cleanup');p.mkdir();(p/'receipt').write_text('host')"
        call('host1001',['docker','exec','--user','1001:1001',cid,'python3','-B','-c',host])
        verify="import os,stat;from pathlib import Path;s=Path('/results').stat();assert(s.st_uid,s.st_gid,stat.S_IMODE(s.st_mode))==(501,1001,0o770);assert all((Path('/'+n).stat().st_uid,Path('/'+n).stat().st_gid)==(1001,1001)for n in ('source-canary','cache-canary','host-evidence'));print('exact results ownership and both writes PASS')"
        call('verify',['docker','exec',cid,'python3','-B','-c',verify])
    finally:
        if cid:
            call('stop',['docker','stop','--time','2',cid],closure=True)
            actual=json.loads(call('stopped',['docker','inspect',cid],closure=True).stdout)[0]
            assert actual['Id']==cid and actual['Image']==image and actual['Config']['Labels']['org.compact.owner']==owner and actual['State']['Pid']==0 and actual['State']['Running']is False and actual['State']['OOMKilled']is False
            call('remove',['docker','rm',cid],closure=True);absence=call('absence',['docker','inspect',cid],(1,),True)
            assert 'no such object'in absence.stderr.decode().casefold()or'no such container'in absence.stderr.decode().casefold()
    return dict(status='LINUX_RESULTS_OWNERSHIP_CONTROL_PASSED',seconds=time.monotonic()-started,cid=cid,removed=True,steps=steps,noSDK=True,noCompiler=True,noCargo=True,nativeQualification=False)

class LocalOriginal7Contracts(unittest.TestCase):
    def setUp(self):self.profile=common.profile(MODULES/'profile-v1.json')

    def ready(self,architecture='arm64'):
        triplet='aarch64-linux-gnu'if architecture=='arm64'else'x86_64-linux-gnu'
        root=self.profile['toolchainRoots'][architecture]
        names={k:'/usr/bin/'+triplet+'-'+k for k in ('cc','cc1','collect2','ar','as','ld')}
        names.update(rustc=root+'/bin/rustc',cargo=root+'/bin/cargo',rustup='/usr/local/cargo/bin/rustup',python='/usr/bin/python3.13')
        return dict(ready=True,secureTarFilter=True,platform=dict(system='linux',machine='aarch64'if architecture=='arm64'else'x86_64'),
            image='sha256:'+'1'*64,toolchainRoot=root,roleNames=names,toolRoles={v:'2'*64 for v in names.values()},
            versions=dict(rustc=dict(stdout='rustc 1.99.0 (b940084d7 2026-09-28)\n'),cargo=dict(stdout='cargo 1.99.0 (5f94df478 2026-08-27)\n')))

    def test_exact_profile_test_names_budgets_and_no_original_test_edits(self):
        self.assertEqual([len(o['exactTests'])for o in self.profile['owners']],[3,4])
        self.assertEqual([o['ordinal']for o in self.profile['owners']],[40,42])
        self.assertEqual(self.profile['limits']['targetBytes'],2952790016)
        self.assertEqual(self.profile['diskEstimate']['startFreeRequiredGiB'],34.5)
        self.assertEqual(self.profile['diskEstimate']['liveFloorGiB'],30)
        self.assertEqual(self.profile['limits']['workerSeconds'],900)
        self.assertEqual(self.profile['limits']['hostSeconds'],1200)
        self.assertFalse(self.profile['nativeHostX64Implemented'])

    def test_proven_cargo_and_custody_blocks_unchanged(self):
        worker=(MODULES/'worker.py').read_text();tail=worker[worker.index('metadata_domains=[]'):]
        appended="\n  if metadata is not None:\n   inventory_path=O/'dependency-custody/inventory.json';assert inventory_path.stat().st_size<=64*2**20\n   physical=json.loads(inventory_path.read_bytes())['physicalPrerequisites']\n   save('ephemeral-inputs.json',custody.retain_ephemeral_inputs(T,S,O/'dependency-custody',physical,frozen_locks,owners,sha))"
        self.assertEqual(tail.count(appended),1);tail=tail.replace(appended,'',1)
        self.assertEqual(common.digest(tail.encode()),'c9b5397ed913a43cd069d7e74d60e27a1f759e59e32e7f0b3a6eddff896e2d9f')
        body=(MODULES/'custody.py').read_text();body=body[body.index('"""One parity manifest domain;'):].split('\n\ndef retain_ephemeral_inputs',1)[0]
        self.assertEqual(common.digest(body.encode()),'91d1c2405742387a3711c0c6d70d14e8046fdee33d63eb3ea0bd1a7277f027d5')
        self.assertIn("toolchain=Path(plan['tools']['toolchainRoot'])",worker)
        self.assertIn("filter='data'",(MODULES/'stage.py').read_text())

    def test_both_docker_architectures_require_matching_tool_and_linker_roles(self):
        for architecture in ('arm64','amd64'):
            with self.subTest(architecture=architecture):
                ready=self.ready(architecture);self.assertEqual(common.validated_tools(ready,self.profile),architecture)
                wrong=copy.deepcopy(ready);wrong['toolchainRoot']=self.profile['toolchainRoots']['amd64'if architecture=='arm64'else'arm64']
                with self.assertRaises(ValueError):common.validated_tools(wrong,self.profile)
                wrong=copy.deepcopy(ready);wrong['roleNames']['cc']='/usr/bin/wrong-architecture-gcc'
                wrong['toolRoles'][wrong['roleNames']['cc']]='3'*64
                with self.assertRaises(ValueError):common.validated_tools(wrong,self.profile)
        with patch.object(host.subprocess,'run')as run:
            run.return_value.returncode=0;run.return_value.stdout=json.dumps([dict(Id='sha256:'+'1'*64,Os='linux',Architecture='arm64')]).encode()
            self.assertEqual(host.image_present('sha256:'+'1'*64,'arm64')['Architecture'],'arm64')
            with self.assertRaises(ValueError):host.image_present('sha256:'+'1'*64,'amd64')

    def test_native_host_refuses_before_input_or_resource_effects(self):
        with patch.object(common,'load_manifest')as load,patch.object(host,'prepare')as prepare:
            with self.assertRaisesRegex(ValueError,'not implemented'):
                host.main(['run','--manifest','unused','--manifest-sha256','0'*64,'--expect-source-head','1'*40,
                    '--cargo-cache-root','unused','--evidence','unused','--backend','native-host-x64'])
            load.assert_not_called();prepare.assert_not_called()

    def test_pin_relocation_tamper_alias_and_unknown_mode_refusals(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();file=root/'data.json';file.write_bytes(b'{}')
            pin=dict(path='data.json',bytes=2,sha256=common.digest(b'{}'))
            self.assertEqual(common.read_ref(pin,root)['path'],str(file))
            file.write_bytes(b'[]')
            with self.assertRaises(ValueError):common.read_ref(pin,root)
            alias=root/'alias';alias.symlink_to(file)
            with self.assertRaises(ValueError):common.ref(alias)
            with self.assertRaises(ValueError):common.relative('../escape')
            manifest=root/'manifest.json';manifest.write_text(json.dumps(dict(schema='local-original7-inputs/v1',mode='native-host-x64',capture={},formatted={},tools={})))
            with self.assertRaisesRegex(ValueError,'not implemented'):common.load_manifest(manifest,common.sha(manifest),self.profile)

    def test_cache_paths_are_relative_and_missing_offline_input_fails_without_unpack(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();cache=root/'cache';cache.mkdir()
            for name in self.profile['cacheMounts']:(cache/name).mkdir(parents=True,exist_ok=True)
            (root/'Cargo.lock').write_text('version=4\n[[package]]\nname="unit"\nversion="1.0.0"\nsource="registry+https://github.com/rust-lang/crates.io-index"\nchecksum="'+'0'*64+'"\n')
            with self.assertRaisesRegex(ValueError,'missing/ambiguous'):common.cache_policy(root,cache,self.profile)
            self.assertEqual(list((cache/'registry/src').iterdir()),[])
        self.assertNotIn('/Users/',(MODULES/'cache_preparation.py').read_text())

    def test_control_and_results_mounts_are_separate_and_no_host_paths_embedded(self):
        source=(MODULES/'runtime.py').read_text()
        self.assertIn("(str(C),'/control',True)",source)
        self.assertIn("(str(E/'results'),'/results',False)",source)
        self.assertIn("str(cache_root/r),'/cache/'+r",source)
        for file in MODULES.glob('*.py'):
            self.assertNotIn('/Users/ysh',file.read_text())
        self.assertIn('sourceHead=native[', (MODULES/'common.py').read_text())
        self.assertIn('consumerSource=source',(MODULES/'host.py').read_text())

    def test_cleanup_refuses_unrelated_or_unreviewed_data_before_docker(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();(root/'control').mkdir()
            result=dict(cid='1'*64,owner='compact-original7-'+'2'*16,image='sha256:'+'3'*64,sourceHead='4'*40,
                status='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED',actualStopped=True)
            plan=dict(source=dict(head='4'*40),owner=result['owner'],image=result['image'])
            (root/'host-result.json').write_text(json.dumps(result));(root/'control/plan.json').write_text(json.dumps(plan))
            generated=[]
            for i in range(2):
                source=root/('generated-'+str(i));source.write_bytes(b'actual retained test body')
                generated.append(dict(original='/scratch/target/out/'+str(i),retained=str(source),bytes=source.stat().st_size,sha256=common.sha(source)))
            (root/'generated.json').write_text(json.dumps(generated))
            data=dict(schema='independent-original7-compiled-consumers-data-review/v1',verdict='ACCEPT_LOCAL_ORIGINAL_SEVEN_COMPILED_CONSUMERS_DATA_ONLY',
                hostResult=common.ref(root/'host-result.json'),inputPlanSHA256=common.sha(root/'control/plan.json'),
                testsPassed=7,testsFailed=0,testsIgnored=0,testsFiltered=0,targetGeneratedPrerequisites2BodiesRetained=common.ref(root/'generated.json'),
                **{k:result[k]for k in ('cid','owner','image','sourceHead')})
            self.assertEqual(cleanup_host.admit_cleanup(root,data)[0],result)
            for key in ('cid','owner','image','sourceHead'):
                wrong=copy.deepcopy(data);wrong[key]='different'
                with self.subTest(key=key),self.assertRaises(ValueError):cleanup_host.admit_cleanup(root,wrong)
            wrong=copy.deepcopy(data);wrong['testsFiltered']=1
            with self.assertRaises(ValueError):cleanup_host.admit_cleanup(root,wrong)

    def test_production_mount_create_lifecycle_without_docker(self):
        # Execute the real production argv/pipe lifecycle with benign Python children.
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();e=base/'evidence';e.mkdir();(e/'results').mkdir();c=e/'control';c.mkdir();(c/'plan.json').write_text('{}')
            owner='compact-original7-'+'2'*16;cid='1'*64;image='sha256:'+'3'*64;cache=base/'cache'
            roles=('/input/source.tar','/input/native-receipt.zip','/input/owned_calls.rs','/input/owned_values.rs')
            materials=[dict(path=str(base/str(i)),bytes=1,sha256='4'*64,containerPath=role)for i,role in enumerate(roles)]
            plan=dict(materials=materials,owner=owner,image=image,source=dict(head='5'*40),tools=dict(architecture='arm64'),deadlineUnix=time.time()+1200,cacheMounts=self.profile['cacheMounts'])
            calls=[];actual_popen=subprocess.Popen
            def fake_popen(argv,**kwargs):
                calls.append(argv);body=b''
                mounts=[dict(Destination='/control',RW=False),dict(Destination='/results',RW=True)]+[dict(Destination='/cache/'+r,RW=False)for r in plan['cacheMounts']]+[dict(Destination=r,RW=False)for r in roles]
                state=dict(Id=cid,Image=image,Config=dict(Labels={'org.compact.owner':owner}),HostConfig=dict(NetworkMode='none',Memory=3*2**30,MemorySwap=3*2**30,NanoCpus=2*10**9,PidsLimit=512,Init=True),Mounts=mounts,State=dict(Running=False),SizeRw=0)
                if argv[1]=='create':body=(cid+'\n').encode()
                elif argv[1]=='inspect':body=json.dumps([state]).encode()
                elif argv[1]=='cp':body=b'mock retained output; no consumer outcome'
                elif argv[1]=='exec'and argv[-2]=='-c':body=json.dumps(dict(effectiveUID=501,effectiveGID=20,reportedDirectoryUID=501,reportedDirectoryGID=1001,writeReadRemoveVerified=True)).encode()
                elif argv[1]=='exec'and argv[-1]=='/control/worker.py':(e/'results/result.json').write_text(json.dumps(dict(status='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED')))
                return actual_popen([sys.executable,'-c','import sys;sys.stdout.buffer.write('+repr(body)+')'],**kwargs)
            with patch.object(runtime.subprocess,'run',return_value=SimpleNamespace(returncode=1,stdout=b'',stderr=b'Error: No such object')),patch.object(runtime.subprocess,'Popen',side_effect=fake_popen):
                self.assertEqual(runtime.execute(plan,c,e,cache,'6'*64,time.monotonic(),lambda:None),0)
            create=next(a for a in calls if a[1]=='create');self.assertEqual(create[create.index('--platform')+1],'linux/arm64')
            for row in materials:self.assertIn('type=bind,src='+row['path']+',dst='+row['containerPath']+',readonly',create)
            self.assertIn('type=bind,src='+str(c)+',dst=/control,readonly',create)
            self.assertIn('type=bind,src='+str(e/'results')+',dst=/results',create)
            self.assertEqual([a[1]for a in calls],['create','inspect','start','exec','exec','exec','exec','exec','stop','inspect','cp'])
            prepare=next(i for i,a in enumerate(calls)if a[-1]=='--prepare-results');probe=next(i for i,a in enumerate(calls)if a[1]=='exec'and a[-2]=='-c');stage=next(i for i,a in enumerate(calls)if a[-1]=='/control/stage.py');worker=next(i for i,a in enumerate(calls)if a[-1]=='/control/worker.py')
            self.assertLess(prepare,probe);self.assertLess(probe,stage);self.assertLess(stage,worker);self.assertEqual(calls[probe][calls[probe].index('--user')+1],'501:20')
            self.assertTrue(json.loads((e/'host-results-permissions.json').read_bytes())['writeReadRemoveVerified']);self.assertFalse((e/'results/.host-write-probe').exists())
            wrong=dict(plan);wrong.pop('materials')
            with patch.object(runtime.subprocess,'run')as run,patch.object(runtime.subprocess,'Popen')as popen:
                with self.assertRaisesRegex(AssertionError,'bound plan materials'):runtime.execute(wrong,c,e,cache,'6'*64,time.monotonic(),lambda:None)
                run.assert_not_called();popen.assert_not_called()

    def test_cleanup_final_deadline_after_receipt_preserves_removal_evidence(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();e=base/'evidence';e.mkdir();(e/'control').mkdir();(e/'results').mkdir()
            result=dict(cid='1'*64,owner='compact-original7-'+'2'*16,image='sha256:'+'3'*64,sourceHead='4'*40,status='FAILED',actualStopped=True)
            plan=dict(source=dict(head='4'*40),owner=result['owner'],image=result['image'])
            (e/'host-result.json').write_text(json.dumps(result));(e/'control/plan.json').write_text(json.dumps(plan))
            data=dict(schema='independent-original7-compiled-consumers-failed-data-review/v1',verdict='ACCEPT_FAILED_ORIGINAL7_CUSTODY_DATA_ONLY',hostResult=common.ref(e/'host-result.json'),inputPlanSHA256=common.sha(e/'control/plan.json'),**{k:result[k]for k in ('cid','owner','image','sourceHead')})
            datafile=base/'data.json';datafile.write_text(json.dumps(data));calls=[];removed=False
            def fake_run(argv,**kwargs):
                nonlocal removed
                calls.append(argv)
                if argv[1]=='rm':removed=True
                if argv[1]=='inspect':
                    if removed:return SimpleNamespace(returncode=1,stdout=b'',stderr=b'error: no such object')
                    state=dict(Id=result['cid'],Image=result['image'],Config=dict(Labels={'org.compact.owner':result['owner']}),State=dict(Running=False,Pid=0))
                    return SimpleNamespace(returncode=0,stdout=json.dumps([state]).encode(),stderr=b'')
                return SimpleNamespace(returncode=0,stdout=b'',stderr=b'')
            receipt=e/'results/cleanup/receipt.json'
            with patch.object(cleanup_host.subprocess,'run',side_effect=fake_run),patch.object(cleanup_host.time,'monotonic',side_effect=lambda:121 if receipt.exists()else 0):
                self.assertEqual(cleanup_host.cleanup(e,datafile,common.sha(datafile)),1)
            value=json.loads(receipt.read_bytes());self.assertEqual(value['status'],'FAILED');self.assertEqual(value['error'],'final cleanup120 deadline')
            self.assertTrue(value['exactCIDAbsent']);self.assertTrue(value['originalEvidenceUnmodified']);self.assertEqual(sum(a[1]=='rm'for a in calls),1)
            self.assertEqual(common.ref(e/'host-result.json'),data['hostResult'])


    def test_complete_generated_and_private_lock_custody_and_refusals(self):
        def fixture(base):
            target=base/'target';source=base/'source';output=base/'custody';target.mkdir();source.mkdir();output.mkdir()
            owners=[dict(directory='calls'),dict(directory='values')];locks={};physical={}
            for i,owner in enumerate(owners):
                lock=source/owner['directory']/'Cargo.lock';lock.parent.mkdir();lock.write_bytes(('real private lock '+str(i)).encode());locks[str(lock)]=common.sha(lock)
                generated=target/str(i)/'out/private.rs';generated.parent.mkdir(parents=True);generated.write_bytes(('generated '+str(i)).encode());physical[str(generated)]=dict(bytes=generated.stat().st_size,sha256=common.sha(generated))
            return target,source,output,physical,locks,owners
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();args=fixture(base)
            rows=custody.retain_ephemeral_inputs(*args,common.sha)
            self.assertEqual(len(rows['generated']),2);self.assertEqual(len(rows['privateLocks']),2)
            self.assertEqual(json.loads((args[2]/'ephemeral-inputs.json').read_bytes()),rows)
            for row in rows['generated']+rows['privateLocks']:
                self.assertEqual(Path(row['original']).read_bytes(),Path(row['retained']).read_bytes());self.assertEqual(common.sha(row['retained']),row['sha256'])
        for mutation in ('missing-generated','changed-generated','missing-lock','changed-lock'):
            with self.subTest(mutation=mutation),tempfile.TemporaryDirectory()as d:
                args=fixture(Path(d).resolve());physical=args[3];locks=args[4]
                if mutation=='missing-generated':physical.pop(next(iter(physical)))
                if mutation=='changed-generated':Path(next(iter(physical))).write_bytes(b'tampered')
                if mutation=='missing-lock':locks.pop(next(iter(locks)))
                if mutation=='changed-lock':Path(next(iter(locks))).write_bytes(b'tampered')
                with self.assertRaises((AssertionError,FileNotFoundError)):custody.retain_ephemeral_inputs(*args,common.sha)


    def test_exact_results_ownership_preserves_host_group_and_no_recursive_change(self):
        source=results_ownership_function();self.assertNotIn('rglob',source);self.assertNotIn('walk',source)
        class Result:
            def __init__(self,gid,mapped=False):self.uid=0 if mapped else 1001;self.gid=gid;self.mode=stat.S_IFDIR|0o755;self.mapped=mapped
            def __eq__(self,other):return other is self or str(other)=='/results'
            def resolve(self,strict=True):return self
            def is_symlink(self):return False
            def lstat(self):return SimpleNamespace(st_uid=self.uid,st_gid=self.gid,st_mode=self.mode,st_dev=1,st_ino=2)
        for gid,mapped in ((20,False),(1001,False),(0,True)):
            path=Result(gid,mapped);calls=[]
            def chown(p,uid,group):self.assertIs(p,path);calls.append(('owner',uid,group));p.uid=0 if p.mapped else uid;p.gid=group
            def chmod(p,mode):self.assertIs(p,path);calls.append(('mode',mode));p.mode=stat.S_IFDIR|mode
            space=dict(Path=Path,stat=stat,os=SimpleNamespace(geteuid=lambda:0,chown=chown,chmod=chmod))
            exec(source,space);value=space['prepare_results_directory'](path)
            self.assertEqual(value,dict(requestedWorkerUID=501,reportedDirectoryUID=0 if mapped else 501,reportedDirectoryGID=gid,retainedInitialGID=gid,mode=0o770,reportedUIDView='root-caller-mapped'if mapped else'direct'));self.assertEqual(calls,[('owner',501,gid),('mode',0o770)])
        for uid,gid in ((1001,1001),(0,20)):
            path=Result(gid);path.uid=uid
            space=dict(Path=Path,stat=stat,os=SimpleNamespace(geteuid=lambda:0,chown=lambda *args:None,chmod=lambda p,mode:setattr(p,'mode',stat.S_IFDIR|mode)))
            exec(source,space)
            with self.assertRaises(AssertionError):space['prepare_results_directory'](path)

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--docker-results-ownership-control':print(json.dumps(docker_results_ownership_control(sys.argv[2]),indent=2))
    else:unittest.main()
