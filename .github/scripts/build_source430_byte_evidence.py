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

"""Build UNARMED Source430 byte-input evidence; never sign, issue or activate.

`evidence` preserves the closed local seven-consumer inputs and distinguishes
archived native provenance from execution. `invocation-template` additionally
requires a fresh actual native same-run Root/import, validated by the unchanged
historical reader. Neither command changes a sidecar, policy, reader or route.
"""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tarfile
import time
import zipfile

ROOT=Path(__file__).resolve().parents[2]
TOOLS='tools/compact-rust-backend/'
PREFIX=TOOLS+'tests/current-emission-corpus-source430/'
REFERENCE_HEAD='59c73b6b357ba9cfdd2b3682491e1762be00449b'
CAPTURE_HEAD='611e3b68e615210e40a28baf75c5b1b23a6eda2d'
EXECUTION_HEAD=VERIFIER_HEAD='34ba2c7023dcd7d7b70c91668c4f0e0dfa20e5e9'
SOURCE69='430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8'
SCHEME='fc8c1bb86086be1f2aa63200f3b7eb9ad4745540743d8122aa6965b6979f8c6e'
ARCHIVED_RUN='49183513763'
HASHES=dict(seven='0c59f7314b0fee8929817e3b98674274cf3db0c383e6e80ce2688494766d2bc8',
 cleanup='0a8f0b0136601ca6f0c85db8845aadfca4b48768a73c68352cd9cbc7a3d799ae',
 readback='c49230085d25a060dd7fd432404313141614c600d162dde0c717c4dbd81e99da',
 formatter='b1567e1224c9d9270b51120267752728060081a944b435383a47716867f62111',
 native='de51d5a874ce1f261261ab40ca9978dbbc17c278cf6105037dcada7a8bf48edb')
SEVEN_SCHEMA='independent-original7-compiled-consumers-data-review/v1'
SEVEN_VERDICT='ACCEPT_LOCAL_ORIGINAL_SEVEN_COMPILED_CONSUMERS_DATA_ONLY'
CLEANUP_SCHEMA='exact-owned-fc8-original-seven-cleanup/v1'
READBACK_SCHEMA='independent-fc8-original-seven-owned-cleanup-readback/v1'
READBACK_VERDICT='ACCEPT_EXACT_FC8_ORIGINAL_SEVEN_CLEANUP_READBACK_ONLY'
FORMAT_SCHEMA='independent-captured-current75-host-docker-format-oracle-data-review/v1'
FORMAT_VERDICT='ACCEPT_LOCAL_CAPTURED_NATIVE_FC8_CURRENT75_FORMAT_ORACLE_HOST_AND_DOCKER_DATA_ONLY'
NATIVE_SCHEMA='independent-native-current75-artifact-data-review/v1'
NATIVE_VERDICT='ACCEPT_NATIVE_CURRENT75_150_AND_ORIGINAL_MODERN213_DATA_ONLY'
WRAPPER_SCHEMA='compact-source430-seven-consumer-audit/v2'
TEST_NAMES={
 'owned_calls':['owned_internal_interfaces_preserve_nested_argument_order_and_alias_reuse',
 'every_callback_failure_preserves_source_prefix_and_branch_skipping',
 'owned_helper_assertion_runs_after_its_callback_and_is_skipped_with_branch'],
 'owned_values':['tests::generated_pure_owned_interfaces_roundtrip_nonempty_payloads',
 'owned_locals_defaults_branches_and_reuse_preserve_public_and_witness_order',
 'pure_aggregate_coercions_and_repeated_vector_arguments_match_reference',
 'pure_and_witness_failure_preserve_observed_prefix_write']}
EXCLUDED=['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE','FULL_DEFAULT_NIX_SUITE']
MAX_OUTPUT=128*1024**2

def need(ok,message):
    if not ok:raise ValueError(message)

def canonical(value):return (json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
def digest(body):return hashlib.sha256(body).hexdigest()
def relative(name):
    need(type(name)is str and name and '\\'not in name and not name.startswith('/')
        and all(p not in ('','.','..')for p in name.split('/')),'canonical relative path required')
    return name

def physical_open(path):
    path=Path(path).absolute();need(path.resolve(strict=True)==path,'aliased input path')
    parent=os.open('/',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in path.parts[1:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
            os.close(parent);parent=child
        fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent)
    finally:os.close(parent)
    return path,fd

def file_ref(path):
    path,fd=physical_open(path)
    def state(st):return (st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid,st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    with os.fdopen(fd,'rb')as f:
        before=os.fstat(f.fileno());need(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and before.st_size<=256*1024**2,'bounded ordinary single-link input')
        hs=hashlib.file_digest(f,'sha256').hexdigest()
        need(state(os.fstat(f.fileno()))==state(before)==state(path.lstat()),'input changed while hashing')
    return dict(path=str(path),bytes=before.st_size,sha256=hs)

def read_pin(pin,body=True):
    need(type(pin)is dict and set(pin)=={'path','bytes','sha256'}and type(pin['bytes'])is int
        and 0<=pin['bytes']<=256*1024**2 and re.fullmatch('[0-9a-f]{64}',pin['sha256'])is not None,'complete physical pin required')
    need(file_ref(pin['path'])==pin,'whole input pin differs')
    if not body:return None
    need(pin['bytes']<=32*1024**2,'metadata body32MiB bound')
    path,fd=physical_open(pin['path'])
    with os.fdopen(fd,'rb')as f:raw=f.read(32*1024**2+1)
    need(len(raw)==pin['bytes']and digest(raw)==pin['sha256']and file_ref(path)==pin,'input changed while reading');return raw

def evidence_contract(seven,cleanup,readback,formatter,native):
    need(seven['schema']==SEVEN_SCHEMA and seven['verdict']==SEVEN_VERDICT and seven['findings']==[],'actual original7 Data scope')
    need(seven['sourceHead']==EXECUTION_HEAD and seven['captureProducerHead']==CAPTURE_HEAD
        and seven['nativeCaptureScheme']==SCHEME,'execution and capture heads must stay separate')
    need(seven['source69']==SOURCE69 and seven['source69Issued']is False,'Source430 input domain, not issuance')
    need(all(seven[k]is False for k in ('qualified','nativeCapture','current52Activated','compactCompilerInvoked','keysOrProofs')),'local7 cannot grant native/proof/arming')
    need((seven['testsPassed'],seven['testsFailed'],seven['testsIgnored'],seven['testsFiltered'])==(7,0,0,0)
        and sorted(seven['actualTestNames'])==sorted(sum(TEST_NAMES.values(),[])),'all seven original tests without skips required')
    need((seven['normalBuildCrates'],seven['normalRlibsRetained'],seven['normalRmetaRetained'],seven['testELFsRetained'])==(2,2,2,4)
        and seven['sourceGuardPrerequisites72']is True and all(seven[k]is True for k in ('twoActualMetadataDomains',
        'rootLockExternalIdentitiesChecksumsExact','sourceAndSoftwareBeforeAfterExact','unchangedOriginalTestsFixturesSupportAndManifests')),'complete normal/test/Source/dependency custody required')
    need(cleanup['schema']==CLEANUP_SCHEMA and cleanup['status']=='COMPLETE'
        and cleanup['acceptedDataReviewSHA256']==HASHES['seven'] and cleanup['cid']==seven['cid']and cleanup['owner']==seven['owner']
        and all(cleanup[k]is True for k in ('exactCIDAbsent','targetDeleted','outputsDeleted','originalEvidencePreserved'))
        and cleanup['ledgerAfter']==[],'direct cleanup must accept earlier seven Data, no hash cycle')
    need(readback['schema']==READBACK_SCHEMA and readback['verdict']==READBACK_VERDICT
        and readback['cleanupReceipt']['sha256']==HASHES['cleanup']and readback['acceptedDataReview']['sha256']==HASHES['seven']
        and readback['cid']==seven['cid']and readback['owner']==seven['owner']
        and readback['exactCIDAbsent']is True and readback['linkedLedgerAfter']==[],'independent cleanup readback required')
    need(formatter['schema']==FORMAT_SCHEMA and formatter['verdict']==FORMAT_VERDICT and formatter['verifierHead']==VERIFIER_HEAD
        and formatter['source69']==SOURCE69 and formatter['source69Issued']is False and formatter['qualified']is False,'actual formatter verifier role required')
    need(set(formatter['executions'])=={'host','docker'}and all(x['wholeRustMatches']==75 and x['wholeCurrentProgramMatches']==67
        and x['completeOrdinals']==list(range(75))for x in formatter['executions'].values()),'whole75/67 formatting prerequisites')
    need(native['schema']==NATIVE_SCHEMA and native['verdict']==NATIVE_VERDICT and native['sourceHead']==CAPTURE_HEAD
        and native['source69']==SOURCE69 and native['source69Issued']is False and native['qualified']is False
        and native['runID']==ARCHIVED_RUN and native['runAttempt']==1
        and native['actualProducerAndMaterial']['actualNewScheme']['sha256']==SCHEME,'genuine archived nativefc8 capture role required')
    return dict(referenceCaptureHead=REFERENCE_HEAD,captureProducerHead=CAPTURE_HEAD,captureSchemeSHA256=SCHEME,
                consumerExecutionHead=EXECUTION_HEAD,formatterVerifierHead=VERIFIER_HEAD)

def portable_pin(path,body):return dict(path=PREFIX+'evidence/'+relative(path),bytes=len(body),sha256=digest(body))
def policy_descriptor(runtime_pin):
    need(type(runtime_pin)is dict and set(runtime_pin)=={'path','bytes','sha256'}and runtime_pin['path']==PREFIX+'evidence/runtime-wrapper.UNARMED.json'
        and type(runtime_pin['bytes'])is int and runtime_pin['bytes']>0 and re.fullmatch('[0-9a-f]{64}',runtime_pin['sha256'])is not None,'actual non-null wrapper pin required')
    return dict(schema='root-source430-byte-input-policy-descriptor/v1',armed=False,issued=False,signed=False,
        source69=SOURCE69,source69Issued=False,qualified=False,qualifiedFor=['CURRENT75_BYTE_EQUALITY_INPUTS'],notQualifiedFor=EXCLUDED,
        runtimeWrapper=runtime_pin,roles=dict(referenceCaptureHead=REFERENCE_HEAD,captureProducerHead=CAPTURE_HEAD,
        captureSchemeSHA256=SCHEME,consumerExecutionHead=EXECUTION_HEAD,formatterVerifierHead=VERIFIER_HEAD),
        requiredBeforeInvocation=['FRESH_CURRENT_NATIVE_SOURCE_V2_AND_IMPORT_CONTEXT',
        'SEPARATE_SOURCE_REVIEWED_READER_ADAPTER','EXTERNAL_ROOT_POLICY_SIGNATURE_AND_ISSUANCE'],
        existingReaderAndFourNullActivationPinsUnchanged=True)

def tar_members(archive):
    result={};total=0
    for m in archive:
        name=m.name.removeprefix('./')
        if name in ('','.'):need(m.isdir(),'tar root must be directory');continue
        relative(name);need(name not in result and (m.isfile()or m.isdir()),'tar duplicate/alias/special member refused')
        total+=m.size;need(total<=256*1024**2 and len(result)<20000,'bounded tar closure')
        result[name]=m
    return result

def build_evidence(args):
    start=time.monotonic();inputs={};objects={};watched={};input_bodies={}
    def fetch(pin,body=True):
        raw=read_pin(pin,body);watched[pin['path']]=pin;return raw
    for key in HASHES:
        pin=file_ref(getattr(args,key));need(pin['sha256']==HASHES[key],'wrong closed '+key+' input')
        raw=fetch(pin);input_bodies[key]=raw;objects[key]=json.loads(raw);inputs[key]=pin
    roles=evidence_contract(*(objects[k]for k in ('seven','cleanup','readback','formatter','native')))
    seven=objects['seven'];formatter=objects['formatter'];out=args.output.absolute()
    need(not out.exists()and out.parent.resolve(strict=True)==out.parent,'fresh physical output required')
    need(shutil.disk_usage(out.parent).free>=int(30.25*1024**3),'startup30.25GiB for bounded128MiB evidence')
    # Validate all original input objects before creating output; partial evidence survives later failures.
    census_body=fetch(seven['artifactCensus']);census=json.loads(census_body);need(len(census)==8,'exact eight retained artifacts')
    fetch(seven['wholeOutputs'],False);source_binding=json.loads(fetch(seven['sourceBinding']))
    fetch(source_binding['archive'],False);lock_census_body=fetch(seven['privateReconciledLockWholeBodiesRetained']);private_locks=json.loads(lock_census_body)
    selected=seven['freshFormattedSourceAndIRBinding']['selectedOriginal7'];need(selected==formatter['selectedOriginal7'],'compiled/formatter input joins')
    source_zip=selected['owned_calls']['nativeIR']['archive'];need(source_zip==selected['owned_values']['nativeIR']['archive'],'one actual capture archive');fetch(source_zip,False)
    out.mkdir();index=[];total=0
    def tick():
        need(time.monotonic()-start<120 and total<=MAX_OUTPUT and shutil.disk_usage(out).free>=30*1024**3,'evidence120s/128MiB/live30 bounds')
    def save(name,body):
        nonlocal total
        relative(name);need(total+len(body)<=MAX_OUTPUT,'bounded evidence128MiB')
        p=out/PREFIX/'evidence'/name;need(not p.exists(),'evidence destination exists');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
        total+=len(body);pin=portable_pin(name,body);index.append(pin);tick();return pin
    def save_file(name,pin):
        nonlocal total
        relative(name);p=out/PREFIX/'evidence'/name;need(not p.exists(),'evidence destination exists');p.parent.mkdir(parents=True,exist_ok=True)
        hs=hashlib.sha256();count=0;source_path,fd=physical_open(pin['path'])
        def state(st):return (st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid,st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
        with os.fdopen(fd,'rb')as src,p.open('xb')as dst:
            before=os.fstat(src.fileno())
            need(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and before.st_size==pin['bytes']
                and state(before)==state(source_path.lstat()),'ordinary single-link stable copy source required')
            while True:
                body=src.read(min(1024**2,pin['bytes']-count+1))
                if not body:break
                need(count+len(body)<=pin['bytes']and total+len(body)<=MAX_OUTPUT,'bounded evidence128MiB')
                dst.write(body);hs.update(body);count+=len(body);total+=len(body);tick()
            need(state(os.fstat(src.fileno()))==state(before)==state(source_path.lstat()),'copy source changed during stream')
        need((count,hs.hexdigest())==(pin['bytes'],pin['sha256']),'copied whole archive differs')
        result=dict(path=PREFIX+'evidence/'+name,bytes=count,sha256=hs.hexdigest());index.append(result);return result
    reviews={k:save('reviews/'+k+'.json',input_bodies[k])for k,v in inputs.items()}
    lock_census=save('private-lock-census.json',lock_census_body)
    normal=[];tests=[];sources=[];lock_pins=[]
    with tarfile.open(seven['wholeOutputs']['path'])as outputs,tarfile.open(source_binding['archive']['path'])as source,zipfile.ZipFile(source_zip['path'])as native:
        om=tar_members(outputs);sm=tar_members(source)
        invbody=outputs.extractfile(om['outputs/dependency-custody/inventory.json']).read();inventory=json.loads(invbody)
        need(inventory['rawDepfiles']==337 and inventory['fingerprintFiles']==734 and len(inventory['physicalPrerequisites'])==4652,'actual final dependency census')
        dependency=save('dependency-custody.json',invbody)
        artifact_census=save('artifact-census.json',census_body)
        # Preserve the exact qualified archive, not a reconstruction; it binds all raw .d/fingerprint bodies.
        whole_archive=save_file('original7-sdk-outputs.tar',seven['wholeOutputs'])
        for row in census:
            member=row['retained'].removeprefix('/scratch/');need(member.startswith('outputs/artifacts/'),'retained artifact role')
            body=outputs.extractfile(om[member]).read();need((len(body),digest(body))==(row['bytes'],row['sha256']),'artifact whole body differs')
            pin=save(member.removeprefix('outputs/'),body)
            if row['kind']=='ELF':need(body[:6]==b'\x7fELF\x02\x01'and int.from_bytes(body[18:20],'little')==183,'localAArch64 test ELF required');tests.append(pin)
            else:need(row['kind']in ('rlib','rmeta'),'normal artifact kind');normal.append(pin)
        need(len(normal)==len(tests)==4,'normal/test artifact census')
        generated={}
        for key in TEST_NAMES:
            s=selected[key];base='tools/compact-rust-backend/current-consumers/'+key.replace('_','-')+'/'
            generated[base+'current/current_generated.rs']=fetch(s['dockerRust'])
            ir=s['nativeIR'];body=native.read(ir['member']);need((len(body),digest(body))==(ir['bytes'],ir['sha256']),'native IR body');generated[base+'current/compact-rust-ir.json']=body
        for row in private_locks:
            body=fetch(dict(path=row['retained'],bytes=row['bytes'],sha256=row['sha256']));generated[row['original'].removeprefix('/scratch/source/')]=body
            lock_pins.append(save('locks/'+row['family']+'-Cargo.lock',body))
        root_lock=save('locks/root-Cargo.lock',source.extractfile(sm['Cargo.lock']).read())
        local={p.removeprefix('/scratch/source/'):v for p,v in inventory['physicalPrerequisites'].items()if p.startswith('/scratch/source/')}
        need(len(local)==72,'exact72 compiled Source prerequisites')
        for name,pin in sorted(local.items()):
            relative(name);body=generated[name]if name in generated else source.extractfile(sm[name]).read()
            need((len(body),digest(body))==(pin['bytes'],pin['sha256']),'compiled Source body differs');sources.append(save('source-inputs/'+name,body))
    native_refs={}
    for key in ('sourceSnapshot','reproduction','stagingAdmission'):
        ref=objects['native']['nativeSourceV2'][key];native_refs[key]=save('archived-native/'+key+'.json',fetch(ref))
    wrapper=dict(schema=WRAPPER_SCHEMA,armed=False,qualified=False,source69Issued=False,source69=SOURCE69,
        scope='CURRENT75_BYTE_EQUALITY_INPUTS_ONLY',roles=roles,tests=TEST_NAMES,inputReviews=reviews,
        normalArtifacts=normal,testArtifacts=tests,sourceInputs=sources,dependencyCustody=dependency,
        compiledRust={k:selected[k]['dockerRust']['sha256']for k in TEST_NAMES},ir={k:selected[k]['nativeIR']['sha256']for k in TEST_NAMES},
        dependencyCustodyVerified=True,artifactCensus=artifact_census,wholeOutputsArchive=whole_archive,privateLocks=lock_pins,privateLockCensus=lock_census,rootLock=root_lock,archivedNativeProvenance=native_refs,
        archivedNativeContextIsNotCurrentInvocation=True,productionReaderAdapterAndRootIssuanceRequired=True)
    runtime=save('runtime-wrapper.UNARMED.json',canonical(wrapper));save('byte-input-policy.UNSIGNED.json',canonical(policy_descriptor(runtime)))
    save('evidence-index.json',canonical(index.copy()));tick()
    # Rehash every original input and selected dependency after retention, before final success.
    for pin in watched.values():read_pin(pin,False)
    tick()
    return dict(status='UNARMED_BYTE_INPUT_EVIDENCE_BUILT_NOT_ISSUED',runtimeWrapper=runtime,files=len(index),bytes=total,qualified=False,source69Issued=False)

def current_context(context,expected_head):
    keys={'repository','source_sha','system','run_id','run_attempt','producer_attempt','artifact_id'}
    need(type(context)is dict and set(context)==keys and all(type(v)is str for v in context.values()),'independent seven-field current context')
    need(context['run_id']!=ARCHIVED_RUN,'archived capture cannot become current invocation')
    need(context['repository']=='betsudo/compact'
        and context['source_sha']==expected_head and re.fullmatch('[0-9a-f]{40}',expected_head)is not None
        and context['system']=='x86_64-linux'and all(re.fullmatch('[1-9][0-9]*',context[k])for k in ('run_id','run_attempt','producer_attempt','artifact_id'))
        and int(context['producer_attempt'])<=int(context['run_attempt']),'current issuer/source/system/attempt differs')

def current_invocation_contract(context,source,reproduction,imported,expected_head):
    current_context(context,expected_head)
    need(all(type(v)is dict for v in (source,reproduction,imported)),'all fresh current source/v2/import roles required')
    need(source['schema']=='compact-current-emission-ci-source/v2'and source['context']==context
        and source['trackedSourceClean']is True and source['qualified']is False,'current clean-Git source capture required')
    need(reproduction['schema']=='compact-current-emission-nix-forwarder-reproduction/v2'
        and reproduction['compilerBuildCommit']==expected_head and reproduction['compilerSource']==source['compilerSource'], 'fresh same-run Source-v2 required')
    need(imported['schema']=='compact-compiler-import-forwarder/v1'and imported['context']==context and imported['qualified']is False,'fresh same-run imported material required')

def check_live_invocation(root,context,reproduction):
    # No offline exception: use the existing complete historical archive/Program/
    # Source/NAR/forwarder/platform/Root-state reader, unchanged, before templating.
    sys.path.insert(0,str(root/TOOLS));history=importlib.import_module('current_emission_derived_gate')
    prefix=TOOLS+'tests/current-emission-native/'
    bindings=None
    try:
        bindings=history.load_bindings(root,prefix+'ci-staging-admission.json',reproduction['stagingAdmissionSHA256'],
            str(root/history.NIX_FORWARDER),reproduction_path=prefix+'ci-reproduction.json',
            reproduction_sha256=file_ref(root/(prefix+'ci-reproduction.json'))['sha256'],compiler_import_context=context)
        need(len(bindings)==75,'complete75 unchanged history required')
    finally:
        if bindings is not None:history.finish_batch(bindings)

def wrapper_contract(wrapper):
    need(type(wrapper)is dict and wrapper['schema']==WRAPPER_SCHEMA and wrapper['armed']is False
        and wrapper['qualified']is False and wrapper['source69Issued']is False and wrapper['source69']==SOURCE69
        and wrapper['scope']=='CURRENT75_BYTE_EQUALITY_INPUTS_ONLY'and wrapper['tests']==TEST_NAMES
        and wrapper['archivedNativeContextIsNotCurrentInvocation']is True
        and wrapper['productionReaderAdapterAndRootIssuanceRequired']is True,'complete unarmed typed wrapper required')
    need(wrapper['roles']==dict(referenceCaptureHead=REFERENCE_HEAD,captureProducerHead=CAPTURE_HEAD,captureSchemeSHA256=SCHEME,
        consumerExecutionHead=EXECUTION_HEAD,formatterVerifierHead=VERIFIER_HEAD),'explicit evidence role heads required')
    need(set(wrapper['inputReviews'])==set(HASHES)and all(wrapper['inputReviews'][k]['sha256']==v for k,v in HASHES.items()),'actual five input reviews required')
    need(len(wrapper['normalArtifacts'])==4 and len(wrapper['testArtifacts'])==4 and len(wrapper['sourceInputs'])==72
        and len(wrapper['privateLocks'])==2 and wrapper['dependencyCustodyVerified']is True,'complete artifact/Source/lock custody required')
    need(type(wrapper['archivedNativeProvenance'])is dict and set(wrapper['archivedNativeProvenance'])=={'sourceSnapshot','reproduction','stagingAdmission'},'complete exact archived native roles required')
    pins=[*wrapper['normalArtifacts'],*wrapper['testArtifacts'],*wrapper['sourceInputs'],*wrapper['privateLocks'],
        wrapper['rootLock'],wrapper['privateLockCensus'],wrapper['artifactCensus'],wrapper['wholeOutputsArchive'],wrapper['dependencyCustody'],
        *wrapper['inputReviews'].values(),*wrapper['archivedNativeProvenance'].values()]
    need(len({p['path']for p in pins})==len(pins),'duplicate evidence role paths')
    for pin in pins:
        need(type(pin)is dict and set(pin)=={'path','bytes','sha256'}and relative(pin['path']).startswith(PREFIX+'evidence/')
            and type(pin['bytes'])is int and 0<pin['bytes']<=64*1024**2
            and re.fullmatch('[0-9a-f]{64}',pin['sha256'])is not None,'non-null bounded physical evidence role')
    return pins

def invocation_template(args):
    start=time.monotonic();root=args.root.resolve(strict=True);prefix=TOOLS+'tests/current-emission-native/'
    watched=[]
    def fetch(pin,body=True):
        raw=read_pin(pin,body);watched.append(pin);return raw
    context=json.loads(fetch(dict(file_ref(args.context),sha256=args.context_sha256)))
    current_context(context,args.expected_source_sha) # Archived run refused before current-role reads.
    current={name:json.loads(fetch(dict(file_ref(root/(prefix+filename)),sha256=hs)))for name,filename,hs in [
        ('source','ci-source.json',args.source_capture_sha256),('reproduction','ci-reproduction.json',args.reproduction_sha256),('imported','import.json',args.import_sha256)]}
    current_invocation_contract(context,current['source'],current['reproduction'],current['imported'],args.expected_source_sha)
    rows=sorted(current['source']['compilerSource'],key=lambda x:x['path'])
    need(digest(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())==SOURCE69,'current physical Source430 required')
    fetch(dict(file_ref(root/(prefix+'compiler/compactc')),sha256=args.forwarder_sha256))
    wrapper_pin=dict(file_ref(args.wrapper),sha256=args.wrapper_sha256);wrapper=json.loads(fetch(wrapper_pin));pins=wrapper_contract(wrapper)
    bundle=Path(wrapper_pin['path']).parents[len(PurePosixPath(PREFIX).parts)+1]
    need(bundle/PREFIX/'evidence/runtime-wrapper.UNARMED.json'==Path(wrapper_pin['path']),'wrapper physical role path')
    def retained(pin,body=True):return fetch(dict(pin,path=str(bundle/pin['path'])),body)
    for pin in pins:retained(pin,False)
    reviews={k:json.loads(retained(pin))for k,pin in wrapper['inputReviews'].items()}
    evidence_contract(*(reviews[k]for k in ('seven','cleanup','readback','formatter','native')))
    archive=wrapper['wholeOutputsArchive'];need((archive['bytes'],archive['sha256'])==tuple(reviews['seven']['wholeOutputs'][k]for k in ('bytes','sha256')),'actual whole output archive authority')
    with tarfile.open(bundle/archive['path'])as t:
        members=tar_members(t);body=t.extractfile(members['outputs/dependency-custody/inventory.json']).read()
        need(digest(body)==wrapper['dependencyCustody']['sha256'],'exact archived dependency inventory')
    census=json.loads(retained(wrapper['artifactCensus']))
    authority=reviews['seven']['artifactCensus']
    need((wrapper['artifactCensus']['bytes'],wrapper['artifactCensus']['sha256'])==(authority['bytes'],authority['sha256']),'independent artifact census authority')
    expected={PREFIX+'evidence/'+row['retained'].removeprefix('/scratch/outputs/'):(row['bytes'],row['sha256'],row['kind'])for row in census}
    actual={p['path']:(p['bytes'],p['sha256'],'ELF'if p in wrapper['testArtifacts']else expected.get(p['path'],(None,None,None))[2])for p in wrapper['normalArtifacts']+wrapper['testArtifacts']}
    need(actual==expected and len(actual)==8,'exact normal/test bodies and roles from independent census')
    inv=json.loads(retained(wrapper['dependencyCustody']))
    expected_sources={PREFIX+'evidence/source-inputs/'+p.removeprefix('/scratch/source/'):(v['bytes'],v['sha256'])for p,v in inv['physicalPrerequisites'].items()if p.startswith('/scratch/source/')}
    need({p['path']:(p['bytes'],p['sha256'])for p in wrapper['sourceInputs']}==expected_sources and len(expected_sources)==72,'actual compiled72 Source bodies')
    private=json.loads(retained(wrapper['privateLockCensus']));authority=reviews['seven']['privateReconciledLockWholeBodiesRetained']
    need((wrapper['privateLockCensus']['bytes'],wrapper['privateLockCensus']['sha256'])==(authority['bytes'],authority['sha256'])
        and {(p['bytes'],p['sha256'])for p in wrapper['privateLocks']}=={(p['bytes'],p['sha256'])for p in private},'actual reconciled private lock bodies')
    selected=reviews['seven']['freshFormattedSourceAndIRBinding']['selectedOriginal7']
    need(wrapper['compiledRust']=={k:selected[k]['dockerRust']['sha256']for k in TEST_NAMES}
        and wrapper['ir']=={k:selected[k]['nativeIR']['sha256']for k in TEST_NAMES},'actual compiled current Rust/IR role pins')
    for key,pin in wrapper['archivedNativeProvenance'].items():
        authority=reviews['native']['nativeSourceV2'][key]
        need((pin['bytes'],pin['sha256'])==(authority['bytes'],authority['sha256']),'archived native provenance body differs')
    check_live_invocation(root,context,current['reproduction']) # Unchanged full native/old-domain checker; no offline fallback.
    for pin in watched:read_pin(pin,False)
    out=args.output.absolute();need(not out.exists()and out.parent.resolve(strict=True)==out.parent,'fresh invocation template destination')
    need(time.monotonic()-start<120 and shutil.disk_usage(out.parent).free>=int(30.25*1024**3),'invocation120s/start30.25 bounds')
    value=dict(schema='compact-source430-byte-input-invocation-template/v1',armed=False,issued=False,signed=False,
        source69=SOURCE69,archivedEvidenceRoles=wrapper['roles'],currentInvocationContext=context,wrapper=wrapper_pin,
        currentInputs=watched[:5],rootIdentity=[root.stat().st_dev,root.stat().st_ino,root.stat().st_uid,root.stat().st_mode],
        rootPolicy=None,rootIssuance=None,policySignature=None,readerActivationUnchanged=True)
    body=canonical(value);need(len(body)<=1024**2,'invocation template1MiB bound');out.mkdir();(out/'invocation-admission.UNSIGNED.json').write_bytes(body)
    need(time.monotonic()-start<120 and shutil.disk_usage(out).free>=30*1024**3,'final invocation120s/live30 bounds')
    return dict(status='FRESH_INVOCATION_TEMPLATE_ONLY_NOT_ISSUED',qualified=False,source69Issued=False)

def main():
    need(__debug__,'optimized execution refused');ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='mode',required=True)
    ev=sub.add_parser('evidence')
    for k in HASHES:ev.add_argument('--'+k,type=Path,required=True)
    ev.add_argument('--output',type=Path,required=True)
    inv=sub.add_parser('invocation-template');inv.add_argument('--root',type=Path,required=True);inv.add_argument('--context',type=Path,required=True)
    inv.add_argument('--wrapper',type=Path,required=True)
    for k in ('context-sha256','source-capture-sha256','reproduction-sha256','import-sha256','forwarder-sha256','wrapper-sha256','expected-source-sha'):inv.add_argument('--'+k,required=True)
    inv.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    result=build_evidence(args)if args.mode=='evidence'else invocation_template(args)
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
