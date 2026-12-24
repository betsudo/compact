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

"""Explicit Source430 input domain, additive to unchanged f70/8a75 readers.

This reader checks bounded, externally authenticated immutable evidence. It does
not issue qualifications, authenticate signatures, generate artifacts or turn
local captures into native execution. Pending activation pins are literal NULL;
a separate Source-reviewed binding is required before this lane can load.
"""
from dataclasses import dataclass
import hashlib
import json
import os
import stat
from pathlib import Path
import re

import current_emission_derived_gate as history
import source430_v2_evidence as v2
import source430_hydration as hydration

safe=history.safe
require=history.require
TOOLS=history.legacy.TOOLS
PREFIX=TOOLS+'tests/current-emission-corpus-source430/'
ADMISSION=PREFIX+'admission.json'
REPRODUCTION=PREFIX+'reproduction.json'
SIDECAR=TOOLS+'current_emission_source430_fixtures.json'
SCHEMA='compact-current-emission-source430-corpus/v1'
REPRO_SCHEMA='compact-current-emission-source430-reproduction/v1'
SIDECAR_SCHEMA='compact-current-emission-source430-fixtures/v1'
SOURCE_HEAD='59c73b6b357ba9cfdd2b3682491e1762be00449b'
SOURCE69='430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8'
CAPTURE_AUDIT='c34b537f5928941ff9526629fe18b7f43e5e69688ee3b4db4b94f38d7e421b33'
COMPARISON_AUDIT='8d8bac1f4cb8b9237c3f283302327f62c0c41d094a55dea79403f24e1c230db0'
CAPTURE_INDEX='98e01196cf15b0a4b45c498860f5d58658651ac67bbfe8a1125402c291ac81c6'
FORMAT_AUDIT='0b2db16c6d7ca8ca19842eb1add280b38980146a9ec396bea901c66cdf2eb1ac'
FORMAT_ROWS='74abdb5c9f539357375b5f4491505ab4701a47b2197a2e60927a458995a2d284'
# No input/filename/source detection may populate these roles implicitly.
# Future actual Original7/nativeSource-v2/Rootpolicy/issuance require a Source successor.
ACTIVATION={'originalSeven':None,'nativeSourceV2':None,'rootPolicy':None,'issuance':None}
ORIGINAL_SEVEN_DATA_VERDICT=None
OVERRIDES={'outputs/fixture-42/compiler/contract-manifest.json': {'oldBytes': 24680, 'oldSHA256': 'fe64398331f059e6cfdb8282baecdb17b101c879a8cda23d629be832ab9fa068', 'bytes': 24680, 'sha256': '7a25a02a5cf5b201badbaa95d8878935339de2ac588213f16eb78fdb124a8b69'}, 'outputs/fixture-42/contract/compact-rust-ir.json': {'oldBytes': 122624, 'oldSHA256': 'a4d62924cbfa4c4d1e5d3a20f14be8f6d48379dfdf2b1d953557524706f1362f', 'bytes': 123604, 'sha256': '91bdb049a6c32d229ecad5555dfae0f4a41ee596092522312b980b2d6534c0a9'}, 'outputs/fixture-42/contract/compact-rust-origins.raw.json': {'oldBytes': 85624, 'oldSHA256': 'd5cf66f91c01f341c2ec671a02397b730076623f2d3aa801e664206974e893e7', 'bytes': 86396, 'sha256': 'b07586045320c28b7d5f0bf16d0a16bf59a1b608a4c8af816b5bfa50e42ad183'}, 'outputs/fixture-42/contract/lib.rs': {'oldBytes': 39187, 'oldSHA256': 'c8501bd19cc37fbfb96aeeac4d553028ed25ea9404c25e34b0c396013d5ceac1', 'bytes': 40879, 'sha256': 'e9ae25f93a2df4328136aab4e4fb02fc67522989f6ed5a402b6a5d9759af9001'}}
TEST_NAMES={
 'owned_calls':['owned_internal_interfaces_preserve_nested_argument_order_and_alias_reuse',
 'every_callback_failure_preserves_source_prefix_and_branch_skipping',
 'owned_helper_assertion_runs_after_its_callback_and_is_skipped_with_branch'],
 'owned_values':['tests::generated_pure_owned_interfaces_roundtrip_nonempty_payloads',
 'owned_locals_defaults_branches_and_reuse_preserve_public_and_witness_order',
 'pure_aggregate_coercions_and_repeated_vector_arguments_match_reference',
 'pure_and_witness_failure_preserve_observed_prefix_write']}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def activation_required():
    require(isinstance(ORIGINAL_SEVEN_DATA_VERDICT,str) and ORIGINAL_SEVEN_DATA_VERDICT
        and all(isinstance(pin,dict) and set(pin)=={'path','bytes','sha256'}
                and type(pin['bytes'])is int and pin['bytes']>=0
                and isinstance(pin['sha256'],str) and re.fullmatch('[0-9a-f]{64}',pin['sha256'])
                for pin in ACTIVATION.values()),'UNARMED Source430 qualification roles are NULL')


def v2_qualification_pins(pins):
    """External Root-authenticated invocation data, never inferred from admission.

    The caller authenticates these pins under the same trust boundary as the
    admission digest. Keeping per-run policy hashes out of current Code avoids
    policy -> manifest -> gate -> policy self-reference; no signature is verified here.
    """
    require(type(pins)is dict and set(pins)==set(ACTIVATION),'four independent v2 qualification roles required')
    for pin in pins.values():
        require(type(pin)is dict and set(pin)=={'path','bytes','sha256'}
            and type(pin['path'])is str and type(pin['bytes'])is int and 0<pin['bytes']<=4*1024**2
            and type(pin['sha256'])is str and re.fullmatch('[a-f0-9]{64}',pin['sha256']),
            'whole bounded independent v2 qualification pins required')
        history.legacy.relative(pin['path'])
    require(len({p['path']for p in pins.values()})==4,'distinct v2 qualification role paths required')
    return json.loads(canonical(pins))


def admission_qualification(admitted,expected):
    require(type(admitted)is dict and set(admitted)==set(ACTIVATION)and admitted==expected,
            'Source430 actual qualification pins differ from independent invocation authority')
    return admitted


def merge_raw(old,overrides,new_hashes):
    require(len(old)==10086 and set(old)==set(new_hashes),'complete Source430 raw namespace differs')
    require(set(overrides)==set(OVERRIDES),'only exact four case42 raw overrides are permitted')
    result={}
    for path,pin in old.items():
        expected=OVERRIDES.get(path)
        if expected is not None:
            require((pin['bytes'],pin['sha256'])==(expected['oldBytes'],expected['oldSHA256']),
                    'immutable derived-history predecessor differs')
            target=overrides[path]
            require(target==dict(path=PREFIX+'raw/'+path,bytes=expected['bytes'],sha256=expected['sha256']),
                    'Source430 physical override/body differs')
        else:target=pin
        require(new_hashes[path]==target['sha256'],'nonallowlisted raw/operand drift or wrong override')
        result[path]=target
    return result


def capture_index(value):
    require(value['schema']=='compact-source430-local-paired-capture-index/v1'
        and value['sourceHead']==SOURCE_HEAD and value['source69']==SOURCE69
        and value['source69Issued']is False and value['nativeCapture']is False and value['qualified']is False
        and value['commands']==150 and value['SDKCommands']==value['rawCommands']==75
        and value['ordinals']==list(range(75)) and value['fullIRPairsEqual']==value['fullOriginsPairsEqual']==75,
        'exact local Source430 observations, never native qualification, required')


def bulk_pin(root,pin,*,limit=64*1024**2,reader=None):
    """Hash bounded bulk artifacts with nofollow/single-link identity checks.

    No body enters the metadata cache; only a1MiB chunk and its immutable
    pin/state survive each read. This does not grant execution qualification.
    """
    require(isinstance(pin,dict)and set(pin)=={'path','bytes','sha256'}
        and type(pin['bytes'])is int and 0<=pin['bytes']<=limit
        and isinstance(pin['sha256'],str)and re.fullmatch('[0-9a-f]{64}',pin['sha256']),
        'bounded whole bulk artifact pin required')
    path=safe.ordinary(root,pin['path']);physical=history.file_state(root,pin)
    state=lambda x:[x.st_dev,x.st_ino,x.st_uid,x.st_gid,x.st_mode,x.st_nlink,x.st_size,x.st_mtime_ns,x.st_ctime_ns]
    parent=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in Path(pin['path']).parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
            os.close(parent);parent=child
        fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent)
    finally:os.close(parent)
    try:
        before=os.fstat(fd);require(state(before)==physical and stat.S_ISREG(before.st_mode)
            and before.st_nlink==1 and before.st_size==pin['bytes'],'bulk artifact identity/size changed')
        count=0;digest=hashlib.sha256()
        while True:
            body=os.read(fd,min(1024**2,pin['bytes']-count+1))
            if not body:break
            count+=len(body);require(count<=pin['bytes'],'bulk artifact exceeded bound');digest.update(body)
        require(state(os.fstat(fd))==state(before)and history.file_state(root,pin)==physical
            and count==pin['bytes']and digest.hexdigest()==pin['sha256'],'bulk artifact body/state changed')
        if reader is not None:
            os.lseek(fd,0,os.SEEK_SET)
            with os.fdopen(os.dup(fd),'rb')as stream:reader(stream)
            require(state(os.fstat(fd))==state(before)and history.file_state(root,pin)==physical,'bulk archive changed during interpretation')
    finally:os.close(fd)


@dataclass(frozen=True)
class Snapshot:
    pins: bytes
    states: bytes
    namespace: bytes
    old: object
    bulk_paths: bytes=b'[]'
    bulk_limit: int=64*1024**2

@dataclass(frozen=True)
class Binding:
    root: Path
    base: object
    rust: str
    programs: tuple
    snapshot: Snapshot
    case_pins: bytes

    @property
    def fixture(self):return self.root/self.rust


def unchanged(binding):
    history.unchanged(binding.base)
    states=json.loads(binding.snapshot.states)
    for pin in json.loads(binding.snapshot.pins):
        require(history.file_state(binding.root,pin)==states[pin['path']],'Source430 corpus identity changed')
    for pin in json.loads(binding.case_pins):safe.pin(binding.root,pin)
    require(history.legacy.directory_files(binding.root,PREFIX.rstrip('/'))==set(json.loads(binding.snapshot.namespace)),
            'Source430 corpus namespace changed')


def expected_outputs(binding):
    unchanged(binding);pins={p['path']:p for p in json.loads(binding.snapshot.pins)}
    if binding.rust in pins:rust=safe.pin(binding.root,pins[binding.rust])
    else:rust=safe.pin(binding.root,next(p for p in json.loads(binding.base.pins_bytes)if p['path']==binding.rust))
    _,programs=history.expected_outputs(binding.base)
    unchanged(binding);return rust,programs


def finish_batch(bindings):
    values=tuple(bindings.values());require(len(values)==75,'complete Source430 final75 barrier required')
    snap=values[0].snapshot;require(all(b.snapshot is snap for b in values),'mixed Source430 snapshots')
    history.finish_batch(snap.old);root=values[0].root;states=json.loads(snap.states);pins=json.loads(snap.pins)
    for pin in pins:
        require(history.file_state(root,pin)==states[pin['path']],'Source430 final identity changed')
        if pin['path']in json.loads(snap.bulk_paths):bulk_pin(root,pin,limit=snap.bulk_limit)
        else:safe.pin(root,pin)
        require(history.file_state(root,pin)==states[pin['path']],'Source430 changed during final hash')
    require(history.legacy.directory_files(root,PREFIX.rstrip('/'))==set(json.loads(snap.namespace)),
            'Source430 final namespace changed')
    return {'oldAndSource430BarriersVerified':True,'pinsRehashed':len(pins),'qualified':False}


def current_compiler_source(profile,native,context,historical_rows,*,current_compiler_reuse=None):
    """The actual consumer's mutually exclusive current/historical identity boundary."""
    hydration.require_fixed_profile(profile)
    if profile==hydration.PR831_PROFILE:return hydration.pr831_current_source(native,context,current_compiler_reuse=current_compiler_reuse)
    require(current_compiler_reuse is None,'compiler reuse is pr831 only')
    if profile=='d2':return hydration.d2_current_source(native,context)
    elif profile=='e08':return hydration.e08_current_source(native,context)
    else:
        require(native['compilerSource']==historical_rows,'Source430 physical native compiler Source69 differs')
        return historical_rows


def load_bindings(root,admission_path,admission_sha256,compiler,*,reproduction_path,
                  reproduction_sha256,compiler_import_context=None,_v2_inputs=None,fixed_profile='source430'):
    profile=hydration.require_fixed_profile(fixed_profile);hydration.require_profile_data(profile)
    require(profile=='source430'or _v2_inputs is not None,'e08 requires explicit v2 authority')
    require(admission_path==ADMISSION and reproduction_path==REPRODUCTION,'explicit Source430 roles required')
    require(all(isinstance(x,str)and re.fullmatch('[0-9a-f]{64}',x)for x in [admission_sha256,reproduction_sha256]),
            'two independent external Root digests required')
    if _v2_inputs is None:activation_required() # Unchanged v1 NULL/fallback law.
    else:v2_qualification_pins(_v2_inputs['qualification_pins'])
    root=Path(root);pins={};states={};cache={};cached=0;bulk_paths=set();bulk_bytes=0;old_bindings=None;successful=False
    metadata_pin_limit=256
    is_v2=_v2_inputs is not None
    bulk_limit=v2.V2_BULK_FILE_BYTES if is_v2 else 64*1024**2
    bulk_budget=v2.V2_BULK_BYTES if is_v2 else 64*1024**2
    live_roles=set(_v2_inputs['expected_roles'])|safe.COMPILER_PATHS if is_v2 else set()
    def capture(pin,*,bulk=False):
        nonlocal cached,bulk_bytes
        require(isinstance(pin,dict)and set(pin)=={'path','bytes','sha256'},'whole finite Source430 pin required')
        path=history.legacy.relative(pin['path'])
        historical_d2_pin=(profile=='d2'and pin in hydration.D2_PREDECESSOR.values())or(profile==hydration.PR831_PROFILE and pin in hydration.PR831_PREDECESSOR.values())
        require(path.startswith(PREFIX)or path==SIDECAR or path in live_roles or historical_d2_pin,'Source430 pin outside domain')
        before=history.file_state(root,pin)
        if path in pins:
            require(pins[path]==pin and states[path]==before and (path in bulk_paths)==bulk,'conflicting Source430 pin/role')
            return None if bulk else cache[path]
        if bulk:
            require(type(pin['bytes'])is int and pin['bytes']>=0 and len(bulk_paths)<16
                and bulk_bytes+pin['bytes']<=bulk_budget,'finite uncached bulk artifact bound exceeded')
            bulk_pin(root,pin,limit=bulk_limit);body=None;bulk_paths.add(path);bulk_bytes+=pin['bytes']
        else:
            body=safe.pin(root,pin);cache[path]=body;cached+=len(body)
        require(history.file_state(root,pin)==before,'Source430 rebound during read')
        pins[path]=dict(pin);states[path]=before
        require(len(pins)<=metadata_pin_limit and cached<=32*1024**2,'finite Source430 metadata budget exceeded');return body
    def obj(pin):
        value=json.loads(capture(pin));require(isinstance(value,dict),'Source430 metadata object required');return value
    def external(path,digest):
        raw=safe.read(root,path);return obj(dict(path=path,bytes=len(raw),sha256=digest))
    try:
        if is_v2 and _v2_inputs.get('authority_map')is not None:
            capture(_v2_inputs['authority_map']) # Held map participates in exact namespace and final barriers.
        admission=external(admission_path,admission_sha256)
        require(set(admission)==({'fixedProfile'}if profile in ('e08','d2',hydration.PR831_PROFILE)else set())|{'schema','rootIdentity','historyAdmission','captureIndex','captureAudit','comparisonAudit',
            'source69','overrides','formatterAudit','formatterRows','sidecar','qualification'}
            and admission['schema']==('compact-current-emission-pr831-cohort-corpus/v1'if profile==hydration.PR831_PROFILE else'compact-current-emission-d2-corpus/v1'if profile=='d2'else'compact-current-emission-e08-corpus/v1'if profile=='e08'else SCHEMA)
            and (profile=='source430'or admission['fixedProfile']==profile),
            'explicit Source430 admission schema required')
        s=root.lstat();require(admission['rootIdentity']==[s.st_dev,s.st_ino,s.st_uid,s.st_mode],'Source430 Root UNARMED/differs')
        reproduction=external(reproduction_path,reproduction_sha256)
        require(set(reproduction)=={'schema','admissionSHA256','historyReproduction','context'}and reproduction['schema']==('compact-current-emission-pr831-cohort-reproduction/v1'if profile==hydration.PR831_PROFILE else'compact-current-emission-d2-reproduction/v1'if profile=='d2'else'compact-current-emission-e08-reproduction/v1'if profile=='e08'else REPRO_SCHEMA)
            and reproduction['admissionSHA256']==admission_sha256 and compiler_import_context is not None
            and reproduction['context']==compiler_import_context,'Source430 independent same-run context required')
        expected_q=_v2_inputs['qualification_pins']if is_v2 else ACTIVATION
        q=admission_qualification(admission['qualification'],expected_q)
        native=reproduction['historyReproduction'];require(native==expected_q['nativeSourceV2'],
            'Source430 native Source-v2 must be the externally admitted actual role')
        old_admission=admission['historyAdmission']
        require(old_admission['path']==TOOLS+'tests/current-emission-native/ci-staging-admission.json'
            and native['path']==TOOLS+'tests/current-emission-native/ci-reproduction.json','immutable base admission roles differ')
        safe.pin(root,old_admission);native_value=json.loads(safe.pin(root,native))
        require(native_value['schema']==history.NIX_SOURCE_REPRODUCTION,'material-only/v1 is not native Source-v2')
        # Unchanged history validates all old raw/golden/Program72+3/Source/tool/barrier laws.
        history_descriptor=_v2_inputs.get('history_bridge')if is_v2 else None
        if history_descriptor is not None:
            require(profile in ('d2',hydration.PR831_PROFILE),'history-domain adapter requires fixed d2/pr831 profile')
            old_bindings=history.load_d2_history_bridge(root,old_admission['path'],old_admission['sha256'],compiler,
                reproduction_path=native['path'],reproduction_sha256=native['sha256'],compiler_import_context=compiler_import_context,descriptor=history_descriptor)
        else:
            old_bindings=history.load_bindings(root,old_admission['path'],old_admission['sha256'],compiler,
                reproduction_path=native['path'],reproduction_sha256=native['sha256'],compiler_import_context=compiler_import_context)
        require(len(old_bindings)==75,'derived-history base did not produce75')
        sample=next(iter(old_bindings.values()));old_pins=json.loads(sample.snapshot.pins_bytes);prefix=history.RAW_ROOT+'/'
        old_raw={p['path'][len(prefix):]:p for p in old_pins if p['path'].startswith(prefix)}
        source=obj(admission['source69']);require(set(source)=={'commit','rows'}and source['commit']==SOURCE_HEAD
            and hashlib.sha256(canonical(source['rows'])).hexdigest()==SOURCE69,'historical Source430 compiler Source69 differs')
        current_reuse=None
        if is_v2 and profile==hydration.PR831_PROFILE:
            source_issuance=obj(q['issuance']);subject_pin=hydration.provenance_pins(source_issuance,fixed_profile=profile)[0]
            source_subject=hydration.delegation_subject(capture(subject_pin),_v2_inputs['expected_roles'],fixed_profile=profile,history_bridge=history_descriptor is not None)
            current_reuse=source_subject.get('currentCompilerReuse')
            if current_reuse is not None:
                reuse_inputs={p['path']:capture(p)for p in hydration.compiler_reuse_pins()}
                hydration.check_compiler_reuse_inputs(current_reuse,reuse_inputs)
        current_compiler_source(profile,native_value,compiler_import_context,source['rows'],current_compiler_reuse=current_reuse)
        for key,digest in [('captureIndex',CAPTURE_INDEX),('captureAudit',CAPTURE_AUDIT),('comparisonAudit',COMPARISON_AUDIT),('formatterAudit',FORMAT_AUDIT),('formatterRows',FORMAT_ROWS)]:
            require(admission[key]['sha256']==digest,'Source430 exact independently reviewed evidence role differs')
        index=obj(admission['captureIndex']);capture_index(index)
        observed=obj(admission['captureAudit']);comparison=obj(admission['comparisonAudit']);formatted=obj(admission['formatterAudit'])
        require(observed['verdict']=='ACCEPT_LOCAL_ABC150_CAPTURE_OBSERVATIONS_AND_CUSTODY_ONLY'
            and comparison['verdict']=='ACCEPT_SCOPED_CURRENT75_OFFLINE_EQUALITY_AND_DELTA_DATA_ONLY'
            and observed['findings']==comparison['findings']==[],'Source430 scoped observation reviews differ')
        require(formatted['schema']=='independent-fresh430-format75-scoped-data-join/v1'
            and formatted['verdict']=='ACCEPT_FRESH430_FORMAT75_SCOPED_DATA_JOIN_ONLY'and formatted['findings']==[]
            and formatted['sourceHead']==SOURCE_HEAD and formatted['source69']==SOURCE69 and formatted['source69Issued']is False
            and formatted['successfulDistinct']==75 and formatted['totalAttempts']==76 and formatted['completedOrdinals']==list(range(75))
            and formatted['originalWorkerRemainsFAILED']is True and formatted['all75WholeBodiesEqualHistoricalFormatted']is True
            and formatted['allOwnedProjectLedgersClosed']is True and formatted['qualified']is False,'genuine scoped75 formatting required')
        raw=merge_raw(old_raw,admission['overrides'],index['freshFiles'])
        for pin in admission['overrides'].values():capture(pin)
        sidecar=obj(admission['sidecar']);require(admission['sidecar']['path']==SIDECAR
            and set(sidecar)=={'schema','entries'}and sidecar['schema']==SIDECAR_SCHEMA,'Source430 sidecar domain differs')
        entries=history.indexed(sidecar['entries'],'ordinal');formats=history.indexed(json.loads(capture(admission['formatterRows'])),'ordinal')
        require(set(entries)==set(formats)==set(range(75)),'Source430 complete75 selectors/format rows required')
        cohort=json.loads(safe.read(root,history.legacy.COHORT));selected={};new_rust={}
        for ordinal,row in enumerate(cohort):
            base=old_bindings[root/row['original']];entry=entries[ordinal];fmt=formats[ordinal]
            require(set(entry)=={'ordinal','original','currentSHA256','rust','programs'}and entry['original']==row['original']
                and entry['currentSHA256']==row['currentSHA256'],'Source430 fixture/source selector differs')
            if ordinal==42:
                require(entry['rust']['path']==PREFIX+'golden/fixture-42/lib.rs','Source430 Rust42 physical role differs');capture(entry['rust'])
            else:require(entry['rust']==next(p for p in json.loads(base.pins_bytes)if p['path']==base.rust),'unaffected formatted oracle changed')
            old_programs=[next(p for p in json.loads(base.pins_bytes)if p['path']==path)for path in base.programs]
            require(entry['programs']==old_programs,'all complete67 Program bodies must remain explicit')
            raw_rust=raw['outputs/fixture-%02d/contract/lib.rs'%ordinal]
            require(fmt['rawRust']=={'bytes':raw_rust['bytes'],'sha256':raw_rust['sha256']}
                and (fmt['bytes'],fmt['sha256'])==(entry['rust']['bytes'],entry['rust']['sha256'])
                and fmt['actualAttemptOrdinal']==(ordinal if ordinal<69 else ordinal-69),'actual raw/formatted whole bodies differ')
            require(fmt['sourceData']['sha256']==formatted['prefixData'if ordinal<69 else'suffixData']['sha256'],
                    'actual successful formatter prefix/suffix role differs')
            new_rust[ordinal]=entry['rust'];selected[ordinal]=(row,base,entry)
        # These future roles stay NULL until real Original7/Root issuance plus a semantic Source peer exist.
        runtime=obj(q['originalSeven']);policy=obj(q['rootPolicy']);issuance=obj(q['issuance'])
        if not is_v2:
            require(runtime['schema']=='compact-source430-seven-consumer-audit/v1'and runtime['tests']==TEST_NAMES
                and runtime['independentDataVerdict']==ORIGINAL_SEVEN_DATA_VERDICT and runtime['sourceHead']==SOURCE_HEAD
                and runtime['source69']==SOURCE69 and runtime['dependencyCustodyVerified']is True,'complete actual original7 authority required')
        else:
            v2.wrapper_contract(runtime)
        for family,ordinal in [('owned_calls',40),('owned_values',42)]:
            require(runtime['compiledRust'][family]==new_rust[ordinal]['sha256']
                and runtime['ir'][family]==raw['outputs/fixture-%02d/contract/compact-rust-ir.json'%ordinal]['sha256'],
                'original7 must use exact formatted Rust/fresh IR')
        if not is_v2:
            require(runtime['normalArtifacts']and runtime['testArtifacts']and runtime['sourceInputs'],
                    'actual normal/test ELF/Source custody is absent')
            for pin in runtime['normalArtifacts']+runtime['testArtifacts']:capture(pin,bulk=True)
            for pin in runtime['sourceInputs']+[runtime['independentData'],runtime['cleanup']]:capture(pin)
        else:
            bulk={p['path']for p in v2.bulk_roles(runtime,_v2_inputs['archived_capture'])}
            for pin in v2.wrapper_contract(runtime):capture(pin,bulk=pin['path']in bulk)
            def streamed(pin,reader):
                capture(pin,bulk=True);bulk_pin(root,pin,limit=bulk_limit,reader=reader)
            v2.runtime_contract(runtime,lambda pin:json.loads(capture(pin)),streamed)
            manifest=obj(_v2_inputs['current_sources'])
            role_authority=None
            if history_descriptor is not None:
                subject_pin=hydration.provenance_pins(issuance,fixed_profile=profile)[0]
                role_subject=hydration.delegation_subject(capture(subject_pin),_v2_inputs['expected_roles'],
                    fixed_profile=profile,history_bridge=True)
                role_authority=role_subject['historyBridge']
            rows,_=v2.source_boundary(_v2_inputs['archived_capture'],streamed,source['rows'],manifest,
                compiler_import_context['source_sha'],_v2_inputs['expected_roles'],history_bridge=role_authority,fixed_profile=profile,current_compiler_reuse=current_reuse is not None)
            v2.authenticate_current(root,manifest,compiler_import_context['source_sha'],history_overlay=True,fixed_profile=profile,expected_roles=_v2_inputs['expected_roles'],history_bridge=role_authority,current_compiler_reuse=current_reuse is not None)
            if profile==hydration.PR831_PROFILE:
                # Keep historical142+115 exact; the explicit four-premise
                # compiler reuse sibling alone needs146+115=261 pins.
                require(len(history.legacy.directory_files(root,PREFIX.rstrip('/')))==115,
                        'exact pr831115 Source430 namespace required')
                metadata_pin_limit=261 if current_reuse is not None else 257
            require(compiler_import_context['run_id']!=v2.ARCHIVED_RUN,'archived capture cannot become current invocation')
            for row in rows:
                capture({k:row[k]for k in ('path','bytes','sha256')})
                require(history.file_state(root,row)[4]&0o777==row['mode'],'current Source mode differs')
        expected_policy={'schema':'root-source430-current75-input-policy/v1','source69':SOURCE69,'sourceHead':SOURCE_HEAD,
            'qualifiedFor':['CURRENT75_BYTE_EQUALITY_INPUTS'],'notQualifiedFor':['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE','FULL_DEFAULT_NIX_SUITE'],
            'captureIndexSHA256':CAPTURE_INDEX,'formatterAuditSHA256':FORMAT_AUDIT,'originalSevenAuditSHA256':q['originalSeven']['sha256']}
        if is_v2:
            expected_policy.update(archivedEvidenceRoles=runtime['roles'],currentInvocationContext=compiler_import_context,
                archivedCapture=_v2_inputs['archived_capture'],currentConsumerSources=_v2_inputs['current_sources'],
                currentConsumerRolesSHA256=hashlib.sha256(canonical(_v2_inputs['expected_roles'])).hexdigest())
        if profile==hydration.PR831_PROFILE:
            subject_pin=hydration.provenance_pins(issuance,fixed_profile=profile)[0]
            current_subject=hydration.delegation_subject(capture(subject_pin),_v2_inputs['expected_roles'],fixed_profile=profile,history_bridge=history_descriptor is not None)
            hydration.pr831_predecessor({r['path']:capture(r)for r in hydration.PR831_PREDECESSOR.values()},hydration.PR831_PREDECESSOR_ROLES)
            expected_policy.update(schema=hydration.pr831_policy_schema(current_subject),**hydration.pr831_attestation(current_subject))
            require(history_descriptor is not None,'pr831 requires explicit fixed f12 history projection')
            import current_emission_history_bridge as bridge
            expected_policy['historyBridge']=bridge.activation()
        if profile=='d2':
            subject_pin=hydration.provenance_pins(issuance,fixed_profile=profile)[0]
            d2_subject=hydration.delegation_subject(capture(subject_pin),_v2_inputs['expected_roles'],fixed_profile=profile,history_bridge=history_descriptor is not None)
            hydration.d2_predecessor({r['path']:capture(r)for r in hydration.D2_PREDECESSOR.values()},hydration.D2_PREDECESSOR_ROLES)
            expected_policy.update(schema='root-d2-current75-input-policy/v1',**hydration.d2_bridge_contract(d2_subject['semanticBridge']))
            if history_descriptor is not None:
                import current_emission_history_bridge as bridge
                expected_policy['historyBridge']=bridge.activation()
        if profile=='e08':
            subject_pin=hydration.provenance_pins(issuance,fixed_profile=profile)[0]
            e08_subject=hydration.delegation_subject(capture(subject_pin),_v2_inputs['expected_roles'],fixed_profile=profile)
            expected_policy.update(schema='root-e08-current75-input-policy/v1',**hydration.e08_bridge_contract(e08_subject['semanticBridge']))
        require(policy==expected_policy,'Source430/e08 external Root policy absent/broader/different')
        if is_v2:
            provenance={p['path']:capture(p)for p in hydration.provenance_pins(issuance,fixed_profile=profile)}
            subject=hydration.delegation_subject(provenance[issuance['signedSubject']['path']],_v2_inputs['expected_roles'],fixed_profile=profile,history_bridge=history_descriptor is not None)
            roster=subject['inputs']['expectedRoles'];provenance[roster['path']]=capture(roster)
            checked=hydration.check_delegated_issuance(issuance,policy_sha=q['rootPolicy']['sha256'],
                raw_roster_sha=hashlib.sha256(canonical(index['freshFiles'])).hexdigest(),
                rust75_sha=hashlib.sha256(canonical(new_rust)).hexdigest(),expected_roles=_v2_inputs['expected_roles'],bodies=provenance,fixed_profile=profile,history_bridge=history_descriptor is not None)
            for role,pin in [('captureIndex',admission['captureIndex']),('runtimeWrapper',q['originalSeven']),
                             ('sidecar',admission['sidecar']),('archivedCapture',_v2_inputs['archived_capture'])]:
                require(checked['subject']['inputs'][role]==pin,'signed delegation static input differs')
            # GPGV/delegated invocation authority remains the explicit external Root caller's responsibility.
        else:
            require(issuance['schema']=='root-source430-current75-input-issuance/v1'and issuance['policySHA256']==q['rootPolicy']['sha256']
                and issuance['source69']==SOURCE69 and issuance['sourceHead']==SOURCE_HEAD
                and issuance['admittedRawRosterSHA256']==hashlib.sha256(canonical(index['freshFiles'])).hexdigest()
                and issuance['expectedRust75SHA256']==hashlib.sha256(canonical(new_rust)).hexdigest(),'Root Source430 issuance differs')
            capture(issuance['signature']) # V1 signature law is unchanged.
        namespace=set(history.legacy.directory_files(root,PREFIX.rstrip('/')))
        require(namespace=={p for p in pins if p.startswith(PREFIX)},'Source430 namespace has missing/extra evidence')
        if profile==hydration.PR831_PROFILE:
            require(len(namespace)==115 and set(pins)==namespace|set(_v2_inputs['expected_roles']),
                    'exact pr831146 current and115 Source430 pin union required'if current_reuse is not None else'exact pr831142 current and115 Source430 pin union required')
        snap=Snapshot(canonical(list(pins.values())),canonical(states),canonical(sorted(namespace)),old_bindings,canonical(sorted(bulk_paths)),bulk_limit);bindings={}
        for ordinal,(row,base,entry)in selected.items():
            case=[p for p in admission['overrides'].values()if '/fixture-%02d/'%ordinal in p['path']]
            if ordinal==42:case.append(entry['rust'])
            bindings[root/row['original']]=Binding(root,base,entry['rust']['path'],tuple(p['path']for p in entry['programs']),snap,canonical(case))
        unchanged(next(iter(bindings.values())));successful=True;return bindings
    finally:
        if not successful and old_bindings is not None:
            history.finish_batch(old_bindings)
            for pin in pins.values():
                require(history.file_state(root,pin)==states[pin['path']],'failed Source430 load changed a pin')
                if pin['path']in bulk_paths:bulk_pin(root,pin,limit=bulk_limit)
                else:safe.pin(root,pin)


def load_bindings_v2(root,admission_path,admission_sha256,compiler,*,reproduction_path,
                     reproduction_sha256,compiler_import_context,current_sources,
                     expected_roles,archived_capture,qualification_pins,_authority_map=None,fixed_profile='source430',_history_bridge=None):
    """Explicit adapter only; callers independently authenticate every authority role.

    No default route or template can infer the complete current roster. Root's
    externally authenticated policy must bind this exact manifest/roster/context
    and genuine archived239 pin. The independent four-pin map is mandatory
    invocation data; it is never populated from admission or embedded in Code.
    """
    profile=hydration.require_fixed_profile(fixed_profile);hydration.require_profile_data(profile)
    qualification_pins=v2_qualification_pins(qualification_pins)
    require(type(expected_roles)is dict and expected_roles and set(expected_roles.values())=={'consumer','verifier'},
            'independent complete current consumer/verifier roster required')
    for pin in (current_sources,archived_capture):
        require(type(pin)is dict and set(pin)=={'path','bytes','sha256'},'explicit v2 Source authority pins required')
    v2.current_context(compiler_import_context,compiler_import_context.get('source_sha')if type(compiler_import_context)is dict else None)
    v2_inputs=dict(current_sources=current_sources,expected_roles=expected_roles,archived_capture=archived_capture,qualification_pins=qualification_pins)
    if _authority_map is not None:v2_inputs['authority_map']=_authority_map
    if _history_bridge is not None:
        require(profile in ('d2',hydration.PR831_PROFILE),'history-domain map requires fixed d2/pr831 profile');v2_inputs['history_bridge']=_history_bridge
    return load_bindings(root,admission_path,admission_sha256,compiler,reproduction_path=reproduction_path,
        reproduction_sha256=reproduction_sha256,compiler_import_context=compiler_import_context,_v2_inputs=v2_inputs,fixed_profile=profile)


def load_bindings_v2_map(root,admission_path,admission_sha256,compiler,*,reproduction_path,
                        reproduction_sha256,compiler_import_context,authority_map_path,authority_map_sha256,fixed_profile='source430'):
    """Consume an externally authenticated map; no signature or authority is inferred.

    Root's caller supplies the independent digest. The map is kept in the corpus
    namespace/snapshot without adding its hash to a policy which it itself pins.
    """
    profile=hydration.require_fixed_profile(fixed_profile);hydration.require_profile_data(profile)
    require(type(authority_map_path)is str and authority_map_path.startswith(PREFIX)
        and type(authority_map_sha256)is str and re.fullmatch('[a-f0-9]{64}',authority_map_sha256),
        'explicit Source430 v2 map path and independent SHA256 required')
    name=str(history.legacy.relative(authority_map_path));root=Path(root)
    path=safe.ordinary(root,name);size=path.lstat().st_size
    require(0<size<=1024**2,'Source430 v2 map1MiB bound')
    pin=dict(path=name,bytes=size,sha256=authority_map_sha256);before=history.file_state(root,pin);values=[]
    def unique(pairs):
        value={}
        for key,item in pairs:
            require(key not in value,'duplicate Source430 v2 map key');value[key]=item
        return value
    def parse(stream):
        raw=stream.read(1024**2+1);require(len(raw)==size,'Source430 v2 map size changed')
        values.append(json.loads(raw,object_pairs_hook=unique))
    try:
        bulk_pin(root,pin,limit=1024**2,reader=parse)
        value=values[0];history_descriptor=None
        if profile in ('d2',hydration.PR831_PROFILE)and type(value)is dict and value.get('schema')==('pr831-cohort-history-domain-input-map/v1'if profile==hydration.PR831_PROFILE else'd2-history-domain-input-map/v1'):
            require(set(value)=={'schema','base','historyBridge'},'complete explicit history-domain map required');history_descriptor=value['historyBridge'];value=value['base']
        require(type(value)is dict and set(value)=={'schema','current_sources','expected_roles','archived_capture','qualification_pins'}
            and value['schema']==('pr831-cohort-explicit-v2-input-map/v1'if profile==hydration.PR831_PROFILE else'd2-explicit-v2-input-map/v1'if profile=='d2'else'e08-explicit-v2-input-map/v1'if profile=='e08'else'source430-explicit-v2-input-map/v1'),'complete explicit Source430 v2 map required')
        return load_bindings_v2(root,admission_path,admission_sha256,compiler,
            reproduction_path=reproduction_path,reproduction_sha256=reproduction_sha256,
            compiler_import_context=compiler_import_context,current_sources=value['current_sources'],
            expected_roles=value['expected_roles'],archived_capture=value['archived_capture'],
            qualification_pins=value['qualification_pins'],_authority_map=pin,fixed_profile=profile,_history_bridge=history_descriptor)
    finally:
        require(history.file_state(root,pin)==before,'Source430 v2 map changed during loading')
        bulk_pin(root,pin,limit=1024**2)
        require(history.file_state(root,pin)==before,'Source430 v2 map changed during final hash')
