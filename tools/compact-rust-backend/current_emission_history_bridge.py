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

"""Explicit D2 history-domain v1. Reference bytes never become current Source.

No global mutation, constant replacement, ambient project import, fallback or
native-platform emulation. The original reader remains the default API.
"""
from pathlib import Path
import builtins
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import types

SCHEMA='d2-history-domains/v1'
MAP_SCHEMA='d2-history-domain-input-map/v1'
CODE='.github/scripts/test-data/current75-historical-code-f12.tar.gz'
CODE_BYTES=66501
CODE_SHA='ce48d6265fb4dfbd46d3aec368f1e8fe3addaa0bfdb79b64297bdac28d3a675f'
DATA='tools/compact-rust-backend/tests/current-emission-history-v1/source-data.tar.gz'
DATA_BYTES=1785736
DATA_SHA='42ee38393a49d9b6dad3b9e20250b1530b5270c7a5d0588f2f6dca083c3640c8'
MANIFEST='tools/compact-rust-backend/tests/current-emission-history-v1/source-data.json'
MANIFEST_BYTES=513314
MANIFEST_SHA='f53db3c59e87287b3a537246e59550981934e2ffdd2865efff72f34875f3c8dd'
CODE_MEMBERS={'.github/current75-corpus/delegation.json','.github/current75-corpus/delegation.json.asc',
 '.github/scripts/authorize_current_emission_corpus.py','.github/scripts/current75_native_entry.py',
 '.github/scripts/current_emission_corpus_transport.py','.github/scripts/current_emission_payload.py',
 '.github/scripts/stage_current_emission_ci.py','tools/compact-rust-backend/current_artifact_gate.py',
 'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py','tools/compact-rust-backend/current_emission_derived_gate.py',
 'tools/compact-rust-backend/current_emission_gate.py','tools/compact-rust-backend/fixture_inventory.py',
 'tools/compact-rust-backend/normal_unit_identity.py','tools/compact-rust-backend/source_consumer_gate.py'}
AUTHORITY_PINS=[dict(path=CODE,bytes=CODE_BYTES,sha256=CODE_SHA),dict(path=DATA,bytes=DATA_BYTES,sha256=DATA_SHA),dict(path=MANIFEST,bytes=MANIFEST_BYTES,sha256=MANIFEST_SHA)]

def need(ok,message):
 if not ok:raise ValueError(message)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def unique(pairs):
 result={}
 for key,value in pairs:need(key not in result,'duplicate history metadata key');result[key]=value
 return result
def obj(raw):return json.loads(raw,object_pairs_hook=unique)
def relative(name):
 need(type(name)is str and name and not Path(name).is_absolute()and'..'not in Path(name).parts and str(Path(name))==name,'canonical history role required');return name

def chain(path):
 path=Path(path);need(path.is_absolute()and path==Path(os.path.normpath(str(path))),'canonical history domain Root')
 opened=[];parent=None;result=[]
 try:
  for part in('/',*path.parts[1:]):
   fd=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,**({}if parent is None else{'dir_fd':parent}));s=os.fstat(fd);need(stat.S_ISDIR(s.st_mode),'ordinary history Root ancestor');opened.append(fd);parent=fd;result.append((s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode))
  return result
 finally:
  for fd in reversed(opened):os.close(fd)
def identity(path):return chain(path)[-1][:3]+(chain(path)[-1][4],)
def pin_bytes(root,pin):
 # Original ordinary-reader laws remain authoritative; no path aliases allowed.
 import current_artifact_gate as safe
 return safe.pin(Path(root),{k:pin[k]for k in('path','bytes','sha256')})
def state(root,pin):
 import current_artifact_gate as safe
 s=safe.ordinary(Path(root),pin['path']).lstat()
 return [s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def roster(root):
 result={}
 for p in sorted(Path(root).rglob('*')):
  s=p.lstat();need(not stat.S_ISLNK(s.st_mode)and(stat.S_ISDIR(s.st_mode)or stat.S_ISREG(s.st_mode)),'history namespace alias/special')
  if stat.S_ISREG(s.st_mode):need(s.st_nlink==1 and stat.S_IMODE(s.st_mode)==0o444,'history hardlink/physical mode');raw=p.read_bytes();result[p.relative_to(root).as_posix()]=dict(path=p.relative_to(root).as_posix(),bytes=len(raw),sha256=digest(raw))
 return result

PAYLOAD_CODE=dict(path='.github/scripts/current_emission_payload.py',bytes=15722,sha256='3fb8414523835c85c4d398c4f2a26bbe125667123d8bfc9dcb11498a558dcf63')

class PayloadAuthority:
 """One pinned current Code dependency, owned without ambient module lookup."""
 def __init__(self,code_root=None):
  self.root=Path(__file__).parents[2]if code_root is None else Path(code_root)
  self.chain=chain(self.root);self.before=state(self.root,PAYLOAD_CODE);self.raw=pin_bytes(self.root,PAYLOAD_CODE)
  self.check(full=True)
  module=types.ModuleType('_compact_current_history_payload');module.__file__=str(self.root/PAYLOAD_CODE['path']);module.__package__=''
  def closed_import(name,globals=None,locals=None,fromlist=(),level=0):
   need(level==0 and name.split('.')[0]in sys.stdlib_module_names,'payload Code imports only standard library')
   return builtins.__import__(name,globals,locals,fromlist,level)
  module.__dict__['__builtins__']={**vars(builtins),'__import__':closed_import}
  exec(compile(self.raw,module.__file__,'exec',dont_inherit=True),module.__dict__)
  self.module=module;self.check(full=True)
 def check(self,full=False):
  need(chain(self.root)==self.chain and state(self.root,PAYLOAD_CODE)==self.before,'payload Code physical Root/file rebound')
  if full:need(pin_bytes(self.root,PAYLOAD_CODE)==self.raw,'payload Code body changed')

def _write(root,name,raw,payload_authority):
 payload_authority.check();payload=payload_authority.module
 relative(name);holder=payload.Root(root);fd=None;opened=[]
 try:
  parent,leaf,parents,opened=holder.parent(name,create=True);holder.check_parent(parents)
  fd=os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
  pending=memoryview(raw)
  while pending:
   wrote=os.write(fd,pending);need(wrote>0,'short historical write');pending=pending[wrote:]
  os.fchmod(fd,0o444);os.fsync(fd);st=os.fstat(fd);need(stat.S_ISREG(st.st_mode)and st.st_nlink==1 and st.st_uid==os.getuid(),'ordinary owned historical projection file')
  holder.check_parent(parents);holder.check()
 finally:
  if fd is not None:os.close(fd)
  for fd in reversed(opened):os.close(fd)
  holder.close()
 payload_authority.check()
 need(pin_bytes(root,dict(path=name,bytes=len(raw),sha256=digest(raw)))==raw,'historical projection write changed')

def _archive(raw,expected,max_bytes):
 need(len(expected)<=20000,'history member count')
 result={}
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')as t:
  for m in t:
   name=relative(m.name);need(name in expected and name not in result and m.isfile()and m.mode==0o444 and not m.pax_headers,'exact ordinary history member')
   need(0<=m.size<=64*1024**2 and sum(len(b)for b in result.values())+m.size<=max_bytes,'history archive body bound')
   body=t.extractfile(m).read(m.size+1);need(len(body)==m.size,'history member truncated');result[name]=body
 need(set(result)==set(expected),'history member namespace incomplete');return result

def build_projection(current_root,data_root,code_root,guard=lambda:None):
 """Materialize fixed reference data only; never write the current Root."""
 payload_authority=PayloadAuthority();payload=payload_authority.module
 current_root=Path(current_root);data_root=Path(data_root);code_root=Path(code_root)
 for a,b in((current_root,data_root),(current_root,code_root),(data_root,code_root)):
  need(a!=b and not a.is_relative_to(b)and not b.is_relative_to(a),'disjoint history/current/code Roots')
 need(not data_root.exists()and not code_root.exists(),'fresh history Roots required')
 authority={p['path']:pin_bytes(current_root,p)for p in AUTHORITY_PINS};manifest=obj(authority[MANIFEST]);need(manifest['closedMemberCount']==1001 and manifest['expandedBodyBytes']==26839010 and manifest['archive']['sha256']==DATA_SHA,'fixed complete history1001')
 static={relative(r['path']):r for r in manifest['members']};need(len(static)==1001,'duplicate history1001')
 source=_archive(authority[DATA],static,26839010)
 for name,raw in source.items():need(len(raw)==static[name]['bytes']and digest(raw)==static[name]['sha256'],'historical Source body differs')
 frozen=_archive(authority[CODE],CODE_MEMBERS,1024**2)
 # Existing unchanged payload index/membership/body laws authenticate all10350.
 ar=current_root/'tools/compact-rust-backend/tests/current-emission-payload.tar.gz';need(ar.is_file()and not ar.is_symlink()and ar.stat().st_nlink==1,'ordinary original payload archive')
 before=state(current_root,{'path':str(ar.relative_to(current_root))});payload_raw=ar.read_bytes();payload_hash=digest(payload_raw)
 with tarfile.open(fileobj=io.BytesIO(payload_raw),mode='r:gz')as t:
  first=t.next();need(first is not None and first.name=='payload-index.json'and first.isfile()and first.mode==0o444 and first.size==payload.INDEX_BYTES and not first.pax_headers,'original payload index header')
  index=t.extractfile(first).read();rows=payload.index_rows(index);members=payload.members(t,rows,guard);need(not set(source)&set(rows),'history data namespaces overlap')
  data_root.mkdir(mode=0o700);code_root.mkdir(mode=0o700)
  for name,raw in source.items():guard();_write(data_root,name,raw,payload_authority)
  for name,m in members.items():
   guard();raw=t.extractfile(m).read(m.size+1);need(len(raw)==rows[name]['bytes']and digest(raw)==rows[name]['sha256'],'original payload body changed');_write(data_root,name,raw,payload_authority)
 # Cohort is a separately versioned immutable reference; its law is also checked
 # under both complete Code authorities when bindings are loaded.
 cohort='tools/compact-rust-backend/current_emission_cohort.json';raw=pin_bytes(current_root,dict(path=cohort,bytes=(current_root/cohort).stat().st_size,sha256=digest((current_root/cohort).read_bytes())))
 need(cohort not in source and cohort not in rows,'cohort duplicate');_write(data_root,cohort,raw,payload_authority)
 for name,raw in frozen.items():guard();_write(code_root,name,raw,payload_authority)
 expected={**{name:{k:r[k]for k in('path','bytes','sha256')}for name,r in static.items()},**{name:{k:r[k]for k in('path','bytes','sha256')}for name,r in rows.items()},cohort:dict(path=cohort,bytes=len(raw),sha256=digest((data_root/cohort).read_bytes()))}
 # Correct cohort length is taken from its preserved body, not the last Code member.
 expected[cohort]['bytes']=(data_root/cohort).stat().st_size
 need(len(expected)==11352 and roster(data_root)==expected,'complete history11352 view differs')
 need(state(current_root,{'path':str(ar.relative_to(current_root))})==before and digest(ar.read_bytes())==payload_hash,'original payload changed')
 descriptor=dict(schema=SCHEMA,currentRoot=str(current_root),currentRootIdentity=list(identity(current_root)),historyRoot=str(data_root),historyRootIdentity=list(identity(data_root)),codeRoot=str(code_root),codeRootIdentity=list(identity(code_root)),authorityPins=AUTHORITY_PINS,payloadSHA256=payload_hash,payloadIndexSHA256=payload.INDEX_SHA256,historyViewSHA256=digest(canonical(expected)),historyViewFiles=11352,referenceOnly=True,nativeContextRetagged=False)
 payload_authority.check(full=True)
 return descriptor


def expected_view(current_root,*,payload_authority=None):
 payload_authority=PayloadAuthority()if payload_authority is None else payload_authority
 need(type(payload_authority)is PayloadAuthority,'exact current payload authority required');payload_authority.check();payload=payload_authority.module
 current_root=Path(current_root);manifest=obj(pin_bytes(current_root,AUTHORITY_PINS[2]));need(manifest['closedMemberCount']==1001,'history1001 manifest')
 result={r['path']:{k:r[k]for k in('path','bytes','sha256')}for r in manifest['members']};need(len(result)==1001,'history1001 duplicate')
 with tarfile.open(current_root/'tools/compact-rust-backend/tests/current-emission-payload.tar.gz',mode='r:gz')as t:
  first=t.next();need(first is not None and first.name=='payload-index.json'and first.size==payload.INDEX_BYTES and first.isfile()and first.mode==0o444 and not first.pax_headers,'original indexed payload required');rows=payload.index_rows(t.extractfile(first).read())
 need(not set(result)&set(rows),'history Source/payload overlap');result.update({name:{k:r[k]for k in('path','bytes','sha256')}for name,r in rows.items()})
 name='tools/compact-rust-backend/current_emission_cohort.json';raw=(current_root/name).read_bytes();result[name]=dict(path=name,bytes=len(raw),sha256=digest(raw));need(len(result)==11352,'history complete11352');payload_authority.check(full=True);return result

class FrozenAuthority:
 """All14 exact frozen members, isolated project-module map; no sys.modules edit."""
 def __init__(self,current_root,code_root):
  self.root=Path(code_root);self.chain=chain(self.root);raw=pin_bytes(current_root,AUTHORITY_PINS[0]);self.bodies=_archive(raw,CODE_MEMBERS,1024**2);self.states={};self.modules={}
  for name,body in self.bodies.items():
   pin=dict(path=name,bytes=len(body),sha256=digest(body));need(pin_bytes(self.root,pin)==body and stat.S_IMODE((self.root/name).lstat().st_mode)==0o444,'frozen Code body/mode');self.states[name]=state(self.root,pin)
  self.check(full=True)
 def check(self,full=False):
  need(chain(self.root)==self.chain and (not full or set(roster(self.root))==CODE_MEMBERS),'frozen Code Root/namespace rebound')
  for name,body in self.bodies.items():need(state(self.root,{'path':name})==self.states[name]and (not full or pin_bytes(self.root,dict(path=name,bytes=len(body),sha256=digest(body)))==body),'frozen Code changed')
 def module(self,name):
  paths={Path(p).stem:p for p in CODE_MEMBERS if p.endswith('.py')};need(name in paths,'unlisted frozen project import');self.check()
  if name in self.modules:return self.modules[name]
  module=types.ModuleType('_compact_f12_history.'+name);module.__file__=str(self.root/paths[name]);module.__package__='';self.modules[name]=module
  def isolated_import(fullname,globals=None,locals=None,fromlist=(),level=0):
   need(level==0,'relative frozen import refused')
   if fullname in paths:return self.module(fullname)
   need(fullname.split('.')[0]in sys.stdlib_module_names,'unlisted frozen import; no current helper fallback')
   return builtins.__import__(fullname,globals,locals,fromlist,level)
  module.__dict__['__builtins__']={**vars(builtins),'__import__':isolated_import}
  exec(compile(self.bodies[paths[name]],module.__file__,'exec',dont_inherit=True),module.__dict__);self.check();return module

class Session:
 def __init__(self,live,current_root,descriptor):
  need(type(descriptor)is dict and set(descriptor)=={'schema','currentRoot','currentRootIdentity','historyRoot','historyRootIdentity','codeRoot','codeRootIdentity','authorityPins','payloadSHA256','payloadIndexSHA256','historyViewSHA256','historyViewFiles','referenceOnly','nativeContextRetagged'}and descriptor['schema']==SCHEMA,'explicit complete history-domain descriptor')
  need(descriptor['referenceOnly']is True and descriptor['nativeContextRetagged']is False and descriptor['authorityPins']==AUTHORITY_PINS and descriptor['historyViewFiles']==11352,'fixed history authority/coverage')
  self.live=live;self.descriptor=descriptor;self.current=Path(current_root);self.history=Path(descriptor['historyRoot']);self.code=Path(descriptor['codeRoot']);self.current_identity=identity(self.current)
  need(descriptor['currentRoot']==str(self.current)and descriptor['currentRootIdentity']==list(self.current_identity),'actual current Root differs')
  for a,b in((self.current,self.history),(self.current,self.code),(self.history,self.code)):need(a!=b and not a.is_relative_to(b)and not b.is_relative_to(a),'mixed history/current/code Roots')
  self.chains={'current':chain(self.current),'history':chain(self.history),'code':chain(self.code)};need(descriptor['historyRootIdentity']==list(identity(self.history))and descriptor['codeRootIdentity']==list(identity(self.code)),'history projection Root rebound')
  self.authority=FrozenAuthority(self.current,self.code);self.old=self.authority.module('current_emission_derived_gate');self.pins={};self.states={};self.kept=set();self.cached=0;self.bindings=None
  # No two-digest decoder: each complete Code authority validates its own view.
  self.payload=PayloadAuthority();view=expected_view(self.current,payload_authority=self.payload);need(roster(self.history)==view and digest(canonical(view))==descriptor['historyViewSHA256']and len(view)==11352,'historical view differs from independent fixed authority');self.view=view;self.view_states={name:state(self.history,pin)for name,pin in view.items()}
  self.validate_registry(self.live,self.current,'current');self.validate_registry(self.old,self.history,'history')
  ar='tools/compact-rust-backend/tests/current-emission-payload.tar.gz';need(digest((self.current/ar).read_bytes())==descriptor['payloadSHA256'],'actual payload archive differs')
 def check_roots(self):
  for name,root in [('current',self.current),('history',self.history),('code',self.code)]:need(chain(root)==self.chains[name],name+' Root/ancestor rebound')
  self.authority.check()
  if hasattr(self,'payload'):self.payload.check()
 def remember(self,domain,pin,before,raw,keep):
  self.check_roots();key=(domain,pin['path']);need(len(raw)==pin['bytes']and digest(raw)==pin['sha256'],'domain pin body')
  if key in self.pins:need(self.pins[key]==pin and self.states[key]==before,'conflicting domain-qualified pin')
  self.pins[key]=dict(pin);self.states[key]=list(before);need(len(set(self.pins)|{('history',name)for name in self.view})+15<=20000,'shared history/current pin-count budget')
  if keep and key not in self.kept:self.kept.add(key);self.cached+=len(raw);need(self.cached+sum(map(len,self.authority.bodies.values()))+len(self.payload.raw)<=33554432,'shared history/current metadata cache budget')
 def read(self,domain,root,pin,keep=True):
  need(domain in('current','history')and Path(root)==(self.current if domain=='current'else self.history),'explicit domain/root mismatch')
  before=state(root,pin);raw=pin_bytes(root,pin);need(state(root,pin)==before,'domain snapshot changed during hash');self.remember(domain,pin,before,raw,keep);return raw
 def note_history(self,pin,before,raw,keep):self.remember('history',pin,before,raw,keep)
 def current_capture(self,pin,keep=True):return self.read('current',self.current,pin,keep)
 def current_obj(self,pin):return obj(self.current_capture(pin))
 def current_external(self,path,sha):
  need(path in('tools/compact-rust-backend/tests/current-emission-native/ci-staging-admission.json','tools/compact-rust-backend/tests/current-emission-native/ci-reproduction.json'),'only actual per-invocation native roles cross domains')
  raw=self.live.safe.read(self.current,path);return obj(self.current_capture(dict(path=path,bytes=len(raw),sha256=sha)))
 def validate_registry(self,A,root,domain):
  need((domain=='current'and A is self.live and Path(root)==self.current)or(domain=='history'and A is self.old and Path(root)==self.history),'complete authority/domain mismatch')
  name=A.legacy.COHORT;raw=A.safe.read(root,name);need(digest(raw)==A.legacy.COHORT_SHA256,'authority-specific finite cohort changed');self.read(domain,root,dict(path=name,bytes=len(raw),sha256=digest(raw)));cohort=obj(raw)if raw[:1]==b'{'else json.loads(raw)
  name=A.legacy.TOOLS+'fixture_registry.json';raw=A.safe.read(root,name);self.read(domain,root,dict(path=name,bytes=len(raw),sha256=digest(raw)));value=obj(raw);original=obj(raw);paired=[]
  for row in original['sources']:
   if 'current_source'in row:paired.append(dict(original=row['source'],originalSHA256=row['source_sha256'],current=row['current_source'],currentSHA256=row['current_source_sha256'],role=row['role'],flags=row['frontend_flags']))
   row.pop('current_source',None);row.pop('current_source_sha256',None)
  need(len(original['sources'])==291 and digest(canonical(original))==A.legacy.ORIGINAL_FIELDS_SHA256,'authority-specific original291 fields changed')
  need(sorted(paired,key=lambda r:r['original'])==cohort,'authority-specific current pairs changed')
  for row in cohort:
   for path,key in((row['original'],'originalSHA256'),(row['current'],'currentSHA256')):
    raw=A.safe.read(root,path);self.read(domain,root,dict(path=path,bytes=len(raw),sha256=row[key]),False)
 def validate_current(self,value,context,compiler,historical69):
  need(value['schema']==self.live.NIX_SOURCE_REPRODUCTION,'bridge requires genuine current Source-v2')
  # Call the unchanged current native validator on the actual current Root.
  self.live.native_source_epoch_reproduction(self.current,value,context,compiler,self.current_capture,self.current_obj,historical69)
  epoch=self.current_obj(value['sourceEpoch'])
  for path,expected in epoch['states'].items():
   need(state(self.current,{'path':path})==expected,'current native captured physical state changed')
   raw=self.live.safe.read(self.current,path);self.current_capture(dict(path=path,bytes=len(raw),sha256=digest(raw)),False)
 def barrier(self):
  self.check_roots();self.authority.check(full=True);self.payload.check(full=True);need(roster(self.history)==self.view,'complete historical view namespace/body changed')
  for name,pin in self.view.items():need(state(self.history,pin)==self.view_states[name],'historical physical view role rebound')
  for(domain,path),pin in self.pins.items():
   root=self.current if domain=='current'else self.history;need(state(root,pin)==self.states[(domain,path)],'domain snapshot physical state changed');pin_bytes(root,pin);need(state(root,pin)==self.states[(domain,path)],'domain snapshot changed during final hash')
  self.check_roots()
 def unchanged(self,reference):
  self.check_roots()
  for(domain,path),pin in self.pins.items():
   if domain=='current':need(state(self.current,pin)==self.states[(domain,path)],'current critical identity/ctime changed')
  # Original old-reader unchanged() below retains its critical/case guards.
  for name,pin in self.view.items():
   if ('history',name)not in self.pins:need(state(self.history,pin)==self.view_states[name],'otherwise-unused historical role rebound')
  self.old.unchanged(reference)
 def expected_outputs(self,reference):self.unchanged(reference);result=self.old.expected_outputs(reference);self.unchanged(reference);return result
 def finish(self,bindings):
  try:return self.old.finish_batch(bindings)
  finally:self.barrier()

def load_versioned(live,root,admission_path,admission_sha256,compiler,*,reproduction_path,reproduction_sha256,compiler_import_context,descriptor):
 session=Session.__new__(Session)
 try:
  session.__init__(live,root,descriptor)
  value=session.current_external(reproduction_path,reproduction_sha256);need(value['schema']==live.NIX_SOURCE_REPRODUCTION,'bridge only supports explicit Source-v2 current native context')
  refs=live._load_bindings_kernel(session.old,session.history,admission_path,admission_sha256,compiler,reproduction_path=reproduction_path,reproduction_sha256=reproduction_sha256,compiler_import_context=compiler_import_context,_bridge=session)
  need(len(refs)==75,'whole historical75 required');session.bindings=refs;session.barrier()
  # Keys describe current original-relative case identity; reference.root stays
  # historical. No physical path or old receipt is rewritten.
  return {Path(root)/path.relative_to(session.history):live.D2HistoryBinding(binding,session)for path,binding in refs.items()}
 except BaseException:
  if hasattr(session,'view'):session.barrier()
  elif hasattr(session,'authority'):session.check_roots();session.authority.check(full=True)
  raise


def activation():return dict(schema=SCHEMA,authorities=AUTHORITY_PINS)
def wrap_input_map(base,descriptor,*,fixed_profile='d2'):
 need(fixed_profile in ('d2','pr831-cohort-v1'),'fixed d2/pr831 history profile required')
 current=fixed_profile=='pr831-cohort-v1'
 if current:
  import source430_hydration as hydration
  hydration.require_profile_data(fixed_profile)
 need(type(base)is dict and base.get('schema')==('pr831-cohort-explicit-v2-input-map/v1'if current else'd2-explicit-v2-input-map/v1'),'fixed profile base map required')
 need(descriptor.get('schema')==SCHEMA,'explicit history descriptor required')
 return dict(schema='pr831-cohort-history-domain-input-map/v1'if current else MAP_SCHEMA,base=base,historyBridge=descriptor)


# Explicit current-readable comparison data; never historical reference authority.
READABLE75_PINS={'manifest': {'path': 'tools/compact-rust-backend/tests/current-readable75-v1/manifest.json', 'bytes': 79586, 'sha256': 'f5df93046e0de046e0f5eeab643bf54de906461ebfce3107d67c937a0cd2349d'}, 'archive': {'path': 'tools/compact-rust-backend/tests/current-readable75-v1/bodies.tar.gz', 'bytes': 232165, 'sha256': '50b7d14c58ac642854452aefe0154bdef653a1c279861b66196d6a65e9e7ea43'}}

def readable75_contract():
 return dict(purpose='READABLE_RUST_BYTE_EQUALITY_ONLY',**READABLE75_PINS)

def readable75_rows(root):
 value=obj(pin_bytes(root,READABLE75_PINS['manifest']))
 need(type(value)is dict and set(value)=={'schema','purpose','acceptedSource','acceptedDataSHA256','archive','expandedBytes','entries'} and value['schema']=='current-readable75-byte-oracles/v1' and value['purpose']=='READABLE_RUST_BYTE_EQUALITY_ONLY','fixed readable75 manifest shape')
 need(value['archive']==READABLE75_PINS['archive'] and value['expandedBytes']==3507559,'fixed readable75 transport')
 rows=value['entries'];need(type(rows)is list and len(rows)==75 and [r['ordinal']for r in rows]==list(range(75)),'complete ordered readable75')
 cohort=json.loads((Path(root)/'tools/compact-rust-backend/current_emission_cohort.json').read_bytes())
 need(len(cohort)==75,'whole current75 cohort')
 for r,c in zip(rows,cohort):
  need(set(r)=={'ordinal','original','current','currentSHA256','historicalRust','readableRust','programs'} and all(r[k]==c[k]for k in ('original','current','currentSHA256')),'readable75 selector/source mismatch')
  need(r['readableRust']['path']==READABLE75_ROOT+'/'+('%04d.rs'%r['ordinal']),'fixed separate readable75 role')
 need(sum(r['readableRust']['bytes']for r in rows)==3507559 and sum(len(r['programs'])for r in rows)==67,'whole readable75/Program67 roster')
 return rows

READABLE75_ROOT='tools/compact-rust-backend/tests/current-readable75-v1/goldens'

def install_readable75(root):
 root=Path(root);rows=readable75_rows(root);raw=pin_bytes(root,READABLE75_PINS['archive']);expected={Path(r['readableRust']['path']).name:r['readableRust']for r in rows}
 bodies=_archive(raw,expected,3507559)
 need(sum(len(b)for b in bodies.values())==3507559,'readable75 expanded size')
 target=root/READABLE75_ROOT;need(not target.exists() and not target.is_symlink(),'fresh readable75 data destination required')
 authority=PayloadAuthority();holder=authority.module.Root(root);opened=[]
 try:
  parent,leaf,parents,opened=holder.parent(READABLE75_ROOT,create=False);holder.check_parent(parents)
  os.mkdir(leaf,0o700,dir_fd=parent);holder.check_parent(parents);holder.check()
 finally:
  for fd in reversed(opened):os.close(fd)
  holder.close()
 for name,body in bodies.items():
  p=expected[name];need(len(body)==p['bytes'] and digest(body)==p['sha256'],'readable75 member body differs')
  _write(root,READABLE75_ROOT+'/'+name,body,authority)
 authority.check(full=True)
 return Readable75Snapshot(root,rows)

class Readable75Snapshot:
 def __init__(self,root,rows):
  self.root=Path(root);self.rows=rows;self.target=self.root/READABLE75_ROOT;self.chains=(chain(self.root),chain(self.target));self.pins=list(READABLE75_PINS.values())+[r['readableRust']for r in rows];self.states={p['path']:state(self.root,p)for p in self.pins};self.expected={Path(r['readableRust']['path']).name:{**r['readableRust'],'path':Path(r['readableRust']['path']).name}for r in rows};self.barrier()
 def barrier(self):
  need((chain(self.root),chain(self.target))==self.chains,'readable75 root/ancestor rebound')
  need(roster(self.target)==self.expected,'readable75 namespace/body differs')
  for p in self.pins:
   need(state(self.root,p)==self.states[p['path']],'readable75 physical identity changed');pin_bytes(self.root,p);need(state(self.root,p)==self.states[p['path']],'readable75 changed during hash')

class Readable75Binding:
 def __init__(self,source,original,row,owner):self.source=source;self.original=original;self.row=row;self.owner=owner
 @property
 def fixture(self):return self.owner.root/self.row['readableRust']['path']

class Readable75Reader:
 def __init__(self,root,base,bindings,map_path,map_sha,*,fixed_profile='d2'):
  need(fixed_profile in ('d2','pr831-cohort-v1'),'fixed readable75 profile required')
  current=fixed_profile=='pr831-cohort-v1'
  if current:
   import source430_hydration as hydration
   hydration.require_profile_data(fixed_profile)
  self.root=Path(root);self.base=base;self.bindings=bindings
  need(len(bindings)==75,'complete underlying D2 history75 required')
  # The caller separately authenticates this same map before invoking this adapter.
  raw=base.safe.read(self.root,map_path);self.map_pin=dict(path=map_path,bytes=len(raw),sha256=map_sha);value=obj(pin_bytes(self.root,self.map_pin))
  need(set(value)=={'schema','base','historyBridge'} and value['schema']==('pr831-cohort-history-domain-input-map/v1'if current else MAP_SCHEMA),'readable75 requires actual fixed-profile history map')
  q=value['base']['qualification_pins'];issuance=obj(pin_bytes(self.root,q['issuance']));subject_pin=issuance['signedSubject'];subject=obj(pin_bytes(self.root,subject_pin))
  need(subject.get('currentReadableRust75')==readable75_contract(),'explicit signed readable75 input absent/different')
  root_policy_pin=q['rootPolicy'];root_policy=obj(pin_bytes(self.root,root_policy_pin))
  need(root_policy_pin['sha256']==issuance['policySHA256'],'readable75 rootPolicy/issuance authority differs')
  need(root_policy_pin['path']!=subject_pin['path'] and root_policy_pin['sha256']!=subject_pin['sha256'] and root_policy.get('schema')==('root-pr831-cohort-current75-input-policy/v1'if current else'root-d2-current75-input-policy/v1'),'readable75 generated policy and delegation domains differ')
  # The original loader validated the complete rootPolicy and signedSubject
  # separately. Keep that exact current-source pin join, without retagging either.
  need(root_policy['currentConsumerSources']==value['base']['current_sources'] and root_policy['historyBridge']==activation(),'readable75 current policy/map source differs')
  self.subject_pin=subject_pin;self.rows=readable75_rows(self.root);self.snapshot=Readable75Snapshot(self.root,self.rows);self.auth_pins=(self.map_pin,subject_pin,root_policy_pin,q['issuance']);self.auth_states={p['path']:state(self.root,p)for p in self.auth_pins};self.wrapped={}
  try:
   for r in self.rows:
    source=self.root/r['original'];need(source in bindings,'unknown readable75 original')
    old=bindings[source];rust,programs=base.expected_outputs(old)
    need(len(rust)==r['historicalRust']['bytes'] and digest(rust)==r['historicalRust']['sha256'],'historical Rust predecessor differs')
    need(len(programs)==len(r['programs']),'historical Program roster differs')
    need({name:digest(b)for name,b in programs.items()}=={Path(p['path']).name:p['sha256']for p in r['programs']},'historical Program bodies differ')
    self.wrapped[source]=Readable75Binding(source,old,r,self)
  finally:self.barrier()
 def barrier(self):
  self.snapshot.barrier()
  for p in self.auth_pins:
   need(state(self.root,p)==self.auth_states[p['path']],'readable75 authority rebound');pin_bytes(self.root,p);need(state(self.root,p)==self.auth_states[p['path']],'readable75 authority changed during hash')
 def unchanged(self,binding):
  need(binding.owner is self,'mixed readable75 reader');self.base.unchanged(binding.original);self.barrier()
 def expected_outputs(self,binding):
  self.unchanged(binding);_,programs=self.base.expected_outputs(binding.original);rust=pin_bytes(self.root,binding.row['readableRust']);self.unchanged(binding);return rust,programs
 def finish_batch(self,bindings):
  need(len(bindings)==75 and all(b.owner is self for b in bindings.values()),'complete readable75 final barrier required')
  try:self.base.finish_batch(self.bindings)
  finally:self.barrier()
