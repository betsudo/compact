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

"""One fixed archived-capture consumer route: current-run formatting and original7.

Never imports archived producer material as current-run material. No Compact
compiler, Source-v2 issuer, reader activation, proof, or corpus rewrite executes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import time
from urllib.parse import urlsplit,urlunsplit

ROOT=Path(__file__).resolve().parents[2]
MODULES=ROOT/'.github/local-ci/original7'
sys.path.insert(0,str(MODULES))
import common

REPOSITORY='betsudo/compact'
PRODUCER='611e3b68e615210e40a28baf75c5b1b23a6eda2d'
RUN='49183513763'
ARTIFACT='16705412599'
ZIP_BYTES=69945406
ZIP_SHA='edfd32ea95d8bd93b7b72321e6d2b6b28a85fa14ad1aa72f10325d0f3e1257fd'
DATA_SHA='de51d5a874ce1f261261ab40ca9978dbbc17c278cf6105037dcada7a8bf48edb'
FORMAT_SHA='b1567e1224c9d9270b51120267752728060081a944b435383a47716867f62111'
AMD64='docker.io/library/rust@sha256:458b145eb2406e832adc9c9536d487c5d264401a4ce63adbeced3fe91292616c'
TOOLCHAIN='/usr/local/rustup/toolchains/1.99.0-x86_64-unknown-linux-gnu'
FMT_SHA='a3ab6c445b26eda8d7bcfd5cc3f4b068dd7136af96822fd21378fc6fe8c2f2a3'
GLOBAL=3000
need=common.need


def context(env):
    need(env.get('GITHUB_EVENT_NAME')=='workflow_dispatch' and env.get('GITHUB_REPOSITORY')==REPOSITORY,'fixed manual repository only')
    need(re.fullmatch('[a-f0-9]{40}',env.get('GITHUB_SHA','')) and env.get('EXPECTED_SHA')==env['GITHUB_SHA'],'exact current consumer SHA required')
    need(env.get('NATIVE_CAPTURED_CONSUMERS_ONLY')=='true' and env.get('NATIVE_CURRENT75_OBSERVATION_ONLY')=='true'
         and env.get('CURRENT75_INVENTORY_ONLY')=='false' and env.get('NATIVE_COMPILER_MATERIAL_ONLY')=='false','captured modifier requires observation-only, mutually exclusive with old modes')
    need(env.get('AUTHORIZATION_RESULT')=='success' and env.get('RUNNER_OS')=='Linux' and env.get('RUNNER_ARCH')=='X64','successful unchanged authorization and native Linux X64 runner required')
    for key in ('GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT'):need(re.fullmatch('[1-9][0-9]*',env.get(key,'')),'positive current run identity required')
    need(env['GITHUB_RUN_ID']!=RUN,'archived producer and current consumer run must differ')
    return dict(repository=REPOSITORY,head=env['GITHUB_SHA'],runID=env['GITHUB_RUN_ID'],attempt=int(env['GITHUB_RUN_ATTEMPT']),producerHead=PRODUCER,captureRunID=RUN,captureArtifactID=ARTIFACT)


def validate_service(value):
    need(type(value)is dict and value.get('id')==int(ARTIFACT) and value.get('expired')is False,'fixed unexpired captured receipt required')
    need(value.get('name')=='native-current75-observation-'+RUN+'-attempt-1-'+PRODUCER,'fixed captured receipt name')
    run=value.get('workflow_run',{})
    need(run.get('id')==int(RUN) and run.get('head_sha')==PRODUCER,'archived producer service identity')
    need(run.get('repository_id')==1249321094 and run.get('head_repository_id')==1249321094,'fixed service repository IDs')
    need(value.get('size_in_bytes')==ZIP_BYTES and value.get('digest')=='sha256:'+ZIP_SHA,'exact service ZIP size/digest')


def preparation_commands(source,context_dir,cache,output,image,owner):
    """Fixed complete argv constructor, shared with cheap no-Docker controls."""
    mount=lambda src,dst,ro:'type=bind,src='+str(src)+',dst='+dst+(',readonly'if ro else '')
    return dict(build=['docker','build','--platform','linux/amd64','--force-rm','--cpu-period','100000','--cpu-quota','200000','--memory','2g','--memory-swap','2g','--build-arg','RUST_BASE='+AMD64,'--label','org.compact.owner='+owner,'--iidfile',str(output/'image-id'),'--file',str(context_dir/'Dockerfile'),str(context_dir)],
        probe=['docker','create','--platform','linux/amd64','--name',owner+'-probe','--label','org.compact.owner='+owner,'--network','none','--cpus','1','--memory','256m','--pids-limit','128','--read-only','--mount',mount(MODULES/'probe_tools.py','/probe.py',True),image,'python3','-B','/probe.py',image],
        fetch=['docker','create','--platform','linux/amd64','--name',owner+'-fetch','--label','org.compact.owner='+owner,'--init','--network','bridge','--cpus','2','--memory','2g','--memory-swap','2g','--pids-limit','256','--read-only','--tmpfs','/tmp:rw,size=64m','--mount',mount(source,'/source',True),'--mount',mount(cache,'/cache',False),'--env','CARGO_HOME=/cache',image,'cargo','fetch','--locked','--manifest-path','/source/Cargo.toml'],
        cache_access=['docker','create','--platform','linux/amd64','--name',owner+'-cache-access','--label','org.compact.owner='+owner,'--init','--network','none','--cpus','2','--memory','2g','--memory-swap','2g','--pids-limit','256','--read-only','--mount',mount(MODULES/'public_cache_access.py','/public_cache_access.py',True),'--mount',mount(cache,'/cache',False),image,'python3','-B','/public_cache_access.py','/cache'],
        formatter=['docker','create','--platform','linux/amd64','--name',owner+'-format','--label','org.compact.owner='+owner,'--init','--network','none','--cpus','2','--memory','3g','--memory-swap','3g','--pids-limit','256','--read-only','--tmpfs','/tmp:rw,size=32m','--mount',mount(source,'/source',True),'--mount',mount(output/'material','/input',True),'--mount',mount(output/'format-root','/format-root',False),image,'python3','-B','/source/.github/scripts/check_captured_current75.py','--receipt-zip','/input/capture.zip','--native-data','/source/.github/local-ci/original7/references/native611-data.json','--rustfmt',TOOLCHAIN+'/bin/rustfmt','--rustfmt-sha256',FMT_SHA,'--output','/format-root/output','--require-linux-x64'])


def manifest(receipt,readiness,inventory,formatted):
    return dict(schema='local-original7-inputs/v1',mode='docker-amd64',capture=dict(data=common.ref(MODULES/'references/native611-data.json'),receiptZIP=common.ref(receipt)),formatted=dict(data=common.ref(MODULES/'references/formatted75-data.json'),rust={key:common.ref(formatted/('fixture-%02d.rs'%ordinal))for key,ordinal in [('owned_calls',40),('owned_values',42)]}),tools=dict(readiness=common.ref(readiness),inventory=common.ref(inventory)))


def qualification_command(input_manifest,head,cache,evidence):
    return [sys.executable,'-B',str(ROOT/'.github/scripts/local_original7_qualification.py'),'run','--manifest',str(input_manifest),'--manifest-sha256',common.sha(input_manifest),'--expect-source-head',head,'--cargo-cache-root',str(cache),'--evidence',str(evidence),'--backend','docker-amd64']


def stopped_owned(actual,cid,owner,image,purpose=None):
    need(actual['Id']==cid and actual['Image']==image and actual['Config']['Labels']['org.compact.owner']==owner,'exact administrative ownership required')
    if purpose is not None:need(actual['Config']['Labels'].get('org.compact.purpose')==purpose,'Original7 purpose identity differs')
    state=actual['State']
    need(state['Running']is False and state['Pid']==0 and state['OOMKilled']is False,'owned PID0/non-OOM stopped state required')


def close_preparation(label,cid,owner,image,capture):
    stop=capture(label+'-stop',['docker','stop','--time','3',cid],10)
    inspection=capture(label+'-stopped-inspect',['docker','inspect','--size',cid],10)
    need(inspection['exit']==0,'owned stopped inspection failed')
    actual=json.loads(Path(inspection['stdout']).read_bytes())[0];stopped_owned(actual,cid,owner,image)
    need(stop['exit']==0,'owned preparation stop failed')
    removal=capture(label+'-remove',['docker','rm',cid],10);need(removal['exit']==0,'owned preparation removal failed')
    absence=capture(label+'-absence',['docker','inspect',cid],10)
    need(absence['exit']==1 and any(x in Path(absence['stderr']).read_text().casefold()for x in ('no such object','no such container')),'fresh exact preparation CID absence')
    return dict(cid=cid,status='REMOVED',stoppedInspection=inspection,removal=removal,absence=absence)


def close_original7(evidence,receipts,ctx,image,capture,failed):
    """Stop and retain exact nested custody; never replay work or invent Data/removal."""
    plan_path=evidence/'control/plan.json';ownership=evidence/'ownership.json'
    if not plan_path.exists():
        need(not ownership.exists(),'Original7 ownership without a retained plan')
        return dict(status='DOCKER_NOT_REACHED',cid=None,removed=False)
    plan=json.loads(plan_path.read_bytes());manifest_path=receipts/'original7-inputs.json'
    need(plan['schema']=='portable-local-original7-run/v1' and plan['armed']is True and plan['source']['head']==ctx['head']
         and plan['image']==image and plan['tools']['architecture']=='amd64' and plan['source69Issued']is False,'nested current consumer/image context differs')
    expected='compact-original7-'+hashlib.sha256((str(evidence)+common.sha(manifest_path)+ctx['head']).encode()).hexdigest()[:16]
    need(plan['owner']==expected,'nested owner does not match this current evidence/manifest')
    bound_path=evidence/'results/bound-inputs.json'
    if not bound_path.exists():
        need(not ownership.exists(),'nested ownership before bound inputs')
        return dict(status='DOCKER_NOT_REACHED',cid=None,removed=False)
    bound=json.loads(bound_path.read_bytes())
    need(bound['planSHA256']==common.sha(plan_path) and bound['manifestSHA256']==common.sha(manifest_path)
         and bound['sourceHead']==ctx['head'] and bound['owner']==expected,'nested immutable plan/input binding differs')
    own=json.loads(ownership.read_bytes())if ownership.exists()else None
    if own is not None:
        need(own['owner']==expected and own['image']==image and re.fullmatch('[a-f0-9]{64}',own['cid']),'nested CID ownership record differs')
    inspection=capture('original7-recovery-inspect',['docker','inspect',own['cid']if own else expected],10)
    if inspection['exit']==1:
        need(own is None and any(x in Path(inspection['stderr']).read_text().casefold()for x in ('no such object','no such container')),'recorded nested CID unexpectedly absent')
        return dict(status='DOCKER_NOT_REACHED',cid=None,removed=False,recovery=inspection)
    need(inspection['exit']==0,'nested recovery inspection failed')
    actual=json.loads(Path(inspection['stdout']).read_bytes())[0];cid=actual['Id']
    need(re.fullmatch('[a-f0-9]{64}',cid)and(own is None or cid==own['cid'])and actual['Image']==image
         and actual['Config']['Labels']['org.compact.owner']==expected and actual['Config']['Labels'].get('org.compact.purpose')=='original-seven-consumers-only','recovered nested current ownership differs')
    # Record recovery before any stop so a later administrative failure retains CID identity.
    recovered=dict(cid=cid,owner=expected,image=image,sourceHead=ctx['head'],removed=False,independentDataCreated=False)
    (receipts/'original7-recovered-ownership.json').write_text(json.dumps(recovered,indent=2)+'\n')
    stop=capture('original7-recovery-stop',['docker','stop','--time','3',cid],10)
    inspection=capture('original7-recovery-stopped',['docker','inspect','--size',cid],10)
    need(inspection['exit']==0,'nested stopped inspection failed')
    actual=json.loads(Path(inspection['stdout']).read_bytes())[0];stopped_owned(actual,cid,expected,image,'original-seven-consumers-only')
    need(stop['exit']==0,'nested stop failed')
    recovered.update(status='STOPPED_KEPT_FOR_INDEPENDENT_DATA',stoppedInspection=inspection,oomKilled=False,pid=0)
    if failed:
        present=sum(p.stat().st_size for p in evidence.rglob('*')if p.is_file()and not p.is_symlink())
        remaining=max(0,512*2**20-present-2*2**20)
        need(remaining>0,'no original host-evidence room for failure custody')
        try:
            archive=capture('original7-failure-output-custody',['docker','cp',cid+':/scratch/outputs','-'],60,remaining,evidence/'failure-outputs.tar')
            recovered.update(failureOutputArchive=archive,outputArchiveComplete=archive['exit']==0)
        except BaseException as ex:recovered.update(outputArchiveComplete=False,failureCustodyError=repr(ex))
    (receipts/'original7-closure.json').write_text(json.dumps(recovered,indent=2)+'\n')
    return recovered


def accounted_size(root,*,private_cache=False,live=False):
    """Count lstat bytes without following links; only confined cache aliases are valid."""
    root=Path(root)
    need(root.resolve(strict=True)==root and stat.S_ISDIR(root.lstat().st_mode),'canonical accounting root required')
    total=0
    def scan_error(error):
        if live and isinstance(error,FileNotFoundError):return
        raise error
    for folder,directories,files in os.walk(root,followlinks=False,onerror=scan_error):
        for name in directories+files:
            path=Path(folder)/name
            try:
                info=path.lstat()
                if stat.S_ISLNK(info.st_mode):
                    need(private_cache,'output alias refused: '+str(path))
                    link=os.readlink(path)
                    lexical=Path(os.path.normpath(link if os.path.isabs(link)else str(path.parent/link)))
                    need(lexical.is_relative_to(root),'cache alias escapes private cache: '+str(path))
                    # Missing checkout targets are legitimate while fetch populates them.
                    # Resolve existing aliases too, so an indirect escape cannot hide inside cache.
                    need(path.resolve(strict=False).is_relative_to(root),'cache alias resolves outside private cache: '+str(path))
                    total+=info.st_size
                elif stat.S_ISREG(info.st_mode):total+=info.st_size
                else:need(stat.S_ISDIR(info.st_mode),'special accounting node refused: '+str(path))
            except FileNotFoundError:
                if not live:raise
    return total


def safe_diagnostic_text(value):
    text=str(value)
    for key in ('GH_TOKEN','GITHUB_TOKEN'):
        secret=os.environ.get(key)
        if secret:text=text.replace(secret,'[redacted]')
    text=re.sub(r'(?i)(authorization\s*[:=]\s*)[^\r\n]*',r'\1[redacted]',text)
    text=re.sub(r'(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)','[redacted]',text)
    def url(match):
        try:
            value=urlsplit(match.group(0));return urlunsplit((value.scheme,value.netloc.rsplit('@',1)[-1],value.path,'',''))+('[query redacted]'if value.query else '')
        except ValueError:return '[redacted URL]'
    return re.sub(r'https?://[^\s<>"\']+',url,text)


def diagnostic_value(value):
    if isinstance(value,str):return safe_diagnostic_text(value)
    if isinstance(value,list):return [diagnostic_value(x)for x in value]
    if isinstance(value,dict):return {k:('[redacted]'if k.casefold()in ('authorization','gh_token','github_token','access_token','password')else diagnostic_value(v))for k,v in value.items()}
    return value


def diagnostic_tail(path,limit=2048):
    need(stat.S_ISREG(path.lstat().st_mode)and not path.is_symlink(),'ordinary diagnostic stdio required')
    with path.open('rb')as stream:
        stream.seek(0,2);size=stream.tell();stream.seek(max(0,size-limit));raw=stream.read(limit)
    return safe_diagnostic_text(raw.decode('utf-8',errors='replace'))


def failed_phase(steps):
    def failed(step):
        # New rows declare their allowed administrative exits. Historical absence
        # rows remain benign; neither can hide a nonzero workload exit.
        if 'failed'in step:return step['failed']is True or bool(step.get('error')or step.get('reason'))
        allowed=step.get('allowedExits',[0,1]if step.get('label','').endswith('-absence')else[0])
        return bool(step.get('error')or step.get('reason'))or step.get('exit')not in allowed
    return next((step for step in reversed(steps)if failed(step)),None)


def diagnostic_summary(result,steps,output=None):
    failed=failed_phase(steps)
    value=dict(status=result['status'],phase=failed.get('label')if failed else None,phaseExit=failed.get('exit')if failed else None,
        phaseError=safe_diagnostic_text(failed.get('error'))[:512]if failed and failed.get('error')else None,error=safe_diagnostic_text(result.get('error'))[:512])
    if output is not None:
        if failed and re.fullmatch('[a-z0-9-]+',failed['label']):
            try:value['stderrTail']=diagnostic_tail(output/'receipts'/(failed['label']+'.stderr'))
            except (OSError,ValueError)as ex:value['stderrReadError']=type(ex).__name__
        path=output/'format-root/output/result.json'
        if path.exists():
            try:
                need(path.stat().st_size<=1024**2 and not path.is_symlink(),'bounded ordinary formatter diagnostics')
                nested=json.loads(path.read_bytes());value['formatter']=diagnostic_value({k:nested.get(k)for k in ('status','error','checked')})
                if isinstance(value['formatter']['error'],str):value['formatter']['error']=value['formatter']['error'][:1024]
            except (OSError,ValueError)as ex:value['formatterReadError']=type(ex).__name__
        host=output/'original7/host-result.json';worker=output/'original7/results/result.json';worker_steps=output/'original7/results/steps.json'
        if host.exists()or worker.exists():
            value['original7']={}
            for label,path in [('host',host),('worker',worker)]:
                if path.exists():
                    try:
                        need(path.stat().st_size<=1024**2 and not path.is_symlink(),'bounded ordinary Original7 diagnostics')
                        nested=json.loads(path.read_bytes());value['original7'][label]=diagnostic_value({k:nested.get(k)for k in ('status','error')})
                    except (OSError,ValueError)as ex:value['original7'][label]={'readError':type(ex).__name__}
            host_steps=output/'original7/host-steps.json'
            if host_steps.exists():
                try:
                    need(host_steps.stat().st_size<=1024**2 and not host_steps.is_symlink(),'bounded Original7 host steps')
                    row=failed_phase(json.loads(host_steps.read_bytes()))
                    if row:
                        value['original7']['hostPhase']=diagnostic_value({k:row.get(k)for k in ('label','exit','error','reason')})
                        if re.fullmatch('[a-z0-9_-]+',row['label']):
                            path=output/'original7'/(row['label']+'.stderr')
                            if path.exists():value['original7']['hostStderrTail']=diagnostic_tail(path)
                        if row['label']=='original7':value['original7']['workerPhase']=dict(value['original7']['hostPhase'],source='host worker exec')
                except (OSError,ValueError)as ex:value['original7']['hostStepsReadError']=type(ex).__name__
            value['original7']['workerResultAbsent']=not worker.exists()
            if worker_steps.exists():
                try:
                    need(worker_steps.stat().st_size<=1024**2 and not worker_steps.is_symlink(),'bounded Original7 steps')
                    row=failed_phase(json.loads(worker_steps.read_bytes()))
                    if row:
                        value['original7']['workerPhase']=diagnostic_value({k:row.get(k)for k in ('label','exit','error','reason')})
                        if re.fullmatch('[a-z0-9_-]+',row['label']):
                            path=output/'original7/results'/(row['label']+'.stderr')
                            if path.exists():value['original7']['workerStderrTail']=diagnostic_tail(path)
                except (OSError,ValueError)as ex:value['original7']['workerStepsReadError']=type(ex).__name__
            for name in ('original7.stderr','worker.stderr'):
                path=output/'original7'/name
                if path.exists():
                    try:value['original7'][name+'Tail']=diagnostic_tail(path)
                    except (OSError,ValueError)as ex:value['original7'][name+'ReadError']=type(ex).__name__
    return value


def failure_summary(result,steps,output=None):
    value=diagnostic_summary(result,steps,output)
    text=json.dumps(value,ensure_ascii=True)
    # This is a bounded diagnostic, never the authoritative full receipt.
    while len(text.encode())>16*1024:
        def trim(x):
            if isinstance(x,str):return x[:max(1,len(x)//2)]
            if isinstance(x,dict):return {k:trim(v)for k,v in x.items()}
            return x
        value=trim(value);text=json.dumps(value,ensure_ascii=True)
    return 'native captured consumers: '+text


def write_diagnostics(output,result,steps):
    """Small sanitized metadata/tails only; the full binding artifact stays unchanged."""
    destination=output/'diagnostics';destination.mkdir();total=0;index=[]
    def emit(name,body,origin=None,truncated=False):
        nonlocal total
        need(total+len(body)<=8*1024**2,'diagnostics8MiB cap')
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(body);total+=len(body)
        index.append(dict(path=name,bytes=len(body),origin=origin,sanitized=True,truncated=truncated))
    emit('summary.json',(json.dumps(diagnostic_summary(result,steps,output),indent=2)+'\n').encode())
    selected=[(p,'receipts/'+p.name)for p in sorted((output/'receipts').iterdir())if p.suffix in ('.json','.stdout','.stderr')]
    selected += [(output/'format-root/output'/name,'formatter/'+name)for name in ('result.json','cases.json')]
    selected += [(output/'original7'/name,'original7/'+name)for name in ('host-result.json','host-steps.json','original7.stderr','worker.stderr','results/result.json','results/steps.json')]
    host_phase=diagnostic_summary(result,steps,output).get('original7',{}).get('hostPhase',{}).get('label')
    if host_phase and host_phase not in ('original7','worker')and re.fullmatch('[a-z0-9_-]+',host_phase):selected.append((output/'original7'/(host_phase+'.stderr'),'original7/'+host_phase+'.stderr'))
    worker_phase=diagnostic_summary(result,steps,output).get('original7',{}).get('workerPhase',{}).get('label')
    if worker_phase and re.fullmatch('[a-z0-9_-]+',worker_phase):selected.append((output/'original7/results'/(worker_phase+'.stderr'),'original7/results/'+worker_phase+'.stderr'))
    for source,name in selected:
        if not source.exists():continue
        need(stat.S_ISREG(source.lstat().st_mode)and not source.is_symlink(),'ordinary diagnostic source only')
        if source.suffix=='.json':
            if source.stat().st_size>1024**2:index.append(dict(path=name,origin=str(source),skipped='metadata over1MiB'));continue
            body=(json.dumps(diagnostic_value(json.loads(source.read_bytes())),indent=2)+'\n').encode();truncated=False
        else:body=diagnostic_tail(source,8192).encode();truncated=source.stat().st_size>8192
        emit(name,body,str(source),truncated)
    emit('index.json',(json.dumps(index,indent=2)+'\n').encode())
    return dict(path=str(destination),bytes=total,scope='SANITIZED_DIAGNOSTICS_ONLY_NOT_BINDING_EVIDENCE')


def main(argv=None):
    need(__debug__,'optimized execution refused')
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args(argv)
    ctx=context(os.environ);need(platform.system()=='Linux' and platform.machine()=='x86_64','actual current Linux X64 host required')
    need(common.git(ROOT,'rev-parse','HEAD').decode().strip()==ctx['head'] and common.git(ROOT,'status','--porcelain=v1')==b'','exact clean consumer checkout')
    output=args.output.absolute();need(output.parent.resolve(strict=True)==output.parent and not output.exists() and ROOT not in output.parents and ','not in str(output),'fresh canonical output outside source')
    need(shutil.disk_usage(output.parent).free>=40*2**30,'setup startup40GiB reserves tools2+cache2+runtime4.275 within live30GiB floor')
    output.mkdir();start=time.monotonic();deadline=start+GLOBAL;steps=[];error=None;image=None;owned=[];result=dict(schema='fixed-native-captured-consumers/v1',status='FAILED',qualified=False,source69Issued=False,currentConsumer=ctx,archivedProducer=dict(head=PRODUCER,runID=RUN,artifactID=ARTIFACT,receiptSHA256=ZIP_SHA),nativeSourceV2Created=False,compilerExecuted=False,proofExecuted=False)
    receipts=output/'receipts';receipts.mkdir();material=output/'material';material.mkdir();cache=output/'cache';cache.mkdir()
    protected={str(p.relative_to(ROOT)):common.sha(p)for p in ROOT.rglob('*')if p.is_file()and '.git'not in p.parts}
    before_free=shutil.disk_usage(output).free
    def limits(administrative=False,retaining=False,live=False):
        if administrative and not retaining:
            need(time.monotonic()<deadline+120,'bounded failure-only administrative closure120');return
        need(shutil.disk_usage(output).free>=30*2**30,'user live30GiB floor')
        need(before_free-shutil.disk_usage(output).free<=12*2**30,'preparation and qualification12GiB finite disk delta')
        need(sum(accounted_size(area,live=live)for area in [receipts,material,output/'format-root',output/'original7',output/'diagnostics']if area.exists())<=768*2**20,'aggregate retained receipt cap768MiB')
        need(accounted_size(cache,private_cache=True,live=live)<=2*2**30,'private fetched cache2GiB cap')
        need(time.monotonic()<deadline+(120 if administrative else 0),'whole fixed consumer3000 deadline (failure-only administrative reserve120)')
    def save(name,value):
        (receipts/name).write_text(json.dumps(value,indent=2)+'\n')
    def run(label,argv,seconds,cap=4*2**20,dest=None,administrative=False,allowed=(0,)):
        if administrative:need(argv[:2]in [['docker','inspect'],['docker','stop'],['docker','rm'],['docker','cp']],'administrative closure cannot replay work')
        limits(administrative,administrative and argv[1]=='cp');began=time.monotonic();end=min(deadline+(120 if administrative else 0),began+seconds);target=dest or receipts/(label+'.stdout');err=receipts/(label+'.stderr');env=dict(os.environ)
        if argv[:2]!=['gh','api']:env.pop('GH_TOKEN',None);env.pop('GITHUB_TOKEN',None)
        if label=='tools-build':env['DOCKER_BUILDKIT']='0'
        child=None;reason=None;total=0;next_scan=0;selector=selectors.DefaultSelector()
        try:
            with target.open('xb')as o,err.open('xb')as e:
                child=subprocess.Popen(argv,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
                for stream,file in [(child.stdout,o),(child.stderr,e)]:selector.register(stream,selectors.EVENT_READ,file)
                while selector.get_map()or child.poll()is None:
                    if time.monotonic()>=next_scan:limits(administrative,administrative and argv[1]=='cp',live=True);next_scan=time.monotonic()+2
                    need(time.monotonic()<end,'fixed phase deadline: '+label)
                    for key,_ in selector.select(.1):
                        body=os.read(key.fileobj.fileno(),65536)
                        if not body:selector.unregister(key.fileobj);continue
                        total+=len(body);need(total<=cap,'bounded phase stdio: '+label);key.data.write(body);key.data.flush()
        except BaseException as ex:reason=repr(ex)
        finally:
            selector.close()
            if child is not None:
                try:os.killpg(child.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:child.wait(timeout=3)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=5)
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                child.stdout.close();child.stderr.close()
        phase_failed=reason is not None or child is None or child.returncode not in allowed or time.monotonic()>=end
        steps.append(dict(label=label,argv=argv,exit=child.returncode if child else None,error=reason,failed=phase_failed,allowedExits=list(allowed),administrative=administrative,seconds=time.monotonic()-began));save('commands.json',steps)
        need(not phase_failed,'bounded phase failed: '+label+'; exit='+str(child.returncode if child else None)+'; cause='+str(reason))
        limits(administrative,administrative and argv[1]=='cp');return target
    def administrative(label,argv,seconds=10,cap=64*1024,dest=None):
        path=run(label,argv,seconds,cap,dest,administrative=True,allowed=(0,1))
        return dict(exit=steps[-1]['exit'],stdout=str(path),stderr=str(receipts/(label+'.stderr')))
    def container(label,argv,seconds,cap=4*2**20):
        # create first records exact ownership; no unbounded docker run orphan.
        owner=argv[argv.index('--name')+1]
        q=subprocess.run(['docker','inspect',owner],capture_output=True,timeout=10)
        need(q.returncode==1 and ('no such object'in q.stderr.decode().casefold()or'no such container'in q.stderr.decode().casefold()),'fresh fixed container name')
        cid=None
        try:
            cid=run(label+'-create',argv,30).read_text().strip();need(re.fullmatch('[a-f0-9]{64}',cid),'exact created CID');owned.append(cid)
            actual=json.loads(run(label+'-inspect',['docker','inspect',cid],10).read_bytes())[0]
            expected_label=argv[argv.index('--label')+1].split('=',1)[1]
            need(actual['Id']==cid and actual['Image']==image and actual['Config']['Labels']['org.compact.owner']==expected_label and actual['HostConfig']['NetworkMode']==argv[argv.index('--network')+1],'exact owned preparation container identity/network')
            return run(label,['docker','start','--attach',cid],seconds,cap)
        finally:
            if cid is None:
                recovery=administrative(label+'-recovery',['docker','inspect',owner])
                if recovery['exit']==0:
                    actual=json.loads(Path(recovery['stdout']).read_bytes())[0]
                    need(actual['Image']==image and actual['Config']['Labels']['org.compact.owner']==argv[argv.index('--label')+1].split('=',1)[1],'recovered create ownership differs')
                    cid=actual['Id'];owned.append(cid)
                else:need(any(x in Path(recovery['stderr']).read_text().casefold()for x in ('no such object','no such container')),'unexpected create recovery refusal')
            if cid is not None:
                closure=close_preparation(label,cid,argv[argv.index('--label')+1].split('=',1)[1],image,administrative)
                save(label+'-closure.json',closure);owned.remove(cid)
    try:
        for name,pin in [('native611-data.json',DATA_SHA),('formatted75-data.json',FORMAT_SHA)]:need(common.sha(MODULES/'references'/name)==pin,'fixed audited reference changed')
        service=json.loads(run('service-artifact',['gh','api','--hostname','github.com','repos/'+REPOSITORY+'/actions/artifacts/'+ARTIFACT],30).read_bytes());validate_service(service)
        receipt=material/'capture.zip';run('capture-download',['gh','api','--hostname','github.com','repos/'+REPOSITORY+'/actions/artifacts/'+ARTIFACT+'/zip'],300,ZIP_BYTES+2**20,receipt)
        need(receipt.stat().st_size==ZIP_BYTES and common.sha(receipt)==ZIP_SHA,'whole archived receipt differs')
        build=output/'build-context';build.mkdir();shutil.copyfile(MODULES/'consumer-tools.Dockerfile',build/'Dockerfile')
        owner='compact-captured-'+ctx['runID']+'-'+str(ctx['attempt'])
        commands=preparation_commands(ROOT,build,cache,output,'unbuilt',owner)
        run('tools-build',commands['build'],600,16*2**20)
        image=(output/'image-id').read_text().strip();need(re.fullmatch('sha256:[a-f0-9]{64}',image),'actual new imageID')
        inspected=json.loads(run('image-inspect',['docker','image','inspect',image],20).read_bytes())[0]
        need(inspected['Id']==image and inspected['Architecture']=='amd64' and inspected['Os']=='linux' and inspected['Size']<=2*2**30 and inspected['Config']['Labels']['org.compact.owner']==owner,'owned AMD64 image identity/cap')
        commands=preparation_commands(ROOT,build,cache,output,image,owner)
        probe=json.loads(container('tools-probe',commands['probe'],120,4*2**20).read_bytes())
        need(probe['roleNames']['rustfmt']==TOOLCHAIN+'/bin/rustfmt' and probe['toolRoles'][probe['roleNames']['rustfmt']]==FMT_SHA,'captured formatter physical body required')
        inventory=receipts/'tool-inventory.json';inventory.write_text(json.dumps(probe.pop('toolchainInventory'),sort_keys=True)+'\n');probe['fullInventory']=common.ref(inventory)
        readiness=receipts/'tool-readiness.json';readiness.write_text(json.dumps(probe,indent=2)+'\n');common.validated_tools(probe,common.profile(MODULES/'profile-v1.json'))
        for relative in common.profile(MODULES/'profile-v1.json')['cacheMounts']:(cache/relative).mkdir(parents=True,exist_ok=True)
        container('locked-cache-fetch',commands['fetch'],300,16*2**20)
        access=json.loads(container('public-cache-access',commands['cache_access'],300,4*2**20).read_bytes())
        need(access['status']=='PRIVATE_PUBLIC_CACHE_SOURCES_READABLE' and access['workerUID']==501 and access['workerGID']==20,'actual worker public-source readability required')
        common.cache_policy(ROOT,cache,common.profile(MODULES/'profile-v1.json'))
        (output/'format-root').mkdir();container('format75',commands['formatter'],650,4*2**20)
        formatted=output/'format-root/output';format_result=json.loads((formatted/'result.json').read_bytes())
        need(format_result['status']=='CAPTURED_CURRENT75_FORMAT_ORACLES_MATCH_NOT_ADMITTED' and format_result['checked']==75 and all(r['rustEqual']and r['programsEqual']for r in format_result['cases']),'complete fresh formatter75/Program67 required')
        input_manifest=receipts/'original7-inputs.json';input_manifest.write_text(json.dumps(manifest(receipt,readiness,inventory,formatted/'copies'),indent=2)+'\n')
        common.load_manifest(input_manifest,common.sha(input_manifest),common.profile(MODULES/'profile-v1.json'))
        run('original7',qualification_command(input_manifest,ctx['head'],cache,output/'original7'),1200,4*2**20)
        host=json.loads((output/'original7/host-result.json').read_bytes());need(host['status']=='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED' and host['sourceHead']==ctx['head'],'whole original7 reached')
        result.update(status='FIXED_CAPTURED_FORMAT75_AND_ORIGINAL7_PASSED_NOT_ADMITTED',formatterResult=common.ref(formatted/'result.json'),original7HostResult=common.ref(output/'original7/host-result.json'),original7CID=host['cid'],original7Stopped=True,original7ResourcesRetainedForArtifactCustody=True)
    except BaseException as ex:error=repr(ex)
    finally:
        try:
            if (output/'original7').exists():
                result['original7Closure']=close_original7(output/'original7',receipts,ctx,image,administrative,error is not None)
        except BaseException as ex:error=error or repr(ex)
        result['error']=error
        if error:result['status']='FAILED'
        try:
            need(protected=={str(p.relative_to(ROOT)):common.sha(p)for p in ROOT.rglob('*')if p.is_file()and '.git'not in p.parts},'consumer Source final bytes changed')
            need(common.git(ROOT,'status','--porcelain=v1')==b'','consumer checkout final clean')
            result.update(seconds=time.monotonic()-start,remainingOwnedPreparationCIDs=owned,toolsImage=image)
            need(not owned,'preparation resource closure incomplete');limits()
            save('result.json',result)
            # The Original7 CLI retains its stopped CID and complete receipts; do not
            # forge independent Data to call its admitted cleanup. Hosted runner
            # teardown is not reported as an audited owned cleanup or qualification.
            result['retainedIndex']=[dict(path=str(p.relative_to(output)),bytes=p.stat().st_size,sha256=common.sha(p))for area in [receipts,material,output/'format-root',output/'original7']if area.exists()for p in sorted(area.rglob('*'))if p.is_file()and p!=receipts/'result.json']
            result['diagnostics']=write_diagnostics(output,result,steps)
            save('result.json',result);limits();need(time.monotonic()<deadline,'final3000 after receipt serialization')
        except BaseException as ex:
            result.update(status='FAILED',error=error or repr(ex),seconds=time.monotonic()-start);save('result.json',result)
            # Failure-only refresh prevents a small diagnostic snapshot from retaining a provisional PASS.
            try:
                if (output/'diagnostics').is_dir():
                    body=(json.dumps(diagnostic_summary(result,steps,output),indent=2)+'\n').encode();need(len(body)<=64*1024,'bounded failed diagnostic summary')
                    (output/'diagnostics/summary.json').write_bytes(body)
                    body=(json.dumps(diagnostic_value(result),indent=2)+'\n').encode()
                    if len(body)<=1024**2:(output/'diagnostics/receipts/result.json').write_bytes(body)
            except (OSError,ValueError):pass
    if result['status']=='FAILED':print(failure_summary(result,steps,output),file=sys.stderr,flush=True)
    return 0 if result['status']=='FIXED_CAPTURED_FORMAT75_AND_ORIGINAL7_PASSED_NOT_ADMITTED'else 1


if __name__=='__main__':raise SystemExit(main())
