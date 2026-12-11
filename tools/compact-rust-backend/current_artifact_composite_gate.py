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

"""Finite historical capture bridge for two current native consumers.

No producer, execution, signature verifier or qualification issuer. Root supplies
immutable external authority only after authenticating the actual audit, separate
reassessment, scoped qualification and formatter execution. A self-consistent
sidecar/admission is insufficient. Raw absolute execution facts remain unchanged;
staging paths alone are relative. Native host qualification does not transfer.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat

import current_artifact_gate as gate

SCHEMA = 'compact-first-two-current-artifacts-composite/v1'
RUST = 'd9a08e13ab5aa1ab838a860534ec4602105379d3'
SCHEME = '94760a5162319a6c1cb563d9dc70a1528665f0ee'
INPUT = 'f1e05e0867ded198b47f8c478e2c6c7cf3ae0107'
PAIRS = {'owned_calls': (40,131), 'owned_values': (42,132)}
ENTRY_KEYS = {'family','currentSourceSHA256','compositeAdmission','outputPrefix',
              'formatResult','assets','programs','consumerInputs','sdkInputs','capture'}
AUTHORITY_KEYS = {'admission','rawReview','reassessment','actualReview','qualification','formatResult'}
RAW_KEYS = {'plan','actor','sourceReview','go','goSignature','result','completed','manifest','terminal','cohort','case'}
LINEAGE_KEYS = {'rustCommit','schemeCommit','inputCommit','rustSource69','schemeSource69',
                'rustArtifacts','schemeArtifacts','runtimeInputs','currentInputs'}
VERIFIED = {'signatureVerified','sourceReviewVerified','terminalGroupsVerified','full75RawIntegrityVerified',
            'reassessmentActualVerified','scopedQualificationVerified','runtime836Verified',
            'helperClosureVerified','formatterExecutionVerified','noHistoricalCreditTransferred'}


def require(value,message):gate.require(value,message)
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def content(left,right):return (left['bytes'],left['sha256']) == (right['bytes'],right['sha256'])
def absolute(value):return isinstance(value,str) and Path(value).is_absolute() and str(Path(os.path.normpath(value)))==value

def relative(value):
    require(isinstance(value,str) and value and not Path(value).is_absolute()
            and str(Path(value))==value and not set(Path(value).parts)&{'.','..'}, 'unsafe composite Software role')
    return value


def indexed(rows):
    require(isinstance(rows,list), 'composite inventory required')
    result={}
    for row in rows:
        require(isinstance(row,dict) and set(row)==gate.PIN_KEYS, 'incomplete composite inventory pin')
        relative(row['path']);require(row['path'] not in result, 'duplicate composite inventory path')
        require(type(row['bytes']) is int and row['bytes']>=0
                and isinstance(row['sha256'],str) and re.fullmatch('[0-9a-f]{64}',row['sha256']), 'invalid composite inventory pin')
        result[row['path']]=row
    return result


def directory_files(root,relative_directory):
    relative(relative_directory);path=root
    for part in Path(relative_directory).parts:
        path/=part;require(stat.S_ISDIR(path.lstat().st_mode), 'composite capture directory alias')
    files=set()
    for directory,children,names in os.walk(path,followlinks=False,onerror=gate.sdk_walk_error):
        for name in children:
            require(stat.S_ISDIR((Path(directory)/name).lstat().st_mode), 'composite capture child alias')
        for name in names:
            local=(Path(directory)/name).relative_to(root).as_posix();gate.ordinary(root,local);files.add(local)
    return files


@dataclass(frozen=True)
class CompositeEpochExpectation:
    """Externally authenticated Root pins, never derived from entry metadata.

    pin_bytes contains exactly AUTHORITY_KEYS descriptor objects. Root must verify
    actual signed authority and full75/reassessment/formatter evidence first. In
    particular qualification is a genuine existing scoped Root receipt, not a
    receipt manufactured or authenticated by this JSON reader. No Q is supplied.
    """
    rust_commit: str
    scheme_commit: str
    source_commit: str
    source_root: Path
    source_root_identity: tuple
    pin_bytes: bytes

    @property
    def pins(self):return json.loads(self.pin_bytes)


def check_epoch_root(root,expectation):
    require(isinstance(expectation,CompositeEpochExpectation), 'explicit composite Root authority required')
    require((expectation.rust_commit,expectation.scheme_commit,expectation.source_commit)==(RUST,SCHEME,INPUT),
            'unreviewed composite epochs')
    require(isinstance(expectation.source_root,Path) and root.is_absolute()
            and root==Path(os.path.normpath(str(root)))==expectation.source_root, 'composite staging root differs')
    for ancestor in reversed((root,*root.parents)):
        require(stat.S_ISDIR(ancestor.lstat().st_mode), 'composite staging ancestor alias')
    value=root.lstat()
    require(type(expectation.source_root_identity) is tuple and len(expectation.source_root_identity)==4
            and all(type(v) is int for v in expectation.source_root_identity)
            and (value.st_dev,value.st_ino,value.st_uid,value.st_mode)==expectation.source_root_identity,
            'composite staging identity changed')
    require(type(expectation.pin_bytes) is bytes and isinstance(expectation.pins,dict)
            and set(expectation.pins)==AUTHORITY_KEYS, 'incomplete external composite authority')
    for row in expectation.pins.values():indexed([row])


def check_namespace(binding):
    capture=binding.entry['capture']
    require(directory_files(binding.root,capture['directory'])=={p['path'] for p in capture['files']},
            'composite capture namespace changed')


def validate_entry(root,entry,registration,expectation):
    check_epoch_root(root,expectation)
    require(isinstance(entry,dict) and set(entry)==ENTRY_KEYS and entry['family'] in PAIRS,
            'partial or unknown composite entry')
    family=gate.FAMILIES[entry['family']];ordinal,file_count=PAIRS[entry['family']]
    local=family['directory']+'/current/';original=family['original']
    current=str(Path(original).with_suffix('.ledger9.compact'));prefix='outputs/fixture-%02d'%ordinal
    require(entry['outputPrefix']==prefix and registration.source==root/original
            and registration.current_source==root/current and registration.current_source_sha256==entry['currentSourceSHA256'],
            'composite Source/prefix identity differs')
    gate.custody.check_input_fingerprints([registration])
    require(entry['compositeAdmission']==expectation.pins['admission']
            and entry['compositeAdmission']['path']==local+'epoch/composite-admission.json', 'unadmitted composite entry')
    require(entry['formatResult']==expectation.pins['formatResult'], 'unadmitted composite formatter')
    pins=[]
    def data(row):
        value=gate.pin(root,row);pins.append(row);return value
    def obj(row):
        value=json.loads(data(row));require(isinstance(value,dict), 'composite object required');return value
    admission=obj(entry['compositeAdmission'])
    require(set(admission)=={'schema','family','entrySHA256','stagingRootIdentity','raw','lineage','assessment','formatResult','verified'}
            and admission['schema']=='compact-first-two-current-composite-admission/v1'
            and admission['family']==entry['family'], 'explicit composite admission schema required')
    require(admission['entrySHA256']==hashlib.sha256(canonical({k:v for k,v in entry.items() if k!='compositeAdmission'})).hexdigest(),
            'composite entry differs from Root admission')
    require(admission['stagingRootIdentity']==list(expectation.source_root_identity), 'admitted staging identity differs')
    require(isinstance(admission['verified'],dict) and set(admission['verified'])==VERIFIED
            and all(v is True for v in admission['verified'].values()), 'Root verification incomplete')
    assessment=admission['assessment']
    require(isinstance(assessment,dict) and set(assessment)=={'rawReview','reassessment','actualReview','qualification'}
            and all(assessment[k]==expectation.pins[k] for k in assessment), 'unadmitted assessment/qualification')
    reports={k:obj(row) for k,row in assessment.items()}
    raw=admission['raw'];require(isinstance(raw,dict) and set(raw)==RAW_KEYS, 'incomplete immutable raw evidence')
    documents={k:obj(v) for k,v in raw.items() if k not in ('actor','goSignature')}
    actor=data(raw['actor']);require(data(raw['goSignature']), 'raw signed GO missing')
    plan=documents['plan'];result=documents['result'];manifest=documents['manifest'];completed=documents['completed']
    require(plan.get('schema')=='fresh-current75-compiler-capture-only-plan/v1'
            and (plan.get('compilerSourceCommit'),plan.get('schemeSourceCommit'),plan.get('currentInputCommit'))==(RUST,SCHEME,INPUT),
            'raw composite plan epochs differ')
    require(documents['sourceReview'].get('verdict')=='ACCEPT_SOURCE_ONLY_BOUND_FRESH75_COMPILER_CAPTURE'
            and documents['sourceReview'].get('findings')==[]
            and documents['sourceReview'].get('inputPlanSHA256')==raw['plan']['sha256']
            and documents['sourceReview'].get('inputDriverSHA256')==hashlib.sha256(actor).hexdigest()
            and documents['go'].get('inputPlanSHA256')==raw['plan']['sha256']
            and documents['go'].get('inputDriverSHA256')==raw['actor']['sha256']
            and documents['go'].get('reviewSHA256')==raw['sourceReview']['sha256'], 'raw actor/plan/review/GO join differs')
    require(documents['go'].get('compilerSourceCommit')==RUST and documents['go'].get('currentInputCommit')==INPUT
            and documents['go'].get('limits')==plan.get('limits')
            and documents['go'].get('cohort75SHA256')==raw['cohort']['sha256'], 'raw GO epoch/cohort/limits differ')
    require(all((d.get('compilerSourceCommit'),d.get('currentInputCommit'))==(RUST,INPUT) for d in (result,manifest,documents['case'])),
            'raw result/case epochs differ')
    require(completed.get('allCommandsAssessed') is True and completed.get('allCommandsPassed') is False
            and completed.get('freshCommands')==75 and completed.get('freshCompilerCapturesPassed')==72
            and completed.get('finalGuardPassed') is True, 'raw72/3 history changed')
    require(all(d.get('qualified') is False and d.get('sourceLabelNormalization') is False for d in (result,manifest,completed,documents['case']))
            and result.get('currentConsumerQualified') is False and completed.get('currentConsumerQualified') is False
            and result.get('previousPhaseCredit')==manifest.get('previousPhaseCredit')==completed.get('previousPhaseCredit')==0,
            'raw qualification hold changed')
    terminal=documents['terminal']
    require(type(terminal.get('terminalExit')) is int and terminal['terminalExit']==1
            and terminal.get('limitError') is None and terminal.get('survivingControlledProcesses')==[]
            and terminal.get('resultSHA256')==raw['result']['sha256']
            and terminal.get('completedSHA256')==raw['completed']['sha256']
            and all(type(terminal.get(key)) is int and terminal[key]==expected for key,expected in (
                ('compilerInvocations',75),('compilerExitsZero',75),('postAssessmentPass',72)))
            and terminal.get('postAssessmentRed')==[54,67,69], 'raw failed assessment terminal changed')
    require(reports['rawReview'].get('verdict')=='ACCEPT_EVIDENCE_INTEGRITY_WITH_ASSESSMENT_RED'
            and reports['rawReview'].get('inputResultSHA256')==raw['result']['sha256'], 'raw integrity review differs')
    reassessment=reports['reassessment']
    require(reassessment.get('schema')=='read-only-current75-ten-count-two-path-reassessment/v1'
            and reassessment.get('status')=='READONLY_CAPTURE_PREDICATES_PASS_WITH_TEN_COUNTS_TWO_PATHS'
            and reassessment.get('originalExit')==1 and reassessment.get('originalAssessmentPASS')==72
            and reassessment.get('originalAssessmentRED')==[54,67,69]
            and reassessment.get('readonlyCasesAssessed')==75 and reassessment.get('exactCurrentSuccessors')==10
            and reassessment.get('unchangedHistoricalCounts')==57 and len(reassessment.get('diagnosticPathMappings',[]))==2
            and reassessment.get('failedV2Preserved') is True and reassessment.get('sourceOrRawChanged') is False
            and reassessment.get('qualificationIssued') is False and content(reassessment['originalResultUnchanged'],raw['result']),
            'separate read-only reassessment absent or changed')
    # actualReview and qualification are genuine opaque Root-authority documents;
    # authenticity/full closure/scoped verdict are explicit external admission duties.
    require(reports['actualReview'] and reports['qualification'], 'real actual audit and scoped qualification required')
    lineage=admission['lineage'];require(isinstance(lineage,dict) and set(lineage)==LINEAGE_KEYS, 'incomplete split lineage')
    require((lineage['rustCommit'],lineage['schemeCommit'],lineage['inputCommit'])==(RUST,SCHEME,INPUT), 'split lineage epochs differ')
    rust69=obj(lineage['rustSource69']);scheme69=obj(lineage['schemeSource69'])
    require(rust69.get('sourceCommit')==RUST and scheme69.get('buildCommit')==SCHEME
            and rust69.get('rows')==scheme69.get('rows') and len(rust69['rows'])==69
            and set(indexed(rust69['rows']))==gate.COMPILER_PATHS, 'Source69 equality differs')
    for row in rust69['rows']:data(row)
    rust_artifacts=obj(lineage['rustArtifacts']);scheme_artifacts=obj(lineage['schemeArtifacts'])
    require(rust_artifacts.get('sourceCommit')==RUST and len(rust_artifacts.get('artifacts',[]))==4
            and scheme_artifacts.get('sourceCommit')==SCHEME and len(scheme_artifacts.get('artifacts',[]))==63
            and rust_artifacts.get('borrowedSchemeSourceCommit')==SCHEME, 'split4/63 artifact lineage differs')
    indexed(rust_artifacts['artifacts']);indexed(scheme_artifacts['artifacts'])
    require(sum(r['path']=='cargo-target/debug/compactc' for r in rust_artifacts['artifacts'])==1, 'Rust compiler image absent')
    for key,field in [('compilerArtifacts','rustArtifacts'),('borrowedScheme','schemeArtifacts'),('futureSource69','rustSource69'),
                      ('source69','schemeSource69'),('runtimeEquivalence','runtimeInputs'),('currentInputs','currentInputs')]:
        require(content(plan[key],lineage[field]), 'lineage no longer references raw plan')
    require(content(manifest['compilerArtifacts'],lineage['rustArtifacts']) and content(rust_artifacts['borrowedSchemeManifest'],lineage['schemeArtifacts']),
            'raw compiler/borrowed lineage differs')
    runtime=obj(lineage['runtimeInputs']);inputs=obj(lineage['currentInputs'])
    require(runtime.get('sourceCommit')==RUST and len(runtime.get('rows',[]))==836 and len(inputs.get('rows',[]))==152,
            'runtime836/current152 incomplete')
    runtime_rows=[]
    for row in runtime['rows']:
        require(row.get('kind')=='file', 'unexpected runtime input role')
        runtime_rows.append({k:row[k] for k in gate.PIN_KEYS})
    runtime_by=indexed(runtime_rows)
    for row in runtime_rows:data(row)
    current_rows=[]
    for row in inputs['rows']:
        require(row['path']==str(Path(plan['currentRoot'])/relative(row['relativePath'])), 'raw current input path changed')
        current_rows.append(dict(path=row['relativePath'],bytes=row['bytes'],sha256=row['sha256']))
    indexed(current_rows)
    for row in current_rows:data(row)
    phases=result.get('phases');require(isinstance(phases,list) and len(phases)==75, 'complete75 phase metadata required')
    phase_by={x['ordinal']:x for x in phases};require(set(phase_by)==set(range(75)), 'phase ordinal coverage differs')
    require(all(x.get('exit')==0 and x.get('limitError') is None and x.get('postcheckError') is None
                and x.get('survivingGroupPids')==[]
                and x.get('qualified') is False for x in phases), 'failed raw compiler phase')
    expected_semantics={i:('RED_RETAINED' if i in (54,67,69) else 'PASS_FRESH_COMPILER_CAPTURE_ONLY') for i in range(75)}
    require({i:p.get('semantic') for i,p in phase_by.items()}==expected_semantics, 'raw72/3 phase semantics changed')
    phase=phase_by[ordinal]
    require(phase.get('semantic')=='PASS_FRESH_COMPILER_CAPTURE_ONLY', 'selected current raw phase not PASS')
    require(all(absolute(plan[k]) for k in ('compilerRoot','currentRoot','freshRoot')), 'absolute raw execution roots required')
    require(phase.get('cwd')==plan['currentRoot'] and phase.get('originalSource')==original
            and phase.get('currentSource')==current and phase.get('currentSHA256')==entry['currentSourceSHA256']
            and phase.get('argv')==[str(Path(plan['compilerRoot'])/'cargo-target/debug/compactc'),'--target','rust','--skip-zk',
                '--feature-zkir-v3',*registration.frontend_flags,current,str(Path(plan['freshRoot'])/prefix)], 'raw absolute argv/cwd or relative Source changed')
    cohort=documents['cohort'];require(isinstance(cohort.get('cases'),list) and len(cohort['cases'])==75, 'full75 frozen cohort metadata required')
    require({c.get('ordinal') for c in cohort['cases']}==set(range(75)), 'frozen cohort ordinal coverage differs')
    case=cohort['cases'][ordinal];record=documents['case'];registry=case['registryRow']
    require(case['ordinal']==ordinal and case['outputRelative']==prefix and case['programs']==[]
            and record.get('case')==ordinal and record.get('registryRow')==registry
            and registry['source']==original and registry['source_sha256']==registration.source_sha256
            and registry['current_source']==current and registry['current_source_sha256']==entry['currentSourceSHA256']
            and registry['frontend_flags']==list(registration.frontend_flags), 'frozen Source pair/case differs')
    require(all(content(d['cohort75'],raw['cohort']) for d in (plan,result,manifest)), 'raw cohort pin differs')
    raw_by=indexed(manifest['rows']);require(len(raw_by)==10086, 'full75 inventory metadata incomplete')
    subset={k:v for k,v in raw_by.items() if k.startswith(prefix+'/')}
    lock='outputs/.fixture-%02d.compactc.lock'%ordinal
    require(indexed(record['rows'])==dict(subset,**{lock:dict(path=lock,bytes=0,sha256=hashlib.sha256(b'').hexdigest())})
            and len(subset)==file_count, 'case/global raw namespace differs')
    capture=entry['capture'];require(isinstance(capture,dict) and set(capture)=={'directory','files'}
            and capture['directory']==local+'capture' and isinstance(capture['files'],list), 'explicit family raw capture required')
    mapped={}
    for row in capture['files']:
        require(isinstance(row,dict) and set(row)==gate.PIN_KEYS|{'producerPath'} and row['producerPath'] in subset
                and row['producerPath'] not in mapped and row['path']==capture['directory']+'/'+row['producerPath'][len(prefix)+1:]
                and content(row,subset[row['producerPath']]), 'raw staging mapping differs')
        data({k:row[k] for k in gate.PIN_KEYS});mapped[row['producerPath']]=row
    require(set(mapped)==set(subset) and directory_files(root,capture['directory'])=={x['path'] for x in mapped.values()}, 'partial or extra family capture')
    generated_runtime={k[len(prefix+'/contract/'):]:v for k,v in subset.items() if k.startswith(prefix+'/contract/runtime-rs/') or k.startswith(prefix+'/contract/runtime-rs-macros/')}
    require(len(generated_runtime)==122 and all(k in runtime_by and content(v,runtime_by[k]) for k,v in generated_runtime.items()), 'generated runtime122 differs')
    require(entry['programs']==[] and not any(k.startswith(prefix+'/contract/checked-programs/') for k in subset), 'unexpected checked program')
    require(record.get('assessment',{}).get('emittedOnly') is True
            and record['assessment'].get('programs')==[] and record['assessment'].get('runtimeDistributionFiles')==122,
            'raw case assessment changed')
    formatted=obj(entry['formatResult'])
    require(admission['formatResult']==entry['formatResult'] and formatted.get('schema')=='compact-first-two-current-format/v1', 'explicit actual format evidence required')
    job=obj(formatted['job']);require(job.get('schema')=='compact-first-two-current-format-job/v1', 'real formatter job required')
    tool=job.get('tool',{});require(absolute(tool.get('executable')) and isinstance(tool.get('version'),str) and bool(tool['version'])
            and isinstance(tool.get('sha256'),str) and re.fullmatch('[0-9a-f]{64}',tool['sha256']), 'admitted formatter tool missing')
    rows=[r for r in formatted.get('rows',[]) if r.get('originalSource')==original]
    jobs=[j for j in job.get('phases',[]) if j.get('family')==entry['family']]
    require(len(rows)==len(jobs)==1, 'unique family formatter execution required')
    row=rows[0];phase=jobs[0]
    require(row.get('format')==phase and phase.get('rawSHA256')==entry['assets']['rawRust']['sha256']
            and phase.get('formattedSHA256')==entry['assets']['rust']['sha256']
            and absolute(phase.get('cwd')) and absolute(phase.get('path'))
            and phase.get('argv')==[tool['executable'],'--edition','2024',phase['path']], 'formatter command/hash join differs')
    return gate._validate_payload(root,entry,registration,expectation,pins,raw_by,prefix)


def load_bindings(root,sidecar,value,expectations):
    require(set(value)=={'schema','entries'} and value['schema']==SCHEMA and isinstance(value['entries'],list), 'unknown composite sidecar')
    require(all(isinstance(e,dict) for e in value['entries']), 'invalid composite entry')
    require(value['entries'], 'UNREGISTERED current composite artifacts; no consumer can qualify')
    require(len({e.get('family') for e in value['entries']})==len(value['entries'])
            and all(e.get('family') in PAIRS for e in value['entries']), 'unknown/duplicate composite family')
    require(isinstance(expectations,dict) and set(expectations)=={e['family'] for e in value['entries']}
            and all(isinstance(e,CompositeEpochExpectation) for e in expectations.values()), 'explicit composite Root expectations required')
    original=json.loads(gate.read(root,'tools/compact-rust-backend/fixture_registry.json'))
    require(len(original.get('sources',[]))==291, 'original291 identity count changed')
    for row in original['sources']:row.pop('current_source',None);row.pop('current_source_sha256',None)
    require(hashlib.sha256(canonical(original)).hexdigest()==gate.ORIGINAL_FIELDS_SHA256, 'original291 registry fields changed')
    registrations={r.source.relative_to(root).as_posix():r for r in gate.inventory.source_registry(root)}
    bindings=[]
    for entry in value['entries']:
        binding=validate_entry(root,entry,registrations[gate.FAMILIES[entry['family']]['original']],expectations[entry['family']])
        extra=[]
        for path in (sidecar,'tools/compact-rust-backend/fixture_registry.json'):
            data=gate.read(root,path);extra.append(dict(path=path,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        binding=gate.CurrentBinding(root,binding.registration,binding.entry_bytes,json.dumps(binding.pins+tuple(extra),sort_keys=True).encode(),
                                    binding.root_identity,binding.compiler_epoch_expectation)
        gate.unchanged(binding);bindings.append(binding)
    return tuple(bindings)
