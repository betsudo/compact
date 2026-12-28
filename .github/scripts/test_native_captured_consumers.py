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

"""Cheap fixed captured-consumer controls; no Docker, compiler or network."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import itertools
import re
import unittest
from unittest.mock import patch
import native_captured_consumers as route
import public_cache_access as access
import subprocess
import sys
import uuid
import stat
import time

OLD_RUN="run-name: ${{ github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && format('Native current75 observations + modern213 | {0} | attempt {1}', github.ref_name, github.run_attempt) || '' }}\n"
NEW_RUN="run-name: ${{ github.event_name == 'workflow_dispatch' && inputs.native_captured_consumers_only == true && format('Captured current75 format + original7 | {0} | attempt {1}', github.ref_name, github.run_attempt) || github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && format('Native current75 observations + modern213 | {0} | attempt {1}', github.ref_name, github.run_attempt) || '' }}\n"
ADDED_INPUT="      native_captured_consumers_only:\n        description: 'Modifier for observation-only: fixed archived fc8 capture, current native format75 and original7; no producer'\n        type: boolean\n        required: false\n        default: false\n"
OLD_CONCURRENCY="  group: ${{ github.workflow }}-${{ github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && 'native-observation-' || '' }}${{ github.event_name == 'workflow_dispatch' && inputs.current75_inventory_only == true && 'metadata-inventory-' || github.event_name == 'workflow_dispatch' && inputs.native_compiler_material_only == true && 'compiler-material-' || '' }}${{ github.event.pull_request.number || github.ref }}\n"
NEW_CONCURRENCY="  group: ${{ github.workflow }}-${{ github.event_name == 'workflow_dispatch' && inputs.native_captured_consumers_only == true && 'captured-consumers-' || '' }}${{ github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && 'native-observation-' || '' }}${{ github.event_name == 'workflow_dispatch' && inputs.current75_inventory_only == true && 'metadata-inventory-' || github.event_name == 'workflow_dispatch' && inputs.native_compiler_material_only == true && 'compiler-material-' || '' }}${{ github.event.pull_request.number || github.ref }}\n"
OLD_WORKFLOW_SHA='8f301ad7334421bbfad4a5862688fae83961eb197c9830037472d90f5ffd05f5'

def previous_workflow(text):
    """Finite observation modifier inverse; unchanged old controls keep both old graph hashes."""
    from test_native_current75_observation import previous_source430_workflow
    text=previous_source430_workflow(text)
    text=text.split('\n  native-captured-consumers:\n',1)[0]
    text=text.replace(NEW_RUN,OLD_RUN,1).replace(ADDED_INPUT,'',1).replace(NEW_CONCURRENCY,OLD_CONCURRENCY,1)
    text=text.replace(' || inputs.native_captured_consumers_only == true)',')')
    text=text.replace("github.event_name == 'workflow_dispatch' && inputs.native_captured_consumers_only == true && 'Captured-consumers omitted / ' || ",'')
    text=text.replace(' && inputs.native_captured_consumers_only != true }}',' }}')
    return text


def docker_public_cache_access_control(image):
    """Explicit Linux DAC test, production normalizer; no SDK/Cargo/pull/host cache."""
    assert re.fullmatch('sha256:[a-f0-9]{64}',image);started=time.monotonic();steps=[];cid=None
    def call(label,argv,allowed=(0,),closure=False):
        remaining=90-(time.monotonic()-started);assert closure or remaining>0
        q=subprocess.run(argv,capture_output=True,timeout=10 if closure else min(30,remaining));assert len(q.stdout)+len(q.stderr)<=128*1024
        steps.append(dict(label=label,argv=argv,exit=q.returncode,stdout=q.stdout.decode(errors='replace'),stderr=q.stderr.decode(errors='replace')))
        assert q.returncode in allowed,label;return q
    inspected=json.loads(call('image',['docker','image','inspect',image]).stdout)[0]
    assert inspected['Id']==image and inspected['Os']=='linux' and inspected['Architecture']in ('arm64','amd64')
    owner='compact-public-cache-test-'+uuid.uuid4().hex[:16];call('fresh',['docker','inspect',owner],(1,))
    try:
        cid=call('create',['docker','create','--name',owner,'--label','org.compact.owner='+owner,'--network','none','--cpus','1','--memory','128m','--memory-swap','128m','--pids-limit','64',image,'sleep','120']).stdout.decode().strip()
        assert re.fullmatch('[a-f0-9]{64}',cid);call('start',['docker','start',cid])
        setup="from pathlib import Path;import os;p=Path('/cache/registry/src/reg/fnv-1.0.7');p.mkdir(parents=True);f=p/'lib.rs';f.write_bytes(b'fnv published body');os.chown(f,0,0);f.chmod(0o640);g=Path('/cache/git/checkouts/rev');g.mkdir(parents=True);x=g/'build.sh';x.write_bytes(b'original executable');x.chmod(0o750);(g/'source-link').symlink_to('../../missing');a=Path('/cache/registry/cache');a.mkdir();(a/'archive.crate').write_bytes(b'archive canary');(a/'archive.crate').chmod(0o640);Path('/outside-canary').write_bytes(b'outside');db=Path('/cache/git/db/objects/pack');db.mkdir(parents=True);h=db/'fixture.pack';h.write_bytes(b'readonly shared Git pack');h.chmod(0o444);os.link(h,g/'fixture.pack');s=h.stat();Path('/hardlink-before').write_text(repr((s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)))"
        call('setup',['docker','exec',cid,'python3','-B','-c',setup])
        negative=call('negative501',['docker','exec','--user','501:20',cid,'python3','-B','-c',"from pathlib import Path;Path('/cache/registry/src/reg/fnv-1.0.7/lib.rs').read_bytes()"],(1,));assert 'PermissionError'in negative.stderr.decode()
        call('copy-production-helper',['docker','cp',str(route.MODULES/'public_cache_access.py'),cid+':/normalizer.py'])
        call('production-normalizer',['docker','exec',cid,'python3','-B','/normalizer.py','/cache'])
        positive="from pathlib import Path;import os,stat;assert os.geteuid()==501 and os.getegid()==20;f=Path('/cache/registry/src/reg/fnv-1.0.7/lib.rs');assert f.read_bytes()==b'fnv published body'and stat.S_IMODE(f.stat().st_mode)==0o644;assert Path('/cache/git/checkouts/rev/build.sh').read_bytes()==b'original executable';assert stat.S_IMODE(Path('/cache/git/checkouts/rev/build.sh').stat().st_mode)==0o755"
        call('positive501',['docker','exec','--user','501:20',cid,'python3','-B','-c',positive])
        canaries="from pathlib import Path;import stat;p=Path('/cache/registry/cache/archive.crate');assert p.read_bytes()==b'archive canary'and stat.S_IMODE(p.stat().st_mode)==0o640;assert Path('/outside-canary').read_bytes()==b'outside';assert Path('/cache/git/checkouts/rev/source-link').is_symlink();h=Path('/cache/git/db/objects/pack/fixture.pack');s=h.stat();assert repr((s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns))==Path('/hardlink-before').read_text();assert h.read_bytes()==b'readonly shared Git pack'"
        call('canaries',['docker','exec',cid,'python3','-B','-c',canaries])
        unreadable="from pathlib import Path;import os;p=Path('/cache/git/db/objects/pack/private.pack');p.write_bytes(b'refuse permission change');p.chmod(0o640);os.link(p,'/cache/git/checkouts/rev/private.pack');s=p.stat();Path('/private-before').write_text(repr((s.st_ino,s.st_mode,s.st_nlink,s.st_ctime_ns)))"
        call('unreadable-hardlink-setup',['docker','exec',cid,'python3','-B','-c',unreadable])
        refused=call('unreadable-hardlink-refusal',['docker','exec',cid,'python3','-B','/normalizer.py','/cache'],(1,));assert b'hard-linked public cache source needs mode change'in refused.stderr
        verify="from pathlib import Path;p=Path('/cache/git/db/objects/pack/private.pack');s=p.stat();assert repr((s.st_ino,s.st_mode,s.st_nlink,s.st_ctime_ns))==Path('/private-before').read_text();assert p.read_bytes()==b'refuse permission change'"
        call('unreadable-hardlink-unchanged',['docker','exec',cid,'python3','-B','-c',verify])
    finally:
        if cid:
            call('stop',['docker','stop','--time','2',cid],closure=True)
            actual=json.loads(call('stopped',['docker','inspect',cid],closure=True).stdout)[0];route.stopped_owned(actual,cid,owner,image)
            call('remove',['docker','rm',cid],closure=True);absence=call('absence',['docker','inspect',cid],(1,),True)
            assert any(s in absence.stderr.decode().casefold()for s in ('no such object','no such container'))
    return dict(status='LINUX_PUBLIC_CACHE_SOURCE_READABILITY_CONTROL_PASSED',seconds=time.monotonic()-started,cid=cid,removed=True,steps=steps,noSDK=True,noCargo=True,nativeQualification=False)


class CapturedConsumerControls(unittest.TestCase):
    def env(self):
        return dict(GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REPOSITORY='betsudo/compact',GITHUB_SHA='a'*40,EXPECTED_SHA='a'*40,GITHUB_RUN_ID='123',GITHUB_RUN_ATTEMPT='1',NATIVE_CAPTURED_CONSUMERS_ONLY='true',NATIVE_CURRENT75_OBSERVATION_ONLY='true',CURRENT75_INVENTORY_ONLY='false',NATIVE_COMPILER_MATERIAL_ONLY='false',AUTHORIZATION_RESULT='success',RUNNER_OS='Linux',RUNNER_ARCH='X64')

    def test_exact_manual_modifier_contract_and_old_mode_refusals(self):
        self.assertEqual(route.context(self.env())['producerHead'],route.PRODUCER)
        for change in [dict(GITHUB_EVENT_NAME='push'),dict(GITHUB_REPOSITORY='../x'),dict(EXPECTED_SHA='b'*40),dict(NATIVE_CAPTURED_CONSUMERS_ONLY='false'),dict(NATIVE_CURRENT75_OBSERVATION_ONLY='false'),dict(CURRENT75_INVENTORY_ONLY='true'),dict(NATIVE_COMPILER_MATERIAL_ONLY='true'),dict(AUTHORIZATION_RESULT='skipped'),dict(RUNNER_ARCH='ARM64'),dict(GITHUB_RUN_ID=route.RUN)]:
            with self.subTest(change=change),self.assertRaises(ValueError):route.context(dict(self.env(),**change))

    def test_archived_fixed_service_contract_never_uses_current_importer(self):
        value=dict(id=int(route.ARTIFACT),name='native-current75-observation-'+route.RUN+'-attempt-1-'+route.PRODUCER,expired=False,size_in_bytes=route.ZIP_BYTES,digest='sha256:'+route.ZIP_SHA,workflow_run=dict(id=int(route.RUN),head_sha=route.PRODUCER,repository_id=1249321094,head_repository_id=1249321094))
        route.validate_service(value)
        for change in [dict(id=1),dict(expired=True),dict(size_in_bytes=route.ZIP_BYTES+1),dict(digest='sha256:'+'0'*64),dict(workflow_run=dict(id=123,head_sha='a'*40)),dict(name='arbitrary'),dict(workflow_run=dict(id=int(route.RUN),head_sha=route.PRODUCER,repository_id=1,head_repository_id=1))]:
            with self.subTest(change=change),self.assertRaises(ValueError):route.validate_service(dict(value,**change))
        source=Path(route.__file__).read_text();self.assertNotIn('native_compiler_material_only.py',source);self.assertNotIn('stage_current_emission_ci.py',source)

    def test_complete_commands_fixed_image_network_and_roles(self):
        commands=route.preparation_commands(Path('/source'),Path('/context'),Path('/cache'),Path('/out'),'sha256:'+'1'*64,'unit-owner')
        self.assertIn('RUST_BASE='+route.AMD64,commands['build']);self.assertIn('--memory',commands['build'])
        for key in ('probe','fetch','cache_access','formatter'):
            argv=commands[key];self.assertEqual(argv[argv.index('--platform')+1],'linux/amd64');self.assertIn('--read-only',argv)
            self.assertEqual(argv[argv.index('--network')+1],'bridge'if key=='fetch'else'none')
        self.assertIn('--locked',commands['fetch']);self.assertNotIn('--offline',commands['fetch'])
        fmt=commands['formatter'];self.assertIn('/source/.github/scripts/check_captured_current75.py',fmt);self.assertIn(route.FMT_SHA,fmt)
        self.assertIn('type=bind,src=/source,dst=/source,readonly',fmt);self.assertIn('type=bind,src=/out/material,dst=/input,readonly',fmt)
        with tempfile.TemporaryDirectory()as d:
            file=Path(d)/'manifest.json';file.write_bytes(b'{}');argv=route.qualification_command(file,'a'*40,Path('/cache'),Path('/evidence'))
        self.assertEqual(argv[-2:],['--backend','docker-amd64']);self.assertIn('run',argv);self.assertIn('--expect-source-head',argv);self.assertNotIn('cargo',argv)

    def test_public_cache_source_readability_scope_bodies_exec_and_refusals(self):
        optimized=subprocess.run([sys.executable,"-O",str(route.MODULES/"public_cache_access.py")],capture_output=True)
        self.assertNotEqual(optimized.returncode,0);self.assertIn(b"Assertions required",optimized.stderr)
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();cache=root/'cache';src=cache/'registry/src/reg/fnv-1.0.7';src.mkdir(parents=True)
            git=cache/'git/checkouts/revision';git.mkdir(parents=True)
            file=src/'lib.rs';file.write_bytes(b'published fnv source');file.chmod(0o640)
            executable=git/'build.sh';executable.write_bytes(b'executable body');executable.chmod(0o750)
            canary=cache/'registry/cache/fnv.crate';canary.parent.mkdir();canary.write_bytes(b'immutable archive');canary.chmod(0o640)
            link=git/'source-link';link.symlink_to('../../missing-within-cache')
            with self.assertRaises(AssertionError):access.public_sources(cache)
            before={p:(p.read_bytes(),stat.S_IMODE(p.stat().st_mode))for p in (file,executable,canary)}
            census,changed=access.public_sources(cache,normalize=True)
            self.assertGreater(changed,0);self.assertEqual(census,access.public_sources(cache)[0]);self.assertEqual(census['files'],2)
            self.assertEqual(file.stat().st_mode&0o777,0o644);self.assertEqual(executable.stat().st_mode&0o777,0o755)
            for p,(body,mode)in before.items():self.assertEqual(p.read_bytes(),body);self.assertEqual(bool(p.stat().st_mode&0o111),bool(mode&0o111))
            self.assertEqual(canary.stat().st_mode&0o777,0o640);self.assertTrue(link.is_symlink())
            link.unlink();link.symlink_to('../../../../escape')
            with self.assertRaisesRegex(AssertionError,'escapes'):access.public_sources(cache,normalize=True)
            link.unlink();os.mkfifo(git/'special')
            with self.assertRaisesRegex(AssertionError,'special'):access.public_sources(cache,normalize=True)
        source=Path(route.__file__).read_text()
        self.assertLess(source.index("container('locked-cache-fetch'"),source.index("container('public-cache-access'"))
        self.assertLess(source.index("container('public-cache-access'"),source.index("container('format75'"))

    def test_public_readable_hardlinks_are_noops_and_unreadable_hardlinks_refuse(self):
        def identity(p):
            s=p.stat();return (s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,p.read_bytes())
        for mode in (0o444,0o640):
            with self.subTest(mode=oct(mode)),tempfile.TemporaryDirectory()as d:
                root=Path(d).resolve();cache=root/'cache';(cache/'registry/src').mkdir(parents=True)
                checkout=cache/'git/checkouts/rev/.git/objects/pack';checkout.mkdir(parents=True)
                database=cache/'git/db/objects/pack';database.mkdir(parents=True)
                original=database/'fixture.pack';original.write_bytes(b'actual Git shared pack shape');original.chmod(mode)
                link=checkout/'fixture.pack';os.link(original,link);before=identity(original)
                with patch.object(access.os,'fchmod',wraps=os.fchmod)as chmod:
                    if mode==0o444:
                        census,changed=access.public_sources(cache,normalize=True)
                        self.assertEqual(changed,0);self.assertEqual(census['files'],1);chmod.assert_not_called()
                        self.assertEqual(census,access.public_sources(cache)[0])
                    else:
                        with self.assertRaisesRegex(AssertionError,'hard-linked.*needs mode change'):access.public_sources(cache,normalize=True)
                        chmod.assert_not_called()
                self.assertEqual(identity(original),before);self.assertEqual(identity(link),before)

    def test_exact_data_references_and_real_original7_manifest_reuse(self):
        refs=route.MODULES/'references';self.assertEqual(route.common.sha(refs/'native611-data.json'),route.DATA_SHA);self.assertEqual(route.common.sha(refs/'formatted75-data.json'),route.FORMAT_SHA)
        for file in refs.glob('*.json'):
            raw=file.read_text();self.assertNotIn('https://',raw);self.assertNotIn('ghp_',raw);self.assertNotIn('github_pat_',raw);self.assertNotIn('X-Amz-',raw)
        native=json.loads((refs/'native611-data.json').read_bytes());self.assertEqual(native['sourceHead'],route.PRODUCER);self.assertFalse(native['qualified']);self.assertFalse(native['source69Issued'])
        self.assertEqual(native['actualProducerAndMaterial']['actualNewScheme']['sha256'],'fc8c1bb86086be1f2aa63200f3b7eb9ad4745540743d8122aa6965b6979f8c6e')

    def test_workflow_whole_inverse_and_unchanged_authorization(self):
        from test_native_current75_observation import previous_pr828_readability,previous_source430_workflow
        text=previous_source430_workflow((route.ROOT/'.github/workflows/rust-backend-checks.yml').read_text());old=previous_pr828_readability(previous_workflow(text))
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),OLD_WORKFLOW_SHA)
        auth=lambda t:t.split('  native-current75-observation-authorization:\n',1)[1].split('  native-current75-observation-producer:\n',1)[0]
        self.assertEqual(auth(text),auth(old))
        for name in ('native-current75-observation-producer','native-current75-observation-consumer'):
            line=text.split('  '+name+':\n',1)[1].split('\n',1)[0];self.assertIn('inputs.native_captured_consumers_only != true',line)
        job=text.split('\n  native-captured-consumers:\n',1)[1];self.assertIn('needs: [native-current75-observation-authorization]',job);self.assertNotIn('compiler-producer.yml',job)
        self.assertLess(job.index('test_native_captured_consumers.py'),job.index('native_captured_consumers.py --output'))
        self.assertIn('include-hidden-files: true',job);self.assertNotIn('/cache/',job);self.assertNotIn('native-compiler-material-only',job)
        self.assertEqual(text.count(' || inputs.native_captured_consumers_only == true))'),3)



    def test_complete_modifier_truth_table_uses_production_job_conditions(self):
        from test_native_current75_observation import previous_source430_workflow
        text=previous_source430_workflow((route.ROOT/'.github/workflows/rust-backend-checks.yml').read_text())
        keys=['current75_inventory_only','native_compiler_material_only','native_current75_observation_only','native_captured_consumers_only']
        jobs={}
        for name in ['checks','public-python','required','native-platform-inventory','native-compiler-material-authorization','native-compiler-material-producer','native-compiler-material-import','native-current75-observation-authorization','native-current75-observation-producer','native-current75-observation-consumer','native-captured-consumers']:
            body=re.split(r'\n  [a-z][a-z0-9-]*:\n',text.split('  '+name+':\n',1)[1],maxsplit=1)[0]
            jobs[name]=next(line.strip()[4:]for line in body.splitlines()if line.strip().startswith('if: '))
        def selected(name,event,flags):
            value=jobs[name].removeprefix('${{ ').removesuffix(' }}').replace('github.event_name',repr(event))
            for key,flag in zip(keys,flags):value=value.replace('inputs.'+key,str(flag))
            value=value.replace('true','True').replace('false','False').replace('&&',' and ').replace('||',' or ')
            value=re.sub(r'!(?!=)',' not ',value)
            return eval(value,{'__builtins__':{},'always':lambda:True})
        for flags in itertools.product([False,True],repeat=4):
            with self.subTest(flags=flags):
                for name in ('checks','public-python','required'):self.assertEqual(selected(name,'pull_request',flags),True)
                if flags[3]:
                    for name in ('checks','public-python','required','native-platform-inventory','native-compiler-material-authorization','native-compiler-material-producer','native-compiler-material-import','native-current75-observation-producer','native-current75-observation-consumer'):
                        self.assertFalse(selected(name,'workflow_dispatch',flags),name)
                    self.assertTrue(selected('native-captured-consumers','workflow_dispatch',flags))
                    self.assertEqual(selected('native-current75-observation-authorization','workflow_dispatch',flags),flags[2])
                else:self.assertFalse(selected('native-captured-consumers','workflow_dispatch',flags))
        for name in ('checks','public-python','required'):self.assertTrue(selected(name,'workflow_dispatch',[False]*4))
        for name in ('native-current75-observation-producer','native-current75-observation-consumer'):self.assertTrue(selected(name,'workflow_dispatch',[False,False,True,False]))


    def test_interrupted_nested_original7_exact_recovery_stops_keeps_and_retains(self):
        def fixture(root):
            receipts=root/'receipts';receipts.mkdir();evidence=root/'original7';(evidence/'control').mkdir(parents=True);(evidence/'results').mkdir()
            manifest=receipts/'original7-inputs.json';manifest.write_bytes(b'{}');head='a'*40;image='sha256:'+'1'*64;cid='2'*64
            owner='compact-original7-'+hashlib.sha256((str(evidence)+route.common.sha(manifest)+head).encode()).hexdigest()[:16]
            plan=dict(schema='portable-local-original7-run/v1',armed=True,source=dict(head=head),image=image,tools=dict(architecture='amd64'),source69Issued=False,owner=owner)
            planfile=evidence/'control/plan.json';planfile.write_text(json.dumps(plan))
            (evidence/'results/bound-inputs.json').write_text(json.dumps(dict(planSHA256=route.common.sha(planfile),manifestSHA256=route.common.sha(manifest),sourceHead=head,owner=owner)))
            (evidence/'ownership.json').write_text(json.dumps(dict(cid=cid,owner=owner,image=image)))
            return receipts,evidence,head,image,cid,owner
        for recorded in (True,False):
            with self.subTest(recorded=recorded),tempfile.TemporaryDirectory()as d:
                receipts,evidence,head,image,cid,owner=fixture(Path(d).resolve());calls=[]
                if not recorded:(evidence/'ownership.json').unlink()
                def capture(label,argv,seconds=10,cap=65536,dest=None):
                    calls.append(argv);stdout=dest or receipts/(label+'.stdout');stderr=receipts/(label+'.stderr');stderr.write_bytes(b'')
                    if argv[1]=='inspect':
                        state=dict(Id=cid,Image=image,Config=dict(Labels={'org.compact.owner':owner,'org.compact.purpose':'original-seven-consumers-only'}),State=dict(Running=label.endswith('inspect'),Pid=123 if label.endswith('inspect')else 0,OOMKilled=False))
                        stdout.write_text(json.dumps([state]))
                    else:stdout.write_bytes(b'mock partial output custody'if argv[1]=='cp'else cid.encode())
                    return dict(exit=0,stdout=str(stdout),stderr=str(stderr))
                result=route.close_original7(evidence,receipts,dict(head=head),image,capture,True)
                self.assertEqual(result['status'],'STOPPED_KEPT_FOR_INDEPENDENT_DATA');self.assertEqual(result['pid'],0);self.assertFalse(result['removed']);self.assertFalse(result['independentDataCreated']);self.assertTrue(result['outputArchiveComplete'])
                self.assertEqual([a[1]for a in calls],['inspect','stop','inspect','cp']);self.assertFalse(any(a[1]in ('rm','start','exec')for a in calls))
                self.assertEqual(calls[0][-1],cid if recorded else owner)
                self.assertTrue((evidence/'failure-outputs.tar').exists());self.assertTrue((receipts/'original7-closure.json').exists())
                with self.assertRaises(ValueError):route.close_original7(evidence,receipts,dict(head='b'*40),image,capture,True)
                with self.assertRaises(ValueError):route.close_original7(evidence,receipts,dict(head=head),'sha256:'+'3'*64,capture,True)

    def test_preparation_raw_closure_pid0_oom_and_ownership_refusals(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();cid='1'*64;image='sha256:'+'2'*64;owner='unit';calls=[]
            state=dict(Id=cid,Image=image,Config=dict(Labels={'org.compact.owner':owner}),State=dict(Running=False,Pid=0,OOMKilled=False))
            def capture(label,argv,seconds=10,cap=65536,dest=None):
                calls.append(argv);out=root/(label+'.stdout');err=root/(label+'.stderr');exit=0;err.write_bytes(b'')
                if label.endswith('-stopped-inspect'):out.write_text(json.dumps([state]))
                elif label.endswith('-absence'):exit=1;out.write_bytes(b'');err.write_bytes(b'error: no such object')
                else:out.write_bytes(cid.encode())
                return dict(exit=exit,stdout=str(out),stderr=str(err))
            result=route.close_preparation('unit',cid,owner,image,capture)
            self.assertEqual(result['status'],'REMOVED');self.assertEqual([a[1]for a in calls],['stop','inspect','rm','inspect'])
            for key,mutant in [('Pid',123),('OOMKilled',True),('Running',True)]:
                state['State'][key]=mutant;calls.clear()
                with self.subTest(key=key),self.assertRaises(ValueError):route.close_preparation('unit',cid,owner,image,capture)
                self.assertNotIn('rm',[a[1]for a in calls]);state['State'].update(Pid=0,OOMKilled=False,Running=False)
            calls.clear();state['Image']='sha256:'+'3'*64
            with self.assertRaises(ValueError):route.close_preparation('unit',cid,owner,image,capture)
            self.assertNotIn('rm',[a[1]for a in calls])

    def test_download300_and_failure_only_admin_are_finite_not_work_retry(self):
        source=Path(route.__file__).read_text();self.assertIn("ARTIFACT+'/zip'],300,ZIP_BYTES",source);self.assertEqual(route.GLOBAL,3000)
        self.assertIn("administrative closure cannot replay work",source);self.assertIn("deadline+(120 if administrative else 0)",source)
        self.assertIn("save('result.json',result);limits();need(time.monotonic()<deadline",source)


    def test_private_git_checkout_symlinks_count_metadata_without_following_or_escape(self):
        # Real midnight-ledger checkout shape seen under Cargo's git/checkouts.
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();cache=root/'cache';cache.mkdir()
            revision=cache/'git/checkouts/midnight-ledger-e03b48c10126183d/7eb766d'
            link=revision/'wasm-proving-demos/webpage/public/midnight/dust/spend.zkir.sha256';link.parent.mkdir(parents=True)
            text='../../../../../ledger/static/dust/spend.zkir.sha256';link.symlink_to(text)
            # The target can be absent while the checkout is being populated.
            self.assertEqual(route.accounted_size(cache,private_cache=True),link.lstat().st_size)
            target=revision/'ledger/static/dust/spend.zkir.sha256';target.parent.mkdir(parents=True);target.write_bytes(b'fixture checksum body')
            directory_link=cache/'checkout-directory';directory_link.symlink_to('git/checkouts',target_is_directory=True)
            expected=len(b'fixture checksum body')+link.lstat().st_size+directory_link.lstat().st_size
            self.assertEqual(route.accounted_size(cache,private_cache=True,live=True),expected)
            self.assertEqual(route.accounted_size(cache,private_cache=True),expected)
            # Ordinary receipt/output roots continue to refuse any alias.
            with self.assertRaisesRegex(ValueError,'output alias refused'):route.accounted_size(cache)
            directory_link.unlink();link.unlink()
            for target_name in ('../absent-outside',str(root/'outside')):
                escaping=cache/'escape';escaping.symlink_to(target_name)
                with self.subTest(target=target_name),self.assertRaisesRegex(ValueError,'escapes private cache'):route.accounted_size(cache,private_cache=True,live=True)
                escaping.unlink()
            outside=root/'outside';outside.mkdir();indirect=cache/'indirect';indirect.symlink_to(outside,target_is_directory=True)
            alias=cache/'alias';alias.symlink_to('indirect/absent')
            with self.assertRaises(ValueError):route.accounted_size(cache,private_cache=True)
            alias.unlink();indirect.unlink()
            fifo=cache/'pipe';os.mkfifo(fifo)
            with self.assertRaisesRegex(ValueError,'special accounting node'):route.accounted_size(cache,private_cache=True)

    def test_failure_console_summary_preserves_actual_phase_cause_on_one_line(self):
        steps=[dict(label='locked-cache-fetch',exit=0,error="ValueError('output alias refused')"),dict(label='locked-cache-fetch-absence',exit=1,error=None)]
        summary=route.failure_summary(dict(status='FAILED',error="ValueError('bounded phase failed: locked-cache-fetch')"),steps)
        self.assertIn('locked-cache-fetch',summary);self.assertIn('output alias refused',summary);self.assertIn('"phaseExit": 0',summary)
        self.assertNotIn('\n',summary)
        summary=route.failure_summary(dict(status='FAILED',error='line1\nline2'),[])
        self.assertNotIn('\n',summary);self.assertIn('line1\\nline2',summary)


    def test_nonzero_work_exit_keeps_phase_stderr_nested_result_and_small_artifact_safe(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();receipts=root/'receipts';receipts.mkdir();formatted=root/'format-root/output';formatted.mkdir(parents=True)
            (receipts/'format75.stderr').write_text('x'*4000+'\nformatter actual failure\nAuthorization: Bearer secret\nhttps://host/path?sig=private\nghp_1234567890abc\n')
            (receipts/'commands.json').write_text('{}');(root/'cache').mkdir();(root/'cache/private-body').write_bytes(b'excluded')
            (root/'material').mkdir();(root/'material/capture.zip').write_bytes(b'excluded binary')
            nested=dict(status='FAILED',error='format-69 deadline',checked=69);(formatted/'result.json').write_text(json.dumps(nested));(formatted/'cases.json').write_text('[]')
            steps=[dict(label='format75',exit=1,error=None,failed=True,allowedExits=[0],administrative=False),dict(label='format75-absence',exit=1,error=None,failed=False,allowedExits=[0,1],administrative=True)]
            result=dict(status='FAILED',error='bounded phase failed: format75; exit=1; cause=None')
            summary=json.loads(route.failure_summary(result,steps,root).split(': ',1)[1])
            self.assertEqual(summary['phase'],'format75');self.assertEqual(summary['phaseExit'],1);self.assertEqual(summary['formatter'],nested)
            self.assertIn('formatter actual failure',summary['stderrTail']);self.assertNotIn('secret',summary['stderrTail']);self.assertNotIn('sig=private',summary['stderrTail']);self.assertNotIn('ghp_',summary['stderrTail'])
            meta=route.write_diagnostics(root,result,steps);self.assertLess(meta['bytes'],8*1024**2)
            files={str(p.relative_to(root/'diagnostics'))for p in (root/'diagnostics').rglob('*')if p.is_file()}
            self.assertIn('summary.json',files);self.assertIn('formatter/result.json',files);self.assertIn('formatter/cases.json',files)
            self.assertFalse(any('capture.zip'in n or 'cache/'in n or 'binary'in n for n in files))
            text=''.join(p.read_text()for p in (root/'diagnostics').rglob('*')if p.is_file());self.assertNotIn('sig=private',text);self.assertNotIn('ghp_',text)
            workflow=(route.ROOT/'.github/workflows/rust-backend-checks.yml').read_text();small=workflow.split('      - name: Retain small captured-consumer diagnostics separately\n',1)[1]
            self.assertIn('native-captured-consumers/diagnostics/',small);self.assertNotIn('/material/',small);self.assertNotIn('/cache/',small)


    def test_nested_original7_worker_failure_is_visible_and_in_small_diagnostics(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();(root/'receipts').mkdir();original=root/'original7';(original/'results').mkdir(parents=True)
            (original/'host-result.json').write_text(json.dumps(dict(status='FAILED',error="AssertionError('original7')")));(original/'host-steps.json').write_text('[]')
            (original/'results/result.json').write_text(json.dumps(dict(status='FAILED',error='worker permission denied')))
            (original/'results/steps.json').write_text(json.dumps([dict(label='tests',exit=1,reason='test failed')]))
            (original/'original7.stderr').write_text("PermissionError: [Errno 13] Permission denied: '/results/target-add.stdout'\n")
            summary=json.loads(route.failure_summary(dict(status='FAILED',error='outer original7 failed'),[],root).split(': ',1)[1])
            self.assertEqual(summary['original7']['host']['status'],'FAILED');self.assertEqual(summary['original7']['workerPhase']['label'],'tests')
            self.assertIn('target-add.stdout',summary['original7']['original7.stderrTail'])
            route.write_diagnostics(root,dict(status='FAILED',error='outer original7 failed'),[])
            self.assertTrue((root/'diagnostics/original7/results/result.json').exists());self.assertTrue((root/'diagnostics/original7/host-steps.json').exists())
            (original/'results/result.json').unlink();(original/'results/steps.json').unlink()
            (original/'host-steps.json').write_text(json.dumps([dict(label='stage',exit=0,reason=None),dict(label='original7',exit=1,reason=None)]))
            summary=json.loads(route.failure_summary(dict(status='FAILED',error='outer original7 failed'),[],root).split(': ',1)[1])
            self.assertTrue(summary['original7']['workerResultAbsent']);self.assertEqual(summary['original7']['workerPhase']['source'],'host worker exec');self.assertEqual(summary['original7']['workerPhase']['exit'],1)
            (original/'host-steps.json').write_text(json.dumps([dict(label='results-worker-probe',exit=1,reason=None)]));(original/'results-worker-probe.stderr').write_text('worker501 write denied')
            summary=json.loads(route.failure_summary(dict(status='FAILED',error='results probe failed'),[],root).split(': ',1)[1]);self.assertIn('worker501 write denied',summary['original7']['hostStderrTail'])

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--docker-public-cache-access-control':print(json.dumps(docker_public_cache_access_control(sys.argv[2]),indent=2))
    else:unittest.main()
