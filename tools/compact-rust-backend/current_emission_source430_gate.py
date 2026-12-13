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


def bulk_pin(root,pin):
    """Hash bulk artifacts with the same nofollow/single-link64MiB input law.

    No body enters the metadata cache; only a1MiB chunk and its immutable
    pin/state survive each read. This does not grant execution qualification.
    """
    require(isinstance(pin,dict)and set(pin)=={'path','bytes','sha256'}
        and type(pin['bytes'])is int and 0<=pin['bytes']<=64*1024**2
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
    finally:os.close(fd)


@dataclass(frozen=True)
class Snapshot:
    pins: bytes
    states: bytes
    namespace: bytes
    old: object
    bulk_paths: bytes=b'[]'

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
        (bulk_pin if pin['path']in json.loads(snap.bulk_paths)else safe.pin)(root,pin)
        require(history.file_state(root,pin)==states[pin['path']],'Source430 changed during final hash')
    require(history.legacy.directory_files(root,PREFIX.rstrip('/'))==set(json.loads(snap.namespace)),
            'Source430 final namespace changed')
    return {'oldAndSource430BarriersVerified':True,'pinsRehashed':len(pins),'qualified':False}


def load_bindings(root,admission_path,admission_sha256,compiler,*,reproduction_path,
                  reproduction_sha256,compiler_import_context=None):
    require(admission_path==ADMISSION and reproduction_path==REPRODUCTION,'explicit Source430 roles required')
    require(all(isinstance(x,str)and re.fullmatch('[0-9a-f]{64}',x)for x in [admission_sha256,reproduction_sha256]),
            'two independent external Root digests required')
    activation_required() # Before historical loading; no NULL/fallback/native-context substitution.
    root=Path(root);pins={};states={};cache={};cached=0;bulk_paths=set();bulk_bytes=0;old_bindings=None;successful=False
    def capture(pin,*,bulk=False):
        nonlocal cached,bulk_bytes
        require(isinstance(pin,dict)and set(pin)=={'path','bytes','sha256'},'whole finite Source430 pin required')
        path=history.legacy.relative(pin['path']);require(path.startswith(PREFIX)or path==SIDECAR,'Source430 pin outside domain')
        before=history.file_state(root,pin)
        if path in pins:
            require(pins[path]==pin and states[path]==before and (path in bulk_paths)==bulk,'conflicting Source430 pin/role')
            return None if bulk else cache[path]
        if bulk:
            require(type(pin['bytes'])is int and pin['bytes']>=0 and len(bulk_paths)<16
                and bulk_bytes+pin['bytes']<=64*1024**2,'finite uncached bulk artifact bound exceeded')
            bulk_pin(root,pin);body=None;bulk_paths.add(path);bulk_bytes+=pin['bytes']
        else:
            body=safe.pin(root,pin);cache[path]=body;cached+=len(body)
        require(history.file_state(root,pin)==before,'Source430 rebound during read')
        pins[path]=dict(pin);states[path]=before
        require(len(pins)<=256 and cached<=32*1024**2,'finite Source430 metadata budget exceeded');return body
    def obj(pin):
        value=json.loads(capture(pin));require(isinstance(value,dict),'Source430 metadata object required');return value
    def external(path,digest):
        raw=safe.read(root,path);return obj(dict(path=path,bytes=len(raw),sha256=digest))
    try:
        admission=external(admission_path,admission_sha256)
        require(set(admission)=={'schema','rootIdentity','historyAdmission','captureIndex','captureAudit','comparisonAudit',
            'source69','overrides','formatterAudit','formatterRows','sidecar','qualification'}and admission['schema']==SCHEMA,
            'explicit Source430 admission schema required')
        s=root.lstat();require(admission['rootIdentity']==[s.st_dev,s.st_ino,s.st_uid,s.st_mode],'Source430 Root UNARMED/differs')
        reproduction=external(reproduction_path,reproduction_sha256)
        require(set(reproduction)=={'schema','admissionSHA256','historyReproduction','context'}and reproduction['schema']==REPRO_SCHEMA
            and reproduction['admissionSHA256']==admission_sha256 and compiler_import_context is not None
            and reproduction['context']==compiler_import_context,'Source430 independent same-run context required')
        q=admission['qualification'];require(set(q)==set(ACTIVATION)and q==ACTIVATION,'Source430 actual qualification pins differ')
        native=reproduction['historyReproduction'];require(native==ACTIVATION['nativeSourceV2'],
            'Source430 native Source-v2 must be the externally admitted actual role')
        old_admission=admission['historyAdmission']
        require(old_admission['path']==TOOLS+'tests/current-emission-native/ci-staging-admission.json'
            and native['path']==TOOLS+'tests/current-emission-native/ci-reproduction.json','immutable base admission roles differ')
        safe.pin(root,old_admission);native_value=json.loads(safe.pin(root,native))
        require(native_value['schema']==history.NIX_SOURCE_REPRODUCTION,'material-only/v1 is not native Source-v2')
        # Unchanged history validates all old raw/golden/Program72+3/Source/tool/barrier laws.
        old_bindings=history.load_bindings(root,old_admission['path'],old_admission['sha256'],compiler,
            reproduction_path=native['path'],reproduction_sha256=native['sha256'],compiler_import_context=compiler_import_context)
        require(len(old_bindings)==75,'derived-history base did not produce75')
        sample=next(iter(old_bindings.values()));old_pins=json.loads(sample.snapshot.pins_bytes);prefix=history.RAW_ROOT+'/'
        old_raw={p['path'][len(prefix):]:p for p in old_pins if p['path'].startswith(prefix)}
        source=obj(admission['source69']);require(set(source)=={'commit','rows'}and source['commit']==SOURCE_HEAD
            and hashlib.sha256(canonical(source['rows'])).hexdigest()==SOURCE69
            and native_value['compilerSource']==source['rows'],'Source430 physical native compiler Source69 differs')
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
        require(runtime['schema']=='compact-source430-seven-consumer-audit/v1'and runtime['tests']==TEST_NAMES
            and runtime['independentDataVerdict']==ORIGINAL_SEVEN_DATA_VERDICT and runtime['sourceHead']==SOURCE_HEAD
            and runtime['source69']==SOURCE69 and runtime['dependencyCustodyVerified']is True,'complete actual original7 authority required')
        for family,ordinal in [('owned_calls',40),('owned_values',42)]:
            require(runtime['compiledRust'][family]==new_rust[ordinal]['sha256']
                and runtime['ir'][family]==raw['outputs/fixture-%02d/contract/compact-rust-ir.json'%ordinal]['sha256'],
                'original7 must use exact formatted Rust/fresh IR')
        require(runtime['normalArtifacts']and runtime['testArtifacts']and runtime['sourceInputs'],
                'actual normal/test ELF/Source custody is absent')
        for pin in runtime['normalArtifacts']+runtime['testArtifacts']:capture(pin,bulk=True)
        for pin in runtime['sourceInputs']+[runtime['independentData'],runtime['cleanup']]:capture(pin)
        expected_policy={'schema':'root-source430-current75-input-policy/v1','source69':SOURCE69,'sourceHead':SOURCE_HEAD,
            'qualifiedFor':['CURRENT75_BYTE_EQUALITY_INPUTS'],'notQualifiedFor':['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE','FULL_DEFAULT_NIX_SUITE'],
            'captureIndexSHA256':CAPTURE_INDEX,'formatterAuditSHA256':FORMAT_AUDIT,'originalSevenAuditSHA256':q['originalSeven']['sha256']}
        require(policy==expected_policy,'Source430 external Root policy absent/broader/different')
        require(issuance['schema']=='root-source430-current75-input-issuance/v1'and issuance['policySHA256']==q['rootPolicy']['sha256']
            and issuance['source69']==SOURCE69 and issuance['sourceHead']==SOURCE_HEAD
            and issuance['admittedRawRosterSHA256']==hashlib.sha256(canonical(index['freshFiles'])).hexdigest()
            and issuance['expectedRust75SHA256']==hashlib.sha256(canonical(new_rust)).hexdigest(),'Root Source430 issuance differs')
        capture(issuance['signature']) # Signature authentication remains external Root authority, as in old reader.
        namespace=set(history.legacy.directory_files(root,PREFIX.rstrip('/')))
        require(namespace=={p for p in pins if p.startswith(PREFIX)},'Source430 namespace has missing/extra evidence')
        snap=Snapshot(canonical(list(pins.values())),canonical(states),canonical(sorted(namespace)),old_bindings,canonical(sorted(bulk_paths)));bindings={}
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
                (bulk_pin if pin['path']in bulk_paths else safe.pin)(root,pin)
