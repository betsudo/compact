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
"""Finite PR841 Source430 delegated entry; PR831 authority remains unchanged."""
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
SELF='.github/scripts/source430_pr841_native_entry.py'
PINS={'.github/scripts/assemble_source430_byte_inputs.py': {'path': '.github/scripts/assemble_source430_byte_inputs.py', 'bytes': 15852, 'sha256': 'e1412db45438e4835b22d91e8732dbcde779abdf8fb599e4653e448296362043'}, '.github/scripts/authorize_current_emission_corpus.py': {'path': '.github/scripts/authorize_current_emission_corpus.py', 'bytes': 20940, 'sha256': '27e2ec3b112843dbd995fdfc9cf017ddea1a0e1603f438c41e2db73d281e97af'}, '.github/scripts/authorize_source430_pr841_inputs.py': {'path': '.github/scripts/authorize_source430_pr841_inputs.py', 'bytes': 24726, 'sha256': 'df392e3723c3bb53d98b15866fc47f8ef81d519f47a3a8b2d1ff149f5de5c29f'}, '.github/scripts/build_source430_byte_evidence.py': {'path': '.github/scripts/build_source430_byte_evidence.py', 'bytes': 21663, 'sha256': 'a25dd4ddd42ead0dc5d768c89875cea1e7b09ab00d1558645444c1688761f157'}, '.github/scripts/current_emission_payload.py': {'path': '.github/scripts/current_emission_payload.py', 'bytes': 15722, 'sha256': '3fb8414523835c85c4d398c4f2a26bbe125667123d8bfc9dcb11498a558dcf63'}, '.github/scripts/source430_static_transport.py': {'path': '.github/scripts/source430_static_transport.py', 'bytes': 16524, 'sha256': '00fd444378f9806fcc39018570fae23275909fdbbd2382e1fa434195b33db473'}, '.github/scripts/stage_current_emission_ci.py': {'path': '.github/scripts/stage_current_emission_ci.py', 'bytes': 13622, 'sha256': '256a736a2d05accf38c24769fe4907e48e465d287fc58efd0a5cddca9c9cb64e'}, 'tools/compact-rust-backend/check_fixture_outputs.py': {'path': 'tools/compact-rust-backend/check_fixture_outputs.py', 'bytes': 32145, 'sha256': 'b4f58171c326735327775ccfeb9a81a79e3460e3014b140eebe0d4955677ff25'}, 'tools/compact-rust-backend/current_artifact_composite_gate.py': {'path': 'tools/compact-rust-backend/current_artifact_composite_gate.py', 'bytes': 24262, 'sha256': '22a4fdc9d6869d34ba6aaff0a477d5bb8ab3f63cc9c09c8132690e81fd36eaf6'}, 'tools/compact-rust-backend/current_artifact_gate.py': {'path': 'tools/compact-rust-backend/current_artifact_gate.py', 'bytes': 33522, 'sha256': '97a513dfe0c89db5b3bc7e08c841c4bbe9bdccadf464b82881d9d864a7c6bd2a'}, 'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py': {'path': 'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py', 'bytes': 23835, 'sha256': '550a8d4743bfc8b1e392363745cba119d57e7eb65548059f75b90852f07a60d4'}, 'tools/compact-rust-backend/current_emission_derived_gate.py': {'path': 'tools/compact-rust-backend/current_emission_derived_gate.py', 'bytes': 54156, 'sha256': 'cfe18929fbbcb6869ccb16fdca4830cfad13da056813bf34414b92190f7f09f6'}, 'tools/compact-rust-backend/current_emission_gate.py': {'path': 'tools/compact-rust-backend/current_emission_gate.py', 'bytes': 14604, 'sha256': 'abb87f25f793932cbffdaf33a03bce2a3218594e6ab6d4db6fd8a5802a3a5575'}, 'tools/compact-rust-backend/current_emission_history_bridge.py': {'path': 'tools/compact-rust-backend/current_emission_history_bridge.py', 'bytes': 32841, 'sha256': '47febf139a727da189d711d16612af004077889e70d26a206ceca5badd07bc55'}, 'tools/compact-rust-backend/current_emission_source430_gate.py': {'path': 'tools/compact-rust-backend/current_emission_source430_gate.py', 'bytes': 39112, 'sha256': '4d7624ce9027f6b044c8cd3a940c7bc1e3b8f52da90ad9713e7ecc8e2d8608b0'}, 'tools/compact-rust-backend/fixture_inventory.py': {'path': 'tools/compact-rust-backend/fixture_inventory.py', 'bytes': 27232, 'sha256': '0aeb61de4d8c978fa2f864144116c4d3c7e2628c9d63f11f54632768a120a86b'}, 'tools/compact-rust-backend/fixture_output_audit.py': {'path': 'tools/compact-rust-backend/fixture_output_audit.py', 'bytes': 7370, 'sha256': '1da653fe8e4c41c5efebd148ef0085c85a11275a2d45e3c3e6224ed0262e79b9'}, 'tools/compact-rust-backend/host_placement.py': {'path': 'tools/compact-rust-backend/host_placement.py', 'bytes': 6830, 'sha256': 'f542ec68e75964a9d404d4e0640daef4a5377c3f3078981b7d545c75103fe112'}, 'tools/compact-rust-backend/normal_unit_identity.py': {'path': 'tools/compact-rust-backend/normal_unit_identity.py', 'bytes': 9157, 'sha256': '354dea171bebd9bd920d938313b21460f5d6c648f9c397dc0ab9d471e59fb15e'}, 'tools/compact-rust-backend/parity_inventory.py': {'path': 'tools/compact-rust-backend/parity_inventory.py', 'bytes': 34308, 'sha256': 'ffdea6f796420951b579fc393646bd9baf46b7ffb17d69eaa40b90a95cfb100b'}, 'tools/compact-rust-backend/source430_hydration.py': {'path': 'tools/compact-rust-backend/source430_hydration.py', 'bytes': 48704, 'sha256': '819444746116c3a82ee0d5ceb8906bed0eac1e3074bc1b6e94fad3a9daa372d4'}, 'tools/compact-rust-backend/source430_pr841_policy.py': {'path': 'tools/compact-rust-backend/source430_pr841_policy.py', 'bytes': 9524, 'sha256': '951dca19ce6eec5d9411c0ed70a99f235c31eee35e5c5c2c86647cc326c4f373'}, 'tools/compact-rust-backend/source430_pr841_reader.py': {'path': 'tools/compact-rust-backend/source430_pr841_reader.py', 'bytes': 32928, 'sha256': '5be3c6a6cdde6dd623e50fb2a8242a30d151128e6cb025545225691a86233cc4'}, 'tools/compact-rust-backend/source430_pr841_render.py': {'path': 'tools/compact-rust-backend/source430_pr841_render.py', 'bytes': 22373, 'sha256': 'f8bdb3834abcf03bfe32b0faeac46483ea972c40d99b72828481850b94d75f76'}, 'tools/compact-rust-backend/source430_v2_evidence.py': {'path': 'tools/compact-rust-backend/source430_v2_evidence.py', 'bytes': 26381, 'sha256': '6a4273153f0915d44fba22704c8ba451419fbcd123ea855b1402708e8b11a492'}, 'tools/compact-rust-backend/source_consumer_gate.py': {'path': 'tools/compact-rust-backend/source_consumer_gate.py', 'bytes': 9000, 'sha256': '68c83a5be35f301a91d507ffc504fcebe9a13d459e8b4c72d8a7b96fe631b17f'}}
LOCAL={Path(row['path']).stem:row for row in PINS.values()}

def validate_pins(pins):
    require(type(pins)is dict and pins,'finite Code pins required')
    for path,p in pins.items():
        require(type(p)is dict and set(p)=={'path','bytes','sha256'}and p['path']==path
            and type(p['bytes'])is int and p['bytes']>0 and type(p['sha256'])is str
            and len(p['sha256'])==64 and all(c in '0123456789abcdef'for c in p['sha256']),
            'UNARMED Source430 Code pin; independent final helper review required')

class ClosedSource430:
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
    def close(self):
        for value in reversed(self.held):close_held(value)
        self.held=[]

def consume_arguments(args):
    """One finite read-only owner argv; argparse cannot reinterpret duplicates."""
    flag='--current-readable75'
    values={
        '--current-emission-schema','--fixture-source',
        '--current-emission-admission','--current-emission-admission-sha256',
        '--current-emission-v2-map','--current-emission-v2-map-sha256',
        '--current-emission-reproduction-admission',
        '--current-emission-reproduction-admission-sha256',
        '--current-emission-compiler-import-context',
        '--current-emission-source430-inputs-root',
        '--current-emission-caller-receipt-root',
        '--current-emission-caller-receipt-path',
        '--current-emission-caller-receipt-sha256',
        '--current-emission-consumer-evidence-root',
        '--rustfmt','--retain-output',
    }
    seen={};i=0
    while i<len(args):
        name=args[i]
        require(name not in seen and (name==flag or name in values),
            'duplicate/unlisted PR841 consumer argument')
        if name==flag:
            seen[name]=True;i+=1;continue
        require(i+1<len(args) and args[i+1] and not args[i+1].startswith('--'),
            'missing PR841 consumer argument value')
        seen[name]=args[i+1];i+=2
    require(set(seen)==values|{flag}
        and seen['--current-emission-schema']=='corpus-pr841-runtime120-v1'
        and seen['--fixture-source']=='current'
        and seen['--current-emission-caller-receipt-path']=='caller-receipt.json'
        and seen['--current-emission-admission']==
            'tools/compact-rust-backend/tests/current-emission-corpus-source430/admission.json'
        and seen['--current-emission-reproduction-admission']==
            'tools/compact-rust-backend/tests/current-emission-corpus-source430/reproduction.json'
        and seen['--current-emission-v2-map']==
            'tools/compact-rust-backend/tests/current-emission-corpus-source430/authority/qualification-map.json',
        'exact PR841 full75/67 owner selection required')
    for name in ('--current-emission-admission-sha256',
                 '--current-emission-reproduction-admission-sha256',
                 '--current-emission-v2-map-sha256',
                 '--current-emission-caller-receipt-sha256'):
        require(len(seen[name])==64 and all(c in '0123456789abcdef'for c in seen[name]),
            'independently authenticated PR841 digest required')
    for name in ('--current-emission-source430-inputs-root',
                 '--current-emission-caller-receipt-root',
                 '--current-emission-consumer-evidence-root',
                 '--rustfmt','--retain-output'):
        value=seen[name]
        require(value.startswith('/') and value==os.path.normpath(value),
            'canonical absolute PR841 owner path required')
    for name in ('--current-emission-source430-inputs-root',
                 '--current-emission-caller-receipt-root',
                 '--current-emission-consumer-evidence-root',
                 '--retain-output'):
        value=seen[name]
        require(value!=str(ROOT) and not value.startswith(str(ROOT)+'/'),
            'PR841 evidence and static roots must be outside checkout')
    domains=[seen[name] for name in (
        '--current-emission-source430-inputs-root',
        '--current-emission-caller-receipt-root',
        '--current-emission-consumer-evidence-root','--retain-output')]
    require(all(left!=right and not left.startswith(right+'/')
                and not right.startswith(left+'/')
                for i,left in enumerate(domains) for right in domains[i+1:]),
        'disjoint PR841 static, caller and output roots required')
    compiler=os.environ.get('COMPACTC','')
    require(compiler.startswith('/') and compiler==os.path.normpath(compiler),
        'explicit absolute Source-v2 compiler required')
    return seen

def main():
    require(len(sys.argv)>=2 and sys.argv[1] in ('hydrate','consume'),
        'fixed PR841 hydrate or full75 consume action required')
    action=sys.argv[1]
    if action=='consume':
        consume_arguments(sys.argv[2:])
    started=time.monotonic();domain=ClosedSource430()
    try:
        name=('authorize_source430_pr841_inputs' if action=='hydrate'
              else 'check_fixture_outputs')
        sys.argv=[str(ROOT/LOCAL[name]['path']),*sys.argv[2:]]
        module=importlib.import_module(name)
        result=module.main();domain.check()
    finally:domain.close()
    require(time.monotonic()-started<(600 if action=='hydrate' else 10800),
        'strict final PR841 Source430 entry deadline')
    return result

if __name__=='__main__':raise SystemExit(main())
