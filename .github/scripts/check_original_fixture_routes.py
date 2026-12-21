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
"""Fixed original76/213 checks, never automatic compiler fallback or oracle update."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/compact-rust-backend'))
import fixture_inventory

ROUTES=Path(__file__).with_name('original_fixture_routes.json')

def require(value,message):
    if not value:raise ValueError(message)

def validated_routes(value=None):
    if value is None:value=json.loads(ROUTES.read_text())
    require(set(value)=={'schema','b4Source','routes'} and value['schema']=='compact-original-fixture-routes/v1'
        and value['b4Source']=='b4fe21fade2818ea77798033e206a6d03ca5e631' and set(value['routes'])=={'b4','modern'},'fixed route schema')
    rows=fixture_inventory.source_registry(ROOT)
    emitted={row.source.relative_to(ROOT).as_posix():row for row in rows if fixture_inventory.emission_fixture(row,ROOT) is not None}
    require(len(rows)==291 and len(emitted)==289,'complete original291/289 inventory required')
    b4=value['routes']['b4'];modern=value['routes']['modern']
    require(type(b4) is list and type(modern) is list and len(b4)==len(set(b4))==76 and len(modern)==len(set(modern))==213
        and all(type(p) is str and '/' in p and not p.startswith('/') and '..' not in p.split('/') for p in b4+modern)
        and not set(b4)&set(modern) and set(b4+modern)==set(emitted),'exact disjoint original76+213 coverage required')
    for kind,expected in (('b4',67),('modern',16)):
        programs=set()
        for path in value['routes'][kind]:
            row=emitted[path]
            if '--rust-functional-ledger9' in row.frontend_flags:
                fixture=fixture_inventory.emission_fixture(row,ROOT)
                programs.update((fixture.parent/'checked-programs').glob('*.json'))
        require(len(programs)==expected,'complete original83 program oracle partition required')
    return value['routes']

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--route',choices=('b4','modern'),required=True);ap.add_argument('--package',required=True);args=ap.parse_args()
    require(re.fullmatch(r'/nix/store/[a-z0-9]{32}-[A-Za-z0-9+._?=-]+',args.package),'explicit authenticated package required')
    selected=validated_routes()[args.route]
    command=[sys.executable,'-X','faulthandler','-u',str(ROOT/'tools/compact-rust-backend/check_fixture_outputs.py'),'--fixture-source','original',*(['--original-b4-oracles'] if args.route=='b4' else []),*[a for path in selected for a in ('--only',path)]]
    env=dict(os.environ,COMPACTC=args.package+'/bin/compactc',COMPACTC_SCHEME=args.package+'/bin/compactc-scheme',COMPACT_RUST_RUNTIME_DIR=args.package+'/share/compactc',COMPACT_PATH='')
    env.pop('CHEZSCHEMELIBDIRS',None)
    result=subprocess.run(command,cwd=ROOT,env=env,capture_output=True)
    sys.stdout.buffer.write(result.stdout);sys.stderr.buffer.write(result.stderr)
    require(result.returncode==0 and result.stdout.splitlines()[-1:]==[f'Checked {len(selected)} fixtures; 0 stale; 0 failed'.encode()] and result.stderr==b'','original route failed or incomplete; no fallback')
    return 0
if __name__=='__main__':raise SystemExit(main())
