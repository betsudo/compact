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
"""Fixed current/B4 Scheme owners; data reconstruction never executes Scheme."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import os
DATA = Path(__file__).resolve().parents[1] / 'scheme-ci'
PINS = {'b4': '1f2bc96cf65389894a717113bc51ccd4b46789c8c4930542ee5e9ca444a5100e', 'strict3': 'bbba4addb54b5ea2bf4a3ffe5b0ef26170da939716afdfa4d13088e20b9353a1', 'current': 'd282789d38758aa13a714f978d10c3bfd692573676cc1c984ca29265a63fafc2'}
B4 = 'b4fe21fade2818ea77798033e206a6d03ca5e631'
def digest(b): return hashlib.sha256(b).hexdigest()
def need(ok, message):
    if not ok: raise ValueError(message)
def spec(owner):
    need(owner in ('current', 'b4', 'strict3'), 'unknown fixed owner')
    b = (DATA / (owner + '.json')).read_bytes()
    need(digest(b) == PINS[owner], 'recipe pin mismatch')
    return json.loads(b)
def project(raw, owner):
    s = spec(owner)
    need(digest(raw) == s['sourceSHA256'], 'canonical source mismatch')
    result = []
    for p in s['pieces']:
        need(len(p) == 1, 'ambiguous piece')
        if 'text' in p: result.append(p['text'].encode())
        else:
            key = next(iter(p)); need(key in ('copy', 'mask'), 'unknown piece')
            a, z = p[key]; need(type(a) is int and type(z) is int and 0 <= a <= z <= len(raw), 'piece range')
            b = raw[a:z]
            result.append(b if key == 'copy' else bytes(10 if x == 10 else 32 for x in b))
    b = b''.join(result)
    need(len(b) < 4*1024*1024 and digest(b) == s['driverSHA256'], 'fixed output mismatch')
    return b

def sources(root, owner):
    s = spec(owner)
    for r in s['source69'] if owner == 'current' else s['sourceContext']:
        p = root / r['path']; st = p.lstat()
        need(stat.S_ISREG(st.st_mode) and not p.is_symlink(), 'ordinary source required: ' + r['path'])
        b = p.read_bytes(); need(len(b) == r['bytes'] and digest(b) == r['sha256'], 'source pin: ' + r['path'])
        mode = r['mode'] if type(r['mode']) is int else int(r['mode'], 8)
        need(st.st_mode & 0o111 == mode & 0o111, 'source executable bits: ' + r['path'])
    need(digest((root/'compiler/go').read_bytes()) == s['goSHA256'], 'canonical go pin')

def external_owner(root):
    sources(root, 'current')
    current = spec('current')
    owner = current['auxiliaryOwners']['external-contract-call-ir']
    rows = [{k:r[k] for k in ('path', 'bytes', 'sha256')} for r in current['source69']]
    need(digest(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()) == owner['source69SHA256'],
         'external owner compiler source differs')
    need(len(owner['inputs']) == 6 and len({r['path'] for r in owner['inputs']}) == 6,
         'complete external owner input closure required')
    for r in owner['inputs']:
        p = root/r['path']; st = p.lstat()
        need(stat.S_ISREG(st.st_mode) and not p.is_symlink(), 'ordinary external owner input required')
        b = p.read_bytes()
        need(len(b) == r['bytes'] and digest(b) == r['sha256'], 'external owner input pin: ' + r['path'])
        need(st.st_mode & 0o111 == int(r['mode'], 8) & 0o111, 'external owner executable bits')
    return owner


def external_census(text, owner):
    rows = re.findall(r'^External contract call IR: (\d+) checks passed; invocation/proof admission remains unavailable\.$', text, re.M)
    need(rows == [str(owner['checks'])], 'missing/extra/failed external owner summary')
    need(not re.search(r'^Exception:|^test \d+ failed|^failure in test-equal\?:', text, re.M),
         'external owner failure marker')


def binding_owner(root):
    sources(root, 'current')
    current = spec('current')
    owner = current['auxiliaryOwners']['contract-call-binding-recipe']
    rows = [{k:r[k] for k in ('path', 'bytes', 'sha256')} for r in current['source69']]
    need(digest(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()) == owner['source69SHA256'],
         'binding owner compiler source differs')
    need(owner['checks'] == 29, 'fixed binding owner census required')
    need(owner['command'] == ['nix', 'develop', '--command', 'scheme', '--compile-imported-libraries',
                              '--script', 'compiler/test-contract-call-binding.ss'],
         'fixed binding owner invocation required')
    need([r['path'] for r in owner['inputs']] == ['compiler/test-contract-call-binding.ss', 'flake.lock'],
         'complete binding owner source/tool closure required')
    for r in owner['inputs']:
        p = root/r['path']; st = p.lstat()
        need(stat.S_ISREG(st.st_mode) and not p.is_symlink(), 'ordinary binding owner input required')
        b = p.read_bytes()
        need(len(b) == r['bytes'] and digest(b) == r['sha256'], 'binding owner input pin: ' + r['path'])
        need(st.st_mode & 0o111 == int(r['mode'], 8) & 0o111, 'binding owner executable bits')
    return owner


def binding_census(text, owner):
    rows = re.findall(r'^Contract call binding recipe: (\d+) checks passed; transport/runtime/proof qualification remains separate\.$', text, re.M)
    need(rows == [str(owner['checks'])], 'missing/extra/failed binding owner summary')
    need(not re.search(r'^Exception:|^test \d+ failed|^failure in test-equal\?:|^Exception in', text, re.M),
         'binding owner failure marker')


def verify_binding(root, out, log):
    owner = binding_owner(root)
    need(log is not None and out is not None, 'binding owner log/output required')
    need(log.stat().st_size <= 1024*1024, 'bounded binding owner log required')
    binding_census(log.read_text(), owner)
    fresh(out/'binding-result.json', (json.dumps(dict(scope=owner['scope'], checks=owner['checks'],
        source69SHA256=owner['source69SHA256'], inputs=owner['inputs'], command=owner['command'],
        recipeSHA256=PINS['current'], successful=True,
        sourceCommit=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),
        eventSHA=os.environ.get('GITHUB_SHA')), indent=2)+'\n').encode())


def run_binding(root, out):
    owner = binding_owner(root)
    need(out is not None and out.is_dir() and not out.is_symlink(), 'prepared Scheme output required')
    log = out/'binding.log'
    with log.open('xb') as output:
        result = subprocess.run(['timeout', '--kill-after=30s', '300s', *owner['command']],
                                cwd=root, stdout=output, stderr=subprocess.STDOUT, timeout=340)
    need(result.returncode == 0, 'binding owner command failed')
    return log


def fresh(path, body, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f: f.write(body)
    path.chmod(mode)

def adapter(raw, target):
    old = b'(load "compiler/test.ss")'
    need(raw.count(old) == 1, 'go load-site count')
    return raw.replace(old, ('(load "compiler/' + target + '")').encode())

def prepare(root, out, owner, b4root=None):
    out.mkdir(exist_ok=False)
    if owner == 'b4':
        need(b4root is not None, 'B4 source missing')
        commit = subprocess.check_output(['git', '-C', str(b4root), 'rev-parse', 'HEAD'], text=True).strip()
        need(commit == B4, 'literal B4 checkout required')
        sources(b4root, 'b4'); root.mkdir(exist_ok=False)
        for r in spec('b4')['sourceContext']:
            p = root/r['path']; p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(b4root/r['path'], p)
        # Compile/profile original imports in the full native B4 source context.
        prefix = (b4root/'compiler/test.ss').read_bytes()[:40368]
        need(digest(prefix) == 'e366edad6061acce572a790d0d247bead73ac126ea75c46ce44f627b730bcee3', 'B4 prelude pin')
        fresh(b4root/'compiler/.scheme-ci-prefix.ss', prefix)
        fresh(out/'go-build', adapter((b4root/'compiler/go').read_bytes(), '.scheme-ci-prefix.ss'), 0o755)
    sources(root, owner)
    s = spec(owner); name = '.scheme-ci-' + owner + '.ss'
    fresh(root/'compiler'/name, project((root/'compiler/test.ss').read_bytes(), owner))
    fresh(out/'go', adapter((root/'compiler/go').read_bytes(), name), 0o755)
    if owner == 'current':
        for r in spec('strict3'):
            b = (DATA/r['source']).read_bytes()
            need(len(b) == r['bytes'] and digest(b) == r['sha256'], 'strict3 input pin')
            fresh(root/r['target'], b)
    fresh(out/'inputs.json', (json.dumps({'owner':owner,'driverSHA256':s['driverSHA256'],'canonicalSourceSHA256':s['sourceSHA256'],'canonicalGoSHA256':s['goSHA256'],'adapterSHA256':digest((out/'go').read_bytes()),'sourceCommit':subprocess.check_output(['git','-C',str(b4root if owner=='b4' else root),'rev-parse','HEAD'],text=True).strip(),'eventSHA':os.environ.get('GITHUB_SHA'),'recipeSHA256':PINS[owner]},indent=2)+'\n').encode())

def census(text, owner):
    rows = [[n,int(a),int(b)] for n,a,b in re.findall(r'^//// Completed (\S+) with (\d+)/(\d+) passing in ', text, re.M)]
    need(rows == spec(owner)['orderedSummaries'], 'missing/extra/failed Scheme owner summary')
    need(not re.search(r'^test \d+ failed|^Exception:|^failure in test-equal\?:', text, re.M), 'Scheme failure marker')
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['check','prepare','verify','check-external','verify-external','check-binding','verify-binding']);p.add_argument('--owner',choices=['current','b4'],default='current');p.add_argument('--root',type=Path,default=Path('.'));p.add_argument('--out',type=Path);p.add_argument('--b4-root',type=Path);p.add_argument('--log',type=Path);a=p.parse_args();root=a.root.resolve()
    if a.action in ('check-binding', 'verify-binding'):
        owner = binding_owner(root)
        if a.action == 'verify-binding':
            verify_binding(root, a.out, a.log)
    elif a.action in ('check-external', 'verify-external'):
        owner = external_owner(root)
        if a.action == 'verify-external':
            need(a.log is not None and a.out is not None, 'external owner log/output required')
            need(a.log.stat().st_size <= 1024*1024, 'bounded external owner log required')
            external_census(a.log.read_text(), owner)
            # This existing signed workflow hook runs the additional owner
            # without changing the historical workflow body pinned by PR831.
            verify_binding(root, a.out, run_binding(root, a.out))
            external_owner(root)
            fresh(a.out/'external-result.json', (json.dumps(dict(scope=owner['scope'], checks=owner['checks'],
                source69SHA256=owner['source69SHA256'], successful=True,
                sourceCommit=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),
                eventSHA=os.environ.get('GITHUB_SHA')), indent=2)+'\n').encode())
    elif a.action=='prepare':
        need(a.out is not None,'fresh output required'); prepare(root,a.out.resolve(),a.owner,a.b4_root.resolve() if a.b4_root else None)
    elif a.action=='verify':
        sources(root,a.owner);s=spec(a.owner);need(digest((root/'compiler'/('.scheme-ci-'+a.owner+'.ss')).read_bytes())==s['driverSHA256'],'driver changed');rows=census(a.log.read_text(),a.owner)
        if a.owner=='current':
            for r in spec('strict3'): need(digest((root/r['target']).read_bytes())==r['sha256'],'strict3 input changed')
        fresh(a.out/'result.json',(json.dumps({'scope':'native profiled Scheme owner assertions and original real JS only','owner':a.owner,'sourceCommit':subprocess.check_output(['git','-C',str(a.b4_root.resolve() if a.b4_root else root),'rev-parse','HEAD'],text=True).strip(),'eventSHA':os.environ.get('GITHUB_SHA'),'driverSHA256':s['driverSHA256'],'orderedSummaries':rows,'successful':True},indent=2)+'\n').encode())
    else:
        sources(root,'current');project((root/'compiler/test.ss').read_bytes(),'current')
        raw=subprocess.check_output(['git','-C',str(root),'show',B4+':compiler/test.ss']);project(raw,'b4')
        for r in spec('strict3'): need(digest((DATA/r['source']).read_bytes())==r['sha256'],'strict3 pin')
if __name__=='__main__': main()
