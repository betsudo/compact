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

"""Finite PR841 Root-delegated Source430 hydration; never a signer or qualifier.

Only the isolated Source430 entry may execute this caller. A detached F885
signature authenticates the finite delegation before installation or rendering.
The current manifest is derived from actual Git, never copied from an archive.
"""
import sys
_boot=globals().get('__current75_bootstrap__')
if _boot is None or not _boot.isolated():raise SystemExit('use source430_pr841_native_entry with python -I -S -B')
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
import source430_pr841_render as pr841
import source430_pr841_policy as scope
import current_emission_history_bridge as bridge

ROOT=Path(__file__).absolute().parents[2]
SELF='.github/scripts/authorize_source430_pr841_inputs.py'
KEY=legacy.KEY
KEY_SHA=legacy.KEY_SHA
SIGNER=legacy.SIGNER
SOURCE69=scope.SOURCE69
SCHEMA=scope.SUBJECT_SCHEMA
PURPOSE='CURRENT75_BYTE_EQUALITY_INPUTS_HYDRATION_ONLY'
INPUTS={'staticArchive','staticIndex','staticTemplate','expectedRoles','archivedCapture','captureIndex','runtimeWrapper','sidecar'}
EXCLUDED=['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE','FULL_DEFAULT_NIX_SUITE']
ARCHIVE=dict(path='source430-static.tar.gz',bytes=84456454,sha256='b6dd3cf95c691910324331682bd0640cc4c0446a70c491edb1d244d365bb6b14')
INDEX=dict(path='source430-static-index.json',bytes=28725,sha256='67289fbe394acf1c1a3fbba7c648ae794bb1511cd76eab00ed0d001cddf07773')
DERIVED_SIDECAR=dict(path=history.SIDECAR,bytes=57971,
    sha256='127c80f5a4ca0fa1953ffa0e1f619960a529d9126379023e8d19bc439abf8bb7')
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

def derived_sidecar(stage_raw):
    stage=obj(stage_raw)
    need(stage.get('schema')=='compact-current-capture-derived-audit/v2'
         and stage.get('sidecar')==DERIVED_SIDECAR,
         'actual staged derived sidecar differs from pinned payload')
    return DERIVED_SIDECAR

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

def materialize_archive_controls(inputs,controls,static,template):
    template_name='controls/source430-admission-template.UNARMED.json'
    need(set(controls)==transport.CONTROLS and controls[template_name]==template,
         'authenticated archive controls or published template differ')
    added={}
    for name in sorted(transport.CONTROLS-{template_name}):
        raw=controls[name]
        need(dict(path=name,bytes=len(raw),sha256=sha(raw))==static[name],
             'archive control differs from signed static index')
        added[name]=write(inputs,name,raw,transport.CONTROLS)
        need(added[name]==static[name],'materialized archive control differs')
    return added

def policy_contract(p,key,env,read,*,fixed_profile='pr841-runtime120-v1',history_bridge=False):
    need(fixed_profile==scope.PROFILE and not history_bridge,'fixed PR841 profile required')
    need(type(p)is dict and set(p)=={'schema','profile','repository','grant','workflow',
         'source69SHA256','runtime120SHA256','inputs','expectedRoles','sourceCandidate',
         'notQualifiedFor','bootstrap','caller','code','python','systemTools','key',
         'events','authorizedActions','qualifiedFor','historyBridge',
         'currentReadableRust75'},
         'complete separate PR841 Root subject required')
    need(p['schema']==SCHEMA and p['profile']==scope.PROFILE and p['repository']==scope.REPOSITORY
         and p['grant']==pr841.GRANT and p['source69SHA256']==SOURCE69
         and p['runtime120SHA256']==pr841.RUNTIME120 and p['notQualifiedFor']==EXCLUDED
         and p['historyBridge']==bridge.activation()
         and p['currentReadableRust75']==bridge.readable75_contract()
         and p['authorizedActions']==['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS']
         and p['qualifiedFor']==['CURRENT75_BYTE_EQUALITY_INPUTS'],
         'finite PR841 subject scope differs')
    need(p['bootstrap']==_boot.entry_pin and p['caller']==_boot.code_pins()[SELF]
         and p['code']=={k:v for k,v in _boot.code_pins().items()if k!=SELF}
         and p['systemTools']==legacy.TOOLS and p['python']==PYTHON==_boot.python_contract()
         and p['key']==dict(path=KEY,bytes=len(key),sha256=KEY_SHA),
         'signed PR841 Code/Python/tool/key closure differs')
    for role in p['code'].values():read(pin(role))
    read(pin(p['caller']))
    for role in bridge.AUTHORITY_PINS:read(pin(role))
    for role in bridge.READABLE75_PINS.values():read(pin(role))
    w=p['workflow']
    need(type(w)is dict and set(w)=={'path','job','bytes','sha256'}
         and w['path']==scope.WORKFLOW and w['job']==scope.JOB
         and p['events']==scope.EVENTS,'separate PR841 workflow audience required')
    read({k:w[k]for k in ('path','bytes','sha256')})
    need(env.get('GITHUB_ACTIONS')=='true' and env.get('GITHUB_REPOSITORY')==p['repository']
         and env.get('GITHUB_JOB')==w['job'] and env.get('GITHUB_EVENT_NAME')in p['events']
         and env.get('GITHUB_WORKFLOW_REF')==p['repository']+'/'+w['path']+'@'+env.get('GITHUB_REF',''),
         'actual PR841 workflow audience differs')
    need(type(p['inputs'])is dict and set(p['inputs'])==INPUTS
         and p['inputs']['staticArchive']==ARCHIVE and p['inputs']['staticIndex']==INDEX
         and p['expectedRoles']==p['inputs']['expectedRoles'],
         'exact separate PR841 static/role inputs required')
    for role in p['inputs'].values():pin(role)
    pin(p['sourceCandidate'])
    need(len({v['path']for v in p['inputs'].values()})==8,
         'distinct PR841 static input roles required')


def source_manifest(root,roles,head,git,read,*,workflow_path=scope.WORKFLOW,
                    candidate_path,history_bridge=None,fixed_profile=scope.PROFILE,
                    current_compiler_reuse=False):
    need(fixed_profile==scope.PROFILE and history_bridge is None and not current_compiler_reuse,
         'fixed PR841 source domain required')
    need(type(roles)is dict and 146<=len(roles)<=pr841.LIMIT
         and set(roles.values())=={'consumer','verifier'},'complete bounded PR841 role roster required')
    v2.relative(candidate_path)
    mandatory=set(_boot.code_pins())|{_boot.entry_pin['path'],KEY,gate.SIDECAR,
              '.github/scheme-ci/current.json',
              workflow_path,scope.FUTURE_SUBJECT,scope.FUTURE_SIGNATURE,
              scope.FUTURE_ROLES,candidate_path}|{p['path']for p in bridge.AUTHORITY_PINS}
    need(mandatory<=set(roles),'PR841 source manifest omits Code, key, sidecar or policy')
    rows=[]
    for name,role in sorted(roles.items()):
        v2.relative(name);raw=read(name);committed=git('show',head+':'+name)
        entry=git('ls-tree',head,'--',name).split(b' ',1)[0]
        need(entry in (b'100644',b'100755')and raw==committed,
             'PR841 current Source differs from Git')
        mode=int(entry[3:],8)
        need(stat.S_IMODE(os.stat(root.path/name,follow_symlinks=False).st_mode)==mode,
             'PR841 current Source physical mode differs')
        rows.append(dict(path=name,bytes=len(raw),sha256=sha(raw),mode=mode,role=role))
    return dict(schema='original7-current-source/v1',executionCommit=head,
                trackedSourceClean=True,rows=rows)


def current_source_roles(current,compiler69,candidate):
    """Bind both source rosters to the physical, committed signed role domain."""
    pr841.source_contract(candidate)
    need(type(compiler69)is list and len(compiler69)==69,
         'whole current compiler69 roster required')
    current_rows={row['path']:row for row in current['rows']}
    need(len(current_rows)==len(current['rows']),
         'duplicate current PR841 source role')
    for row in compiler69:
        matched=current_rows.get(row['path'])
        need(matched is not None and all(matched[k]==row[k]for k in ('path','bytes','sha256')),
             'current compiler69 physical/Git role differs')
    for row in candidate['runtimePins']:
        matched=current_rows.get(row['path'])
        need(matched is not None and all(matched[k]==row[k]for k in ('path','bytes','sha256'))
             and matched['mode']==stat.S_IMODE(int(row['mode'],8)),
             'current runtime120 physical/Git role differs')


def checked_source_snapshots(root,read,git,context,head,root_identity):
    """Join the clean pre-overlay capture to its single staged sidecar afterimage."""
    # history.SIDECAR is the generated payload, outside the 282 Git Source
    # roles. gate.SIDECAR is a separate committed Source430 verifier role.
    need(git('rev-parse','HEAD').decode().strip()==head
         and git('status','--porcelain','--untracked-files=normal')==
             b' M '+history.SIDECAR.encode()+b'\n',
         'only the authenticated derived sidecar may differ from current Git')
    stage=read(native.STAGE);repro=read(native.REPRODUCTION)
    source=read(native.CAPTURE)
    stage_pin=derived_sidecar(stage)
    sidecar=read(stage_pin['path'])
    need(len(sidecar)==stage_pin['bytes'] and sha(sidecar)==stage_pin['sha256']
         and stat.S_IMODE(os.stat(root.path/stage_pin['path'],follow_symlinks=False).st_mode)==0o444,
         'exact staged derived sidecar physical afterimage required')
    source_value=obj(source);repro_value=obj(repro);channel=obj(read(native.CHANNEL))
    need(source_value.get('schema')==history.NIX_SOURCE_CAPTURE
         and source_value.get('context')==context
         and source_value.get('rootIdentity')==root_identity
         and source_value.get('sourceTree')==git('rev-parse','HEAD^{tree}').decode().strip()
         and source_value.get('trackedSourceClean') is True
         and source_value.get('qualified') is False
         and channel.get('archive_sha256')==source_value.get('archiveSHA256')
         and repro_value.get('schema')==history.NIX_SOURCE_REPRODUCTION
         and repro_value.get('compilerBuildCommit')==head
         and repro_value.get('stagingAdmissionSHA256')==sha(stage)
         and repro_value.get('sourceEpoch')==
             dict(path=native.CAPTURE,bytes=len(source),sha256=sha(source)),
         'clean pre-overlay Source and exact staged same-run afterimage required')
    return stage,repro,source,stage_pin

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('policy','policy-signature','inputs-root','source-sha','context','evidence-root'):
        ap.add_argument('--'+name,required=True)
    ap.add_argument('--fixed-profile',choices=(scope.PROFILE,),required=True)
    args=ap.parse_args();start=time.monotonic();_boot.check()
    need(sys.platform=='linux' and os.uname().machine=='x86_64' and os.getuid()!=0,
         'nonroot native Linux x86_64 required')
    env=dict(os.environ)
    need(env.get('GITHUB_ACTIONS')=='true' and _boot.python_contract()==PYTHON,
         'admitted native Python and delegated job required')
    before_tools=legacy.tools();os.environ['PATH']='/usr/bin:/bin'
    roots=[];old=None;archive=None;observed={};inputs_seen={}
    def held_root(path):
        value=payload.Root(path);roots.append(value);return value
    root=held_root(ROOT);inputs=held_root(args.inputs_root);e=held_root(args.evidence_root)
    def identity(value):
        value.check();s=os.fstat(value.fd);return [s.st_dev,s.st_ino,s.st_uid,s.st_mode]
    def check_time():
        need(shutil.disk_usage(root.path).free>=30*1024**3,'live 30GiB floor required')
        need(time.monotonic()-start<600,'PR841 Source430 600s deadline')
    def read(name):
        v2.relative(name);raw,state=root.read(name,observed.get(name));observed[name]=state
        need(len(raw)<=4*1024**2,'current metadata 4MiB bound');return raw
    def pinned(value):
        pin(value);raw=read(value['path'])
        need(len(raw)==value['bytes'] and sha(raw)==value['sha256'],'current pinned body differs')
        return raw
    def external(value):
        pin(value);need(value['bytes']<=4*1024**2,'external metadata 4MiB bound')
        raw,state=inputs.read(value['path'],inputs_seen.get(value['path']))
        inputs_seen[value['path']]=state
        need(len(raw)==value['bytes'] and sha(raw)==value['sha256'],'signed external role differs')
        return raw
    def git(*argv):
        check_time()
        result=subprocess.run(['/usr/bin/git','--no-optional-locks','-c','core.fsmonitor=false',*argv],cwd=root.path,
            env=dict(PATH='/usr/bin:/bin',LANG='C',LC_ALL='C',HOME=str(e.path),
                     GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_SYSTEM='/dev/null',GIT_CONFIG_NOSYSTEM='1'),
            capture_output=True,timeout=min(30,max(.001,600-(time.monotonic()-start))))
        need(result.returncode==0,'current Git command failed');return result.stdout
    try:
        for a,b in ((root,inputs),(root,e),(inputs,e)):
            need(a.path!=b.path and not a.path.is_relative_to(b.path) and not b.path.is_relative_to(a.path),
                 'disjoint Source/input/evidence roots required')
        need(identity(e)[2]==os.getuid() and stat.S_IMODE(os.fstat(e.fd).st_mode)==0o700
             and not list(e.path.iterdir()),'fresh owned evidence700 required')
        need(shutil.disk_usage(root.path).free>=30*1024**3+transport.MAX_BODY+32*1024**2,
             'startup disk reserve required')
        key=read(KEY);need(sha(key)==KEY_SHA,'fixed F885 key differs')
        need(args.policy==scope.FUTURE_SUBJECT and args.policy_signature==scope.FUTURE_SIGNATURE,
             'distinct PR841 Root subject/signature paths required')
        subject=read(args.policy);signature=read(args.policy_signature)
        need(len(subject)<=65536 and len(signature)<=65536,'bounded delegation/signature required')
        os.mkdir('delegation-gpg',0o700,dir_fd=e.fd)
        home=held_root(e.path/'delegation-gpg')
        # Real detached verification precedes archive installation and all authority bytes.
        verified=legacy.verify_policy(SimpleNamespace(write=write),home,key,subject,signature)
        policy=obj(subject);policy_contract(policy,key,env,pinned)
        context=native.context_value(args.context,args.source_sha)
        v2.current_context(context,args.source_sha)
        need(context['source_sha']==env.get('GITHUB_SHA')
             and context['run_id']==env.get('GITHUB_RUN_ID')
             and context['run_attempt']==env.get('GITHUB_RUN_ATTEMPT')
             and context['repository']==env.get('GITHUB_REPOSITORY'),
             'actual current head/run/attempt differs')
        head=context['source_sha']
        stage,repro,source,stage_pin=checked_source_snapshots(root,read,git,context,head,identity(root))
        roles=policy['inputs'];expected_raw=external(roles['expectedRoles'])
        need(expected_raw==pinned(roles['expectedRoles']),'signed and physical role roster differ')
        expected=obj(expected_raw)
        historical_raw=pinned(pr841.HISTORICAL_ROLES)
        historical=obj(historical_raw)
        need(len(historical)==146 and all(expected.get(k)==v for k,v in historical.items()),
             'original 146 Source430 roles changed')
        for name in (args.policy,args.policy_signature,roles['expectedRoles']['path']):
            need(expected.get(name)=='verifier','Root authority lacks verifier role')
        current=source_manifest(root,expected,head,git,read,
                                candidate_path=policy['sourceCandidate']['path'])
        # The fixed readable75 bodies are an explicit, separately pinned
        # transport. Install them only after the Root signature and current
        # Git Source have passed; the full75 consumer remains read-only.
        for role in bridge.READABLE75_PINS.values():
            need(git('show',head+':'+role['path'])==pinned(role),
                 'readable75 transport must equal exact current Git bodies')
        readable_snapshot=bridge.install_readable75(root.path)
        descriptor=bridge.build_projection(root.path,e.path/'historical-data-v1',
            e.path/'historical-code-f12',check_time)
        old=history.load_d2_history_bridge(root.path,native.STAGE,sha(stage),
            str(root.path/history.NIX_FORWARDER),reproduction_path=native.REPRODUCTION,
            reproduction_sha256=sha(repro),compiler_import_context=context,
            descriptor=descriptor)
        need(len(old)==75,'whole historical75 required')
        raw_index=external(INDEX);template=external(roles['staticTemplate'])
        _,static=transport.index_rows(raw_index)
        need(roles['staticTemplate']==static['controls/source430-admission-template.UNARMED.json'],
             'static template differs')
        for role in ('archivedCapture','captureIndex','runtimeWrapper','sidecar'):
            need(roles[role]==static.get(roles[role]['path']),'signed static role differs')
        archive_path,fd=transport.evidence.physical_open(inputs.path/ARCHIVE['path'])
        archive=os.fdopen(fd,'rb');state=payload.stamp(os.fstat(fd))
        need(state[5]==1 and state[6]==ARCHIVE['bytes']
             and hashlib.file_digest(archive,'sha256').hexdigest()==ARCHIVE['sha256'],
             'fixed ordinary static archive differs')
        archive.seek(0)
        archive_controls={}
        transport.install_stream(root,archive,raw_index,time.monotonic(),controls_output=archive_controls);check_time()
        materialize_archive_controls(inputs,archive_controls,static,template)
        need(payload.stamp(os.fstat(fd))==payload.stamp(archive_path.lstat())==state,
             'static archive rebound')
        candidate_pin=policy['sourceCandidate'];candidate_raw=pinned(candidate_pin)
        # The source candidate records the compiler/runtime epoch, not the
        # eventual signing commit. Its exact bytes remain a committed verifier
        # role in the current manifest.
        compiler_rows=obj(read('.github/scheme-ci/current.json'))['source69']
        compiler69=[{k:r[k] for k in ('path','bytes','sha256')}for r in compiler_rows]
        candidate=obj(candidate_raw)
        current_source_roles(current,compiler69,candidate)
        current_raw=data(current);current_pin=dict(path=pr841.FUTURE[5],bytes=len(current_raw),sha256=sha(current_raw))
        role_body=lambda role:(roles[role],pinned(roles[role]))
        rendered=pr841.render(root_identity=identity(root),current_context=context,
            source_candidate=(candidate_pin,candidate_raw),compiler69=compiler69,
            history_admission=dict(path=native.STAGE,bytes=len(stage),sha256=sha(stage)),
            native_source_v2=(dict(path=native.REPRODUCTION,bytes=len(repro),sha256=sha(repro)),repro),
            current_sources=(current_pin,current_raw),expected_roles=(roles['expectedRoles'],expected_raw),
            historical_roles=(pr841.HISTORICAL_ROLES,historical_raw),archived_capture=roles['archivedCapture'],
            static_template=(roles['staticTemplate'],template),sidecar=role_body('sidecar'),
            capture_index=role_body('captureIndex'),runtime_wrapper=role_body('runtimeWrapper'),
            delegation_policy=(dict(path=args.policy,bytes=len(subject),sha256=sha(subject)),subject),
            delegation_signature=(dict(path=args.policy_signature,bytes=len(signature),sha256=sha(signature)),signature),
            key=(dict(path=KEY,bytes=len(key),sha256=KEY_SHA),key))
        pr841.validate(rendered,expected_roles=(roles['expectedRoles'],expected_raw))
        need(set(rendered['bodies'])==set(transport.assembly.PER_INVOCATION),
             'exact seven PR841 output names required')
        for name,raw in rendered['bodies'].items():
            write(root,name,raw,set(transport.assembly.PER_INVOCATION))
            need(pinned(rendered['pins'][name])==raw,'installed seven-body differs')
        need(root.namespace(gate.PREFIX)[0]==
             {p['path']for p in static.values()if p['path'].startswith(gate.PREFIX)}
             |set(transport.assembly.PER_INVOCATION),'exact Source430 namespace required')
        for name,state0 in observed.items():root.read(name,state0)
        for name,state0 in inputs_seen.items():inputs.read(name,state0)
        need(legacy.tools()==before_tools,'system tools changed');_boot.check();check_time()
        receipt=dict(schema='root-delegated-pr841-runtime120-hydration-caller-receipt/v1',
                     delegation=verified,context=context,rootIdentity=identity(root),
                     currentSources=current_pin,outputs=rendered['pins'],
                     qualificationPins=rendered['qualification_pins'],
                     originalRust75=75,originalPrograms=67,
                     signaturePurpose='ROOT_DELEGATION',qualified=False,
                     source430Issued=False,scope=pr841.GRANT)
        write(e,'caller-receipt.json',data(receipt),{'caller-receipt.json'})
        history.finish_batch(old);old=None
        readable_snapshot.barrier()
        need(payload.stamp(os.fstat(fd))==payload.stamp(archive_path.lstat())==state,
             'final static archive rebound')
        for value in roots:value.check()
        check_time()
        sys.stdout.write(data(dict(status='PR841_SOURCE430_INPUTS_HYDRATED_NOT_QUALIFIED',
                                   qualified=False,receipt=str(e.path/'caller-receipt.json'))).decode())
        sys.stdout.flush()
    finally:
        try:
            if old is not None:history.finish_batch(old)
        finally:
            if archive is not None:archive.close()
            for value in reversed(roots):value.close()
    need(time.monotonic()-start<600,'strict final PR841 Source430 deadline')
    return 0

if __name__=='__main__':raise SystemExit(main())
