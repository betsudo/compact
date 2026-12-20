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

"""Bounded local Docker feedback for current75 and modern213, never GHA admission.

The retained material lock is explicit. No network, compiler build, service
identity, native Source-v2 receipt, qualification or automatic retry is created.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import platform
from pathlib import Path
import re
import selectors
import signal
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import zipfile

ROOT=Path(__file__).resolve().parents[2]
# Image is separately audited local software, bound by the exact material lock.
GIB=1024**3
SOURCE69='430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8'
LAYER=3*GIB//2
HOST_SECONDS=1740


def need(ok,msg):
    if not ok:raise ValueError(msg)


def sha(path):
    with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()


def pin(row):
    p=Path(row['path']);need(p.is_absolute()and p==p.resolve(strict=True)and stat.S_ISREG(p.lstat().st_mode)and p.stat().st_size==row['bytes']and sha(p)==row['sha256'],'exact material pin: '+str(p));return p


def dump(path,value):path.write_text(json.dumps(value,indent=2)+'\n')


def local_env():
    value=dict(PATH=os.environ.get('PATH','/usr/bin:/bin'),HOME='/scratch/home',TMPDIR='/scratch/tmp',PYTHONDONTWRITEBYTECODE='1',GIT_OPTIONAL_LOCKS='0',COMPACT_PATH='',RUSTUP_TOOLCHAIN='1.99.0',RUSTUP_AUTO_INSTALL='0')
    for key in ['RUSTUP_HOME','CARGO_HOME']:
        if key in os.environ:value[key]=os.environ[key]
    return value


def rows(root):
    found=[]
    if not root.exists():return found
    for p in sorted(root.rglob('*')):
        s=p.lstat();relative=p.relative_to(root).as_posix()
        if stat.S_ISLNK(s.st_mode):found.append(dict(path=relative,link=os.readlink(p)))
        elif stat.S_ISREG(s.st_mode):found.append(dict(path=relative,bytes=s.st_size,sha256=sha(p),mode=stat.S_IMODE(s.st_mode)))
        else:need(stat.S_ISDIR(s.st_mode),'special file')
    return found


def host_git(deadline,*args):
    left=deadline-time.monotonic();need(left>0,'host deadline before Git read')
    return subprocess.check_output(['git','--no-optional-locks',*args],cwd=ROOT,timeout=min(20,left))


def source_rows(deadline):
    names=host_git(deadline,'ls-files','-z').decode().split('\0');found=[]
    for name in sorted(set(names)-{''}):
        need(time.monotonic()<deadline,'host deadline during Source snapshot')
        p=ROOT/name;s=p.lstat();need(stat.S_ISREG(s.st_mode)and not p.is_symlink(),'ordinary tracked source')
        found.append(dict(path=name,bytes=s.st_size,sha256=sha(p),mode=stat.S_IMODE(s.st_mode),state=[s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]))
    need('.github/scripts/local_current75_observation.py'in{name['path']for name in found},'stage the maintained local entrypoint before replay')
    need(len(found)<=16384 and sum(r['bytes']for r in found)<=224*1024**2,'finite Source snapshot body/count')
    return found


def supplier(lock):
    need(lock['schema']=='local-current75-replay-material/v1'and lock['source69']==SOURCE69 and isinstance(lock['image'],str)and re.fullmatch('sha256:[a-f0-9]{64}',lock['image']),'fixed local material domain/image is unbound or malformed')
    for name in ['compilerZIP','nixBootstrap','failureZIP','ledgerTool','nativeFailedReview']:pin(lock[name])
    review=json.loads(Path(lock['nativeFailedReview']['path']).read_bytes());need(review['schema']=='independent-native-current75-failed-observation-data-review/v1'and review['verdict']=='ACCEPT_NATIVE_CURRENT75_FAILED_REACHED_SCOPE_DATA_ONLY'and review['sourceHead']==lock['supplier']['sourceHead']and review['source69']==SOURCE69 and review['material']['closureManifest']==lock['producerManifest']['closure'],'independent retained supplier Data')
    need(lock['scheme']['sha256']=='1d5b3d238974a259882e8f0ec1c76f6e2cc9dc0344ad00578ba919e91810bfa2','fresh332 Scheme, never old14311/0d8')
    need(lock['supplier']['sourceHead']=='332a046f6f8e1f400b21540c7a78728a5b472370'and lock['supplier']['runID']=='49171456728'and lock['supplier']['artifactID']=='16700595951','explicit historical supplier, not local issuer')


def load_module(path,name):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def inside(lock,phase,case0_only):
    need(sys.platform=='linux'and platform.machine()in('aarch64','arm64')and not any(k.startswith(('GITHUB_','GH_','ACTIONS_'))for k in os.environ),'local ARM64 context must not impersonate GHA')
    need(Path('/.dockerenv').is_file(),'guest phases require the private Docker container')
    ownership=Path('/results/ownership.json');need(stat.S_ISREG(ownership.lstat().st_mode)and not ownership.is_symlink(),'ordinary host ownership receipt')
    owner=json.loads(ownership.read_bytes());need(re.fullmatch('[a-f0-9]{64}',owner['cid'])and os.environ.get('HOSTNAME')==owner['cid'][:12]and owner['owner'].startswith('compact-current75-local-')and owner['sourceReadonly']==str(ROOT),'actual owned guest CID/hostname/source')
    need(os.getuid()==(0 if phase=='import'else 501),'exact private guest phase UID')
    out=Path('/results/outputs');out.mkdir(exist_ok=True)
    code=ROOT/'.github/scripts/native_current75_observation.py';core=load_module(code,'current75_local_shared');cases=core.policy_rows(json.loads(core.body(ROOT,core.POLICY)))
    need(core.SOURCE69==SOURCE69,'consumer Source69 domain')
    if phase=='regression':
        start=time.monotonic();native_zip=Path('/input/failure.zip');need(sha(native_zip)==lock['failureZIP']['sha256'],'genuine failed ZIP')
        sdk=out/'genuine-case00/sdk';raw=out/'genuine-case00/raw';selected=[]
        with zipfile.ZipFile(native_zip)as z:
            for i in z.infolist():
                for prefix,destination in [('observations/sdk/fixture-00/',sdk),('observations/raw/fixture-00/',raw)]:
                    if i.filename.startswith(prefix)and not i.is_dir():
                        rel=i.filename[len(prefix):];parts=Path(rel).parts;need(rel and not Path(rel).is_absolute()and '..'not in parts and i.file_size<=16*1024**2,'finite genuine member')
                        need(not stat.S_ISLNK(i.external_attr>>16),'genuine member alias');p=destination/rel;p.parent.mkdir(parents=True,exist_ok=True);data=z.read(i);p.write_bytes(data);selected.append(dict(member=i.filename,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        need(len(selected)==136,'whole original SDK/raw case00 namespace')
        old=Path('/input/original/.github/scripts/native_current75_observation.py');need(sha(old)==lock['originalActor']['sha256'],'exact historical332 check_pair')
        baseline=load_module(old,'current75_native332_baseline');caught=None
        try:baseline.check_pair(cases[0],sdk,raw)
        except KeyError as ex:caught=ex.args
        need(caught==('recording_unavailable',),'exact original failure was not reproduced')
        fixed=core.check_pair(cases[0],sdk,raw);need(fixed['wholeIRPair']and fixed['wholeOriginsPair'],'fixed genuine pair')
        need(time.monotonic()-start<60,'genuine regression60s')
        dump(out/'regression.json',dict(status='LOCAL_GENUINE_FAILURE_AND_FIXED_PAIR_VERIFIED',originalFailure=list(caught),members=selected,originalWorkerRemainsFAILED=True,compilerExecuted=False,qualified=False,source69Issued=False))
        return
    if phase=='import':
        need(sha('/input/compiler.zip')==lock['compilerZIP']['sha256']and sha('/input/nix.tar.xz')==lock['nixBootstrap']['sha256'],'exact RO imported materials')
        need(os.getuid()==0 and not Path('/nix').exists()and not Path('/opt/nix-dist').exists(),'fresh private Nix namespace required')
        start=time.monotonic();deadline=start+180;env=dict(PATH='/usr/bin:/bin',HOME='/root',NIX_REMOTE='local')
        def command(label,argv,stdin=None):
            with(out/(label+'.stdout')).open('xb')as o,(out/(label+'.stderr')).open('xb')as e:
                with Path(stdin).open('rb')if stdin else open(os.devnull,'rb')as source:
                    r=subprocess.run(argv,stdin=source,stdout=o,stderr=e,env=env,timeout=max(.1,min(60,deadline-time.monotonic())))
            need(r.returncode==0 and time.monotonic()<deadline,'local material command '+label)
        dist=Path('/opt/nix-dist');dist.mkdir(parents=True)
        with tarfile.open('/input/nix.tar.xz')as t:t.extractall(dist,filter='fully_trusted')
        base=dist/'nix-2.34.4-aarch64-linux';Path('/nix').mkdir();shutil.copytree(base/'store','/nix/store',symlinks=True);Path('/etc/nix').mkdir(exist_ok=True);Path('/etc/nix/nix.conf').write_text('experimental-features = nix-command flakes\nbuild-users-group =\nsandbox = false\nsubstituters =\n')
        nix='/nix/store/72a5l69fiq4psyb3fpwkzfv6a5pwwvvd-nix-2.34.4/bin/nix';store=str(Path(nix).with_name('nix-store'));command('nix-load-db',[store,'--load-db'],base/'.reginfo')
        with zipfile.ZipFile('/input/compiler.zip')as z:
            need(sorted(z.namelist())==['closure.nar-export','manifest.json'],'exact producer ZIP roster')
            for i in z.infolist():need(not i.is_dir()and not i.flag_bits&1 and not stat.S_ISLNK(i.external_attr>>16),'ordinary producer ZIP')
            m=z.read('manifest.json');need(hashlib.sha256(m).hexdigest()==lock['producerManifestSHA256'],'manifest pin');manifest=json.loads(m);need(manifest==lock['producerManifest'],'whole actual producer manifest')
            with z.open('closure.nar-export')as f,Path('/opt/closure.nar-export').open('xb')as o:shutil.copyfileobj(f,o)
        need(Path('/opt/closure.nar-export').stat().st_size==lock['nar']['bytes']and sha('/opt/closure.nar-export')==lock['nar']['sha256']==manifest['archive_sha256'],'fresh NAR body')
        need(len(manifest['closure'])==11 and manifest['identity']['source_sha']==lock['supplier']['sourceHead']and manifest['identity']['run_id']==lock['supplier']['runID'],'historical supplier identity')
        command('plain-local-nar-import',[store,'--import'],'/opt/closure.nar-export');command('local-nar-verify',[store,'--verify-path',*manifest['closure']]);command('local-nar-info',[nix,'path-info','--json',*manifest['closure']])
        info=json.loads((out/'local-nar-info.stdout').read_bytes());need(set(info)==set(manifest['closure'])and all(info[p]['narHash']==h for p,h in manifest['closure'].items()),'actual11 NAR identities')
        for item in [lock['scheme'],lock['rustCLI']]:need(Path(item['path']).stat().st_size==item['bytes']and sha(item['path'])==item['sha256'],'actual fresh compiler binary')
        software={p:rows(Path(p))for p in manifest['closure']};dump(out/'software-before.json',software);dump(out/'local-material.json',dict(status='LOCAL_PLAIN_NAR_REUSE_UNQUALIFIED',supplier=lock['supplier'],source69=SOURCE69,nativeImporterCalled=False,createdSourceV2=False,qualified=False,scheme=lock['scheme'],manifest=manifest,seconds=time.monotonic()-start));need(time.monotonic()<deadline,'local material180s');return
    need(phase=='consume'and os.getuid()==501,'local unprivileged consumer')
    regression=json.loads((out/'regression.json').read_bytes());need(regression['status']=='LOCAL_GENUINE_FAILURE_AND_FIXED_PAIR_VERIFIED','regression first')
    start=time.monotonic();deadline=start+core.GLOBAL_SECONDS;steps=[];observed=[];error=None;status='FAILED';env=local_env();save,limits,run=core.consumer_io(out,env,deadline,steps)
    try:
        before=core.input_snapshot(cases,committed=False);save('inputs-before.json',before)
        bootstrap=min(deadline,start+120);fr=lock['localRustfmt'];need(fr['distributionToolchain']=='1.99.0','actual standalone1.99 formatter role');fmt=core.formatter_path(fr['path'].encode());need(fmt.stat().st_size==fr['bytes']and sha(fmt)==fr['sha256'],'actual local formatter body');env['PATH']=str(fmt.parent)+os.pathsep+env['PATH'];tool_before={str(p):dict(bytes=p.stat().st_size,sha256=sha(p),mode=p.stat().st_mode)for p in [Path(sys.executable).resolve(),fmt]};save('tools-before.json',tool_before)
        package=lock['producerManifest']['output'];scheme=package+'/bin/compactc-scheme'
        for label,exe in [('local-package-version',package+'/bin/compactc'),('local-scheme-version',scheme),('local-rustfmt-version',str(fmt))]:run(label,[exe,'--version'],20,bootstrap)
        core.phase_finished(bootstrap,'local-bootstrap120')
        core.observe_current75(cases,out,Path(package)/'bin/compactc',scheme,run,save,deadline,observed,steps)
        core.check_modern213(out,env,package,scheme,run,deadline)
        need(core.input_snapshot(cases,committed=False)==before,'local Source input drift');save('inputs-after.json',before)
        for path,r in tool_before.items():p=Path(path);need(p.stat().st_size==r['bytes']and sha(p)==r['sha256']and p.stat().st_mode==r['mode'],'local consumed tool drift')
        software=json.loads((out/'software-before.json').read_bytes());need(software=={p:rows(Path(p))for p in software},'actual11 software roots changed');save('software-after.json',software);limits();status='LOCAL_CURRENT75_AND_MODERN213_PASSED_UNQUALIFIED'
    except BaseException as ex:error=repr(ex)
    result=dict(schema='local-current75-replay/v1',status=status,error=error,qualified=False,source69Issued=False,source69=SOURCE69,observedCases=len(observed),compilerCommands=sum(s['label'].startswith(('sdk-','raw-'))for s in steps),modern213Reached=any(s['label']=='modern213'for s in steps),supplier=lock['supplier'],localPlatform='LinuxARM64 Docker + x86 binary emulation',nativeAuthCalled=False,createdSourceV2=False,seconds=time.monotonic()-start)
    need(core.seal_result(out,result,start)!='FAILED','local core consumer failed')


def main():
    ap=argparse.ArgumentParser(description=__doc__,epilog='Example: python3 -B .github/scripts/local_current75_observation.py --material-lock /path/fresh332-material.json --material-lock-sha256 SHA --output /outside-checkout/fresh-evidence. Add --case0-only for the retained genuine regression; default runs shared150 plus modern213. No GHA action is performed.');ap.add_argument('--material-lock',required=True,type=Path);ap.add_argument('--material-lock-sha256',required=True);ap.add_argument('--output',type=Path);ap.add_argument('--case0-only',action='store_true');ap.add_argument('--inside',choices=('regression','import','consume'));a=ap.parse_args()
    need(__debug__ and sha(a.material_lock)==a.material_lock_sha256,'exact nonoptimized material lock');lock=json.loads(a.material_lock.read_bytes())
    if a.inside:inside(lock,a.inside,a.case0_only);return
    supplier(lock);IMAGE=lock['image'];need(a.case0_only or isinstance(lock.get('localRustfmt'),dict),'local formatter identity is unbound; audit image/tool first');need(a.output is not None and a.output.is_absolute()and a.output.parent.resolve()==a.output.parent and not a.output.exists()and ROOT not in a.output.parents,'exclusive evidence outside checkout');need(shutil.disk_usage(a.output.parent).free>=int(52.75*GIB),'local startup52.75GiB/live50 floor')
    out=a.output;out.mkdir();started=time.monotonic();deadline=started+HOST_SECONDS;cid=None;error=None;stopped=False;steps=[];owner='compact-current75-local-'+hashlib.sha256(str(out).encode()).hexdigest()[:16]
    def size(live=False):
        total=0
        for path in out.rglob('*'):
            try:value=path.lstat()
            except FileNotFoundError:
                if live:continue # only active publication may transiently remove a name
                raise
            need(not stat.S_ISLNK(value.st_mode),'receipt alias')
            if stat.S_ISREG(value.st_mode):total+=value.st_size
        return total
    def call(label,argv,seconds=30,closure=False):
        stdout=out/(label+'.stdout');stderr=out/(label+'.stderr');began=time.monotonic();limit=seconds if closure else min(seconds,max(.1,deadline-began-40));reason=None
        child=None
        try:
            with stdout.open('xb')as o,stderr.open('xb')as e:
                child=subprocess.Popen([str(x)for x in argv],stdout=o,stderr=e,start_new_session=True);next_layer=time.monotonic()+5
                while child.poll()is None:
                    if time.monotonic()-began>=limit:reason='command/global deadline'
                    if stdout.stat().st_size+stderr.stat().st_size>64*1024**2 or size(True)>830*1024**2:reason='local receipt bound'
                    if not closure and shutil.disk_usage(out).free<50*GIB:reason='host live50GiB floor'
                    if cid and not closure and time.monotonic()>=next_layer:
                        probe=subprocess.run(['docker','inspect','--size','--format','{{.SizeRw}}',cid],capture_output=True,timeout=10)
                        if probe.returncode!=0 or not probe.stdout.strip().isdigit()or int(probe.stdout)>LAYER:reason='private layer1.5GiB bound or observer failure'
                        next_layer=time.monotonic()+5
                    if reason:break
                    time.sleep(.1)
        finally:
            if child is not None:
                try:os.killpg(child.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=5)
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
        steps.append(dict(label=label,argv=[str(x)for x in argv],exit=child.returncode,reason=reason,seconds=time.monotonic()-began));dump(out/'host-steps.json',steps);need(reason is None and child.returncode==0 and time.monotonic()-began<limit,'local step '+label)
    try:
        snapshot=source_rows(deadline);dump(out/'source-before.json',snapshot);need(sum(r['bytes']for r in snapshot)<=256*1024**2,'Source256MiB')
        with tarfile.open(out/'source.tar','x')as t:
            for r in snapshot:t.add(ROOT/r['path'],arcname=r['path'],recursive=False)
        need((out/'source.tar').stat().st_size<=256*1024**2 and source_rows(deadline)==snapshot,'Source snapshot changed/256MiB cap');head=host_git(deadline,'rev-parse','HEAD').decode().strip();dump(out/'local-source-context.json',dict(parentGitHead=head,trackedDirty=bool(host_git(deadline,'status','--porcelain','--untracked-files=no')),sourceSnapshotSHA256=sha(out/'source.tar'),qualified=False))
        original=host_git(deadline,'show',lock['originalActor']['sourceHead']+':.github/scripts/native_current75_observation.py');need(hashlib.sha256(original).hexdigest()==lock['originalActor']['sha256'],'baseline module object');(out/'original-native.py').write_bytes(original)
        absent=subprocess.run(['docker','inspect',owner],capture_output=True,timeout=20);need(absent.returncode==1 and any(x in absent.stderr.decode().casefold()for x in ['no such object','no such container']),'owner absence')
        call('image',['docker','image','inspect',IMAGE]);im=json.loads((out/'image.stdout').read_bytes())[0];need(im['Id']==IMAGE and im['Architecture']=='arm64'and im['Os']=='linux','fixed local image')
        mounts=[(str(ROOT),str(ROOT),True),(str(out),'/results',False),(str(a.material_lock),'/input/lock.json',True),(str(out/'original-native.py'),'/input/original/.github/scripts/native_current75_observation.py',True)]+[(lock[k]['path'],dst,True)for k,dst in [('compilerZIP','/input/compiler.zip'),('failureZIP','/input/failure.zip'),('nixBootstrap','/input/nix.tar.xz'),('ledgerTool','/input/resource_ledger.py')]]
        argv=['docker','create','--pull=never','--name',owner,'--label','codex.owner='+owner,'--label','codex.purpose=local-current75-feedback','--init','--network','none','--cpus','2','--memory','3g','--memory-swap','3g','--pids-limit','512','--security-opt','no-new-privileges']
        for src,dst,ro in mounts:argv+=['--mount','type=bind,src='+src+',dst='+dst+(',readonly'if ro else '')]
        argv+=[IMAGE,'sleep','1800'];call('create',argv);cid=(out/'create.stdout').read_text().strip();need(re.fullmatch('[a-f0-9]{64}',cid),'exact createdCID');dump(out/'ownership.json',dict(cid=cid,owner=owner,image=IMAGE,sourceReadonly=str(ROOT),evidence=str(out),privatePaths=['/scratch','/nix','/opt'],mounts=mounts));call('inspect-created',['docker','inspect',cid]);created=json.loads((out/'inspect-created.stdout').read_bytes())[0];hc=created['HostConfig'];need(created['Id']==cid and created['Image']==IMAGE and created['Config']['Labels']['codex.owner']==owner and hc['NetworkMode']=='none'and hc['Memory']==hc['MemorySwap']==3*GIB and hc['NanoCpus']==2*10**9 and hc['PidsLimit']==512 and hc['Init']and {m['Destination']:(m['Source'],m['RW'],m['Type'])for m in created['Mounts']}=={dst:(src,not ro,'bind')for src,dst,ro in mounts},'exact isolated local container');call('start',['docker','start',cid])
        call('setup',['docker','exec',cid,'sh','-ec','mkdir -p /scratch/home /scratch/tmp /results/outputs; chown -R 501:20 /scratch /results/outputs'])
        for i,path in enumerate(['/scratch','/nix','/opt']):call('ledger-'+str(i),['docker','exec',cid,'python3','-B','/input/resource_ledger.py','--owner',owner,'--ledger-dir','/results/iteration-resources','add','--kind','target','--path',path])
        inside_args=['python3','-B',str(Path(__file__).resolve()),'--material-lock','/input/lock.json','--material-lock-sha256',a.material_lock_sha256]
        call('genuine-regression',['docker','exec','--user','501:20',cid,*inside_args,'--inside','regression'],60)
        if not a.case0_only:
            call('plain-local-material',['docker','exec',cid,*inside_args,'--inside','import'],180)
            call('fixed-shared-consumers',['docker','exec','--user','501:20',cid,*inside_args,'--inside','consume'],1320)
        need(source_rows(deadline)==snapshot,'whole tracked Source drift');supplier(lock);dump(out/'source-after.json',snapshot)
    except BaseException as ex:error=repr(ex)
    finally:
        if cid:
            try:
                for i,path in enumerate(['/scratch','/nix','/opt']):call('ledger-defer-'+str(i),['docker','exec',cid,'python3','-B','/input/resource_ledger.py','--owner',owner,'--ledger-dir','/results/iteration-resources','defer','--path',path,'--reason','Stopped local feedback namespace retained for independent Data and exact owned cleanup'],20,True)
            except BaseException as ex:error=error or repr(ex)
            try:
                call('stop',['docker','stop','--time','5',cid],20,True);call('inspect-stopped',['docker','inspect','--size',cid],20,True);info=json.loads((out/'inspect-stopped.stdout').read_bytes())[0];need(info['Id']==cid and not info['State']['Running']and info['Config']['Labels']['codex.owner']==owner,'owned stoppedCID');stopped=True;need(info['SizeRw']<=LAYER,'private layer1.5GiB')
            except BaseException as ex:error=error or repr(ex)
        dump(out/'host-result.json',dict(schema='local-current75-replay-host/v1',status='PASSED_LOCAL_UNQUALIFIED'if error is None else'FAILED',error=error,cid=cid,owner=owner,image=IMAGE,actualStopped=stopped,case0Only=a.case0_only,qualified=False,source69Issued=False,seconds=time.monotonic()-started,cleanup='DEFERRED for independent Data/source/software/fullSDK custody then exact owned container/private paths cleanup; hostSource and all evidence preserved. No automatic retry.'))
        try:
            final_size=size(False);final_free=shutil.disk_usage(out).free;final_elapsed=time.monotonic()-started
            need(final_size<=832*1024**2 and final_free>=50*GIB and final_elapsed<HOST_SECONDS,'final host deadline/receipt/freefloor')
        except BaseException as ex:
            value=json.loads((out/'host-result.json').read_bytes());value.update(status='FAILED',error=error or repr(ex));dump(out/'host-result.json',value);error=value['error']
    need(error is None,'local replay failed; preserve exact stopped owned resources/evidence: '+str(error))


if __name__=='__main__':
    try:main()
    except (ValueError,OSError)as ex:
        print('local current75: '+str(ex),file=sys.stderr);raise SystemExit(1)
