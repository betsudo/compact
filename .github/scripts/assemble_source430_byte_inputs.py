# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Assemble fixed Source430 byte inputs outside a checkout; never hydrate or issue.

Historical f70/8a75 transport, native context and Root signing remain external.
Only reviewed retained bodies are copied. The populated admission template and
exact namespace inventory live outside that namespace; every per-run role stays
unset until an independently authenticated invocation supplies it. JSON stdout
is provisional until a zero process exit; late final I/O still refuses nonzero
and preserves any already-written result bytes.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import time

import build_source430_byte_evidence as evidence
import current_emission_payload as payload
import current_emission_source430_gate as gate
import source430_v2_evidence as v2

need=evidence.need
PREFIX=gate.PREFIX
WRAPPER_SHA='b09de2f8830502a3aedd1efc4cec9f805e4777463cd95b938ac3bc0dfbfe4ff4'
HISTORY_SHA='c4b5dd7c8d3326e4dbaa734eae22a766abc0885d2c0b6d2d144b797a227ec740'
RETAINED={
 'captureIndex':('ledger9-59c-source430-additive-reader-source-proposal-20261213-v3/capture-index.json',gate.CAPTURE_INDEX),
 'captureAudit':('ledger9-59c-current75-abc150-scoped-independent-data-join-20261213-v1/review.json',gate.CAPTURE_AUDIT),
 'comparisonAudit':('ledger9-59c-current75-offline-comparison-independent-data-review-20261213-v1/review.json',gate.COMPARISON_AUDIT),
 'formatterAudit':('ledger9-59c-fresh430-format75-scoped-independent-data-join-20261213-v1/review.json',gate.FORMAT_AUDIT),
 'formatterRows':('ledger9-59c-fresh430-format75-scoped-independent-data-join-20261213-v1/formatted75-origin-map.json',gate.FORMAT_ROWS),
}
PER_INVOCATION=[gate.ADMISSION,gate.REPRODUCTION,*[PREFIX+'authority/'+p for p in
 ('root-policy.json','issuance.json','issuance.json.asc','current-source.json','qualification-map.json')]]
MAX_OUTPUT=v2.V2_BULK_BYTES+32*1024**2
FREE_FLOOR=30*1024**3


def pin(name,raw):return dict(path=name,bytes=len(raw),sha256=evidence.digest(raw))
def data(value):return evidence.canonical(value)

def reproduction_template():
    return dict(schema=gate.REPRO_SCHEMA,admissionSHA256=None,historyReproduction=None,context=None)


def require_reserve(free,*,startup=False):
    bound=FREE_FLOOR+(MAX_OUTPUT if startup else 0)
    need(type(free)is int and free>=bound,'assembly startup30GiB plus finite output reserve required'if startup else 'assembly live30GiB floor required')


def finish_assembly(root,result,start,total,output):
    # Nothing which can block, inspect resources or serialize success follows
    # the final deadline sample. A late I/O path must still exit nonzero.
    try:
        need(total<=MAX_OUTPUT,'finite final assembly byte bound')
        require_reserve(shutil.disk_usage(root.path).free)
        raw=json.dumps(result,sort_keys=True)+'\n'
    except BaseException:
        root.close();raise
    root.close()
    output.write(raw);output.flush()
    need(time.monotonic()-start<180,'strict final assembly180s deadline')
    return result


def emit(root,target,source):
    """Existing held payload parent law, with an uncached bounded stream."""
    name=evidence.relative(target['path'])
    need(name.startswith(PREFIX)or name==gate.SIDECAR,'static Source430 destination required')
    need(type(target['bytes'])is int and 0<=target['bytes']<=v2.V2_BULK_FILE_BYTES,'finite static file bound')
    parent,leaf,chain,opened=root.parent(name,create=True);fd=None
    try:
        root.check_parent(chain);fd=os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        hs=hashlib.sha256();count=0
        while chunk:=source.read(min(1024**2,target['bytes']-count+1)):
            count+=len(chunk);need(count<=target['bytes'],'static input grew beyond pin');hs.update(chunk)
            pending=memoryview(chunk)
            while pending:
                n=os.write(fd,pending);need(n>0,'short static stream write');pending=pending[n:]
        need((count,hs.hexdigest())==(target['bytes'],target['sha256']),'static stream whole body differs')
        os.fchmod(fd,0o444);os.fsync(fd);before=os.fstat(fd);named=os.stat(leaf,dir_fd=parent,follow_symlinks=False)
        need(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and before.st_uid==os.getuid()
            and payload.stamp(before)==payload.stamp(named),'static destination rebound')
        root.files[name]=payload.stamp(before);root.check_parent(chain)
    finally:
        if fd is not None:os.close(fd)
        for held in reversed(opened):os.close(held)
    gate.bulk_pin(root.path,target,limit=v2.V2_BULK_FILE_BYTES)
    return target


def selectors(historical,formats,raw,fresh_rust):
    old=gate.history.indexed(historical['entries'],'ordinal');fmt=gate.history.indexed(formats,'ordinal')
    need(set(old)==set(fmt)==set(range(75)),'complete75 historical/formatter selectors required')
    result=[]
    for ordinal in range(75):
        row=old[ordinal];f=fmt[ordinal];rust=fresh_rust if ordinal==42 else row['rust']
        need(f['ordinal']==ordinal and (f['bytes'],f['sha256'])==(rust['bytes'],rust['sha256'])
            and f['rawRust']=={k:raw['outputs/fixture-%02d/contract/lib.rs'%ordinal][k]for k in ('bytes','sha256')},
            'exact whole raw/formatted75 join differs')
        result.append({k:row[k]for k in ('ordinal','original','currentSHA256','programs')}|dict(rust=rust))
    need(sum(len(row['programs'])for row in result)==67,'complete67 inherited Program selectors required')
    return dict(schema=gate.SIDECAR_SCHEMA,entries=result)


def assemble(args):
    start=time.monotonic();out=args.output.absolute();watched={};created={};total=0
    need(not out.exists()and out.parent.resolve(strict=True)==out.parent,'fresh physical assembly destination required')
    require_reserve(shutil.disk_usage(out.parent).free,startup=True)
    need(out!=evidence.ROOT and evidence.ROOT not in out.parents and out!=args.bundle.absolute()
        and args.bundle.absolute()not in out.parents,'assembly must be outside checkout and retained bundle')
    def watch(path,expected=None):
        p=evidence.file_ref(path)
        if expected is not None:need(p['sha256']==expected,'fixed retained input differs')
        before=payload.stamp(Path(p['path']).lstat());prior=watched.setdefault(p['path'],(p,before))
        need(prior==(p,before),'retained input rebound');return p
    def read(path,expected=None):
        p=watch(path,expected);return evidence.read_pin(p)
    def stream(p,reader):
        path,fd=evidence.physical_open(p['path'])
        with os.fdopen(fd,'rb')as f:
            before=payload.stamp(os.fstat(f.fileno()))
            need(before==watched[p['path']][1]and before[6]==p['bytes'],'retained stream identity differs')
            need(hashlib.file_digest(f,'sha256').hexdigest()==p['sha256'],'retained stream digest differs')
            f.seek(0);reader(f)
            need(payload.stamp(os.fstat(f.fileno()))==payload.stamp(path.lstat())==before,'retained stream rebound')
    def tick():
        need(total<=MAX_OUTPUT,'finite assembly byte bound')
        require_reserve(shutil.disk_usage(out).free)
        need(time.monotonic()-start<180,'assembly180s deadline')
    wrapper_raw=read(args.bundle/(PREFIX+'evidence/runtime-wrapper.UNARMED.json'),WRAPPER_SHA)
    wrapper=json.loads(wrapper_raw);custody=v2.wrapper_contract(wrapper)
    for p in custody:
        physical=watch(args.bundle/p['path'],p['sha256']);need(physical['bytes']==p['bytes'],'retained role size differs')
    obj=lambda p:json.loads(read(args.bundle/p['path'],p['sha256']))
    v2.runtime_contract(wrapper,obj,lambda p,f:stream(watched[str((args.bundle/p['path']).absolute())][0],f))
    archived=watch(args.archived239,v2.ARCHIVE239_SHA);need(archived['bytes']==v2.ARCHIVE239_BYTES,'genuine archived239 size differs')
    archived_target=dict(archived,path=PREFIX+'evidence/archived239.zip');v2.bulk_roles(wrapper,archived_target)
    metadata={key:read(args.retained/path,sha)for key,(path,sha)in RETAINED.items()}
    index=json.loads(metadata['captureIndex']);gate.capture_index(index)
    capture=json.loads(metadata['captureAudit']);formatted=json.loads(metadata['formatterAudit'])
    need(capture['findings']==[]and capture['verdict']=='ACCEPT_LOCAL_ABC150_CAPTURE_OBSERVATIONS_AND_CUSTODY_ONLY'
        and json.loads(metadata['comparisonAudit'])['findings']==[],'actual capture/comparison Data required')
    formats=json.loads(metadata['formatterRows']);fmt=gate.history.indexed(formats,'ordinal')
    history_pin=watch(args.historical_payload,HISTORY_SHA);historical={};old_raw={}
    def old_inputs(f):
        with tarfile.open(fileobj=f,mode='r:gz')as t:
            first=t.next();need(first.name=='payload-index.json'and first.isfile(),'historical payload index first')
            rows=payload.index_rows(t.extractfile(first).read());members=payload.members(t,rows)
            historical.update(json.loads(t.extractfile(members[payload.SIDECAR]).read()))
            for name,p in rows.items():
                if name.startswith(gate.history.RAW_ROOT+'/'):
                    old_raw[name.removeprefix(gate.history.RAW_ROOT+'/')]={k:p[k]for k in ('path','bytes','sha256')}
    stream(history_pin,old_inputs)
    overrides={p:dict(path=PREFIX+'raw/'+p,bytes=v['bytes'],sha256=v['sha256'])for p,v in gate.OVERRIDES.items()}
    raw=gate.merge_raw(old_raw,overrides,index['freshFiles'])
    recipe=json.loads(read(evidence.ROOT/'.github/scheme-ci/current.json'))
    compiler=sorted([{k:p[k]for k in ('path','bytes','sha256')}for p in recipe['source69']],key=lambda p:p['path'])
    need(len(compiler)==69 and evidence.digest(gate.canonical(sorted(compiler,key=lambda p:p['path'])))==gate.SOURCE69,'physical compiler69 Source430 required')
    for p in compiler:
        actual=watch(evidence.ROOT/p['path'],p['sha256']);need(actual['bytes']==p['bytes'],'compiler69 body size differs')
    source=data(dict(commit=gate.SOURCE_HEAD,rows=compiler))
    formatted42={k:fmt[42][k]for k in ('bytes','sha256')}|dict(path=PREFIX+'golden/fixture-42/lib.rs')
    sidecar=selectors(historical,formats,raw,formatted42)
    for family,ordinal in [('owned_calls',40),('owned_values',42)]:
        need(wrapper['compiledRust'][family]==sidecar['entries'][ordinal]['rust']['sha256']
            and wrapper['ir'][family]==raw['outputs/fixture-%02d/contract/compact-rust-ir.json'%ordinal]['sha256'],'retained compiled Original7 Rust/IR joins differ')
    # All authenticated inputs precede output creation. Partial later failures remain evidence.
    out.mkdir();root=payload.Root(out)
    try:
        def save(target,reader):
            nonlocal total
            need(target['path']not in created and total+target['bytes']<=MAX_OUTPUT,'duplicate/excess static output')
            emit(root,target,reader);created[target['path']]=target;total+=target['bytes'];tick();return target
        def body(name,raw):return save(pin(name,raw),io.BytesIO(raw))
        for p in custody:
            physical=watched[str((args.bundle/p['path']).absolute())][0]
            stream(physical,lambda f,p=p:save(p,f))
        runtime=body(PREFIX+'evidence/runtime-wrapper.UNARMED.json',wrapper_raw)
        stream(archived,lambda f:save(archived_target,f))
        fields={key:body(PREFIX+'observations/'+key+'.json',raw)for key,raw in metadata.items()}
        fields['source69']=body(PREFIX+'observations/source69.json',source)
        phase=next(p for p in capture['phases']if p['phase']=='B');outer=phase['wholeResults']
        outer_pin=watch(outer['path'],outer['sha256']);need(outer_pin['bytes']==outer['bytes'],'actual phaseB archive size differs')
        def raw_four(f):
            with tarfile.open(fileobj=f)as t:
                members=evidence.tar_members(t);member=members['generated-outputs.tar.gz']
                with t.extractfile(member)as nested:
                    need(member.size==phase['generatedOutputsArchive']['bytes']and hashlib.file_digest(nested,'sha256').hexdigest()==phase['generatedOutputsArchive']['sha256'],'actual phaseB nested archive differs')
                    nested.seek(0)
                    with tarfile.open(fileobj=nested,mode='r:gz')as generated:
                        names=evidence.tar_members(generated)
                        for path,p in overrides.items():
                            name=path.replace('fixture-42','sdk-42');m=names[name]
                            need(m.isfile()and m.size==p['bytes'],'exact raw4 member size differs')
                            with generated.extractfile(m)as source:save(p,source)
        stream(outer_pin,raw_four)
        archive=formatted['formattedArchive'];fp=watch(archive['path'],archive['sha256'])
        need(fp['bytes']==archive['bytes'],'actual formatted75 custody archive size differs')
        def rust42(f):
            with tarfile.open(fileobj=f)as t:
                names=evidence.tar_members(t);m=names['formatted/fixture-42.rs']
                need(m.isfile()and m.size==formatted42['bytes'],'formatted42 member differs')
                with t.extractfile(m)as source:save(formatted42,source)
        stream(fp,rust42)
        fields['sidecar']=body(gate.SIDECAR,data(sidecar));fields['overrides']=overrides
        template=dict(schema=gate.SCHEMA,rootIdentity=None,historyAdmission=None,**fields,qualification=dict.fromkeys(gate.ACTIVATION))
        need(set(template)=={'schema','rootIdentity','historyAdmission','captureIndex','captureAudit','comparisonAudit','source69','overrides','formatterAudit','formatterRows','sidecar','qualification'},'exact Source430 template fields required')
        namespace={p for p in created if p.startswith(PREFIX)}
        need(root.namespace(PREFIX)[0]==namespace and not namespace.intersection(PER_INVOCATION),'static namespace/per-run collision')
        for p in created.values():
            need(gate.history.file_state(out,p)==list(root.files[p['path']]),'static output identity changed')
            gate.bulk_pin(out,p,limit=v2.V2_BULK_FILE_BYTES)
        for p,state in watched.values():
            evidence.read_pin(p,False);need(payload.stamp(Path(p['path']).lstat())==state,'retained input final identity changed')
        controls=out/'controls';controls.mkdir()
        (controls/'source430-admission-template.UNARMED.json').write_bytes(data(template))
        (controls/'reproduction-template.UNARMED.json').write_bytes(data(reproduction_template()))
        index=dict(staticFiles=sorted(created.values(),key=lambda p:p['path']),runtimeWrapper=runtime,archivedCapture=archived_target,
            perInvocationFiles=PER_INVOCATION,currentConsumerSourcesAndRoles=None,qualificationPins=None,
            historicalAdmissionAndNativeSourceV2=None,rootIdentity=None,qualified=False,issued=False,
            namespaceLaw='Final Source430 namespace = static prefix files + exactly the seven declared per-invocation files; every such file must be held/rehashed by the reader. No ignore/exclude rule.')
        (controls/'assembly-index.json').write_bytes(data(index));tick()
        result=dict(status='GENUINE_STATIC_SOURCE430_NAMESPACE_AND_TEMPLATE_UNARMED',staticFiles=len(created),prefixFiles=len(namespace),
            bytes=total,perInvocationFiles=PER_INVOCATION,qualified=False,issued=False,source69Issued=False)
    except BaseException:
        root.close();raise
    return finish_assembly(root,result,start,total,sys.stdout)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('retained','bundle','archived239','historical-payload','output'):ap.add_argument('--'+name,type=Path,required=True)
    args=ap.parse_args();assemble(args)


if __name__=='__main__':main()
