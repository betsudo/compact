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

"""Physical AMD64 tools inventory; run only inside the owned preparation container."""
import hashlib,inspect,json,os,platform,re,shutil,stat,subprocess,sys,tarfile,tomllib
from pathlib import Path
assert sys.platform=='linux' and platform.machine()=='x86_64' and sys.version_info>=(3,13)
assert 'filter' in inspect.signature(tarfile.TarFile.extractall).parameters
versions={}
def command(label,args):
 r=subprocess.run(args,capture_output=True,text=True,timeout=15);assert r.returncode==0,(label,r.stderr);versions[label]=dict(command=args,stdout=r.stdout,stderr=r.stderr);return r.stdout.strip()
assert command('rustc',['rustc','--version']).startswith('rustc 1.99.0 ')
assert command('cargo',['cargo','--version']).startswith('cargo 1.99.0 ')
command('rustup',['rustup','show','active-toolchain']);command('python',['python3','--version']);command('cc',['cc','--version']);command('packages',['dpkg-query','-W'])
root=Path(command('sysroot',['rustc','--print','sysroot'])).resolve(strict=True)
assert root==Path('/usr/local/rustup/toolchains/1.99.0-x86_64-unknown-linux-gnu')
roles={};names={}
def add(label,path):
 p=Path(path).resolve(strict=True);assert p.is_file();names[label]=str(p)
 with p.open('rb') as f:roles[str(p)]=hashlib.file_digest(f,'sha256').hexdigest()
 return p
for n in ['cargo','rustc']:add(n,root/'bin'/n)
formatter=add('rustfmt',root/'bin/rustfmt');command('rustfmt',[str(formatter),'--version'])
for n in ['rustup','cc','ar','as']:add(n,shutil.which(n))
add('python',sys.executable)
for n in ['cc1','collect2','ld']:
 value=command(n,['cc','-print-prog-name='+n]);add(n,value if '/' in value else shutil.which(value))
for i,p in enumerate(list(roles)):
 r=subprocess.run(['ldd',p],capture_output=True,text=True,timeout=15);assert r.returncode in(0,1)
 versions['ldd-'+str(i)]=dict(command=['ldd',p],exit=r.returncode,stdout=r.stdout,stderr=r.stderr)
 for name in re.findall(r'(/[^\s()]+)',r.stdout):
  q=Path(name)
  if q.is_file() and root not in q.resolve().parents:add('shared:'+str(q),q)
rows=[]
for area in [root/'bin',root/'lib']:
 for p in sorted([area,*area.rglob('*')]):
  st=p.lstat();row=dict(path=str(p),mode=stat.S_IMODE(st.st_mode),kind='link'if p.is_symlink()else'file'if p.is_file()else'dir')
  if p.is_symlink():row['link']=os.readlink(p)
  if p.is_file():
   row['bytes']=p.stat().st_size
   with p.open('rb') as f:row['sha256']=hashlib.file_digest(f,'sha256').hexdigest()
  rows.append(row)
print(json.dumps(dict(image=sys.argv[1],ready=True,platform=dict(system=sys.platform,machine=platform.machine()),toolRoles=roles,roleNames=names,versions=versions,toolchainRoot=str(root),toolchainInventory=rows,secureTarFilter=True),sort_keys=True))
