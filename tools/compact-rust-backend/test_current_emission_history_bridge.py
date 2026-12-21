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

"""Genuine frozen reference/Code controls, not native-context qualification."""
from pathlib import Path
import hashlib
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
import source430_v2_evidence as v2

ROOT=Path(__file__).resolve().parents[2]
import current_emission_derived_gate as live
import current_emission_history_bridge as bridge

REG='tools/compact-rust-backend/fixture_registry.json'

def write(path,raw,mode=0o444):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():path.chmod(0o644)
 path.write_bytes(raw);path.chmod(mode)

class HistoryBridgeReferenceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temporary=tempfile.TemporaryDirectory();cls.base=Path(cls.temporary.name).resolve();cls.current=cls.base/'current';cls.current.mkdir()
  wanted=[p['path']for p in bridge.AUTHORITY_PINS]+['tools/compact-rust-backend/tests/current-emission-payload.tar.gz',live.legacy.COHORT,REG]
  cohort=json.loads((ROOT/live.legacy.COHORT).read_bytes())
  wanted += [r[key]for r in cohort for key in('original','current')]
  for name in wanted:write(cls.current/name,(ROOT/name).read_bytes())
  cls.history=cls.base/'reference';cls.code=cls.base/'frozen-code';cls.descriptor=bridge.build_projection(cls.current,cls.history,cls.code)
 @classmethod
 def tearDownClass(cls):cls.temporary.cleanup()
 def session(self):return bridge.Session(live,self.current,self.descriptor)
 def test_complete_genuine_11352_view_and_two_complete_authorities(self):
  s=self.session();self.assertEqual(len(s.view),11352);self.assertEqual(len(s.authority.bodies),14)
  self.assertEqual(s.old.legacy.ORIGINAL_FIELDS_SHA256,'507b073a484c357fcd64c528eff22f6c047a3f377915be14b3cc0d6a421d1b7e')
  self.assertEqual(live.legacy.ORIGINAL_FIELDS_SHA256,'58358d42081dcbd96bc52eda0c0c344a85cf3aa7564b149cdffb9e19102b5991')
  self.assertNotEqual(s.pins[('current',REG)]['sha256'],s.pins[('history',REG)]['sha256']);s.barrier()
 def test_default_live_reader_does_not_accept_historical_507_view(self):
  with self.assertRaisesRegex(ValueError,'original291 fields changed'):
   live.load_bindings(self.history,'tools/compact-rust-backend/tests/current-emission-native/ci-staging-admission.json','0'*64,str(self.current/'not-a-compiler'),reproduction_path='tools/compact-rust-backend/tests/current-emission-native/ci-reproduction.json',reproduction_sha256='0'*64)
 def test_current_and_historical_registry_cannot_cross_domains(self):
  for target,source in((self.current/REG,self.history/REG),(self.history/REG,self.current/REG)):
   before=target.read_bytes();write(target,source.read_bytes())
   try:
    with self.assertRaises(ValueError):self.session()
   finally:write(target,before)
 def test_domain_and_authority_cannot_be_interchanged(self):
  s=self.session();p=s.pins[('history',REG)]
  with self.assertRaises(ValueError):s.read('history',self.current,p)
  with self.assertRaises(ValueError):s.validate_registry(live,self.history,'history')
  with self.assertRaises(ValueError):s.validate_registry(s.old,self.current,'current')
 def test_current_root_identity_is_not_retagged_to_reference(self):
  with self.assertRaises(ValueError):bridge.Session(live,self.history,self.descriptor)
  changed=dict(self.descriptor,currentRootIdentity=self.descriptor['historyRootIdentity'])
  with self.assertRaises(ValueError):bridge.Session(live,self.current,changed)
 def test_one_byte_runtime_and_old_program_changes_refuse_final_barrier(self):
  for name in('runtime-rs/src/functional/ledger8/counters.rs','tests-rust-backend/field-return-wrappers-source/checked-programs/program-0.json'):
   s=self.session();path=self.history/name;before=path.read_bytes();write(path,before+b' ')
   try:
    with self.assertRaises(ValueError):s.barrier()
   finally:write(path,before)
 def test_current_source_change_refuses_final_barrier(self):
  s=self.session();name=json.loads((self.current/live.legacy.COHORT).read_bytes())[0]['current'];path=self.current/name;before=path.read_bytes();write(path,before+b'\n')
  try:
   with self.assertRaises(ValueError):s.barrier()
  finally:write(path,before)
 def test_alias_hardlink_missing_and_extra_members_refuse(self):
  path=self.history/'runtime-rs/src/functional/ledger8/counters.rs';before=path.read_bytes()
  path.unlink();path.symlink_to(self.current/REG)
  try:
   with self.assertRaises((ValueError,OSError)):self.session()
  finally:path.unlink();write(path,before)
  extra=self.history/'unexpected-reference-role';os.link(path,extra)
  try:
   with self.assertRaises(ValueError):self.session()
  finally:extra.unlink()
  path.unlink()
  try:
   with self.assertRaises((ValueError,OSError)):self.session()
  finally:write(path,before)
  write(extra,b'extra')
  try:
   with self.assertRaises(ValueError):self.session()
  finally:extra.unlink()
 def test_unchanged_bytes_replacement_still_fails_physical_barrier(self):
  s=self.session();name=next(n for n in s.view if ('history',n)not in s.pins);path=self.history/name;before=path.read_bytes();backup=self.base/'saved-reference-role';path.rename(backup);write(path,before)
  try:
   with self.assertRaises(ValueError):s.barrier()
  finally:path.unlink();backup.rename(path)
 def test_code_member_and_whole_code_archive_mutation_refuse(self):
  s=self.session();name='tools/compact-rust-backend/current_emission_gate.py';path=self.code/name;before=path.read_bytes();write(path,before+b'\n')
  try:
   with self.assertRaises(ValueError):s.barrier()
  finally:write(path,before)
  path=self.current/bridge.CODE;before=path.read_bytes();write(path,before[:-1]+bytes([before[-1]^1]))
  try:
   with self.assertRaises(ValueError):self.session()
  finally:write(path,before)
 def test_root_rebound_and_missing_explicit_bridge_version_refuse(self):
  s=self.session();old=self.base/'saved-reference';self.history.rename(old);self.history.mkdir()
  try:
   with self.assertRaises(ValueError):s.barrier()
  finally:self.history.rmdir();old.rename(self.history)
  for value in(dict(self.descriptor,schema='unknown'),{k:v for k,v in self.descriptor.items()if k!='authorityPins'}):
   with self.assertRaises(ValueError):bridge.Session(live,self.current,value)
 def test_map_wrapper_preserves_base_and_requires_explicit_d2_version(self):
  base={'schema':'d2-explicit-v2-input-map/v1'};wrapped=bridge.wrap_input_map(base,self.descriptor)
  self.assertEqual(wrapped['base'],base);self.assertEqual(wrapped['schema'],bridge.MAP_SCHEMA)
  with self.assertRaises(ValueError):bridge.wrap_input_map({'schema':'e08-explicit-v2-input-map/v1'},self.descriptor)

class RoleBoundaryControls(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  raw=(ROOT/'tools/compact-rust-backend/tests/source430-d2-pre-bridge-v1/expected-roles.json').read_bytes()
  if len(raw)!=7581 or hashlib.sha256(raw).hexdigest()!='eb067a09b92ae7db51abe23fda09b2e4cf0b95386e8fe5d1d3b463e3eefd6c51':
   raise ValueError('exact frozen original132 role fixture required')
  cls.base=json.loads(raw);cls.roles=json.loads((ROOT/'.github/d2-fixture/expected-roles.json').read_bytes())

 def boundary(self,roles,activation=None):
  archived=[dict(path='compiler/%03d'%i,bytes=1,sha256=v2.digest(b'x'),state=[0,0,0,0,stat.S_IFREG|0o644])for i in range(239)]
  compiler=[{k:r[k]for k in ('path','bytes','sha256')}for r in archived[:69]]
  buffer=io.BytesIO()
  with zipfile.ZipFile(buffer,'w')as z:
   for name in('inputs-before.json','inputs-after.json'):z.writestr('observations/'+name,json.dumps(archived))
   for row in archived:
    info=zipfile.ZipInfo('observations/source-inputs/'+row['path']);info.external_attr=(stat.S_IFREG|0o644)<<16;z.writestr(info,b'x')
  raw=buffer.getvalue();pin=dict(path='unit.zip',bytes=len(raw),sha256=v2.digest(raw))
  current=dict(schema='original7-current-source/v1',executionCommit='c'*40,trackedSourceClean=True,
   rows=[dict(path=n,bytes=1,sha256=v2.digest(b'x'),mode=0o644,role=r)for n,r in sorted(roles.items())])
  kw={}if activation is None else dict(history_bridge=activation)
  with mock.patch.multiple(v2,ARCHIVE239_SHA=pin['sha256'],ARCHIVE239_BYTES=pin['bytes'],SOURCE69=v2.digest(json.dumps(compiler,sort_keys=True,separators=(',',':')).encode())):
   return v2.source_boundary(pin,lambda p,reader:reader(io.BytesIO(raw)),compiler,current,'c'*40,roles,**kw)
 def test_default132_positive(self):self.assertEqual(len(self.boundary(self.base)[0]),132)
 def test_default133_refuses(self):
  with self.assertRaises(ValueError):self.boundary(dict(self.base,extra='verifier'))
 def test_unactivated137_refuses(self):
  with self.assertRaises(ValueError):self.boundary(self.roles)
 def test_explicit137_positive(self):self.assertEqual(len(self.boundary(self.roles,bridge.activation())[0]),137)
 def test_explicit138_refuses(self):
  with self.assertRaises(ValueError):self.boundary(dict(self.roles,extra='verifier'),bridge.activation())
 def test_wrong_activation_refuses(self):
  for value in ({},dict(bridge.activation(),schema='wrong')):
   with self.subTest(value=value),self.assertRaises(ValueError):self.boundary(self.roles,value)
 def test_wrong_baseline_refuses(self):
  value=dict(self.roles);name=next(n for n,r in self.base.items()if r=='consumer');value[name]='verifier'
  with self.assertRaises(ValueError):self.boundary(value,bridge.activation())
 def test_missing_extension_refuses(self):
  value=dict(self.roles);value.pop(next(iter(self.roles.keys()-self.base.keys())))
  with self.assertRaises(ValueError):self.boundary(value,bridge.activation())
 def test_extension_role_change_refuses(self):
  value=dict(self.roles);value[next(iter(self.roles.keys()-self.base.keys()))]='consumer'
  with self.assertRaises(ValueError):self.boundary(value,bridge.activation())
 def test_baseline_path_replacement_refuses(self):
  value=dict(self.roles);value['other-role']=value.pop(next(iter(self.base)))
  with self.assertRaises(ValueError):self.boundary(value,bridge.activation())
 def test_missing_baseline_refuses(self):
  value=dict(self.roles);value.pop(next(iter(self.base)))
  with self.assertRaises(ValueError):self.boundary(value,bridge.activation())

class PayloadAuthorityControls(unittest.TestCase):
 def test_default_payload_code_is_exact_and_private(self):
  import sys
  before_path=list(sys.path);before_modules=dict(sys.modules)
  owner=bridge.PayloadAuthority();self.assertEqual(len(owner.raw),15722)
  self.assertEqual(hashlib.sha256(owner.raw).hexdigest(),bridge.PAYLOAD_CODE['sha256'])
  self.assertEqual(sys.path,before_path)
  self.assertNotIn(owner.module,sys.modules.values())
  self.assertTrue(all(sys.modules.get(k)is v for k,v in before_modules.items()))
  with self.assertRaises(ValueError):owner.module.__dict__['__builtins__']['__import__']('current_emission_payload')
  owner.check(full=True)
 def test_payload_code_alias_mutation_and_rebound_refuse(self):
  with tempfile.TemporaryDirectory()as temporary:
   root=Path(temporary).resolve();path=root/bridge.PAYLOAD_CODE['path']
   write(path,(ROOT/bridge.PAYLOAD_CODE['path']).read_bytes());owner=bridge.PayloadAuthority(root)
   original=path.read_bytes();write(path,original+b'\n')
   with self.assertRaises(ValueError):owner.check(full=True)
   with self.assertRaises(ValueError):bridge.PayloadAuthority(root)
   write(path,original);owner=bridge.PayloadAuthority(root);backup=root/'saved-code';path.rename(backup);write(path,original)
   with self.assertRaises(ValueError):owner.check()
   path.unlink();path.symlink_to(backup)
   with self.assertRaises((ValueError,OSError)):bridge.PayloadAuthority(root)
 def test_tools_only_payload_dependency_resolution(self):
  import subprocess
  code="from pathlib import Path; import current_emission_history_bridge as b; assert len(b.expected_view(Path(%r)))==11352"%str(ROOT)
  env=dict(os.environ);env.pop('PYTHONPATH',None)
  result=subprocess.run([sys.executable,'-B','-c',code],cwd=ROOT/'tools/compact-rust-backend',env=env,capture_output=True,timeout=60)
  self.assertEqual(result.returncode,0,(result.stdout,result.stderr))

if __name__=='__main__':unittest.main()
