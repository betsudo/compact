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
"""Public hosted-x86 Python/tool metadata only; no entry/auth/hydrate/build."""
import sys
f=sys.flags
assert f.isolated==1 and f.no_site==1 and f.ignore_environment==1 and f.no_user_site==1 and f.safe_path and f.dont_write_bytecode==1 and f.optimize==0
import os,stat,hashlib,json,sysconfig,time,shutil
assert sys.platform=='linux' and os.uname().machine=='x86_64' and os.getuid()!=0
START=time.monotonic()

def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def data(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def stamp(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def metadata(path):
 s=os.lstat(path);out=dict(path=path,seal9=stamp(s))
 if stat.S_ISLNK(s.st_mode):out['linkTarget']=os.readlink(path)
 return out

def bodypin(path):
 need(path==os.path.realpath(path),'canonical inventory file required')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size<=256*1024**2,'bounded ordinary inventory file');h=hashlib.sha256();size=0
  while True:
   b=os.read(fd,1048576)
   if not b:break
   h.update(b);size+=len(b)
  z=os.fstat(fd);need(stamp(a)==stamp(z)==stamp(os.lstat(path)) and size==z.st_size,'inventory file changed')
  return dict(path=path,bytes=size,sha256=h.hexdigest(),seal9=stamp(z))
 finally:os.close(fd)

def selected_tool_pin(path):
 real=os.path.realpath(path);before=os.lstat(real)
 need(stat.S_ISREG(before.st_mode),'selected tool must resolve to an ordinary file')
 pin=bodypin(real)
 need(stamp(before)==pin['seal9'],'selected tool rebound before body read')
 fd=os.open(real,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  need(stamp(os.fstat(fd))==pin['seal9'],'selected tool rebound before ELF read')
  header=os.read(fd,64)
  need(stamp(os.fstat(fd))==pin['seal9']==stamp(os.lstat(real)),'selected tool changed during ELF read')
 finally:os.close(fd)
 elf=header.startswith(b'\x7fELF') and len(header)>=20
 pin.update(mode=stat.S_IMODE(before.st_mode),uid=before.st_uid,gid=before.st_gid,
  header64Hex=header.hex(),elfClass=header[4] if elf else None,
  elfEndian=header[5] if elf else None,elfMachine=int.from_bytes(header[18:20],'little') if elf and header[5]==1 else None)
 return pin

def selected_tool_inventory(environment):
 # Only these three public values are collected, never a full environment.
 public={name:environment.get(name) for name in ('PATH','CARGO_HOME','RUSTUP_HOME')}
 for value in public.values():need(value is None or isinstance(value,str) and len(value)<=16384,'bounded public tool environment')
 need(public['PATH'] is not None and len(public['PATH'].split(os.pathsep))<=128,'bounded explicit tool PATH required')
 roles={};total=0
 for name in ('rustc','cargo','node','nix','git'):
  invoked=shutil.which(name,path=public['PATH'])
  if invoked is None:
   roles[name]=dict(status='MISSING',reason='not installed or executable on selected PATH');continue
  need(os.path.isabs(invoked),'absolute selected tool lookup required')
  literal=metadata(invoked);pin=selected_tool_pin(invoked);total+=pin['bytes']
  need(total<=1024**3,'selected tool aggregate1GiB cap')
  roles[name]=dict(status='OBSERVED',invoked=invoked,literal=literal,physical=pin,
   nativeX64ELFShape=(pin['elfClass']==2 and pin['elfEndian']==1 and pin['elfMachine']==62),
   rustupProxy=(name in ('rustc','cargo') and os.path.basename(pin['path'])=='rustup'))
 home=public['RUSTUP_HOME']
 expected=os.path.join(home,'toolchains/1.99.0-x86_64-unknown-linux-gnu/bin') if home else None
 return dict(scope='SELECTED_PUBLIC_TOOL_METADATA_ONLY',qualified=False,environment=public,roles=roles,
  rust199DirectPathsSelected=bool(expected and all(roles[n]['status']=='OBSERVED' and
   roles[n]['physical']['path']==os.path.join(expected,n) for n in ('rustc','cargo'))),
  limits=dict(maxPerFileBytes=256*1024**2,maxAggregateBytes=1024**3,maxEnvironmentChars=16384),
  limitations=['No tool is executed; ELF header is not a version or native service attestation.',
   'Missing roles and rustup proxies are observations, not Rust1.99/Nix eligibility waivers.',
   'No library/toolchain closure is inferred from executable-only pins; Root authenticates a later complete software roster.'])

def selected_tools_final(value):
 for name,row in value['roles'].items():
  invoked=shutil.which(name,path=value['environment']['PATH'])
  if row['status']=='MISSING':need(invoked is None,'missing selected tool appeared');continue
  need(invoked==row['invoked'] and metadata(invoked)==row['literal'],'selected tool resolution changed')
  need(selected_tool_pin(invoked)==row['physical'],'selected tool body/state changed')

def ancestors(path):
 out=[];current='/'
 out.append(metadata(current))
 for component in path.split('/')[1:]:
  current=os.path.join(current,component)
  if not os.path.lexists(current):out.append(dict(path=current,absent=True));break
  out.append(metadata(current))
 return out

mounts=[]
for line in open('/proc/self/mountinfo',encoding='utf-8'):
 left,right=line.rstrip().split(' - ',1);a=left.split();mounts.append(dict(mountPoint=a[4],options=a[5].split(','),filesystem=right.split()[0]))
def backing(path):
 candidates=[x for x in mounts if path==x['mountPoint'] or path.startswith(x['mountPoint'].rstrip('/')+'/')]
 return max(candidates,key=lambda x:len(x['mountPoint']))
# Hosted root filesystems may be writable by root. Record facts; do not claim
# immutable-image or kernel network isolation from this public metadata script.

exe=os.path.realpath(sys.executable)
need(exe==sys.executable==os.environ.get('CURRENT75_NATIVE_INVENTORY_PYTHON') and exe.startswith('/usr/bin/python3.'),'securely selected literal canonical system Python')
need(os.path.realpath('/usr/bin/python3')==exe,'literal system Python target changed')
literal_python=metadata('/usr/bin/python3');executable=bodypin(exe)
need(executable['seal9'][2]==0 and not executable['seal9'][4]&0o022,'root-owned system Python required')
paths=sysconfig.get_paths();roots=sorted(set(os.path.realpath(paths[k]) for k in ('stdlib','platstdlib')))
initial=[]
for path in sys.path:
 need(path.startswith('/') and path==os.path.normpath(path),'absolute isolated initial path')
 initial.append(dict(path=path,ancestors=ancestors(path),backing=backing(path)))
for path in [exe,*roots,*sys.path]:need(path.startswith('/') and path==os.path.normpath(path),'canonical absolute Python domain')

# Full public stdlib/cache/extension tree is streamed into one canonical roster
# digest; stdout retains summaries and extension bodies, never an unbounded list.
tree_summaries=[];extensions=[];all_bytes=0;all_files=0;all_dirs=0
for root in roots:
 roster=hashlib.sha256();count=0;dirs_count=0;bytes_count=0;caches=0;aliases=[];mutable=[]
 for here,dirs,files in os.walk(root,followlinks=False):
  need(time.monotonic()-START<=120,'inventory120s cooperative deadline')
  dirs.sort();files.sort();all_dirs+=1;dirs_count+=1;need(all_dirs<=20000,'stdlib directory-count cap')
  for name in ['.',*dirs,*files]:
   need(time.monotonic()-START<=120,'inventory120s cooperative deadline')
   path=here if name=='.' else os.path.join(here,name);s=os.lstat(path);row=dict(path=os.path.relpath(path,root),seal9=stamp(s))
   if stat.S_ISLNK(s.st_mode):
    row['linkTarget']=os.readlink(path);aliases.append(row)
    if name in dirs:dirs.remove(name)
   elif stat.S_ISREG(s.st_mode):
    pin=bodypin(os.path.realpath(path));row.update(bytes=pin['bytes'],sha256=pin['sha256']);bytes_count+=pin['bytes'];all_bytes+=pin['bytes'];count+=1;all_files+=1
    need(all_files<=50000 and all_bytes<=512*1024**2,'stdlib file/body aggregate cap')
    if '/__pycache__/' in path or path.endswith('.pyc'):caches+=1
    if path.endswith(('.so','.dylib','.pyd')):extensions.append(pin)
   else:need(stat.S_ISDIR(s.st_mode),'unexpected special stdlib role')
   if s.st_uid!=0 or s.st_mode&0o022:mutable.append(row)
   need(len(aliases)<=128 and len(mutable)<=128,'stdlib anomaly evidence cap');roster.update(data(row))
 tree_summaries.append(dict(root=root,files=count,directories=dirs_count,bodyBytes=bytes_count,cacheFiles=caches,
   canonicalStreamSHA256=roster.hexdigest(),aliases=aliases,nonRootOrWritable=mutable))

mapped=[];seen=set()
for line in open('/proc/self/maps',encoding='utf-8'):
 a=line.split(None,5)
 if len(a)!=6 or not a[5].startswith('/'):continue
 path=a[5].strip();need(not path.endswith(' (deleted)'),'deleted mapped executable/library role')
 real=os.path.realpath(path)
 if real in seen:continue
 seen.add(real);need(real.startswith(('/usr/','/lib/','/lib64/','/opt/')),'mapped library outside finite public system domains')
 mapped.append(bodypin(real))
need(len(mapped)<=128,'mapped library roster cap')
configuration={name:sysconfig.get_config_var(name) for name in ('SOABI','EXT_SUFFIX','PY_ENABLE_SHARED','LDLIBRARY','LIBDIR','LIBPL','MULTIARCH','CONFIG_ARGS')}
config_files=[]
for name in [os.path.join(sys.prefix,'pyvenv.cfg'),os.path.join(os.path.dirname(exe),'pyvenv.cfg'),exe+'._pth',os.path.join(os.path.dirname(exe),'python._pth')]:
 config_files.append(bodypin(os.path.realpath(name)) if os.path.isfile(name) else dict(path=name,absent=not os.path.lexists(name)))
# Literal tool-role metadata, not tool execution. An alias/size/ownership issue
# is reported as an incompatible candidate role, never an eligibility waiver.
tools={}
for name in ('git','gpg','gpgv'):
 path='/usr/bin/'+name;literal=metadata(path);real=os.path.realpath(path);pin=bodypin(real);s=pin['seal9']
 tools[name]=dict(literal=literal,canonical=pin,ancestors=ancestors(real),
  callerRoleShape=(real==path and stat.S_ISREG(s[4]) and s[2]==0 and s[5]==1 and not s[4]&0o022 and 0<s[6]<=16*1024**2))
selected_tools=selected_tool_inventory(os.environ)
need(metadata('/usr/bin/python3')==literal_python and bodypin(exe)==executable,'Python target/body changed during inventory')
context_names=('GITHUB_ACTIONS','GITHUB_REPOSITORY','GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_JOB','GITHUB_EVENT_NAME','GITHUB_WORKFLOW_REF','GITHUB_REF','RUNNER_OS','RUNNER_ARCH','ImageOS','ImageVersion')
context={name:os.environ.get(name) for name in context_names}
need(context['GITHUB_ACTIONS']=='true' and context['GITHUB_EVENT_NAME']=='workflow_dispatch' and context['RUNNER_OS']=='Linux' and context['RUNNER_ARCH']=='X64','real manual hosted context only')
report=dict(schema='hosted-x86-public-python-tool-inventory/v1',scope='PUBLIC_METADATA_CAPTURE_ONLY',inventoryComplete=True,
 qualified=False,productionCompatible=None,entryDispatched=False,authorizationDispatched=False,hydrationDispatched=False,delegationIssued=False,
 uid=os.getuid(),gid=os.getgid(),platform=sys.platform,machine=os.uname().machine,context=context,
 version=sys.version,implementation=sys.implementation.name,executableLiteral=sys.executable,literalPython=literal_python,literalAncestors=ancestors(sys.executable),
 canonicalExecutable=executable,basePrefix=sys.base_prefix,prefix=sys.prefix,execPrefix=sys.exec_prefix,paths=paths,
 flags=dict(isolated=f.isolated,noSite=f.no_site,ignoreEnvironment=f.ignore_environment,noUserSite=f.no_user_site,safePath=f.safe_path,bytecodeOff=f.dont_write_bytecode,optimize=f.optimize),
 initialSearch=initial,stdlibTrees=tree_summaries,extensionFiles=extensions,mappedPublicLibraries=mapped,configuration=configuration,configurationFiles=config_files,
 tools=tools,selectedToolInventory=selected_tools,collectorSource=bodypin(os.path.realpath(__file__)),elapsedSeconds=time.monotonic()-START,
 platformBasis='Root must authenticate hosted run/attempt/issuer/runner image and inspect these physical facts. Root filesystem may be writable by privileged administrator; no immutable-image or no-sudo assertion.',
 mounts=mounts,limits=dict(maxFiles=50000,maxBodyBytes=512*1024**2,maxDirectories=20000,cooperativeSeconds=120),
 limitations=['Metadata only; no production Python policy, delegation or native current75 result.',
 'No target code/entry/AST harness/compiler/Nix/Cargo/SDK/proof commands or candidate module imports.',
 'No socket/network calls by collector. Checkout and authenticated artifact upload use normal GitHub service network; no kernel network-denial claim.',
 'Portable body/config values may inform a later policy. Device/inode/time values are observations, not cross-run identities.',
 'A future run must match exact admitted Python version/body/config/search flags and actual platform; hosted image updates can require a new Root signature.'])
need(time.monotonic()-START<=120,'inventory120s cooperative deadline')
selected_tools_final(selected_tools)
raw=data(report);need(len(raw)<=900000,'inventory stdout cap');sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
selected_tools_final(selected_tools)
need(time.monotonic()-START<=120,'inventory120s final stdout deadline')
