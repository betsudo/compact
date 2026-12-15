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
"""Bind only current CI identity to reviewed historical data, never issue audit facts.

Both authenticated compiler imports precede capture/payload overlay. Context is
supplied independently by workflow metadata, never copied from the import receipt.
No compiler, Nix, signer, archive importer or cleanup runs in this helper.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys

import current_emission_payload as payload

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/compact-rust-backend'))
import current_emission_derived_gate as gate

PREFIX = 'tools/compact-rust-backend/tests/current-emission-native/'
CAPTURE = PREFIX+'ci-source.json'
STAGE = PREFIX+'ci-staging-admission.json'
REPRODUCTION = PREFIX+'ci-reproduction.json'
TEMPLATE = 'tools/compact-rust-backend/tests/current-emission-metadata/epoch/format-only-v3/admission.json'
TEMPLATE_SHA = 'e5bb0c310d074b9d757b42d8f6a97e60503b8e0b66be804cefbc2e5387725bb0'
CHANNEL = 'tools/compact-rust-backend/tests/current-emission-payload.json'
ARCHIVE = 'tools/compact-rust-backend/tests/current-emission-payload.tar.gz'
CONTEXT_KEYS = {'repository','source_sha','system','run_id','run_attempt','producer_attempt','artifact_id'}
require = payload.require

def digest(body): return hashlib.sha256(body).hexdigest()
def data(value): return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def root_identity(root):
    root.check();s=os.fstat(root.fd);return [s.st_dev,s.st_ino,s.st_uid,s.st_mode]
def git(*args):
    return subprocess.run(['git',*args],cwd=ROOT,check=True,stdout=subprocess.PIPE).stdout

def context_value(raw,source_sha):
    value=json.loads(raw)
    require(isinstance(value,dict) and set(value)==CONTEXT_KEYS and all(type(v) is str for v in value.values()),'independent seven-field context required')
    require(value['source_sha']==source_sha and re.fullmatch('[0-9a-f]{40}',source_sha)
        and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',value['repository'])
        and value['system']=='x86_64-linux' and all(re.fullmatch('[1-9][0-9]*',value[k]) for k in ('run_id','run_attempt','producer_attempt','artifact_id'))
        and int(value['producer_attempt'])<=int(value['run_attempt']),'invalid external CI context')
    return value

def write_new(root,name,body):
    require(name in (CAPTURE,STAGE,REPRODUCTION) and len(body)<=4*1024**2,'finite CI metadata role')
    parent,leaf,chain,opened=root.parent(name,create=True);fd=None
    try:
        root.check_parent(chain);fd=os.open(leaf,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        pending=memoryview(body)
        while pending:
            count=os.write(fd,pending);require(count>0,'short CI metadata write');pending=pending[count:]
        os.fchmod(fd,0o444);os.fsync(fd);before=os.fstat(fd);os.lseek(fd,0,os.SEEK_SET);check=bytearray()
        while len(check)<=len(body):
            part=os.read(fd,min(1048576,len(body)+1-len(check)))
            if not part:break
            check.extend(part)
        after=os.fstat(fd);named=os.stat(leaf,dir_fd=parent,follow_symlinks=False)
        require(stat.S_ISREG(after.st_mode) and after.st_uid==os.getuid() and after.st_nlink==1
            and stat.S_IMODE(after.st_mode)==0o444 and bytes(check)==body
            and payload.stamp(before)==payload.stamp(after)==payload.stamp(named),'produced CI metadata rebound')
        root.check_parent(chain);root.files[name]=payload.stamp(after)
    finally:
        if fd is not None:os.close(fd)
        for held in reversed(opened):os.close(held)
    return dict(path=name,bytes=len(body),sha256=digest(body))

def hydrate_template(raw,identity):
    require(len(raw)==26276 and digest(raw)==TEMPLATE_SHA,'reviewed historical staging template differs')
    value=json.loads(raw);require(value['stagingRootIdentity'] is None,'template identity already bound')
    require(type(identity) is list and len(identity)==4 and all(type(v) is int for v in identity),'four-field staging identity required')
    token=b'"stagingRootIdentity": null';require(raw.count(token)==1,'unique unbound identity slot')
    # Every historical audit, raw result, formatter and reassessment byte stays exact.
    return raw.replace(token,b'"stagingRootIdentity": '+json.dumps(identity).encode())

def capture_source(root,context):
    require(git('rev-parse','HEAD').decode().strip()==context['source_sha'],'issuer checkout differs')
    require(not git('status','--porcelain','--untracked-files=no'),'imports must finish on clean tracked Source before overlay')
    states={};pins=[]
    paths=sorted(set(gate.safe.COMPILER_PATHS)|{'flake.lock',CHANNEL,ARCHIVE,gate.NIX_IMPORT,gate.NIX_FORWARDER})
    for path in paths:
        raw,state=root.read(path);states[path]=list(state)
        if path not in (gate.NIX_IMPORT,gate.NIX_FORWARDER):
            require(raw==git('show',context['source_sha']+':'+path),'clean committed Source body differs')
        if path in gate.safe.COMPILER_PATHS:pins.append(dict(path=path,bytes=len(raw),sha256=digest(raw)))
    receipt=json.loads(root.read(gate.NIX_IMPORT)[0]);require(receipt['context']==context,'independent import context differs')
    channel=json.loads(root.read(CHANNEL)[0]);archive=root.read(ARCHIVE)[0]
    require(channel['schema']=='compact-current-emission-payload-channel/v1' and channel['archive']=='current-emission-payload.tar.gz'
        and channel['index_sha256']==payload.INDEX_SHA256 and channel['files']==payload.ROW_COUNT
        and channel['body_bytes']==payload.TOTAL_BYTES and len(archive)==channel['archive_bytes']
        and digest(archive)==channel['archive_sha256'],'trusted checkout payload channel differs')
    commit_object=git('cat-file','commit',context['source_sha'])
    encoded=base64.b64encode(commit_object).decode()
    tree=git('rev-parse',context['source_sha']+'^{tree}').decode().strip()
    require(tree==gate.committed_tree(context['source_sha'],encoded),'actual commit/tree observation differs')
    value=dict(schema=gate.NIX_SOURCE_CAPTURE,context=context,rootIdentity=root_identity(root),
        compilerSource=pins,states=states,archiveSHA256=channel['archive_sha256'],
        sourceTree=tree,commitObject=encoded,trackedSourceClean=True,qualified=False)
    pin=write_new(root,CAPTURE,data(value))
    for path,state in states.items():root.read(path,tuple(state))
    return dict(capture=pin,archiveSHA256=value['archiveSHA256'],compilerExecuted=False,qualified=False)

def stage(root,context,capture_sha):
    raw,_=root.read(CAPTURE);require(digest(raw)==capture_sha,'externally passed Source capture digest differs');captured=json.loads(raw)
    require(captured['schema']==gate.NIX_SOURCE_CAPTURE and captured['context']==context
        and captured['rootIdentity']==root_identity(root) and git('rev-parse','HEAD').decode().strip()==context['source_sha'],'captured Source/context/root differs')
    # Only the reviewed payload's formerly empty tracked sidecar may now differ.
    require(not git('diff','--name-only','HEAD','--','.',':(exclude)'+payload.SIDECAR),'tracked Source changed outside payload sidecar')
    for path,state in captured['states'].items():root.read(path,tuple(state))
    template,_=root.read(TEMPLATE);admission=hydrate_template(template,root_identity(root));admission_sha=digest(admission)
    receipt,receipt_state=root.read(gate.NIX_IMPORT)
    reproduction=dict(schema=gate.NIX_REPRODUCTION,stagingAdmissionSHA256=admission_sha,
        host=dict(system=sys.platform,machine=platform.machine()),
        rawLineage=dict(rustCommit=gate.RUST,schemeCommit=gate.SCHEME,inputCommit=gate.INPUT),
        compilerBuildCommit=context['source_sha'],compilerExecutable=gate.NIX_FORWARDER,
        compilerMaterial=dict(path=gate.NIX_IMPORT,bytes=len(receipt),sha256=digest(receipt)),compilerSource=captured['compilerSource'])
    def capture(pin,keep=True):
        body,_=root.read(pin['path']);require(len(body)==pin['bytes'] and digest(body)==pin['sha256'],'native metadata pin differs');return body
    def obj(pin):return json.loads(capture(pin))
    historical=obj(json.loads(admission)['lineage']['rustSource69'])
    historical69=[{key:pin[key] for key in ('path','bytes','sha256')} for pin in historical['rows']]
    delta=gate.compiler_source_delta(historical69,captured['compilerSource'])
    if delta:
        reproduction.update(schema=gate.NIX_SOURCE_REPRODUCTION,sourceEpoch=dict(path=CAPTURE,bytes=len(raw),sha256=capture_sha),
            sourceDelta=delta,compilerBuildTree=captured['sourceTree'])
    # Existing gate checks receipt consistency under the independently supplied
    # workflow context; it issues no signature, audit fact or behavior result.
    if delta:
        gate.native_source_epoch_reproduction(ROOT,reproduction,context,str(ROOT/gate.NIX_FORWARDER),capture,obj,historical69)
    else:
        gate.native_import_reproduction(ROOT,reproduction,context,str(ROOT/gate.NIX_FORWARDER),capture,obj,captured['compilerSource'])
    staging_pin=write_new(root,STAGE,admission);reproduction_pin=write_new(root,REPRODUCTION,data(reproduction))
    for path,state in captured['states'].items():root.read(path,tuple(state))
    root.read(gate.NIX_IMPORT,receipt_state)
    for pin in (staging_pin,reproduction_pin):root.read(pin['path'],root.files[pin['path']])
    return dict(staging=staging_pin,reproduction=reproduction_pin,compilerImportContext=context,
        compiler=str(ROOT/gate.NIX_FORWARDER),historicalAuditChanged=False,compilerExecuted=False,qualified=False)

def validate_corpus_epoch(root,context,args):
    # Readiness validation only: no metadata hydration, signature or audit facts.
    # Old capture/payload/stage must precede the separately admitted new overlay.
    mode=getattr(args,'mode','validate-corpus-epoch')
    if mode in ('validate-corpus-source430','validate-corpus-source430-v2'):
        import current_emission_source430_gate as epoch
    else:
        import current_emission_corpus_epoch_gate as epoch
    require(git('rev-parse','HEAD').decode().strip()==context['source_sha'],'current issuer checkout differs')
    root.check()
    kwargs=dict(reproduction_path=args.epoch_reproduction,
        reproduction_sha256=args.epoch_reproduction_sha256,compiler_import_context=context)
    if mode=='validate-corpus-source430-v2':
        kwargs.update(authority_map_path=getattr(args,'current_emission_v2_map',None),
            authority_map_sha256=getattr(args,'current_emission_v2_map_sha256',None))
        loader=epoch.load_bindings_v2_map
    else:loader=epoch.load_bindings
    bindings=loader(ROOT,args.epoch_admission,args.epoch_admission_sha256,str(ROOT/gate.NIX_FORWARDER),**kwargs)
    try:
        require(len(bindings)==75,'new corpus75 readiness incomplete')
        return dict(corpusBindings=75,compilerExecuted=False,qualified=False,
            scope='ADMITTED_NEW_CORPUS_INPUT_READINESS_ONLY_NOT_COMPARISON')
    finally:epoch.finish_batch(bindings)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=('capture','stage','validate-corpus-epoch','validate-corpus-source430','validate-corpus-source430-v2'))
    ap.add_argument('--source-sha',required=True);ap.add_argument('--compiler-import-context',required=True);ap.add_argument('--source-capture-sha256')
    ap.add_argument('--epoch-admission');ap.add_argument('--epoch-admission-sha256')
    ap.add_argument('--epoch-reproduction');ap.add_argument('--epoch-reproduction-sha256')
    ap.add_argument('--current-emission-v2-map');ap.add_argument('--current-emission-v2-map-sha256')
    args=ap.parse_args()
    present=args.current_emission_v2_map is not None
    if present!=(args.current_emission_v2_map_sha256 is not None)or (args.mode=='validate-corpus-source430-v2')!=present:
        ap.error('explicit Source430 v2 requires its independent map path/SHA256 pair; other routes forbid it')
    require(sys.platform=='linux' and platform.machine()=='x86_64','native Linux CI staging only')
    context=context_value(args.compiler_import_context,args.source_sha);root=payload.Root(ROOT)
    try:
        if args.mode in ('validate-corpus-epoch','validate-corpus-source430','validate-corpus-source430-v2'):
            require(args.source_capture_sha256 is None,'readiness does not mint Source capture authority')
            value=validate_corpus_epoch(root,context,args)
        elif args.mode=='capture':require(args.source_capture_sha256 is None,'no fabricated capture authority');value=capture_source(root,context)
        else:
            require(re.fullmatch('[0-9a-f]{64}',args.source_capture_sha256 or ''),'external Source capture digest required')
            value=stage(root,context,args.source_capture_sha256)
        print(json.dumps(value));return 0
    finally:root.close()
if __name__=='__main__':raise SystemExit(main())
