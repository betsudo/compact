# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Deterministic unarmed Source430 pack and bounded streaming static installer.

Root supplies independently authenticated archive/index digests. Nothing here
issues policy, hydrates per-run metadata or changes the tracked0644 sidecar.
JSON stdout is provisional until zero exit; final I/O precedes the last clock.
"""
import argparse
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time

import assemble_source430_byte_inputs as assembly

gate=assembly.gate
payload=assembly.payload
evidence=assembly.evidence
need=assembly.need
PREFIX=assembly.PREFIX
INDEX='source430-static-index.json'
ARCHIVE='source430-static.tar.gz'
CONTROLS={'controls/assembly-index.json','controls/source430-admission-template.UNARMED.json',
          'controls/reproduction-template.UNARMED.json'}
MAX_ARCHIVE=96*1024**2
MAX_INDEX=64*1024
MAX_BODY=assembly.MAX_OUTPUT


def index_rows(raw):
    need(len(raw)<=MAX_INDEX,'bounded portable static index required')
    def unique(pairs):
        value={}
        for key,item in pairs:need(key not in value,'duplicate static index key');value[key]=item
        return value
    value=json.loads(raw,object_pairs_hook=unique)
    need(type(value)is dict and set(value)=={'staticFiles','controlFiles'},'exact static index roles required')
    static=value['staticFiles'];controls=value['controlFiles']
    need(type(static)is list and len(static)==109 and type(controls)is list and len(controls)==3,'exact109static+3controls required')
    rows={}
    for p in static+controls:
        need(type(p)is dict and set(p)=={'path','bytes','sha256'}and type(p['path'])is str,'whole static pin required')
        name=evidence.relative(p['path'])
        need(name.isascii()and all(32<=ord(c)<127 for c in name)and name not in rows and type(p['bytes'])is int and 0<=p['bytes']<=assembly.v2.V2_BULK_FILE_BYTES
            and type(p['sha256'])is str and re.fullmatch('[a-f0-9]{64}',p['sha256']),'unique finite static pin required')
        rows[name]=p
    need({p['path']for p in controls}==CONTROLS,'exact three noninstalled controls required')
    need(sum(p['bytes']for p in rows.values())<=MAX_BODY,'finite expanded static body bound')
    need({p['path']for p in static if not p['path'].startswith(PREFIX)}=={gate.SIDECAR}
        and sum(p['path'].startswith(PREFIX)for p in static)==108,'exact108PREFIX+tracked sidecar required')
    need(not any(p in assembly.PER_INVOCATION or p.startswith(PREFIX+'authority/')for p in rows),'per-invocation file in static pack')
    need(all(p['bytes']<=4*1024**2 for p in controls),'bounded unarmed controls required')
    return value,rows


def controls_contract(bodies,value,rows):
    control=json.loads(bodies['controls/assembly-index.json'])
    need(control['staticFiles']==value['staticFiles']and control['perInvocationFiles']==assembly.PER_INVOCATION
        and control['currentConsumerSourcesAndRoles']is None and control['qualificationPins']is None
        and control['historicalAdmissionAndNativeSourceV2']is None and control['rootIdentity']is None
        and control['qualified']is False and control['issued']is False,'unarmed static namespace control differs')
    template=json.loads(bodies['controls/source430-admission-template.UNARMED.json'])
    need(template['schema']==gate.SCHEMA and template['rootIdentity']is None and template['historyAdmission']is None
        and template['qualification']==dict.fromkeys(gate.ACTIVATION),'unarmed admission template required')
    pins=[template[k]for k in ('captureIndex','captureAudit','comparisonAudit','source69','formatterAudit','formatterRows','sidecar')]
    pins+=list(template['overrides'].values())
    need(all(p==rows.get(p['path'])for p in pins)and set(template['overrides'])==set(gate.OVERRIDES),'template/static body roster differs')
    need(template['sidecar']==rows[gate.SIDECAR],'tracked sidecar pin differs')
    need(json.loads(bodies['controls/reproduction-template.UNARMED.json'])==assembly.reproduction_template(),'unarmed reproduction control required')


def tick(start,path):
    assembly.require_reserve(shutil.disk_usage(path).free)
    need(time.monotonic()-start<180,'static transport180s deadline')


def stream_file(path,p,consumer):
    path,fd=evidence.physical_open(path)
    with os.fdopen(fd,'rb')as f:
        before=payload.stamp(os.fstat(f.fileno()))
        need(stat.S_ISREG(before[4])and before[5]==1 and before[6]==p['bytes'],'ordinary single-link static source required')
        need(hashlib.file_digest(f,'sha256').hexdigest()==p['sha256'],'static source whole digest differs')
        f.seek(0);consumer(f)
        need(payload.stamp(os.fstat(f.fileno()))==payload.stamp(path.lstat())==before,'static source rebound during interpretation')


class BoundedOutput:
    def __init__(self,target,start,floor):self.target=target;self.start=start;self.floor=floor;self.count=0
    def write(self,raw):
        self.count+=len(raw);need(self.count<=MAX_ARCHIVE,'compressed static archive96MiB bound')
        n=self.target.write(raw);need(n==len(raw),'short static archive write');tick(self.start,self.floor);return n
    def flush(self):return self.target.flush()


def archive_stream(source,value,raw_index,target,start,*,floor=None):
    """Stream the same canonical USTAR/gzip bytes; no raw staging tree."""
    _,rows=index_rows(raw_index);need(json.loads(raw_index)==value,'portable index view differs')
    floor=source if floor is None else floor
    controls={}
    for name in CONTROLS:
        ref=bounded_ref(source/name,4*1024**2)
        need((ref['bytes'],ref['sha256'])==(rows[name]['bytes'],rows[name]['sha256']),'unarmed source control differs')
        controls[name]=evidence.read_pin(ref)
    controls_contract(controls,value,rows)
    with gzip.GzipFile(filename='',mode='wb',fileobj=BoundedOutput(target,start,floor),mtime=0,compresslevel=9)as gz:
        with tarfile.open(fileobj=gz,mode='w|',format=tarfile.USTAR_FORMAT)as t:
            def add(name,size,body):
                m=tarfile.TarInfo(name);m.size=size;m.mode=0o444;m.uid=m.gid=m.mtime=0;t.addfile(m,body)
            add(INDEX,len(raw_index),io.BytesIO(raw_index))
            for name,p in sorted(rows.items()):
                stream_file(source/name,p,lambda f,name=name,p=p:add(name,p['bytes'],f));tick(start,floor)


def git(root,*args):
    r=subprocess.run(['git','--no-optional-locks','-C',str(root),*args],capture_output=True,timeout=30)
    need(r.returncode==0,'native Root Git check failed');return r.stdout


def tracked_sidecar(root,p):
    need(git(root.path,'rev-parse','--show-toplevel').decode().strip()==str(root.path),'native Root must be the actual Git root')
    need(not git(root.path,'ls-files','-z','--',PREFIX),'static PREFIX may not overwrite tracked source')
    entry=git(root.path,'ls-tree','HEAD','--',gate.SIDECAR)
    need(entry.startswith(b'100644 blob '),'committed100644 Source430 sidecar required')
    body,state=root.read(gate.SIDECAR)
    need(state[4]&0o777==0o644 and len(body)==p['bytes']and evidence.digest(body)==p['sha256']
        and git(root.path,'show','HEAD:'+gate.SIDECAR)==body
        and not git(root.path,'diff','--name-only','HEAD','--',gate.SIDECAR),'existing tracked0644 sidecar differs')
    return state


def exact(reader,n):
    raw=bytearray()
    while len(raw)<n:
        part=reader.read(min(1024**2,n-len(raw)));need(part,'truncated static archive');raw.extend(part)
    return bytes(raw)


def header(reader,name,size):
    raw=exact(reader,512);m=tarfile.TarInfo.frombuf(raw,'utf-8','strict')
    need(m.name==name and m.type==tarfile.REGTYPE and m.mode==0o444 and m.uid==m.gid==m.mtime==0
        and not m.uname and not m.gname and not m.pax_headers and m.size==size
        and m.tobuf(format=tarfile.USTAR_FORMAT)==raw,'exact canonical ordinary static member required')


def member(reader,p,start,floor,destination=None,collect=False):
    hs=hashlib.sha256();left=p['bytes'];parts=[]
    while left:
        raw=exact(reader,min(1024**2,left));left-=len(raw);hs.update(raw)
        if collect:parts.append(raw)
        if destination is not None:
            pending=memoryview(raw)
            while pending:
                n=os.write(destination,pending);need(n>0,'short native static write');pending=pending[n:]
        tick(start,floor)
    need(hs.hexdigest()==p['sha256'],'static member whole body differs')
    pad=(-p['bytes'])%512
    if pad:need(exact(reader,pad)==b'\0'*pad,'noncanonical static member padding')
    return b''.join(parts)if collect else None


def install_member(root,p,reader,start):
    need(p['path'].startswith(PREFIX)and p['path']not in assembly.PER_INVOCATION,'install only declared static PREFIX file')
    parent,leaf,chain,opened=root.parent(p['path'],create=True);fd=None
    try:
        root.check_parent(chain);fd=os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        member(reader,p,start,root.path,fd);os.fchmod(fd,0o444);os.fsync(fd);s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode)and s.st_nlink==1 and s.st_uid==os.getuid()
            and payload.stamp(s)==payload.stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False)),'native static destination rebound')
        root.files[p['path']]=payload.stamp(s);root.check_parent(chain)
    finally:
        if fd is not None:os.close(fd)
        for held in reversed(opened):os.close(held)


def install_stream(root,source,raw_index,start,*,controls_output=None):
    value,rows=index_rows(raw_index);sidecar_state=tracked_sidecar(root,rows[gate.SIDECAR])
    need(not os.path.lexists(root.path/PREFIX.rstrip('/')),'native static PREFIX already exists')
    need(exact(source,10)==b'\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff','canonical static gzip header required');source.seek(0)
    controls={};installed=[];consumed=512+len(raw_index)+(-len(raw_index))%512
    with gzip.GzipFile(fileobj=source,mode='rb')as gz:
        header(gz,INDEX,len(raw_index));need(exact(gz,len(raw_index))==raw_index,'embedded static index differs')
        pad=(-len(raw_index))%512
        if pad:need(exact(gz,pad)==b'\0'*pad,'noncanonical index padding')
        for name,p in sorted(rows.items()):
            header(gz,name,p['bytes']);consumed+=512+p['bytes']+(-p['bytes'])%512
            if name in CONTROLS:controls[name]=member(gz,p,start,root.path,collect=True)
            elif name==gate.SIDECAR:member(gz,p,start,root.path) # Check only: never write, chmod or replace.
            else:
                need(set(controls)==CONTROLS,'unarmed controls must precede static installation')
                controls_contract(controls,value,rows);install_member(root,p,gz,start);installed.append(p)
        tail=1024+(-(consumed+1024))%tarfile.RECORDSIZE
        need(exact(gz,tail)==b'\0'*tail and not gz.read(1),'extra/trailing static archive member or padding')
    need(len(installed)==108 and root.namespace(PREFIX)[0]=={p['path']for p in installed},'exact installed108 static namespace required')
    for p in installed:
        need(gate.history.file_state(root.path,p)==list(root.files[p['path']]),'installed static identity changed')
        gate.bulk_pin(root.path,p,limit=assembly.v2.V2_BULK_FILE_BYTES)
    need(root.read(gate.SIDECAR,sidecar_state)[1]==sidecar_state,'tracked sidecar state changed')
    if controls_output is not None:
        need(type(controls_output) is dict and not controls_output,'fresh control output required')
        controls_output.update(controls)
    return dict(status='INSTALLED_UNARMED_SOURCE430_STATIC108_SIDECAR_CHECK_ONLY',installed=108,sidecarWritten=False,
        controlsInstalled=False,perInvocationFilesInstalled=False,qualified=False,issued=False)


@contextmanager
def pack_output(root,name):
    need(name in (INDEX,ARCHIVE),'two exact pack output names required')
    parent,leaf,chain,opened=root.parent(name);fd=None
    try:
        root.check_parent(chain);fd=os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        with os.fdopen(fd,'wb')as f:
            fd=None;yield f;f.flush();os.fchmod(f.fileno(),0o444);os.fsync(f.fileno());before=os.fstat(f.fileno())
            need(payload.stamp(before)==payload.stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False))
                and before.st_nlink==1 and before.st_uid==os.getuid(),'pack output rebound')
            root.files[name]=payload.stamp(before);root.check_parent(chain)
    finally:
        if fd is not None:os.close(fd)
        for held in reversed(opened):os.close(held)


def bounded_ref(path,limit):
    need(Path(path).lstat().st_size<=limit,'static physical input size bound')
    return evidence.file_ref(path)


def pack(args):
    start=time.monotonic();source=args.source.absolute();out=args.output.absolute()
    need(not out.exists()and out.parent.resolve(strict=True)==out.parent and source.resolve(strict=True)==source,'fresh physical pack output/source required')
    need(out!=evidence.ROOT and evidence.ROOT not in out.parents and out!=source and source not in out.parents,'pack output outside source checkout/assembly required')
    assembly.require_reserve(shutil.disk_usage(out.parent).free,startup=True)
    static=json.loads(evidence.read_pin(bounded_ref(source/'controls/assembly-index.json',4*1024**2)))['staticFiles']
    controls=[dict(bounded_ref(source/p,4*1024**2),path=p)for p in sorted(CONTROLS)]
    value=dict(staticFiles=static,controlFiles=controls);raw=assembly.data(value);index_rows(raw)
    tree=[]
    for current,dirs,names in os.walk(source,followlinks=False):
        for name in dirs+names:
            p=Path(current)/name;need(not stat.S_ISLNK(p.lstat().st_mode),'assembly source alias');tree.append(p)
            need(len(tree)<=1024,'finite static source namespace');tick(start,out.parent)
    need({str(p.relative_to(source))for p in tree if p.is_file()}=={p['path']for p in static+controls},'extra/missing assembly source files')
    out.mkdir();root=payload.Root(out)
    try:
        for name in (INDEX,ARCHIVE):need(not(root.path/name).exists(),'pack output already exists')
        with pack_output(root,INDEX)as f:need(f.write(raw)==len(raw),'short static index write')
        with pack_output(root,ARCHIVE)as f:archive_stream(source,value,raw,f,start,floor=out)
        result=dict(status='PACKED_UNARMED_SOURCE430_STATIC112',archive=evidence.file_ref(out/ARCHIVE),index=evidence.file_ref(out/INDEX),
            staticFiles=109,controlFiles=3,qualified=False,issued=False)
    except BaseException:root.close();raise
    return assembly.finish_assembly(root,result,start,sum(p['bytes']for p in static+controls),sys.stdout)


def install(args):
    start=time.monotonic()
    need(all(type(h)is str and re.fullmatch('[a-f0-9]{64}',h)for h in (args.archive_sha256,args.index_sha256)),'two independent external static digests required')
    archive=bounded_ref(args.archive,MAX_ARCHIVE);need(archive['sha256']==args.archive_sha256 and archive['bytes']<=MAX_ARCHIVE,'authenticated finite static archive differs')
    index=bounded_ref(args.index,MAX_INDEX);need(index['sha256']==args.index_sha256 and index['bytes']<=MAX_INDEX,'authenticated finite static index differs')
    raw=evidence.read_pin(index);_,rows=index_rows(raw);root=payload.Root(args.root.absolute())
    try:
        assembly.require_reserve(shutil.disk_usage(root.path).free,startup=True)
        values=[];stream_file(args.archive,archive,lambda f:values.append(install_stream(root,f,raw,start)))
        need(evidence.file_ref(args.index)==index,'static index changed during install');result=values[0]
    except BaseException:root.close();raise
    return assembly.finish_assembly(root,result,start,sum(p['bytes']for p in rows.values()),sys.stdout)


def main():
    ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('pack');p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p=sub.add_parser('install')
    for name in ('root','archive','index'):p.add_argument('--'+name,type=Path,required=True)
    for name in ('archive-sha256','index-sha256'):p.add_argument('--'+name,required=True)
    args=ap.parse_args();pack(args)if args.mode=='pack'else install(args)


if __name__=='__main__':main()
