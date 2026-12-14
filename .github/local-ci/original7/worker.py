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

"""Two original consumer crates/seven unchanged tests; no Compact compiler or proof."""
if not __debug__: raise RuntimeError('Assertions required')
import copy,hashlib,json,os,re,shutil,signal,stat,subprocess,sys,time,tomllib,traceback
from pathlib import Path
C=Path('/control');S=Path('/scratch/source');O=Path('/scratch/outputs');T=Path('/scratch/target');R=Path('/results')
plan=json.loads((C/'plan.json').read_bytes());bound=json.loads((R/'bound-inputs.json').read_bytes());F='original7';OWNER=bound['owner'];owners=plan['owners'];frozen_locks={}
assert os.geteuid()==501 and F=='original7'and not T.exists();T.mkdir();deadline=min(time.time()+900,bound['deadlineUnix']);steps=[];error=None;status='FAILED';metadata=None
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(n,x):(R/n).write_text(json.dumps(x,indent=2)+'\n')
def inventory(root):
 result={}
 for p in [root,*sorted(root.rglob('*'))]:
  m=p.lstat();row={'mode':stat.S_IMODE(m.st_mode)}
  if stat.S_ISLNK(m.st_mode):row.update(link=os.readlink(p),targetSHA256=sha(p)if p.is_file()else None)
  elif stat.S_ISREG(m.st_mode):row.update(bytes=m.st_size,sha256=sha(p))
  else:assert stat.S_ISDIR(m.st_mode);row['directory']=True
  result[str(p.relative_to(root))]=row
 return result
def size(root,live=False):
 total=0
 for p in root.rglob('*'):
  try:m=p.lstat()
  except FileNotFoundError:
   if live:continue
   raise
  if stat.S_ISREG(m.st_mode):total+=m.st_size
 return total
def ledger(label,args):
 q=subprocess.run([sys.executable,'-B',str(C/'resource_ledger.py'),'--owner',OWNER,'--ledger-dir',str(R/'iteration-resources'),*args],capture_output=True,timeout=10)
 (R/(label+'.stdout')).write_bytes(q.stdout);(R/(label+'.stderr')).write_bytes(q.stderr);assert q.returncode==0
for root in(T,O):ledger(root.name+'-add',['add','--kind','target','--path',str(root)])
for key in os.environ:
 assert not(key.startswith('COMPACT_')and(key.endswith('_GENERATED')or key.endswith('_TS'))),'inherited SDK/oracle selection'
for key in ['RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER']:assert not os.environ.get(key)
for path,hs in json.loads((C/'tool-roles.json').read_bytes()).items():assert sha(Path(path))==hs
toolchain=Path(plan['tools']['toolchainRoot'])
software_before={str(q):inventory(q)for q in[toolchain/'bin',toolchain/'lib']}
lock_paths={str(Path(o['directory'])/'Cargo.lock')for o in owners}
def protected_source():return {k:v for k,v in inventory(S).items()if k not in lock_paths}
protected_before={str(S):protected_source()};save('protected-before.json',protected_before);save('software-before.json',software_before)
def guards():
 assert protected_before=={str(S):protected_source()}
 for path,digest in frozen_locks.items():assert sha(Path(path))==digest
 assert software_before=={str(q):inventory(q)for q in[toolchain/'bin',toolchain/'lib']}
 for path,hs in json.loads((C/'tool-roles.json').read_bytes()).items():assert sha(Path(path))==hs
# Exact previously Source-reviewed private writable-parent / read-only crate-target setup.
exec(compile((C/'cache_preparation.py').read_text(),str(C/'cache_preparation.py'),'exec'))
env=dict(os.environ,CARGO_HOME=str(home),CARGO_TARGET_DIR=str(T),RUSTUP_TOOLCHAIN='1.99.0',CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',CARGO_PROFILE_TEST_DEBUG='0',CARGO_CACHE_AUTO_CLEAN_FREQUENCY='never',CARGO_NET_OFFLINE='true',HOME='/scratch/home',TMPDIR='/scratch/tmp',PYTHONDONTWRITEBYTECODE='1')
env.pop('LD_LIBRARY_PATH',None)
def limits():
 assert time.time()<deadline,'worker900 deadline'
 assert shutil.disk_usage(T).free>=30*2**30,'user live30GiB floor'
 values={'targetBytes':size(T),'outputBytes':size(O),'privateCargoHomeBytes':size(home)}
 assert values['targetBytes']<=2952790016 and values['outputBytes']<=512*2**20 and values['privateCargoHomeBytes']<=128*2**20
 assert time.time()<deadline;return values
def drain(p):
 try:os.killpg(p.pid,signal.SIGTERM)
 except ProcessLookupError:pass
 end=time.monotonic()+2
 while time.monotonic()<end:
  try:os.killpg(p.pid,0)
  except ProcessLookupError:break
  time.sleep(.05)
 try:os.killpg(p.pid,signal.SIGKILL)
 except ProcessLookupError:pass
 p.wait(timeout=5);end=time.monotonic()+2
 while time.monotonic()<end:
  try:os.killpg(p.pid,0)
  except ProcessLookupError:return
  time.sleep(.05)
 raise RuntimeError('owned process group did not drain')
def run(label,argv,seconds=300,allowed=(0,)):
 guards();start=time.time();limit=min(seconds,deadline-time.time()-40);assert limit>0;p=None;reason=None;out=R/(label+'.stdout');err=R/(label+'.stderr')
 try:
  with out.open('xb')as o,err.open('xb')as e:
   p=subprocess.Popen([str(x)for x in argv],cwd=S,env=env,stdout=o,stderr=e,start_new_session=True);nextscan=0
   while p.poll()is None:
    now=time.time()
    if now-start>=limit:reason='command/global deadline'
    if out.stat().st_size+err.stat().st_size>64*2**20:reason='stdio64MiB'
    if now>=nextscan:
     if shutil.disk_usage(T).free<30*2**30:reason='user live30GiB floor'
     if size(T,True)>2952790016 or size(O,True)>512*2**20 or size(home,True)>128*2**20:reason='target/output/cache cap'
     nextscan=now+5
    if reason:break
    time.sleep(.25)
 finally:
  if p is not None:drain(p)
 if time.time()-start>=limit:reason='strict final command/global deadline'
 assert out.stat().st_size+err.stat().st_size<=64*2**20;limits();assert linked_sources()==linked_before
 row={'label':label,'argv':[str(x)for x in argv],'cwd':str(S),'exit':p.returncode,'seconds':time.time()-start,'reason':reason,'stdoutSHA256':sha(out),'stderrSHA256':sha(err)};steps.append(row);save('steps.json',steps)
 guards();assert reason is None and p.returncode in allowed,label
 return out.read_text(),err.read_text(),p.returncode
metadata_domains=[];test_names=[];artifacts=[]
def externals(text):
 out={}
 for x in tomllib.loads(text)['package']:
  if x.get('source'):
   key=(x['name'],x['version'],x['source']);assert key not in out;out[key]=x.get('checksum')
 return out
rootlocked=externals((S/'Cargo.lock').read_text())
def retain_artifacts(label,text,owner,normal):
 selected=[]
 for line in text.splitlines():
  try:item=json.loads(line)
  except json.JSONDecodeError:continue
  if item.get('reason')!='compiler-artifact'or item.get('package_id')!=owner['packageId']:continue
  if normal:
   if item['target']['src_path']!=str(S/owner['directory']/'current_fixture.rs')or item['profile']['test']:continue
   paths=[Path(p)for p in item['filenames']]
  else:
   if not item['profile']['test']or not item.get('executable'):continue
   paths=[Path(item['executable'])]
  copies=[]
  for p in paths:
   assert p.is_relative_to(T)and p.resolve(strict=True)==p and stat.S_ISREG(p.lstat().st_mode);dest=O/'artifacts'/label/p.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);assert sha(dest)==sha(p);copies.append(dict(original=str(p),retained=str(dest),bytes=p.stat().st_size,sha256=sha(p)))
  selected.append(dict(cargoMessage=item,copies=copies))
 assert selected;artifacts.extend(selected);save('retained-artifacts.json',artifacts)
try:
 for name in ['rustc','cargo']:run(name+'-version',[name,'--version'],20)
 for o in owners:
  key=o['key'];root=S/o['directory'];manifest=root/'Cargo.toml';lock=root/'Cargo.lock';base=['--manifest-path',str(manifest),'--features','ledger-transaction'];expected_local={str(manifest),str(S/'runtime-rs/Cargo.toml'),str(S/'runtime-rs-macros/Cargo.toml')}
  raw,_,_=run(key+'-metadata-reconcile',['cargo','metadata','--offline',*base,'--format-version','1']);assert len(raw.encode())<=64*2**20;md=json.loads(raw);local={p['manifest_path']for p in md['packages']if p.get('source')is None};assert local==expected_local and md['workspace_root']==str(root)
  actual=externals(lock.read_text());assert all(k in rootlocked and rootlocked[k]==v for k,v in actual.items());metadata_ids={(p['name'],p['version'],p['source'])for p in md['packages']if p.get('source')};assert metadata_ids==set(actual)
  save(key+'-lock-admission.json',dict(rootLockSHA256=sha(S/'Cargo.lock'),privateLockSHA256=sha(lock),externalRows=[list(k)+[v]for k,v in sorted(actual.items())],localManifests=sorted(local)));frozen_locks[str(lock)]=sha(lock)
  locked_raw,_,_=run(key+'-metadata-locked',['cargo','metadata','--locked','--offline',*base,'--format-version','1']);locked_md=json.loads(locked_raw);assert locked_md==md;metadata_domains.append(md);o['packageId']=next(p['id']for p in md['packages']if p['manifest_path']==str(manifest))
  raw,_,_=run(key+'-normal-build',['cargo','build','--locked','--offline',*base,'--target-dir',T,'--lib','--profile','proof-checks','--message-format=json-render-diagnostics']);retain_artifacts(key+'-normal',raw,o,True)
  # JSON compiler-artifact logging is the sole observability flag addition; all
  # original test bodies/selection/features/profile/one-thread arguments remain exact.
  raw,_,_=run(key+'-tests',['cargo','test','--locked','--offline',*base,'--target-dir',T,'--profile','proof-checks','--lib','--test',o['integrationTest'],'--message-format=json-render-diagnostics','--','--test-threads=1']);names=re.findall(r'^test (.+?) \.\.\. ok$',raw,re.M);assert sorted(names)==sorted(o['exactTests'])and len(names)==len(set(names));assert not re.search(r'^test .+ \.\.\. (ignored|FAILED)',raw,re.M);summaries=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',raw);assert summaries and sum(int(x[0])for x in summaries)==len(names)and all(x[1:]==('0','0')for x in summaries);test_names.extend(names);retain_artifacts(key+'-tests',raw,o,False)
 assert len(test_names)==7;guards();status='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED'
except BaseException as ex:error=repr(ex);(R/'exception.txt').write_text(traceback.format_exc())
finally:
 try:
  packages={}
  for md in metadata_domains:
   for p in md['packages']:
    if p['id']in packages:assert packages[p['id']]==p
    packages[p['id']]=p
  metadata={'packages':list(packages.values())}if metadata_domains else None
  sys.path.insert(0,str(C));import custody;save('dependency-custody.json',custody.collect(T,O,S,R,metadata,deadline,sha))
  if metadata is not None:
   inventory_path=O/'dependency-custody/inventory.json';assert inventory_path.stat().st_size<=64*2**20
   physical=json.loads(inventory_path.read_bytes())['physicalPrerequisites']
   save('ephemeral-inputs.json',custody.retain_ephemeral_inputs(T,S,O/'dependency-custody',physical,frozen_locks,owners,sha))
 except BaseException as ex:error=error or repr(ex);(R/'custody-exception.txt').write_text(traceback.format_exc())
 try:guards();assert linked_sources()==linked_before;save('protected-after.json',protected_before);save('software-after.json',software_before);save('private-registry-src-after.json',private_src_inventory());save('final-resources.json',limits())
 except BaseException as ex:error=error or repr(ex)
 for root in(T,O):
  try:ledger(root.name+'-defer',['defer','--path',str(root),'--reason','Stopped original7 target/output retained for independent full depfile/artifact Data and exact cleanup'])
  except BaseException as ex:error=error or repr(ex)
 if time.time()>=deadline:error=error or 'final900 worker deadline'
 if error is not None:status='FAILED'
 save('result.json',dict(status=status,error=error,scope='Two original consumer crates/seven unchanged tests only; no full75/epoch/native/defaultsuite/model/proof/current52 qualification',sourceHead=plan['source']['head'],source69Issued=False,steps=steps,actualTestNames=test_names,expectedTests7=True,compactCompilerInvoked=False,qualified=False,keysOrProofs=False,current52Activated=False))
 try:limits();guards();assert time.time()<deadline
 except BaseException as ex:status='FAILED';value=json.loads((R/'result.json').read_bytes());value.update(status='FAILED',error=value['error']or repr(ex));save('result.json',value)
raise SystemExit(0 if status=='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED'else 1)
