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
"""Finite Vector delegation: execute original owners or admit completed service pins.

The Root-signed policy and separately reviewed static actor plan/peer authorize
execution. Neither an arbitrary input digest nor this job's own result supplies
that authority. Completion is admitted separately from GitHub service bodies.
"""
import sys
_boot=globals().get('__current75_bootstrap__')
if _boot is None or not _boot.isolated():raise SystemExit('use native_vector_entry with python -I -S -B')
import argparse,hashlib,json,os,re,shutil,ssl,stat,struct,subprocess,time,urllib.request,zipfile
from pathlib import Path
from types import SimpleNamespace
import authorize_current_emission_corpus as trust
import current_emission_payload as payload
import current_emission_derived_gate as history
import current_vector_qualification as q
import source430_v2_evidence as source_v2
import native_vector_legacy as driver
import compiler_closure as closure
import scope76_current_context as scope

ROOT=Path(__file__).absolute().parents[2]
SELF='.github/scripts/authorize_native_vector.py'
WORKFLOW='.github/workflows/build-compiler.yml'
SCHEMA='root-delegated-native-vector-policy/v1'
ACTIONS=['EXECUTE_EXACT_NATIVE_VECTOR_OWNERS','ADMIT_COMPLETED_NATIVE_VECTOR_SERVICE_PINS']
EXCLUDED=['PROOF','SDK_MATRIX','NATIVE_RESULT_WITHOUT_COMPLETED_SERVICE','SOURCE69_ISSUANCE','MERGE','ACTIVATION']
AUDIENCES={'run':q.NATIVE_REQUIRED_JOB,'completed':'component-vector-proof'}
META=4*1024**2
ZIP_BYTES=2*1024**3
EXPANDED=8*1024**3
MEMBER_BYTES=2*1024**3
ZIP_INDEX=32*1024**2
MAX_MEMBERS=50000
CA='/etc/ssl/certs/ca-certificates.crt'

def need(ok,message):
    if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def data(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def obj(raw):return q.decode(raw)
def rel(name):return source_v2.relative(name)
def numeric(value):return type(value)is str and re.fullmatch('[1-9][0-9]*',value)is not None

def policy_contract(p,key,env,read,*,fixed_profile="d2"):
    fixed_profile=q.fixed_profile_value(fixed_profile);current=fixed_profile==q.PR831_PROFILE
    need(set(p)==({'profile'}if current else set())|{'schema','actions','repository','workflow','events','caller','code','bootstrap','python','key','systemTools','inputs','notQualifiedFor'}
        and p['schema']==('root-delegated-native-vector-pr831-policy/v1'if current else SCHEMA) and (not current or p['profile']==q.PR831_PROFILE) and p['actions']==ACTIONS and p['notQualifiedFor']==EXCLUDED,'finite Vector execution/service delegation required')
    need(p['repository']=='betsudo/compact'and p['events']==['pull_request','schedule','workflow_dispatch'],'fixed Vector repository/events required')
    need(p['caller']==_boot.code_pins()[SELF]and p['code']=={k:v for k,v in _boot.code_pins().items()if k!=SELF}
        and p['bootstrap']==_boot.entry_pin and p['python']==_boot.python_contract(),'exact reviewed Vector code/bootstrap/Python required')
    need(p['key']==dict(path=trust.KEY,bytes=len(key),sha256=trust.KEY_SHA,fingerprint=trust.SIGNER)
        and p['systemTools']==trust.TOOLS and sha(key)==trust.KEY_SHA,'fixed Root key/system-tool boundary required')
    need(type(p['workflow'])is dict and set(p['workflow'])=={'path','bytes','sha256'}and p['workflow']['path']==WORKFLOW,'fixed workflow required')
    for pin in [p['workflow'],p['caller'],*p['code'].values()]:read(pin)
    need(set(p['inputs'])==({'cohortContext'}if current else set())|{'actorPlan','actorPeer','software','runtime'},'four externally signed actor/software/runtime inputs required')
    need(env.get('GITHUB_ACTIONS')=='true'and env.get('GITHUB_REPOSITORY')==p['repository']
        and env.get('GITHUB_EVENT_NAME')in p['events']and env.get('GITHUB_WORKFLOW_REF')==p['repository']+'/'+WORKFLOW+'@'+env.get('GITHUB_REF',''),
        'actual Vector workflow audience differs')
    if current:
        need(p['inputs']['cohortContext']['path']=='.github/vector-native-pr831-v1/cohort-context.json' and p['inputs']['actorPlan']['path']=='.github/vector-native-pr831-v1/actor-plan.json','fixed sibling context/actor input paths required')

def actor_contract(plan,peer,pins,*,fixed_profile="d2"):
    fixed_profile=q.fixed_profile_value(fixed_profile);current=fixed_profile==q.PR831_PROFILE
    need(set(plan)==({'profile'}if current else set())|{'driver','code','bootstrap','mode','sourceSystem','runtimeCount','rustVersion','limits'}
        and (not current or plan['profile']==q.PR831_PROFILE)and plan['mode']=='native-linux-x64'and plan['sourceSystem']=='x86_64-linux'and plan['runtimeCount']==437
        and plan['code']==_boot.code_pins()and plan['bootstrap']==_boot.entry_pin
        and plan['rustVersion']=='1.99.0'and plan['driver']==_boot.code_pins()['.github/scripts/native_vector_legacy.py']
        and plan['limits']==dict(seconds=1800,targetBytes=4*1024**3,outputBytes=512*1024**2,cargoHomeBytes=1024**3,liveGiB=30),
        'exact independently reviewed head-free native actor plan required')
    need(peer.get('verdict')==scope.ACTOR_VERDICT and peer.get('inputPlanSHA256')==pins['actorPlan']['sha256']
        and peer.get('findings')==[],'actual independent static actor Source peer required')

def invocation(ctx,env,git):
    q.context(ctx);source_v2.current_context(ctx,ctx['source_sha'])
    need(ctx['repository']==env.get('GITHUB_REPOSITORY')and ctx['source_sha']==env.get('GITHUB_SHA')
        and ctx['run_id']==env.get('GITHUB_RUN_ID')and ctx['run_attempt']==env.get('GITHUB_RUN_ATTEMPT'),'actual invocation differs')
    need(git('rev-parse','HEAD').decode().strip()==ctx['source_sha'],'actual execution HEAD differs')
    event_path=Path(env.get('GITHUB_EVENT_PATH',''))
    need(event_path.is_absolute()and event_path.resolve(strict=True)==event_path and event_path.stat().st_size<=META,'physical bounded event required')
    event=obj(event_path.read_bytes());parents=driver.commit_parents(git('cat-file','-p','HEAD'))if env.get('GITHUB_EVENT_NAME')=='pull_request'else None
    driver.execution_context('native-linux-x64',ctx['source_sha'],env,event=event,parents=parents)
    return git('rev-parse','HEAD^{tree}').decode().strip()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('service redirects are refused; Authorization never crosses origin')

def api(path,token,check):
    need(type(path)is str and re.fullmatch(r'repos/betsudo/compact/actions/(?:runs/[1-9][0-9]*/attempts/[1-9][0-9]*(?:/jobs\?per_page=100&page=[12])?|artifacts/[1-9][0-9]*)',path)and token,'fixed repository service and read-only token required')
    need(type(token)is str and not any(c in token for c in('\r','\n')),'invalid service credential')
    url='https://api.github.com/'+path
    ca=_boot.platform_file(CA,META);need(not ca[3][4]&0o022,'Root-owned immutable CA required')
    context=ssl.create_default_context(cafile=CA)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=context))
    request=urllib.request.Request(url,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
    check()
    with opener.open(request,timeout=30)as response:
        need(response.geturl()==url,'fixed service endpoint changed');raw=response.read(META+1)
    need(len(raw)<=META,'service metadata4MiB bound');check();return obj(raw)

def service(ctx,token,check):
    base='repos/betsudo/compact/actions/runs/'+ctx['run_id']+'/attempts/'+ctx['run_attempt']
    run=api(base,token,check);q.workflow_run_identity(run,ctx,WORKFLOW,root=ROOT)
    rows=[];total=None
    for page in (1,2):
        value=api(base+'/jobs?per_page=100&page='+str(page),token,check)
        need(type(value.get('total_count'))is int and 0<value['total_count']<=128 and type(value.get('jobs'))is list,'whole bounded jobs roster required')
        if total is None:total=value['total_count']
        need(total==value['total_count'],'service roster changed during collection');rows+=value['jobs']
        if len(rows)>=total:break
    need(len(rows)==total and len({r.get('id')for r in rows})==total,'complete distinct same-attempt jobs required')
    return run,dict(total_count=total,jobs=rows)

def native_job(jobs,ctx,service_head,completed):
    rows=[r for r in jobs['jobs']if r.get('name')==q.NATIVE_JOB_NAME]
    need(len(rows)==1,'one actual native Vector job required');row=rows[0]
    need(str(row.get('run_id'))==ctx['run_id']and str(row.get('run_attempt'))==ctx['run_attempt']and row.get('head_sha')==service_head
        and row.get('runner_id',0)>0 and 'ubuntu-latest'in row.get('labels',[]),'actual native runner/job context differs')
    need(row.get('status')==('completed'if completed else'in_progress')and (row.get('conclusion')=='success'if completed else row.get('conclusion')is None),
        'native job is not in required live/completed state');return row

class Session:
    def __init__(self,seconds):self.root=payload.Root(ROOT);self.states={};self.bulk=[];self.started=time.monotonic();self.seconds=seconds
    def check(self):
        for item in self.bulk:
            fd,opened,parent,leaf,chain,state=item
            need(payload.stamp(os.fstat(fd))==payload.stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False))==state,'bulk archive changed after use');self.root.check_parent(chain)
        self.root.check();_boot.check();need(time.monotonic()-self.started<self.seconds and shutil.disk_usage(ROOT).free>=30*1024**3,'Vector1800s/live30GiB bound')
    def read(self,p):
        need(type(p)is dict and set(p)=={'path','bytes','sha256'}and type(p['bytes'])is int and 0<=p['bytes']<=META,'bounded whole metadata pin required')
        value=_boot.data_file(str(ROOT/rel(p['path'])),META);raw,state=value[4],value[3]
        need(self.states.get(p['path'],state)==state,'metadata changed after use');self.states[p['path']]=state
        need(len(raw)==p['bytes']and sha(raw)==p['sha256'],'metadata whole pin differs');return raw
    def file(self,name):
        value=_boot.data_file(str(ROOT/rel(name)),META);raw,state=value[4],value[3]
        need(self.states.get(name,state)==state,'metadata changed after use');self.states[name]=state
        need(len(raw)<=META,'metadata4MiB limit');return dict(path=name,bytes=len(raw),sha256=sha(raw))
    def write(self,name,value):
        rel(name);need(name.startswith(q.RUNTIME_PREFIX),'output must remain in fixed ignored prefix');raw=data(value);need(len(raw)<=META,'bounded output')
        parent,leaf,chain,opened=self.root.parent(name,create=True);fd=None
        try:
            fd=os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
            with os.fdopen(fd,'wb',closefd=False)as stream:stream.write(raw);stream.flush();os.fchmod(fd,0o444);os.fsync(fd)
            self.root.check_parent(chain)
        finally:
            if fd is not None:os.close(fd)
            for fd in reversed(opened):os.close(fd)
        return self.file(name)
    def git(self,*args):
        r=subprocess.run(['/usr/bin/git','--no-optional-locks','-c','core.preloadIndex=false',*args],cwd=ROOT,
            env=dict(PATH='/usr/bin:/bin',HOME='/nonexistent',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_SYSTEM='/dev/null',GIT_CONFIG_NOSYSTEM='1'),capture_output=True,timeout=30)
        need(r.returncode==0,'actual Git check failed');return r.stdout
    def finish_metadata(self):
        for name,state in self.states.items():need(payload.stamp((ROOT/name).lstat())==state,'metadata changed after use')
        self.check()
    def close(self):
        for fd,opened,parent,leaf,chain,state in reversed(self.bulk):
            os.close(fd)
            for d in reversed(opened):os.close(d)
        self.root.close()

# Bulk archive never enters Session metadata, q.Evidence or a bytes cache.
def archive_inputs(session,name,metadata,ctx):
    rel(name);parent,leaf,chain,opened=session.root.parent(name);fd=None
    try:
        fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent);s=os.fstat(fd);state=payload.stamp(s)
        need(stat.S_ISREG(s.st_mode)and s.st_uid==os.getuid()and s.st_nlink==1 and 0<s.st_size<=ZIP_BYTES,'native ZIP2GiB ordinary single-link bound')
        session.bulk.append((fd,opened,parent,leaf,chain,state));opened=[]
        expected='vector-native-legacy-'+ctx['run_id']+'-'+ctx['run_attempt']+'-'+ctx['source_sha']
        need(metadata.get('name')==expected and metadata.get('expired')is False and str(metadata.get('workflow_run',{}).get('id'))==ctx['run_id']
            and metadata.get('size_in_bytes')==s.st_size,'exact same-run native artifact required')
        with os.fdopen(os.dup(fd),'rb')as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest();need(metadata.get('digest')=='sha256:'+digest,'authenticated service artifact digest differs')
            stream.seek(max(0,s.st_size-65557));tail=stream.read(65557);at=tail.rfind(b'PK\x05\x06');need(at>=0 and len(tail)-at>=22,'bounded ordinary ZIP end required')
            end=struct.unpack('<4s4H2LH',tail[at:at+22]);need(end[1]==end[2]==0 and end[3]==end[4]and 0<end[4]<=MAX_MEMBERS
                and end[5]<=ZIP_INDEX and end[6]+end[5]==s.st_size-(len(tail)-at) and at+22+end[7]==len(tail),'finite nonZip64 central index required')
            stream.seek(0);needed='native-bootstrap-'+ctx['run_id']+'-'+ctx['run_attempt']+'/authority/native-job-inputs.json';found=None;seen=set();expanded=0
            with zipfile.ZipFile(stream)as archive:
                members=archive.infolist();need(len(members)==end[4],'ZIP entry census differs')
                for member in members:
                    name=member.filename[:-1]if member.is_dir()else member.filename;rel(name);need(len(name)<=4096 and name.casefold()not in seen,'ZIP namespace duplicate/alias');seen.add(name.casefold())
                    mode=stat.S_IFMT(member.external_attr>>16);need(mode in(0,stat.S_IFDIR if member.is_dir()else stat.S_IFREG),'ZIP special/link member')
                    need(not member.flag_bits&1 and member.compress_type in(zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)and member.file_size<=MEMBER_BYTES,'ZIP encrypted/unsupported/oversize member')
                    expanded+=member.file_size;need(expanded<=EXPANDED,'ZIP expanded8GiB bound');count=0;chunks=[]
                    with archive.open(member)as body:
                        while chunk:=body.read(65536):
                            count+=len(chunk);need(count<=member.file_size,'ZIP member growth')
                            if name==needed:need(count<=META,'native input metadata4MiB bound');chunks.append(chunk)
                            session.check()
                    need(count==member.file_size,'ZIP member truncated')
                    if name==needed:need(found is None,'one native input member');found=b''.join(chunks)
            need(found is not None,'authenticated native-job-inputs member missing')
        need(payload.stamp(os.fstat(fd))==payload.stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False))==state,'native archive rebound');session.root.check_parent(chain)
        return obj(found),dict(bytes=s.st_size,sha256=digest,members=len(members),expandedBytes=expanded)
    finally:
        if fd is not None and not any(item[0]==fd for item in session.bulk):os.close(fd)
        for d in reversed(opened):os.close(d)


def software_contract(value,runtime,runtime_root):
    need(set(value)=={'rows','executables','toolPath','cargoHome','rustupHome'}and type(value['rows'])is list and 0<len(value['rows'])<=2048,'complete signed native software roster required')
    need(set(value['executables'])=={'rustc','cargo','node','nix','git'}and len({r['path']for r in value['rows']})==len(value['rows']),'distinct software roles required')
    total=0
    for row in value['rows']:
        need(set(row)=={'path','bytes','sha256'}and type(row['bytes'])is int and 0<row['bytes']<=256*1024**2,'software256MiB finite role bound');total+=row['bytes'];need(total<=2*1024**3,'software2GiB aggregate bound')
        need(driver.pin(Path(row['path']))==row,'signed actual software body differs')
    for name,p in value['executables'].items():
        need(p in value['rows'],'mandatory software absent from signed roster')
        resolved=shutil.which(name,path=value['toolPath']);need(resolved is not None and Path(resolved).resolve(strict=True)==Path(p['path']),'actual tool PATH differs from signed executable role')
        with driver.physical(p['path']).open('rb')as f:header=f.read(20)
        need(header[:6]==b'\x7fELF\x02\x01'and int.from_bytes(header[18:20],'little')==62,'physical nativeX64 tool required')
    need(type(runtime)is dict and set(runtime)=={'version','rows'}and runtime['version']=='0.18.0'and len(runtime['rows'])==437,'signed complete TS0.18 runtime required')
    actual=driver.tree(runtime_root)
    expected={str(runtime_root/rel(r['path'])):dict(bytes=r['bytes'],sha256=r['sha256'],mode=r['mode'])for r in runtime['rows']}
    need(len(expected)==437 and actual==expected,'actual437-file runtime differs')


def compiler_archive(session,name,ctx,materials,metadata):
    zip_name=name
    expected=closure.artifact_name(SimpleNamespace(material='compiler',run_id=ctx['run_id'],system=ctx['system'],source_sha=ctx['source_sha']),ctx['producer_attempt'])
    need(str(metadata.get('id'))==ctx['artifact_id']and metadata.get('name')==expected and metadata.get('expired')is False
        and str(metadata.get('workflow_run',{}).get('id'))==ctx['run_id'],'actual same-run compiler artifact required')
    parent,leaf,chain,opened=session.root.parent(rel(name));fd=None
    try:
        fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent);s=os.fstat(fd);state=payload.stamp(s)
        need(stat.S_ISREG(s.st_mode)and s.st_uid==os.getuid()and s.st_nlink==1 and 0<s.st_size<=256*1024**2,'compilerZIP256MiB finite role bound')
        session.bulk.append((fd,opened,parent,leaf,chain,state));opened=[]
        with os.fdopen(os.dup(fd),'rb')as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest();need(metadata.get('size_in_bytes')==s.st_size and metadata.get('digest')=='sha256:'+digest,'compiler service ZIP digest differs')
            stream.seek(max(0,s.st_size-65557));tail=stream.read(65557);at=tail.rfind(b'PK\x05\x06')
            need(at>=0 and len(tail)-at>=22,'compiler ZIP end required');end=struct.unpack('<4s4H2LH',tail[at:at+22])
            need(end[1]==end[2]==0 and end[3]==end[4]==2 and end[5]<=ZIP_INDEX and end[6]+end[5]==s.st_size-(len(tail)-at)
                and at+22+end[7]==len(tail),'compiler exact2member finite index')
            stream.seek(0)
            with zipfile.ZipFile(stream)as archive:
                need(sorted(archive.namelist())==['closure.nar-export','manifest.json'],'compiler archive exact member roles')
                for name,role,limit in [('manifest.json','closureManifest',META),('closure.nar-export','closureArchive',q.MAX_ARCHIVE)]:
                    info=archive.getinfo(name);pin=materials[role]
                    need(not info.flag_bits&1 and info.compress_type in(zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)and info.file_size==pin['bytes']<=limit
                        and stat.S_IFMT(info.external_attr>>16)in(0,stat.S_IFREG),'compiler archive ordinary bounded role')
                    h=hashlib.sha256();count=0
                    with archive.open(info)as body:
                        while chunk:=body.read(65536):count+=len(chunk);need(count<=info.file_size,'compiler member grew');h.update(chunk);session.check()
                    need(count==info.file_size and h.hexdigest()==pin['sha256'],'compiler authenticated member/material differs')
        session.check();return dict(path=zip_name,bytes=s.st_size,sha256=digest)
    finally:
        if fd is not None and not any(item[0]==fd for item in session.bulk):os.close(fd)
        for d in reversed(opened):os.close(d)


def run_native(session,policy,ctx,request,authority,verified,token,*,fixed_profile="d2",cohort_authority=None):
    need(set(request)=={'materials','runtimeRoot','compilerZIP'},'exact native material/runtime request required')
    inputs=policy['inputs'];plan=obj(session.read(inputs['actorPlan']));peer=obj(session.read(inputs['actorPeer']));actor_contract(plan,peer,inputs,fixed_profile=fixed_profile)
    software=obj(session.read(inputs['software']));runtime=obj(session.read(inputs['runtime']));runtime_root=ROOT/rel(request['runtimeRoot']);software_contract(software,runtime,runtime_root)
    materials=request['materials'];need(set(materials)==q.MATERIALS,'complete seven actual producer roles required')
    compiler_service=api('repos/betsudo/compact/actions/artifacts/'+ctx['artifact_id'],token,session.check)
    compiler_archive(session,request['compilerZIP'],ctx,materials,compiler_service)
    captured=q.Evidence(ROOT);source=captured.obj(materials['sourceCapture']);source69=sha(json.dumps(source['compilerSource'],sort_keys=True,separators=(',',':')).encode())
    value=dict(schema=q.SCHEMAS['producer'],qualified=False,scope=q.SCOPES['producer'],context=ctx,source69SHA256=source69,materials=materials)
    q.producer_material(captured,value,ctx);captured.final()
    # Fresh Source-v2 reproduction authenticates current import/capture; no old Source430 policy is borrowed.
    repro=captured.obj(materials['sourceReproduction']);need(repro.get('compilerBuildCommit')==ctx['source_sha'],'fresh source reproduction required')
    run,jobs=service(ctx,token,session.check);head=q.workflow_run_identity(run,ctx,WORKFLOW,root=ROOT);job=native_job(jobs,ctx,head,False)
    tree=session.git('rev-parse','HEAD^{tree}').decode().strip();recipe=captured.obj(materials['recipe']);need(recipe.get('status')=='passed'and recipe.get('head')==ctx['source_sha']and recipe.get('tree')==tree,'actual current-head clean recipe required')
    scheme=driver.pin(Path(recipe['compactc-scheme']['path']))
    need(scheme['sha256']==recipe['compactc-scheme']['sha256']and scheme['path']==recipe['store']+'/bin/compactc-scheme','physical Scheme must match genuine recorder/package role')
    admission=dict(rootGO=True,sourceHead=ctx['source_sha'],sourceTree=tree,planSHA256=inputs['actorPlan']['sha256'],actorSourceAcceptedSHA256=inputs['actorPeer']['sha256'],delegation=verified)
    if fixed_profile==q.PR831_PROFILE:
        admission.update(profile=fixed_profile,cohortContext=dict(path=str(ROOT/inputs['cohortContext']['path']),bytes=inputs['cohortContext']['bytes'],sha256=inputs['cohortContext']['sha256']))
    admission_pin=session.write(authority+'/owner-admission.json',admission)
    def absolute(p):return dict(path=str(ROOT/p['path']),bytes=p['bytes'],sha256=p['sha256'])
    config=dict(schema='current-private-scope76-driver-inputs/v1',head=ctx['source_sha'],tree=tree,mode='native-linux-x64',scheme=scheme,publicRecipe=absolute(materials['recipe']),tsRuntime=str(runtime_root),software=software['rows'],cargoHome=software['cargoHome'],actorPeer=absolute(inputs['actorPeer']),admission=absolute(admission_pin),planSHA256=inputs['actorPlan']['sha256'],toolPath=software['toolPath'],rustupHome=software['rustupHome'])
    if fixed_profile==q.PR831_PROFILE:config.update(schema='pr831-private-scope76-driver-inputs/v1',profile=fixed_profile,cohortContext=absolute(inputs['cohortContext']))
    driver_pin=session.write(authority+'/driver-inputs.json',config);session.finish_metadata();captured.final()
    # The signed policy explicitly delegates this action; no unsigned helper manufactures trusted GO.
    previous=dict(os.environ);os.environ['PATH']=software['toolPath']
    output=ROOT/q.RUNTIME_PREFIX/('native-owners-'+ctx['run_id']+'-'+ctx['run_attempt'])
    try:
        code=driver.main((['--fixed-profile',fixed_profile]if fixed_profile==q.PR831_PROFILE else[])+['--source-root',str(ROOT),'--inputs',str(ROOT/driver_pin['path']),'--inputs-sha256',driver_pin['sha256'],'--output',str(output),'--deadline-unix',str(time.time()+max(0,1800-(time.monotonic()-session.started)))])
    finally:os.environ.clear();os.environ.update(previous)
    need(code==0,'native original-owner driver failed; preserve every byte')
    after=q.Evidence(ROOT);_,_,finish_material=q.producer_material(after,value,ctx);finish_material();after.final()
    owners={family:qualified_pin(output/'owners'/family/'receipt.json')for family in('product','literal')}
    for family,pin in owners.items():
        evidence=q.Evidence(ROOT);value=evidence.obj(pin);finish=owner_finish(ROOT,pin,value,family,ctx);evidence.dependencies.update(finish.paths);finish();evidence.final()
    body=dict(schema='finite-current-vector-native-job-inputs/v1',context=ctx,source69SHA256=source69,recipe=materials['recipe'],owners=owners,workflowSHA256=policy['workflow']['sha256'],jobID=job['id'])
    if fixed_profile==q.PR831_PROFILE:body.update(schema='finite-pr831-vector-native-job-inputs/v1',profile=fixed_profile,cohortContext=dict(inputs['cohortContext'],mode='100644'),cohortAuthority=cohort_authority)
    return dict(status='NATIVE_OWNERS_OBSERVED_NOT_SERVICE_ADMITTED',inputs=session.write(authority+'/native-job-inputs.json',body),qualified=False)


def owner_finish(root,pin,value,family,ctx):
    q.owner_observations(value,family,ctx,root=root)
    return q.owner_live(root,pin,value,family)


def qualified_pin(path):
    path=driver.physical(path);s=path.stat();return dict(path=path.relative_to(ROOT).as_posix(),bytes=s.st_size,sha256=driver.sha(path),mode='100'+format(stat.S_IMODE(s.st_mode),'03o'))

def completed(session,policy,ctx,request,authority,token,*,fixed_profile="d2"):
    need(set(request)=={'nativeArtifactID','nativeArtifactZIP'},'exact completed native artifact request required');need(numeric(request['nativeArtifactID']),'actual artifactID required')
    run,jobs=service(ctx,token,session.check);head=q.workflow_run_identity(run,ctx,WORKFLOW,root=ROOT);job=native_job(jobs,ctx,head,True)
    metadata=api('repos/betsudo/compact/actions/artifacts/'+request['nativeArtifactID'],token,session.check)
    need(str(metadata.get('id'))==request['nativeArtifactID'],'actual artifact ID differs')
    inputs,archive=archive_inputs(session,request['nativeArtifactZIP'],metadata,ctx)
    need(set(inputs)==({'profile','cohortContext','cohortAuthority'}if fixed_profile==q.PR831_PROFILE else set())|{'schema','context','source69SHA256','recipe','owners','workflowSHA256','jobID'}and inputs['schema']==('finite-pr831-vector-native-job-inputs/v1'if fixed_profile==q.PR831_PROFILE else'finite-current-vector-native-job-inputs/v1')
        and inputs['context']==ctx and str(inputs['jobID'])==str(job['id'])and inputs['workflowSHA256']==policy['workflow']['sha256'],'artifact/native job/context inputs differ')
    pins={name:session.write(authority+'/'+name+'.json',body)for name,body in dict(run=run,jobs=jobs,inputs=inputs).items()}
    workflow=dict(source=dict(policy['workflow'],mode='100644'),**{k:dict(p,mode='100444')for k,p in pins.items()})
    admission=dict(context=ctx,workflow={k:workflow[k]for k in('run','jobs','inputs')})
    if fixed_profile==q.PR831_PROFILE:
        need(inputs['profile']==fixed_profile and inputs['cohortContext']==dict(policy['inputs']['cohortContext'],mode='100644'),'completed signed cohort differs')
        admission['cohortContext']=inputs['cohortContext']
    evidence=q.Evidence(ROOT);q.native_workflow(evidence,workflow,ctx,inputs['owners'],inputs['source69SHA256'],inputs['recipe'],admission=admission,fixed_profile=fixed_profile);evidence.final()
    return dict(status='COMPLETED_NATIVE_SERVICE_PINS_ADMITTED_NOT_QUALIFIED',admission=session.write(authority+'/invocation-admission.json',admission),archive=archive,qualified=False)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('action',choices=AUDIENCES)
    ap.add_argument('--fixed-profile',choices=('d2',q.PR831_PROFILE),default='d2')
    for name in('policy','policy-signature','context','context-sha256','request','request-sha256'):ap.add_argument('--'+name,required=True)
    args=ap.parse_args();session=Session(1800 if args.action=='run'else 600);result=None
    try:
        need(sys.platform=='linux'and os.uname().machine=='x86_64'and os.getuid()!=0,'nonroot nativeLinuxX64 required')
        need(shutil.disk_usage(ROOT).free>=36*1024**3,'startup36GiB finite target/output/cache/archive reserve')
        env=dict(os.environ);need(env.get('GITHUB_JOB')==AUDIENCES[args.action],'fixed Vector action/job audience required')
        need(args.policy_signature==args.policy+'.asc','original detached policy signature required')
        key_pin=session.file(trust.KEY);key=session.read(key_pin);need(sha(key)==trust.KEY_SHA,'fixed F885 key differs')
        policy_pin=session.file(args.policy);subject=session.read(policy_pin);signature=session.read(session.file(args.policy_signature));need(len(subject)<=65536 and len(signature)<=65536,'bounded detached policy')
        ctx=obj(session.read(dict(session.file(args.context),sha256=args.context_sha256)));tree=invocation(ctx,env,session.git)
        authority=q.RUNTIME_PREFIX+('native-bootstrap-'if args.action=='run'else'native-service-')+ctx['run_id']+'-'+ctx['run_attempt']+'/authority'
        path=ROOT/authority;path.mkdir(parents=True,mode=0o700,exist_ok=False)
        home=payload.Root(path);gpg='delegation-gpg';os.mkdir(gpg,0o700,dir_fd=home.fd);gpg_root=payload.Root(path/gpg)
        def writer(root,name,raw,allowed):
            need(name in allowed and len(raw)<=65536,'undeclared bounded GPG output')
            fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=root.fd)
            try:
                pending=memoryview(raw)
                while pending:
                    count=os.write(fd,pending);need(count>0,'short GPG write');pending=pending[count:]
                os.fsync(fd)
            finally:os.close(fd)
            root.files[name]=payload.stamp(os.stat(name,dir_fd=root.fd,follow_symlinks=False))
        before_tools=trust.tools()
        try:verified=trust.verify_policy(SimpleNamespace(write=writer),gpg_root,key,subject,signature)
        finally:gpg_root.close();home.close()
        policy=obj(subject);policy_contract(policy,key,env,session.read,fixed_profile=args.fixed_profile)
        if args.fixed_profile==q.PR831_PROFILE:
            need(args.policy=='.github/vector-native-pr831-v1/delegation.json','fixed sibling native policy path required')
            e=q.Evidence(ROOT);q.cohort_inputs(e,dict(policy['inputs']['cohortContext'],mode='100644'));e.final()
        for pin in [policy['workflow'],policy['caller'],*policy['code'].values(),_boot.entry_pin]:
            need(session.git('show',ctx['source_sha']+':'+pin['path'])==session.read(pin),'delegated code/workflow differs from actual execution Git body')
        for pin in policy['inputs'].values():session.read(pin)
        request=obj(session.read(dict(session.file(args.request),sha256=args.request_sha256)))
        token=env.get('GH_TOKEN')or env.get('GITHUB_TOKEN');need(token,'read-only service token required')
        native_authority=dict(subject=dict(policy_pin,mode='100644'),signature=dict(session.file(args.policy_signature),mode='100644'),verification=verified)
        result=run_native(session,policy,ctx,request,authority,verified,token,fixed_profile=args.fixed_profile,cohort_authority=native_authority)if args.action=='run'else completed(session,policy,ctx,request,authority,token,fixed_profile=args.fixed_profile)
        need(trust.tools()==before_tools,'Root system tool identity changed');session.finish_metadata();result['delegation']=verified
        text=data(result).decode();sys.stdout.write(text);sys.stdout.flush();session.check()
    finally:session.close()
    need(time.monotonic()-session.started<session.seconds,'strict final Vector action deadline');return 0

if __name__=='__main__':raise SystemExit(main())
