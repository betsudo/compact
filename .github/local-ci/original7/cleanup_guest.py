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

"""Administrative cleanup of exactly two owned private roots, after Data admission."""
if not __debug__:
    raise RuntimeError('Assertions required')
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

R=Path('/results');C=Path('/control');D=R/'cleanup'
assert os.geteuid()==0 and Path('/.dockerenv').exists()
plan=json.loads((C/'plan.json').read_bytes());bound=json.loads((R/'bound-inputs.json').read_bytes())
assert bound['owner']==plan['owner'] and D.is_dir()
targets=[Path('/scratch/target'),Path('/scratch/outputs')]
rows=[];maps=[];transient=[]
for proc in sorted(Path('/proc').iterdir()):
    if not proc.name.isdecimal():continue
    assert len(rows)<1024 and len(maps)<4096
    for role in ['cwd','exe']:
        p=proc/role;value=os.readlink(p);rows.append(dict(pid=proc.name,role=role,target=value))
    for fd in sorted((proc/'fd').iterdir()):
        try:value=os.readlink(fd)
        except FileNotFoundError:
            assert proc.name==str(os.getpid());transient.append(str(fd));continue
        rows.append(dict(pid=proc.name,role='fd/'+fd.name,target=value))
    for line in (proc/'maps').read_text().splitlines():
        parts=line.split(maxsplit=5)
        if len(parts)==6 and parts[-1].startswith('/'):
            maps.append(dict(pid=proc.name,target=parts[-1]))
hits=[row for row in rows+maps if any(row['target']==str(p)or row['target'].startswith(str(p)+'/')for p in targets)]
(D/'fd-census.json').write_text(json.dumps(dict(rows=rows,maps=maps,transientOwnFDs=transient,protectedHits=hits),indent=2)+'\n')
assert not hits,'private targets still referenced'
ledger=R/'iteration-resources';copy=D/'iteration-resources'
if ledger.exists():shutil.copytree(ledger,copy)
for target in targets:
    if target.exists():
        assert target.is_dir()and not target.is_symlink();shutil.rmtree(target)
    if ledger.exists():
        q=subprocess.run([sys.executable,'-B',str(C/'resource_ledger.py'),'--owner',plan['owner'],'--ledger-dir',str(copy),'done','--path',str(target)],capture_output=True,timeout=10)
        (D/(target.name+'-done.stdout')).write_bytes(q.stdout);(D/(target.name+'-done.stderr')).write_bytes(q.stderr)
        assert q.returncode==0
assert all(not p.exists()for p in targets)
if ledger.exists():
    q=subprocess.run([sys.executable,'-B',str(C/'resource_ledger.py'),'--owner',plan['owner'],'--ledger-dir',str(copy),'list'],capture_output=True,timeout=10)
    assert q.returncode==0 and json.loads(q.stdout)==[]
    (D/'ledger-after.json').write_bytes(q.stdout)
print(json.dumps(dict(targetsAbsent=True,originalLedgerUnmodified=True,closedCopy=str(copy))))
