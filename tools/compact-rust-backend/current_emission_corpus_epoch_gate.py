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

"""Explicit 8a75 finite corpus overlay; old derived-audit-v2 is never reinterpreted.

External Root authentication of BOTH admission digests is required. This reader
checks immutable receipt consistency; it does not verify signatures, dispatch
products, create audit facts or qualify generated native consumers.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import current_emission_derived_gate as history

safe=history.safe
require=history.require
TOOLS=history.legacy.TOOLS
PREFIX=TOOLS+'tests/current-emission-corpus-8a75/'
ADMISSION=PREFIX+'admission.json'
REPRODUCTION=PREFIX+'reproduction.json'
SIDECAR=TOOLS+'current_emission_corpus_epoch_fixtures.json'
SCHEMA='compact-current-emission-corpus-epoch/v1'
REPRO_SCHEMA='compact-current-emission-corpus-epoch-reproduction/v1'
SIDECAR_SCHEMA='compact-current-emission-corpus-epoch-fixtures/v1'
SCHEME='8a75c3d1ad8c8390f78fc55faf61357377188b03'
CAPTURE_RESULT='7efbb7201dc145013f857dca49338f10f0e4e1a151b5436476f1c989a76563a2'
CAPTURE_AUDIT='7a6235f120268103edd67de597754e39de1ace00f604fe828b2e98138a82eb9c'
SOURCE69='f70b2ce4652196a824c1e552147b02a7e99ba84631dd85d5a38323c5b00c3c7c'
# Complete finite allowlist; logical paths never replace the historical bodies.
OVERRIDES={'outputs/fixture-40/compiler/contract-manifest.json': {'oldBytes': 24524, 'oldSHA256': '92bf0ebe41652b3abc4ba5a170b00468d886fe3a9734b63cf8d5944a61fbd285', 'bytes': 24524, 'sha256': '7254e99870f903a2538b2db19fd4a1d322c4c3812d87c4c608b64c0456b7cd42'}, 'outputs/fixture-40/contract/compact-rust-ir.json': {'oldBytes': 61158, 'oldSHA256': 'f7ae1b75f9d7bfc16c015fe874f95e88087805124c4102e4c16f40f66b184357', 'bytes': 61378, 'sha256': '15e40cafe9a0ed7204804e43e9648cde227922e0687ac704acd4021b54c6a309'}, 'outputs/fixture-40/contract/compact-rust-origins.raw.json': {'oldBytes': 70049, 'oldSHA256': '519e5c19014914407433dd25c05cf966270aadd63016611e97b50fddd59b4724', 'bytes': 70288, 'sha256': 'd9e87ca44602c9067c13479270bd12c178793661f73830a8c72f53d3d4d0f357'}, 'outputs/fixture-42/compiler/contract-manifest.json': {'oldBytes': 24680, 'oldSHA256': 'fe64398331f059e6cfdb8282baecdb17b101c879a8cda23d629be832ab9fa068', 'bytes': 24680, 'sha256': '7a25a02a5cf5b201badbaa95d8878935339de2ac588213f16eb78fdb124a8b69'}, 'outputs/fixture-42/contract/compact-rust-ir.json': {'oldBytes': 122624, 'oldSHA256': 'a4d62924cbfa4c4d1e5d3a20f14be8f6d48379dfdf2b1d953557524706f1362f', 'bytes': 123604, 'sha256': '91bdb049a6c32d229ecad5555dfae0f4a41ee596092522312b980b2d6534c0a9'}, 'outputs/fixture-42/contract/compact-rust-origins.raw.json': {'oldBytes': 85624, 'oldSHA256': 'd5cf66f91c01f341c2ec671a02397b730076623f2d3aa801e664206974e893e7', 'bytes': 86396, 'sha256': 'b07586045320c28b7d5f0bf16d0a16bf59a1b608a4c8af816b5bfa50e42ad183'}, 'outputs/fixture-42/contract/lib.rs': {'oldBytes': 39187, 'oldSHA256': 'c8501bd19cc37fbfb96aeeac4d553028ed25ea9404c25e34b0c396013d5ceac1', 'bytes': 40879, 'sha256': 'e9ae25f93a2df4328136aab4e4fb02fc67522989f6ed5a402b6a5d9759af9001'}}
TEST_NAMES={
 'owned_calls': ['owned_internal_interfaces_preserve_nested_argument_order_and_alias_reuse',
 'every_callback_failure_preserves_source_prefix_and_branch_skipping',
 'owned_helper_assertion_runs_after_its_callback_and_is_skipped_with_branch'],
 'owned_values': ['tests::generated_pure_owned_interfaces_roundtrip_nonempty_payloads',
 'owned_locals_defaults_branches_and_reuse_preserve_public_and_witness_order',
 'pure_aggregate_coercions_and_repeated_vector_arguments_match_reference',
 'pure_and_witness_failure_preserve_observed_prefix_write']}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()

def merge_raw(old,overrides,new_hashes):
    require(len(old)==10086 and set(old)==set(new_hashes),'full new raw namespace differs')
    require(set(overrides)==set(OVERRIDES),'only exact seven raw overrides are permitted')
    result={}
    for path,pin in old.items():
        expected=OVERRIDES.get(path)
        if expected is not None:
            require((pin['bytes'],pin['sha256'])==(expected['oldBytes'],expected['oldSHA256']),
                    'immutable old override predecessor differs')
            target=overrides[path]
            require(target==dict(path=PREFIX+'raw/'+path,bytes=expected['bytes'],sha256=expected['sha256']),
                    'new override physical path/body differs')
        else:target=pin
        require(new_hashes[path]==target['sha256'],'nonallowlisted raw drift or wrong override')
        result[path]=target
    return result


def runtime_audit(value,raw):
    require(set(value)=={'schema','rawReceipt','independentReview','tests','sourceInputs',
                        'normalArtifacts','sourceAndDependencyFootprintsVerified','rust','ir','compiledRust','scope'},
            'complete native-observation derived audit required')
    require(value['schema']=='compact-current75-native7-derived-audit/v1'
        and value['scope']=='DARWIN_NATIVE_SEVEN_ORIGINAL_ASSERTIONS_ONLY'
        and value['sourceAndDependencyFootprintsVerified'] is True,'native observation scope differs')
    require(value['tests']==TEST_NAMES and set(value['compiledRust'])==set(TEST_NAMES),'all exact seven original native test names and compiled Source roles required')
    for family,ordinal in [('owned_calls',40),('owned_values',42)]:
        prefix='outputs/fixture-%02d/contract/'%ordinal
        require(value['rust'][family]==raw[prefix+'lib.rs']['sha256']
            and value['ir'][family]==raw[prefix+'compact-rust-ir.json']['sha256'],
            'native observation used a different raw Rust/IR epoch')
    require(isinstance(value['sourceInputs'],list) and value['sourceInputs']
        and isinstance(value['normalArtifacts'],list) and value['normalArtifacts'],
        'native Source/normal artifact footprints absent')


@dataclass(frozen=True)
class Snapshot:
    pins: bytes
    states: bytes
    namespace: bytes
    old: object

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
        require(history.file_state(binding.root,pin)==states[pin['path']],
                'new corpus snapshot identity changed')
    for pin in json.loads(binding.case_pins):safe.pin(binding.root,pin)
    require(history.legacy.directory_files(binding.root,PREFIX.rstrip('/'))
        ==set(json.loads(binding.snapshot.namespace)),'new corpus namespace changed')


def expected_outputs(binding):
    unchanged(binding);pins={p['path']:p for p in json.loads(binding.snapshot.pins)}
    if binding.rust in pins:rust=safe.pin(binding.root,pins[binding.rust])
    else:rust=safe.pin(binding.root,next(p for p in json.loads(binding.base.pins_bytes) if p['path']==binding.rust))
    # Programs are explicitly inherited byte-for-byte, never a fallback oracle.
    _,programs=history.expected_outputs(binding.base)
    unchanged(binding);return rust,programs


def finish_batch(bindings):
    values=tuple(bindings.values());require(len(values)==75,'complete new epoch final barrier required')
    snap=values[0].snapshot;require(all(b.snapshot is snap for b in values),'mixed corpus snapshots')
    history.finish_batch(snap.old)
    root=values[0].root;states=json.loads(snap.states);pins=json.loads(snap.pins)
    for pin in pins:
        require(history.file_state(root,pin)==states[pin['path']],'new corpus final identity changed')
        safe.pin(root,pin)
        require(history.file_state(root,pin)==states[pin['path']],'new corpus changed during final hash')
    require(history.legacy.directory_files(root,PREFIX.rstrip('/'))==set(json.loads(snap.namespace)),
            'new corpus final namespace changed')
    return {'oldAndNewBarriersVerified':True,'newPinsRehashed':len(pins),'qualified':False}


def load_bindings(root,admission_path,admission_sha256,compiler,*,reproduction_path,
                  reproduction_sha256,compiler_import_context=None):
    root=Path(root)
    require(admission_path==ADMISSION and reproduction_path==REPRODUCTION,
            'explicit new corpus admission roles required')
    pins={};states={};cache={};cached=0;old_bindings=None;successful=False
    def capture(pin):
        nonlocal cached
        require(isinstance(pin,dict) and set(pin)=={'path','bytes','sha256'},'whole finite corpus pin required')
        path=history.legacy.relative(pin['path']);require(path.startswith(PREFIX) or path==SIDECAR,
            'new corpus metadata/override outside fixed namespace')
        before=history.file_state(root,pin)
        if path in pins:
            require(pins[path]==pin and states[path]==before,'conflicting new corpus pin');return cache[path]
        body=safe.pin(root,pin);require(history.file_state(root,pin)==before,'corpus pin rebound during read')
        pins[path]=dict(pin);states[path]=before;cache[path]=body;cached+=len(body)
        require(len(pins)<=256 and cached<=32*1024**2,'finite new corpus metadata budget exceeded')
        return body
    def obj(pin):
        value=json.loads(capture(pin));require(isinstance(value,dict),'new corpus metadata object required');return value
    def external(path,digest):
        require(isinstance(digest,str) and re.fullmatch('[0-9a-f]{64}',digest),'external Root digest required')
        raw=safe.read(root,path);return obj(dict(path=path,bytes=len(raw),sha256=digest))
    def history_pin(pin):
        require(isinstance(pin,dict) and set(pin)=={'path','bytes','sha256'},'exact historical admission pin required')
        return safe.pin(root,pin)
    try:
        admission=external(admission_path,admission_sha256)
        require(set(admission)=={'schema','rootIdentity','historyAdmission','capture','source69','overrides',
            'deltaAudit','formatter','runtimeAudit','qualification','sidecar'} and admission['schema']==SCHEMA,
            'explicit finite corpus epoch schema required')
        s=root.lstat();require(admission['rootIdentity']==[s.st_dev,s.st_ino,s.st_uid,s.st_mode],
            'new corpus Root identity is UNARMED or differs')
        reproduction=external(reproduction_path,reproduction_sha256)
        require(set(reproduction)=={'schema','epochAdmissionSHA256','historyReproduction','context'}
            and reproduction['schema']==REPRO_SCHEMA and reproduction['epochAdmissionSHA256']==admission_sha256
            and compiler_import_context is not None and reproduction['context']==compiler_import_context,
            'independent same-run context and epoch reproduction required')
        old_admission=admission['historyAdmission'];old_repro=reproduction['historyReproduction']
        require(old_admission['path']==history.legacy.TOOLS+'tests/current-emission-native/ci-staging-admission.json'
            and old_repro['path']==history.legacy.TOOLS+'tests/current-emission-native/ci-reproduction.json',
            'immutable historical admission roles differ')
        old_reproduction=json.loads(history_pin(old_repro));history_pin(old_admission)
        require(old_reproduction.get('schema')==history.NIX_SOURCE_REPRODUCTION,
            'new corpus requires authenticated native Source-v2, not legacy host material')
        old_bindings=history.load_bindings(root,old_admission['path'],old_admission['sha256'],compiler,
            reproduction_path=old_repro['path'],reproduction_sha256=old_repro['sha256'],
            compiler_import_context=compiler_import_context)
        require(len(old_bindings)==75,'historical verifier did not produce all75')
        sample=next(iter(old_bindings.values()));old_pins=json.loads(sample.snapshot.pins_bytes)
        prefix=history.RAW_ROOT+'/'
        old_raw={p['path'][len(prefix):]:p for p in old_pins if p['path'].startswith(prefix)}
        # Every old byte was checked by the unchanged old loader, including its
        # original72+3/ten-count/two-path/raw/Q/Source/format refusals.
        source=obj(admission['source69'])
        require(set(source)=={'commit','rows'} and source['commit']==SCHEME
            and hashlib.sha256(canonical(source['rows'])).hexdigest()==SOURCE69,
            'exact fresh8a Source69 corpus owner differs')
        require(old_reproduction['compilerSource']==source['rows'],
            'fresh native same-run compiler Source69 differs from new corpus owner')
        c=admission['capture'];require(set(c)=={'plan','actor','result','sourceReview','actualReview','authority',
            'signature','verification','material','roster'},'complete immutable capture evidence required')
        capture_values={key:capture(pin) for key,pin in c.items()}
        plan=json.loads(capture_values['plan']);result=json.loads(capture_values['result'])
        require(c['result']['sha256']==CAPTURE_RESULT and c['actualReview']['sha256']==CAPTURE_AUDIT,
            'only the independently audited fresh75 capture is admitted')
        require(result['authoritySHA256']==c['authority']['sha256'],'capture authority bytes differ')
        authority=json.loads(capture_values['authority'])
        require(authority['planSHA256']==c['plan']['sha256'] and authority['actorSHA256']==c['actor']['sha256']
            and authority['independentSourceReviewSHA256']==c['sourceReview']['sha256'],'capture authority Source/plan/actor join differs')
        require(result['planSHA256']==c['plan']['sha256'] and result['completed'] is True
            and result['guardsAfter'] is True and result['freshFileCount']==result['oldFileCount']==10086
            and result['missingRawPaths']==result['extraRawPaths']==[],'capture closure incomplete')
        require(plan['actorSHA256']==c['actor']['sha256'] and plan['sourceHead']==SCHEME
            and plan['rosterSHA256']==c['roster']['sha256'] and plan['materialSHA256']==c['material']['sha256']
            and plan['commands']==150 and plan['expectedFullIRPairs']==75,'capture owner/whole inputs differ')
        require(set(admission['overrides'])==set(OVERRIDES),'explicit seven logical/physical overrides required')
        raw=merge_raw(old_raw,admission['overrides'],result['freshFiles'])
        for p in admission['overrides'].values():capture(p)
        require(result['baselineDifferences']==[dict(path=k,oldSHA256=v['oldSHA256'],newSHA256=v['sha256'],
            oldBytes=v['oldBytes'],newBytes=v['bytes']) for k,v in sorted(OVERRIDES.items())],
            'raw changed-file list differs from exact audited seven')
        for ordinal,pair in enumerate(result['pairs']):
            require(pair==dict(ordinal=ordinal,rustExit=0,schemeExit=0,
                **{'compact-rust-ir.jsonEqual':True,'compact-rust-origins.raw.jsonEqual':True}),
                'all75 genuine IR/origin pair results required')
        require(len(result['pairs'])==75 and len(result['observations'])==150,'fresh capture150 coverage differs')
        for observation in result['observations']:
            status=observation['supervision'];closure=status['cleanup']
            require(type(observation['exit']) is int and observation['exit']==status['exit']==0
                and observation['dispatchError'] is None and observation['captureErrors']==[]
                and status['limitError'] is None and status['pipeError'] is None
                and closure['closureConfirmed'] is True and closure['leaderReaped'] is True
                and closure['errors']==closure['survivors']==[],'fresh command/closure failure')
        delta=obj(admission['deltaAudit'])
        require(delta=={'schema':'compact-current75-case40-case42-delta-audit/v1',
            'verdict':'ACCEPT_EXACT_CASE40_CASE42_SOURCE_DELTAS_ONLY','captureResultSHA256':CAPTURE_RESULT,
            'source69SHA256':SOURCE69,'overrides':OVERRIDES,'scope':'SOURCE_DELTA_ONLY_NO_RUNTIME_EQUIVALENCE'},
            'explicit subsequent delta acceptance required; capture HOLD alone is insufficient')
        runtime=obj(admission['runtimeAudit']);runtime_audit(runtime,raw)
        for key in ('rawReceipt','independentReview'):capture(runtime[key])
        native_review=obj(runtime['independentReview'])
        require(native_review.get('verdict')=='ACCEPT_CASE40_CASE42_NATIVE_SEVEN_ASSERTIONS_ONLY'
            and native_review.get('findings')==[]
            and native_review.get('inputResultSHA256')==runtime['rawReceipt']['sha256'],
            'independent actual native7 review/result binding required')
        for pin in runtime['sourceInputs']+runtime['normalArtifacts']:capture(pin)
        sidecar=obj(admission['sidecar']);require(admission['sidecar']['path']==SIDECAR
            and set(sidecar)=={'schema','entries'} and sidecar['schema']==SIDECAR_SCHEMA
            and isinstance(sidecar['entries'],list) and len(sidecar['entries'])==75,
            'UNREGISTERED new corpus sidecar or incomplete75 map')
        formatter=obj(admission['formatter']);require(set(formatter)=={'schema','job','audit','rows'}
            and formatter['schema']=='compact-current-emission-corpus-format/v1','explicit fresh75 formatter required')
        job=obj(formatter['job']);fmt_audit=obj(formatter['audit'])
        require(job.get('schema')=='compact-current-emission-format-job/v1'
            and set(fmt_audit)=={'schema','jobSHA256','captureResultSHA256','verdict','actualResult','independentReview'}
            and fmt_audit['schema']=='compact-current75-format-derived-audit/v1'
            and fmt_audit['jobSHA256']==formatter['job']['sha256']
            and fmt_audit['captureResultSHA256']==CAPTURE_RESULT
            and fmt_audit['verdict']=='ACCEPT_ALL75_FRESH_FORMAT_COMMANDS_ONLY',
            'new formatter independent actual audit required')
        capture(fmt_audit['actualResult']);fmt_review=obj(fmt_audit['independentReview'])
        require(fmt_review.get('verdict')=='ACCEPT_FRESH_ALL75_FORMATTING_ONLY' and fmt_review.get('findings')==[]
            and fmt_review.get('inputResultSHA256')==fmt_audit['actualResult']['sha256']
            and fmt_review.get('jobSHA256')==formatter['job']['sha256'], 'format actual review/job/result joins differ')
        entries=history.indexed(sidecar['entries'],'ordinal');formats=history.indexed(formatter['rows'],'ordinal');jobs=history.indexed(job.get('phases'),'ordinal')
        require(set(entries)==set(formats)==set(jobs)==set(range(75)),'new75 formatter/staging coverage differs')
        cohort=json.loads(safe.read(root,history.legacy.COHORT));new_rust={};selected={}
        for ordinal,row in enumerate(cohort):
            base=old_bindings[root/row['original']];entry=entries[ordinal];fmt=formats[ordinal];phase=jobs[ordinal]
            require(set(entry)=={'ordinal','original','currentSHA256','rust','programs'}
                and entry['original']==row['original'] and entry['currentSHA256']==row['currentSHA256'],
                'new epoch Source selector differs')
            raw_rust=raw['outputs/fixture-%02d/contract/lib.rs'%ordinal]
            if ordinal==42:
                require(entry['rust']['path']==PREFIX+'golden/fixture-42/lib.rs','new expected Rust42 role differs');capture(entry['rust'])
            else:
                require(entry['rust']==next(p for p in json.loads(base.pins_bytes) if p['path']==base.rust),
                    'unaffected formatted Rust oracle changed')
            old_programs=[next(p for p in json.loads(base.pins_bytes) if p['path']==path) for path in base.programs]
            require(entry['programs']==old_programs,'all67 complete old program bytes must remain explicit')
            require(fmt==dict(ordinal=ordinal,rawRust=dict(raw_rust,path='outputs/fixture-%02d/contract/lib.rs'%ordinal),
                              formattedRust=entry['rust'],jobOrdinal=ordinal),'fresh raw/format map differs')
            require(phase.get('rawSHA256')==raw_rust['sha256'] and phase.get('formattedSHA256')==entry['rust']['sha256']
                and isinstance(phase.get('argv'),list) and phase['argv'] and isinstance(phase.get('cwd'),str),
                'genuine formatter raw/output/argv/cwd joins required')
            history.legacy.successful({k:phase[k] for k in history.legacy.STATUS_KEYS})
            new_rust[ordinal]=entry['rust'];selected[ordinal]=(row,base,entry)
        for family,ordinal in [('owned_calls',40),('owned_values',42)]:
            authority=runtime['compiledRust'][family]
            require(set(authority)=={'kind','sha256'} and authority['kind'] in ('RAW_EXACT','FORMATTED_WITH_RECORD'),
                'explicit native compiled-Rust authority required')
            expected=raw['outputs/fixture-%02d/contract/lib.rs'%ordinal]['sha256'] if authority['kind']=='RAW_EXACT' else new_rust[ordinal]['sha256']
            require(authority['sha256']==expected,'native compiled Rust does not join exact raw or formatted authority')
        qual=admission['qualification'];require(set(qual)=={'receipt','signature'},'scoped Root qualification/signature pins required')
        qualification=obj(qual['receipt']);capture(qual['signature'])
        require(qualification=={'schema':'root-qualified-current75-corpus-epoch/v1','epoch':SCHEME,
            'captureResultSHA256':CAPTURE_RESULT,'captureAuditSHA256':CAPTURE_AUDIT,
            'deltaAuditSHA256':admission['deltaAudit']['sha256'],'formatJobSHA256':formatter['job']['sha256'],
            'formatAuditSHA256':formatter['audit']['sha256'],'runtimeAuditSHA256':admission['runtimeAudit']['sha256'],
            'source69SHA256':SOURCE69,'rawRosterSHA256':hashlib.sha256(canonical(result['freshFiles'])).hexdigest(),
            'expectedRust75SHA256':hashlib.sha256(canonical(new_rust)).hexdigest(),
            'qualifiedFor':['CURRENT75_BYTE_EQUALITY_INPUTS'],'notQualifiedFor':['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE']},
            'new Root qualification absent or broader/different scope')
        namespace=set(history.legacy.directory_files(root,PREFIX.rstrip('/')))
        require(namespace=={p for p in pins if p.startswith(PREFIX)},'new corpus has undeclared extra evidence/overrides')
        snap=Snapshot(canonical(list(pins.values())),canonical(states),canonical(sorted(namespace)),old_bindings)
        bindings={}
        for ordinal,(row,base,entry) in selected.items():
            case=[p for p in admission['overrides'].values() if '/fixture-%02d/'%ordinal in p['path']]
            if ordinal==42:case.append(entry['rust'])
            bindings[root/row['original']]=Binding(root,base,entry['rust']['path'],tuple(p['path'] for p in entry['programs']),snap,canonical(case))
        unchanged(next(iter(bindings.values())));successful=True;return bindings
    finally:
        # A failed new admission cannot discard the already-loaded old closure.
        if not successful and old_bindings is not None:
            history.finish_batch(old_bindings)
            for pin in pins.values():
                require(history.file_state(root,pin)==states[pin['path']],'failed epoch load changed a pin');safe.pin(root,pin)
