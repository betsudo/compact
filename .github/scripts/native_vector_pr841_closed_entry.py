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
"""Separately closed PR841 native Vector entry; PR831 Code stays immutable."""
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
SELF='.github/scripts/native_vector_pr841_closed_entry.py'
PINS={'.github/local-ci/original7/resource_ledger.py': {'path': '.github/local-ci/original7/resource_ledger.py', 'bytes': 4426, 'sha256': '7794a1b6ecdd2df5a2977069cb1df65b17d1272f9cc49bbc2b3f1a3c5619cc6b'}, '.github/scripts/assemble_source430_byte_inputs.py': {'path': '.github/scripts/assemble_source430_byte_inputs.py', 'bytes': 15852, 'sha256': 'e1412db45438e4835b22d91e8732dbcde779abdf8fb599e4653e448296362043'}, '.github/scripts/authorize_current_emission_corpus.py': {'path': '.github/scripts/authorize_current_emission_corpus.py', 'bytes': 20940, 'sha256': '27e2ec3b112843dbd995fdfc9cf017ddea1a0e1603f438c41e2db73d281e97af'}, '.github/scripts/authorize_native_vector.py': {'path': '.github/scripts/authorize_native_vector.py', 'bytes': 32647, 'sha256': '516259a258be2384fe8bc5bceb8716e3d117ccd9c2fdca0b84d9a9b55f5a6d6d'}, '.github/scripts/authorize_native_vector_pr841.py': {'path': '.github/scripts/authorize_native_vector_pr841.py', 'bytes': 25923, 'sha256': 'aeb61b8503096f9e68fc8e9e1fb25dfc92af056581cd03e8c9b1d8c28cc1f365'}, '.github/scripts/authorize_source430_pr841_inputs.py': {'path': '.github/scripts/authorize_source430_pr841_inputs.py', 'bytes': 23896, 'sha256': '242aafb16f19104f4733230143dc0812b68a9f95a8230879e09a4aca91c0d194'}, '.github/scripts/build_source430_byte_evidence.py': {'path': '.github/scripts/build_source430_byte_evidence.py', 'bytes': 21663, 'sha256': 'a25dd4ddd42ead0dc5d768c89875cea1e7b09ab00d1558645444c1688761f157'}, '.github/scripts/compiler_closure.py': {'path': '.github/scripts/compiler_closure.py', 'bytes': 25236, 'sha256': 'b3f8c20116a3e6d375dd452fc3c57a1ebcc7f93bc5f3717dd14eddc15c6b313c'}, '.github/scripts/current_emission_payload.py': {'path': '.github/scripts/current_emission_payload.py', 'bytes': 15722, 'sha256': '3fb8414523835c85c4d398c4f2a26bbe125667123d8bfc9dcb11498a558dcf63'}, '.github/scripts/current_vector_owner_staging.py': {'path': '.github/scripts/current_vector_owner_staging.py', 'bytes': 13603, 'sha256': 'ee11d2fdb68d15fb14f69bca816f48f9eb2f68a7314bea39a9376882c12a2297'}, '.github/scripts/native_vector_legacy.py': {'path': '.github/scripts/native_vector_legacy.py', 'bytes': 53563, 'sha256': '34c2ac2da22f7ac254f089f11982233edc1574a36dd0b9c17c01eb66e82e77bc'}, '.github/scripts/native_vector_pr841_authority.py': {'path': '.github/scripts/native_vector_pr841_authority.py', 'bytes': 6013, 'sha256': '50b9ec0e0c78e3046200c9dc74d7f69b5c220882aef8efb7898bdac9ba43d05d'}, '.github/scripts/native_vector_pr841_driver.py': {'path': '.github/scripts/native_vector_pr841_driver.py', 'bytes': 55727, 'sha256': '4e4d234f11eb83f1bbd0d16cd10624c01414565580598d3d15ce8f79f40e830d'}, '.github/scripts/native_vector_pr841_qualification_inputs.py': {'path': '.github/scripts/native_vector_pr841_qualification_inputs.py', 'bytes': 6360, 'sha256': '778584ea7030bbdff2f9a965b2bf4b46106db1771cf8a5b569e9f95e66bfc4f8'}, '.github/scripts/source430_pr841_transfer.py': {'path': '.github/scripts/source430_pr841_transfer.py', 'bytes': 23907, 'sha256': 'dc2a0d1bf7df792c6f99656de26084460982ef41d8e631f28c960f3cfaa03daa'}, '.github/scripts/source430_static_transport.py': {'path': '.github/scripts/source430_static_transport.py', 'bytes': 16324, 'sha256': 'ef8ba6ac0c578ddbd41a80424d2b179e4e3ff78f1bbc983b1b1c8362b5e36c54'}, '.github/scripts/stage_current_emission_ci.py': {'path': '.github/scripts/stage_current_emission_ci.py', 'bytes': 13622, 'sha256': '256a736a2d05accf38c24769fe4907e48e465d287fc58efd0a5cddca9c9cb64e'}, 'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns.py': {'path': 'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns.py', 'bytes': 28906, 'sha256': '72a5aae26470e2d2f379f5ae8d48f63e075053b818371a35226a135bb27a350f'}, 'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns_proof.py': {'path': 'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns_proof.py', 'bytes': 28658, 'sha256': 'e0e2b093804afc9a828aa2787b5a47545e4551a51e79024d81b0565d7f97c0ae'}, 'tools/compact-rust-backend/check_fixture_outputs.py': {'path': 'tools/compact-rust-backend/check_fixture_outputs.py', 'bytes': 32145, 'sha256': 'b4f58171c326735327775ccfeb9a81a79e3460e3014b140eebe0d4955677ff25'}, 'tools/compact-rust-backend/check_stateful_product_vector_widening.py': {'path': 'tools/compact-rust-backend/check_stateful_product_vector_widening.py', 'bytes': 32171, 'sha256': '6d36e81998cc9acaadc583a9e18db6b7095626d5caef91f8d8b5813b669a3559'}, 'tools/compact-rust-backend/check_stateful_product_vector_widening_proof.py': {'path': 'tools/compact-rust-backend/check_stateful_product_vector_widening_proof.py', 'bytes': 28816, 'sha256': '5d999be51918e7de2cd327c8f064e7cc186ac5bdc56f544679a009ed2303c079'}, 'tools/compact-rust-backend/current_artifact_composite_gate.py': {'path': 'tools/compact-rust-backend/current_artifact_composite_gate.py', 'bytes': 24262, 'sha256': '22a4fdc9d6869d34ba6aaff0a477d5bb8ab3f63cc9c09c8132690e81fd36eaf6'}, 'tools/compact-rust-backend/current_artifact_gate.py': {'path': 'tools/compact-rust-backend/current_artifact_gate.py', 'bytes': 33522, 'sha256': '97a513dfe0c89db5b3bc7e08c841c4bbe9bdccadf464b82881d9d864a7c6bd2a'}, 'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py': {'path': 'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py', 'bytes': 23835, 'sha256': '550a8d4743bfc8b1e392363745cba119d57e7eb65548059f75b90852f07a60d4'}, 'tools/compact-rust-backend/current_emission_derived_gate.py': {'path': 'tools/compact-rust-backend/current_emission_derived_gate.py', 'bytes': 54156, 'sha256': 'cfe18929fbbcb6869ccb16fdca4830cfad13da056813bf34414b92190f7f09f6'}, 'tools/compact-rust-backend/current_emission_gate.py': {'path': 'tools/compact-rust-backend/current_emission_gate.py', 'bytes': 14604, 'sha256': 'abb87f25f793932cbffdaf33a03bce2a3218594e6ab6d4db6fd8a5802a3a5575'}, 'tools/compact-rust-backend/current_emission_history_bridge.py': {'path': 'tools/compact-rust-backend/current_emission_history_bridge.py', 'bytes': 32841, 'sha256': '47febf139a727da189d711d16612af004077889e70d26a206ceca5badd07bc55'}, 'tools/compact-rust-backend/current_emission_source430_gate.py': {'path': 'tools/compact-rust-backend/current_emission_source430_gate.py', 'bytes': 39112, 'sha256': '4d7624ce9027f6b044c8cd3a940c7bc1e3b8f52da90ad9713e7ecc8e2d8608b0'}, 'tools/compact-rust-backend/current_readable_raw.py': {'path': 'tools/compact-rust-backend/current_readable_raw.py', 'bytes': 26937, 'sha256': 'b0ced0859143d4e1f77948b852a0aa248b1865eb11788e991246cff490897928'}, 'tools/compact-rust-backend/current_readable_raw_proof_runtime120.py': {'path': 'tools/compact-rust-backend/current_readable_raw_proof_runtime120.py', 'bytes': 23204, 'sha256': 'fb23cc9e8db79493ade9fb6c2a5116ae3125908cccfe1bf0655d4f1b751e7b68'}, 'tools/compact-rust-backend/current_readable_raw_runtime_data.py': {'path': 'tools/compact-rust-backend/current_readable_raw_runtime_data.py', 'bytes': 11095, 'sha256': '6707bbc2ebe9d1e49db7cac9b23a07f2938499f72e0f3de95989e08f998ddf87'}, 'tools/compact-rust-backend/current_readable_raw_runtime_successor.py': {'path': 'tools/compact-rust-backend/current_readable_raw_runtime_successor.py', 'bytes': 7419, 'sha256': '64889ea348cea9de26ff3e405b7439b90e2081b04806d2ad29db492b185b0670'}, 'tools/compact-rust-backend/current_readable_raw_runtime_view.py': {'path': 'tools/compact-rust-backend/current_readable_raw_runtime_view.py', 'bytes': 10285, 'sha256': '8b4ccf52e080a47294c19de8af762ffedc1303bcbb1d4b3d034cf4677a5b4b92'}, 'tools/compact-rust-backend/current_readable_raw_v3_selector.py': {'path': 'tools/compact-rust-backend/current_readable_raw_v3_selector.py', 'bytes': 13446, 'sha256': '3a47072b07f2a5692afad2f64a074496a330473101ea6d5a54a2d0439061c2bd'}, 'tools/compact-rust-backend/current_strict_sources.py': {'path': 'tools/compact-rust-backend/current_strict_sources.py', 'bytes': 5879, 'sha256': '70d821599713c9f3e47455d0cabd60098d8ec35f5872aaf50a7aedac5f3686d1'}, 'tools/compact-rust-backend/current_vector_family_sources.py': {'path': 'tools/compact-rust-backend/current_vector_family_sources.py', 'bytes': 24549, 'sha256': '120a24b5880a97bd2a1b10774c2e6d200067b103161eb94e1679080cb110fb83'}, 'tools/compact-rust-backend/current_vector_pr841_family_sources.py': {'path': 'tools/compact-rust-backend/current_vector_pr841_family_sources.py', 'bytes': 25154, 'sha256': '858159fa713b09b77482ffd2bb894e90faea531ee35264dd189b2eb246691ac4'}, 'tools/compact-rust-backend/current_vector_pr841_qualification.py': {'path': 'tools/compact-rust-backend/current_vector_pr841_qualification.py', 'bytes': 28367, 'sha256': '6a26ba5ee966c515e2740db9896a59867ab06dc4450dc2137b615c34ec6df8f3'}, 'tools/compact-rust-backend/current_vector_qualification.py': {'path': 'tools/compact-rust-backend/current_vector_qualification.py', 'bytes': 69895, 'sha256': '6f2d9a25aaf80c434634f62f515c12af9c472753335bfa431104eb2a6b6d5da2'}, 'tools/compact-rust-backend/current_vector_refusals.py': {'path': 'tools/compact-rust-backend/current_vector_refusals.py', 'bytes': 13272, 'sha256': '6616575bdcc714e38357340dd7ef539eb2e4738405b8d1950ca3bc489beb5d4f'}, 'tools/compact-rust-backend/fixture_inventory.py': {'path': 'tools/compact-rust-backend/fixture_inventory.py', 'bytes': 27232, 'sha256': '0aeb61de4d8c978fa2f864144116c4d3c7e2628c9d63f11f54632768a120a86b'}, 'tools/compact-rust-backend/fixture_output_audit.py': {'path': 'tools/compact-rust-backend/fixture_output_audit.py', 'bytes': 7370, 'sha256': '1da653fe8e4c41c5efebd148ef0085c85a11275a2d45e3c3e6224ed0262e79b9'}, 'tools/compact-rust-backend/host_placement.py': {'path': 'tools/compact-rust-backend/host_placement.py', 'bytes': 6830, 'sha256': 'f542ec68e75964a9d404d4e0640daef4a5377c3f3078981b7d545c75103fe112'}, 'tools/compact-rust-backend/normal_unit_identity.py': {'path': 'tools/compact-rust-backend/normal_unit_identity.py', 'bytes': 9157, 'sha256': '354dea171bebd9bd920d938313b21460f5d6c648f9c397dc0ab9d471e59fb15e'}, 'tools/compact-rust-backend/parity_inventory.py': {'path': 'tools/compact-rust-backend/parity_inventory.py', 'bytes': 34308, 'sha256': 'ffdea6f796420951b579fc393646bd9baf46b7ffb17d69eaa40b90a95cfb100b'}, 'tools/compact-rust-backend/record_compiler_recipe.py': {'path': 'tools/compact-rust-backend/record_compiler_recipe.py', 'bytes': 6104, 'sha256': '0c7903a984f2eed1cc585ef2a9ba5cb67fa5a7fd0ea0a2f22027edc614d0c2a8'}, 'tools/compact-rust-backend/scope76_current_context.py': {'path': 'tools/compact-rust-backend/scope76_current_context.py', 'bytes': 18437, 'sha256': 'd4824da00e1a705d31f9cdec4025221ac436340164684dbb1559e2f16c46decc'}, 'tools/compact-rust-backend/source430_hydration.py': {'path': 'tools/compact-rust-backend/source430_hydration.py', 'bytes': 48704, 'sha256': '819444746116c3a82ee0d5ceb8906bed0eac1e3074bc1b6e94fad3a9daa372d4'}, 'tools/compact-rust-backend/source430_pr841_policy.py': {'path': 'tools/compact-rust-backend/source430_pr841_policy.py', 'bytes': 9524, 'sha256': '951dca19ce6eec5d9411c0ed70a99f235c31eee35e5c5c2c86647cc326c4f373'}, 'tools/compact-rust-backend/source430_pr841_reader.py': {'path': 'tools/compact-rust-backend/source430_pr841_reader.py', 'bytes': 32928, 'sha256': '5be3c6a6cdde6dd623e50fb2a8242a30d151128e6cb025545225691a86233cc4'}, 'tools/compact-rust-backend/source430_pr841_render.py': {'path': 'tools/compact-rust-backend/source430_pr841_render.py', 'bytes': 22373, 'sha256': 'f8bdb3834abcf03bfe32b0faeac46483ea972c40d99b72828481850b94d75f76'}, 'tools/compact-rust-backend/source430_v2_evidence.py': {'path': 'tools/compact-rust-backend/source430_v2_evidence.py', 'bytes': 26381, 'sha256': '6a4273153f0915d44fba22704c8ba451419fbcd123ea855b1402708e8b11a492'}, 'tools/compact-rust-backend/source_consumer_gate.py': {'path': 'tools/compact-rust-backend/source_consumer_gate.py', 'bytes': 9000, 'sha256': '68c83a5be35f301a91d507ffc504fcebe9a13d459e8b4c72d8a7b96fe631b17f'}, 'tools/compact-rust-backend/tests/direct_stateful_vector_literal_returns/capture.mjs': {'path': 'tools/compact-rust-backend/tests/direct_stateful_vector_literal_returns/capture.mjs', 'bytes': 9008, 'sha256': 'd2f03090643efc8d78f6dbcc143debd79d63690f40fb98b28127a4ed84fe155f'}, 'tools/compact-rust-backend/tests/stateful_product_vector_widening/capture.mjs': {'path': 'tools/compact-rust-backend/tests/stateful_product_vector_widening/capture.mjs', 'bytes': 9961, 'sha256': '8c00a359ea3cb242077028ec4d62e523e8031f2f6be6c6ca1759b193248400bb'}, 'tools/compact-rust-backend/tests/vector-family-current/legacy-harness/prepare_legacy_harness.py': {'path': 'tools/compact-rust-backend/tests/vector-family-current/legacy-harness/prepare_legacy_harness.py', 'bytes': 10065, 'sha256': 'ff8d7cf27446740abefc2e52992668158c762e4671223f487505f6b467f5be7c'}}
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
    require(len(sys.argv)>=2 and sys.argv[1]in('run','completed','record','issue','check','raw-inspect'),
            'fixed PR841 native Vector action required')
    action=sys.argv[1]
    if action=='raw-inspect':require(len(sys.argv)==2,'RAW inspection takes no extra arguments')
    started=time.monotonic();domain=ClosedVector()
    try:
        name=('current_readable_raw_proof_runtime120' if action=='raw-inspect'
              else 'authorize_native_vector_pr841' if action in ('run','completed')
              else 'current_vector_pr841_qualification')
        require(name in LOCAL,'closed PR841 action Code unavailable')
        module=importlib.import_module(name)
        if action=='raw-inspect':
            print(json.dumps(module.inspect_authority(),sort_keys=True))
            result=0
        else:
            sys.argv=[str(ROOT/LOCAL[name]['path']),*sys.argv[1:]]
            result=module.main()
        domain.check()
    finally:domain.close()
    limit=1800 if action=='run' else 1200 if action=='issue' else 600
    require(time.monotonic()-started<limit,'strict final Vector entry deadline')
    return result

if __name__=='__main__':raise SystemExit(main())
