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

"""One parity manifest domain; raw evidence first, then recorded source authority."""
if not __debug__:raise RuntimeError('Assertions required')
import ast,hashlib,json,re,stat,time
from pathlib import Path
def collect(T,O,S,R,metadata,deadline,sha):
 D=O/'dependency-custody';D.mkdir();raw={};index={};fingerprints={};fpindex={};total=0;fptotal=0
 def check():assert time.time()<deadline and sum(p.stat().st_size for p in O.rglob('*')if p.is_file()and not p.is_symlink())<=512*2**20
 files=sorted(T.rglob('*.d'));assert len(files)<=4096
 try:
  for i,p in enumerate(files):
   m=p.lstat();assert stat.S_ISREG(m.st_mode)and p.resolve(strict=True)==p;assert total+m.st_size<=64*2**20
   b=p.read_bytes();assert len(b)==m.st_size;total+=len(b);q=D/(str(i).zfill(4)+'.d');q.write_bytes(b);raw[p]=b;index[str(p)]={'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};check()
 finally:(D/'raw-depfile-index.json').write_text(json.dumps(index,indent=2)+'\n')
 F=D/'fingerprints';F.mkdir()
 try:
  for p in sorted(T.rglob('*')):
   if '.fingerprint'not in p.parts:continue
   m=p.lstat()
   if stat.S_ISDIR(m.st_mode):continue
   assert stat.S_ISREG(m.st_mode)and p.resolve(strict=True)==p
   if p.suffix=='.json'or(m.st_size==16 and p.name!='invoked.timestamp'):
    assert m.st_size<=2**20 and fptotal+m.st_size<=16*2**20;b=p.read_bytes();assert len(b)==m.st_size;fptotal+=len(b);q=F/(str(len(fpindex)).zfill(4)+'.raw');q.write_bytes(b);fingerprints[p]=b;fpindex[str(p)]={'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};check()
 finally:(D/'raw-fingerprint-index.json').write_text(json.dumps(fpindex,indent=2)+'\n')
 if metadata is None:return {'status':'RAW_PARTIAL_NO_METADATA_OR_PARITY_GRANT','depfiles':len(index),'fingerprints':len(fpindex)}
 # Exactly one already admitted metadata graph, measured/parsed by worker. No JSON reread.
 parser=S/'tools/compact-rust-backend/source_consumer_gate.py';assert sha(parser)=='e6f28cb3f8cf336a63ed9184cef003b0d088d488d2c1721bd3ddfa6613924a77'
 node=next(x for x in ast.parse(parser.read_text()).body if isinstance(x,ast.FunctionDef)and x.name=='depfile_inputs');space={'Path':Path};exec(compile(ast.Module(body=[node],type_ignores=[]),str(parser),'exec'),space)
 physical={};bindings={}
 for p,body in raw.items():
  # Production parser with / as a syntactic absolute anchor; then identify relative tokens.
  line=body.decode().replace('\\\n','').splitlines()[0];_,sep,rhs=line.partition(': ');assert sep
  words=[];word='';escaped=False
  for ch in rhs:
   if escaped:word+=ch;escaped=False
   elif ch=='\\':escaped=True
   elif ch.isspace():
    if word:words.append(word);word=''
   else:word+=ch
  assert not escaped
  if word:words.append(word)
  assert words;relative=[x for x in words if not Path(x).is_absolute()];base=Path('/');authority='ALL_INPUTS_ABSOLUTE';candidates=[]
  if relative:
   rustname=p.stem.rsplit('-',1)[0]
   for package in metadata['packages']:
    root=Path(package['manifest_path']).parent
    for target in package['targets']:
     if target['name'].replace('-','_')==rustname and str(root/relative[0])==target['src_path']:candidates.append((str(root),package['id'],target['src_path']))
   assert len(set(candidates))==1,'relative dependency root must match exactly one recorded manifest/target'
   root,pkg,source=candidates[0];base=Path(root);assert base.resolve(strict=True)==base;authority={'recordedMetadataPackageId':pkg,'manifestRoot':root,'targetSource':source,'metadataDomain':'two actual original7 consumer graphs'}
  inputs=space['depfile_inputs'](p,base);assert inputs=={(base/x).resolve()for x in words}and inputs
  for q in inputs:
   m=q.lstat();assert stat.S_ISREG(m.st_mode)and q.resolve(strict=True)==q;value={'bytes':m.st_size,'sha256':sha(q)};assert str(q)not in physical or physical[str(q)]==value;physical[str(q)]=value
   assert len(physical)<=100000
  bindings[str(p)]={'raw':index[str(p)],'base':str(base),'authority':authority,'inputs':sorted(map(str,inputs))};check()
 assert files
 for p,b in raw.items():assert sha(p)==hashlib.sha256(b).hexdigest()
 for p,b in fingerprints.items():assert sha(p)==hashlib.sha256(b).hexdigest()
 result={'schema':'original7-consumer-dependency-custody/v1','status':'FINAL_PARITY_DEPENDENCY_CUSTODY_ONLY','bindings':bindings,'physicalPrerequisites':physical,'rawDepfiles':len(raw),'rawBytes':total,'fingerprintFiles':len(fpindex),'fingerprintBytes':fptotal,'scope':'Two recorded original consumer graphs, final postcommand deps only; no historical base map, no precompile/every-command/loaded-image attestation.'}
 (D/'inventory.json').write_text(json.dumps(result,indent=2)+'\n');check();return {'status':result['status'],'inventorySHA256':sha(D/'inventory.json'),'depfiles':len(raw),'physicalPrerequisites':len(physical)}


def retain_ephemeral_inputs(T,S,D,physical,locks,owners,sha):
 """Retain the actual generated prerequisites and reconciled locks before VM expiry.

 This records bytes only, never an independent verdict or cleanup admission.
 """
 import shutil
 expected={str(S/o['directory']/'Cargo.lock')for o in owners}
 assert len(owners)==len(expected)==2 and set(locks)==expected,'two actual reconciled owner locks required'
 generated={name:pin for name,pin in physical.items()if Path(name).is_relative_to(T)}
 assert len(generated)==2,'complete two generated target prerequisites required'
 directory=D/'ephemeral-inputs';directory.mkdir();rows={'generated':[],'privateLocks':[]};total=0
 def retain(name,expected_sha,expected_bytes,kind):
  nonlocal total
  p=Path(name);before=p.lstat();assert p.resolve(strict=True)==p and stat.S_ISREG(before.st_mode)and before.st_nlink==1
  assert before.st_size==expected_bytes and sha(p)==expected_sha,'ephemeral input changed before retention'
  total+=before.st_size;assert total<=2*2**20,'finite generated/lock body custody2MiB within existing output cap'
  dest=directory/(kind+'-'+str(len(rows[kind]))+'.body');shutil.copyfile(p,dest)
  assert dest.stat().st_size==before.st_size and sha(dest)==expected_sha and sha(p)==expected_sha,'ephemeral copy differs'
  after=p.lstat();assert (before.st_dev,before.st_ino,before.st_mode,before.st_nlink,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_mode,after.st_nlink,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'ephemeral input state changed'
  rows[kind].append(dict(original=name,retained=str(dest),bytes=before.st_size,sha256=expected_sha))
 for name,pin in sorted(generated.items()):retain(name,pin['sha256'],pin['bytes'],'generated')
 for name,digest in sorted(locks.items()):retain(name,digest,Path(name).stat().st_size,'privateLocks')
 assert len(rows['generated'])==len(rows['privateLocks'])==2
 (D/'ephemeral-inputs.json').write_text(json.dumps(rows,indent=2)+'\n');return rows
