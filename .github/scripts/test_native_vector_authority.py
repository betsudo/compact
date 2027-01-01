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
"""Structural/custody UNIT refusals only; no eligible native-positive fixture."""
import ast,copy,gzip,hashlib,importlib.util,json,os,stat,struct,sys,tempfile,unittest,urllib.request,zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).absolute().parents[2]
# Direct execution works after adoption. Offline review uses a real source overlay.
sys.path[:0]=[str(ROOT/'.github/scripts'),str(ROOT/'tools/compact-rust-backend')]
import current_vector_qualification as q
import native_vector_legacy as driver
import current_emission_payload as payload
import source430_v2_evidence as source_v2
import scope76_current_context as scope
import compiler_closure as closure

CALLER=Path(__file__).with_name('authorize_native_vector.py')
TREE=ast.parse(CALLER.read_bytes())
NAMESPACE=dict(q=q,driver=driver,payload=payload,source_v2=source_v2,scope=scope,closure=closure,SimpleNamespace=SimpleNamespace,Path=Path,
    sys=sys,os=os,stat=stat,struct=struct,json=json,hashlib=hashlib,time=__import__('time'),shutil=__import__('shutil'),
    urllib=urllib,re=__import__('re'),zipfile=zipfile,ROOT=ROOT)
NAMESPACE['urllib'].request=__import__('urllib.request',fromlist=['request'])
NAMESPACE['ssl']=__import__('ssl')
NAMESPACE['_boot']=SimpleNamespace(code_pins=lambda:{'.github/scripts/native_vector_legacy.py':{'UNIT':'not authority'}},entry_pin={'UNIT':'entry'})
NODES=[n for n in TREE.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))and getattr(n,'name','')not in('main','run_native','completed','Session')]
NODES += [n for n in TREE.body if isinstance(n,ast.Assign)and any(isinstance(v,ast.Name)and v.id in ('META','ZIP_BYTES','EXPANDED','MEMBER_BYTES','ZIP_INDEX','MAX_MEMBERS','CA','WORKFLOW')for v in n.targets)]
exec(compile(ast.Module(body=NODES,type_ignores=[]),str(CALLER),'exec'),NAMESPACE)


class AuthorityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='vector-authority-unit-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();NAMESPACE['ROOT']=self.root
        self.ctx=dict(repository='betsudo/compact',source_sha='1'*40,system='x86_64-linux',run_id='2',run_attempt='1',producer_attempt='1',artifact_id='3')
    def session(self):
        root=payload.Root(self.root);value=SimpleNamespace(root=root,bulk=[],check=lambda:None)
        def close():
            for fd,opened,*rest in value.bulk:
                os.close(fd)
                for d in reversed(opened):os.close(d)
            root.close()
        self.addCleanup(close);return value
    def archive(self,names=None):
        name='native-bootstrap-2-1/authority/native-job-inputs.json'
        path=self.root/'native.zip'
        with zipfile.ZipFile(path,'w')as z:
            for n in names or [name]:z.writestr(n,b'{"UNIT_ONLY_NOT_NATIVE_AUTHORITY":true}')
        raw=path.read_bytes();meta=dict(name='vector-native-legacy-2-1-'+'1'*40,expired=False,workflow_run={'id':2},size_in_bytes=len(raw),digest='sha256:'+hashlib.sha256(raw).hexdigest())
        return path,meta
    def test_workflow_native_entry_checksum_literals_match_actual_entry_at_both_calls(self):
        import re
        fixture=ROOT/'tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz'
        body=gzip.decompress(fixture.read_bytes())
        self.assertEqual(hashlib.sha256(body).hexdigest(),'6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d')
        workflow=body.decode()
        entry=CALLER.with_name('native_vector_entry.py')
        expected=hashlib.sha256(entry.read_bytes()).hexdigest()
        commands=re.findall(r"(?m)^[ \t]*printf '%s\\n' '([0-9a-f]{64})  \.github/scripts/native_vector_entry\.py' \| /usr/bin/sha256sum --check --strict$",workflow)
        self.assertEqual(len(commands),2,'both strict before-invocation checksum commands must remain literal')
        self.assertEqual(commands,[expected,expected],'both native run/completed pins must match the whole entry body')
        self.assertNotIn('3d53e42a72b0050029e52561e964d85f40bf1fe4617306c56373c2d307f679b3  .github/scripts/native_vector_entry.py',workflow)

    def test_checked_in_actor_plan_reaches_actual_source_contract(self):
        # Source/configuration only: no eligible native context or service admission.
        entry=CALLER.with_name('native_vector_entry.py');body=entry.read_bytes()
        assignment=next(node for node in ast.parse(body).body if isinstance(node,ast.Assign)
                        and any(isinstance(target,ast.Name)and target.id=='PINS'for target in node.targets))
        code=ast.literal_eval(assignment.value)
        plan_body=(ROOT/'.github/vector-native-pr831-v1/actor-plan.json').read_bytes()
        plan=json.loads(plan_body);peer=json.loads((ROOT/'.github/vector-native-pr831-v1/actor-source.json').read_bytes())
        boot=SimpleNamespace(code_pins=lambda:code,entry_pin=dict(path='.github/scripts/native_vector_entry.py',
                             bytes=len(body),sha256=hashlib.sha256(body).hexdigest()))
        pins=dict(actorPlan=dict(sha256=hashlib.sha256(plan_body).hexdigest()))
        with patch.dict(NAMESPACE,_boot=boot):
            NAMESPACE['actor_contract'](plan,peer,pins,fixed_profile=q.PR831_PROFILE)
            with self.assertRaisesRegex(ValueError,'exact independently reviewed head-free native actor plan'):
                NAMESPACE['actor_contract'](plan,peer,pins)
            stale=copy.deepcopy(plan);stale['driver']['sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'exact independently reviewed head-free native actor plan'):
                NAMESPACE['actor_contract'](stale,peer,pins,fixed_profile=q.PR831_PROFILE)

    def test_runtime437_and_actor437_keep_exact_signed_count_and_namespace(self):
        # Structural UNIT-only helper invocation: software resolution/ELF input
        # boundaries are explicit mocks. This is not a native-positive fixture.
        tool=self.root/'UNIT-not-executed';header=bytearray(20);header[:6]=b'\x7fELF\x02\x01';header[18:20]=(62).to_bytes(2,'little');tool.write_bytes(header)
        tool_pin=driver.pin(tool)
        software=dict(rows=[tool_pin],executables={name:tool_pin for name in('rustc','cargo','node','nix','git')},toolPath=str(self.root),cargoHome='UNIT',rustupHome='UNIT')
        runtime_root=self.root/'runtime'
        rows=[dict(path='UNIT-%03d.js'%i,bytes=1,sha256='a'*64,mode=0o444)for i in range(437)]
        runtime=dict(version='0.18.0',rows=rows)
        actual={str(runtime_root/r['path']):{k:r[k]for k in('bytes','sha256','mode')}for r in rows}
        with patch.object(NAMESPACE['shutil'],'which',return_value=str(tool)),patch.object(driver,'tree',return_value=actual):
            NAMESPACE['software_contract'](software,runtime,runtime_root)
            for count in(418,434,435,436,438):
                changed=copy.deepcopy(runtime);changed['rows']=(rows+[{**rows[-1],'path':'extra.js'}])[:count]
                with self.subTest(count=count),self.assertRaises(ValueError):NAMESPACE['software_contract'](software,changed,runtime_root)
            changed=copy.deepcopy(runtime);changed['rows'][-1]=dict(changed['rows'][0])
            with self.assertRaises(ValueError):NAMESPACE['software_contract'](software,changed,runtime_root)
            with patch.object(driver,'tree',return_value=dict(actual,EXTRA={})),self.assertRaises(ValueError):NAMESPACE['software_contract'](software,runtime,runtime_root)
        boot=NAMESPACE['_boot'];plan=dict(driver=boot.code_pins()['.github/scripts/native_vector_legacy.py'],code=boot.code_pins(),bootstrap=boot.entry_pin,
            mode='native-linux-x64',sourceSystem='x86_64-linux',runtimeCount=437,rustVersion='1.99.0',
            limits=dict(seconds=1800,targetBytes=4*1024**3,outputBytes=512*1024**2,cargoHomeBytes=1024**3,liveGiB=30))
        peer=dict(verdict=scope.ACTOR_VERDICT,inputPlanSHA256='a'*64,findings=[]);pins=dict(actorPlan=dict(sha256='a'*64))
        NAMESPACE['actor_contract'](plan,peer,pins)
        for count in(418,434,435,436,438):
            with self.subTest(count=count),self.assertRaises(ValueError):NAMESPACE['actor_contract'](dict(plan,runtimeCount=count),peer,pins)

    def workflow_inline(self,marker):
        workflow=(ROOT/'.github/workflows/build-compiler.yml').read_text()
        self.assertEqual(workflow.count("<<'"+marker+"'"),1)
        return '\n'.join(line[10:]for line in workflow.split("<<'"+marker+"'\n",1)[1].split('\n          '+marker,1)[0].splitlines())

    def test_current_vector_rustup_supply_precedes_toolchain_and_matches_signed_body(self):
        workflow=(ROOT/'.github/workflows/build-compiler.yml').read_text()
        self.assertIn('\n  component-vector-proof:\n',workflow)
        job=workflow.split('  current-vector-native-legacy:\n',1)[1].split('\n  component-vector-proof:\n',1)[0]
        supply=job.split('      - name: Supply signed native Vector rustup\n',1)[1].split('      - name: Setup Rust toolchain for native backend\n',1)[0]
        software=json.loads((ROOT/'.github/vector-native/software.json').read_bytes())
        rustup=software['executables']['cargo']
        self.assertEqual(software['executables']['rustc'],rustup)
        self.assertIn(rustup,software['rows'])
        self.assertIn('https://static.rust-lang.org/rustup/archive/1.29.3/x86_64-unknown-linux-gnu/rustup-init',supply)
        self.assertIn(rustup['sha256'],supply)
        self.assertIn(str(rustup['bytes']),supply)
        self.assertIn('/usr/bin/mv -f -- "$rustup_temp" /home/runner/.cargo/bin/rustup',supply)
        self.assertIn('rustup proxy changed before supply',supply)
        self.assertIn('rustup proxy changed: ',supply)
        component=workflow.split('  component-vector-proof:\n',1)[1]
        self.assertLess(component.index('      - name: Import compiler shell prerequisites\n'),component.index('      - name: Supply signed component Vector rustup\n'))
        self.assertLess(component.index('      - name: Supply signed component Vector rustup\n'),component.index('      - name: Setup Rust toolchain for native backend\n'))
        component_supply=component.split('      - name: Supply signed component Vector rustup\n',1)[1].split('      - name: Setup Rust toolchain for native backend\n',1)[0]
        self.assertEqual(component_supply.replace('component-bootstrap','native-bootstrap').replace('          test "$VECTOR_BOOTSTRAP" = "$bootstrap"\n          test -d "$bootstrap"\n','          mkdir -p "$bootstrap"\n          export VECTOR_BOOTSTRAP="$bootstrap"\n          printf \'VECTOR_BOOTSTRAP=%s\\n\' "$bootstrap" >> "$GITHUB_ENV"\n'),supply)
        self.assertIn('signed rustup body differs after supply',component_supply)

    def test_actual_workflow_vendor_node_verifier_and_refusals(self):
        # UNIT filesystem mapping for the fixed install target only; all staged
        # body, ELF, ordinary-file and manifest checks execute actual workflow Code.
        node=self.root/'node';prior=self.root/'prior-node';prior.write_bytes(b'UNIT-prior')
        header=bytearray(20);header[:6]=b'\x7fELF\x02\x01';header[18:20]=(62).to_bytes(2,'little');node.write_bytes(header)
        expected=dict(path='/usr/local/bin/node',bytes=len(header),sha256=hashlib.sha256(header).hexdigest())
        software=dict(executables=dict(node=expected),rows=[expected])
        manifest=self.root/'.github/vector-native/software.json';manifest.parent.mkdir(parents=True)
        code=compile(self.workflow_inline('PYNODEVERIFY'),'actual-workflow-PYNODEVERIFY','exec')
        def run(value,candidate=node):
            manifest.write_text(json.dumps(value))
            mapped=SimpleNamespace(Path=lambda path:prior if str(path)=='/usr/local/bin/node'else Path(path))
            with patch.dict(sys.modules,{'pathlib':mapped}),patch.dict(os.environ,GITHUB_WORKSPACE=str(self.root)),patch.object(sys,'argv',['-',str(candidate)]):exec(code,{})
        run(software)
        receipt=json.loads((self.root/'node-supply.json').read_bytes())
        self.assertEqual(receipt['expected'],expected);self.assertEqual(receipt['staged']['sha256'],expected['sha256'])
        self.assertEqual(receipt['prior']['sha256'],hashlib.sha256(b'UNIT-prior').hexdigest())
        for field,value in(('sha256','0'*64),('bytes',21),('path','/tmp/other-node')):
            changed=copy.deepcopy(software);changed['executables']['node'][field]=value
            with self.subTest(field=field),self.assertRaises(AssertionError):run(changed)
        with self.assertRaises(AssertionError):run(dict(software,rows=[]))
        alias=self.root/'node-alias';alias.symlink_to(node)
        with self.assertRaises(AssertionError):run(software,alias)
        with self.assertRaises(AssertionError):run(software,self.root)
        wrong=bytearray(header);wrong[18:20]=(183).to_bytes(2,'little');node.write_bytes(wrong)
        changed=copy.deepcopy(software);changed['executables']['node']['sha256']=hashlib.sha256(wrong).hexdigest()
        with self.assertRaises(AssertionError):run(changed)
        self.assertEqual(prior.read_bytes(),b'UNIT-prior','verification must not change the install target')

    def test_actual_workflow_whole_software_precheck_retains_mismatches(self):
        manifest=self.root/'.github/vector-native/software.json';manifest.parent.mkdir(parents=True)
        boot=self.root/'boot';(boot/'node-supply').mkdir(parents=True)
        first=self.root/'first';second=self.root/'second';first.write_bytes(b'first');second.write_bytes(b'second')
        rows=[driver.pin(first),driver.pin(second)];manifest.write_text(json.dumps(dict(rows=rows)))
        code=compile(self.workflow_inline('PYSOFTWARE'),'actual-workflow-PYSOFTWARE','exec')
        def run():
            with patch.dict(os.environ,GITHUB_WORKSPACE=str(self.root),VECTOR_BOOTSTRAP=str(boot)):exec(code,{})
        run();receipt=boot/'node-supply/software-observed.json'
        self.assertTrue(all(row['matches']for row in json.loads(receipt.read_bytes())['rows']))
        second.write_bytes(b'changed')
        with self.assertRaisesRegex(AssertionError,'signed software body precheck differs'):run()
        recorded=json.loads(receipt.read_bytes())['rows'];self.assertTrue(recorded[0]['matches']);self.assertFalse(recorded[1]['matches'])
        self.assertEqual(recorded[1]['actual'],driver.pin(second));self.assertEqual(recorded[1]['expected'],rows[1])
        second.unlink()
        with self.assertRaises(AssertionError):run()
        self.assertEqual(json.loads(receipt.read_bytes())['rows'][1]['error'],'FileNotFoundError')
        second.symlink_to(first)
        with self.assertRaises(AssertionError):run()
        self.assertEqual(json.loads(receipt.read_bytes())['rows'][1]['error'],'AssertionError')

    def test_workflow_node_supply_keeps_signed_software_and_immutable_vendor(self):
        software=json.loads((ROOT/'.github/vector-native/software.json').read_bytes())
        self.assertEqual(len(software['rows']),12)
        self.assertEqual(software['executables']['node'],dict(path='/usr/local/bin/node',bytes=126891984,sha256='a7ec1b37e6ff9d187e4198c5b6df9a4eb1c74dd31804fb3bac55cc4ceca1ac01'))
        workflow=(ROOT/'.github/workflows/build-compiler.yml').read_text()
        self.assertIn('https://nodejs.org/dist/v24.22.3/node-v24.22.3-linux-x64.tar.xz',workflow)
        self.assertIn("'4f2b175a6d53a5c617a80dba2676238a0688cef28c6da4eba35c7d844e66fcfb' \"$node_archive\" | /usr/bin/sha256sum --check --strict",workflow)
        self.assertIn('sudo /usr/bin/install --mode=0755 -- "$node_supply/node" /usr/local/bin/node',workflow)
        self.assertEqual(workflow.count('run: &vector_node_supply |'),1);self.assertEqual(workflow.count('run: *vector_node_supply'),1)
        blocks=dict(__import__('re').findall(r'(?ms)^  (current-vector-native-legacy|component-vector-proof):\n(.*?)(?=^  [A-Za-z0-9_-]+:|\Z)',workflow))
        producer=blocks['current-vector-native-legacy'];consumer=blocks['component-vector-proof']
        self.assertLess(producer.index('run: &vector_node_supply |'),producer.index('- name: Prepare runtime and locked native Vector software inputs'))
        self.assertLess(consumer.index('run: *vector_node_supply'),consumer.index('- name: Issue and check real native Vector prerequisites before proof output or keys'))

    def test_isolated_entry_refuses_ordinary_interpreter(self):
        import subprocess
        result=subprocess.run([sys.executable,'-B',str(CALLER.with_name('native_vector_entry.py')),'run'],capture_output=True,timeout=10)
        self.assertNotEqual(result.returncode,0);self.assertIn(b'python -I -S -B',result.stderr)
    def test_held_metadata_limit_refuses_before_read(self):
        entry=ast.parse(CALLER.with_name('native_vector_entry.py').read_bytes())
        nodes=[n for n in entry.body if isinstance(n,ast.FunctionDef)and n.name in('require','file_kind','held','check_held','close_held')]
        namespace=dict(os=os);exec(compile(ast.Module(body=nodes,type_ignores=[]),'actual-entry-held','exec'),namespace)
        path=self.root/'oversize-metadata'
        with path.open('wb')as f:f.truncate(4*1024**2+1)
        with patch.object(os,'read',side_effect=AssertionError('must refuse before allocation/read')):
            with self.assertRaises(ValueError):namespace['held'](str(path),4*1024**2,{os.getuid()})
    def test_old_source430_policy_is_not_vector_authority(self):
        old=json.loads((ROOT/'.github/source430/delegation.json').read_bytes())
        with self.assertRaises(ValueError):NAMESPACE['policy_contract'](old,b'',{},lambda pin:None)
    def test_wrong_invocation_and_archived_context_refuse(self):
        for change in ({'system':'aarch64-linux'},{'run_id':source_v2.ARCHIVED_RUN},{'repository':'other/repo'}):
            with self.assertRaises(ValueError):NAMESPACE['invocation'](dict(self.ctx,**change),{},lambda *args:b'')
    def test_owner_shape_validator_is_not_a_finalizer(self):
        actual=next(n for n in ast.parse(Path(q.__file__).read_bytes()).body if isinstance(n,ast.FunctionDef)and n.name=='owner_observations')
        self.assertFalse(any(isinstance(n,ast.Return)for n in ast.walk(actual)))
        called=[]
        def finish():called.append('live-finalized')
        finish.paths={'UNIT/live-body'}
        with patch.object(q,'owner_observations',return_value=None)as observation,patch.object(q,'owner_live',return_value=finish)as live:
            result=NAMESPACE['owner_finish'](self.root,{'UNIT':'pin'},{'UNIT':'unqualified'},'product',self.ctx)
            self.assertIs(result,finish);result();self.assertEqual(called,['live-finalized'])
            observation.assert_called_once();live.assert_called_once()
    def test_no_self_generated_peer_or_local_actor_admission(self):
        pins={'actorPlan':dict(sha256='a'*64)}
        for plan,peer in (({},{}),({'mode':'local-linux-arm64'},{'verdict':scope.ACTOR_VERDICT,'inputPlanSHA256':'a'*64,'findings':[]})):
            with self.assertRaises(ValueError):NAMESPACE['actor_contract'](plan,peer,pins)
    def test_service_endpoint_and_redirect_refuse_before_credentials_leave(self):
        for path in ('https://evil.invalid','repos/else/repo/actions/runs/2/attempts/1','repos/betsudo/compact/actions/../issues','repos/betsudo/compact/actions/runs/2/attempts/1?other=1'):
            with self.assertRaises(ValueError):NAMESPACE['api'](path,'UNIT_TOKEN',lambda:None)
        with self.assertRaises(ValueError):NAMESPACE['NoRedirect']().redirect_request(None,None,None,None,None,None)
    def test_service_job_incomplete_wrong_source_and_wrong_scope_refuse(self):
        base=dict(name=q.NATIVE_JOB_NAME,status='in_progress',conclusion=None,run_id=2,run_attempt=1,head_sha='1'*40,runner_id=1,labels=['ubuntu-latest'])
        for change in ({},{'status':'completed','conclusion':'failure'},{'status':'completed','conclusion':'success','run_attempt':2},{'status':'completed','conclusion':'success','head_sha':'2'*40},{'name':'Native current75 observations'}):
            with self.assertRaises(ValueError):NAMESPACE['native_job']({'jobs':[dict(base,**change)]},self.ctx,'1'*40,True)
    def test_compiler_artifact_exact_members_bind_existing_material_pins(self):
        path=self.root/'compiler.zip';bodies={'manifest.json':b'{"UNIT_ONLY":true}','closure.nar-export':b'UNIT NAR NOT A COMPILER'}
        with zipfile.ZipFile(path,'w')as z:
            for name,body in bodies.items():z.writestr(name,body)
        roles={role:dict(bytes=len(bodies[name]),sha256=hashlib.sha256(bodies[name]).hexdigest())for name,role in [('manifest.json','closureManifest'),('closure.nar-export','closureArchive')]}
        raw=path.read_bytes();meta=dict(id=3,name='compiler-2-1-x86_64-linux-'+'1'*40,expired=False,workflow_run={'id':2},size_in_bytes=len(raw),digest='sha256:'+hashlib.sha256(raw).hexdigest())
        result=NAMESPACE['compiler_archive'](self.session(),'compiler.zip',self.ctx,roles,meta)
        self.assertEqual(result['path'],'compiler.zip')
        for change in ({'id':99},{'name':'other-producer-attempt'},{'digest':'sha256:'+'0'*64}):
            with self.assertRaises(ValueError):NAMESPACE['compiler_archive'](self.session(),'compiler.zip',self.ctx,roles,dict(meta,**change))
        bad=copy.deepcopy(roles);bad['closureArchive']['sha256']='0'*64
        with self.assertRaises(ValueError):NAMESPACE['compiler_archive'](self.session(),'compiler.zip',self.ctx,bad,meta)
    def test_archive_custody_is_not_native_admission(self):
        path,meta=self.archive();result,census=NAMESPACE['archive_inputs'](self.session(),'native.zip',meta,self.ctx)
        self.assertEqual(result,{'UNIT_ONLY_NOT_NATIVE_AUTHORITY':True});self.assertEqual(census['members'],1)
    def test_archive_service_digest_context_and_zip_namespace_refuse(self):
        for change in ({'digest':'sha256:'+'0'*64},{'name':'wrong-attempt'},{'workflow_run':{'id':99}},{'expired':True}):
            with self.subTest(change=change):
                path,meta=self.archive()
                with self.assertRaises(ValueError):NAMESPACE['archive_inputs'](self.session(),'native.zip',dict(meta,**change),self.ctx)
        for names in (['../escape'],['/absolute'],['x','X'],['dir//'],['other.json']):
            with self.subTest(names=names):
                path,meta=self.archive(names)
                with self.assertRaises(ValueError):NAMESPACE['archive_inputs'](self.session(),'native.zip',meta,self.ctx)
    def test_archive_link_encryption_and_index_budget_refuse(self):
        path,meta=self.archive();name='native-bootstrap-2-1/authority/native-job-inputs.json'
        with zipfile.ZipFile(path,'w')as z:
            item=zipfile.ZipInfo(name);item.create_system=3;item.external_attr=(stat.S_IFLNK|0o777)<<16;z.writestr(item,b'other')
        raw=path.read_bytes();meta.update(size_in_bytes=len(raw),digest='sha256:'+hashlib.sha256(raw).hexdigest())
        with self.assertRaises(ValueError):NAMESPACE['archive_inputs'](self.session(),'native.zip',meta,self.ctx)
        path,meta=self.archive();raw=bytearray(path.read_bytes());at=raw.rfind(b'PK\x05\x06');struct.pack_into('<L',raw,at+12,NAMESPACE['ZIP_INDEX']+1);path.write_bytes(raw);meta.update(digest='sha256:'+hashlib.sha256(raw).hexdigest())
        with self.assertRaises(ValueError):NAMESPACE['archive_inputs'](self.session(),'native.zip',meta,self.ctx)
    def test_oversize_bulk_refuses_without_metadata_buffering(self):
        path=self.root/'native.zip'
        with path.open('wb')as f:f.truncate(NAMESPACE['ZIP_BYTES']+1)
        session=self.session()
        with self.assertRaises(ValueError):NAMESPACE['archive_inputs'](session,'native.zip',{},self.ctx)
        self.assertEqual(session.bulk,[])
    def test_software_requires_actual_root_roster_not_a_clean_declaration(self):
        with self.assertRaises(ValueError):NAMESPACE['software_contract']({'rows':[],'currentTrackedSourceClean':True},{},self.root)
    def full_caller(self):
        # Import the actual production controller, not an AST subset. Isolation/
        # signature authentication remains an explicit UNIT_ONLY boundary here.
        boot=SimpleNamespace(isolated=lambda:True)
        trust_path=ROOT/'.github/scripts/authorize_current_emission_corpus.py'
        spec=importlib.util.spec_from_file_location('unit_vector_trust',trust_path)
        trust=importlib.util.module_from_spec(spec);trust.__current75_bootstrap__=boot;spec.loader.exec_module(trust)
        spec=importlib.util.spec_from_file_location('unit_full_vector_controller',CALLER)
        module=importlib.util.module_from_spec(spec);module.__current75_bootstrap__=boot
        with patch.dict(sys.modules,{'authorize_current_emission_corpus':trust}):spec.loader.exec_module(module)
        module.ROOT=self.root;return module
    def test_actual_run_controller_genuine_recorder_shape_and_live_callbacks_UNIT_ONLY(self):
        module=self.full_caller();ctx=dict(self.ctx,repository='UNIT_ONLY_NOT_ELIGIBLE');tree='2'*40
        package=self.root/'UNIT-package';(package/'bin').mkdir(parents=True)
        scheme=package/'bin/compactc-scheme';scheme.write_bytes(b'UNIT_ONLY_NOT_A_COMPILER')
        measured=driver.pin(scheme)
        # Exact two-field output contract emitted by the genuine recorder.
        recipe=dict(status='passed',head=ctx['source_sha'],tree=tree,store=str(package),**{'compactc-scheme':dict(path=str(scheme),sha256=measured['sha256'])})
        self.assertEqual(set(recipe['compactc-scheme']),{'path','sha256'})
        materials={role:dict(path=role+'.json',bytes=0,sha256='0'*64,mode='100644')for role in q.MATERIALS}
        signed={role:dict(path=role+'.json',bytes=0,sha256='0'*64)for role in ('actorPlan','actorPeer','software','runtime')}
        values={role+'.json':{}for role in signed}
        values['software.json']=dict(rows=[],toolPath=os.environ.get('PATH',''),cargoHome=str(self.root),rustupHome=str(self.root))
        values.update({'sourceCapture.json':{'compilerSource':[]},'sourceReproduction.json':{'compilerBuildCommit':ctx['source_sha']},'recipe.json':recipe})
        evidence_finals=[]
        class Evidence:
            def __init__(self,root):self.dependencies=set()
            def obj(self,pin):
                path=pin['path']
                return values[path]if path in values else json.loads((module.ROOT/path).read_bytes())
            def final(self):evidence_finals.append(True)
        written={}
        def write(name,body):
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('x')as file:json.dump(body,file)
            written[name]=body;return dict(path=name,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        session=SimpleNamespace(started=__import__('time').monotonic(),read=lambda pin:json.dumps(values[pin['path']]).encode(),write=write,git=lambda *args:tree.encode(),check=lambda:None,finish_metadata=lambda:None)
        config_seen=[];live_finished=[]
        def sdk_boundary(argv):
            config=json.loads(Path(argv[argv.index('--inputs')+1]).read_bytes());config_seen.append(config)
            output=Path(argv[argv.index('--output')+1])
            for family in ('product','literal'):
                path=output/'owners'/family/'receipt.json';path.parent.mkdir(parents=True,exist_ok=True);path.write_text('{"UNIT_ONLY_NOT_NATIVE_OBSERVATION":true}')
            return 0
        def live(root,pin,value,family):
            def finish():live_finished.append(family)
            finish.paths={str(root/pin['path'])};return finish
        from contextlib import ExitStack
        with ExitStack()as stack:
            for name in ('actor_contract','software_contract','compiler_archive'):stack.enter_context(patch.object(module,name,return_value=None))
            stack.enter_context(patch.object(module,'api',return_value={}))
            stack.enter_context(patch.object(module,'service',return_value=({},{})))
            stack.enter_context(patch.object(module,'native_job',return_value={'id':7}))
            stack.enter_context(patch.object(q,'workflow_run_identity',return_value=ctx['source_sha']))
            stack.enter_context(patch.object(q,'Evidence',Evidence))
            stack.enter_context(patch.object(q,'producer_material',return_value=(None,None,lambda:None)))
            observation=stack.enter_context(patch.object(q,'owner_observations',return_value=None))
            live_call=stack.enter_context(patch.object(q,'owner_live',side_effect=live))
            sdk=stack.enter_context(patch.object(driver,'main',side_effect=sdk_boundary))
            result=module.run_native(session,dict(inputs=signed,workflow={'sha256':'3'*64}),ctx,dict(materials=materials,runtimeRoot='runtime',compilerZIP='compiler.zip'),'target/current-vector-qualification/UNIT_ONLY/authority',{'UNIT_ONLY':'not authenticated'},'UNIT_TOKEN')
            self.assertFalse(result['qualified']);self.assertEqual(config_seen[0]['scheme'],measured)
            self.assertEqual(observation.call_count,2);self.assertEqual(live_call.call_count,2);self.assertEqual(live_finished,['product','literal'])
            native=written[result['inputs']['path']];self.assertEqual(native['context'],ctx);self.assertEqual(native['jobID'],7);self.assertEqual(set(native['owners']),{'product','literal'})
            for index,change in enumerate(({'sha256':'0'*64},{'path':str(package/'missing')})):
                recipe['compactc-scheme']=dict(path=str(scheme),sha256=measured['sha256'])
                recipe['compactc-scheme'].update(change)
                with self.assertRaises((ValueError,FileNotFoundError)):
                    module.run_native(session,dict(inputs=signed,workflow={'sha256':'3'*64}),ctx,dict(materials=materials,runtimeRoot='runtime',compilerZIP='compiler.zip'),'target/current-vector-qualification/UNIT_BAD'+str(index)+'/authority',{},'UNIT_TOKEN')
            self.assertEqual(sdk.call_count,1)
        self.assertGreaterEqual(len(evidence_finals),4)
    def test_actual_completed_controller_admission_join_UNIT_ONLY(self):
        module=self.full_caller();ctx=dict(self.ctx,repository='UNIT_ONLY_NOT_ELIGIBLE');writes={}
        def write(name,body):writes[name]=body;return dict(path=name,bytes=1,sha256='a'*64)
        session=SimpleNamespace(write=write,check=lambda:None)
        body=dict(schema='finite-current-vector-native-job-inputs/v1',context=ctx,source69SHA256='b'*64,recipe={'UNIT_ONLY':'recipe'},owners={'product':{},'literal':{}},workflowSHA256='c'*64,jobID=7)
        fake_evidence=SimpleNamespace(final=lambda:None)
        with patch.object(module,'service',return_value=({},{})),patch.object(q,'workflow_run_identity',return_value=ctx['source_sha']),patch.object(module,'native_job',return_value={'id':7}),patch.object(module,'api',return_value={'id':9}),patch.object(module,'archive_inputs',return_value=(body,{'UNIT_ONLY':'custody'})),patch.object(q,'Evidence',return_value=fake_evidence),patch.object(q,'native_workflow')as checked:
            result=module.completed(session,{'workflow':dict(path='.github/workflows/build-compiler.yml',bytes=1,sha256='c'*64)},ctx,dict(nativeArtifactID='9',nativeArtifactZIP='native.zip'),'target/current-vector-qualification/UNIT_ONLY/service','UNIT_TOKEN')
            self.assertFalse(result['qualified']);admission=writes[result['admission']['path']]
            self.assertEqual(admission['context'],ctx);self.assertEqual(set(admission['workflow']),{'run','jobs','inputs'})
            self.assertEqual(checked.call_args.kwargs['admission'],admission)
            body['jobID']=8
            with self.assertRaises(ValueError):module.completed(session,{'workflow':{'sha256':'c'*64}},ctx,dict(nativeArtifactID='9',nativeArtifactZIP='native.zip'),'target/current-vector-qualification/UNIT_BAD/service','UNIT_TOKEN')
    def test_base_three_null_slots_and_old_authorities_are_unchanged(self):
        table=json.loads((ROOT/q.TABLE).read_bytes())
        self.assertEqual({key:table['activation'][key]for key in q.SLOTS},dict.fromkeys(q.SLOTS))
        self.assertNotIn('authorize_source430_inputs',CALLER.read_text())

    def test_actual_workflow_runtime_copy_whole_manifest_and_refusals(self):
        # Execute the real workflow excerpt; only its expensive Nix build lies
        # outside this UNIT fixture. Physical path/body/hash/copy/mode checks run
        # unchanged. This synthetic graph grants no runtime/native qualification.
        import re,subprocess,textwrap
        workflow=(ROOT/'.github/workflows/build-compiler.yml').read_text()
        found=re.findall(r"<<'PYRUNTIME'\n(.*?)^\s*PYRUNTIME\s*$",workflow,re.M|re.S)
        self.assertEqual(len(found),1);script=textwrap.dedent(found[0])
        # Preserve the historical roster law while exercising the current path
        # through the actual excerpt, with no fallback to that old authority.
        actual=json.loads((ROOT/'.github/vector-native/runtime.json').read_bytes())
        self.assertEqual(actual['version'],'0.18.0');self.assertEqual(len(actual['rows']),437)
        source=self.root/'runtime-source';source.mkdir();rows=[]
        for i in range(437):
            name='package.json'if i==0 else 'files/unit-%03d.bin'%i
            body=b'{"version":"0.18.0"}'if i==0 else('synthetic runtime row %d\n'%i).encode()
            path=source/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(body);path.chmod(0o444)
            rows.append(dict(path=name,bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),mode=0o444))
        for case in ('positive','historical-only','count435','count436','count438','hash','bytes','parentpath','absolute','duplicate','mode','version','sourcealias','targetalias'):
            with self.subTest(case=case):
                workspace=self.root/case;manifest=workspace/'.github/vector-native-pr841-v1/runtime.json';manifest.parent.mkdir(parents=True)
                historical=workspace/'.github/vector-native/runtime.json';historical.parent.mkdir(parents=True)
                value=dict(version='0.18.0',rows=copy.deepcopy(rows));runtime=source;target=workspace/'runtime'
                if case.startswith('count'):
                    count=int(case[5:]);value['rows']=value['rows'][:count]if count<437 else value['rows']+[copy.deepcopy(rows[0])]
                elif case=='hash':value['rows'][0]['sha256']='0'*64
                elif case=='bytes':value['rows'][0]['bytes']+=1
                elif case=='parentpath':value['rows'][0]['path']='other/../package.json'
                elif case=='absolute':value['rows'][0]['path']='/package.json'
                elif case=='duplicate':value['rows'][-1]=copy.deepcopy(rows[0])
                elif case=='mode':value['rows'][0]['mode']=0o644
                elif case=='version':value['version']='0.18.1'
                elif case=='sourcealias':runtime=workspace/'source-alias';runtime.symlink_to(source)
                elif case=='targetalias':target.symlink_to(source)
                if case=='historical-only':
                    historical.write_text(json.dumps(value))
                else:
                    manifest.write_text(json.dumps(value))
                    # The valid current manifest must win even when the old
                    # authority has an incompatible body in the same checkout.
                    historical.write_text(json.dumps(dict(version='0.18.0',rows=[])))
                historical_before=historical.read_bytes()
                result=subprocess.run([sys.executable,'-B','-',str(runtime),str(target)],input=script.encode(),capture_output=True,
                    env=dict(os.environ,GITHUB_WORKSPACE=str(workspace)),timeout=15)
                self.assertEqual(historical.read_bytes(),historical_before)
                if case=='positive':
                    self.assertEqual(result.returncode,0,result.stderr.decode())
                    copied=[]
                    for path in sorted(target.rglob('*')):
                        if path.is_file():
                            body=path.read_bytes();copied.append(dict(path=path.relative_to(target).as_posix(),bytes=len(body),
                                sha256=hashlib.sha256(body).hexdigest(),mode=stat.S_IMODE(path.stat().st_mode)))
                    self.assertEqual(copied,sorted(rows,key=lambda row:row['path']))
                    self.assertEqual(json.loads((target/'package.json').read_bytes())['version'],'0.18.0')
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn(b'FileNotFoundError'if case=='historical-only'else b'AssertionError',result.stderr)
                    if case in('hash','bytes'):
                        row=value['rows'][0];body=(source/row['path']).read_bytes()
                        expected=(f"runtime row {row['path']}: expected bytes={row['bytes']} sha256={row['sha256']}; "
                                  f"actual bytes={len(body)} sha256={hashlib.sha256(body).hexdigest()}")
                        self.assertIn(expected.encode(),result.stderr)
                    if case=='targetalias':self.assertTrue(target.is_symlink())
                    else:self.assertFalse(target.exists())


class Pr831PolicyFrames(unittest.TestCase):
    """UNIT source frames only, not signed/native/service acceptance."""
    def test_explicit_successor_policy_has_one_extra_signed_input_and_keeps_exclusions(self):
        key=b'UNIT KEY NOT AUTHORITY';pin=lambda n:dict(path=n,bytes=1,sha256='0'*64)
        SELF='.github/scripts/authorize_native_vector.py';code={SELF:pin(SELF),'.github/scripts/native_vector_legacy.py':pin('.github/scripts/native_vector_legacy.py')}
        boot=SimpleNamespace(code_pins=lambda:code,entry_pin=pin('.github/scripts/native_vector_entry.py'),python_contract=lambda:{'UNIT':True})
        trust=SimpleNamespace(KEY='UNIT/key',KEY_SHA=hashlib.sha256(key).hexdigest(),SIGNER='UNIT',TOOLS={'UNIT':'tools'})
        actions=['EXECUTE_EXACT_NATIVE_VECTOR_OWNERS','ADMIT_COMPLETED_NATIVE_VECTOR_SERVICE_PINS'];excluded=['PROOF','SDK_MATRIX','NATIVE_RESULT_WITHOUT_COMPLETED_SERVICE','SOURCE69_ISSUANCE','MERGE','ACTIVATION']
        value=dict(schema='root-delegated-native-vector-pr831-policy/v1',profile=q.PR831_PROFILE,actions=actions,repository='betsudo/compact',workflow=pin('.github/workflows/build-compiler.yml'),events=['pull_request','schedule','workflow_dispatch'],caller=code[SELF],code={k:v for k,v in code.items()if k!=SELF},bootstrap=boot.entry_pin,python={'UNIT':True},key=dict(path=trust.KEY,bytes=len(key),sha256=trust.KEY_SHA,fingerprint='UNIT'),systemTools=trust.TOOLS,inputs={n:pin('UNIT/'+n)for n in ('actorPlan','actorPeer','software','runtime','cohortContext')},notQualifiedFor=excluded)
        value['inputs']['actorPlan']=pin('.github/vector-native-pr831-v1/actor-plan.json');value['inputs']['cohortContext']=pin('.github/vector-native-pr831-v1/cohort-context.json')
        env=dict(GITHUB_ACTIONS='true',GITHUB_REPOSITORY='betsudo/compact',GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REF='refs/heads/UNIT',GITHUB_WORKFLOW_REF='betsudo/compact/.github/workflows/build-compiler.yml@refs/heads/UNIT')
        with patch.dict(NAMESPACE,dict(_boot=boot,trust=trust,SELF=SELF,ACTIONS=actions,EXCLUDED=excluded,SCHEMA='root-delegated-native-vector-policy/v1')):
            NAMESPACE['policy_contract'](value,key,env,lambda pin:None,fixed_profile=q.PR831_PROFILE)
            for mutation in ('missing','extra','old','wrong-path','activation'):
                bad=copy.deepcopy(value)
                if mutation=='missing':bad['inputs'].pop('cohortContext')
                elif mutation=='extra':bad['inputs']['RootGO']=pin('UNIT/extra')
                elif mutation=='old':bad['profile']='d2'
                elif mutation=='wrong-path':bad['inputs']['cohortContext']['path']='UNIT/elsewhere'
                else:bad['notQualifiedFor'].remove('ACTIVATION')
                with self.subTest(mutation=mutation),self.assertRaises(ValueError):NAMESPACE['policy_contract'](bad,key,env,lambda pin:None,fixed_profile=q.PR831_PROFILE)
            with self.assertRaises(ValueError):NAMESPACE['policy_contract'](value,key,env,lambda pin:None)


if __name__=='__main__':unittest.main()
