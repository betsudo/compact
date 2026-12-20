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

"""Bounded Docker lifecycle derived from the qualified Original7 actor."""
import hashlib,json,os,re,selectors,shutil,stat,subprocess,time
from pathlib import Path

def host_results_probe(root):
 path=root/'.host-write-probe';fd=None
 try:
  fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.write(fd,b'original7 host permissions');os.lseek(fd,0,os.SEEK_SET)
  assert os.read(fd,64)==b'original7 host permissions'
 finally:
  if fd is not None:os.close(fd);path.unlink()
 info=root.lstat();return dict(effectiveUID=os.geteuid(),effectiveGID=os.getegid(),reportedDirectoryUID=info.st_uid,reportedDirectoryGID=info.st_gid,writeReadRemoveVerified=True)


def execute(plan,control,evidence,cache_root,manifest_sha,started,guard):
 C=control;B=evidence.parent;sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
 material_rows=plan.get('materials')
 assert type(material_rows)is list and len(material_rows)==4 and all(type(row)is dict and set(row)=={'path','bytes','sha256','containerPath'}for row in material_rows),'exact four bound plan materials required'
 assert {row['containerPath']for row in material_rows}=={'/input/source.tar','/input/native-receipt.zip','/input/owned_calls.rs','/input/owned_values.rs'},'bound material roles differ'
 assert shutil.disk_usage(B).free>=30*2**30,'live30GiB floor after source preparation'
 OWNER=plan['owner'];IMAGE=plan['image'];E=evidence;assert E.is_dir() and E.parent.resolve()==E.parent;cid=None;error=None;stopped=False;steps=[];deadline=plan['deadlineUnix']

 # Bound all host receipt/log/archive copies together, not just each output separately.
 HOST_CAP=512*2**20;HOST_OPERATIONAL_CAP=510*2**20
 # 2MiB is reserved within the512MiB aggregate for closure/status, not added to the disk estimate.
 def host_size(live=False):
  total=0
  for path in E.rglob('*'):
   try:st=path.lstat()
   except FileNotFoundError:
    if live:continue
    raise
   assert not stat.S_ISLNK(st.st_mode)
   if stat.S_ISREG(st.st_mode):total+=st.st_size
  return total
 def save(n,v):
  body=(json.dumps(v,indent=2)+'\n').encode();p=E/n;previous=p.stat().st_size if p.exists()else 0
  assert host_size()+len(body)-previous<=HOST_CAP,'aggregate host evidence512MiB cap'
  p.write_bytes(body)
 save('results/bound-inputs.json',dict(owner=OWNER,family='original7',deadlineUnix=deadline,planSHA256=sha(C/'plan.json'),sourceHead=plan['source']['head'],source69Issued=False,manifestSHA256=manifest_sha))
 def call(label,argv,seconds=30,closure=False,output_name=None,stdio_limit=64*2**20):
  out=E/(output_name or label+'.stdout');err=E/(label+'.stderr');start=time.time();limit=seconds if closure else min(seconds,max(.1,deadline-time.time()-40));reason=None;p=None;total_stdio=0;selector=selectors.DefaultSelector()
  # Pipe reads are bounded before writing so retention cannot first allocate an unbounded host tar.
  try:
   with out.open('xb')as o,err.open('xb')as e:
    p=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    selector.register(p.stdout,selectors.EVENT_READ,o);selector.register(p.stderr,selectors.EVENT_READ,e)
    while selector.get_map()or p.poll()is None:
     if time.time()-start>=limit:reason='command/global deadline'
     current=host_size(True);cap=HOST_CAP if closure and output_name is None else HOST_OPERATIONAL_CAP
     if current>cap:reason='aggregate host evidence512MiB cap (2MiB closure reserve)'
     if (not closure or output_name is not None)and shutil.disk_usage(B).free<30*2**30:reason='user live30GiB free floor'
     if reason:break
     for key,_ in selector.select(.1):
      body=os.read(key.fileobj.fileno(),65536)
      if not body:selector.unregister(key.fileobj);continue
      room=min(stdio_limit-total_stdio,cap-host_size(True))
      if len(body)>room:reason='bounded stdio/aggregate host evidence cap';break
      key.data.write(body);key.data.flush();total_stdio+=len(body)
     if reason:break
  finally:
   selector.close()
   if p is not None:
    if p.poll()is None:p.kill()
    p.wait(timeout=5)
    p.stdout.close();p.stderr.close()
  if time.time()-start>=limit:reason=reason or 'strict final command/global deadline'
  assert host_size()<=HOST_CAP
  steps.append(dict(label=label,argv=argv,exit=p.returncode,reason=reason,seconds=time.time()-start));save('host-steps.json',steps);assert reason is None and p.returncode==0,label
 p=subprocess.run(['docker','inspect',OWNER],capture_output=True,timeout=20);assert p.returncode==1 and ('no such object'in p.stderr.decode().casefold()or'no such container'in p.stderr.decode().casefold())
 guard()
 assert time.time()<deadline-40,'host deadline before Docker create'
 try:
  argv=['docker','create','--platform','linux/'+plan['tools']['architecture'],'--name',OWNER,'--label','org.compact.owner='+OWNER,'--label','org.compact.purpose=original-seven-consumers-only','--init','--network','none','--cpus','2','--memory','3g','--memory-swap','3g','--pids-limit','512','--security-opt','no-new-privileges'];mounts=[(str(C),'/control',True),(str(E/'results'),'/results',False)]+[(str(cache_root/r),'/cache/'+r,True)for r in plan['cacheMounts']]+[(r['path'],r['containerPath'],True)for r in material_rows]
  for src,dst,ro in mounts:argv+=['--mount','type=bind,src='+src+',dst='+dst+(',readonly'if ro else '')]
  argv+=[IMAGE,'sleep','1320'];call('create',argv);cid=(E/'create.stdout').read_text().strip();assert re.fullmatch('[a-f0-9]{64}',cid);save('ownership.json',dict(cid=cid,owner=OWNER,image=IMAGE,targets=['/scratch/target','/scratch/outputs'],hostTargets=False));call('inspect-created',['docker','inspect',cid]);d=json.loads((E/'inspect-created.stdout').read_bytes())[0];hc=d['HostConfig'];assert d['Id']==cid and d['Image']==IMAGE and d['Config']['Labels']['org.compact.owner']==OWNER and hc['NetworkMode']=='none'and hc['Memory']==hc['MemorySwap']==3*2**30 and hc['NanoCpus']==2*10**9 and hc['PidsLimit']==512 and hc['Init']and len(d['Mounts'])==len(mounts)and all(not m['RW']for m in d['Mounts']if m['Destination']!='/results')
  call('start',['docker','start',cid]);call('setup',['docker','exec',cid,'sh','-ec','mkdir /scratch; chmod 1777 /scratch; mkdir /scratch/home /scratch/tmp /scratch/cargo-home; chown 501:20 /scratch/home /scratch/tmp /scratch/cargo-home']);call('prepare-results',['docker','exec',cid,'python3','-B','/control/stage.py','--prepare-results'],20)
  probe="import os,json\nassert os.geteuid()==501 and os.getegid()==20\np='/results/.worker-write-probe';f=None\ntry:\n f=os.open(p,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.write(f,b'worker');os.lseek(f,0,os.SEEK_SET);assert os.read(f,32)==b'worker'\nfinally:\n if f is not None:os.close(f);os.unlink(p)\ns=os.stat('/results');print(json.dumps(dict(effectiveUID=os.geteuid(),effectiveGID=os.getegid(),reportedDirectoryUID=s.st_uid,reportedDirectoryGID=s.st_gid,writeReadRemoveVerified=True)))"
  call('results-worker-probe',['docker','exec','--user','501:20',cid,'python3','-B','-c',probe],20)
  verified=json.loads((E/'results-worker-probe.stdout').read_bytes());assert verified['effectiveUID']==501 and verified['effectiveGID']==20 and verified['writeReadRemoveVerified']is True
  save('worker-results-permissions.json',verified)
  call('stage',['docker','exec',cid,'python3','-B','/control/stage.py'],120);save('host-results-permissions.json',host_results_probe(E/'results'));call('original7',['docker','exec','--user','501:20',cid,'python3','-B','/control/worker.py'],900);assert json.loads((E/'results/result.json').read_bytes())['status']=='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED'
 except BaseException as ex:error=repr(ex)
 finally:
  if cid is None:
   recovered=subprocess.run(['docker','inspect',OWNER],capture_output=True,timeout=20)
   if recovered.returncode==0:
    found=json.loads(recovered.stdout)[0]
    if found['Image']==IMAGE and found['Config']['Labels'].get('org.compact.owner')==OWNER:
     cid=found['Id'];save('ownership.json',dict(cid=cid,owner=OWNER,image=IMAGE,recoveredAfterCreateFailure=True,targets=['/scratch/target','/scratch/outputs']))
  if cid:
   try:
    call('stop',['docker','stop','--time','5',cid],20,True);call('inspect-stopped',['docker','inspect','--size',cid],20,True);d=json.loads((E/'inspect-stopped.stdout').read_bytes())[0];assert d['Id']==cid and d['Config']['Labels']['org.compact.owner']==OWNER and not d['State']['Running'];stopped=True
    call('retain',['docker','cp',cid+':/scratch/outputs','-'],60,True,output_name='sdk-outputs.tar',stdio_limit=HOST_OPERATIONAL_CAP)
    assert host_size()<=HOST_CAP;assert d['SizeRw']<=5*2**30,'private layer5GiB cap after retention'
   except BaseException as ex:error=error or repr(ex)
  if host_size()>HOST_CAP:error=error or 'aggregate host evidence512MiB final cap'
  if time.monotonic()-started>=1200:error=error or 'final1200 host deadline'
  try:guard()
  except BaseException as ex:error=error or repr(ex)
  save('host-result.json',dict(workerResultPath='results/result.json',status='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED'if error is None else'FAILED',error=error,cid=cid,owner=OWNER,image=IMAGE,actualStopped=stopped,sourceHead=plan['source']['head'],qualified=False,source69Issued=False,seconds=time.monotonic()-started,scope='Original2crates/7tests only; stopped resources retained for independent Data/source/depfile/ELF audit before exact owned cleanup. No current75/epoch/native/fullsuite/proof/current52 grant.'))
  # Last successful-path effects are the result serialization above; strict final scans then clock.
  final_size=host_size();final_free=shutil.disk_usage(B).free;final_elapsed=time.monotonic()-started
  final_problem=('final1200 host deadline'if final_elapsed>=1200 else 'aggregate host evidence512MiB final cap'if final_size>HOST_CAP else 'final user live30GiB free floor'if final_free<30*2**30 else None)
  if final_problem:
   error=error or final_problem;value=json.loads((E/'host-result.json').read_bytes());value.update(status='FAILED',error=error,seconds=final_elapsed)
   failure=(json.dumps(value,indent=2)+'\n').encode();assert len(failure)<=2*2**20
   # Failure-only bounded receipt rewrite preserves classification even after a cap was crossed.
   # It does not admit a successful overcap/deadline result, delete prior bytes, or launch any retry.
   (E/'host-result.json').write_bytes(failure)
 return 0 if error is None else 1
