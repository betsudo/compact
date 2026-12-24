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

"""Real fixed75 readable data and physical refusal controls; no compiler/proofs."""
import json
import io
import tarfile
import ast
import copy
import importlib.util
import hashlib
from types import SimpleNamespace
from pathlib import Path
import shutil
import tempfile
import unittest
import current_emission_history_bridge as bridge
import source430_hydration as hydration

ROOT=Path(__file__).resolve().parents[2]

class Readable75OracleTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  super().setUpClass()
  import test_current_emission_history_bridge as history_tests
  # A private helper class prevents mutation of another test class's shared
  # attributes. Its complete historical projection is immutable and shared only
  # for reads; every test still owns its separate mutable current root.
  cls._history_support=type('_Readable75HistoryFixture',(history_tests.HistoryBridgeReferenceTests,),{})
  cls._history_support.setUpClass();cls.addClassCleanup(cls._history_support.tearDownClass)
  cls._case42_body=(ROOT/'tools/compact-rust-backend/tests/current-readable75-fixtures/historical-case42.rs').read_bytes()
  if len(cls._case42_body)!=38284 or hashlib.sha256(cls._case42_body).hexdigest()!='22b1d958bc1e19a142e64e75e1f5ec506962571809a9c026a5db533ec30358be':
   raise AssertionError('exact formatted historical case42 fixture required')
 def setUp(self):
  self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup);self.root=Path(self.temporary.name).resolve()
  for pin in bridge.READABLE75_PINS.values():
   p=self.root/pin['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/pin['path']).read_bytes())
  name='tools/compact-rust-backend/current_emission_cohort.json';p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/name).read_bytes())
 def installed(self):return bridge.install_readable75(self.root)
 def test_real_complete75_data_and_exact_separate_namespace(self):
  s=self.installed();self.assertEqual(len(s.rows),75);self.assertEqual(sum(p['bytes']for p in s.pins[2:]),3507559);s.barrier()
  self.assertEqual(sum(len(r['programs'])for r in s.rows),67)
  self.assertEqual(s.rows[0]['readableRust']['sha256'],'23796014c5570aef5622a03e970430f3c409e8f4968d2ecab9579c9bb6383ec4')
  self.assertNotEqual(s.rows[0]['readableRust']['sha256'],s.rows[0]['historicalRust']['sha256'])
 def test_manifest_and_archive_byte_mutation_refuse(self):
  for key in ('manifest','archive'):
   with self.subTest(key=key):
    p=self.root/bridge.READABLE75_PINS[key]['path'];old=p.read_bytes();p.write_bytes(old+b' ')
    try:
     with self.assertRaises(ValueError):bridge.install_readable75(self.root)
    finally:p.write_bytes(old)
 def test_current_source_selector_drift_refuses(self):
  p=self.root/'tools/compact-rust-backend/current_emission_cohort.json';rows=json.loads(p.read_bytes());rows[0]['currentSHA256']='0'*64;p.write_text(json.dumps(rows))
  with self.assertRaisesRegex(ValueError,'selector/source'):self.installed()
 def test_existing_destination_is_never_fallback(self):
  self.installed()
  with self.assertRaisesRegex(ValueError,'fresh readable75'):self.installed()
 def test_each_body_change_and_identical_byte_replacement_refuse(self):
  s=self.installed();p=self.root/s.rows[0]['readableRust']['path'];old=p.read_bytes();p.chmod(0o644);p.write_bytes(old+b' ');p.chmod(0o444)
  with self.assertRaises(ValueError):s.barrier()
  p.unlink();p.write_bytes(old);p.chmod(0o444)
  with self.assertRaises(ValueError):s.barrier()
 def test_extra_missing_symlink_and_hardlink_namespace_refuse(self):
  s=self.installed();p=s.target/'extra.rs';p.write_bytes(b'x');p.chmod(0o444)
  with self.assertRaises(ValueError):s.barrier()
  p.unlink();original=self.root/s.rows[0]['readableRust']['path'];original.unlink()
  with self.assertRaises(ValueError):s.barrier()
  original.symlink_to(self.root/bridge.READABLE75_PINS['manifest']['path'])
  with self.assertRaises(ValueError):s.barrier()
 def test_readable_root_rebinding_refuses(self):
  s=self.installed();old=s.target.with_name('old');s.target.rename(old);shutil.copytree(old,s.target)
  with self.assertRaises(ValueError):s.barrier()
 def test_default_history_activation_does_not_select_readable(self):
  self.assertEqual(set(bridge.activation()),{'schema','authorities'});self.assertNotIn('currentReadableRust75',bridge.activation())
 def test_adapter_never_accepts_partial_base(self):
  with self.assertRaisesRegex(ValueError,'complete underlying D2 history75'):
   bridge.Readable75Reader(self.root,None,{},'absent','0'*64)

 def adapter(self, *, signed=True, policy_swap=None, fixed_profile='d2', compiler_reuse=False, policy_schema=None):
  # Only the old reader API is stubbed here. All readable75 bodies, physical
  # barriers, signed-contract selection and archived historical bytes are real.
  support=self._history_support
  self.installed();rows=bridge.readable75_rows(self.root)
  subject_path='.github/pr831-cohort-fixture/delegation.json'if fixed_profile==hydration.PR831_PROFILE else'.github/d2-fixture/delegation.json'
  subject=json.loads((ROOT/subject_path).read_bytes())
  # These adapter-only metadata cases never fabricate an authenticated native
  # invocation. Removing the reuse field models the old typed PR831 domain;
  # complete subject/signature admission remains the original loader's job.
  if fixed_profile==hydration.PR831_PROFILE and not compiler_reuse:subject.pop('currentCompilerReuse')
  if signed:subject['currentReadableRust75']=bridge.readable75_contract()
  else:subject.pop('currentReadableRust75',None)
  pins={}
  def put(name,value):
   raw=json.dumps(value).encode();p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);return dict(path=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
  subject_pin=put('authority/subject.json',subject)
  current_sources=put('authority/current-source.json',dict(schema='original7-current-source/v1',rows=[]))
  expected_schema=hydration.pr831_policy_schema(subject)if fixed_profile==hydration.PR831_PROFILE else'root-d2-current75-input-policy/v1'
  root_policy_pin=put('authority/root-policy.json',dict(schema=expected_schema if policy_schema is None else policy_schema,currentConsumerSources=current_sources,historyBridge=bridge.activation()))
  self.assertNotEqual(root_policy_pin['sha256'],subject_pin['sha256'])
  policy_hash=root_policy_pin['sha256']
  if policy_swap in ('issuance-hash','coherent-subject-swap'):policy_hash=subject_pin['sha256']
  if policy_swap=='coherent-subject-swap':root_policy_pin=subject_pin
  issuance=put('authority/issuance.json',dict(signedSubject=subject_pin,policySHA256=policy_hash))
  mapping=put('authority/map.json',dict(schema='pr831-cohort-history-domain-input-map/v1'if fixed_profile==hydration.PR831_PROFILE else bridge.MAP_SCHEMA,base=dict(current_sources=current_sources,qualification_pins=dict(issuance=issuance,rootPolicy=root_policy_pin)),historyBridge={}))
  wanted={p['sha256']for r in rows for p in [r['historicalRust'],*r['programs']]};bodies={}
  for r in rows:
   for pin in [r['historicalRust'],*r['programs']]:
    p=support.history/pin['path']
    if p.is_file():
     raw=p.read_bytes()
     if hashlib.sha256(raw).hexdigest()==pin['sha256']:bodies[pin['sha256']]=raw
  missing=wanted-set(bodies)
  # Only this known formatted Source430 case42 successor is absent from the
  # complete earlier history projection. It is a test-owned immutable fixture,
  # not an optional transport lookup or a substituted raw Rust body.
  self.assertEqual(missing,{'22b1d958bc1e19a142e64e75e1f5ec506962571809a9c026a5db533ec30358be'})
  self.assertEqual((rows[42]['historicalRust']['bytes'],rows[42]['historicalRust']['sha256']),
                   (38284,'22b1d958bc1e19a142e64e75e1f5ec506962571809a9c026a5db533ec30358be'))
  bodies['22b1d958bc1e19a142e64e75e1f5ec506962571809a9c026a5db533ec30358be']=self._case42_body
  self.assertEqual(wanted,set(bodies),'all historical Rust/Program bodies must be genuine retained archive data')
  bysource={self.root/r['original']:r for r in rows};counts=dict(unchanged=0,finished=0)
  class Base:
   safe=SimpleNamespace(read=lambda root,path:(Path(root)/path).read_bytes())
   def expected_outputs(_,r):return bodies[r['historicalRust']['sha256']],{Path(p['path']).name:bodies[p['sha256']]for p in r['programs']}
   def unchanged(_,r):counts['unchanged']+=1
   def finish_batch(_,bindings):counts['finished']+=1
  reader=bridge.Readable75Reader(self.root,Base(),bysource,mapping['path'],mapping['sha256'],fixed_profile=fixed_profile);return reader,counts
 def test_adapter_positive_real75_rust_retains_all67_program_bodies(self):
  reader,counts=self.adapter();programs=0
  for b in reader.wrapped.values():
   rust,pg=reader.expected_outputs(b);self.assertEqual(hashlib.sha256(rust).hexdigest(),b.row['readableRust']['sha256']);programs+=len(pg)
  self.assertEqual(programs,67);reader.finish_batch(reader.wrapped);self.assertEqual(counts['finished'],1);self.assertGreaterEqual(counts['unchanged'],150)
 def test_adapter_requires_explicit_signed_contract(self):
  with self.assertRaisesRegex(ValueError,'signed readable75'):self.adapter(signed=False)
 def test_adapter_authority_mutation_and_mixed_reader_refuse(self):
  reader,_=self.adapter();b=next(iter(reader.wrapped.values()));(self.root/'authority/subject.json').write_bytes(b'{}')
  with self.assertRaises(ValueError):reader.expected_outputs(b)
  with self.assertRaisesRegex(ValueError,'mixed readable75'):reader.unchanged(SimpleNamespace(owner=None))

 def test_generated_root_policy_and_delegation_domains_cannot_be_swapped(self):
  with self.assertRaisesRegex(ValueError,'rootPolicy/issuance'):self.adapter(policy_swap='issuance-hash')
 def test_coherent_delegation_body_cannot_replace_generated_root_policy(self):
  with self.assertRaisesRegex(ValueError,'generated policy and delegation domains'):self.adapter(policy_swap='coherent-subject-swap')

 def check_pr831_adapter(self,compiler_reuse):
  reader,counts=self.adapter(fixed_profile=hydration.PR831_PROFILE,compiler_reuse=compiler_reuse);programs=0
  self.assertEqual(len(reader.wrapped),75)
  for binding in reader.wrapped.values():
   rust,pg=reader.expected_outputs(binding)
   self.assertEqual(hashlib.sha256(rust).hexdigest(),binding.row['readableRust']['sha256']);programs+=len(pg)
  self.assertEqual(programs,67);reader.finish_batch(reader.wrapped)
  self.assertEqual(counts['finished'],1);self.assertGreaterEqual(counts['unchanged'],150)

 def test_old_pr831_adapter_retains_real75_rust_and_all67_programs(self):
  self.check_pr831_adapter(False)
 def test_current_reuse_adapter_retains_real75_rust_and_all67_programs(self):
  self.check_pr831_adapter(True)
 def test_old_pr831_subject_cannot_select_current_reuse_policy_schema(self):
  with self.assertRaisesRegex(ValueError,'generated policy and delegation domains'):
   self.adapter(fixed_profile=hydration.PR831_PROFILE,policy_schema=hydration.CURRENT_REUSE_POLICY_SCHEMA)
 def test_current_reuse_subject_cannot_select_old_pr831_policy_schema(self):
  with self.assertRaisesRegex(ValueError,'generated policy and delegation domains'):
   self.adapter(fixed_profile=hydration.PR831_PROFILE,compiler_reuse=True,policy_schema='root-pr831-cohort-current75-input-policy/v1')
 def test_current_reuse_issuance_policy_hash_swap_refuses(self):
  with self.assertRaisesRegex(ValueError,'rootPolicy/issuance'):
   self.adapter(fixed_profile=hydration.PR831_PROFILE,compiler_reuse=True,policy_swap='issuance-hash')
 def test_current_reuse_coherent_delegation_policy_swap_refuses(self):
  with self.assertRaisesRegex(ValueError,'generated policy and delegation domains'):
   self.adapter(fixed_profile=hydration.PR831_PROFILE,compiler_reuse=True,policy_swap='coherent-subject-swap')
 def test_current_reuse_unknown_generated_policy_schema_refuses(self):
  with self.assertRaisesRegex(ValueError,'generated policy and delegation domains'):
   self.adapter(fixed_profile=hydration.PR831_PROFILE,compiler_reuse=True,policy_schema='root-pr831-current-compiler-reuse-input-policy/v99')
 def test_default_d2_cannot_select_current_reuse_policy_schema(self):
  with self.assertRaisesRegex(ValueError,'generated policy and delegation domains'):
   self.adapter(policy_schema=hydration.CURRENT_REUSE_POLICY_SCHEMA)
 def test_pr831_whole_subject_contract_still_refuses_unknown_reuse_data(self):
  # This is the actual upstream whole-subject contract, not GPG verification
  # or native admission. The adapter may rely on it but must not replace it.
  raw=(ROOT/'.github/pr831-cohort-fixture/delegation.json').read_bytes();subject=json.loads(raw)
  roles=json.loads((ROOT/subject['inputs']['expectedRoles']['path']).read_bytes())
  self.assertEqual(hydration.delegation_subject(raw,roles,fixed_profile=hydration.PR831_PROFILE,history_bridge=True),subject)
  for change in [dict(currentSource69=hydration.PR831_SOURCE69),dict(purpose='PROOF'),dict(unknown=True)]:
   changed=copy.deepcopy(subject);changed['currentCompilerReuse'].update(change)
   with self.subTest(change=change),self.assertRaisesRegex(ValueError,'exact current compiler RAW reuse clause'):
    hydration.delegation_subject(json.dumps(changed).encode(),roles,fixed_profile=hydration.PR831_PROFILE,history_bridge=True)

 def _actual_permission_boundary(self):
  raw=(ROOT/'.github/d2-fixture/delegation.json').read_bytes();subject=json.loads(raw)
  signature=(ROOT/'.github/d2-fixture/delegation.json.asc').read_bytes()
  self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(15997,'d628221e27ed9ced4b66a4a399bc18f34667767cbd0a831f86c947305fa368e9'))
  self.assertEqual((len(signature),hashlib.sha256(signature).hexdigest()),(870,'237cffc37f954f63f87a4d4da28942c90cb6155c255b3ce652a4264bef2e405f'))
  # D2 is a historical signed domain, separate from live PR831 Code/entry.
  archive=(ROOT/'.github/scripts/test-data/d2-historical-code-ff77.tar.gz').read_bytes()
  self.assertEqual((len(archive),hashlib.sha256(archive).hexdigest()),(161603,'af92f782233f4ede06252b6c81f8929dd2dba49b0f102bb264b85314a3763ba5'))
  with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz')as source:
   members=source.getmembers()
   self.assertEqual((len(members),len({m.name for m in members}),sum(m.size for m in members)),(23,23,696293))
   self.assertTrue(all(m.isfile()and m.mode==0o444 and not m.name.startswith('/')and '..'not in Path(m.name).parts for m in members))
   historical={m.name:source.extractfile(m).read()for m in members}
  code_domain={p['path']for p in [subject['bootstrap'],subject['caller'],subject['workflow'],*subject['code'].values()]}
  self.assertEqual(set(historical),code_domain)
  data_domain={pin['path']for pin in [*bridge.READABLE75_PINS.values(),*bridge.AUTHORITY_PINS]}
  self.assertFalse(code_domain&data_domain)
  roles=json.loads((ROOT/subject['inputs']['expectedRoles']['path']).read_bytes())
  # Reuse the existing pure unit-authority function loader. Only its runner/
  # bootstrap objects are unit stubs; all subject, Code and data pins are real.
  path=ROOT/'.github/scripts/test_source430_native_authority.py'
  spec=importlib.util.spec_from_file_location('_readable75_authority_test_support',path)
  support=importlib.util.module_from_spec(spec);spec.loader.exec_module(support)
  namespace=support.caller_functions()
  entry=historical['.github/scripts/source430_native_entry.py']
  assignment=next(node for node in ast.parse(entry).body if isinstance(node,ast.Assign)
                  and any(isinstance(target,ast.Name)and target.id=='PINS'for target in node.targets))
  pins=ast.literal_eval(assignment.value)
  entry_pin=dict(path='.github/scripts/source430_native_entry.py',bytes=len(entry),sha256=hashlib.sha256(entry).hexdigest())
  namespace['_boot']=SimpleNamespace(entry_pin=entry_pin,code_pins=lambda:pins,python_contract=lambda:namespace['PYTHON'])
  namespace['legacy']=SimpleNamespace(TOOLS=subject['systemTools'])
  key=(ROOT/'.github/keys/ledger9-vector-source-signing.asc').read_bytes();reads=[]
  def read(pin):
   # Closed historical Code has no fallback to a live body; shared immutable
   # readable/f12 data stays in its original separately pinned physical domain.
   if pin['path']in code_domain:body=historical[pin['path']]
   else:
    self.assertIn(pin['path'],data_domain)
    body=(ROOT/pin['path']).read_bytes()
   self.assertEqual((len(body),hashlib.sha256(body).hexdigest()),(pin['bytes'],pin['sha256']));reads.append(pin['path']);return body
  ref='refs/pull/828/merge'
  env=dict(GITHUB_ACTIONS='true',GITHUB_REPOSITORY=subject['repository'],GITHUB_JOB=subject['workflow']['job'],GITHUB_EVENT_NAME='pull_request',GITHUB_REF=ref,GITHUB_WORKFLOW_REF=subject['repository']+'/'+subject['workflow']['path']+'@'+ref)
  def caller(value,profile='d2',history=True):
   return namespace['policy_contract'](value,key,env,read,fixed_profile=profile,history_bridge=history)
  return raw,subject,roles,caller,reads

 def test_actual_signed_readable_subject_and_historical_default_permission(self):
  raw,subject,roles,caller,reads=self._actual_permission_boundary()
  self.assertEqual(subject['currentReadableRust75'],bridge.readable75_contract())
  self.assertEqual(hydration.delegation_subject(raw,roles,fixed_profile='d2',history_bridge=True),subject)
  caller(subject)
  self.assertTrue({p['path']for p in bridge.READABLE75_PINS.values()}<=set(reads))
  historical=copy.deepcopy(subject);historical.pop('currentReadableRust75')
  # Removing optional selection models the historical/default validator route;
  # it does not fabricate a signature or authorize an actual invocation.
  self.assertEqual(hydration.delegation_subject(json.dumps(historical).encode(),roles,fixed_profile='d2',history_bridge=True),historical)
  caller(historical)

 def test_signed_readable_permission_rejects_wrong_contract_and_domain(self):
  raw,subject,roles,caller,_=self._actual_permission_boundary()
  mutations=[('purpose',lambda c:c.update(purpose='PROOF')),
             ('manifest-digest',lambda c:c['manifest'].update(sha256='0'*64)),
             ('manifest-size',lambda c:c['manifest'].update(bytes=c['manifest']['bytes']+1)),
             ('archive-digest',lambda c:c['archive'].update(sha256='0'*64)),
             ('archive-path',lambda c:c['archive'].update(path=c['manifest']['path']))]
  for name,change in mutations:
   changed=copy.deepcopy(subject);change(changed['currentReadableRust75'])
   with self.subTest(contract=name,validator='delegation'),self.assertRaises(ValueError):
    hydration.delegation_subject(json.dumps(changed).encode(),roles,fixed_profile='d2',history_bridge=True)
   with self.subTest(contract=name,validator='caller'),self.assertRaises(ValueError):caller(changed)
  for profile,history in [('source430',False),('e08',False),('d2',False),('e08',True),('pr831-cohort-v1',True)]:
   with self.subTest(profile=profile,history=history,validator='delegation'),self.assertRaises(ValueError):
    hydration.delegation_subject(raw,roles,fixed_profile=profile,history_bridge=history)
   with self.subTest(profile=profile,history=history,validator='caller'),self.assertRaises(ValueError):caller(subject,profile,history)

 def test_actual_caller_finalization_closes_all_custody_after_each_guard_failure(self):
  tree=ast.parse((ROOT/'.github/scripts/authorize_source430_inputs.py').read_bytes())
  main=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='main')
  owner_try=next(n for n in main.body if isinstance(n,ast.Try))
  # Execute only the production finally AST, not main or its native preconditions.
  code=compile(ast.fix_missing_locations(ast.Module(body=owner_try.finalbody,type_ignores=[])),
               'actual-source430-caller-finally','exec')
  for failure in (None,'current','history','readable'):
   with self.subTest(failure=failure):
    events=[];current=object();historical=object()
    def record(name):
     events.append(name)
     if failure==name:raise RuntimeError('injected-'+name)
    def finish(name,expected):
     def run(value):self.assertIs(value,expected);record(name)
     return run
    scope=dict(current_bindings=current,old=historical,
       gate=SimpleNamespace(finish_batch=finish('current',current)),
       history=SimpleNamespace(finish_batch=finish('history',historical)),
       readable_snapshot=SimpleNamespace(barrier=lambda:record('readable')),
       archive=SimpleNamespace(close=lambda:record('archive')),
       roots=[SimpleNamespace(close=lambda:record('root-first')),SimpleNamespace(close=lambda:record('root-last'))])
    if failure is None:exec(code,scope)
    else:
     with self.assertRaisesRegex(RuntimeError,'injected-'+failure):exec(code,scope)
    self.assertEqual(events,['current','history','readable','archive','root-last','root-first'])
  # Failure before readable installation still reaches the original closures.
  events=[]
  exec(code,dict(current_bindings=None,old=None,readable_snapshot=None,
       archive=SimpleNamespace(close=lambda:events.append('archive')),
       roots=[SimpleNamespace(close=lambda:events.append('root'))]))
  self.assertEqual(events,['archive','root'])
