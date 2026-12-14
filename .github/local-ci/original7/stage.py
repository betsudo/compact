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

"""Private source plus four genuine include copies, no compiler or oracle edit."""
if not __debug__:raise RuntimeError('Assertions required')
import hashlib,io,json,os,stat,sys,tarfile,zipfile
from pathlib import Path,PurePosixPath

def prepare_results_directory(path=Path('/results')):
    """Share only the ordinary results root with worker501 and the original host group."""
    assert os.geteuid()==0 and path==Path('/results')and path.resolve(strict=True)==path
    before=path.lstat();assert stat.S_ISDIR(before.st_mode)and not path.is_symlink()
    os.chown(path,501,before.st_gid);os.chmod(path,0o770)
    after=path.lstat();direct=after.st_uid==501;mapped=before.st_uid==after.st_uid==0 and before.st_gid==after.st_gid==0
    assert (direct or mapped)and after.st_gid==before.st_gid and stat.S_IMODE(after.st_mode)==0o770
    assert (after.st_dev,after.st_ino)==(before.st_dev,before.st_ino)
    return dict(requestedWorkerUID=501,reportedDirectoryUID=after.st_uid,reportedDirectoryGID=after.st_gid,retainedInitialGID=before.st_gid,mode=stat.S_IMODE(after.st_mode),reportedUIDView='direct'if direct else'root-caller-mapped')

C=Path('/control');S=Path('/scratch/source');O=Path('/scratch/outputs');R=Path('/results');plan=json.loads((C/'plan.json').read_bytes());binding=plan['formatterBinding'];assert plan['armed']is True and binding is not None
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
if sys.argv[1:]:
 assert sys.argv[1:]==['--prepare-results'];permissions=prepare_results_directory()
 (R/'results-permissions.json').write_text(json.dumps(permissions,indent=2)+'\n');print(json.dumps(permissions));raise SystemExit(0)
assert os.geteuid()==0 and not S.exists()and not O.exists();prepare_results_directory();S.mkdir();O.mkdir();os.chown(O,501,20)
expected={r['path']:r for r in json.loads((C/'source-rows.json').read_bytes())};assert len(expected)==plan['source']['files']
with tarfile.open('/input/source.tar')as t:
 members=t.getmembers();assert len({m.name for m in members})==len(members)and sum(m.size for m in members)<256*2**20
 for m in members:
  p=PurePosixPath(m.name);assert not p.is_absolute()and '..'not in p.parts and(m.isdir()or m.isfile())
  if m.isfile():r=expected[m.name];b=t.extractfile(m).read();assert m.mode==r['mode']and len(b)==r['bytes']and hashlib.sha256(b).hexdigest()==r['sha256']
 assert {m.name for m in members if m.isfile()}==set(expected);t.extractall(S,filter='data')
# Direct one-pass fresh formatter includes plus exact nativefc8 IR, no old69+6 chain.
archive=Path('/input/native-receipt.zip');assert archive.stat().st_size==plan['nativeReceipt']['bytes']and sha(archive)==plan['nativeReceipt']['sha256'];copied=[]
with zipfile.ZipFile(archive)as raw:
 for owner in plan['owners']:
  root=S/owner['directory'];current=root/'current';assert not current.exists();current.mkdir()
  fmt=binding['selectedOriginal7'][owner['key']]['dockerRust'];rust=Path('/input/'+owner['key']+'.rs').read_bytes();assert len(rust)==fmt['bytes']and hashlib.sha256(rust).hexdigest()==fmt['sha256']
  irpin=binding['selectedOriginal7'][owner['key']]['nativeIR'];irm=raw.getinfo(irpin['member']);assert not irm.is_dir()and irm.file_size<=8*2**20;ir=raw.read(irm);assert len(ir)==irpin['bytes']and hashlib.sha256(ir).hexdigest()==irpin['sha256']
  for name,body in [('current_generated.rs',rust),('compact-rust-ir.json',ir)]:p=current/name;assert not p.exists();p.write_bytes(body);p.chmod(0o444);copied.append(dict(path=str(p),bytes=len(body),sha256=sha(p)))
  lock=root/'Cargo.lock';assert not lock.exists();lock.write_bytes((S/'Cargo.lock').read_bytes());os.chown(lock,501,20);lock.chmod(0o644);os.chown(root,501,20);root.chmod(0o755)
for p in S.rglob('*'):
 assert not p.is_symlink()
 if p.is_file()and p.name!='Cargo.lock':p.chmod(0o555 if p.stat().st_mode&0o111 else 0o444)
S.chmod(0o555)
(R/'staging.json').write_text(json.dumps(dict(sourceFilesUnmodified=plan['source']['files'],privateIncludes=copied,localLockSeeds=2,originalManifestsFixturesSupportsTestsUnchanged=True,actualClosedFormatterDataSHA256=binding['data']['sha256'],source69Issued=False),indent=2)+'\n')
