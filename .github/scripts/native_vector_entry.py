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
"""Finite Vector delegated entry; historical current75 authority is unchanged."""
import sys

def isolated():
    f=sys.flags
    return (f.isolated==1 and f.no_site==1 and f.ignore_environment==1
        and f.no_user_site==1 and f.safe_path and f.dont_write_bytecode==1 and f.optimize==0)

# This must precede every non-builtin/stdlib import. The workflow launches the
# physically admitted interpreter with -I -S -B, not ordinary python3 -B.
if not isolated():raise SystemExit('trusted entry requires python -I -S -B')
if sys.platform!='linux':raise SystemExit('native Linuxx86 entry only')
import os
if os.uname().machine!='x86_64' or os.getuid()==0:
    raise SystemExit('non-root native Linuxx86 runner required')

INITIAL_PATH=tuple(sys.path)

def require(value,message):
    if not value:raise ValueError(message)

def file_kind(mode,kind):return mode&0o170000==kind

def held(path,limit,uid,single=True):
    """Absolute no-follow ancestor chain and named file, retained through use."""
    require(isinstance(path,str) and path.startswith('/') and path==os.path.normpath(path),'canonical held path required')
    parts=path.split('/')[1:];require(parts and all(p not in ('','.','..') for p in parts),'canonical held components required')
    dirs=[];parent=None
    try:
        for name in ['/',*parts[:-1]]:
            fd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,**({} if parent is None else {'dir_fd':parent}))
            value=os.fstat(fd);dirs.append((parent,name,fd,(value.st_dev,value.st_ino,value.st_uid,value.st_gid,value.st_mode)));parent=fd
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent);value=os.fstat(fd)
        state=(value.st_dev,value.st_ino,value.st_uid,value.st_gid,value.st_mode,value.st_nlink,value.st_size,value.st_mtime_ns,value.st_ctime_ns)
        require(file_kind(value.st_mode,0o100000) and value.st_uid in uid and value.st_size<=limit
            and (value.st_nlink==1 if single else value.st_nlink>=1),'held ordinary role differs')
        raw=bytearray()
        while len(raw)<=limit:
            chunk=os.read(fd,min(1048576,limit+1-len(raw)))
            if not chunk:break
            raw.extend(chunk)
        result=(dirs,fd,parts[-1],state,bytes(raw));check_held(result);require(len(raw)==value.st_size,'held read size differs');return result
    except BaseException:
        if 'fd' in locals() and (not dirs or fd!=dirs[-1][2]):os.close(fd)
        for _,_,d,_ in reversed(dirs):os.close(d)
        raise

def check_held(value):
    dirs,fd,leaf,state,_=value
    for parent,name,d,identity in dirs:
        named=os.stat(name,follow_symlinks=False,**({} if parent is None else {'dir_fd':parent}));current=os.fstat(d)
        project=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode)
        require(file_kind(named.st_mode,0o040000) and project(named)==project(current)==identity,'held ancestor rebound')
    project=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(project(os.fstat(fd))==project(os.stat(leaf,dir_fd=dirs[-1][2],follow_symlinks=False))==state,'held Code file rebound')

def close_held(value):
    os.close(value[1])
    for _,_,fd,_ in reversed(value[0]):os.close(fd)

# The initial isolated search domain must be a non-job-writable platform role,
# before importing hashlib/importlib/json. No checkout/data/user-site path is
# admitted. A future Root-signed policy additionally pins this Python contract.
for path in INITIAL_PATH:
    require(path.startswith('/') and path==os.path.normpath(path),'absolute isolated stdlib search required')
    current='/'
    for part in path.split('/')[1:]:
        current=os.path.join(current,part)
        if not os.path.lexists(current):
            require(current==path and path.endswith('.zip'),'only absent terminal Python zip search is allowed');break
        st=os.lstat(current)
        require(st.st_uid==0 and not st.st_mode&0o022 and not file_kind(st.st_mode,0o120000),
            'Root-admitted non-job-writable stdlib domain required')

import hashlib
import importlib.machinery as machinery
import importlib.util as util
import importlib
import json
import time
from pathlib import Path

ROOT=Path(__file__).absolute().parents[2]
SELF='.github/scripts/native_vector_entry.py'
PINS={
  ".github/local-ci/original7/resource_ledger.py": {
    "bytes": 4426,
    "path": ".github/local-ci/original7/resource_ledger.py",
    "sha256": "7794a1b6ecdd2df5a2977069cb1df65b17d1272f9cc49bbc2b3f1a3c5619cc6b"
  },
  ".github/scripts/authorize_current_emission_corpus.py": {
    "bytes": 20940,
    "path": ".github/scripts/authorize_current_emission_corpus.py",
    "sha256": "27e2ec3b112843dbd995fdfc9cf017ddea1a0e1603f438c41e2db73d281e97af"
  },
  ".github/scripts/authorize_native_vector.py": {
    "bytes": 29968,
    "path": ".github/scripts/authorize_native_vector.py",
    "sha256": '2645b0f892243d524e32a433adda94d48d1fe0c03ffb28d730dfa556b44dbebb'
  },
  ".github/scripts/compiler_closure.py": {
    "bytes": 25236,
    "path": ".github/scripts/compiler_closure.py",
    "sha256": "b3f8c20116a3e6d375dd452fc3c57a1ebcc7f93bc5f3717dd14eddc15c6b313c"
  },
  ".github/scripts/current_emission_payload.py": {
    "bytes": 15722,
    "path": ".github/scripts/current_emission_payload.py",
    "sha256": "3fb8414523835c85c4d398c4f2a26bbe125667123d8bfc9dcb11498a558dcf63"
  },
  ".github/scripts/current_vector_owner_staging.py": {
    "bytes": 13603,
    "path": ".github/scripts/current_vector_owner_staging.py",
    "sha256": "ee11d2fdb68d15fb14f69bca816f48f9eb2f68a7314bea39a9376882c12a2297"
  },
  ".github/scripts/native_vector_legacy.py": {
    "bytes": 32808,
    "path": ".github/scripts/native_vector_legacy.py",
    "sha256": 'e985d03fd29c08e11336004077a3b6005be82fedbb47ebccd5e056b12cf3d18d'
  },
  ".github/scripts/stage_current_emission_ci.py": {
    "bytes": 13622,
    "path": ".github/scripts/stage_current_emission_ci.py",
    "sha256": "256a736a2d05accf38c24769fe4907e48e465d287fc58efd0a5cddca9c9cb64e"
  },
  "tools/compact-rust-backend/check_direct_stateful_vector_literal_returns.py": {
    "bytes": 28567,
    "path": "tools/compact-rust-backend/check_direct_stateful_vector_literal_returns.py",
    "sha256": "315c1ed4e71ac2af9771f6df4df8309464e6a10f49fba5b70c53452409bc44ad"
  },
  "tools/compact-rust-backend/check_stateful_product_vector_widening.py": {
    "bytes": 31832,
    "path": "tools/compact-rust-backend/check_stateful_product_vector_widening.py",
    "sha256": "b8a3a1499e150c9d94f9e1777901631a6bafeee0de054f7fef4906277b565adb"
  },
  "tools/compact-rust-backend/current_artifact_gate.py": {
    "bytes": 33522,
    "path": "tools/compact-rust-backend/current_artifact_gate.py",
    "sha256": '97a513dfe0c89db5b3bc7e08c841c4bbe9bdccadf464b82881d9d864a7c6bd2a'
  },
  "tools/compact-rust-backend/current_emission_derived_gate.py": {
    "bytes": 49674,
    "path": "tools/compact-rust-backend/current_emission_derived_gate.py",
    "sha256": "36225a1d3798ce187dd51df961920d7f82ca4c1a35efb23a3f111e7d18a2531c"
  },
  "tools/compact-rust-backend/current_emission_gate.py": {
    "bytes": 14604,
    "path": "tools/compact-rust-backend/current_emission_gate.py",
    "sha256": 'abb87f25f793932cbffdaf33a03bce2a3218594e6ab6d4db6fd8a5802a3a5575'
  },
  "tools/compact-rust-backend/current_strict_sources.py": {
    "bytes": 5879,
    "path": "tools/compact-rust-backend/current_strict_sources.py",
    "sha256": "70d821599713c9f3e47455d0cabd60098d8ec35f5872aaf50a7aedac5f3686d1"
  },
  "tools/compact-rust-backend/current_vector_family_sources.py": {
    "bytes": 23459,
    "path": "tools/compact-rust-backend/current_vector_family_sources.py",
    "sha256": '7698636714ce3ebbb01ba38a9b6bb1dddfada2f65fdf86f2555bef17f1696eab'
  },
  "tools/compact-rust-backend/current_vector_qualification.py": {
    "bytes": 51831,
    "path": "tools/compact-rust-backend/current_vector_qualification.py",
    "sha256": "b7dce5fac9426612ba562785b3ac84a7b3e3b0660ce5f383cf20cb64d2e8170b"
  },
  "tools/compact-rust-backend/current_vector_refusals.py": {
    "bytes": 7840,
    "path": "tools/compact-rust-backend/current_vector_refusals.py",
    "sha256": 'd8a3b3e18f583225c2d308ed9a95f78fdd9873ee7de620e177488ebc89366654'
  },
  "tools/compact-rust-backend/fixture_inventory.py": {
    "bytes": 27232,
    "path": "tools/compact-rust-backend/fixture_inventory.py",
    "sha256": '0aeb61de4d8c978fa2f864144116c4d3c7e2628c9d63f11f54632768a120a86b'
  },
  "tools/compact-rust-backend/normal_unit_identity.py": {
    "bytes": 9157,
    "path": "tools/compact-rust-backend/normal_unit_identity.py",
    "sha256": "354dea171bebd9bd920d938313b21460f5d6c648f9c397dc0ab9d471e59fb15e"
  },
  "tools/compact-rust-backend/record_compiler_recipe.py": {
    "bytes": 6104,
    "path": "tools/compact-rust-backend/record_compiler_recipe.py",
    "sha256": "0c7903a984f2eed1cc585ef2a9ba5cb67fa5a7fd0ea0a2f22027edc614d0c2a8"
  },
  "tools/compact-rust-backend/scope76_current_context.py": {
    "bytes": 18437,
    "path": "tools/compact-rust-backend/scope76_current_context.py",
    "sha256": "d4824da00e1a705d31f9cdec4025221ac436340164684dbb1559e2f16c46decc"
  },
  "tools/compact-rust-backend/source430_v2_evidence.py": {
    "bytes": 20743,
    "path": "tools/compact-rust-backend/source430_v2_evidence.py",
    "sha256": '24cb74bdfe81066052af229dc8a058ae7e8510b765d5b39c619ce4b6eede5675'
  },
  "tools/compact-rust-backend/source_consumer_gate.py": {
    "bytes": 9000,
    "path": "tools/compact-rust-backend/source_consumer_gate.py",
    "sha256": '68c83a5be35f301a91d507ffc504fcebe9a13d459e8b4c72d8a7b96fe631b17f'
  },
  "tools/compact-rust-backend/tests/direct_stateful_vector_literal_returns/capture.mjs": {
    "bytes": 9008,
    "path": "tools/compact-rust-backend/tests/direct_stateful_vector_literal_returns/capture.mjs",
    "sha256": "d2f03090643efc8d78f6dbcc143debd79d63690f40fb98b28127a4ed84fe155f"
  },
  "tools/compact-rust-backend/tests/stateful_product_vector_widening/capture.mjs": {
    "bytes": 9961,
    "path": "tools/compact-rust-backend/tests/stateful_product_vector_widening/capture.mjs",
    "sha256": "8c00a359ea3cb242077028ec4d62e523e8031f2f6be6c6ca1759b193248400bb"
  },
  "tools/compact-rust-backend/tests/vector-family-current/legacy-harness/prepare_legacy_harness.py": {
    "bytes": 10065,
    "path": "tools/compact-rust-backend/tests/vector-family-current/legacy-harness/prepare_legacy_harness.py",
    "sha256": "ff8d7cf27446740abefc2e52992668158c762e4671223f487505f6b467f5be7c"
  },
    'tools/compact-rust-backend/host_placement.py': {'path': 'tools/compact-rust-backend/host_placement.py', 'bytes': 6830, 'sha256': 'f542ec68e75964a9d404d4e0640daef4a5377c3f3078981b7d545c75103fe112'},
}
LOCAL={Path(row['path']).stem:row for row in PINS.values()if row['path'].endswith('.py')}

def validate_pins(pins):
    require(type(pins)is dict and pins,'finite Code pins required')
    for path,p in pins.items():
        require(type(p)is dict and set(p)=={'path','bytes','sha256'}and p['path']==path
            and type(p['bytes'])is int and p['bytes']>0 and type(p['sha256'])is str
            and len(p['sha256'])==64 and all(c in '0123456789abcdef'for c in p['sha256']),
            'UNARMED Vector Code pin; independent final helper review required')

class ClosedVector:
    """Closed reviewed local modules; standard origins stay in isolated Python."""
    def __init__(self):
        self.held=[];self.bodies={};self.guard=self;self.initial_hooks=tuple(sys.path_hooks)
        validate_pins(PINS)
        try:
            self.entry=self.capture(dict(path=SELF,bytes=None,sha256=None),entry=True)
            self.entry_pin=dict(path=SELF,bytes=len(self.entry[4]),sha256=hashlib.sha256(self.entry[4]).hexdigest())
            self.executable=held(sys.executable,64*1024**2,{0},single=False);self.held.append(self.executable)
            require(not self.executable[3][4]&0o022 and all(v[3][2]==0 and not v[3][4]&0o022 for v in self.executable[0]),
                'non-job-writable admitted Python executable/ancestors required')
            for name,pin in LOCAL.items():self.bodies[name]=self.capture(pin)
            self.check_initial_modules()
            sys.meta_path[:]=[self]
            self.check()
        except BaseException:
            self.close();raise
    def isolated(self):return isolated()
    def capture(self,pin,entry=False):
        value=held(str(ROOT/pin['path']),64*1024**2,{os.getuid()});self.held.append(value)
        if not entry:require(len(value[4])==pin['bytes'] and hashlib.sha256(value[4]).hexdigest()==pin['sha256'],'exact held local Code bytes required')
        return value
    def standard_origin(self,origin):
        if origin in ('built-in','frozen'):return True
        if not isinstance(origin,str):return False
        for base in INITIAL_PATH:
            if origin==base or origin.startswith(base.rstrip('/')+'/'):
                if base.endswith('.zip'):
                    require(os.path.isfile(base),'stdlib zip absent');return True
                current=origin
                while current and current!='/':
                    st=os.lstat(current)
                    require(st.st_uid==0 and not st.st_mode&0o022 and not file_kind(st.st_mode,0o120000),'mutable/aliased stdlib origin')
                    current=os.path.dirname(current)
                return True
        return False
    def check_initial_modules(self):
        for name,module in tuple(sys.modules.items()):
            if module is None or name=='__main__':continue
            spec=getattr(module,'__spec__',None)
            require(spec is not None and self.standard_origin(spec.origin),'unlisted preloaded module origin')
    def find_spec(self,fullname,path=None,target=None):
        self.check()
        if fullname in LOCAL:return util.spec_from_loader(fullname,self,origin=str(ROOT/LOCAL[fullname]['path']))
        top=fullname.split('.')[0]
        require(top in sys.stdlib_module_names,'unlisted module is outside finite native domain')
        for finder in (machinery.BuiltinImporter,machinery.FrozenImporter):
            spec=finder.find_spec(fullname,path,target)
            if spec is not None:return spec
        search=INITIAL_PATH if path is None else tuple(path)
        require(all(p in INITIAL_PATH or self.standard_origin(p) for p in search),'unlisted package search domain')
        spec=machinery.PathFinder.find_spec(fullname,search,target)
        if spec is None:raise ModuleNotFoundError('trusted Python module unavailable: '+fullname,name=fullname)
        require(self.standard_origin(spec.origin),'unlisted module origin')
        return spec
    def create_module(self,spec):return None
    def exec_module(self,module):
        name=module.__spec__.name;require(name in self.bodies,'unlisted local execution')
        self.check();module.__file__=str(ROOT/LOCAL[name]['path']);module.__current75_bootstrap__=self
        exec(compile(self.bodies[name][4],module.__file__,'exec',dont_inherit=True),module.__dict__)
        self.check()
    def check(self):
        require(isolated() and tuple(sys.path_hooks)==self.initial_hooks,'isolated import configuration changed')
        # Helpers may prepend repo paths; this finder never uses that ambient
        # list. Removing/replacing the closed finder is always a hard refusal.
        require(sys.meta_path==[self] or not self.bodies,'closed native import guard removed')
        for value in self.held:check_held(value)
    def python_contract(self):
        return dict(implementation=sys.implementation.name,version=sys.version,executable=dict(path=sys.executable,
            bytes=len(self.executable[4]),sha256=hashlib.sha256(self.executable[4]).hexdigest()),basePrefix=sys.base_prefix,
            initialSearchPath=list(INITIAL_PATH),flags=dict(isolated=1,noSite=1,ignoreEnvironment=1,noUserSite=1,safePath=True,bytecodeOff=True,optimize=0),
            platformTrust='ROOT_ADMITTED_NON_JOB_WRITABLE_ISOLATED_PYTHON_STDLIB_BOUNDARY')
    def code_pins(self):return PINS
    def data_file(self,path,limit):
        require(path.startswith(str(ROOT)+'/')and limit<=4*1024**2,'checkout metadata role only')
        value=held(path,limit,{os.getuid()});self.held.append(value);return value
    def platform_file(self,path,limit):
        require(path=='/etc/ssl/certs/ca-certificates.crt'and limit<=4*1024**2,'fixed platform CA role only')
        value=held(path,limit,{0},single=False);self.held.append(value)
        require(not value[3][4]&0o022 and all(v[3][2]==0 and not v[3][4]&0o022 for v in value[0]),'immutable platform trust role required')
        return value
    def close(self):
        for value in reversed(self.held):close_held(value)
        self.held=[]

def main():
    require(len(sys.argv)>=2 and sys.argv[1]in('run','completed'),'fixed Vector action required')
    started=time.monotonic();domain=ClosedVector()
    try:
        sys.argv=[str(ROOT/LOCAL['authorize_native_vector']['path']),*sys.argv[1:]]
        module=importlib.import_module('authorize_native_vector')
        result=module.main();domain.check()
    finally:domain.close()
    require(time.monotonic()-started<(1800 if sys.argv[1]=='run'else 600),'strict final Vector entry deadline')
    return result

if __name__=='__main__':raise SystemExit(main())
