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

"""Finite Root-delegated Source430 hydration; never a signer or qualifier.

Only the isolated Source430 entry may execute this caller. A detached F885
signature authenticates the finite delegation before installation or rendering.
The current manifest is derived from actual Git, never copied from an archive.
"""
import sys
_boot=globals().get('__current75_bootstrap__')
if _boot is None or not _boot.isolated():raise SystemExit('use source430_native_entry with python -I -S -B')
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
from types import SimpleNamespace
import authorize_current_emission_corpus as legacy
import current_emission_payload as payload
import stage_current_emission_ci as native
import current_emission_derived_gate as history
import current_emission_source430_gate as gate
import source430_v2_evidence as v2
import source430_static_transport as transport
import source430_hydration as hydration

ROOT=Path(__file__).absolute().parents[2]
SELF='.github/scripts/authorize_source430_inputs.py'
KEY=legacy.KEY
KEY_SHA=legacy.KEY_SHA
SIGNER=legacy.SIGNER
SOURCE69='430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8'
SCHEMA='root-delegated-source430-hydration-policy/v1'
PURPOSE='CURRENT75_BYTE_EQUALITY_INPUTS_HYDRATION_ONLY'
INPUTS={'staticArchive','staticIndex','staticTemplate','expectedRoles','archivedCapture','captureIndex','runtimeWrapper','sidecar'}
EXCLUDED=['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE','FULL_DEFAULT_NIX_SUITE']
ARCHIVE=dict(path='source430-static.tar.gz',bytes=84456454,sha256='b6dd3cf95c691910324331682bd0640cc4c0446a70c491edb1d244d365bb6b14')
INDEX=dict(path='source430-static-index.json',bytes=28725,sha256='67289fbe394acf1c1a3fbba7c648ae794bb1511cd76eab00ed0d001cddf07773')
AUDIENCES={('.github/workflows/build-compiler.yml','fixture-freshness'):['pull_request','schedule','workflow_dispatch'],
 ('.github/workflows/rust-backend-checks.yml','native-current75-observation-consumer'):['workflow_dispatch']}
# Deliberate platform admission, not discovery or a new Python qualification.
PYTHON={'basePrefix':'/usr','executable':{'path':'/usr/bin/python3.14','bytes':7468968,'sha256':'be9a2a5eada8c89c1c399fdfb8397179e877c20d8db0739c802f726d4d0e69fd'},
 'implementation':'cpython','version':'3.14.4 (main, Aug 20 2026, 10:41:58) [GCC 15.2.0]',
 'flags':{'bytecodeOff':True,'ignoreEnvironment':1,'isolated':1,'noSite':1,'noUserSite':1,'optimize':0,'safePath':True},
 'initialSearchPath':['/usr/lib/python314.zip','/usr/lib/python3.14','/usr/lib/python3.14/lib-dynload'],
 'platformTrust':'ROOT_ADMITTED_NON_JOB_WRITABLE_ISOLATED_PYTHON_STDLIB_BOUNDARY'}


def need(ok,message):
    if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def data(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def obj(raw):
    def unique(pairs):
        value={}
        for k,v in pairs:need(k not in value,'duplicate metadata field');value[k]=v
        return value
    value=json.loads(raw,object_pairs_hook=unique);need(type(value)is dict,'metadata object required');return value

def pin(p):
    need(type(p)is dict and set(p)=={'path','bytes','sha256'},'whole role pin required')
    v2.relative(p['path'])
    need(type(p['bytes'])is int and 0<=p['bytes']<=96*1024**2 and type(p['sha256'])is str
        and re.fullmatch('[a-f0-9]{64}',p['sha256']),'bounded whole role pin required');return p

def write(root,name,raw,allowed):
    need(name in allowed and len(raw)<=4*1024**2,'undeclared bounded hydration output')
    parent,leaf,chain,opened=root.parent(name,create=True);fd=None
    try:
        root.check_parent(chain);fd=os.open(leaf,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        pending=memoryview(raw)
        while pending:
            n=os.write(fd,pending);need(n>0,'short hydration write');pending=pending[n:]
        os.fchmod(fd,0o444);os.fsync(fd);s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode)and s.st_nlink==1 and s.st_uid==os.getuid()
            and payload.stamp(s)==payload.stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False)),'hydration destination rebound')
        root.files[name]=payload.stamp(s);root.check_parent(chain)
    finally:
        if fd is not None:os.close(fd)
        for fd in reversed(opened):os.close(fd)
    need(root.read(name,root.files[name])[0]==raw,'written hydration body differs')
    return dict(path=name,bytes=len(raw),sha256=sha(raw))

def policy_contract(p,key,env,read,*,fixed_profile='source430',history_bridge=False):
    profile=hydration.require_fixed_profile(fixed_profile)
    readable='currentReadableRust75'in p
    if readable:
        import current_emission_history_bridge as bridge
        need(profile in ('d2',hydration.PR831_PROFILE) and history_bridge and p['currentReadableRust75']==bridge.readable75_contract(),'explicit signed D2 readable75 contract required')
        for role in bridge.READABLE75_PINS.values():read(pin(role))
    current=profile==hydration.PR831_PROFILE and 'currentCompilerReuse'in p
    need(set(p)==({'currentCompilerReuse'}if current else set())|({'currentReadableRust75'}if readable else set())|({'historyBridge'}if history_bridge else set())|({'semanticBridge','historicalSignedSubject','predecessor'}if profile in ('d2',hydration.PR831_PROFILE)else{'semanticBridge','historicalSignedSubject'}if profile=='e08'else set())|{'schema','purpose','caller','code','repository','workflow','events','inputs','systemTools','source69SHA256','key','authorizedActions','notQualifiedFor','qualifiedFor','bootstrap','python'}
        and p['schema']==(hydration.PR831_SUBJECT_SCHEMA if profile==hydration.PR831_PROFILE else hydration.D2_SUBJECT_SCHEMA if profile=='d2'else hydration.E08_SUBJECT_SCHEMA if profile=='e08'else SCHEMA)and p['purpose']==PURPOSE and p['source69SHA256']==SOURCE69
        and p['authorizedActions']==['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS']
        and p['qualifiedFor']==['CURRENT75_BYTE_EQUALITY_INPUTS']and p['notQualifiedFor']==EXCLUDED,'finite Source430 byte-input delegation required')
    if profile==hydration.PR831_PROFILE:
        need(readable and history_bridge and p['historicalSignedSubject']==hydration.E08_HISTORICAL_SUBJECT and p['predecessor']==hydration.PR831_PREDECESSOR,'pr831 predecessor/history differs')
        hydration.pr831_attestation(p)
        if current:
            hydration.current_compiler_reuse_contract(p['currentCompilerReuse'])
            for value in hydration.compiler_reuse_pins():read(value)
        v2.fixed_current_role_limit(obj(read(p['inputs']['expectedRoles'])),history_bridge=p['historyBridge'],fixed_profile=profile,current_compiler_reuse=current)
    if profile=='d2':
        need(p['historicalSignedSubject']==hydration.E08_HISTORICAL_SUBJECT and p['predecessor']==hydration.D2_PREDECESSOR,'d2 fixed predecessor differs')
        hydration.d2_bridge_contract(p['semanticBridge'])
    if profile=='e08':
        need(p['historicalSignedSubject']==hydration.E08_HISTORICAL_SUBJECT,'historical Source430 subject identity differs')
        hydration.e08_bridge_contract(p['semanticBridge'])
    need(p['bootstrap']==_boot.entry_pin and p['python']==PYTHON==_boot.python_contract(),'admitted Python/bootstrap differs')
    need(p['caller']==_boot.code_pins()[SELF]and p['code']=={k:v for k,v in _boot.code_pins().items()if k!=SELF}
        and p['systemTools']==legacy.TOOLS and p['key']==dict(path=KEY,bytes=len(key),sha256=KEY_SHA,fingerprint=SIGNER),'signed caller/code/key/tool domain differs')
    if history_bridge:
        import current_emission_history_bridge as bridge
        need(profile in ('d2',hydration.PR831_PROFILE)and p['historyBridge']==bridge.activation(),'explicit fixed D2 history authority required')
        for role in bridge.AUTHORITY_PINS:read(pin(role))
    for role in p['code'].values():read(pin(role))
    read(pin(p['caller']))
    w=p['workflow']
    need(type(w)is dict and set(w)=={'path','bytes','sha256','job'}and (w['path'],w['job'])in AUDIENCES and p['repository']=='betsudo/compact','fixed workflow/job/repository required')
    if profile in ('e08','d2',hydration.PR831_PROFILE):need((w['path'],w['job'])==('.github/workflows/build-compiler.yml','fixture-freshness'),'e08 is fixture audience only')
    read({k:w[k]for k in ('path','bytes','sha256')})
    need(p['events']==AUDIENCES[(w['path'],w['job'])]and env.get('GITHUB_ACTIONS')=='true'
        and env.get('GITHUB_REPOSITORY')==p['repository']and env.get('GITHUB_JOB')==w['job']
        and env.get('GITHUB_EVENT_NAME')in p['events']and env.get('GITHUB_WORKFLOW_REF')==p['repository']+'/'+w['path']+'@'+env.get('GITHUB_REF',''),
        'actual delegated workflow context differs')
    need(type(p['inputs'])is dict and set(p['inputs'])==INPUTS,'exact eight delegated input roles required')
    for role in p['inputs'].values():pin(role)
    need(p['inputs']['staticArchive']==ARCHIVE and p['inputs']['staticIndex']==INDEX,'fixed Source430 transport differs')
    need(len({p['inputs'][k]['path']for k in INPUTS})==8,'distinct input roles required')

def source_manifest(root,roles,head,git,read,*,workflow_path='.github/workflows/build-compiler.yml',history_bridge=None,fixed_profile='source430',current_compiler_reuse=False):
    limit=v2.fixed_current_role_limit(roles,history_bridge=history_bridge,fixed_profile=fixed_profile,current_compiler_reuse=current_compiler_reuse)
    need(type(roles)is dict and 0<len(roles)<=limit and set(roles.values())=={'consumer','verifier'},'complete finite current role domain required')
    mandatory=set(_boot.code_pins())|{_boot.entry_pin['path'],KEY,gate.SIDECAR,workflow_path}
    need(mandatory<=set(roles),'current manifest omits closed code/key/sidecar')
    rows=[]
    for name,role in sorted(roles.items()):
        v2.relative(name);raw=read(name);committed=git('show',head+':'+name)
        entry=git('ls-tree',head,'--',name).split(b' ',1)[0]
        need(entry in (b'100644',b'100755')and raw==committed,'current Source differs from Git')
        mode=int(entry[3:],8);need(stat.S_IMODE(os.stat(root.path/name,follow_symlinks=False).st_mode)==mode,'current Source physical mode differs')
        rows.append(dict(path=name,bytes=len(raw),sha256=sha(raw),mode=mode,role=role))
    return dict(schema='original7-current-source/v1',executionCommit=head,trackedSourceClean=True,rows=rows)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('policy','policy-signature','inputs-root','source-sha','context','evidence-root'):ap.add_argument('--'+name,required=True)
    ap.add_argument('--fixed-profile',choices=('source430','e08','d2','pr831-cohort-v1'),default='source430')
    ap.add_argument('--history-bridge',choices=('f12-domains-v1',))
    args=ap.parse_args();profile=hydration.require_fixed_profile(args.fixed_profile);start=time.monotonic();_boot.check()
    need(sys.platform=='linux'and os.uname().machine=='x86_64'and os.getuid()!=0,'nonroot Linuxx86 native runner required')
    env=dict(os.environ);need(env.get('GITHUB_ACTIONS')=='true'and _boot.python_contract()==PYTHON,'actual delegated job/admitted Python required')
    before_tools=legacy.tools();os.environ['PATH']='/usr/bin:/bin'
    roots=[];old=None;current_bindings=None;archive=None;readable_snapshot=None;observed={};inputs_seen={}
    def held_root(path):
        r=payload.Root(path);roots.append(r);return r
    root=held_root(ROOT);inputs=held_root(args.inputs_root);e=held_root(args.evidence_root)
    def identity(r):
        r.check();s=os.fstat(r.fd);return [s.st_dev,s.st_ino,s.st_uid,s.st_mode]
    def check_time():
        need(shutil.disk_usage(root.path).free>=30*1024**3,'live30GiB floor required')
        need(time.monotonic()-start<600,'Source430 caller600s deadline')
    def read(name):
        v2.relative(name);raw,state=root.read(name,observed.get(name));observed[name]=state
        need(len(raw)<=4*1024**2,'current metadata4MiB bound');return raw
    def pinned(p):
        pin(p);raw=read(p['path']);need(len(raw)==p['bytes']and sha(raw)==p['sha256'],'current pinned body differs');return raw
    def external(p):
        pin(p);need(p['bytes']<=4*1024**2,'external metadata4MiB bound')
        raw,state=inputs.read(p['path'],inputs_seen.get(p['path']));inputs_seen[p['path']]=state
        need(len(raw)==p['bytes']and sha(raw)==p['sha256'],'signed external role differs');return raw
    def git(*argv):
        check_time();r=subprocess.run(['/usr/bin/git','--no-optional-locks','-c','core.fsmonitor=false',*argv],cwd=root.path,
            env=dict(PATH='/usr/bin:/bin',LANG='C',LC_ALL='C',HOME=str(e.path),GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_SYSTEM='/dev/null',GIT_CONFIG_NOSYSTEM='1'),
            capture_output=True,timeout=min(30,max(.001,600-(time.monotonic()-start))))
        need(r.returncode==0,'current Git command failed');check_time();return r.stdout
    try:
        for a,b in ((root,inputs),(root,e),(inputs,e)):
            need(a.path!=b.path and not a.path.is_relative_to(b.path)and not b.path.is_relative_to(a.path),'disjoint Source/input/evidence roots required')
        need(identity(e)[2]==os.getuid()and stat.S_IMODE(os.fstat(e.fd).st_mode)==0o700 and not list(e.path.iterdir()),'fresh owned evidence700 required')
        need(shutil.disk_usage(root.path).free>=30*1024**3+transport.MAX_BODY+32*1024**2,'startup30GiB plus static/metadata reserve required')
        key=read(KEY);need(sha(key)==KEY_SHA,'fixed F885 key differs')
        need(args.policy_signature==args.policy+'.asc'and not args.policy.startswith(gate.PREFIX),'separate signed delegation/original signature roles required')
        subject=read(args.policy);signature=read(args.policy_signature)
        need(len(subject)<=65536 and len(signature)<=65536,'delegation/signature64KiB bound')
        os.mkdir('delegation-gpg',0o700,dir_fd=e.fd);home=held_root(e.path/'delegation-gpg')
        verified=legacy.verify_policy(SimpleNamespace(write=write),home,key,subject,signature)
        # No renderer, static installation or runtime authority bytes before actual GPGV.
        need(len(subject)<=65536,'delegation64KiB bound')
        policy=obj(subject);policy_contract(policy,key,env,pinned,fixed_profile=profile,history_bridge=args.history_bridge is not None);roles=policy['inputs']
        need({args.policy,args.policy_signature,roles['expectedRoles']['path']}<=set(obj(external(roles['expectedRoles']))),'delegation and roster provenance must be current verifier roles')
        context=native.context_value(args.context,args.source_sha);v2.current_context(context,args.source_sha)
        need(context['source_sha']==env.get('GITHUB_SHA')and context['run_id']==env.get('GITHUB_RUN_ID')
            and context['run_attempt']==env.get('GITHUB_RUN_ATTEMPT')and context['repository']==env.get('GITHUB_REPOSITORY'),'actual current head/run/attempt differs')
        head=context['source_sha'];need(git('rev-parse','HEAD').decode().strip()==head,'actual current Git head differs')
        expected_raw=external(roles['expectedRoles']);expected=obj(expected_raw)
        if args.history_bridge is not None:
            import current_emission_history_bridge as bridge
            need(all(expected.get(p['path'])=='verifier'for p in bridge.AUTHORITY_PINS),'complete fixed history authorities must be current verifier roles')
        for name in (args.policy,args.policy_signature,roles['expectedRoles']['path']):need(expected[name]=='verifier','authority provenance must be verifier roles')
        predecessor=None;predecessor_verified=None
        if profile in ('d2',hydration.PR831_PROFILE):
            predecessor_pins=hydration.PR831_PREDECESSOR if profile==hydration.PR831_PROFILE else hydration.D2_PREDECESSOR
            predecessor={r['path']:pinned(r)for r in predecessor_pins.values()}
            if profile==hydration.PR831_PROFILE:hydration.pr831_predecessor(predecessor,hydration.PR831_PREDECESSOR_ROLES)
            else:hydration.d2_predecessor(predecessor,hydration.D2_PREDECESSOR_ROLES)
            os.mkdir('predecessor-gpg',0o700,dir_fd=e.fd);oldhome=held_root(e.path/'predecessor-gpg')
            predecessor_verified=legacy.verify_policy(SimpleNamespace(write=write),oldhome,key,
                predecessor[predecessor_pins['subject']['path']],predecessor[predecessor_pins['signature']['path']])
        if 'currentReadableRust75'in policy:
            import current_emission_history_bridge as bridge
            for role in bridge.READABLE75_PINS.values():
                need(git('show','HEAD:'+role['path'])==pinned(role),'readable75 data must equal exact current Git bodies')
            readable_snapshot=bridge.install_readable75(root.path)
        current=source_manifest(root,expected,head,git,read,workflow_path=policy['workflow']['path'],
            history_bridge=policy['historyBridge']if args.history_bridge is not None else None,fixed_profile=profile,current_compiler_reuse='currentCompilerReuse'in policy)
        v2.authenticate_current(root.path,current,head,history_overlay=True,fixed_profile=profile,expected_roles=expected,history_bridge=policy.get('historyBridge'),current_compiler_reuse='currentCompilerReuse'in policy)
        stage=read(native.STAGE);repro=read(native.REPRODUCTION);source=read(history.NIX_SOURCE)
        need(obj(source)['schema']==history.NIX_SOURCE_CAPTURE and obj(repro)['schema']==history.NIX_SOURCE_REPRODUCTION and obj(repro)['compilerBuildCommit']==head
            and obj(source)['context']==context,'same-run current Source-v2 required')
        descriptor=None
        if args.history_bridge is not None:
            import current_emission_history_bridge as bridge
            need(profile in ('d2',hydration.PR831_PROFILE),'history bridge requires explicit fixed d2/pr831 profile')
            descriptor=bridge.build_projection(root.path,e.path/'historical-data-v1',e.path/'historical-code-f12',check_time)
            old=history.load_d2_history_bridge(root.path,native.STAGE,sha(stage),str(root.path/history.NIX_FORWARDER),
                reproduction_path=native.REPRODUCTION,reproduction_sha256=sha(repro),compiler_import_context=context,descriptor=descriptor)
        else:
            old=history.load_bindings(root.path,native.STAGE,sha(stage),str(root.path/history.NIX_FORWARDER),
                reproduction_path=native.REPRODUCTION,reproduction_sha256=sha(repro),compiler_import_context=context)
        need(len(old)==75,'complete genuine history75 precondition required')
        raw_index=external(INDEX);template=external(roles['staticTemplate'])
        value,static=transport.index_rows(raw_index)
        need(roles['staticTemplate']==static['controls/source430-admission-template.UNARMED.json'],'signed static template differs')
        for role in ('archivedCapture','captureIndex','runtimeWrapper','sidecar'):
            need(roles[role]==static.get(roles[role]['path']),'signed static data role differs')
        archive_path,fd=transport.evidence.physical_open(inputs.path/ARCHIVE['path']);archive=os.fdopen(fd,'rb')
        state=payload.stamp(os.fstat(fd));need(state[5]==1 and state[6]==ARCHIVE['bytes'],'ordinary fixed static archive required')
        need(hashlib.file_digest(archive,'sha256').hexdigest()==ARCHIVE['sha256'],'signed static archive differs');archive.seek(0)
        transport.install_stream(root,archive,raw_index,time.monotonic());check_time()
        need(payload.stamp(os.fstat(fd))==payload.stamp(archive_path.lstat())==state,'static archive rebound')
        current_raw=data(current);current_pin=dict(path=gate.PREFIX+'authority/current-source.json',bytes=len(current_raw),sha256=sha(current_raw))
        role_body=lambda role:(roles[role],pinned(roles[role]))
        rendered=hydration.render_hydration(root_identity=identity(root),history_admission=dict(path=native.STAGE,bytes=len(stage),sha256=sha(stage)),
            native_source_v2=(dict(path=native.REPRODUCTION,bytes=len(repro),sha256=sha(repro)),repro),current_context=context,
            current_sources=(current_pin,current_raw),expected_roles=(roles['expectedRoles'],expected_raw),archived_capture=roles['archivedCapture'],
            static_template=(roles['staticTemplate'],template),sidecar=role_body('sidecar'),capture_index=role_body('captureIndex'),runtime_wrapper=role_body('runtimeWrapper'),
            delegation_policy=(dict(path=args.policy,bytes=len(subject),sha256=sha(subject)),subject),
            delegation_signature=(dict(path=args.policy_signature,bytes=len(signature),sha256=sha(signature)),signature),key=(dict(path=KEY,bytes=len(key),sha256=KEY_SHA),key),fixed_profile=profile,predecessor=predecessor,history_bridge=descriptor,
            compiler_reuse_inputs={p['path']:pinned(p)for p in hydration.compiler_reuse_pins()}if 'currentCompilerReuse'in policy else None)
        need(rendered['status']=='UNQUALIFIED_CANDIDATE_BYTES_ONLY'and set(rendered['bodies'])==set(transport.assembly.PER_INVOCATION),'exact seven unqualified outputs required')
        need(rendered['pins']=={name:dict(path=name,bytes=len(raw),sha256=sha(raw))for name,raw in rendered['bodies'].items()},'rendered whole pins differ')
        for name,raw in rendered['bodies'].items():write(root,name,raw,set(transport.assembly.PER_INVOCATION))
        current_bindings=gate.load_bindings_v2_map(root.path,gate.ADMISSION,rendered['pins'][gate.ADMISSION]['sha256'],str(root.path/history.NIX_FORWARDER),
            reproduction_path=gate.REPRODUCTION,reproduction_sha256=rendered['pins'][gate.REPRODUCTION]['sha256'],compiler_import_context=context,
            authority_map_path=rendered['authority_map']['path'],authority_map_sha256=rendered['authority_map']['sha256'],fixed_profile=profile)
        need(len(current_bindings)==75,'complete Source430 consistency75 required')
        for name,state0 in root.files.items():
            need(history.file_state(root.path,{'path':name})==list(state0),'installed namespace body identity changed')
        need(root.namespace(gate.PREFIX)[0]=={p['path']for p in static.values()if p['path'].startswith(gate.PREFIX)}|set(transport.assembly.PER_INVOCATION),'exact115 Source430 namespace required')
        for name,state0 in observed.items():root.read(name,state0)
        for name,state0 in inputs_seen.items():inputs.read(name,state0)
        v2.authenticate_current(root.path,current,head,history_overlay=True,fixed_profile=profile,expected_roles=expected,history_bridge=policy.get('historyBridge'),current_compiler_reuse='currentCompilerReuse'in policy)
        need(legacy.tools()==before_tools,'system tools changed');_boot.check();check_time()
        receipt=dict(schema='root-delegated-source430-hydration-caller-receipt/v1',delegation=verified,context=context,
            rootIdentity=identity(root),currentSources=current_pin,outputs=rendered['pins'],qualificationPins=rendered['qualification_pins'],
            signaturePurpose='ROOT_DELEGATION',qualified=False,source69Issued=False,scope='BYTE_INPUT_CONSISTENCY_ONLY')
        if readable_snapshot is not None:receipt['currentReadableRust75']=bridge.readable75_contract()
        if profile==hydration.PR831_PROFILE:receipt.update(schema=hydration.CURRENT_REUSE_CALLER_SCHEMA if 'currentCompilerReuse'in policy else 'root-delegated-pr831-cohort-hydration-caller-receipt/v1',predecessorDelegation=predecessor_verified,**rendered['profileAttestation'])
        if profile=='d2':receipt.update(schema='root-delegated-d2-hydration-caller-receipt/v1',predecessorDelegation=predecessor_verified,**rendered['profileAttestation'])
        if profile=='e08':receipt.update(schema='root-delegated-e08-hydration-caller-receipt/v1',**rendered['profileAttestation'])
        write(e,'caller-receipt.json',data(receipt),{'caller-receipt.json'})
        if readable_snapshot is not None:readable_snapshot.barrier()
        gate.finish_batch(current_bindings);current_bindings=None
        history.finish_batch(old);old=None
        need(payload.stamp(os.fstat(fd))==payload.stamp(archive_path.lstat())==state,'final static archive rebound')
        # Serialize, flush and close before the final clock; zero exit is mandatory.
        result=data(dict(status='SOURCE430_DELEGATED_INPUTS_HYDRATED_NOT_QUALIFIED',qualified=False,receipt=str(e.path/'caller-receipt.json'))).decode()
        for r in roots:r.check()
        check_time();sys.stdout.write(result);sys.stdout.flush()
    finally:
        try:
            try:
                if current_bindings is not None:gate.finish_batch(current_bindings)
            finally:
                try:
                    if old is not None:history.finish_batch(old)
                finally:
                    if readable_snapshot is not None:readable_snapshot.barrier()
        finally:
            if archive is not None:archive.close()
            for r in reversed(roots):r.close()
    need(time.monotonic()-start<600,'strict final Source430 caller600s deadline')
    return 0

if __name__=='__main__':raise SystemExit(main())
