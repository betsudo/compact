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
"""Finite 8a75 data transport; Root authority and native reproduction are external.

Build/import never activate a sidecar, issue qualification or execute a compiler.
Hydration requires real same-run Linux x86 native Source-v2 plus independent Root
authorization of the computed admission/reproduction digests. No signer runs here.
"""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time

HERE = Path(__file__).parent
def digest(body): return hashlib.sha256(body).hexdigest()
for name, expected in (
    ('current_emission_payload.py', '3fb8414523835c85c4d398c4f2a26bbe125667123d8bfc9dcb11498a558dcf63'),
    ('stage_current_emission_ci.py', 'f14dbc6b80cd0225c23093358bf529ab780cd1bb2ce7555aa31c702c991ae1b5')):
    if digest((HERE/name).read_bytes()) != expected: raise ValueError('reviewed dependency differs')
import current_emission_payload as payload
import stage_current_emission_ci as native

ROOT = HERE.resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools/compact-rust-backend'))
import current_emission_corpus_epoch_gate as epoch

require = payload.require
PREFIX = 'tools/compact-rust-backend/tests/current-emission-corpus-8a75/'
SIDECAR = 'tools/compact-rust-backend/current_emission_corpus_epoch_fixtures.json'
RECIPE_SHA = 'bc64aa15ba3629e6c35271f3938198da4efb7daa63d20876cd89b245696fd515'
INDEX_SHA = '6d3672c02d8dd94dce507f30c7cb22ff4406fbe2dadbaaa64f102fb101fe3917'
# Filled only by independently reviewed final49 pack/channel adoption, never self-hash.
CHANNEL_SHA256 = 'b9c4100028b3a7fc384ac9fd42ebf056be90abbb90139b67868d85cf5cc94321'
FINAL_INDEX_SHA = 'eb8b9ea78f5006d07bf32ea56a75a595452e85075d9bdd2a9d63bfe722e8c441'
QUALIFICATION_SHA = 'b86120d084752af9fb482cb8806c6e2ac2df985db0399e69b01ce08e8fc96f9d'
SIGNATURE_SHA = 'dc74e1cf5a7e0552562051739b8bd3f653e0fcb18e5398f7e208888f88bcf6d4'
KEY_SHA = 'b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62'
SIGNER = 'F8851C118C66BF98DB9B1B5DB75A9FB8C6327844'
TEMPLATE_SHA = '118e8022c06b547cf62b681982ea435531df0899224f1cb0352c18cc4e1bbde1'
SIDECAR_SHA = '09e618dc8ce1648d2ce600b4cf150d6811361d270f5c208eb67cd721c8100f03'
EMPTY_SHA = 'e7e4a93e37c466f7ca6464e76db314a2ec1a954b4a50bd8e88c6a7f9fb4af835'
PACK_BYTES = 10441913
MAX = 32*1024**2
START = time.monotonic()

def data(value): return (json.dumps(value, sort_keys=True, indent=2)+'\n').encode()
def tick(root):
    root.check()
    require(time.monotonic()-START <= 300, 'finite transport/hydration deadline')
    require(shutil.disk_usage(root.path).free >= payload.FREE_FLOOR+MAX, 'transport disk floor')
def external(path, expected=None):
    path = Path(path); root = payload.Root(path.parent)
    try:
        body, seal = root.read(path.name)
        if expected is not None: require(digest(body)==expected, 'external input digest differs')
        return body
    finally: root.close()
def pin(name, body): return dict(path=name, bytes=len(body), sha256=digest(body))
def identity(root):
    root.check(); s=os.fstat(root.fd); return [s.st_dev,s.st_ino,s.st_uid,s.st_mode]

def write(root, name, body, allowed, replace_empty=False):
    """Existing payload custody algorithm, with an exact operation-specific set."""
    require(name in allowed and len(body)<=MAX, 'undeclared finite output')
    parent, leaf, chain, opened = root.parent(name, create=True); fd=None
    try:
        root.check_parent(chain)
        if replace_empty:
            require(name==SIDECAR, 'only explicit new corpus sidecar replacement')
            old, oldseal=root.read(name)
            require(len(old)==85 and digest(old)==EMPTY_SHA, 'new corpus sidecar already active')
            fd=os.open(leaf,os.O_RDWR|os.O_NOFOLLOW,dir_fd=parent)
            require(payload.stamp(os.fstat(fd))==oldseal, 'empty sidecar rebound')
            os.ftruncate(fd,0)
        else: fd=os.open(leaf,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        pending=memoryview(body)
        while pending:
            count=os.write(fd,pending); require(count>0,'short transport write'); pending=pending[count:]
        os.fchmod(fd,0o444);os.fsync(fd);before=os.fstat(fd);os.lseek(fd,0,os.SEEK_SET);check=bytearray()
        while len(check)<=len(body):
            chunk=os.read(fd,min(1048576,len(body)+1-len(check)))
            if not chunk:break
            check.extend(chunk)
        after=os.fstat(fd);named=os.stat(leaf,dir_fd=parent,follow_symlinks=False)
        require(stat.S_ISREG(after.st_mode) and after.st_uid==os.getuid() and after.st_nlink==1
            and stat.S_IMODE(after.st_mode)==0o444 and bytes(check)==body
            and payload.stamp(before)==payload.stamp(after)==payload.stamp(named),'produced output rebound')
        root.files[name]=payload.stamp(after);root.check_parent(chain)
    finally:
        if fd is not None:os.close(fd)
        for held in reversed(opened):os.close(held)
    return pin(name,body)

def index(raw):
    require(digest(raw)==INDEX_SHA, 'reviewed47 corpus index differs')
    value=json.loads(raw);require(set(value)=={'schema','rows'} and value['schema']=='compact-current75-corpus-portable-index/v1','corpus index schema')
    result={}
    for row in value['rows']:
        require(set(row)=={'path','bytes','sha256'},'whole corpus pin')
        name=str(payload.relative(row['path']))
        require((name.startswith(PREFIX) or name==SIDECAR) and name not in result
            and type(row['bytes']) is int and 0<=row['bytes']<=MAX and re.fullmatch('[0-9a-f]{64}',row['sha256']), 'finite corpus path/body')
        result[name]=row
    require(len(result)==47 and sum(x['bytes'] for x in result.values())==PACK_BYTES
        and result[SIDECAR]['sha256']==SIDECAR_SHA, 'exact47 static rows/bytes')
    return result

def verify_qualification(args, qraw, sig, request):
    require(json.loads(qraw)==request and len(qraw)==1109 and digest(qraw)==QUALIFICATION_SHA
        and len(sig)==833 and digest(sig)==SIGNATURE_SHA, 'exact scoped Root qualification required')
    key=external(args.key,KEY_SHA);home=payload.Root(args.gpg_home)
    try:
        require(identity(home)[2]==os.getuid() and stat.S_IMODE(os.fstat(home.fd).st_mode)==0o700
            and not list(home.path.iterdir()), 'fresh owned mode700 purpose-specific GPG home')
        bodies={'key.asc':key,'qualification.json':qraw,'qualification.json.asc':sig}
        for name,body in bodies.items():write(home,name,body,set(bodies))
        # No public-key import: it probes gpg-agent even without secret keys.
        # Dearmor only the pinned public bytes; gpgv reads only this exact ring.
        common=['gpg','--no-options','--batch','--no-autostart','--homedir',str(home.path),'--no-auto-key-retrieve','--auto-key-locate','clear']
        env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'LANG':'C','LC_ALL':'C','HOME':str(home.path)}
        converted=subprocess.run(common+['--output','-','--dearmor',str(home.path/'key.asc')],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        for name,body in [('dearmor.stdout',converted.stdout),('dearmor.stderr',converted.stderr)]:write(home,name,body,{'dearmor.stdout','dearmor.stderr'})
        require(converted.returncode==0 and 0<len(converted.stdout)<=65536, 'bounded pinned public-key dearmor failed')
        write(home,'public-keyring.gpg',converted.stdout,{'public-keyring.gpg'})
        verified=subprocess.run(['gpgv','--homedir',str(home.path),'--keyring',str(home.path/'public-keyring.gpg'),
            '--status-fd','1',str(home.path/'qualification.json.asc'),str(home.path/'qualification.json')],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        for name,body in [('verify.stdout',verified.stdout),('verify.stderr',verified.stderr)]:write(home,name,body,{'verify.stdout','verify.stderr'})
        require(verified.returncode==0 and ('[GNUPG:] VALIDSIG '+SIGNER+' ').encode() in verified.stdout,
            'actual scoped Root qualification signature failed')
        for name in (*bodies,'public-keyring.gpg'):home.read(name,home.files[name])
        home.check()
        return dict(actuallyExecuted=True,exit=verified.returncode,inputSHA256=digest(qraw),signatureSHA256=digest(sig),
            keySHA256=KEY_SHA,fingerprint=SIGNER,statusSHA256=digest(verified.stdout),purpose='CURRENT75_BYTE_EQUALITY_INPUTS',
            verificationMethod='GPGV_EXACT_PINNED_PUBLIC_KEYRING',keyringSHA256=digest(converted.stdout))
    finally:home.close()

def channel(args):
    require(type(CHANNEL_SHA256) is str and re.fullmatch('[0-9a-f]{64}',CHANNEL_SHA256),
        'UNARMED: final49 channel must be independently reviewed and Source pinned')
    value=json.loads(external(args.channel,CHANNEL_SHA256))
    require(set(value)=={'schema','archiveSHA256','indexSHA256','qualificationSHA256','signatureSHA256','keySHA256','fingerprint'}
        and value['schema']=='compact-current75-corpus-portable-channel/v1' and value['keySHA256']==KEY_SHA
        and value['fingerprint']==SIGNER and all(re.fullmatch('[0-9a-f]{64}',value[k]) for k in ('archiveSHA256','indexSHA256','qualificationSHA256','signatureSHA256')),
        'Source-authenticated final49 channel differs')
    return value

def qualified_index(raw, trusted):
    require(digest(raw)==trusted['indexSHA256'], 'Source-pinned final49 index differs')
    value=json.loads(raw);rows=value['rows'];require(value['schema']=='compact-current75-corpus-portable-index/v1' and len(rows)==49,'final49 corpus roster required')
    extra={x['path']:x for x in rows if x['path'] in (PREFIX+'qualification.json',PREFIX+'qualification.json.asc')}
    require(set(extra)=={PREFIX+'qualification.json',PREFIX+'qualification.json.asc'} and extra[PREFIX+'qualification.json']['sha256']==trusted['qualificationSHA256']
        and extra[PREFIX+'qualification.json.asc']['sha256']==trusted['signatureSHA256'],'Source-pinned Root qualification/signature differs')
    static=data(dict(schema=value['schema'],rows=[x for x in rows if x['path'] not in extra]));mapped=index(static)
    for name,row in extra.items():
        require(set(row)=={'path','bytes','sha256'} and type(row['bytes']) is int and 0<row['bytes']<=65536,'bounded exact Root control row')
        mapped[name]=row
    return mapped

def build(args):
    recipe=json.loads(external(args.recipe,RECIPE_SHA));require(recipe['schema']=='compact-current75-corpus-portable-recipe/v1','fixed recipe schema')
    idx=data(dict(schema='compact-current75-corpus-portable-index/v1', rows=[x['destination'] for x in recipe['rows']]))
    rows=index(idx);bodies={}
    for row in recipe['rows']:
        target=row['destination'];body=external(row['source'],target['sha256'])
        require(len(body)==target['bytes'] and target==rows[target['path']], 'recipe Source/pin differs')
        bodies[target['path']]=body
    qraw=external(args.qualification,args.qualification_sha256);sig=external(args.signature,args.signature_sha256)
    verification=verify_qualification(args,qraw,sig,recipe['qualificationPayload'])
    bodies[PREFIX+'qualification.json']=qraw;bodies[PREFIX+'qualification.json.asc']=sig
    idx=data(dict(schema='compact-current75-corpus-portable-index/v1',rows=[pin(name,body) for name,body in sorted(bodies.items())]))
    require(digest(idx)==FINAL_INDEX_SHA,'reviewed final49 index differs')
    output=Path(args.output);root=payload.Root(output.parent)
    try:
        tick(root);memory=io.BytesIO()
        with gzip.GzipFile(filename='',mode='wb',fileobj=memory,mtime=0,compresslevel=9) as gz:
            with tarfile.open(fileobj=gz,mode='w|',format=tarfile.USTAR_FORMAT) as tar:
                for name,body in [('corpus-index.json',idx),*sorted(bodies.items())]:
                    tick(root);entry=tarfile.TarInfo(name);entry.size=len(body);entry.mode=0o444;entry.uid=entry.gid=entry.mtime=0
                    tar.addfile(entry,io.BytesIO(body));require(memory.tell()<=MAX,'compressed corpus cap')
        body=memory.getvalue();require(len(body)<=MAX,'final compressed corpus cap')
        result=write(root,output.name,body,{output.name});tick(root)
        root.read(output.name,root.files[output.name]);return dict(archive=result,indexSHA256=digest(idx),files=49,bodyBytes=sum(len(b) for b in bodies.values()),qualificationVerification=verification,qualified=False,authorityIssued=False)
    finally:root.close()

def unpack(args):
    trusted=channel(args);require(args.archive_sha256==trusted['archiveSHA256'],'Source-pinned archive channel differs')
    body=external(args.archive,args.archive_sha256);require(len(body)<=MAX,'corpus archive cap');root=payload.Root(args.root)
    try:
        tick(root);require(not os.path.lexists(root.path/PREFIX.rstrip('/')),'new corpus namespace already exists')
        old,_=root.read(SIDECAR);require(digest(old)==EMPTY_SHA,'new sidecar must remain empty during portable import')
        with tarfile.open(fileobj=io.BytesIO(body),mode='r:gz') as tar:
            first=tar.next();require(first is not None and first.name=='corpus-index.json' and first.type==tarfile.REGTYPE
                and first.mode==0o444 and not first.pax_headers and first.size<=MAX,'first corpus index')
            rows=qualified_index(tar.extractfile(first).read(),trusted);bodies={}
            while True:
                entry=tar.next()
                if entry is None:break
                tick(root);name=str(payload.relative(entry.name))
                require(name in rows and name not in bodies and entry.type==tarfile.REGTYPE and entry.mode==0o444
                    and entry.uid==entry.gid==entry.mtime==0 and not entry.pax_headers and entry.size==rows[name]['bytes'],'exact ordinary corpus member')
                raw=tar.extractfile(entry).read();require(digest(raw)==rows[name]['sha256'],'corpus whole body differs');bodies[name]=raw
            require(set(bodies)==set(rows) and not tar.pax_headers,'incomplete/extra corpus members')
        request=json.loads(external(args.recipe,RECIPE_SHA))['qualificationPayload']
        verification=verify_qualification(args,bodies[PREFIX+'qualification.json'],bodies[PREFIX+'qualification.json.asc'],request)
        allowed=set(rows)-{SIDECAR}
        for name in sorted(allowed):tick(root);write(root,name,bodies[name],allowed)
        require(root.namespace(PREFIX)[0]==allowed,'extra/absent new corpus files')
        for name in allowed:root.read(name,root.files[name])
        require(root.read(SIDECAR)[0]==old,'portable import activated sidecar');tick(root)
        return dict(imported=48,sidecarDeferred=True,indexSHA256=trusted['indexSHA256'],qualificationVerification=verification,qualified=False)
    finally:root.close()

def hydrate(args):
    require(sys.platform=='linux' and platform.machine()=='x86_64','same-run native Linux x86 hydration only')
    trusted=channel(args);context=native.context_value(args.context,args.source_sha);root=payload.Root(args.root);old=None
    try:
        tick(root);template=external(args.template,TEMPLATE_SHA);admission=json.loads(template)
        request=json.loads(external(args.recipe,RECIPE_SHA))['qualificationPayload']
        qraw=external(args.qualification,args.qualification_sha256);sig=external(args.signature,args.signature_sha256)
        require(digest(qraw)==trusted['qualificationSHA256'] and digest(sig)==trusted['signatureSHA256'], 'Source-authenticated qualification differs')
        verification=verify_qualification(args,qraw,sig,request)
        require(root.read(PREFIX+'qualification.json')[0]==qraw and root.read(PREFIX+'qualification.json.asc')[0]==sig,'imported Root qualification bytes changed')
        sidecar=external(args.sidecar,SIDECAR_SHA)
        stage_name=native.STAGE;repro_name=native.REPRODUCTION
        stage_raw,_=root.read(stage_name);repro_raw,_=root.read(repro_name);repro=json.loads(repro_raw)
        require(repro['schema']==epoch.history.NIX_SOURCE_REPRODUCTION,'real native Source-v2 required; no host envelope')
        source=json.loads(root.read(admission['source69']['path'])[0]);require(repro['compilerSource']==source['rows'],'same-run compiler Source69 differs')
        old=epoch.history.load_bindings(root.path,stage_name,digest(stage_raw),str(root.path/epoch.history.NIX_FORWARDER),
            reproduction_path=repro_name,reproduction_sha256=digest(repro_raw),compiler_import_context=context)
        admission['rootIdentity']=identity(root);admission['historyAdmission']=pin(stage_name,stage_raw)
        admission['qualification']={'receipt':pin(PREFIX+'qualification.json',qraw),'signature':pin(PREFIX+'qualification.json.asc',sig)}
        a_body=data(admission);r_body=data(dict(schema=epoch.REPRO_SCHEMA,epochAdmissionSHA256=digest(a_body),historyReproduction=pin(repro_name,repro_raw),context=context))
        expected=dict(schema='root-authorized-current75-corpus-hydration/v1',purpose='CURRENT75_BYTE_EQUALITY_INPUTS',
            rootIdentity=identity(root),portableIndexSHA256=trusted['indexSHA256'],qualificationVerification=verification,admissionSHA256=digest(a_body),reproductionSHA256=digest(r_body),
            sidecarSHA256=SIDECAR_SHA,qualificationSHA256=digest(qraw),signatureSHA256=digest(sig),context=context)
        if args.mode=='hydrate-preview':return dict(requiredExternalRootAuthorization=expected,qualified=False,writesPerformed=False)
        authorization=json.loads(external(args.authorization,args.authorization_sha256));require(authorization==expected,'external Root authorization/body differs')
        # Root authenticates the qualification signature AND authorization digest
        # before this invocation. Neither a copied Darwin identity nor this helper
        # is a source of signature verification or audit truth.
        output={epoch.ADMISSION:a_body,epoch.REPRODUCTION:r_body}
        for name in output:require(not os.path.lexists(root.path/name),'one-use metadata already exists')
        old_side,_=root.read(SIDECAR);require(digest(old_side)==EMPTY_SHA,'new sidecar already active')
        for name,body in output.items():tick(root);write(root,name,body,set(output))
        write(root,SIDECAR,sidecar,{SIDECAR},replace_empty=True)
        values=epoch.load_bindings(root.path,epoch.ADMISSION,digest(a_body),str(root.path/epoch.history.NIX_FORWARDER),
            reproduction_path=epoch.REPRODUCTION,reproduction_sha256=digest(r_body),compiler_import_context=context)
        try:require(len(values)==75,'real75 corpus validation incomplete')
        finally:epoch.finish_batch(values)
        tick(root);return dict(admission=pin(epoch.ADMISSION,a_body),reproduction=pin(epoch.REPRODUCTION,r_body),bindings=75,compilerExecuted=False,qualified=False)
    finally:
        if old is not None:epoch.history.finish_batch(old)
        root.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('build');p.add_argument('--recipe',required=True);p.add_argument('--output',required=True)
    for x in ('qualification','qualification-sha256','signature','signature-sha256','key','gpg-home'):p.add_argument('--'+x,required=True)
    p=sub.add_parser('unpack')
    for x in ('root','archive','archive-sha256','channel','recipe','key','gpg-home'):p.add_argument('--'+x,required=True)
    for mode in ('hydrate-preview','hydrate'):
        p=sub.add_parser(mode)
        for x in ('root','context','source-sha','template','recipe','qualification','qualification-sha256','signature','signature-sha256','sidecar','channel','key','gpg-home'):p.add_argument('--'+x,required=True)
        if mode=='hydrate':
            p.add_argument('--authorization',required=True);p.add_argument('--authorization-sha256',required=True)
    args=parser.parse_args();value=build(args) if args.mode=='build' else unpack(args) if args.mode=='unpack' else hydrate(args)
    print(json.dumps(value));return 0
if __name__=='__main__':raise SystemExit(main())
