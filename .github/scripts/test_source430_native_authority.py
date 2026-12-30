#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Finite authority controls; no native context, compiler or signed claim created."""
import ast
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from test_fixture_lane_activation import historical_pr831_static_transport

HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('SOURCE430_CONTROL_ROOT',str(HERE.parents[1])))
sys.path.insert(0,str(ROOT/'tools/compact-rust-backend'))
import source430_hydration as hydration
CALLER=HERE/'authorize_source430_inputs.py'
ENTRY=HERE/'source430_native_entry.py'
LEGACY=ROOT/'.github/scripts/authorize_current_emission_corpus.py'

def selected(path,names):
    tree=ast.parse(path.read_bytes());nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name in names]
    result={'__builtins__':__builtins__};exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),result);return result

def assignments(path):
    result={}
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node,ast.Assign)and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            try:result[node.targets[0].id]=ast.literal_eval(node.value)
            except (ValueError,TypeError):
                if isinstance(node.value,ast.Call)and isinstance(node.value.func,ast.Name)and node.value.func.id=='dict'and not node.value.args:
                    result[node.targets[0].id]={k.arg:ast.literal_eval(k.value)for k in node.value.keywords}
    return result

def caller_functions():
    d=selected(CALLER,{'need','sha','data','obj','pin','write','policy_contract','source_manifest','main'})
    d.update(assignments(CALLER));d.update(hashlib=hashlib,json=json,os=os,Path=Path,re=__import__('re'),stat=__import__('stat'),hydration=hydration)
    d.update(KEY='.github/keys/ledger9-vector-source-signing.asc',KEY_SHA='b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62',SIGNER='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844')
    def relative(name):
        d['need'](type(name)is str and name and not name.startswith('/')and '\\'not in name and all(p not in ('','.','..')for p in name.split('/')),'relative role')
        return name
    d['v2']=SimpleNamespace(relative=relative,MAX_CURRENT_ROLES=132,
                            fixed_current_role_limit=hydration.v2.fixed_current_role_limit);return d

class Authority(unittest.TestCase):
    def test_current_host_placement_is_in_both_closed_code_domains(self):
        helper='tools/compact-rust-backend/host_placement.py'
        audit='tools/compact-rust-backend/fixture_output_audit.py'
        transport='.github/scripts/source430_static_transport.py'
        historical_transport=historical_pr831_static_transport()
        for name,count in (('source430_native_entry.py',21),('native_vector_entry.py',27)):
            pins=assignments(ENTRY.with_name(name))['PINS']
            self.assertEqual(len(pins),count)
            self.assertIn(helper,pins)
            self.assertNotIn(audit,pins,'the fixture checker is a current verifier, not closed entry code')
            for path,pin in pins.items():
                raw=historical_transport if name=='source430_native_entry.py' and path==transport else(ROOT/path).read_bytes()
                self.assertEqual(pin,dict(path=path,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
                if name=='source430_native_entry.py' and path==transport:
                    live=(ROOT/path).read_bytes()
                    self.assertNotEqual((len(live),hashlib.sha256(live).hexdigest()),
                                        (pin['bytes'],pin['sha256']))

    def setUp(self):
        self.d=caller_functions();self.constants=assignments(ENTRY)
        pin=dict(path='.github/scripts/authorize_source430_inputs.py',bytes=1,sha256='a'*64)
        self.pins={pin['path']:pin,'dependency.py':dict(path='dependency.py',bytes=1,sha256='b'*64)}
        self.entry=dict(path='.github/scripts/source430_native_entry.py',bytes=1,sha256='c'*64)
        self.d['_boot']=SimpleNamespace(entry_pin=self.entry,code_pins=lambda:self.pins,python_contract=lambda:self.d['PYTHON'])
        self.d['legacy']=SimpleNamespace(TOOLS={n:'/usr/bin/'+n for n in ('git','gpg','gpgv')})
        self.key=(ROOT/self.d['KEY']).read_bytes()
        base=json.loads((ROOT/'.github/current75-corpus/delegation.json').read_bytes())
        self.p=copy.deepcopy(base);self.p.update(schema=self.d['SCHEMA'],source69SHA256=self.d['SOURCE69'],caller=pin,bootstrap=self.entry,
            code={'dependency.py':self.pins['dependency.py']},qualifiedFor=['CURRENT75_BYTE_EQUALITY_INPUTS'],notQualifiedFor=self.d['EXCLUDED'])
        self.p['inputs']={k:dict(path=k+'.json',bytes=1,sha256='d'*64)for k in self.d['INPUTS']}
        self.p['inputs'].update(staticArchive=self.d['ARCHIVE'],staticIndex=self.d['INDEX'])
        self.env=dict(GITHUB_ACTIONS='true',GITHUB_REPOSITORY='betsudo/compact',GITHUB_JOB='fixture-freshness',GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REF='refs/heads/example',
            GITHUB_WORKFLOW_REF='betsudo/compact/.github/workflows/build-compiler.yml@refs/heads/example')
    def check(self,p=None,env=None):return self.d['policy_contract'](self.p if p is None else p,self.key,self.env if env is None else env,lambda p:b'x')
    def test_exact_finite_subject_and_old_delegation_refusal(self):
        self.check();old=json.loads((ROOT/'.github/current75-corpus/delegation.json').read_bytes())
        with self.assertRaises(ValueError):self.check(old)
        for field,value in [('schema','arbitrary'),('source69SHA256','0'*64),('purpose','PROOF'),('authorizedActions',['SIGN']),('qualifiedFor',['PROOF']),('notQualifiedFor',[]),('python',{}),('bootstrap',{}),('caller',{}),('code',{}),('systemTools',{}),('key',{})]:
            with self.subTest(field=field):
                p=copy.deepcopy(self.p);p[field]=value
                with self.assertRaises(ValueError):self.check(p)
    def test_current_reuse_subject_requires_exact_four_physical_premises_and146_roles(self):
        import current_emission_history_bridge as bridge
        import test_source430_hydration as unit
        policy=copy.deepcopy(self.p);control=unit.Pr831FixedFixtureControls();policy.update(schema=hydration.PR831_SUBJECT_SCHEMA,
            historicalSignedSubject=hydration.E08_HISTORICAL_SUBJECT,predecessor=hydration.PR831_PREDECESSOR,
            semanticBridge=control.actual_bridge(),historyBridge=bridge.activation(),currentReadableRust75=bridge.readable75_contract(),
            currentCompilerReuse=dict(schema='compact-pr831-compiler-reuse/v1',purpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',previousSource69=hydration.PR831_SOURCE69,currentSource69=hydration.CURRENT_SOURCE69,**copy.deepcopy(hydration.CURRENT_REUSE_PINS)))
        roles=dict(unit.historical_pr831_roles(),**hydration.v2.CURRENT_REUSE_ROLE_ADDITIONS);reads=[]
        def reader(pin):
            reads.append(pin['path'])
            if pin['path']==policy['inputs']['expectedRoles']['path']:return json.dumps(roles).encode()
            return b'x' # Unit framing; outer Root caller owns physical reads/signature verification.
        self.d['policy_contract'](policy,self.key,self.env,reader,fixed_profile=hydration.PR831_PROFILE,history_bridge=True)
        self.assertTrue({p['path']for p in hydration.compiler_reuse_pins()}<=set(reads))
        bad=copy.deepcopy(policy);bad['currentCompilerReuse']['purpose']='PROOF'
        with self.assertRaises(ValueError):self.d['policy_contract'](bad,self.key,self.env,reader,fixed_profile=hydration.PR831_PROFILE,history_bridge=True)
        missing=roles.pop(next(iter(hydration.v2.CURRENT_REUSE_ROLE_ADDITIONS)))
        with self.assertRaises(ValueError):self.d['policy_contract'](policy,self.key,self.env,reader,fixed_profile=hydration.PR831_PROFILE,history_bridge=True)

    def test_actual_runner_and_fixed_transport_refusals(self):
        for field in ('GITHUB_ACTIONS','GITHUB_REPOSITORY','GITHUB_JOB','GITHUB_EVENT_NAME','GITHUB_WORKFLOW_REF'):
            with self.subTest(field=field):
                env=dict(self.env);env[field]='wrong'
                with self.assertRaises(ValueError):self.check(env=env)
        for role in self.d['INPUTS']:
            p=copy.deepcopy(self.p);p['inputs'].pop(role)
            with self.assertRaises(ValueError):self.check(p)
        for role in ('staticArchive','staticIndex'):
            p=copy.deepcopy(self.p);p['inputs'][role]['sha256']='f'*64
            with self.assertRaises(ValueError):self.check(p)
    def test_two_fixed_audiences_without_arbitrary_job_authority(self):
        p=copy.deepcopy(self.p);p['workflow'].update(path='.github/workflows/rust-backend-checks.yml',job='native-current75-observation-consumer');p['events']=['workflow_dispatch']
        env=dict(self.env,GITHUB_JOB=p['workflow']['job'],GITHUB_WORKFLOW_REF='betsudo/compact/'+p['workflow']['path']+'@refs/heads/example')
        self.check(p,env)
        for events in (['pull_request'],['schedule'],['pull_request','schedule','workflow_dispatch']):
            bad=copy.deepcopy(p);bad['events']=events
            with self.assertRaises(ValueError):self.check(bad,env)
        for path,job in (('.github/workflows/other.yml',p['workflow']['job']),(p['workflow']['path'],'arbitrary')):
            bad=copy.deepcopy(p);bad['workflow'].update(path=path,job=job)
            with self.assertRaises(ValueError):self.check(bad,env)
    def test_whole_pins_duplicate_json_and_manifest_invariants(self):
        with self.assertRaises(ValueError):self.d['obj'](b'{"a":1,"a":2}')
        for p in ({'path':'../escape','bytes':1,'sha256':'a'*64},{'path':'ok','bytes':True,'sha256':'a'*64},{'path':'ok','bytes':1,'sha256':None}):
            with self.assertRaises(ValueError):self.d['pin'](p)
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);names=set(self.pins)|{self.entry['path'],self.d['KEY'],'sidecar.json','.github/workflows/build-compiler.yml'}
            for name in names:(root/name).parent.mkdir(parents=True,exist_ok=True);(root/name).write_bytes(b'x');(root/name).chmod(0o644)
            roles={n:('consumer'if n=='dependency.py'else'verifier')for n in names};self.d['gate']=SimpleNamespace(SIDECAR='sidecar.json')
            git=lambda *a:b'x'if a[0]=='show'else b'100644 blob x\tfile\n'
            result=self.d['source_manifest'](SimpleNamespace(path=root),roles,'a'*40,git,lambda n:(root/n).read_bytes())
            self.assertEqual(len(result['rows']),len(names))
            for n in names:
                reduced=dict(roles);reduced.pop(n)
                with self.assertRaises(ValueError):self.d['source_manifest'](SimpleNamespace(path=root),reduced,'a'*40,git,lambda n:b'x')
            with self.assertRaises(ValueError):self.d['source_manifest'](SimpleNamespace(path=root),roles,'a'*40,lambda *a:b'drift',lambda n:b'x')
    def test_entry_unarmed_and_direct_invocation_fail_before_local_imports(self):
        d=selected(ENTRY,{'require','validate_pins'});pins=self.constants['PINS']
        if any(p['bytes']is None for p in pins.values()):
            with self.assertRaises(ValueError):d['validate_pins'](pins)
        completed={k:dict(p,bytes=1,sha256='a'*64)for k,p in pins.items()};d['validate_pins'](completed)
        for field,value in [('bytes',None),('bytes',True),('sha256',None),('sha256','g'*64)]:
            bad=copy.deepcopy(completed);next(iter(bad.values()))[field]=value
            with self.assertRaises(ValueError):d['validate_pins'](bad)
        r=subprocess.run([sys.executable,'-B',str(ENTRY),'hydrate'],capture_output=True,timeout=10)
        self.assertNotEqual(r.returncode,0);self.assertIn(b'python -I -S -B',r.stderr)
        r=subprocess.run([sys.executable,'-I','-S','-B','-O',str(ENTRY),'hydrate'],capture_output=True,timeout=10)
        self.assertNotEqual(r.returncode,0);self.assertIn(b'python -I -S -B',r.stderr)
        r=subprocess.run([sys.executable,'-B',str(CALLER)],capture_output=True,timeout=10)
        self.assertNotEqual(r.returncode,0);self.assertIn(b'use source430_native_entry',r.stderr)
    def test_signature_is_actual_fixed_key_not_a_caller_digest(self):
        spec=importlib.util.spec_from_file_location('unit_payload',ROOT/'.github/scripts/current_emission_payload.py');payload=importlib.util.module_from_spec(spec);spec.loader.exec_module(payload)
        self.d['payload']=payload
        verify=selected(LEGACY,{'verify_policy','require','sha'})
        verify.update(hashlib=hashlib,subprocess=subprocess,TOOLS={n:shutil.which(n)for n in ('gpg','gpgv')},SIGNER=self.d['SIGNER'],KEY_SHA=self.d['KEY_SHA'])
        self.assertTrue(all(verify['TOOLS'].values()),'real GPG and GPGV required for this control')
        raw=(ROOT/'.github/current75-corpus/delegation.json').read_bytes();sig=(ROOT/'.github/current75-corpus/delegation.json.asc').read_bytes()
        with tempfile.TemporaryDirectory()as d:
            home=payload.Root(Path(d).resolve(strict=True))
            try:
                result=verify['verify_policy'](SimpleNamespace(write=self.d['write']),home,self.key,raw,sig)
                self.assertEqual(result['fingerprint'],self.d['SIGNER']);self.assertEqual(result['policySHA256'],hashlib.sha256(raw).hexdigest())
            finally:home.close()
        with tempfile.TemporaryDirectory()as d:
            home=payload.Root(Path(d).resolve(strict=True))
            try:
                with self.assertRaises(ValueError):verify['verify_policy'](SimpleNamespace(write=self.d['write']),home,self.key,raw+b' ',sig)
            finally:home.close()
    def test_signature_and_history_precede_all_effects(self):
        tree=ast.parse(CALLER.read_bytes());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='main')
        calls={}
        for n in ast.walk(main):
            if isinstance(n,ast.Call):calls.setdefault(ast.unparse(n.func),[]).append(n.lineno)
        self.assertLess(calls['legacy.verify_policy'][0],calls['policy_contract'][0])
        self.assertLess(calls['policy_contract'][0],calls['history.load_bindings'][0])
        self.assertLess(calls['history.load_bindings'][0],calls['transport.install_stream'][0])
        self.assertLess(calls['transport.install_stream'][0],calls['hydration.render_hydration'][0])
        self.assertEqual(assignments(ENTRY)['SELF'],'.github/scripts/source430_native_entry.py')
        self.assertNotIn('.github/scripts/current_emission_corpus_transport.py',self.constants['PINS'])
    def test_held_output_is_exclusive_and_full_body_verified(self):
        spec=importlib.util.spec_from_file_location('unit_payload',ROOT/'.github/scripts/current_emission_payload.py');payload=importlib.util.module_from_spec(spec);spec.loader.exec_module(payload);self.d['payload']=payload
        with tempfile.TemporaryDirectory()as d:
            root=payload.Root(Path(d).resolve(strict=True))
            try:
                p=self.d['write'](root,'authority/input.json',b'{}',{'authority/input.json'})
                self.assertEqual(p['sha256'],hashlib.sha256(b'{}').hexdigest());self.assertEqual((Path(d)/p['path']).stat().st_mode&0o777,0o444)
                with self.assertRaises(FileExistsError):self.d['write'](root,p['path'],b'bad',{p['path']})
                with self.assertRaises(ValueError):self.d['write'](root,'other',b'bad',{p['path']})
            finally:root.close()

if __name__=='__main__':unittest.main()
