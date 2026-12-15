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

"""Format retained current75 Rust copies and compare protected oracles; never admission.

Example: python3 -B .github/scripts/check_captured_current75.py --receipt-zip
/absolute/16705412599.zip --native-data /absolute/review.json --rustfmt
/absolute/physical/rustfmt --rustfmt-sha256 SHA256 --output /absolute/fresh-result
--require-linux-x64 checks the reported platform and captured formatter body only;
physical/native execution still requires independent current-run attestation.
No compiler, Cargo, network, update, hydration, signatures or epoch issuance runs.
"""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import signal
import subprocess
import stat
import sys
import tarfile
import time
import zipfile
def check_shared_helper(path, expected):
    path=Path(path)
    if not (path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode)):
        raise ValueError('canonical physical shared helper required before import')
    with path.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest() != expected:
            raise ValueError('reviewed shared helper changed before import')
    return path


check_shared_helper(Path(__file__).resolve(strict=True).with_name('native_current75_observation.py'),
                    'd4361bd3e5d2d20d599db81d96fe818da3683f68f8ee9a37a7b453076e5ddac2')
import native_current75_observation as owner

ROOT = Path(__file__).resolve().parents[2]
SOURCE_HEAD = '611e3b68e615210e40a28baf75c5b1b23a6eda2d'
DATA_SHA = 'de51d5a874ce1f261261ab40ca9978dbbc17c278cf6105037dcada7a8bf48edb'
ZIP_SHA = 'edfd32ea95d8bd93b7b72321e6d2b6b28a85fa14ad1aa72f10325d0f3e1257fd'
POLICY_SHA = 'f2308e39d90172c25679714259d1a7dce0b9571379799a1a02a1303ab59b7196'
BASE = 'tools/compact-rust-backend/tests/current-emission-payload.tar.gz'
CORPUS = 'tools/compact-rust-backend/tests/current75-corpus.tar.gz'
BASE_SHA = 'c4b5dd7c8d3326e4dbaa734eae22a766abc0885d2c0b6d2d144b797a227ec740'
CORPUS_SHA = '36ed617b0037b8d9e08a96a0ad6774a9ec5e345adf6f927ce71f60997cbcac61'
BASE_INDEX = '48e5ab9e438014cfca88fd0c456cd11d9bdb8f19def7ead56a41273a91fe9c6b'
CORPUS_INDEX = 'eb8b9ea78f5006d07bf32ea56a75a595452e85075d9bdd2a9d63bfe722e8c441'
RUST42 = '22b1d958bc1e19a142e64e75e1f5ec506962571809a9c026a5db533ec30358be'
CONFIG = b'edition = "2024"\n'
CONFIG_SHA = 'f32d2f03b3f4b1e295c79ed49d543f1205c7dac7c3dc74f05a5a27af4fea0584'
FORMATTER_VERSION = b'rustfmt 1.10.0-stable (b940084d7e 2026-09-28)\n'
MAX_OUTPUT = 512*1024**2
SECONDS = 600
FREE_FLOOR = 30*1024**3
STARTUP_RESERVE = FREE_FLOOR + MAX_OUTPUT
need = owner.need
sha = owner.digest
digest = owner.digest
tree_rows = owner.tree_rows
phase_finished = owner.phase_finished


def relative(name):
    need(type(name) is str and name and '\\' not in name and not name.startswith('/') and all(p not in ('', '.', '..') for p in name.split('/')), 'canonical archive member')
    return name


def file_pin(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode), 'canonical ordinary input')
    s = path.lstat()
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    state = [s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
    after=path.lstat()
    need([after.st_dev,after.st_ino,after.st_uid,after.st_gid,after.st_mode,after.st_nlink,after.st_size,after.st_mtime_ns,after.st_ctime_ns] == state, 'input changed during hash')
    return dict(path=str(path),bytes=s.st_size,sha256=digest,state=state)


def archive_index(z):
    infos = z.infolist();need(len(infos) <= 12000, 'finite ZIP namespace')
    names = {};total = 0
    for info in infos:
        name = info.filename[:-1] if info.is_dir() else info.filename
        relative(name)
        need(info.filename not in names and not info.flag_bits & 1 and info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED), 'duplicate/encrypted/unsupported ZIP member')
        mode = info.external_attr >> 16
        need(stat.S_ISDIR(mode) if info.is_dir() else stat.S_ISREG(mode), 'ordinary ZIP namespace only')
        need(0 <= info.file_size <= 96*1024**2, 'ZIP member cap96MiB')
        total += info.file_size;need(total <= 256*1024**2, 'ZIP expanded cap256MiB')
        names[info.filename] = info
    return names


def reference_archive(path, index_sha, count, keep, tick):
    retained = {};seen = set();total = 0
    with tarfile.open(path,'r:gz') as t:
        first = t.next();need(first is not None and first.isfile() and first.size <= 4*1024**2, 'reference index first')
        raw = t.extractfile(first).read();need(sha(raw) == index_sha, 'protected reference index changed')
        rows = json.loads(raw)['rows'];need(len(rows) == count and len({r['path'] for r in rows}) == count, 'complete protected reference roster')
        pins = {relative(r['path']):r for r in rows}
        while True:
            entry=t.next()
            if entry is None:break
            tick();name = relative(entry.name)
            need(name in pins and name not in seen and entry.isfile() and not entry.pax_headers and entry.size == pins[name]['bytes'] and entry.size <= 64*1024**2, 'reference member identity')
            raw = t.extractfile(entry).read();total += len(raw);need(total <= 128*1024**2 and sha(raw) == pins[name]['sha256'], 'reference whole body differs')
            seen.add(name)
            if keep(name):retained[name] = raw
        need(seen == set(pins), 'reference namespace incomplete')
    return retained


def references(tick=lambda:None):
    prefix = 'tools/compact-rust-backend/'
    base_side = prefix+'current_emission_derived_fixtures.json'
    current_side = prefix+'current_emission_corpus_epoch_fixtures.json'
    base = reference_archive(ROOT/BASE,BASE_INDEX,10350,lambda n:n == base_side or n.startswith(prefix+'tests/current-emission/'),tick)
    newer = reference_archive(ROOT/CORPUS,CORPUS_INDEX,49,lambda n:n == current_side or n == prefix+'tests/current-emission-corpus-8a75/golden/fixture-42/lib.rs',tick)
    old = json.loads(base[base_side])['entries'];rows = json.loads(newer[current_side])['entries']
    need(len(old) == len(rows) == 75 and [r['ordinal'] for r in rows] == list(range(75)), 'complete75 protected oracle domain')
    result = []
    for i,(before,row) in enumerate(zip(old,rows)):
        tick();need(before['ordinal'] == i and before['original'] == row['original'] and before['currentSHA256'] == row['currentSHA256'] and before['programs'] == row['programs'], 'protected source/Program mapping drift')
        need(row['rust'] == before['rust'] if i != 42 else row['rust']['path'] == prefix+'tests/current-emission-corpus-8a75/golden/fixture-42/lib.rs' and row['rust']['bytes'] == 38284 and row['rust']['sha256'] == RUST42, 'only approved formatted case42 override')
        bodies = newer if i == 42 else base
        rust = bodies[row['rust']['path']];need(len(rust) == row['rust']['bytes'] and sha(rust) == row['rust']['sha256'], 'whole protected Rust oracle')
        programs = {}
        for pin in row['programs']:
            name = PurePosixPath(pin['path']).name;need(name not in programs, 'duplicate Program oracle')
            raw = base[pin['path']];need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'whole protected Program oracle');programs[name] = raw
        result.append(dict(ordinal=i,original=row['original'],currentSHA256=row['currentSHA256'],rust=rust,programs=programs,rustPin=row['rust'],programPins=row['programs']))
    need(sum(len(row['programs']) for row in result) == 67, 'all67 protected Programs required')
    return result


def comparison(formatted, programs, expected):
    return dict(rustEqual=formatted == expected['rust'], programsEqual=programs == expected['programs'],
                missingPrograms=sorted(set(expected['programs'])-set(programs)),extraPrograms=sorted(set(programs)-set(expected['programs'])),
                changedPrograms=sorted(k for k in set(programs)&set(expected['programs']) if programs[k] != expected['programs'][k]))


def formatter_scope(native, digest, native_digest):
    actual = dict(system=sys.platform,machine=platform.machine())
    if native:
        need(actual == dict(system='linux',machine='x86_64') and digest == native_digest, 'reported LinuxX64 and captured physical rustfmt body required; no physical-native claim')
    return dict(**actual,scope='OBSERVED_LINUX_X64_AND_CAPTURED_FORMATTER_MATCH_ONLY' if native else 'LOCAL_FORMATTER_COMPARISON_ONLY',GHAIssuer=False,nativeQualification=False,physicalNativeExecutionUnverified=True,externalCurrentNativeAttestationRequired=True)


def check_formatter_version(raw):
    need(raw == FORMATTER_VERSION,'exact captured rustfmt1.99 version bytes required')

def case_seconds(ordinal):
    need(type(ordinal) is int and 0 <= ordinal < 75, 'complete finite formatter ordinal')
    return 180 if ordinal == 69 else 30


def final_result(out, result, tick, guards):
    # Raw/result failure remains on disk even when finalization itself fails.
    def write(): (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    desired = result['status'];prior = result.get('error');result.update(status='FAILED',error=prior or 'finalization incomplete');write()
    try:
        guards();tick()
        rows=[]
        for row in owner.tree_rows(out):
            if row['path'] not in ('result.json','output-index.json'):
                rows.append(dict(row,sha256=file_pin(out/row['path'])['sha256']))
        (out/'output-index.json').write_text(json.dumps(rows,indent=2)+'\n')
        tick();result.update(status=desired,error=prior);write();tick()
    except BaseException as ex:
        result.update(status='FAILED',error=prior or repr(ex));write()
    return result['status']


def require_free(actual_free, *, startup=False):
    """The user-authorized floor, measured by disk_usage at every call site."""
    need(type(actual_free) is int and type(startup) is bool, 'measured integer free bytes required')
    need(actual_free >= (STARTUP_RESERVE if startup else FREE_FLOOR),
         'startup30.5GiB reserve' if startup else 'live30GiB floor')


def formatter_io(out,env,deadline,steps):
    def save(name, value):
        raw=(json.dumps(value, indent=2)+'\n').encode(); p=out/name; old=p.stat().st_size if p.exists() else 0
        need(sum(r['bytes'] for r in tree_rows(out))+len(raw)-old <= MAX_OUTPUT, 'receipt512MiB cap')
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(raw)
    def limits():
        need(sum(r['bytes'] for r in tree_rows(out)) <= MAX_OUTPUT, 'complete output512MiB cap')
        require_free(shutil.disk_usage(out).free)
        need(time.monotonic() < deadline, 'strict formatter600 deadline')
    def run(label, argv, seconds, phase_end):
        stdout=out/(label+'.stdout'); stderr=out/(label+'.stderr'); began=time.monotonic(); limit=min(seconds, phase_end-began, deadline-began); child=None; reason=None; next_scan=began
        need(limit > 0, 'phase deadline before command')
        try:
            with stdout.open('xb') as o, stderr.open('xb') as e:
                child=subprocess.Popen(argv, cwd=ROOT, env=env, stdout=o, stderr=e, start_new_session=True)
                while child.poll() is None:
                    if time.monotonic()-began >= limit: reason='command/phase/global deadline'
                    if stdout.stat().st_size+stderr.stat().st_size > 64*1024**2: reason='stdio64MiB cap'
                    if time.monotonic() >= next_scan:
                        if sum(r['bytes'] for r in tree_rows(out, True)) > MAX_OUTPUT: reason='output512MiB cap'
                        next_scan=time.monotonic()+5
                    if shutil.disk_usage(out).free < FREE_FLOOR: reason='live30GiB floor'
                    if reason: break
                    time.sleep(.1)
        except BaseException as ex:
            reason=reason or repr(ex)
        finally:
            if child is not None:
                try: os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError: pass
                try: child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=5)
                try: os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                until=time.monotonic()+5
                while True:
                    try: os.killpg(child.pid,0)
                    except ProcessLookupError: break
                    if time.monotonic()>=until:
                        reason=reason or 'owned process group not absent';break
                    time.sleep(.05)
        elapsed=time.monotonic()-began
        steps.append(dict(label=label, argv=[str(v) for v in argv], cwd=str(ROOT), exit=child.returncode if child is not None else None, seconds=elapsed, reason=reason, stdoutSHA256=digest(stdout.read_bytes()), stderrSHA256=digest(stderr.read_bytes())))
        save('commands.json', steps)
        need(reason is None and child is not None and child.returncode == 0 and elapsed < limit, 'bounded command failed: '+label)
        limits();phase_finished(phase_end,label);return stdout
    return save,limits,run


def current_source_boundary(args,watch):
    """Explicit v2 data-only boundary; all independent inputs must be supplied."""
    names=('current_source_manifest','current_source_roles','compiler_source69')
    present=[getattr(args,n,None)is not None for n in names]
    if not any(present)and getattr(args,'current_source_head',None)is None:
        need(not any(getattr(args,n+'_sha256',None)is not None for n in names),'v2 Source digest without role');return None
    need(all(present)and all(re.fullmatch('[a-f0-9]{64}',getattr(args,n+'_sha256',None)or '')for n in names)
        and re.fullmatch('[a-f0-9]{40}',getattr(args,'current_source_head',None)or ''),'complete independently authenticated v2 Source inputs required')
    sys.path.insert(0,str(ROOT/'tools/compact-rust-backend'))
    import source430_v2_evidence as roles
    from current_emission_source430_gate import bulk_pin
    def obj(name):
        pin=watch(getattr(args,name),getattr(args,name+'_sha256'))
        need(pin['bytes']<=4*1024**2 and pin['state'][5]==1,'bounded single-link Source metadata')
        return json.loads(Path(pin['path']).read_bytes())
    current=obj('current_source_manifest');expected=obj('current_source_roles');compiler=obj('compiler_source69')
    need(type(compiler)is dict and set(compiler)=={'schema','source69','rows'}and compiler['schema']=='original7-compiler-source69/v1'
        and compiler['source69']==roles.SOURCE69,'independently bound physical compiler69 required')
    receipt=watch(args.receipt_zip,ZIP_SHA)
    def streamed(pin,reader):
        need(pin['path']==receipt['path']and pin['bytes']==receipt['bytes']and pin['sha256']==receipt['sha256'],'exact archived receipt role')
        path=Path(pin['path']);bulk_pin(path.parent,dict(pin,path=path.name),limit=roles.V2_BULK_FILE_BYTES,reader=reader)
    rows,archived=roles.source_boundary({k:receipt[k]for k in ('path','bytes','sha256')},streamed,
        compiler['rows'],current,args.current_source_head,expected)
    roles.authenticate_current(ROOT,current,args.current_source_head)
    for row in rows+compiler['rows']:
        pin=watch(ROOT/row['path'],row['sha256'])
        need(pin['bytes']==row['bytes']and pin['state'][5]==1
            and pin['state'][4]&0o777==row.get('mode',0o644),'actual current Source body/mode differs')
    return dict(archived=archived,executionCommit=args.current_source_head,manifestSHA256=args.current_source_manifest_sha256,
        rolesSHA256=args.current_source_roles_sha256,archivedProducer=SOURCE_HEAD,qualified=False)


def main():
    need(__debug__, 'optimized execution refused')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt-zip',type=Path,required=True,help='Exact retained native49183513763 receipt ZIP; never re-downloads')
    parser.add_argument('--native-data',type=Path,required=True,help='Exact independently accepted de51 Data JSON')
    parser.add_argument('--rustfmt',type=Path,required=True,help='Canonical physical rustfmt1.99 executable, never a shim')
    parser.add_argument('--rustfmt-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True,help='Fresh absolute evidence directory outside source tree')
    parser.add_argument('--require-linux-x64',action='store_true',help='Check reported LinuxX64 and captured formatter body only; independent physical-native attestation remains required')
    for name in ('current-source-manifest','current-source-roles','compiler-source69'):
        parser.add_argument('--'+name,type=Path);parser.add_argument('--'+name+'-sha256')
    parser.add_argument('--current-source-head',help='Explicit independently authenticated current consumer/verifier commit; never archived producer')
    args=parser.parse_args();start=time.monotonic();deadline=start+SECONDS;watched={}
    def watch(path,expected=None):
        pin=file_pin(path)
        if expected is not None:need(pin['sha256'] == expected, 'fixed input pin differs: '+str(path))
        previous=watched.setdefault(pin['path'],pin);need(previous == pin,'input state/body changed')
        return pin
    def guards():
        for pin in list(watched.values()):need(file_pin(Path(pin['path'])) == pin,'input final state/body drift')
    out=args.output
    def tick():
        need(sum(row['bytes'] for row in owner.tree_rows(out)) <= MAX_OUTPUT,'output512MiB cap')
        require_free(shutil.disk_usage(out).free)
        need(time.monotonic() < deadline,'strict600 deadline after all interpretation/retention')
    need(out.is_absolute() and out.parent.resolve(strict=True) == out.parent and not out.exists() and not out.is_symlink() and ROOT != out and ROOT not in out.parents,'fresh physical output outside Source')
    require_free(shutil.disk_usage(out.parent).free,startup=True)
    need(re.fullmatch('[0-9a-f]{64}',args.rustfmt_sha256) is not None,'formatter SHA256 required')
    watch(args.receipt_zip,ZIP_SHA);watch(args.native_data,DATA_SHA)
    for name,pin in [(BASE,BASE_SHA),(CORPUS,CORPUS_SHA),(owner.POLICY,POLICY_SHA)]:watch(ROOT/name,pin)
    watch(Path(__file__).resolve(strict=True));watch(Path(owner.__file__).resolve(strict=True),'d4361bd3e5d2d20d599db81d96fe818da3683f68f8ee9a37a7b453076e5ddac2')
    data=json.loads(args.native_data.read_bytes())
    need(data['verdict'] == 'ACCEPT_NATIVE_CURRENT75_150_AND_ORIGINAL_MODERN213_DATA_ONLY' and data['sourceHead'] == SOURCE_HEAD and data['source69'] == owner.SOURCE69 and data['runID'] == '49183513763' and data['runAttempt'] == 1 and data['qualified'] is False and data['source69Issued'] is False,'exact native observations, never issuance')
    tool=watch(args.rustfmt,args.rustfmt_sha256);need(tool['state'][4]&0o111,'executable actual formatter')
    native_tool=next(t for t in data['sourceSoftwareGuards']['actualSixTools'] if t['physical'].endswith('/bin/rustfmt'))
    scope=formatter_scope(args.require_linux_x64,tool['sha256'],native_tool['sha256'])
    source_boundary=current_source_boundary(args,watch)
    out.mkdir();result=dict(schema='captured-current75-format-oracle-observation/v1',status='FAILED',error=None,qualified=False,source69Issued=False,sourceHead=SOURCE_HEAD,source69=owner.SOURCE69,captureRunID='49183513763',captureScheme=data['actualProducerAndMaterial']['actualNewScheme'],platform=scope,formatter=tool,configSHA256=CONFIG_SHA,checked=0,cases=[],commands=[],noCompilerInvocation=True,noAdmissionOrGoldenWrites=True,nativeSevenExecuted=False,liveFreeFloorBytes=FREE_FLOOR,startupReserveBytes=STARTUP_RESERVE,userAuthorized30GiBOverride=True)
    if source_boundary is not None:result['sourceRolesV2']={k:v for k,v in source_boundary.items()if k!='archived'}
    try:
        env=dict(os.environ);env.update(RUSTUP_TOOLCHAIN='1.99.0')
        save,limits,run=formatter_io(out,env,deadline,result['commands'])
        need(sha(CONFIG) == CONFIG_SHA,'fixed edition2024 config')
        config=out/'rustfmt.toml';config.write_bytes(CONFIG);watch(config,CONFIG_SHA)
        run('formatter-version',[str(args.rustfmt),'--version'],10,deadline)
        check_formatter_version((out/'formatter-version.stdout').read_bytes())
        cases=owner.policy_rows(json.loads((ROOT/owner.POLICY).read_bytes()));expected=references(tick)
        with zipfile.ZipFile(args.receipt_zip) as z:
            infos=archive_index(z);need(len(infos) == 11392,'complete captured receipt namespace')
            # Read each full member once for CRC before interpreting only fixed roles.
            for info in infos.values():
                tick()
                if not info.is_dir():
                    with z.open(info) as f:
                        while f.read(1024**2):tick()
            source=json.loads(z.read('observations/inputs-before.json'));need(len(source) == 239 and len({r['path'] for r in source}) == 239,'complete captured Source inputs')
            if source_boundary is None:
                for row in source:
                    relative(row['path']);raw=z.read('observations/source-inputs/'+row['path']);pin=watch(ROOT/row['path'],row['sha256']);need(pin['bytes'] == row['bytes'] == len(raw) and sha(raw) == pin['sha256'] and bool(pin['state'][4]&0o111) == bool(row['state'][4]&0o111),'actual captured Source/body/executable class')
            else:need(source==source_boundary['archived'],'exact archived239 Source boundary differs')
            recipe=json.loads((ROOT/'.github/scheme-ci/current.json').read_bytes());rows=[dict(path=r['path'],bytes=watch(ROOT/r['path'])['bytes'],sha256=watch(ROOT/r['path'])['sha256']) for r in recipe['source69']]
            need(len(rows) == 69 and sha(json.dumps(sorted(rows,key=lambda r:r['path']),sort_keys=True,separators=(',',':')).encode()) == owner.SOURCE69,'physical Source430 exact')
            (out/'copies').mkdir()
            for case,oracle in zip(cases,expected):
                tick();i=case['ordinal'];need(oracle['ordinal'] == i and oracle['original'] == case['original'] and oracle['currentSHA256'] == case['currentSHA256'],'exact protected source selector')
                prefix='observations/sdk/fixture-%02d/contract/'%i;raw_prefix='observations/raw/fixture-%02d/contract/'%i
                for name in ['compact-rust-ir.json','compact-rust-origins.raw.json']:need(z.read(prefix+name) == z.read(raw_prefix+name),'immutable SDK/raw whole pair')
                rust=z.read(prefix+'lib.rs');target=out/('copies/fixture-%02d.rs'%i);target.write_bytes(rust)
                # Explicit config is exactly the original --edition2024 law, never normalization.
                run('format-%02d'%i,[str(args.rustfmt),'--config-path',str(config),str(target)],case_seconds(i),deadline)
                programs={n[len(prefix+'checked-programs/'):]:z.read(n) for n in infos if n.startswith(prefix+'checked-programs/') and not infos[n].is_dir()}
                need(sorted(programs) == case['programNames'] and (bool(programs) if case['frontendFlags'] else not programs),'complete ordinary/functional Program membership')
                check=comparison(target.read_bytes(),programs,oracle)
                entry=dict(ordinal=i,source=case['current'],wholeIRSHA256=sha(z.read(prefix+'compact-rust-ir.json')),wholeOriginsSHA256=sha(z.read(prefix+'compact-rust-origins.raw.json')),capabilitiesSHA256=sha(z.read(prefix+'rust-capabilities.json')),rawRustSHA256=sha(rust),formattedRustSHA256=sha(target.read_bytes()),expectedRust=oracle['rustPin'],actualProgramSHA256={n:sha(b) for n,b in sorted(programs.items())},expectedPrograms=oracle['programPins'],**check)
                result['cases'].append(entry);result['checked']+=1
                if not check['rustEqual'] or not check['programsEqual']:
                    delta=out/('delta-%02d'%i);delta.mkdir();(delta/'expected.rs').write_bytes(oracle['rust'])
                    (delta/'rust.diff').write_text(''.join(difflib.unified_diff(oracle['rust'].decode().splitlines(True),target.read_text().splitlines(True),fromfile='protected',tofile='formatted-copy')))
                    for n in sorted(set(programs)|set(oracle['programs'])):
                        if programs.get(n) != oracle['programs'].get(n):
                            if n in programs:(delta/('actual-'+n)).write_bytes(programs[n])
                            if n in oracle['programs']:(delta/('expected-'+n)).write_bytes(oracle['programs'][n])
                save('cases.json',result['cases']);tick()
        need(result['checked'] == 75 and sum(len(r['actualProgramSHA256']) for r in result['cases']) == 67,'whole75/67 comparison coverage')
        need(all(c['rustEqual'] and c['programsEqual'] for c in result['cases']),'protected whole Rust/Program oracle mismatches; no update allowed')
        result['status']='CAPTURED_CURRENT75_FORMAT_ORACLES_MATCH_NOT_ADMITTED'
    except BaseException as ex:
        result['error']=repr(ex)
    result['inputPins']=list(watched.values());result['seconds']=time.monotonic()-start
    return 0 if final_result(out,result,tick,guards) != 'FAILED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
