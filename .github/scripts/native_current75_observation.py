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

"""Fixed native compiler observations and modern213; never corpus admission."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
POLICY = '.github/scripts/native_current75_observation.json'
SOURCE69 = '430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8'
POLICY_SHA256 = 'f2308e39d90172c25679714259d1a7dce0b9571379799a1a02a1303ab59b7196'
MAX_OUTPUT = 512*1024**2
GLOBAL_SECONDS = 1320  # bootstrap120 + observations600 + modern213600, including finalization
CORE = ['.github/scripts/native_current75_observation.py', POLICY,
        '.github/scripts/stage_current_emission_ci.py', '.github/scripts/current_emission_payload.py',
        '.github/scripts/check_original_fixture_routes.py', '.github/scripts/original_fixture_routes.json',
        'tools/compact-rust-backend/check_fixture_outputs.py', 'tools/compact-rust-backend/fixture_inventory.py',
        'tools/compact-rust-backend/fixture_registry.json', 'tools/compact-rust-backend/source_consumer_gate.py',
        'tools/compact-rust-backend/current_emission_derived_gate.py',
        'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py',
        'tools/compact-rust-backend/current_emission_source430_gate.py',
        'tools/compact-rust-backend/current_emission_gate.py', 'tools/compact-rust-backend/current_artifact_gate.py',
        'tools/compact-rust-backend/normal_unit_identity.py',
        'tools/compact-rust-backend/tests/current-emission-payload.json',
        'tools/compact-rust-backend/tests/current-emission-payload.tar.gz', 'flake.nix', 'flake.lock', 'rust-toolchain.toml']


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def body(root, name):
    need(type(name) is str and not name.startswith('/') and all(p not in ('', '.', '..') for p in name.split('/')), 'relative fixed role required')
    p = root
    for part in name.split('/'):
        p = p/part
        need(not p.is_symlink(), 'aliased role refused')
    need(stat.S_ISREG(p.lstat().st_mode), 'ordinary fixed role required')
    return p.read_bytes()


def policy_rows(value):
    need(set(value) == {'schema', 'source69', 'cases'} and value['schema'] == 'native-current75-observation-policy/v1' and value['source69'] == SOURCE69, 'fixed policy schema/source')
    cases = value['cases']
    need(type(cases) is list and len(cases) == 75 and [c['ordinal'] for c in cases] == list(range(75)), 'complete75 ordinal domain')
    need(len({c['original'] for c in cases}) == len({c['current'] for c in cases}) == 75, 'duplicate sources')
    for c in cases:
        need(set(c) == {'ordinal', 'original', 'originalSHA256', 'current', 'currentSHA256', 'frontendFlags', 'capabilities', 'programNames', 'zkirNames'}, 'fixed case fields')
        for k in ('original', 'current'):
            need(type(c[k]) is str and not c[k].startswith('/') and all(p not in ('', '.', '..') for p in c[k].split('/')) and c[k].endswith('.compact'), 'finite source path')
            need(re.fullmatch('[0-9a-f]{64}', c[k+'SHA256']) is not None, 'source digest')
        need(c['frontendFlags'] in ([], ['--rust-functional-ledger9']), 'fixed owner profile')
        need(type(c['programNames']) is list and len(c['programNames']) == len(set(c['programNames'])) and all(re.fullmatch(r'program-[0-9]+\.json', p) for p in c['programNames']), 'fixed Program names')
    need(sum(c['frontendFlags'] == [] for c in cases) == 48 and sum(bool(c['frontendFlags']) for c in cases) == 27 and sum(len(c['programNames']) for c in cases) == 67, '48/27/67 domain')
    return cases


def context(env):
    need(__debug__ and env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch', 'manual nonoptimized entry only')
    need(env.get('NATIVE_CURRENT75_OBSERVATION_ONLY') == 'true' and env.get('NATIVE_COMPILER_MATERIAL_ONLY') == env.get('CURRENT75_INVENTORY_ONLY') == 'false', 'exclusive explicit observation mode')
    sha = env.get('GITHUB_SHA', '')
    need(re.fullmatch('[0-9a-f]{40}', sha) and env.get('EXPECTED_SHA') == sha, 'exact expected SHA')
    repository=env.get('GITHUB_REPOSITORY', '')
    need(re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) and all(part not in ('.','..') for part in repository.split('/')), 'canonical repository without dot/traversal segments')
    for k in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'):
        need(re.fullmatch('[1-9][0-9]*', env.get(k, '')), 'run identity')
    return dict(repository=env['GITHUB_REPOSITORY'], source_sha=sha, system='x86_64-linux', run_id=env['GITHUB_RUN_ID'], run_attempt=env['GITHUB_RUN_ATTEMPT'])


def native():
    need(sys.platform == 'linux' and platform.machine() == 'x86_64' and os.getuid() != 0 and os.environ.get('RUNNER_OS') == 'Linux' and os.environ.get('RUNNER_ARCH') == 'X64', 'native non-root LinuxX64 only')


def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=ROOT, timeout=20)


def input_snapshot(cases, committed=False):
    recipe = json.loads(body(ROOT, '.github/scheme-ci/current.json'))
    paths = sorted(set(CORE + [p for c in cases for p in (c['original'], c['current'])] + [r['path'] for r in recipe['source69']]))
    rows = []
    for p in paths:
        raw = body(ROOT, p)
        if committed:
            need(raw == git('show', 'HEAD:'+p), 'clean committed input: '+p)
        st=(ROOT/p).lstat()
        rows.append(dict(path=p, bytes=len(raw), sha256=digest(raw), state=[st.st_dev,st.st_ino,st.st_uid,st.st_gid,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_nlink]))
    for c in cases:
        for k in ('original', 'current'):
            need(digest(body(ROOT, c[k])) == c[k+'SHA256'], 'source policy pin: '+c[k])
    source = [dict(path=r['path'], bytes=len(body(ROOT, r['path'])), sha256=digest(body(ROOT, r['path']))) for r in recipe['source69']]
    need(len(source) == 69 and len({r['path'] for r in source}) == 69 and digest(json.dumps(sorted(source, key=lambda r:r['path']), sort_keys=True, separators=(',', ':')).encode()) == SOURCE69, 'physical Source69 triples430')
    return rows


def tree_rows(root, live=False):
    rows = []
    for p in root.rglob('*'):
        try:
            s = p.lstat()
        except FileNotFoundError:
            if live:
                continue
            raise
        need(not stat.S_ISLNK(s.st_mode), 'output aliases refused')
        if stat.S_ISREG(s.st_mode):
            rows.append(dict(path=p.relative_to(root).as_posix(), bytes=s.st_size))
        else:
            need(stat.S_ISDIR(s.st_mode), 'ordinary output namespace')
    return rows


def named_capability_rows(rows):
    """Compare named capabilities without changing the report's declaration order."""
    need(type(rows) is list and all(type(row) is dict and type(row.get('name')) is str and row['name'] for row in rows), 'nonempty capability names required')
    need(len({row['name'] for row in rows}) == len(rows), 'duplicate capability names refused')
    return sorted(rows, key=lambda row: row['name'])


def check_pair(case, sdk, raw):
    for name in ('compact-rust-ir.json', 'compact-rust-origins.raw.json'):
        need(body(sdk, 'contract/'+name) == body(raw, 'contract/'+name), 'whole SDK/raw pair: '+name)
    cap = json.loads(body(sdk, 'contract/rust-capabilities.json'))
    required = ('name', 'proof_required', 'recorded', 'observed_call', 'recording_status')
    optional = ('recording_unavailable', 'observed_call_unavailable')
    need(cap['schema_version'] == 3 and named_capability_rows([{**{k:c[k] for k in required}, **{k:c.get(k) for k in optional}} for c in cap['circuits']]) == named_capability_rows(case['capabilities']), 'original capability/refusal laws')
    programs = sorted(p.name for p in (sdk/'contract/checked-programs').glob('*.json'))
    need(programs == case['programNames'], 'complete Program membership')
    need(sorted(p.name for p in sdk.rglob('*.zkir')) == case['zkirNames'], 'complete original zkir roster')
    return dict(wholeIRPair=True, wholeOriginsPair=True, programNames=programs, capabilities=cap['circuits'])



def seal_result(out, result, start, clock=time.monotonic, free=None):
    """Retain raw first, then classify after all hashes and result serialization."""
    free = free or (lambda: shutil.disk_usage(out).free)
    need(result['qualified'] is False and result['source69Issued'] is False, 'observation cannot issue qualification')
    requested, prior = result['status'], result.get('error')
    path=out/'result.json'
    def write():
        raw=(json.dumps(result,indent=2)+'\n').encode();need(len(raw)<=1024**2,'bounded final receipt');path.write_bytes(raw)
    def final():
        need(sum(r['bytes'] for r in tree_rows(out))<=MAX_OUTPUT,'final output512MiB cap')
        need(free()>=50*1024**3,'final live50GiB floor')
        need(clock()-start<GLOBAL_SECONDS,'final1320 deadline')
    result.update(status='FAILED',error=prior or 'sealing incomplete');write()
    try:
        rows=[]
        for row in tree_rows(out):
            if row['path'] not in ('result.json','full-output-index.json'):
                rows.append(dict(row,sha256=digest((out/row['path']).read_bytes())))
        raw=(json.dumps(rows,indent=2)+'\n').encode()
        need(sum(r['bytes'] for r in tree_rows(out))+len(raw)<=MAX_OUTPUT,'index/output512MiB cap')
        (out/'full-output-index.json').write_bytes(raw);final()
        result.update(status=requested,error=prior);write();final()
    except BaseException as ex:
        result.update(status='FAILED',error=prior or repr(ex));write()
    return result['status']



def phase_finished(end, label, clock=time.monotonic):
    need(clock() < end, 'strict '+label+' deadline after full retention/accounting')


def formatter_command(rustup):
    return [rustup, 'which', '--toolchain', '1.99.0', 'rustfmt']


def formatter_path(raw):
    value=raw.decode('utf-8').strip();p=Path(value)
    need(p.is_absolute() and p==p.resolve(strict=True) and stat.S_ISREG(p.lstat().st_mode) and p.lstat().st_mode & 0o111, 'canonical ordinary actual1.99 rustfmt required')
    return p


def consumer_io(out,env,deadline,steps):
    def save(name, value):
        raw=(json.dumps(value, indent=2)+'\n').encode(); p=out/name; old=p.stat().st_size if p.exists() else 0
        need(sum(r['bytes'] for r in tree_rows(out))+len(raw)-old <= MAX_OUTPUT, 'receipt512MiB cap')
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(raw)
    def limits():
        need(sum(r['bytes'] for r in tree_rows(out)) <= MAX_OUTPUT, 'complete output512MiB cap')
        need(shutil.disk_usage(out).free >= 50*1024**3, 'native live50GiB floor')
        need(time.monotonic() < deadline, 'strict final1320 deadline')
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
                    if shutil.disk_usage(out).free < 50*1024**3: reason='live50GiB floor'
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


def observe_current75(cases,out,forwarder,scheme,run,save,deadline,observed,steps):
    phase_end=min(deadline,time.monotonic()+600)
    for c in cases:
        i=c['ordinal'];sdk=out/f'sdk/fixture-{i:02}';raw=out/f'raw/fixture-{i:02}';sdk.parent.mkdir(exist_ok=True);raw.parent.mkdir(exist_ok=True)
        run(f'sdk-{i:02}', [str(forwarder),'--target','rust','--skip-zk','--feature-zkir-v3',*c['frontendFlags'],c['current'],str(sdk)],120,phase_end)
        run(f'raw-{i:02}', [scheme,'--emit-rust-ir','--feature-zkir-v3','--skip-zk','--skip-ts',c['current'],str(raw)],120,phase_end)
        observed.append(dict(ordinal=i, source=c['current'], checks=check_pair(c,sdk,raw)));save('current75.json',observed)
    need(len(observed)==75 and len([s for s in steps if s['label'].startswith(('sdk-','raw-'))])==150, 'complete150 observations')
    phase_finished(phase_end,'observations600')


def check_modern213(out,env,package,scheme,run,deadline):
    (out/'modern-tmp').mkdir()
    env.update(TMPDIR=str(out/'modern-tmp'), COMPACTC=package+'/bin/compactc', COMPACTC_SCHEME=scheme, COMPACT_RUST_RUNTIME_DIR=package+'/share/compactc')
    modern_end=min(deadline,time.monotonic()+600)
    modern=run('modern213', [sys.executable,'-B','.github/scripts/check_original_fixture_routes.py','--route','modern','--package',package],600,modern_end)
    need(modern.read_bytes().splitlines()[-1:]==[b'Checked 213 fixtures; 0 stale; 0 failed'], 'whole modern213 owner accounting')
    phase_finished(modern_end,'modern213600')


SOURCE430_PREFIX='tools/compact-rust-backend/tests/current-emission-corpus-source430/'
SOURCE430_FILES={SOURCE430_PREFIX+p for p in ('admission.json','reproduction.json','authority/root-policy.json','authority/issuance.json','authority/issuance.json.asc','authority/current-source.json','authority/qualification-map.json')}
SOURCE430_SIGNER='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844'


def source430_options(args):
    values=[getattr(args,'source430_'+name,None)for name in ('policy','policy_signature','inputs_root')]
    need(not any(v is not None for v in values)or all(v is not None for v in values),'Source430 policy/signature/inputs-root are all-or-none')
    if values[0]is None:return False
    need(args.mode=='observe','Source430 hydration requires explicit observe mode')
    policy,signature,inputs=values
    need(type(policy)is str and policy.startswith('.github/')and signature==policy+'.asc'
        and '\\'not in policy and all(p not in ('','.','..')for p in policy.split('/')),'separate canonical delegation/signature paths required')
    need(isinstance(inputs,Path)and inputs.is_absolute(),'explicit absolute Source430 inputs-root required')
    return True


def source430_stamp(path):
    value=path.lstat()
    need(stat.S_ISREG(value.st_mode)and value.st_nlink==1 and not path.is_symlink(),'ordinary single-link Source430 role required')
    return [value.st_dev,value.st_ino,value.st_uid,value.st_gid,value.st_mode,value.st_size,value.st_mtime_ns,value.st_ctime_ns,value.st_nlink]


def source430_pin(root,pin,read=True):
    need(type(pin)is dict and set(pin)=={'path','bytes','sha256'}and type(pin['path'])is str
        and type(pin['bytes'])is int and 0<=pin['bytes']<=69945406 and type(pin['sha256'])is str
        and re.fullmatch('[a-f0-9]{64}',pin['sha256']),'whole bounded Source430 role pin required')
    name=pin['path'];need(not name.startswith('/')and '\\'not in name and all(p not in ('','.','..')for p in name.split('/')),'relative Source430 role')
    path=root
    for part in name.split('/'):
        path=path/part;need(not path.is_symlink(),'Source430 role ancestor alias')
    state=source430_stamp(path);need(state[5]==pin['bytes'],'Source430 physical role size differs')
    raw=None
    if read:
        need(pin['bytes']<=4*1024**2,'Source430 retained metadata4MiB bound')
        raw=body(root,name);need(len(raw)==pin['bytes']and digest(raw)==pin['sha256'],'Source430 physical body differs')
    need(source430_stamp(path)==state,'Source430 role changed while reading')
    return raw,state


def source430_final(states):
    for row in states:
        _,state=source430_pin(ROOT,row['pin'],read=False)
        need(state==row['state'],'Source430 post-observation physical role changed')


def check_source430(args,out,ctx,forwarder,scheme,package,env,run,save,limits,deadline,states):
    """Explicit signature-authenticated optional phase, within the original1320s."""
    phase_end=min(deadline,time.monotonic()+600);limits()
    evidence=out/'source430-authority';evidence.mkdir(mode=0o700)
    need(stat.S_IMODE(evidence.lstat().st_mode)==0o700,'fresh Source430 evidence700 required')
    cjson=json.dumps(ctx,separators=(',',':'))
    stdout=run('source430-hydrate',['/usr/bin/python3.14','-I','-S','-B','.github/scripts/source430_native_entry.py','hydrate',
        '--policy',args.source430_policy,'--policy-signature',args.source430_policy_signature,
        '--inputs-root',str(args.source430_inputs_root),'--source-sha',ctx['source_sha'],'--context',cjson,'--evidence-root',str(evidence)],600,phase_end)
    summary=json.loads(stdout.read_bytes())
    need(summary==dict(status='SOURCE430_DELEGATED_INPUTS_HYDRATED_NOT_QUALIFIED',qualified=False,receipt=str(evidence/'caller-receipt.json')),'actual isolated caller completion required')
    receipt_raw=body(evidence,'caller-receipt.json');need(len(receipt_raw)<=1024**2,'caller receipt1MiB bound');receipt=json.loads(receipt_raw)
    need(receipt['schema']=='root-delegated-source430-hydration-caller-receipt/v1'and receipt['scope']=='BYTE_INPUT_CONSISTENCY_ONLY'
        and receipt['context']==ctx and receipt['qualified']is False and receipt['source69Issued']is False
        and receipt['signaturePurpose']=='ROOT_DELEGATION'and receipt['delegation']['verificationMethod']=='GPGV_EXACT_PINNED_PUBLIC_KEYRING'
        and receipt['delegation']['fingerprint']==SOURCE430_SIGNER,'actual separate Root-delegation receipt required')
    root_state=ROOT.lstat();need(receipt['rootIdentity']==[root_state.st_dev,root_state.st_ino,root_state.st_uid,root_state.st_mode],'caller Root identity differs')
    outputs=receipt['outputs'];need(type(outputs)is dict and set(outputs)==SOURCE430_FILES,'complete seven actual hydrated roles required')
    need(receipt['currentSources']==outputs[SOURCE430_PREFIX+'authority/current-source.json'],'caller current manifest/output pin differs')
    for name,pin in outputs.items():
        need(pin['path']==name,'caller output role differs');raw,_=source430_pin(ROOT,pin)
        target=out/'source430-installed'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);limits()
    admission=outputs[SOURCE430_PREFIX+'admission.json'];reproduction=outputs[SOURCE430_PREFIX+'reproduction.json'];authority=outputs[SOURCE430_PREFIX+'authority/qualification-map.json']
    # Hold the precise states BEFORE the checker hashes every static/current
    # role; repeat them afterward and through the original150/213. Retain all
    # per-run bytes/context and the signed static-index reference.
    current,_=source430_pin(ROOT,receipt['currentSources']);current=json.loads(current)
    need(current['schema']=='original7-current-source/v1'and current['executionCommit']==ctx['source_sha']and current['trackedSourceClean']is True
        and type(current['rows'])is list and 0<len(current['rows'])<=130 and len({r['path']for r in current['rows']})==len(current['rows']),'actual current manifest required')
    subject_raw=body(evidence,'delegation-gpg/policy.json');need(digest(subject_raw)==receipt['delegation']['policySHA256'],'verified delegation body differs')
    subject=json.loads(subject_raw);index_pin=subject['inputs']['staticIndex']
    index_raw,_=source430_pin(args.source430_inputs_root,index_pin);index=json.loads(index_raw)
    need(type(index)is dict and set(index)=={'staticFiles','controlFiles'}and len(index['staticFiles'])==109,'actual authenticated static109 index required')
    (out/'source430-static-index.json').write_bytes(index_raw);limits()
    pins={p['path']:p for p in index['staticFiles']};pins.update(outputs)
    for row in current['rows']:
        pin={k:row[k]for k in ('path','bytes','sha256')};raw,state=source430_pin(ROOT,pin)
        need(state[4]&0o777==row['mode'],'current Source physical mode differs')
        target=out/'source430-source-inputs'/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);pins[row['path']]=pin;limits()
    need(len(pins)<=256,'unchanged Source430 snapshot pin budget')
    for pin in pins.values():
        _,state=source430_pin(ROOT,pin,read=False);states.append(dict(pin=pin,state=state))
    save('source430-final-states.json',states)
    tmp=out/'source430-tmp';tmp.mkdir();before_env=dict(env);env.update(TMPDIR=str(tmp),COMPACTC=str(forwarder),COMPACTC_SCHEME=scheme,COMPACT_RUST_RUNTIME_DIR=package+'/share/compactc')
    try:
        checked=run('source430-current75',[sys.executable,'-B','tools/compact-rust-backend/check_fixture_outputs.py','--fixture-source','current',
            '--current-emission-schema','corpus-source430-v2','--current-emission-admission',admission['path'],'--current-emission-admission-sha256',admission['sha256'],
            '--current-emission-reproduction-admission',reproduction['path'],'--current-emission-reproduction-admission-sha256',reproduction['sha256'],
            '--current-emission-v2-map',authority['path'],'--current-emission-v2-map-sha256',authority['sha256'],
            '--current-emission-compiler-import-context',cjson],600,phase_end)
        need(checked.read_bytes().splitlines()[-1:]==[b'Checked 75 fixtures; 0 stale; 0 failed'],'whole Source430 checker75 accounting')
    finally:
        env.clear();env.update(before_env)
    source430_final(states)
    save('source430-check.json',dict(schema='native-source430-delegated-current75-check/v1',checked=75,currentContext=ctx,
        callerReceipt=dict(path='source430-authority/caller-receipt.json',bytes=len(receipt_raw),sha256=digest(receipt_raw)),outputs=outputs,
        qualified=False,source69Issued=False,compilerAndFormatterOutputsTransient=True,scope='Separate Root-delegated75 whole Rust/Program owner comparison; no proofs/fullCI/arming'))
    limits();phase_finished(phase_end,'Source430600')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=('authorize', 'observe'))
    ap.add_argument('--output', type=Path)
    ap.add_argument('--source430-policy')
    ap.add_argument('--source430-policy-signature')
    ap.add_argument('--source430-inputs-root',type=Path)
    a = ap.parse_args();source430_requested=source430_options(a)
    ctx = context(os.environ); native()
    need(git('rev-parse', 'HEAD').decode().strip() == ctx['source_sha'] and not git('status', '--porcelain', '--untracked-files=no'), 'exact clean issuer before overlays')
    policy_raw=body(ROOT, POLICY); need(digest(policy_raw)==POLICY_SHA256, 'Source-pinned full policy body')
    cases = policy_rows(json.loads(policy_raw))
    before = input_snapshot(cases, committed=True)
    need(shutil.disk_usage(ROOT).free >= 50*1024**3, 'native startup50GiB floor before costly work')
    if a.mode == 'authorize':
        need(a.output is None, 'authorization creates no resources')
        print(json.dumps(dict(schema='native-current75-observation-authorization/v1', context=ctx, source69=SOURCE69, cases=75, qualified=False, source69Issued=False)))
        return
    need(a.output is not None and a.output == Path(os.environ['RUNNER_TEMP'])/'native-current75-observation/observations' and not a.output.exists(), 'exclusive fixed receipt root')
    material = a.output.parent/'material/result.json'
    m = json.loads(material.read_bytes())
    need(m['schema'] == 'native-compiler-material-only/v1' and m['status'] == 'NATIVE_COMPILER_MATERIAL_IMPORTED_NOT_QUALIFIED' and m['qualified'] is False, 'actual same-run material required')
    mc = m['context']
    for mk, ck in [('repository','repository'),('sourceSHA','source_sha'),('runID','run_id'),('runAttempt','run_attempt'),('system','system')]:
        need(mc[mk] == ctx[ck], 'material context mismatch')
    need(mc['artifactID'] == os.environ.get('ARTIFACT_ID') and mc['producerAttempt'] == os.environ.get('COMPILER_PRODUCER_ATTEMPT'), 'independent producer fields')
    ctx.update(producer_attempt=mc['producerAttempt'], artifact_id=mc['artifactID'])
    out = a.output; out.mkdir(); start = time.monotonic(); deadline = start+GLOBAL_SECONDS; steps=[]; observed=[]; error=None; status='FAILED'; tools=[]; captured_source=None;source430_states=[];source430_checked=False
    env = {k:v for k,v in os.environ.items() if k not in ('GH_TOKEN','GITHUB_TOKEN','ACTIONS_RUNTIME_TOKEN','COMPACTC','COMPACTC_SCHEME','COMPACT_RUST_RUNTIME_DIR','COMPACT_PATH','CHEZSCHEMELIBDIRS') and not k.startswith('COMPACT_')}
    env.update(PYTHONDONTWRITEBYTECODE='1', GIT_OPTIONAL_LOCKS='0', COMPACT_PATH='')
    forwarder = ROOT/'tools/compact-rust-backend/tests/current-emission-native/compiler/compactc'
    imported = json.loads((forwarder.parents[1]/'import.json').read_bytes())
    need(imported['context'] == ctx and imported['qualified'] is False, 'actual imported forwarder context')
    package = imported['nix']['output']; scheme=package+'/bin/compactc-scheme'
    save,limits,run=consumer_io(out,env,deadline,steps)
    try:
        save('inputs-before.json', before); save('context.json', ctx); save('owned-resources.json', dict(owner='native-current75-observation', output=str(out), status='RETAINED_FOR_DATA_AUDIT'))
        bootstrap=min(deadline, start+120)
        rustup=shutil.which('rustup');need(rustup is not None,'installed Rust1.99 toolchain required')
        rp=Path(rustup).resolve(strict=True)
        rustup_row=dict(invoked=rustup,physical=str(rp),bytes=rp.stat().st_size,sha256=digest(rp.read_bytes()),mode=rp.lstat().st_mode)
        tools.append(rustup_row);save('rustup-tool.json',rustup_row)
        fmtlog=run('rustfmt-physical',formatter_command(rustup),20,bootstrap);fmt=formatter_path(fmtlog.read_bytes())
        # The unchanged modern owner invokes rustfmt by name; pin its real1.99
        # toolchain binary and put that directory first, rather than a rustup shim.
        env.update(PATH=str(fmt.parent)+os.pathsep+env.get('PATH',''),RUSTUP_TOOLCHAIN='1.99.0',RUSTUP_AUTO_INSTALL='0')
        for name, tool in [('python',sys.executable),('rustup',rustup),('rustfmt',str(fmt)),('nix',shutil.which('nix')),('compiler',str(forwarder)),('scheme',scheme)]:
            need(tool is not None, 'required native tool'); p=Path(tool).resolve(strict=True)
            toolrow=dict(invoked=tool, physical=str(p), bytes=p.stat().st_size, sha256=digest(p.read_bytes()), mode=p.lstat().st_mode)
            if name!='rustup':tools.append(toolrow);save(name+'-tool.json',toolrow)
            else:need(toolrow==rustup_row,'rustup changed during physical formatter selection')
            run(name+'-version', [tool, '--version'], 20, bootstrap)
        cjson=json.dumps(ctx, separators=(',', ':'))
        cap=run('source-capture', [sys.executable,'-B','.github/scripts/stage_current_emission_ci.py','capture','--source-sha',ctx['source_sha'],'--compiler-import-context',cjson],120,bootstrap)
        captured=json.loads(cap.read_bytes()); sourcepin=captured['capture']
        run('historical-payload', [sys.executable,'-B','.github/scripts/current_emission_payload.py','--root',str(ROOT),'--archive',str(ROOT/'tools/compact-rust-backend/tests/current-emission-payload.tar.gz'),'--archive-sha256',captured['archiveSHA256']],120,bootstrap)
        staged=run('source-stage', [sys.executable,'-B','.github/scripts/stage_current_emission_ci.py','stage','--source-sha',ctx['source_sha'],'--compiler-import-context',cjson,'--source-capture-sha256',sourcepin['sha256']],120,bootstrap)
        st=json.loads(staged.read_bytes())
        for pin in (sourcepin, st['staging'], st['reproduction']):
            raw=body(ROOT,pin['path']);need(len(raw)==pin['bytes'] and digest(raw)==pin['sha256'], 'Source-v2 physical pin'); dest=out/'source-v2'/Path(pin['path']).name;dest.parent.mkdir(exist_ok=True);dest.write_bytes(raw)
        captured_source=json.loads(body(ROOT,sourcepin['path']))
        repro=json.loads(body(ROOT,st['reproduction']['path']));need(repro['schema']=='compact-current-emission-nix-forwarder-reproduction/v2' and repro['compilerSource']==json.loads(body(ROOT,sourcepin['path']))['compilerSource'], 'genuine Source-v2 required')
        for row in before:
            p=out/'source-inputs'/row['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body(ROOT,row['path']))
        phase_finished(bootstrap,'bootstrap120')
        if source430_requested:
            check_source430(a,out,ctx,forwarder,scheme,package,env,run,save,limits,deadline,source430_states);source430_checked=True
        observe_current75(cases,out,forwarder,scheme,run,save,deadline,observed,steps)
        check_modern213(out,env,package,scheme,run,deadline)
        status='NATIVE_CURRENT75_OBSERVATIONS_AND_MODERN213_PASSED_NOT_ADMITTED'
    except BaseException as ex:
        error=repr(ex);(out/'failure-traceback.txt').write_text(traceback.format_exc())
    finally:
        try:
            after=input_snapshot(cases);need(before==after,'source input changed');save('inputs-after.json',after)
            for row in tools:
                p=Path(row['physical']);need(p==p.resolve(strict=True) and p.stat().st_size==row['bytes'] and digest(p.read_bytes())==row['sha256'] and p.lstat().st_mode==row['mode'],'tool physical/body changed')
            save('tools-after.json',tools)
            if captured_source is not None:
                import current_emission_payload as payload
                held=payload.Root(ROOT)
                try:
                    st=ROOT.lstat();need(captured_source['rootIdentity']==[st.st_dev,st.st_ino,st.st_uid,st.st_mode],'captured Root rebound')
                    for path,state in captured_source['states'].items():held.read(path,tuple(state))
                finally:held.close()
                save('source-v2-final-barrier.json',dict(allCapturedStatesUnchanged=True,rootIdentity=captured_source['rootIdentity']))
            if source430_requested:
                source430_final(source430_states);save('source430-post-observation-barrier.json',dict(allReachedStatesUnchanged=True,states=len(source430_states)))
            limits()
        except BaseException as ex:error=error or repr(ex)
        if error is not None:status='FAILED'
        result=dict(schema='native-current75-observation/v1',status=status,error=error,context=ctx,source69=SOURCE69,source69Issued=False,qualified=False,observedCases=len(observed),compilerCommands=sum(s['label'].startswith(('sdk-','raw-')) for s in steps),modern213Reached=any(s['label']=='modern213' for s in steps),seconds=time.monotonic()-start,scope='Native150 compiler observations and separately original modern213 only; no corpus/default75/full289/privateScope76/nativecompiled7/frameworkarming/semantic/keys/proofs/fullCI/merge admission')
        if source430_requested:result.update(source430Requested=True,source430Passed=source430_checked,source430Checked=75 if source430_checked else None,source430HydrationReached=any(s['label']=='source430-hydrate'for s in steps),source430CheckerReached=any(s['label']=='source430-current75'for s in steps),compilerCommandsScope='Original sdk-/raw- observations only; nested Source430 checker is separate',source430Scope='Separate Root-delegated byte-oracle comparison only; per-run signature is Root delegation, not new issuance/qualification')
        status=seal_result(out,result,start)
    raise SystemExit(0 if status!='FAILED' else 1)


if __name__ == '__main__':
    main()
