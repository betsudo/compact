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

"""Private writable cache parents; immutable external cache targets."""
home=Path('/scratch/cargo-home');(home/'registry').mkdir();(home/'git').mkdir()
for rel in ['registry/cache','registry/index','git/db','git/checkouts']:(home/rel).symlink_to('/cache/'+rel,target_is_directory=True)
# Only namespace parents are writable. Existing complete Rootlocked sources stay read-only targets.
cache_policy=json.loads((C/'registry-cache-inputs.json').read_bytes())
src=home/'registry/src';src.mkdir()
def linked_sources():
 result={}
 for row in cache_policy['linkedSources']:
  d=Path(row['source']);assert stat.S_ISDIR(d.lstat().st_mode)
  for member,sz,hs in [('.cargo-ok','markerBytes','markerSHA256'),('Cargo.toml','manifestBytes','manifestSHA256')]:
   p=d/member;assert stat.S_ISREG(p.lstat().st_mode);body=p.read_bytes();assert len(body)==row[sz]and hashlib.sha256(body).hexdigest()==row[hs]
   result[str(p)]={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
  assert json.loads((d/'.cargo-ok').read_bytes())=={'v':1}
 return result
linked_before=linked_sources();save('linked-src-before.json',linked_before)
for row in cache_policy['linkedSources']:
 assert Path(row['registry']).name==row['registry']and Path(row['crate']).name==row['crate']
 directory=src/row['registry'];directory.mkdir(exist_ok=True);(directory/row['crate']).symlink_to(row['source'],target_is_directory=True)
for row in cache_policy['privateUnpackArchives']:
 p=Path(row['path']);assert stat.S_ISREG(p.lstat().st_mode);body=p.read_bytes();assert len(body)==row['bytes']and hashlib.sha256(body).hexdigest()==row['sha256']==row['rootLockChecksum']
 directory=src/row['registry'];directory.mkdir(exist_ok=True);assert not(directory/row['crate']).exists()
def private_src_inventory():
 result={}
 for folder,dirs,files in os.walk(src,followlinks=False):
  for name in sorted(dirs+files):
   p=Path(folder)/name;m=p.lstat();relative=p.relative_to(src).as_posix()
   if stat.S_ISLNK(m.st_mode):result[relative]={'symlink':os.readlink(p)}
   elif stat.S_ISREG(m.st_mode):result[relative]={'bytes':m.st_size,'sha256':sha(p)}
   elif not stat.S_ISDIR(m.st_mode):raise ValueError('special private registry cache member')
 return result
save('private-registry-src-before.json',private_src_inventory())
