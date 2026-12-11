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

"""Synthetic receipt consistency only; no compiler/formatter/Cargo/SDK execution."""
import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import unittest
from unittest import mock

import current_emission_derived_gate as gate
import check_fixture_outputs as checker
import fixture_inventory as inventory
import test_current_emission_gate as fixtures


class DerivedEmissionTests(unittest.TestCase):
    def setUp(self):
        # Reuse an ordinary finite75 temporary fixture, not its tests or products.
        fixture=fixtures.CurrentEmissionTests('test_positive_all75_exact_original_and_current_identities')
        fixture.setUp();self.addCleanup(fixture.doCleanups);self.fixture=fixture
        self.root=fixture.root;self.put=fixture.put;self.json=fixture.json;self.cohort=fixture.cohort
        self.frozen={'compilerSourceCommit':gate.RUST,'currentInputCommit':gate.INPUT,'cases':[],
            'referenceEpochsCredit':0,'automaticLedger9HelperSelection':False}
        self.plan={'schema':'fresh-current75-compiler-capture-only-plan/v1','compilerSourceCommit':gate.RUST,
            'schemeSourceCommit':gate.SCHEME,'currentInputCommit':gate.INPUT,'compilerRoot':'/historical/rust',
            'freshRoot':'/historical/capture','evidence':'/historical/evidence','currentRoot':'/historical/workspace','limits':{'phaseSeconds':120},'commands':[]}
        self.result={'compilerSourceCommit':gate.RUST,'currentInputCommit':gate.INPUT,'previousPhaseCredit':0,
            'sourceLabelNormalization':False,'qualified':False,'currentConsumerQualified':False,'phases':[]}
        self.completed={'allCommandsAssessed':True,'allCommandsPassed':False,'freshCommands':75,'freshCompilerCapturesPassed':72,
            'selectedOriginals':75,'previousPhaseCredit':0,'finalGuardPassed':True,'sourceLabelNormalization':False,
            'qualified':False,'currentConsumerQualified':False,'RootTerminalObservationAndIndependentActualAuditRequired':True}
        self.manifest={'compilerSourceCommit':gate.RUST,'currentInputCommit':gate.INPUT,'previousPhaseCredit':0,
            'sourceLabelNormalization':False,'qualified':False,'captureRoot':'/historical/evidence/captured-software','rows':[]}
        self.case_records=[];self.sidecar={'schema':'compact-current-emission-derived-fixtures/v2','entries':[]}
        self.formatter={'schema':'compact-current-emission-derived-format/v1','rows':[]};self.job={'schema':'compact-current-emission-format-job/v1','phases':[]}
        self.count_rows=[]
        for ordinal,row in enumerate(self.cohort):
            old=fixture.reference_entries[ordinal];prefix='outputs/fixture-%02d'%ordinal
            registry={'source':row['original'],'source_sha256':row['originalSHA256'],'current_source':row['current'],
                'current_source_sha256':row['currentSHA256'],'frontend_flags':row['flags']}
            programs=[];staged_programs=[];raw_rows=[]
            def raw(path,contents):
                stored=self.put(gate.RAW_ROOT+'/'+prefix+'/'+path,contents)
                value=dict(stored,path=prefix+'/'+path);raw_rows.append(value);return value
            raw_rust=raw('contract/lib.rs',(self.root/old['rust']['path']).read_bytes())
            raw_ir=raw('contract/compact-rust-ir.json','{"schema_version":20}\n')
            raw('contract/rust-capabilities.json','{"schema_version":3,"circuits":[]}\n')
            raw('compiler/rust-compatibility.json','{"synthetic":true}\n')
            names=[Path(previous['path']).name for previous in old['programs']]
            if ordinal==54:names=['program-%d.json'%i for i in range(4)]
            elif ordinal in (67,69):names=['program-%d.json'%i for i in range(9)]
            elif ordinal==5:names += ['extra-%02d.json'%i for i in range(21)]
            for previous in old['programs']:
                if Path(previous['path']).name not in names:(self.root/previous['path']).unlink()
            for name in names:
                old_count,new_count=gate.COUNT_EXPECTATIONS.get((ordinal,name),(1,1))
                document=lambda label,count:json.dumps({'source':{'file':label},'more':[{'source':{'file':label}} for _ in range(count-1)],'synthetic':True})+'\n'
                contents=document(row['current'],new_count)
                current_program=raw('contract/checked-programs/'+name,contents)
                destination=str(Path(old['rust']['path']).parent/'checked-programs'/name)
                staged_programs.append(self.put(destination,contents))
                historical=self.put('synthetic-history/%02d/checked-programs/'%ordinal+name,document(row['original'],old_count))
                reference=dict(historical,path='/historical/workspace/'+historical['path'])
                programs.append({'name':name,'sourceFileLabels':old_count,'referenceSource':reference})
                if (ordinal,name) in gate.COUNT_EXPECTATIONS:
                    historical_ir=self.put('synthetic-history/%02d/original-ir.json'%ordinal,'{"synthetic":"old whole IR"}\n')
                    current_source=self.put(row['current'],(self.root/row['current']).read_bytes())
                    self.count_rows.append(dict(ordinal=ordinal,program=name,historicalCount=old_count,currentCount=new_count,
                        originalSource=row['original'],originalSHA256=row['originalSHA256'],currentSource=row['current'],currentSHA256=row['currentSHA256'],
                        currentSourceFile=dict(current_source,path='/historical/workspace/'+row['current']),
                        historicalProgram=reference,historicalIR=dict(historical_ir,path='/historical/workspace/'+historical_ir['path']),
                        currentIR=dict(raw_ir,path='/historical/evidence/captured-software/'+raw_ir['path']),
                        currentProgram=dict(current_program,path='/historical/evidence/captured-software/'+current_program['path']),removedPureEffectEntries=old_count-new_count))
            case={'ordinal':ordinal,'registryRow':registry,'outputRelative':prefix,'programs':programs}
            self.frozen['cases'].append(case)
            argv=['/historical/rust/cargo-target/debug/compactc','--target','rust','--skip-zk','--feature-zkir-v3',
                  *row['flags'],row['current'],'/historical/capture/'+prefix]
            self.plan['commands'].append(dict(name='capture-%02d'%ordinal,argv=argv,cwd='/historical/workspace'))
            self.result['phases'].append(dict(ordinal=ordinal,originalSource=row['original'],currentSource=row['current'],
                currentSHA256=row['currentSHA256'],argv=copy.deepcopy(argv),cwd='/historical/workspace',
                semantic='RED_RETAINED' if ordinal in (54,67,69) else 'PASS_FRESH_COMPILER_CAPTURE_ONLY',**fixture.success()))
            if ordinal in (54,67,69):self.result['phases'][-1]['semanticError']='AssertionError()'
            self.case_records.append(dict(case=ordinal,compilerSourceCommit=gate.RUST,currentInputCommit=gate.INPUT,
                registryRow=registry,rows=raw_rows,sourceLabelNormalization=False,qualified=False,assessment={'emittedOnly':True}))
            lock=self.put(gate.RAW_ROOT+'/outputs/.fixture-%02d.compactc.lock'%ordinal,b'')
            raw_rows.append(dict(lock,path='outputs/.fixture-%02d.compactc.lock'%ordinal))
            if ordinal in (54,67,69):self.case_records[-1].pop('assessment')
            self.manifest['rows'].extend(raw_rows)
            self.sidecar['entries'].append(dict(ordinal=ordinal,original=row['original'],currentSHA256=row['currentSHA256'],
                rawPrefix=prefix,rust=old['rust'],programs=staged_programs))
            self.formatter['rows'].append(dict(ordinal=ordinal,rawRust=raw_rust,formattedRust=old['rust'],jobOrdinal=ordinal))
            self.job['phases'].append(dict(ordinal=ordinal,rawSHA256=raw_rust['sha256'],formattedSHA256=old['rust']['sha256'],
                argv=['/historical/tool/rustfmt','--edition','2024','/historical/copied/lib.rs'],cwd='/historical/format',**fixture.success()))
        self.runtime_inputs=[dict(self.put('runtime-rs/synthetic-input-%03d.txt'%i,'Synthetic runtime Source, never compiled.\n'),kind='file') for i in range(836)]
        self.current_inputs=[]
        for row in self.cohort:
            for path in (row['original'],row['current']):
                pin=self.put(path,(self.root/path).read_bytes());self.current_inputs.append(dict(pin,path='/historical/workspace/'+path,relativePath=path))
        for path in ('tools/compact-rust-backend/fixture_registry.json','synthetic-helper/schnorr.compact'):
            data=(self.root/path).read_bytes() if (self.root/path).exists() else b'Synthetic helper, never compiled.\n'
            pin=self.put(path,data);self.current_inputs.append(dict(pin,path='/historical/workspace/'+path,relativePath=path))
        self.frozen['helperSourcePins']=[dict(path='synthetic-helper/schnorr.compact',bytes=pin['bytes'],sha256=pin['sha256'])]
        source69=fixture.admission['compilerSource']
        self.lineage=dict(rustCommit=gate.RUST,schemeCommit=gate.SCHEME,inputCommit=gate.INPUT,
            rustSource69=self.json('derived/rust69.json',{'sourceCommit':gate.RUST,'rows':source69}),
            schemeSource69=self.json('derived/scheme69.json',{'buildCommit':gate.SCHEME,'rows':source69}),
            rustArtifacts=self.json('derived/rust-images.json',{'sourceCommit':gate.RUST,'artifacts':[{'path':str(i)} for i in range(4)]}),
            schemeArtifacts=self.json('derived/scheme-images.json',{'sourceCommit':gate.SCHEME,'artifacts':[{'path':str(i)} for i in range(63)]}),
            runtimeInputs=self.json('derived/runtime.json',{'sourceCommit':gate.RUST,'rows':self.runtime_inputs}),
            currentInputs=self.json('derived/current.json',{'sourceCommit':gate.INPUT,'rows':self.current_inputs}))
        info=self.root.lstat()
        self.stage={'schema':'compact-current-capture-derived-audit/v2','lineage':self.lineage,'stagingRootIdentity':
                    [info.st_dev,info.st_ino,info.st_uid,info.st_mode]}
        self.reproduction={'schema':'compact-current-emission-reproduction/v1','host':{'system':gate.legacy.sys.platform,'machine':gate.legacy.platform.machine()},
            'compilerCommit':gate.RUST,'sourceCommit':gate.INPUT,'compilerExecutable':fixture.admission['compilerExecutable'],
            'compilerSoftware':fixture.admission['compilerSoftware'],'compilerSource':source69}
        self.terminal=dict(utc='2000-01-01T00:00:00+00:00',rootToolSession=1,rootPid=1,terminalExit=1,
                           survivingControlledProcesses=[],compilerInvocations=75,compilerExitsZero=75,
                           postAssessmentPass=72,postAssessmentRed=[54,67,69],scope='SYNTHETIC raw terminal fixture only')
        self.terminal_overrides={};self.terminal_omissions=set()
        self.audit_checks={key:True for key in gate.AUDIT_CHECKS};self.sync()

    def sync(self):
        frozen=self.json('derived/raw-cohort.json',self.frozen)
        self.plan.update(cohort75=frozen,compilerArtifacts=self.lineage['rustArtifacts'],borrowedScheme=self.lineage['schemeArtifacts'],
            futureSource69=self.lineage['rustSource69'],source69=self.lineage['schemeSource69'],
            runtimeEquivalence=self.lineage['runtimeInputs'],currentInputs=self.lineage['currentInputs'])
        self.result['cohort75']=frozen;self.manifest.update(cohort75=frozen,compilerArtifacts=self.lineage['rustArtifacts'])
        plan=self.json('derived/raw-plan.json',self.plan);actor=self.put('derived/raw-actor.py','Synthetic frozen actor; never run.\n')
        review=self.json('derived/raw-review.json',{'inputPlanSHA256':plan['sha256'],'inputDriverSHA256':actor['sha256'],'verdict':'ACCEPT_SOURCE_ONLY_BOUND_FRESH75_COMPILER_CAPTURE'})
        go=self.json('derived/raw-go.json',dict(inputPlanSHA256=plan['sha256'],inputDriverSHA256=actor['sha256'],reviewSHA256=review['sha256'],
            compilerSourceCommit=gate.RUST,currentInputCommit=gate.INPUT,cohort75SHA256=frozen['sha256'],limits=self.plan['limits'],compilerArtifactsSHA256=self.lineage['rustArtifacts']['sha256'],nonce='7'*32))
        result=self.json('derived/raw-result.json',self.result);completed=self.json('derived/raw-completed.json',self.completed)
        terminal=dict(self.terminal,resultSHA256=result['sha256'],completedSHA256=completed['sha256'])
        terminal.update(self.terminal_overrides)
        for key in self.terminal_omissions:terminal.pop(key)
        raw=dict(plan=plan,actor=actor,sourceReview=review,go=go,goSignature=self.put('derived/raw-go.asc','Synthetic signature transport; not an authentic signature.\n'),
            result=result,completed=completed,
            manifest=self.json('derived/raw-manifest.json',self.manifest),terminal=self.json('derived/raw-terminal.json',terminal),cohort=frozen,
            cases=[self.json('derived/raw-case-%02d.json'%i,c) for i,c in enumerate(self.case_records)])
        self.stage['raw']=raw;self.stage['sidecar']=self.json(gate.SIDECAR,self.sidecar)
        self.formatter['job']=self.json('derived/actual-format-job.json',self.job)
        self.stage['formatter']=self.json('derived/formatter.json',self.formatter)
        self.stage['reassessment']=self.reassessment_context(raw)
        self.stage['audit']=self.json('derived/audit.json',dict(schema='compact-current-capture-actual-audit/v2',raw=raw,lineage=self.lineage,
            formatter=self.stage['formatter'],checks=self.audit_checks,reassessment=self.stage['reassessment']))
        self.stage_pin=self.json('derived/staging-admission.json',self.stage)
        self.reproduction['stagingAdmissionSHA256']=self.stage_pin['sha256']
        self.reproduction_pin=self.json('derived/reproduction-admission.json',self.reproduction)

    def reassessment_context(self,raw):
        # Synthetic transport fixture only: these are NOT authentic Root/Q records.
        put=lambda name,value:self.json('derived/synthetic-reassessment/'+name,value)
        actor=self.put('derived/synthetic-reassessment/actor.py','Synthetic Source, never run.\n')
        context=dict(plan=put('plan.json',{'synthetic':True}),actor=actor,sourceReview=put('source-review.json',{'synthetic':True}),
            go=put('go.json',{'synthetic':True}),goSignature=self.put('derived/synthetic-reassessment/go.asc','NOT A SIGNATURE'),
            terminal=put('terminal.json',{'synthetic':True}),actualReview=put('actual-review.json',{'verdict':'ACCEPT_SCOPED_READONLY_CAPTURE_INTEGRITY_ACTUAL'}),
            actualReviewManifest=put('manifest.json',{'synthetic':True}),countSuccessors=put('counts.json',self.count_rows),
            pathMappings=put('paths.json',{'synthetic':'NOT actual Source/IR correspondence'}))
        result=dict(schema='read-only-current75-ten-count-two-path-reassessment/v1',status='READONLY_CAPTURE_PREDICATES_PASS_WITH_TEN_COUNTS_TWO_PATHS',
            originalExit=1,originalAssessmentPASS=72,originalAssessmentRED=[54,67,69],readonlyCasesAssessed=75,exactCurrentSuccessors=10,
            unchangedHistoricalCounts=57,diagnosticPathMappings=[{'synthetic':0},{'synthetic':1}],failedV2Preserved=True,sourceOrRawChanged=False,
            qualificationIssued=False,originalResultUnchanged=raw['result'],successors=self.count_rows)
        context['result']=put('result.json',result)
        context['completed']=put('completed.json',dict(readOnlyAssessmentPassed=True,reassessmentSHA256=context['result']['sha256']))
        joins={'plan':'plan','actor':'actor','sourceReview':'sourceReview','go':'go','goSignature':'goSignature','result':'result','completed':'completed',
            'terminal':'terminal','actualReview':'independentAudit','actualReviewManifest':'independentAuditManifest','countSuccessors':'countSuccessors','pathMappings':'diagnosticPathMappings'}
        reassessment={field:context[key] for key,field in joins.items()}
        reassessment.update(exactHistoricalCounts=57,explicitCountSuccessors=10,explicitDiagnosticPathCorrespondences=2,failedV2Preserved=True)
        q=dict(schema='root-qualified-current75-capture-predicate-integrity-darwin/v1',status='QUALIFIED_SCOPED_COMPILER_CAPTURE_PREDICATE_INTEGRITY_WITH_EXPLICIT_SUCCESSORS',
            qualified=True,host={'system':'darwin','machine':'arm64'},raw=dict(originalExit=1,originalAssessmentPASS=72,originalAssessmentRED=[54,67,69],compilerCommandsExitsZero=75,
                originalResult=raw['result'],originalCompleted=raw['completed'],manifest=raw['manifest'],rootTerminal=raw['terminal'],rawFiles=len(self.manifest['rows']),programs=67),
            reassessment=reassessment,originScope=dict(fallbackOriginsStillUnknown=True,consumedSourceBytes='unknown',snapshotCorrespondence='unknown',diagnosticCorrespondenceIsNotBehaviorEquivalence=True))
        q.update({k:False for k in ('full75BehaviorQualification','currentConsumersQualified','sdkOrProofQualified','nativeLinuxQualified','ciQualified','combinedStackQualified','broadGoalComplete')})
        context['qualification']=put('qualification.json',q);context['qualificationSignature']=self.put('derived/synthetic-reassessment/Q.asc','NOT A SIGNATURE')
        return context

    def authority_fixture(self):
        # Only unit consistency fixtures override immutable real-data digests.
        context=self.stage['reassessment']
        return mock.patch.multiple(gate,QUALIFICATION_SHA256=context['qualification']['sha256'],COUNT_TABLE_SHA256=context['countSuccessors']['sha256'],PATH_TABLE_SHA256=context['pathMappings']['sha256'])

    def load(self):
        with self.authority_fixture():
            return gate.load_bindings(self.root,self.stage_pin['path'],self.stage_pin['sha256'],
                str(self.root/self.reproduction['compilerExecutable']),reproduction_path=self.reproduction_pin['path'],
                reproduction_sha256=self.reproduction_pin['sha256'])

    def test_positive_all75_keeps_absolute_raw_facts_and_distinct_epochs(self):
        before=json.dumps(self.result,sort_keys=True);bindings=self.load()
        self.assertEqual(len(bindings),75);self.assertEqual(sum(bool(b.programs) for b in bindings.values()),27)
        self.assertEqual(json.dumps(self.result,sort_keys=True),before)
        self.assertNotEqual(self.lineage['rustCommit'],self.lineage['schemeCommit'])
        self.assertEqual(self.result['phases'][0]['cwd'],'/historical/workspace')

    def test_failed_phase_or_rewritten_raw_input_cannot_be_derived_as_success(self):
        self.result['phases'][0]['exit']=1;self.sync()
        with self.assertRaisesRegex(ValueError,'failed or incomplete'):self.load()
        self.result['phases'][0]['exit']=0;self.result['phases'][0]['argv'][-2]='/'+self.cohort[0]['current'];self.sync()
        with self.assertRaisesRegex(ValueError,'raw absolute argv/cwd'):self.load()

    def test_raw_semantic_cannot_be_renamed_to_legacy_success(self):
        self.result['phases'][0]['semantic']='PASS_COMPILE_ONLY';self.sync()
        with self.assertRaisesRegex(ValueError,'Source/semantic'):self.load()

    def test_missing_and_duplicate_ordinals_refuse(self):
        phase=self.result['phases'].pop();self.sync()
        with self.assertRaisesRegex(ValueError,'ordinal coverage'):self.load()
        self.result['phases'].append(phase);self.result['phases'].append(copy.deepcopy(phase));self.sync()
        with self.assertRaisesRegex(ValueError,'duplicate evidence'):self.load()

    def test_composite_lineage_cannot_be_flattened_or_faked_as65(self):
        self.lineage['schemeCommit']=gate.RUST;self.sync()
        with self.assertRaisesRegex(ValueError,'composite provenance'):self.load()
        self.lineage['schemeCommit']=gate.SCHEME
        self.lineage['rustArtifacts']=self.json('derived/rust-images.json',{'sourceCommit':gate.RUST,'artifacts':[{'path':str(i)} for i in range(65)]});self.sync()
        with self.assertRaisesRegex(ValueError,'raw4/63'):self.load()

    def test_independent_actual_audit_required_even_with_successful_raw_rows(self):
        self.audit_checks['terminalAndGroupsVerified']=False;self.sync()
        with self.assertRaisesRegex(ValueError,'independent actual audit'):self.load()

    def test_host_reproduction_is_separately_authenticated(self):
        self.reproduction['host']={'system':'foreign','machine':'foreign'};self.sync()
        with self.assertRaisesRegex(ValueError,'host reproduction'):self.load()
        with self.authority_fixture(),self.assertRaisesRegex(ValueError,'external admission digest'):
            gate.load_bindings(self.root,self.stage_pin['path'],self.stage_pin['sha256'],'synthetic-compiler/compactc',
                reproduction_path=self.reproduction_pin['path'],reproduction_sha256='0'*64)

    def test_formatter_failure_and_empty_sidecar_refuse(self):
        self.job['phases'][0]['exit']=1;self.sync()
        with self.assertRaisesRegex(ValueError,'failed or incomplete'):self.load()
        self.job['phases'][0]['exit']=0;self.sidecar['entries']=[];self.sync()
        with self.assertRaisesRegex(ValueError,'UNREGISTERED'):self.load()

    def test_postbinding_raw_extra_and_current_byte_drift_refuse(self):
        bindings=self.load();binding=next(iter(bindings.values()));self.put(gate.RAW_ROOT+'/extra.json','{}')
        with self.assertRaisesRegex(ValueError,'raw captured final namespace'):gate.finish_batch(bindings)
        (self.root/gate.RAW_ROOT/'extra.json').unlink();binding.fixture.write_bytes(b'changed Rust')
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.expected_outputs(binding)

    def test_legacy_loader_does_not_accept_new_schema(self):
        with self.assertRaisesRegex(ValueError,'unknown current emission admission'):
            gate.legacy.load_bindings(self.root,self.stage_pin['path'],self.stage_pin['sha256'],'synthetic-compiler/compactc')

    def test_staging_root_identity_and_golden_alias_refuse(self):
        self.stage['stagingRootIdentity'][1]+=1;self.sync()
        with self.assertRaisesRegex(ValueError,'staging root identity'):self.load()
        self.stage['stagingRootIdentity'][1]-=1;self.sync();q=self.root/self.sidecar['entries'][0]['rust']['path']
        data=q.read_bytes();q.unlink();backup=self.root/'copy.rs';backup.write_bytes(data);q.symlink_to(backup)
        with self.assertRaisesRegex(ValueError,'alias'):self.load()

    def test_source69_equality_and_complete_roster_are_not_optional(self):
        rows=self.reproduction['compilerSource'][:-1]
        self.lineage['rustSource69']=self.json('derived/rust69.json',{'sourceCommit':gate.RUST,'rows':rows})
        self.lineage['schemeSource69']=self.json('derived/scheme69.json',{'buildCommit':gate.SCHEME,'rows':rows});self.sync()
        with self.assertRaisesRegex(ValueError,'Source69 equality'):self.load()

    def test_coherently_rebound_program_bytes_still_cannot_rewrite_source_labels(self):
        entry=next(e for e in self.sidecar['entries'] if e['programs']);ordinal=entry['ordinal']
        name=Path(entry['programs'][0]['path']).name
        changed=json.dumps({'source':{'file':'/'+self.cohort[ordinal]['current']}})+'\n'
        entry['programs'][0]=self.put(entry['programs'][0]['path'],changed)
        raw_path=entry['rawPrefix']+'/contract/checked-programs/'+name
        stored=self.put(gate.RAW_ROOT+'/'+raw_path,changed)
        for row in self.manifest['rows']:
            if row['path']==raw_path:row.update(bytes=stored['bytes'],sha256=stored['sha256'])
        self.sync()
        with self.assertRaisesRegex(ValueError,'Source labels changed'):self.load()

    def test_formatter_projection_cannot_claim_unrelated_raw_rust(self):
        self.formatter['rows'][0]['rawRust']=dict(self.formatter['rows'][0]['rawRust'],sha256='0'*64);self.sync()
        with self.assertRaisesRegex(ValueError,'formatter raw/current hash join'):self.load()

    def test_exact72plus3_semantics_missing_assessments_and_lock_rows_refuse_relabel(self):
        self.result['phases'][54]['semantic']='PASS_FRESH_COMPILER_CAPTURE_ONLY';self.sync()
        with self.assertRaisesRegex(ValueError,'Source/semantic'):self.load()
        self.result['phases'][54]['semantic']='RED_RETAINED';self.case_records[54]['assessment']={'emittedOnly':True};self.sync()
        with self.assertRaisesRegex(ValueError,'case assessment history'):self.load()
        self.case_records[54].pop('assessment');self.sync()
        lock=next(r for r in self.manifest['rows'] if r['path']=='outputs/.fixture-00.compactc.lock');lock['bytes']=1;self.sync()
        with self.assertRaisesRegex(ValueError,'pin changed|empty lock'):self.load()

    def test_reassessment_q_and_ten_successors_are_mandatory(self):
        self.audit_checks['scopedQualificationVerified']=False;self.sync()
        with self.assertRaisesRegex(ValueError,'independent actual audit'):self.load()
        self.audit_checks['scopedQualificationVerified']=True;self.count_rows[0]['currentCount']+=1;self.sync()
        with self.assertRaisesRegex(ValueError,'count successors changed'):self.load()

    def test_snapshot_body_checks_are_case_bounded_and_final_barrier_rechecks_all(self):
        bindings=self.load();binding=bindings[self.root/self.cohort[0]['original']]
        expected=len(json.loads(binding.pins_bytes))
        with mock.patch.object(gate.safe,'pin',wraps=gate.safe.pin) as observed:
            gate.unchanged(binding)
        self.assertEqual(observed.call_count,expected)
        self.assertLess(expected,len(json.loads(binding.snapshot.pins_bytes)))
        other=bindings[self.root/self.cohort[74]['original']]
        raw_path=self.root/other.raw_directory/'contract/lib.rs';raw_path.write_bytes(b'changed elsewhere')
        gate.unchanged(binding)  # Not consumed here; mandatory full final barrier catches it.
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.finish_batch(bindings)

    def test_final_barrier_detects_change_then_restore_and_shared_compiler_rebind(self):
        bindings=self.load();binding=next(iter(bindings.values()))
        path=self.root/self.reproduction['compilerExecutable'];contents=path.read_bytes();path.write_bytes(contents+b'change');path.write_bytes(contents)
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.unchanged(binding)
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.finish_batch(bindings)

    def checker(self, *, drift=False, schema='derived-audit-v2', fixture_source='current', explode=False, ordinal=0, program_drift=False, omit_program=False):
        row=self.cohort[ordinal];info=self.root.lstat();retained=self.put('retained/original.rs','// retained unchanged\n')
        registration=inventory.SourceRegistration(source=self.root/row['original'],role=inventory.SourceRole.FLAT_LIBRARY,
            source_sha256=row['originalSHA256'],manifest=None,package=None,library=self.root/retained['path'],
            generated_library=self.root/retained['path'],retained_ir=None,retained_ir_sha256=None,build_script=None,
            generated_artifact=None,consumer=None,namespace=None,compiler_tests=(),input_fingerprints=tuple(
                (self.root/row[p],row[h]) for p,h in [('original','originalSHA256'),('current','currentSHA256')]),
            frontend_flags=tuple(row['flags']),qualification='Synthetic Source transport only',current_source=self.root/row['current'],
            current_source_sha256=row['currentSHA256'],registry_root=self.root,
            registry_root_identity=(info.st_dev,info.st_ino,info.st_uid,info.st_mode))
        commands=[]
        def transport(command,**kwargs):
            commands.append(command)
            if explode:raise RuntimeError('synthetic producer explosion')
            if command[0]!='rustfmt':
                output=Path(command[-1])/'contract';output.mkdir()
                entry=self.sidecar['entries'][ordinal]
                expected=(self.root/entry['rust']['path']).read_bytes()
                (output/'lib.rs').write_bytes(expected+(b'changed' if drift else b''))
                (output/'rust-capabilities.json').write_text('{"schema_version":3,"circuits":[]}')
                if entry['programs']:
                    directory=output/'checked-programs';directory.mkdir()
                    for index,program in enumerate(entry['programs']):
                        if index==0 and omit_program:continue
                        data=(self.root/program['path']).read_bytes()+(b' ' if index==0 and program_drift else b'')
                        (directory/Path(program['path']).name).write_bytes(data)
            return subprocess.CompletedProcess(command,0,'','')
        argv=['check_fixture_outputs.py','--only',Path(row['original']).name,'--fixture-source',fixture_source,'--current-emission-schema',schema]
        if fixture_source!='original':argv+=['--current-emission-admission',self.stage_pin['path'],'--current-emission-admission-sha256',self.stage_pin['sha256']]
        if schema=='derived-audit-v2':argv+=['--current-emission-reproduction-admission',self.reproduction_pin['path'],
            '--current-emission-reproduction-admission-sha256',self.reproduction_pin['sha256']]
        with (self.authority_fixture(),mock.patch.object(checker,'ROOT',self.root),mock.patch.object(checker.fixture_inventory,'source_registry',return_value=(registration,)),
              mock.patch.object(checker,'run',side_effect=transport),mock.patch.dict(checker.os.environ,{'COMPACTC':str(self.root/self.reproduction['compilerExecutable'])}),
              mock.patch.object(checker.sys,'argv',argv),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO())):
            result=checker.main()
        self.assertEqual((self.root/retained['path']).read_bytes(),b'// retained unchanged\n')
        return result,commands

    def test_checker_new_version_runs_strict_current_bytes_and_legacy_refuses(self):
        result,commands=self.checker();self.assertEqual(result,0)
        self.assertEqual(commands[0][0],str(self.root/self.reproduction['compilerExecutable']))
        self.assertEqual(commands[0][-2],self.cohort[0]['current'])
        self.assertEqual(self.checker(drift=True)[0],1)
        result,commands=self.checker(schema='legacy-v1');self.assertEqual(result,1);self.assertEqual(commands,[])

    def test_checker_final_barrier_is_required_on_equality_failure(self):
        with mock.patch.object(gate,'finish_batch',wraps=gate.finish_batch) as barrier:
            self.assertEqual(self.checker(drift=True)[0],1)
        self.assertEqual(barrier.call_count,1)
        with mock.patch.object(gate,'finish_batch',side_effect=ValueError('forced final guard')):
            self.assertEqual(self.checker()[0],1)

    def test_checker_functional_programs_preserve_complete_full_bytes(self):
        self.assertEqual(self.checker(ordinal=5)[0],0)
        self.assertEqual(self.checker(ordinal=5,program_drift=True)[0],1)
        self.assertEqual(self.checker(ordinal=5,omit_program=True)[0],1)

    def test_checker_barrier_runs_on_escaping_producer_exception(self):
        with mock.patch.object(gate,'finish_batch',wraps=gate.finish_batch) as barrier:
            with self.assertRaisesRegex(RuntimeError,'synthetic producer explosion'):self.checker(explode=True)
        self.assertEqual(barrier.call_count,1)

    def test_explicit_original_lane_compiles_original_and_retains_original_oracle(self):
        result,commands=self.checker(schema='legacy-v1',fixture_source='original')
        self.assertEqual(result,1)  # Synthetic transport emits current bytes, deliberately stale for the original oracle.
        self.assertEqual(commands[0][-2],str(self.root/self.cohort[0]['original']))

    def test_v1_derived_schema_cannot_be_silently_admitted_as_v2(self):
        self.stage['schema']='compact-current-capture-derived-audit/v1';self.sync()
        with self.assertRaisesRegex(ValueError,'explicit derived-audit schema'):self.load()

    def test_checker_requires_explicit_derived_version_and_both_admissions(self):
        argv=['check_fixture_outputs.py','--current-emission-schema','derived-audit-v2']
        with (mock.patch.object(checker.sys,'argv',argv),
              mock.patch.object(checker,'run',side_effect=AssertionError('no producer')),
              contextlib.redirect_stderr(io.StringIO())):
            with self.assertRaises(SystemExit) as caught:checker.main()
        self.assertEqual(caught.exception.code,2)


    def test_genuine_root_terminal_shape_and_optional_null_limit(self):
        terminal=json.loads((self.root/'derived/raw-terminal.json').read_bytes())
        self.assertNotIn('survivingGroupPids',terminal)
        self.assertNotIn('limitError',terminal)
        self.assertEqual(terminal['survivingControlledProcesses'],[])
        self.assertEqual(terminal['resultSHA256'],self.stage['raw']['result']['sha256'])
        self.assertEqual(terminal['completedSHA256'],self.stage['raw']['completed']['sha256'])
        self.load()
        self.terminal['limitError']=None;self.sync();self.load()

    def test_wrong_root_terminal_survivor_field_cannot_replace_genuine_field(self):
        for field in ('survivingGroupPids','survivingControlledProcess'):
            self.terminal_omissions={'survivingControlledProcesses'};self.terminal_overrides={field:[]};self.sync()
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):
                self.load()

    def test_missing_root_terminal_semantic_fields_refuse(self):
        for field in ('terminalExit','survivingControlledProcesses','resultSHA256','completedSHA256',
                      'compilerInvocations','compilerExitsZero','postAssessmentPass','postAssessmentRed'):
            self.terminal_omissions={field};self.sync()
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):
                self.load()

    def test_nonempty_root_terminal_controlled_survivors_refuse(self):
        self.terminal['survivingControlledProcesses']=[{'pid':12345,'synthetic':True}];self.sync()
        with self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):self.load()

    def test_root_terminal_result_and_completed_hash_joins_refuse(self):
        for field in ('resultSHA256','completedSHA256'):
            self.terminal_overrides={field:'0'*64};self.sync()
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):
                self.load()

    def test_root_terminal_exact_invocation_exit_and_pass_counts_refuse_drift(self):
        for field,value in (('compilerInvocations',74),('compilerExitsZero',74),('postAssessmentPass',75),
                            ('compilerInvocations','75'),('compilerExitsZero',75.0),('postAssessmentPass',True)):
            self.terminal_overrides={field:value};self.sync()
            with self.subTest(field=field,value=value),self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):
                self.load()

    def test_root_terminal_exact_red_history_refuses_reordering_or_relabelling(self):
        for red in ([],[54,67],[67,54,69],[54,67,69,70],[54,67,67]):
            self.terminal_overrides={'postAssessmentRed':red};self.sync()
            with self.subTest(red=red),self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):
                self.load()

    def test_root_terminal_optional_limit_error_must_stay_null(self):
        for error in ('synthetic limit',False,0,''):
            self.terminal['limitError']=error;self.sync()
            with self.subTest(error=error),self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):
                self.load()

    def test_root_terminal_exit_boolean_cannot_claim_original_failure(self):
        self.terminal['terminalExit']=True;self.sync()
        with self.assertRaisesRegex(ValueError,'raw terminal1/groups changed'):self.load()


if __name__=='__main__':unittest.main()
