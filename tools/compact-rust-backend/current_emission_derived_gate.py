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

"""Finite f1/d9/947 raw-capture staging reader, not a producer or consumer gate.

Two external digests are authenticated by Root: historical staging/audit and
host-fresh reproduction. This module checks consistency, not signatures or
supervisor authenticity. Raw receipts are never normalized or overwritten.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import os
import re
import base64
import hashlib
import shlex
import sys

import current_emission_gate as legacy

safe=legacy.safe
require=legacy.require
RUST='d9a08e13ab5aa1ab838a860534ec4602105379d3'
SCHEME='94760a5162319a6c1cb563d9dc70a1528665f0ee'
INPUT='f1e05e0867ded198b47f8c478e2c6c7cf3ae0107'
SIDECAR=legacy.TOOLS+'current_emission_derived_fixtures.json'
RAW_ROOT=legacy.TOOLS+'tests/current-emission-capture'
RAW_KEYS={'plan','actor','sourceReview','go','goSignature','result','completed','manifest','terminal','cohort','cases'}
AUDIT_CHECKS={'terminalAndGroupsVerified','complete75Verified','rawCopiesVerified','source69Equal',
              'runtime836Verified','helperInputsVerified','noSourceLabelRewrite','formatterExecutionVerified',
              'rootGoSignatureVerified','compilerClosureVerified','producerReviewVerified',
              'reassessmentActualVerified','scopedQualificationVerified','originalRedPreserved'}

QUALIFICATION_SHA256='ce341f3623b56cfbdaa0d198c93fc9077563247d3e7c67e5084ced5cf6fdb745'
COUNT_TABLE_SHA256='41a83c08427842431390a4dab340f90afa824ccf3848ad1f275b9e54b25aca70'
PATH_TABLE_SHA256='4744af08550a7ec29808bca4e22fa4010f1f6f58b068294d7af84ebbdfd7aaca'
COUNT_EXPECTATIONS={(54,'program-0.json'):(10,9),(54,'program-2.json'):(20,17),(54,'program-3.json'):(14,13),
 (67,'program-0.json'):(14,11),(67,'program-2.json'):(25,19),(67,'program-3.json'):(14,13),(67,'program-7.json'):(19,16),
 (69,'program-0.json'):(16,15),(69,'program-3.json'):(22,19),(69,'program-8.json'):(29,25)}
REASSESSMENT_KEYS={'plan','actor','sourceReview','go','goSignature','result','completed','terminal','actualReview',
                  'actualReviewManifest','qualification','qualificationSignature','countSuccessors','pathMappings'}
NIX_REPRODUCTION='compact-current-emission-nix-forwarder-reproduction/v1'
NIX_SOURCE_REPRODUCTION='compact-current-emission-nix-forwarder-reproduction/v2'
NIX_SOURCE_CAPTURE='compact-current-emission-ci-source/v2'
NIX_SOURCE=legacy.TOOLS+'tests/current-emission-native/ci-source.json'
PAYLOAD_CHANNEL=legacy.TOOLS+'tests/current-emission-payload.json'
PAYLOAD_ARCHIVE=legacy.TOOLS+'tests/current-emission-payload.tar.gz'
NIX_FORWARDER=legacy.TOOLS+'tests/current-emission-native/compiler/compactc'
NIX_IMPORT=legacy.TOOLS+'tests/current-emission-native/import.json'
NIX_STORE=re.compile(r'/nix/store/[a-z0-9]{32}-[A-Za-z0-9+._?=-]+')


def content(left,right):
    return (left.get('bytes'),left.get('sha256'))==(right.get('bytes'),right.get('sha256'))


def indexed(rows,key):
    require(isinstance(rows,list) and all(isinstance(r,dict) and key in r for r in rows),'missing evidence rows')
    if key in ('ordinal','case'):
        require(all(type(r[key]) is int for r in rows),'noninteger case ordinal')
    require(len({r[key] for r in rows})==len(rows),'duplicate evidence row')
    return {r[key]:r for r in rows}


def source_labels(document):
    found=[]
    def walk(value):
        if isinstance(value,dict):
            if isinstance(value.get('source'),dict) and 'file' in value['source']:
                found.append(value['source']['file'])
            for child in value.values():walk(child)
        elif isinstance(value,list):
            for child in value:walk(child)
    walk(document);return found


def file_state(root,pin):
    value=safe.ordinary(root,pin['path']).lstat()
    return [value.st_dev,value.st_ino,value.st_uid,value.st_gid,value.st_mode,value.st_nlink,value.st_size,value.st_mtime_ns,value.st_ctime_ns]


@dataclass(frozen=True)
class Snapshot:
    pins_bytes: bytes
    states_bytes: bytes
    critical_bytes: bytes
    golden_bytes: bytes
    raw_bytes: bytes
    identity: tuple


@dataclass(frozen=True)
class Binding:
    root: Path
    rust: str
    programs: tuple
    pins_bytes: bytes
    golden_bytes: bytes
    raw_bytes: bytes
    identity: tuple
    snapshot: Snapshot
    raw_directory: str
    golden_directory: str

    @property
    def fixture(self):return self.root/self.rust


@dataclass(frozen=True)
class D2HistoryBinding:
    # Explicit versioned bridge object, never inferred from data or digest.
    reference: object
    owner: object
    def __getattr__(self,name):
        if name not in ('root','rust','programs','pins_bytes','golden_bytes','raw_bytes','identity','snapshot','raw_directory','golden_directory','fixture'):raise AttributeError(name)
        return getattr(self.reference,name)


def unchanged(binding):
    if type(binding)is D2HistoryBinding:return binding.owner.unchanged(binding.reference)
    value=binding.root.lstat()
    require((value.st_dev,value.st_ino,value.st_uid,value.st_mode)==binding.identity,'derived Source root changed')
    states=json.loads(binding.snapshot.states_bytes)
    # Shared metadata/Source/compiler bytes were fully hashed on load and are
    # rehashed at the final barrier. Physical identity/ctime guards detect any
    # intervening change; this is never an mtime-only successful hash cache.
    for pin in json.loads(binding.snapshot.critical_bytes):
        require(file_state(binding.root,pin)==states[pin['path']],'pin changed: shared snapshot identity/content metadata')
    for pin in json.loads(binding.pins_bytes):
        require(file_state(binding.root,pin)==states[pin['path']],'pin changed: case snapshot identity')
        safe.pin(binding.root,pin)
    require(legacy.directory_files(binding.root,binding.raw_directory)==set(json.loads(binding.raw_bytes)),
            'raw captured namespace changed')
    require(legacy.directory_files(binding.root,binding.golden_directory)==set(json.loads(binding.golden_bytes)),
            'current golden namespace changed')


def expected_outputs(binding):
    if type(binding)is D2HistoryBinding:return binding.owner.expected_outputs(binding.reference)
    unchanged(binding);pins={p['path']:p for p in json.loads(binding.pins_bytes)}
    rust=safe.pin(binding.root,pins[binding.rust])
    programs={Path(p).name:safe.pin(binding.root,pins[p]) for p in binding.programs}
    unchanged(binding);return rust,programs


def finish_batch(bindings):
    # Mandatory on every checker exit after successful loading, including
    # failed producers, equality failures, exceptions and focused subsets.
    values=tuple(bindings.values());require(values,'missing derived snapshot barrier')
    if type(values[0])is D2HistoryBinding:
        owner=values[0].owner;require(all(type(v)is D2HistoryBinding and v.owner is owner for v in values),'mixed history bridge snapshots')
        return owner.finish({k:v.reference for k,v in bindings.items()})
    require(all(type(v)is not D2HistoryBinding for v in values),'mixed history bridge/default snapshots')
    sample=values[0];snapshot=sample.snapshot
    require(all(b.root==sample.root and b.snapshot is snapshot for b in values),'mixed derived snapshots')
    value=sample.root.lstat()
    require((value.st_dev,value.st_ino,value.st_uid,value.st_mode)==snapshot.identity,'derived Source root changed')
    states=json.loads(snapshot.states_bytes);pins=json.loads(snapshot.pins_bytes)
    for pin in pins:
        require(file_state(sample.root,pin)==states[pin['path']],'pin changed: shared final snapshot identity')
        safe.pin(sample.root,pin)
        require(file_state(sample.root,pin)==states[pin['path']],'shared final snapshot changed during hash')
    require(legacy.directory_files(sample.root,RAW_ROOT)==set(json.loads(snapshot.raw_bytes)),'raw captured final namespace changed')
    require(legacy.directory_files(sample.root,legacy.GOLDENS)==set(json.loads(snapshot.golden_bytes)),'current golden final namespace changed')
    return {'pinsRehashed':len(pins),'rawFiles':len(json.loads(snapshot.raw_bytes)),'scope':'full final byte/identity/namespace barrier only'}


def native_import_reproduction(root,value,context,compiler,capture,obj,source69):
    """Receipt consistency under external Root authentication, never self-trust.

    The imported Nix closure is a trusted immutable service boundary. Only the
    new ordinary forwarder/receipt are read and continuously pinned under ROOT.
    This does not claim per-phase NAR rehashing or consumed-image provenance.
    """
    require(isinstance(context,dict) and set(context)=={'repository','source_sha','system','run_id','run_attempt','producer_attempt','artifact_id'},'explicit independent same-run import context required')
    require(all(type(v) is str for v in context.values()) and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',context['repository'])
            and re.fullmatch('[0-9a-f]{40}',context['source_sha']) and context['system']=='x86_64-linux'
            and all(re.fullmatch('[1-9][0-9]*',context[k]) for k in ('run_id','run_attempt','producer_attempt','artifact_id'))
            and int(context['producer_attempt'])<=int(context['run_attempt']),'invalid native import context')
    require(legacy.sys.platform=='linux' and legacy.platform.machine()=='x86_64','native Linux reproduction only')
    require(set(value)=={'schema','stagingAdmissionSHA256','host','rawLineage','compilerBuildCommit','compilerExecutable','compilerMaterial','compilerSource'}
            and value['rawLineage']=={'rustCommit':RUST,'schemeCommit':SCHEME,'inputCommit':INPUT}
            and value['compilerBuildCommit']==context['source_sha'],'actual build and historical raw owners must stay separate')
    require(value['compilerMaterial']['path']==NIX_IMPORT and value['compilerExecutable']==NIX_FORWARDER,'fixed native material roles')
    receipt=obj(value['compilerMaterial'])
    require(set(receipt)=={'schema','context','producer','artifact','nix','packageFiles','forwarder','interpreter','materialScope','nixTrust','qualified'}
            and receipt['schema']=='compact-compiler-import-forwarder/v1' and receipt['context']==context
            and receipt['materialScope']=='VERIFIED_SAME_RUN_NIX_IMPORT_AND_ORDINARY_FORWARDER_SMOKE_ONLY'
            and receipt['nixTrust']=='IMPORTED_IMMUTABLE_STORE_SERVICE_BOUNDARY_NOT_CONSUMED_IMAGE_PROOF'
            and receipt['interpreter']=='/bin/sh' and receipt['qualified'] is False,'authenticated material receipt scope differs')
    producer=receipt['producer'];require(set(producer)=={'source_sha','system','run_id','run_attempt','flake_sha256','lock_sha256'}
            and all(producer[k]==context[k] for k in ('source_sha','system','run_id'))
            and producer['run_attempt']==context['producer_attempt'],'producer source/platform/attempt differs')
    for path,key in (('flake.nix','flake_sha256'),('flake.lock','lock_sha256')):
        raw=safe.read(root,path);require(legacy.digest(raw)==producer[key],'actual build flake input differs')
        capture(dict(path=path,bytes=len(raw),sha256=producer[key]),keep=False)
    artifact=receipt['artifact'];name='compiler-%s-%s-%s-%s'%(context['run_id'],context['producer_attempt'],context['system'],context['source_sha'])
    require(set(artifact)=={'id','name','run_id','digest','zipSHA256'} and artifact['id']==context['artifact_id']
            and artifact['run_id']==context['run_id'] and artifact['name']==name
            and re.fullmatch('[0-9a-f]{64}',artifact['zipSHA256']) and artifact['digest']=='sha256:'+artifact['zipSHA256'],'same-run service artifact binding differs')
    nix=receipt['nix'];require(set(nix)=={'output','derivation','closure','archiveSHA256'}
            and NIX_STORE.fullmatch(nix['output']) and NIX_STORE.fullmatch(nix['derivation']) and nix['derivation'].endswith('.drv')
            and re.fullmatch('[0-9a-f]{64}',nix['archiveSHA256']),'invalid imported Nix material')
    closure=nix['closure'];require(isinstance(closure,dict) and 0<len(closure)<=10000 and nix['output'] in closure,'finite complete NAR roster required')
    for path,nar in closure.items():
        require(NIX_STORE.fullmatch(path) and isinstance(nar,str) and nar.startswith('sha256-'),'invalid closure root/NAR identity')
        try:decoded=base64.b64decode(nar[7:],validate=True)
        except (ValueError,TypeError) as error:raise ValueError('invalid NAR digest') from error
        require(len(decoded)==32 and base64.b64encode(decoded).decode()==nar[7:],'noncanonical NAR identity')
    package_files=indexed(receipt['packageFiles'],'path')
    require(set(package_files)=={nix['output']+'/'+p for p in ('bin/compactc','bin/compactc-scheme','share/compactc/runtime-rs/Cargo.toml','share/compactc/runtime-rs-macros/Cargo.toml')},'paired package entry/runtime roster differs')
    require(all(set(p)=={'path','bytes','sha256'} and type(p['bytes']) is int and 0<=p['bytes']<=64*1024**2
                and re.fullmatch('[0-9a-f]{64}',p['sha256']) for p in package_files.values()),'invalid ordinary package-file observation')
    forwarder=receipt['forwarder'];require(forwarder['path']==NIX_FORWARDER,'wrong forwarder path')
    actual=Path(compiler)
    if not actual.is_absolute():actual=root/actual
    require(actual==root/NIX_FORWARDER,'fresh ordinary forwarder executable differs')
    quote=shlex.quote;output=nix['output']
    expected=('#!/bin/sh\nexport COMPACTC_SCHEME='+quote(output+'/bin/compactc-scheme')+
              '\nexport COMPACT_RUST_RUNTIME_DIR='+quote(output+'/share/compactc')+
              '\nexport COMPACT_PATH=\nexec '+quote(output+'/bin/compactc')+' "$@"\n').encode()
    capture(forwarder,keep=False)
    require(safe.read(root,NIX_FORWARDER)==expected and safe.ordinary(root,NIX_FORWARDER).lstat().st_mode&0o111,'exact executable forwarder body required')
    source=indexed(value['compilerSource'],'path');require(set(source)==safe.COMPILER_PATHS
            and sorted(source.values(),key=lambda p:p['path'])==sorted(source69,key=lambda p:p['path']),'fresh Source69 does not match admitted Rust/Scheme equality')
    for pin in source.values():capture(pin,keep=False)


def committed_tree(source_sha,commit_object):
    """Check the exact Git commit object; a self-declared tree is insufficient."""
    require(isinstance(source_sha,str) and re.fullmatch('[0-9a-f]{40}',source_sha)
            and isinstance(commit_object,str) and len(commit_object)<=1048576,'invalid Git commit observation')
    try:body=base64.b64decode(commit_object,validate=True)
    except (ValueError,TypeError) as error:raise ValueError('invalid Git commit encoding') from error
    require(base64.b64encode(body).decode()==commit_object and len(body)<=786432
            and hashlib.sha1(b'commit '+str(len(body)).encode()+b'\0'+body).hexdigest()==source_sha,
            'Git commit object does not identify authenticated producer')
    tree=re.match(rb'tree ([0-9a-f]{40})\n',body)
    require(tree is not None,'Git commit tree missing')
    return tree[1].decode()


def compiler_source_delta(historical,current):
    values=[]
    for rows in (historical,current):
        rows=indexed(rows,'path');require(set(rows)==safe.COMPILER_PATHS,'fixed compiler Source69 required')
        for pin in rows.values():
            require(set(pin)=={'path','bytes','sha256'} and type(pin['bytes']) is int
                    and 0<=pin['bytes']<=64*1024**2 and isinstance(pin['sha256'],str)
                    and re.fullmatch('[0-9a-f]{64}',pin['sha256']),'invalid compiler Source69 pin')
        values.append(rows)
    old,new=values
    return [dict(path=path,historicalBytes=old[path]['bytes'],historicalSHA256=old[path]['sha256'],
                 currentBytes=new[path]['bytes'],currentSHA256=new[path]['sha256'])
            for path in sorted(old) if old[path]!=new[path]]


def native_source_epoch_reproduction(root,value,context,compiler,capture,obj,historical69):
    # The externally authenticated reproduction points to the exact clean-Git
    # capture made BEFORE overlay. It grants no output-comparison qualification.
    require(set(value)=={'schema','stagingAdmissionSHA256','host','rawLineage','compilerBuildCommit',
            'compilerExecutable','compilerMaterial','compilerSource','sourceEpoch','sourceDelta','compilerBuildTree'}
            and value['schema']==NIX_SOURCE_REPRODUCTION,'explicit native source-epoch v2 required')
    require(isinstance(value['sourceEpoch'],dict) and set(value['sourceEpoch'])=={'path','bytes','sha256'}
            and value['sourceEpoch']['path']==NIX_SOURCE and type(value['sourceEpoch']['bytes']) is int
            and 0<=value['sourceEpoch']['bytes']<=4*1024**2
            and isinstance(value['sourceEpoch']['sha256'],str) and re.fullmatch('[0-9a-f]{64}',value['sourceEpoch']['sha256']),
            'fixed bounded clean-Git Source capture role required')
    epoch=obj(value['sourceEpoch'])
    require(set(epoch)=={'schema','context','rootIdentity','compilerSource','states','archiveSHA256',
            'sourceTree','commitObject','trackedSourceClean','qualified'}
            and epoch['schema']==NIX_SOURCE_CAPTURE and epoch['context']==context
            and epoch['trackedSourceClean'] is True and epoch['qualified'] is False,
            'authenticated clean-Git capture scope differs')
    require(isinstance(context,dict) and epoch['sourceTree']==value['compilerBuildTree']
            ==committed_tree(context.get('source_sha'),epoch['commitObject']),
            'current producer Git tree differs')
    state=root.lstat()
    require(type(epoch['rootIdentity']) is list and len(epoch['rootIdentity'])==4
            and all(type(item) is int for item in epoch['rootIdentity'])
            and epoch['rootIdentity']==[state.st_dev,state.st_ino,state.st_uid,state.st_mode],
            'clean-Git capture copied from another Root')
    require(epoch['compilerSource']==value['compilerSource'],'current compiler Source differs from Git capture')
    delta=compiler_source_delta(historical69,epoch['compilerSource'])
    require(delta and value['sourceDelta']==delta,'exact nonempty historical/current Source delta required')
    expected_states=safe.COMPILER_PATHS|{'flake.lock',PAYLOAD_CHANNEL,PAYLOAD_ARCHIVE,NIX_IMPORT,NIX_FORWARDER}
    require(isinstance(epoch['states'],dict) and set(epoch['states'])==expected_states
            and isinstance(epoch['archiveSHA256'],str) and re.fullmatch('[0-9a-f]{64}',epoch['archiveSHA256']),
            'complete clean-Git capture states required')
    for path,state in epoch['states'].items():
        require(type(state) is list and len(state)==9 and all(type(item) is int for item in state)
                and file_state(root,{'path':path})==state,'clean-Git capture file changed or rebound')
    # Reuse the unchanged v1 MATERIAL checks. The v2 schema is kept explicit;
    # only its three separately validated source-epoch fields leave this view.
    material={key:item for key,item in value.items() if key not in ('sourceEpoch','sourceDelta','compilerBuildTree')}
    native_import_reproduction(root,material,context,compiler,capture,obj,epoch['compilerSource'])


def load_bindings(root,admission_path,admission_sha256,compiler,*,reproduction_path,reproduction_sha256,compiler_import_context=None):
    # Original single-root/manual behavior and current authority stay unchanged.
    return _load_bindings_kernel(sys.modules[__name__],root,admission_path,admission_sha256,compiler,
        reproduction_path=reproduction_path,reproduction_sha256=reproduction_sha256,compiler_import_context=compiler_import_context)


def load_d2_history_bridge(root,admission_path,admission_sha256,compiler,*,reproduction_path,reproduction_sha256,compiler_import_context,descriptor):
    from current_emission_history_bridge import load_versioned
    return load_versioned(sys.modules[__name__],root,admission_path,admission_sha256,compiler,
        reproduction_path=reproduction_path,reproduction_sha256=reproduction_sha256,compiler_import_context=compiler_import_context,descriptor=descriptor)


def _load_bindings_kernel(authority,root,admission_path,admission_sha256,compiler,*,reproduction_path,reproduction_sha256,compiler_import_context=None,_bridge=None):
    root=Path(root)
    authority.require(root.is_absolute() and root==Path(os.path.normpath(str(root))),'canonical Source root required')
    value=root.lstat();identity=(value.st_dev,value.st_ino,value.st_uid,value.st_mode)
    pin_map={};states={};cache={};cached_bytes=0
    def capture(pin,keep=True):
        nonlocal cached_bytes
        authority.legacy.relative(pin['path']);pin=dict(pin);path=pin['path']
        before=authority.file_state(root,pin)
        if path in pin_map:
            authority.require(pin_map[path]==pin and states[path]==before,'conflicting/changed snapshot pin')
            if path in cache:return cache[path]
            if not keep:return None
        raw=authority.safe.pin(root,pin);authority.require(authority.file_state(root,pin)==before,'snapshot input changed during initial hash')
        if _bridge is not None:_bridge.note_history(pin,before,raw,keep)
        pin_map[path]=pin;states[path]=before;authority.require(len(pin_map)<=20000,'snapshot pin-count budget')
        if keep:
            cached_bytes+=len(raw);authority.require(cached_bytes<=33554432,'snapshot metadata byte-cache budget')
            cache[path]=raw
        return raw
    def obj(pin):
        value=json.loads(capture(pin));authority.require(isinstance(value,dict),'metadata object required');return value
    def external(path,digest):
        if _bridge is not None:return _bridge.current_external(path,digest)
        authority.legacy.relative(path);authority.require(isinstance(digest,str) and re.fullmatch('[0-9a-f]{64}',digest),'independent external digest required')
        before=authority.file_state(root,{'path':path});raw=authority.safe.read(root,path)
        authority.require(authority.file_state(root,{'path':path})==before and authority.legacy.digest(raw)==digest,'external admission digest differs')
        pin={'path':path,'bytes':len(raw),'sha256':digest};capture(pin);return json.loads(raw)
    def snapshot(path):
        before=authority.file_state(root,{'path':path});raw=authority.safe.read(root,path)
        authority.require(authority.file_state(root,{'path':path})==before,'snapshot metadata changed during read')
        capture(dict(path=path,bytes=len(raw),sha256=authority.legacy.digest(raw)));return json.loads(raw)
    cohort_raw=authority.safe.read(root,authority.legacy.COHORT)
    authority.require(authority.legacy.digest(cohort_raw)==authority.legacy.COHORT_SHA256,'finite75 cohort changed')
    capture(dict(path=authority.legacy.COHORT,bytes=len(cohort_raw),sha256=authority.legacy.COHORT_SHA256))
    cohort=json.loads(cohort_raw);authority.require(len(cohort)==75,'finite75 cohort required')
    registry=snapshot(authority.legacy.TOOLS+'fixture_registry.json');original=json.loads(json.dumps(registry));paired=[]
    for row in original['sources']:
        if 'current_source' in row:
            paired.append(dict(original=row['source'],originalSHA256=row['source_sha256'],current=row['current_source'],
                currentSHA256=row['current_source_sha256'],role=row['role'],flags=row['frontend_flags']))
        row.pop('current_source',None);row.pop('current_source_sha256',None)
    authority.require(len(original['sources'])==291 and authority.legacy.digest(json.dumps(original,sort_keys=True,separators=(',',':')).encode())
            ==authority.legacy.ORIGINAL_FIELDS_SHA256,'original291 fields changed')
    authority.require(sorted(paired,key=lambda r:r['original'])==cohort,'finite75 current pairs changed')
    for row in cohort:
        for path,key in ((row['original'],'originalSHA256'),(row['current'],'currentSHA256')):
            raw=authority.safe.read(root,authority.legacy.relative(path));authority.require(authority.legacy.digest(raw)==row[key],'Source pair changed')
            capture(dict(path=path,bytes=len(raw),sha256=row[key]),keep=False)
    admission=external(admission_path,admission_sha256)
    authority.require(isinstance(admission,dict) and set(admission)=={'schema','raw','audit','lineage','sidecar','formatter','stagingRootIdentity','reassessment'}
            and admission['schema']=='compact-current-capture-derived-audit/v2','explicit derived-audit schema required')
    authority.require(admission['stagingRootIdentity']==list(identity if _bridge is None else _bridge.current_identity),'explicit staging root identity differs')
    raw=admission['raw'];authority.require(isinstance(raw,dict) and set(raw)==authority.RAW_KEYS,'complete raw evidence set required')
    plan=obj(raw['plan']);actor=capture(raw['actor']);source_review=obj(raw['sourceReview'])
    go=obj(raw['go']);authority.require(bool(capture(raw['goSignature'])),'raw GO signature missing')
    result=obj(raw['result']);completed=obj(raw['completed'])
    manifest=obj(raw['manifest']);terminal=obj(raw['terminal']);frozen=obj(raw['cohort'])
    authority.require(plan.get('schema')=='fresh-current75-compiler-capture-only-plan/v1'
            and plan.get('compilerSourceCommit')==authority.RUST and plan.get('schemeSourceCommit')==authority.SCHEME
            and plan.get('currentInputCommit')==authority.INPUT,'raw plan split epochs differ')
    authority.require(source_review.get('verdict')=='ACCEPT_SOURCE_ONLY_BOUND_FRESH75_COMPILER_CAPTURE',
            'raw Source review not accepted')
    authority.require(source_review.get('inputPlanSHA256')==raw['plan']['sha256']
            and source_review.get('inputDriverSHA256')==authority.legacy.digest(actor)
            and go.get('inputPlanSHA256')==raw['plan']['sha256']
            and go.get('inputDriverSHA256')==raw['actor']['sha256']
            and go.get('reviewSHA256')==raw['sourceReview']['sha256'],'raw plan/actor/review/GO binding differs')
    authority.require(go.get('compilerSourceCommit')==authority.RUST and go.get('currentInputCommit')==authority.INPUT
            and go.get('cohort75SHA256')==raw['cohort']['sha256']
            and authority.content(plan['cohort75'],raw['cohort'])
            and go.get('compilerArtifactsSHA256')==plan['compilerArtifacts']['sha256']
            and isinstance(go.get('nonce'),str) and re.fullmatch('[0-9a-f]{32}',go['nonce']),
            'raw GO/cohort epochs differ')
    authority.require(go.get('limits')==plan.get('limits') and isinstance(plan.get('limits'),dict)
            and plan['limits'],'raw GO/plan limits differ')
    for key in ('compilerRoot','freshRoot','currentRoot','evidence'):
        authority.require(isinstance(plan.get(key),str) and Path(plan[key]).is_absolute(),'raw physical roots required')
    for document in (result,manifest,frozen):
        authority.require(document.get('compilerSourceCommit')==authority.RUST and document.get('currentInputCommit')==authority.INPUT,
                'raw capture epoch differs')
    authority.require(result.get('previousPhaseCredit')==manifest.get('previousPhaseCredit')==0
            and result.get('sourceLabelNormalization') is manifest.get('sourceLabelNormalization') is False,
            'old phase credit or source-label rewriting')
    authority.require(manifest.get('captureRoot')==str(Path(plan['evidence'])/'captured-software'),
            'raw capture root was rewritten')
    authority.require(completed.get('RootTerminalObservationAndIndependentActualAuditRequired') is True,
            'raw final audit hold removed')
    authority.require(completed.get('allCommandsAssessed') is True and completed.get('allCommandsPassed') is False
            and completed.get('freshCommands')==completed.get('selectedOriginals')==75 and completed.get('freshCompilerCapturesPassed')==72
            and completed.get('previousPhaseCredit')==0 and completed.get('finalGuardPassed') is True
            and completed.get('sourceLabelNormalization') is False,'raw72/3 history changed')
    authority.require(type(terminal.get('terminalExit')) is int and terminal['terminalExit']==1
            and terminal.get('limitError') is None and terminal.get('survivingControlledProcesses')==[]
            and terminal.get('resultSHA256')==raw['result']['sha256']
            and terminal.get('completedSHA256')==raw['completed']['sha256']
            and all(type(terminal.get(key)) is int and terminal[key]==expected for key,expected in (
                ('compilerInvocations',75),('compilerExitsZero',75),('postAssessmentPass',72)))
            and terminal.get('postAssessmentRed')==[54,67,69], 'raw terminal1/groups changed')
    authority.require(result.get('qualified') is manifest.get('qualified') is completed.get('qualified') is False
            and result.get('currentConsumerQualified') is completed.get('currentConsumerQualified') is False
            and frozen.get('referenceEpochsCredit')==0 and frozen.get('automaticLedger9HelperSelection') is False
            and authority.content(result['cohort75'],raw['cohort']) and authority.content(manifest['cohort75'],raw['cohort']),
            'raw scope/qualification facts were changed')
    audit=obj(admission['audit'])
    authority.require(set(audit)=={'schema','raw','lineage','formatter','checks','reassessment'}
            and audit['schema']=='compact-current-capture-actual-audit/v2' and audit['raw']==raw
            and audit['lineage']==admission['lineage'] and audit['formatter']==admission['formatter']
            and audit['reassessment']==admission['reassessment']
            and set(audit['checks'])==authority.AUDIT_CHECKS and all(audit['checks'][k] is True for k in authority.AUDIT_CHECKS),
            'independent actual audit missing or mismatched')
    lineage=admission['lineage']
    authority.require(set(lineage)=={'rustCommit','schemeCommit','inputCommit','rustSource69','schemeSource69',
            'rustArtifacts','schemeArtifacts','runtimeInputs','currentInputs'}
            and (lineage['rustCommit'],lineage['schemeCommit'],lineage['inputCommit'])==(authority.RUST,authority.SCHEME,authority.INPUT),
            'composite provenance cannot become one epoch')
    rust69=obj(lineage['rustSource69']);scheme69=obj(lineage['schemeSource69'])
    authority.require(rust69.get('sourceCommit')==authority.RUST and scheme69.get('buildCommit')==authority.SCHEME and rust69.get('rows')==scheme69.get('rows')
            and len(rust69['rows'])==69 and {p['path'] for p in rust69['rows']}==authority.safe.COMPILER_PATHS,
            'Rust/Scheme Source69 equality changed')
    source69_pins=[{k:p[k] for k in ('path','bytes','sha256')} for p in rust69['rows']]
    reproduction=external(reproduction_path,reproduction_sha256)
    authority.require(isinstance(reproduction,dict),'host reproduction object required')
    if reproduction.get('schema')==authority.NIX_SOURCE_REPRODUCTION:
        authority.require(reproduction['stagingAdmissionSHA256']==admission_sha256
                and reproduction['host']=={'system':authority.legacy.sys.platform,'machine':authority.legacy.platform.machine()},'independent native host/staging admission differs')
        if _bridge is None:authority.native_source_epoch_reproduction(root,reproduction,compiler_import_context,compiler,capture,obj,source69_pins)
        else:_bridge.validate_current(reproduction,compiler_import_context,compiler,source69_pins)
    else:
        for pin in source69_pins:capture(pin,keep=False)
    rust_artifacts=obj(lineage['rustArtifacts']);scheme_artifacts=obj(lineage['schemeArtifacts'])
    authority.require(rust_artifacts.get('sourceCommit')==authority.RUST and len(rust_artifacts.get('artifacts',[]))==4
            and scheme_artifacts.get('sourceCommit')==authority.SCHEME and len(scheme_artifacts.get('artifacts',[]))==63,
            'raw4/63 artifact lineage changed')
    authority.require(authority.content(plan['compilerArtifacts'],lineage['rustArtifacts']) and authority.content(manifest['compilerArtifacts'],lineage['rustArtifacts']) and authority.content(plan['borrowedScheme'],lineage['schemeArtifacts'])
            and authority.content(plan['futureSource69'],lineage['rustSource69']) and authority.content(plan['source69'],lineage['schemeSource69'])
            and authority.content(plan['runtimeEquivalence'],lineage['runtimeInputs']) and authority.content(plan['currentInputs'],lineage['currentInputs']),
            'lineage no longer references raw plan inputs')
    runtime_inputs=obj(lineage['runtimeInputs']);current_inputs=obj(lineage['currentInputs'])
    authority.require(runtime_inputs.get('sourceCommit')==authority.RUST and len(runtime_inputs.get('rows',[]))==836
            and current_inputs.get('sourceCommit')==authority.INPUT and len(current_inputs.get('rows',[]))==152,'runtime/current closure records incomplete')
    runtime_by=authority.indexed(runtime_inputs['rows'],'path');authority.require(len(runtime_by)==836,'runtime Source roster duplicated')
    for path,pin in runtime_by.items():
        authority.require(pin.get('kind')=='file' and Path(path).parts[0] in ('runtime-rs','runtime-rs-macros'),'unexpected runtime Source role')
        capture({k:pin[k] for k in ('path','bytes','sha256')},keep=False)
    current_by=authority.indexed(current_inputs['rows'],'relativePath');authority.require(len(current_by)==152,'current Source roster duplicated')
    for path,pin in current_by.items():
        authority.legacy.relative(path);authority.require(pin['path']==str(Path(plan['currentRoot'])/path),'raw current Source path changed')
        capture(dict(path=path,bytes=pin['bytes'],sha256=pin['sha256']),keep=False)
    helpers=frozen.get('helperSourcePins');authority.require(isinstance(helpers,list),'frozen helper Source roster missing')
    expected_current={r[key] for r in cohort for key in ('original','current')}|{authority.legacy.TOOLS+'fixture_registry.json'}|{p['path'] for p in helpers}
    authority.require(set(current_by)==expected_current,'current152 Source/helper roster differs')
    for pin in helpers:
        authority.require(pin['path'] in current_by and authority.content(pin,current_by[pin['path']]),'frozen helper Source pin missing')
    context=admission['reassessment']
    authority.require(isinstance(context,dict) and set(context)==authority.REASSESSMENT_KEYS,'complete separate reassessment authority required')
    authority.require(context['qualification']['sha256']==authority.QUALIFICATION_SHA256 and context['countSuccessors']['sha256']==authority.COUNT_TABLE_SHA256
            and context['pathMappings']['sha256']==authority.PATH_TABLE_SHA256,'unreviewed scoped Q/count/path authority')
    qualification=obj(context['qualification']);reassessed=obj(context['result']);reassess_completed=obj(context['completed'])
    qreview=obj(context['actualReview']);obj(context['actualReviewManifest']);paths=json.loads(capture(context['pathMappings']))
    authority.require(capture(context['qualificationSignature']) and capture(context['goSignature']),'signed reassessment/Q bodies missing')
    for key in ('plan','actor','sourceReview','go','terminal'):capture(context[key])
    authority.require(qualification.get('schema')=='root-qualified-current75-capture-predicate-integrity-darwin/v1'
            and qualification.get('status')=='QUALIFIED_SCOPED_COMPILER_CAPTURE_PREDICATE_INTEGRITY_WITH_EXPLICIT_SUCCESSORS'
            and qualification.get('qualified') is True
            and qualification.get('host')=={'system':'darwin','machine':'arm64'}
            and all(qualification.get(k) is False for k in ('full75BehaviorQualification','currentConsumersQualified','sdkOrProofQualified',
                'nativeLinuxQualified','ciQualified','combinedStackQualified','broadGoalComplete')), 'scoped capture Q cannot grant execution/CI qualification')
    qr=qualification['raw'];qs=qualification['reassessment']
    authority.require(qr['originalExit']==1 and qr['originalAssessmentPASS']==72 and qr['originalAssessmentRED']==[54,67,69]
            and qr['compilerCommandsExitsZero']==75 and qs['exactHistoricalCounts']==57 and qs['explicitCountSuccessors']==10
            and qs['explicitDiagnosticPathCorrespondences']==2 and qs['failedV2Preserved'] is True,'Q raw/reassessment history changed')
    for field,key in [('originalResult','result'),('originalCompleted','completed'),('manifest','manifest'),('rootTerminal','terminal')]:
        authority.require(authority.content(qr[field],raw[key]),'Q binds different raw evidence')
    joins={'plan':'plan','actor':'actor','sourceReview':'sourceReview','go':'go','goSignature':'goSignature','result':'result','completed':'completed',
           'terminal':'terminal','actualReview':'independentAudit','actualReviewManifest':'independentAuditManifest',
           'countSuccessors':'countSuccessors','pathMappings':'diagnosticPathMappings'}
    for key,field in joins.items():authority.require(authority.content(context[key],qs[field]),'Q binds different separate reassessment evidence')
    authority.require(reassessed.get('schema')=='read-only-current75-ten-count-two-path-reassessment/v1'
            and reassessed.get('status')=='READONLY_CAPTURE_PREDICATES_PASS_WITH_TEN_COUNTS_TWO_PATHS'
            and reassessed.get('originalExit')==1 and reassessed.get('originalAssessmentPASS')==72
            and reassessed.get('originalAssessmentRED')==[54,67,69] and reassessed.get('readonlyCasesAssessed')==75
            and reassessed.get('exactCurrentSuccessors')==10 and reassessed.get('unchangedHistoricalCounts')==57
            and len(reassessed.get('diagnosticPathMappings',[]))==2 and reassessed.get('failedV2Preserved') is True
            and reassessed.get('sourceOrRawChanged') is False and reassessed.get('qualificationIssued') is False
            and authority.content(reassessed['originalResultUnchanged'],raw['result']), 'separate v3 reassessment absent or changed')
    authority.require(reassess_completed.get('readOnlyAssessmentPassed') is True
            and reassess_completed.get('reassessmentSHA256')==context['result']['sha256']
            and qreview.get('verdict')=='ACCEPT_SCOPED_READONLY_CAPTURE_INTEGRITY_ACTUAL','independent actual reassessment not accepted')
    origin=qualification['originScope']
    authority.require(origin.get('fallbackOriginsStillUnknown') is True and origin.get('consumedSourceBytes')=='unknown'
            and origin.get('snapshotCorrespondence')=='unknown' and origin.get('diagnosticCorrespondenceIsNotBehaviorEquivalence') is True,
            'fallback origins/diagnostics cannot gain behavior equivalence')
    successor_rows=json.loads(capture(context['countSuccessors']));authority.require(isinstance(successor_rows,list) and len(successor_rows)==10,'exact ten successors required')
    successors={(r['ordinal'],r['program']):r for r in successor_rows}
    authority.require(len(successors)==10 and {key:(r['historicalCount'],r['currentCount']) for key,r in successors.items()}==authority.COUNT_EXPECTATIONS
            and reassessed.get('successors')==successor_rows,'count successors changed')
    cases=authority.indexed(frozen.get('cases'),'ordinal');phases=authority.indexed(result.get('phases'),'ordinal')
    authority.require(set(cases)==set(phases)==set(range(75)),'raw case ordinal coverage differs')
    authority.require(isinstance(raw['cases'],list) and len(raw['cases'])==75,'raw per-case pins required')
    case_records=authority.indexed([obj(p) for p in raw['cases']],'case')
    authority.require(set(case_records)==set(cases),'per-case evidence incomplete')
    commands=authority.indexed(plan.get('commands'),'name');authority.require(len(commands)==75,'frozen75 commands required')
    for (ordinal,name),successor in successors.items():
        case=cases[ordinal];registered=case['registryRow'];prefix=case['outputRelative'];references=authority.indexed(case['programs'],'name')
        authority.require(name in references and successor['historicalCount']==references[name]['sourceFileLabels']
                and successor['originalSource']==registered['source'] and successor['originalSHA256']==registered['source_sha256']
                and successor['currentSource']==registered['current_source'] and successor['currentSHA256']==registered['current_source_sha256']
                and successor['historicalProgram']==references[name]['referenceSource'],'successor frozen Source/program identity changed')
        authority.require(successor['currentSourceFile']['path']==str(Path(plan['currentRoot'])/registered['current_source'])
                and successor['currentSourceFile']['sha256']==registered['current_source_sha256'],'successor current Source identity changed')
        capture(dict(successor['currentSourceFile'],path=registered['current_source']),keep=False)
        for field in ('historicalIR','historicalProgram'):
            old=successor[field];relative=Path(old['path']).relative_to(Path(plan['currentRoot'])).as_posix()
            capture(dict(old,path=relative),keep=False)
        for field,suffix in [('currentIR','contract/compact-rust-ir.json'),('currentProgram','contract/checked-programs/'+name)]:
            authority.require(successor[field]['path']==str(Path(manifest['captureRoot'])/prefix/suffix),'successor current IR/program path changed')

    outputs=authority.indexed(manifest.get('rows'),'path');raw_roster=set()
    for path,pin in outputs.items():
        authority.legacy.relative(path);staged=dict(pin,path=authority.RAW_ROOT+'/'+path);capture(staged,keep=False);raw_roster.add(staged['path'])
    authority.require(authority.legacy.directory_files(root,authority.RAW_ROOT)==raw_roster,'raw copied namespace incomplete/extra')
    for (ordinal,name),successor in successors.items():
        prefix=cases[ordinal]['outputRelative']
        for field,suffix in [('currentIR','contract/compact-rust-ir.json'),('currentProgram','contract/checked-programs/'+name)]:
            authority.require(authority.content(successor[field],outputs[prefix+'/'+suffix]),'successor whole IR/program pin changed')
    authority.require(len(outputs)==qr['rawFiles'] and sum(len(c['programs']) for c in cases.values())==qr['programs']==67,'Q full raw/program roster differs')
    used_successors=set()

    authority.require(admission['sidecar']['path']==authority.SIDECAR,'wrong derived sidecar role')
    sidecar=obj(admission['sidecar'])
    authority.require(set(sidecar)=={'schema','entries'} and sidecar['schema']=='compact-current-emission-derived-fixtures/v2',
            'explicit derived sidecar schema required')
    authority.require(sidecar['entries'],'UNREGISTERED derived current emissions')
    entries=authority.indexed(sidecar['entries'],'ordinal');authority.require(set(entries)==set(cases),'derived staging cohort incomplete')
    formatter=obj(admission['formatter'])
    authority.require(set(formatter)=={'schema','job','rows'} and formatter['schema']=='compact-current-emission-derived-format/v1',
            'explicit actual formatter record required')
    job=obj(formatter['job']);authority.require(job.get('schema')=='compact-current-emission-format-job/v1','actual formatter job required')
    formats=authority.indexed(formatter['rows'],'ordinal');jobs=authority.indexed(job.get('phases'),'ordinal')
    authority.require(set(formats)==set(jobs)==set(cases),'formatter75 coverage incomplete')
    goldens=set();validated=[];covered=set()
    for ordinal,row in enumerate(cohort):
        case=cases[ordinal];phase=phases[ordinal];record=case_records[ordinal];entry=entries[ordinal]
        registered=case['registryRow'];prefix='outputs/fixture-%02d'%ordinal
        authority.require((registered['source'],registered['source_sha256'],registered['current_source'],registered['current_source_sha256'],registered['frontend_flags'])
                ==(row['original'],row['originalSHA256'],row['current'],row['currentSHA256'],row['flags'])
                and case['outputRelative']==prefix,'raw frozen source/prefix differs')
        command=commands['capture-%02d'%ordinal]
        expected=[str(Path(plan['compilerRoot'])/'cargo-target/debug/compactc'),'--target','rust','--skip-zk',
                  '--feature-zkir-v3',*row['flags'],row['current'],str(Path(plan['freshRoot'])/prefix)]
        authority.require(command['argv']==phase.get('argv')==expected and command['cwd']==phase.get('cwd')==plan['currentRoot'],
                'raw absolute argv/cwd must stay exact')
        authority.require(not Path(row['current']).is_absolute() and phase.get('originalSource')==row['original']
                and phase.get('currentSource')==row['current'] and phase.get('currentSHA256')==row['currentSHA256']
                and phase.get('semantic')==('RED_RETAINED' if ordinal in (54,67,69) else 'PASS_FRESH_COMPILER_CAPTURE_ONLY')
                and (ordinal not in (54,67,69) or phase.get('semanticError')=='AssertionError()'),'raw Source/semantic changed')
        authority.legacy.successful({k:phase[k] for k in authority.legacy.STATUS_KEYS})
        authority.require(record.get('compilerSourceCommit')==authority.RUST and record.get('currentInputCommit')==authority.INPUT
                and record.get('registryRow')==registered and record.get('sourceLabelNormalization') is False
                and record.get('qualified') is False,'raw case identity differs')
        authority.require(('assessment' not in record) if ordinal in (54,67,69) else record.get('assessment',{}).get('emittedOnly') is True,
                'raw72/3 case assessment history changed')
        subset={p:v for p,v in outputs.items() if p.startswith(prefix+'/')}
        lock='outputs/.fixture-%02d.compactc.lock'%ordinal
        lock_row={'path':lock,'bytes':0,'sha256':authority.legacy.digest(b'')}
        authority.require(outputs.get(lock)==lock_row and authority.indexed(record['rows'],'path')==dict(subset,**{lock:lock_row}),
                'raw per-case/global inventory or empty lock differs');covered.update(subset);covered.add(lock)
        authority.require(set(entry)=={'ordinal','original','currentSHA256','rawPrefix','rust','programs'}
                and entry['original']==row['original'] and entry['currentSHA256']==row['currentSHA256']
                and entry['rawPrefix']==prefix,'explicit staging map differs')
        destination=authority.legacy.GOLDENS+'/'+Path(row['original']).with_suffix('').as_posix()
        authority.require(entry['rust']['path']==destination+'/lib.rs','wrong current golden destination')
        required={prefix+'/'+p for p in ('contract/lib.rs','contract/compact-rust-ir.json','contract/rust-capabilities.json',
                  'compiler/rust-compatibility.json')};authority.require(required<=set(subset),'raw case required files absent')
        capture(entry['rust']);goldens.add(entry['rust']['path'])
        fmt=formats[ordinal];fmt_job=jobs[ordinal]
        authority.require(set(fmt)=={'ordinal','rawRust','formattedRust','jobOrdinal'} and fmt['jobOrdinal']==ordinal
                and fmt['rawRust']==outputs[prefix+'/contract/lib.rs'] and fmt['formattedRust']==entry['rust']
                and fmt_job.get('rawSHA256')==fmt['rawRust']['sha256']
                and fmt_job.get('formattedSHA256')==entry['rust']['sha256'], 'formatter raw/current hash join differs')
        authority.legacy.successful({k:fmt_job[k] for k in authority.legacy.STATUS_KEYS})
        authority.require(isinstance(fmt_job.get('argv'),list) and fmt_job['argv'] and isinstance(fmt_job.get('cwd'),str),
                'formatter actual argv/cwd missing')
        programs=authority.indexed(entry['programs'],'path');frozen_programs=authority.indexed(case['programs'],'name');expected_programs=set(frozen_programs)
        authority.require({Path(p).name for p in programs}==expected_programs
                and bool(expected_programs)==('--rust-functional-ledger9' in row['flags']),'full program roster differs')
        authority.require({p.removeprefix(prefix+'/contract/checked-programs/') for p in subset if p.startswith(prefix+'/contract/checked-programs/')}
                ==expected_programs,'raw checked-program inventory differs')
        for path,pin in programs.items():
            name=Path(path).name;producer=prefix+'/contract/checked-programs/'+name
            authority.require(path==destination+'/checked-programs/'+name and dict(pin,path=producer)==outputs[producer],
                    'raw program bytes or destination changed')
            program_bytes=capture(pin);goldens.add(path)
            labels=authority.source_labels(json.loads(program_bytes))
            expected_count=frozen_programs[name]['sourceFileLabels']
            if (ordinal,name) in successors:
                expected_count=successors[ordinal,name]['currentCount'];used_successors.add((ordinal,name))
            authority.require(type(expected_count) is int and expected_count>0 and len(labels)==expected_count
                    and all(label==row['current'] for label in labels),'raw program Source labels changed')
        validated.append((row['original'],entry))
    authority.require(covered==set(outputs),'raw inventory has unowned files')
    authority.require(used_successors==set(authority.COUNT_EXPECTATIONS),'not all ten exact current counts checked')
    if reproduction.get('schema')==authority.NIX_SOURCE_REPRODUCTION:
        # Already authenticated before historical/live Source roles diverged.
        # All actual current Source/material pins remain in the final barrier.
        pass
    elif reproduction.get('schema')==authority.NIX_REPRODUCTION:
        authority.require(reproduction['stagingAdmissionSHA256']==admission_sha256
                and reproduction['host']=={'system':authority.legacy.sys.platform,'machine':authority.legacy.platform.machine()},'independent native host/staging admission differs')
        authority.native_import_reproduction(root,reproduction,compiler_import_context,compiler,capture,obj,source69_pins)
    else:
        authority.require(compiler_import_context is None,'import context cannot be ignored by legacy reproduction')
        authority.require(set(reproduction)=={'schema','stagingAdmissionSHA256','host','compilerCommit','sourceCommit','compilerExecutable',
                'compilerSoftware','compilerSource'} and reproduction['schema']=='compact-current-emission-reproduction/v1'
                and reproduction['stagingAdmissionSHA256']==admission_sha256
                and reproduction['host']=={'system':authority.legacy.sys.platform,'machine':authority.legacy.platform.machine()}
                and reproduction['compilerCommit']==authority.RUST and reproduction['sourceCommit']==authority.INPUT,
                'independent host reproduction admission differs')
        executable=authority.legacy.relative(reproduction['compilerExecutable']);actual=Path(compiler)
        if not actual.is_absolute():actual=root/actual
        authority.require(actual==root/executable,'fresh compiler executable differs')
        software=authority.indexed(reproduction['compilerSoftware'],'path');authority.require(executable in software,'fresh compiler Software closure missing')
        source=authority.indexed(reproduction['compilerSource'],'path');authority.require(set(source)==authority.safe.COMPILER_PATHS,'fresh Source69 roster differs')
        authority.require(list(sorted(source.values(),key=lambda p:p['path']))==list(sorted(source69_pins,key=lambda p:p['path'])),
                'fresh Source69 does not match admitted Rust/Scheme equality')
        for pin in [*software.values(),*source.values()]:capture(pin,keep=False)
    authority.require(authority.legacy.directory_files(root,authority.legacy.GOLDENS)==goldens,'derived golden namespace incomplete/extra')
    pins=list(pin_map.values())
    immutable=json.dumps(pins,sort_keys=True).encode();golden_bytes=json.dumps(sorted(goldens)).encode();raw_bytes=json.dumps(sorted(raw_roster)).encode()
    critical=[pin for pin in pins if not Path(pin['path']).is_relative_to(authority.RAW_ROOT) and not Path(pin['path']).is_relative_to(authority.legacy.GOLDENS)]
    shared=authority.Snapshot(immutable,json.dumps(states,sort_keys=True).encode(),json.dumps(critical,sort_keys=True).encode(),golden_bytes,raw_bytes,identity)
    bindings={}
    for original,entry in validated:
        row=next(r for r in cohort if r['original']==original);prefix=entry['rawPrefix'];raw_directory=authority.RAW_ROOT+'/'+prefix
        golden_directory=str(Path(entry['rust']['path']).parent)
        # Both paths are already canonical portable names; avoid reparsing the
        # complete raw roster as Path objects for each of the 75 cases.
        case_raw={path for path in raw_roster
                  if path==raw_directory or path.startswith(raw_directory+'/')}
        lock=authority.RAW_ROOT+'/outputs/.fixture-%02d.compactc.lock'%entry['ordinal']
        case_gold={entry['rust']['path'],*(p['path'] for p in entry['programs'])}
        selected=case_raw|case_gold|{lock,row['original'],row['current']}
        case_pins=[pin_map[path] for path in sorted(selected)]
        bindings[root/original]=authority.Binding(root,entry['rust']['path'],tuple(p['path'] for p in entry['programs']),
            json.dumps(case_pins,sort_keys=True).encode(),json.dumps(sorted(case_gold)).encode(),json.dumps(sorted(case_raw)).encode(),
            identity,shared,raw_directory,golden_directory)
    authority.unchanged(next(iter(bindings.values())));return bindings
