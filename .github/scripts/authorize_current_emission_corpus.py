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
"""Root-delegated input-consistency authorizer, never a signer or qualifier.

A genuine Root-signed finite delegation is mandatory. Independently derive the
11-field authorization from actual native inputs; a preview is diagnostic only.
This caller writes only its owned evidence, never corpus metadata or sidecars.
"""
import sys
_boot=globals().get('__current75_bootstrap__')
if _boot is None or not _boot.isolated():
    raise SystemExit('use trusted native entry with python -I -S -B')
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
SELF='.github/scripts/authorize_current_emission_corpus.py'
KEY='.github/keys/ledger9-vector-source-signing.asc'
KEY_SHA='b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62'
SIGNER='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844'
PURPOSE='CURRENT75_BYTE_EQUALITY_INPUTS_HYDRATION_ONLY'
TOOLS={name:'/usr/bin/'+name for name in ('git','gpg','gpgv')}
CODE_PINS={'.github/scripts/current_emission_corpus_transport.py': {'bytes': 20717, 'path': '.github/scripts/current_emission_corpus_transport.py', 'sha256': 'ba457319515975a5f9853a99d04985ea9a8cc78eb04843b94c0e2f537302d279'}, '.github/scripts/current_emission_payload.py': {'bytes': 15722, 'path': '.github/scripts/current_emission_payload.py', 'sha256': '3fb8414523835c85c4d398c4f2a26bbe125667123d8bfc9dcb11498a558dcf63'}, '.github/scripts/stage_current_emission_ci.py': {'path': '.github/scripts/stage_current_emission_ci.py', 'bytes': 13622, 'sha256': '256a736a2d05accf38c24769fe4907e48e465d287fc58efd0a5cddca9c9cb64e'}, 'tools/compact-rust-backend/current_artifact_gate.py': {'bytes': 33315, 'path': 'tools/compact-rust-backend/current_artifact_gate.py', 'sha256': '4aa783f6eb1ab3243f5558959080859a27055ae6f4b1ca06d6384d97a9304480'}, 'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py': {'bytes': 23835, 'path': 'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py', 'sha256': '550a8d4743bfc8b1e392363745cba119d57e7eb65548059f75b90852f07a60d4'}, 'tools/compact-rust-backend/current_emission_derived_gate.py': {'path': 'tools/compact-rust-backend/current_emission_derived_gate.py', 'bytes': 49674, 'sha256': '36225a1d3798ce187dd51df961920d7f82ca4c1a35efb23a3f111e7d18a2531c'}, 'tools/compact-rust-backend/current_emission_gate.py': {'bytes': 14397, 'path': 'tools/compact-rust-backend/current_emission_gate.py', 'sha256': '9668370689e570c6e5e518bae954ab8ebd27eb471357ae8a5ce0c3a3db6b57d0'}, 'tools/compact-rust-backend/fixture_inventory.py': {'bytes': 27064, 'path': 'tools/compact-rust-backend/fixture_inventory.py', 'sha256': 'eb9eefaa24d70f371b6da678d5d0d8a37f9e30acc26bfc77ec4afb16050ab055'}, 'tools/compact-rust-backend/normal_unit_identity.py': {'bytes': 9157, 'path': 'tools/compact-rust-backend/normal_unit_identity.py', 'sha256': '354dea171bebd9bd920d938313b21460f5d6c648f9c397dc0ab9d471e59fb15e'}, 'tools/compact-rust-backend/source_consumer_gate.py': {'bytes': 8948, 'path': 'tools/compact-rust-backend/source_consumer_gate.py', 'sha256': 'e6f28cb3f8cf336a63ed9184cef003b0d088d488d2c1721bd3ddfa6613924a77'}}
NOT_QUALIFIED=['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE']

def require(value,message):
    if not value:raise ValueError(message)
def sha(body):return hashlib.sha256(body).hexdigest()
def data(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()

def tools():
    result={}
    for name,path in TOOLS.items():
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            first=os.fstat(fd);require(stat.S_ISREG(first.st_mode) and first.st_uid==0
                and first.st_nlink==1 and not first.st_mode&0o022 and 0<first.st_size<=16*1024**2,'literal root-owned system tool required')
            raw=bytearray()
            while len(raw)<=16*1024**2:
                part=os.read(fd,1048576)
                if not part:break
                raw.extend(part)
            last=os.fstat(fd);named=os.stat(path,follow_symlinks=False)
            stamp=lambda s:[s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
            require(stamp(first)==stamp(last)==stamp(named) and len(raw)==first.st_size,'system tool rebound')
            result[name]=dict(path=path,sha256=sha(raw),seal=stamp(last),trust='ROOT_OWNED_LITERAL_SYSTEM_TOOL')
        finally:os.close(fd)
    return result

def verify_policy(t,home,key,body,signature):
    require(0<len(body)<=65536 and 0<len(signature)<=65536,'bounded detached delegation required')
    inputs={'key.asc':key,'policy.json':body,'policy.json.asc':signature}
    for name,raw in inputs.items():t.write(home,name,raw,set(inputs))
    env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','HOME':str(home.path)}
    converted=subprocess.run([TOOLS['gpg'],'--no-options','--batch','--no-autostart','--homedir',str(home.path),
        '--no-auto-key-retrieve','--auto-key-locate','clear','--output','-','--dearmor',str(home.path/'key.asc')],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    for name,raw in [('dearmor.stdout',converted.stdout),('dearmor.stderr',converted.stderr)]:t.write(home,name,raw,{'dearmor.stdout','dearmor.stderr'})
    require(converted.returncode==0 and 0<len(converted.stdout)<=65536,'delegation public key dearmor failed')
    t.write(home,'public-keyring.gpg',converted.stdout,{'public-keyring.gpg'})
    checked=subprocess.run([TOOLS['gpgv'],'--homedir',str(home.path),'--keyring',str(home.path/'public-keyring.gpg'),
        '--status-fd','1',str(home.path/'policy.json.asc'),str(home.path/'policy.json')],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    for name,raw in [('verify.stdout',checked.stdout),('verify.stderr',checked.stderr)]:t.write(home,name,raw,{'verify.stdout','verify.stderr'})
    require(checked.returncode==0 and ('[GNUPG:] VALIDSIG '+SIGNER+' ').encode() in checked.stdout,'actual Root delegation signature required')
    for name in (*inputs,'public-keyring.gpg'):home.read(name,home.files[name])
    return dict(policySHA256=sha(body),signatureSHA256=sha(signature),statusSHA256=sha(checked.stdout),
        verificationMethod='GPGV_EXACT_PINNED_PUBLIC_KEYRING',fingerprint=SIGNER,keySHA256=KEY_SHA)

def policy_contract(policy,key,pinned,env):
    require(set(policy)=={'schema','purpose','caller','code','repository','workflow','events','inputs','systemTools','source69SHA256','key','authorizedActions','notQualifiedFor','bootstrap','python'}
        and policy['schema']=='root-delegated-current75-hydration-policy/v1' and policy['purpose']==PURPOSE
        and policy['authorizedActions']==['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS'] and policy['notQualifiedFor']==NOT_QUALIFIED,
        'finite explicit input-only Root delegation required')
    require(policy['source69SHA256']==_boot.transport().epoch.SOURCE69
        and set(policy['inputs'])=={'channel','index','template','recipe','sidecar','qualification','signature'},
        'fixed Source69/delegated input roles required')
    require(policy['bootstrap']==_boot.entry_pin and policy['python']==_boot.python_contract(),
        'Root-admitted isolated Python/bootstrap contract differs')
    require(policy['key']==dict(path=KEY,bytes=len(key),sha256=KEY_SHA,fingerprint=SIGNER),'delegation key identity differs')
    require(policy['caller']['path']==SELF and sha(pinned(policy['caller']))==policy['caller']['sha256']
        and policy['code']==CODE_PINS and policy['systemTools']==TOOLS,'delegation caller/code/tool roles differ')
    for pin in CODE_PINS.values():pinned(pin)
    workflow=policy['workflow'];require(set(workflow)=={'path','bytes','sha256','job'}
        and workflow['path']=='.github/workflows/build-compiler.yml' and workflow['job']=='fixture-freshness','fixed delegated workflow/job required')
    pinned({k:workflow[k] for k in ('path','bytes','sha256')})
    require(isinstance(policy['events'],list) and policy['events'] and len(set(policy['events']))==len(policy['events'])
        and set(policy['events'])<={'pull_request','schedule','workflow_dispatch'},'finite allowed event classes required')
    require(env.get('GITHUB_REPOSITORY')==policy['repository'] and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',policy['repository'])
        and env.get('GITHUB_JOB')==workflow['job'] and env.get('GITHUB_EVENT_NAME') in policy['events']
        and env.get('GITHUB_WORKFLOW_REF')==policy['repository']+'/'+workflow['path']+'@'+env.get('GITHUB_REF',''), 'actual delegated runner context differs')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('policy','policy-signature','source-sha','context','evidence-root'):ap.add_argument('--'+name,required=True)
    ap.add_argument('--preview',help='optional external preview diagnostic; never authority')
    args=ap.parse_args()
    require(sys.platform=='linux' and platform.machine()=='x86_64','genuine native Linuxx86 caller only')
    env=dict(os.environ);require(env.get('GITHUB_ACTIONS')=='true','delegated GitHub job required')
    before_tools=tools();os.environ['PATH']='/usr/bin:/bin'
    _boot.check()
    t=_boot.transport()
    root=t.payload.Root(ROOT);e=t.payload.Root(args.evidence_root);old=None;homes=[]
    try:
        require(e.path!=root.path and not e.path.is_relative_to(root.path) and not root.path.is_relative_to(e.path)
            and t.identity(e)[2]==os.getuid() and stat.S_IMODE(os.fstat(e.fd).st_mode)==0o700 and not list(e.path.iterdir()),'fresh disjoint owned evidence700 required')
        def home(name):
            e.check();os.mkdir(name,0o700,dir_fd=e.fd);h=t.payload.Root(e.path/name);homes.append(h)
            require(t.identity(h)[2]==os.getuid() and stat.S_IMODE(os.fstat(h.fd).st_mode)==0o700 and not list(h.path.iterdir()),'fresh held GPG home required');e.check();return h
        observed={}
        def read(name):
            body,seal=root.read(name,observed.get(name));observed[name]=seal;return body
        def pinned(pin):
            require(isinstance(pin,dict) and set(pin)=={'path','bytes','sha256'},'whole delegated input pin required')
            body=read(pin['path']);require(len(body)==pin['bytes'] and sha(body)==pin['sha256'],'delegated input body differs');return body
        key=read(KEY);require(sha(key)==KEY_SHA,'fixed public key differs')
        p_raw=read(args.policy);p_sig=read(args.policy_signature)
        delegation=verify_policy(t,home('delegation-gpg'),key,p_raw,p_sig)
        def unique_policy(pairs):
            value={}
            for k,v in pairs:
                require(k not in value,'duplicate delegation field');value[k]=v
            return value
        policy=json.loads(p_raw,object_pairs_hook=unique_policy)
        policy_contract(policy,key,pinned,env)
        context=t.native.context_value(args.context,args.source_sha)
        require(context['repository']==policy['repository'] and context['source_sha']==env.get('GITHUB_SHA')
            and context['run_id']==env.get('GITHUB_RUN_ID') and context['run_attempt']==env.get('GITHUB_RUN_ATTEMPT'),'independent current-run issuer fields differ')
        def git(*argv):
            git_env=dict(PATH='/usr/bin:/bin',LANG='C',LC_ALL='C',HOME=str(e.path),GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_SYSTEM='/dev/null',GIT_CONFIG_NOSYSTEM='1')
            return subprocess.run([TOOLS['git'],'--no-optional-locks','-c','core.fsmonitor=false',*argv],cwd=ROOT,env=git_env,check=True,stdout=subprocess.PIPE,timeout=30).stdout
        require(git('rev-parse','HEAD').decode().strip()==context['source_sha'],'actual checkout issuer differs')
        dirty=git('diff','--no-ext-diff','--no-textconv','--name-only','HEAD').decode().splitlines()
        require(set(dirty)<={t.payload.SIDECAR},'tracked Source changed outside old derived sidecar')
        inputs=policy['inputs'];require(set(inputs)=={'channel','index','template','recipe','sidecar','qualification','signature'},'exact delegated input roles required')
        contents={name:pinned(pin) for name,pin in inputs.items()}
        require(sha(contents['channel'])==t.CHANNEL_SHA256 and sha(contents['index'])==t.FINAL_INDEX_SHA
            and sha(contents['template'])==t.TEMPLATE_SHA and sha(contents['recipe'])==t.RECIPE_SHA
            and sha(contents['sidecar'])==t.SIDECAR_SHA and sha(contents['qualification'])==t.QUALIFICATION_SHA
            and sha(contents['signature'])==t.SIGNATURE_SHA,'delegated finite transport pins differ')
        channel=json.loads(contents['channel']);require(channel['indexSHA256']==t.FINAL_INDEX_SHA and channel['qualificationSHA256']==t.QUALIFICATION_SHA
            and channel['signatureSHA256']==t.SIGNATURE_SHA and channel['keySHA256']==KEY_SHA and channel['fingerprint']==SIGNER,'signed policy/channel join differs')
        rows=t.qualified_index(contents['index'],channel)
        allowed=set(rows)-{t.SIDECAR}
        for name in allowed:
            require(len(read(name))==rows[name]['bytes'] and sha(read(name))==rows[name]['sha256'],'installed49 corpus pin differs')
        require(root.namespace(t.PREFIX)[0]==allowed and sha(read(t.SIDECAR))==t.EMPTY_SHA,'exact48 namespace/empty sidecar required')
        request=json.loads(contents['recipe'])['qualificationPayload'];q_verification=t.verify_qualification(
            argparse.Namespace(key=str(ROOT/KEY),gpg_home=str(home('qualification-gpg').path)),contents['qualification'],contents['signature'],request)
        stage=read(t.native.STAGE);repro=read(t.native.REPRODUCTION);r=json.loads(repro)
        require(r['schema']==t.epoch.history.NIX_SOURCE_REPRODUCTION,'real native Source-v2 required')
        capture=json.loads(read(t.epoch.history.NIX_SOURCE))
        require(git('rev-parse','HEAD^{tree}').decode().strip()==r['compilerBuildTree']==capture['sourceTree'],'actual current Git tree differs')
        source=json.loads(read(t.PREFIX+'source69.json'))
        require(policy['source69SHA256']==t.epoch.SOURCE69 and sha(t.epoch.canonical(source['rows']))==policy['source69SHA256']
            and source['rows']==r['compilerSource'],'frozen8a/current producer Source69 differs')
        old=t.epoch.history.load_bindings(ROOT,t.native.STAGE,sha(stage),str(ROOT/t.epoch.history.NIX_FORWARDER),
            reproduction_path=t.native.REPRODUCTION,reproduction_sha256=sha(repro),compiler_import_context=context)
        require(len(old)==75,'complete old75 prerequisite required')
        admission=json.loads(contents['template']);require(admission['rootIdentity'] is None and admission['historyAdmission'] is None
            and admission['qualification']=={'receipt':None,'signature':None},'only unbound reviewed template may hydrate')
        admission['rootIdentity']=t.identity(root);admission['historyAdmission']=t.pin(t.native.STAGE,stage)
        admission['qualification']={'receipt':t.pin(t.PREFIX+'qualification.json',contents['qualification']),'signature':t.pin(t.PREFIX+'qualification.json.asc',contents['signature'])}
        a=t.data(admission);r_body=t.data(dict(schema=t.epoch.REPRO_SCHEMA,epochAdmissionSHA256=sha(a),historyReproduction=t.pin(t.native.REPRODUCTION,repro),context=context))
        authorization=dict(schema='root-authorized-current75-corpus-hydration/v1',purpose='CURRENT75_BYTE_EQUALITY_INPUTS',
            rootIdentity=t.identity(root),portableIndexSHA256=channel['indexSHA256'],qualificationVerification=q_verification,
            admissionSHA256=sha(a),reproductionSHA256=sha(r_body),sidecarSHA256=t.SIDECAR_SHA,
            qualificationSHA256=sha(contents['qualification']),signatureSHA256=sha(contents['signature']),context=context)
        if args.preview:
            preview=json.loads(t.external(args.preview));require(preview['requiredExternalRootAuthorization']==authorization,'diagnostic preview differs from independent derivation')
        require(not os.path.lexists(ROOT/t.epoch.ADMISSION) and not os.path.lexists(ROOT/t.epoch.REPRODUCTION),'one-use runtime admissions already exist')
        t.epoch.history.finish_batch(old);old=None
        for name,seal in observed.items():root.read(name,seal)
        require(git('rev-parse','HEAD').decode().strip()==context['source_sha']
            and git('rev-parse','HEAD^{tree}').decode().strip()==r['compilerBuildTree']
            and set(git('diff','--no-ext-diff','--no-textconv','--name-only','HEAD').decode().splitlines())<={t.payload.SIDECAR},
            'issuer Git state changed during delegated derivation')
        require(tools()==before_tools,'system tools changed during delegated derivation')
        _boot.check()
        auth=t.write(e,'authorization.json',t.data(authorization),{'authorization.json'})
        receipt=dict(schema='root-delegated-current75-hydration-caller-receipt/v1',delegation=delegation,context=context,
            callerSHA256=policy['caller']['sha256'],helperSHA256=CODE_PINS['.github/scripts/current_emission_corpus_transport.py']['sha256'],
            authorization=auth,tools=before_tools,qualified=False,sidecarActivated=False,scope='DELEGATED_INPUT_CONSISTENCY_AUTHORIZATION_ONLY')
        t.write(e,'caller-receipt.json',t.data(receipt),{'caller-receipt.json'})
        e.read('authorization.json',e.files['authorization.json']);e.read('caller-receipt.json',e.files['caller-receipt.json']);root.check();e.check();t.tick(e)
        _boot.check()
        print(json.dumps(dict(authorization=dict(auth,path=str(e.path/'authorization.json')),receipt=str(e.path/'caller-receipt.json'),qualified=False)));return 0
    finally:
        try:
            if old is not None:t.epoch.history.finish_batch(old)
        finally:
            for h in reversed(homes):h.close()
            root.close();e.close()

def verify_hydration_launch(policy_path,signature_path,evidence_path):
    """Repeat actual delegation/Python/code/runner checks for the second entry."""
    _boot.check();t=_boot.transport();env=dict(os.environ)
    require(env.get('GITHUB_ACTIONS')=='true','delegated GitHub job required')
    before=tools();os.environ['PATH']='/usr/bin:/bin'
    root=t.payload.Root(ROOT);e=t.payload.Root(evidence_path);home=None;observed={}
    try:
        require(not e.path.is_relative_to(root.path) and not root.path.is_relative_to(e.path)
            and t.identity(e)[2]==os.getuid() and stat.S_IMODE(os.fstat(e.fd).st_mode)==0o700 and not list(e.path.iterdir()),'fresh disjoint hydration-launch evidence700 required')
        def read(name):
            raw,seal=root.read(name,observed.get(name));observed[name]=seal;return raw
        def pinned(pin):
            require(isinstance(pin,dict) and set(pin)=={'path','bytes','sha256'},'whole delegated input pin required')
            raw=read(pin['path']);require(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'delegated input body differs');return raw
        key=read(KEY);require(sha(key)==KEY_SHA,'fixed public key differs')
        raw=read(policy_path);signature=read(signature_path)
        os.mkdir('delegation-gpg',0o700,dir_fd=e.fd);e.check();home=t.payload.Root(e.path/'delegation-gpg')
        require(t.identity(home)[2]==os.getuid() and stat.S_IMODE(os.fstat(home.fd).st_mode)==0o700,'fresh owned public verifier home required')
        verification=verify_policy(t,home,key,raw,signature)
        def unique(pairs):
            value={}
            for k,v in pairs:require(k not in value,'duplicate delegation field');value[k]=v
            return value
        policy=json.loads(raw,object_pairs_hook=unique);policy_contract(policy,key,pinned,env)
        for pin in policy['inputs'].values():pinned(pin)
        for name,seal in observed.items():root.read(name,seal)
        require(tools()==before,'hydration-launch tools changed');_boot.check()
        t.write(e,'launch-verification.json',t.data(dict(delegation=verification,qualified=False,
            scope='DELEGATED_ENTRY_AND_PYTHON_CONTRACT_ONLY_NOT_AUTHORIZATION_DERIVATION')),{'launch-verification.json'})
        e.read('launch-verification.json',e.files['launch-verification.json']);e.check();root.check()
    finally:
        if home is not None:home.close()
        root.close();e.close()

if __name__=='__main__':raise SystemExit(main())
