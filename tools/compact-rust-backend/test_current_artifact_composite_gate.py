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

"""Synthetic metadata/refusal tests only; all UNRUN in this Source proposal.

No product commands. Synthetic external Root authority below is explicitly a
validator fixture, never a signature, actual Q, native execution or qualification.
"""
import copy
from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest import mock

import current_artifact_gate as gate
import current_artifact_composite_gate as composite
import test_current_artifact_gate as legacy_tests

digest=legacy_tests.digest


class CompositeArtifactTests(unittest.TestCase):
    def setUp(self):
        owner=legacy_tests.CurrentArtifactTests();owner.setUp();self.addCleanup(owner.doCleanups)
        self.owner=owner;self.root=owner.root;self.registration=owner.registration
        self.local=owner.local;self.meta=self.local+'epoch/';self.prefix='outputs/fixture-42'
        self.entry={k:copy.deepcopy(owner.entry[k]) for k in ('family','currentSourceSHA256','assets','programs','consumerInputs','sdkInputs')}
        self.entry['outputPrefix']=self.prefix
        self.entry['capture']={'directory':self.local+'capture','files':[]}
        self.rows=[]
        for row in self.entry['assets'].values():
            if 'producerPath' in row:
                row['producerPath']=self.prefix+'/'+row['producerPath'].split('/',2)[2]
                self.raw(row['producerPath'],(self.root/row['path']).read_bytes())
        self.runtime=[]
        for row in owner.sdk:
            self.runtime.append(dict(row,kind='file'));self.raw(self.prefix+'/contract/'+row['path'],(self.root/row['path']).read_bytes())
        for i in range(119):
            row=owner.put('runtime-rs-macros/synthetic-%03d.txt'%i,'synthetic runtime distribution\n')
            self.runtime.append(dict(row,kind='file'));self.raw(self.prefix+'/contract/'+row['path'],(self.root/row['path']).read_bytes())
        for i in range(714):self.runtime.append(dict(owner.put('runtime-rs/synthetic-doc-%03d.txt'%i,'synthetic closure\n'),kind='file'))
        for name in ('contract/Cargo.toml','contract/compact-rust-origins.raw.json','contract/rust-capabilities.json',
                     'compiler/contract-info.json','compiler/contract-manifest.json','zkir/run.zkir','zkir/conversions.zkir'):
            self.raw(self.prefix+'/'+name,'{}\n')
        self.current=[]
        for path in (str(self.registration.source.relative_to(self.root)),str(self.registration.current_source.relative_to(self.root))):
            row=owner.put(path,(self.root/path).read_bytes());self.current.append(dict(row,path='/actual-source-root/'+path,relativePath=path))
        for i in range(150):
            row=owner.put('synthetic-inputs/input-%03d.compact'%i,'synthetic input\n')
            self.current.append(dict(row,path='/actual-source-root/'+row['path'],relativePath=row['path']))
        self.rust69={'sourceCommit':composite.RUST,'rows':copy.deepcopy(owner.compiler_roster['rows'])}
        self.scheme69={'buildCommit':composite.SCHEME,'rows':copy.deepcopy(owner.compiler_roster['rows'])}
        artifact=lambda name:dict(path=name,bytes=1,sha256='1'*64)
        self.rust_artifacts={'sourceCommit':composite.RUST,'borrowedSchemeSourceCommit':composite.SCHEME,
                             'artifacts':[artifact('cargo-target/debug/compactc')]+[artifact('rust-'+str(i)) for i in range(3)]}
        self.scheme_artifacts={'sourceCommit':composite.SCHEME,'artifacts':[artifact('obj/synthetic-%02d.so'%i) for i in range(63)]}
        registry=dict(source=str(self.registration.source.relative_to(self.root)),source_sha256=self.registration.source_sha256,
                      current_source=str(self.registration.current_source.relative_to(self.root)),current_source_sha256=self.entry['currentSourceSHA256'],frontend_flags=[])
        self.cohort={'cases':[dict(ordinal=i) for i in range(75)]}
        self.cohort['cases'][42].update(outputRelative=self.prefix,registryRow=registry,programs=[])
        self.case={'compilerSourceCommit':composite.RUST,'currentInputCommit':composite.INPUT,'case':42,'registryRow':registry,
                   'sourceLabelNormalization':False,'qualified':False,'assessment':dict(emittedOnly=True,programs=[],runtimeDistributionFiles=122)}
        self.plan={'schema':'fresh-current75-compiler-capture-only-plan/v1','compilerSourceCommit':composite.RUST,
                   'schemeSourceCommit':composite.SCHEME,'currentInputCommit':composite.INPUT,'compilerRoot':'/actual-compiler-root',
                   'currentRoot':'/actual-source-root','freshRoot':'/actual-output-root','limits':{'synthetic':True}}
        self.phases=[dict(ordinal=i,exit=0,limitError=None,postcheckError=None,survivingGroupPids=[],qualified=False,
                         semantic='RED_RETAINED' if i in (54,67,69) else 'PASS_FRESH_COMPILER_CAPTURE_ONLY') for i in range(75)]
        self.phases[42].update(cwd=self.plan['currentRoot'],originalSource=registry['source'],currentSource=registry['current_source'],
              currentSHA256=registry['current_source_sha256'],argv=['/actual-compiler-root/cargo-target/debug/compactc','--target','rust',
              '--skip-zk','--feature-zkir-v3',registry['current_source'],'/actual-output-root/'+self.prefix])
        self.result={'compilerSourceCommit':composite.RUST,'currentInputCommit':composite.INPUT,'phases':self.phases,
                     'previousPhaseCredit':0,'qualified':False,'currentConsumerQualified':False,'sourceLabelNormalization':False}
        self.manifest={'compilerSourceCommit':composite.RUST,'currentInputCommit':composite.INPUT,'previousPhaseCredit':0,
                       'qualified':False,'sourceLabelNormalization':False}
        self.completed=dict(allCommandsAssessed=True,allCommandsPassed=False,freshCommands=75,freshCompilerCapturesPassed=72,
                            finalGuardPassed=True,previousPhaseCredit=0,qualified=False,currentConsumerQualified=False,sourceLabelNormalization=False)
        self.terminal=dict(utc='2000-01-01T00:00:00+00:00',rootToolSession=1,rootPid=1,terminalExit=1,
                           survivingControlledProcesses=[],compilerInvocations=75,compilerExitsZero=75,
                           postAssessmentPass=72,postAssessmentRed=[54,67,69],scope='SYNTHETIC raw terminal fixture only')
        self.terminal_overrides={};self.terminal_omissions=set()
        self.reassessment=dict(schema='read-only-current75-ten-count-two-path-reassessment/v1',
            status='READONLY_CAPTURE_PREDICATES_PASS_WITH_TEN_COUNTS_TWO_PATHS',originalExit=1,originalAssessmentPASS=72,
            originalAssessmentRED=[54,67,69],readonlyCasesAssessed=75,exactCurrentSuccessors=10,unchangedHistoricalCounts=57,
            diagnosticPathMappings=[{'synthetic':0},{'synthetic':1}],failedV2Preserved=True,sourceOrRawChanged=False,qualificationIssued=False)
        self.actual_review={'synthetic':'NOT actual execution authority'}
        self.qualification={'synthetic':'NOT a genuine Root Q'}
        self.verified={k:True for k in composite.VERIFIED}
        self.format_phase=dict(family='owned_values',cwd='/actual-format-root',path='/actual-format-root/current.rs',
             argv=['/admitted/rustfmt','--edition','2024','/actual-format-root/current.rs'],
             rawSHA256=self.entry['assets']['rawRust']['sha256'],formattedSHA256=self.entry['assets']['rust']['sha256'],
             exit=0,limitError=None,postcheckError=None,survivingGroupPids=[])
        self.sync()

    def raw(self,path,value):
        suffix=path[len(self.prefix)+1:];row=self.owner.put(self.entry['capture']['directory']+'/'+suffix,value)
        self.entry['capture']['files'].append(dict(row,producerPath=path));self.rows.append(dict(row,path=path))

    def sync(self):
        obj=lambda name,value:self.owner.json(self.meta+name,value)
        lineage=dict(rustCommit=composite.RUST,schemeCommit=composite.SCHEME,inputCommit=composite.INPUT,
                     rustSource69=obj('rust69.json',self.rust69),schemeSource69=obj('scheme69.json',self.scheme69),
                     schemeArtifacts=obj('scheme63.json',self.scheme_artifacts),runtimeInputs=obj('runtime836.json',{'sourceCommit':composite.RUST,'rows':self.runtime}),
                     currentInputs=obj('current152.json',{'rows':self.current}))
        self.rust_artifacts['borrowedSchemeManifest']=lineage['schemeArtifacts'];lineage['rustArtifacts']=obj('rust4.json',self.rust_artifacts)
        for key,field in [('compilerArtifacts','rustArtifacts'),('borrowedScheme','schemeArtifacts'),('futureSource69','rustSource69'),
                          ('source69','schemeSource69'),('runtimeEquivalence','runtimeInputs'),('currentInputs','currentInputs')]:self.plan[key]=lineage[field]
        cohort=obj('cohort.json',self.cohort)
        for document in (self.plan,self.result,self.manifest):document['cohort75']=cohort
        self.manifest['compilerArtifacts']=lineage['rustArtifacts']
        lock=dict(path='outputs/.fixture-42.compactc.lock',bytes=0,sha256=digest(b''))
        self.case['rows']=self.rows+[lock]
        self.manifest['rows']=self.rows+[lock]+[dict(path='outputs/other-%05d'%i,bytes=0,sha256=digest(b'')) for i in range(10086-len(self.rows)-1)]
        actor=self.owner.put(self.meta+'raw-actor.py','# synthetic actor Source; never executed\n')
        plan=obj('raw-plan.json',self.plan)
        source_review=obj('raw-source-review.json',dict(verdict='ACCEPT_SOURCE_ONLY_BOUND_FRESH75_COMPILER_CAPTURE',findings=[],inputPlanSHA256=plan['sha256'],inputDriverSHA256=actor['sha256']))
        go=obj('raw-go.json',dict(inputPlanSHA256=plan['sha256'],inputDriverSHA256=actor['sha256'],reviewSHA256=source_review['sha256'],
              compilerSourceCommit=composite.RUST,currentInputCommit=composite.INPUT,limits=self.plan['limits'],cohort75SHA256=cohort['sha256']))
        result=obj('raw-result.json',self.result);completed=obj('raw-completed.json',self.completed)
        terminal=dict(self.terminal,resultSHA256=result['sha256'],completedSHA256=completed['sha256'])
        terminal.update(self.terminal_overrides)
        for key in self.terminal_omissions:terminal.pop(key)
        raw=dict(plan=plan,actor=actor,sourceReview=source_review,go=go,goSignature=self.owner.put(self.meta+'raw-go.asc','SYNTHETIC NOT A SIGNATURE\n'),
                 result=result,completed=completed,manifest=obj('raw-manifest.json',self.manifest),
                 terminal=obj('raw-terminal.json',terminal),cohort=cohort,case=obj('raw-case.json',self.case))
        self.reassessment['originalResultUnchanged']=raw['result']
        assessment=dict(rawReview=obj('raw-review.json',dict(verdict='ACCEPT_EVIDENCE_INTEGRITY_WITH_ASSESSMENT_RED',inputResultSHA256=raw['result']['sha256'])),
                        reassessment=obj('reassessment.json',self.reassessment),actualReview=obj('actual-review.json',self.actual_review),qualification=obj('qualification.json',self.qualification))
        job=obj('format-job.json',dict(schema='compact-first-two-current-format-job/v1',tool=dict(executable='/admitted/rustfmt',version='synthetic rustfmt',sha256='1'*64),phases=[self.format_phase]))
        self.entry['formatResult']=obj('format-result.json',dict(schema='compact-first-two-current-format/v1',job=job,rows=[dict(
             originalSource=str(self.registration.source.relative_to(self.root)),currentSource=str(self.registration.current_source.relative_to(self.root)),
             rawSHA256=self.entry['assets']['rawRust']['sha256'],formattedSHA256=self.entry['assets']['rust']['sha256'],format=self.format_phase)]))
        st=self.root.lstat();identity=(st.st_dev,st.st_ino,st.st_uid,st.st_mode)
        admission=dict(schema='compact-first-two-current-composite-admission/v1',family='owned_values',
             entrySHA256=digest(composite.canonical({k:v for k,v in self.entry.items() if k!='compositeAdmission'})),
             stagingRootIdentity=list(identity),raw=raw,lineage=lineage,assessment=assessment,formatResult=self.entry['formatResult'],verified=self.verified)
        self.entry['compositeAdmission']=obj('composite-admission.json',admission)
        pins=dict(admission=self.entry['compositeAdmission'],formatResult=self.entry['formatResult'],**assessment)
        self.expectation=composite.CompositeEpochExpectation(composite.RUST,composite.SCHEME,composite.INPUT,self.root,identity,json.dumps(pins).encode())

    def bind(self):return gate.validate_entry(self.root,self.entry,self.registration,compiler_epoch_expectation=self.expectation)

    def test_synthetic_composite_positive_and_whole_raw_drift(self):
        binding=self.bind();gate.unchanged(binding)
        self.assertEqual(binding.entry['programs'],[])
        self.assertEqual(len(binding.entry['capture']['files']),132)
        (self.root/self.entry['capture']['files'][0]['path']).write_text('drift')
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.unchanged(binding)

    def test_legacy_positive_survives_shared_payload(self):
        self.owner.sync()
        binding=self.owner.bind();gate.unchanged(binding)
        self.assertEqual(binding.entry['compilerCommit'],'b'*40)

    def test_default_and_composite_empty_stay_unregistered(self):
        for schema in (gate.SCHEMA,composite.SCHEMA):
            self.owner.json('empty.json',dict(schema=schema,entries=[]))
            with self.subTest(schema=schema),self.assertRaisesRegex(ValueError,'UNREGISTERED'):
                gate.load_bindings(self.root,'empty.json',compiler_epoch_expectations={})

    def test_missing_external_qualification_and_self_authority_refuse(self):
        pins=self.expectation.pins;pins.pop('qualification')
        with self.assertRaisesRegex(ValueError,'external composite authority'):
            gate.validate_entry(self.root,self.entry,self.registration,compiler_epoch_expectation=replace(self.expectation,pin_bytes=json.dumps(pins).encode()))
        with self.assertRaisesRegex(ValueError,'partial or unknown current binding'):
            gate.validate_entry(self.root,self.entry,self.registration,compiler_epoch_expectation=self.owner.expectation)
        self.qualification={};self.sync()
        with self.assertRaisesRegex(ValueError,'real actual audit'):self.bind()

    def test_root_verification_and_immutable_entry_binding_refuse(self):
        self.verified['scopedQualificationVerified']=False;self.sync()
        with self.assertRaisesRegex(ValueError,'Root verification incomplete'):self.bind()
        self.verified['scopedQualificationVerified']=True;self.sync()
        self.entry['consumerInputs'][0]['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'entry differs from Root'):self.bind()

    def test_fictional65_and_wrong_split_epoch_refuse(self):
        self.rust_artifacts['artifacts'] += [dict(path='fabricated-%02d'%i,bytes=1,sha256='0'*64) for i in range(61)];self.sync()
        with self.assertRaisesRegex(ValueError,'split4/63'):self.bind()
        self.rust_artifacts['artifacts']=self.rust_artifacts['artifacts'][:4]
        self.scheme_artifacts['sourceCommit']=composite.RUST;self.sync()
        with self.assertRaisesRegex(ValueError,'split4/63'):self.bind()

    def test_source69_and_runtime836_current152_drift_refuse(self):
        self.scheme69['rows'][0]['sha256']='0'*64;self.sync()
        with self.assertRaisesRegex(ValueError,'Source69 equality'):self.bind()
        self.scheme69['rows']=copy.deepcopy(self.rust69['rows']);self.runtime.pop();self.sync()
        with self.assertRaisesRegex(ValueError,'runtime836/current152'):self.bind()
        self.runtime.append(dict(self.runtime[-1],path='runtime-rs/another.txt'));self.current.pop();self.sync()
        with self.assertRaisesRegex(ValueError,'runtime836/current152'):self.bind()

    def test_raw_history_must_remain72_plus3_and_exit1(self):
        self.completed['allCommandsPassed']=True;self.completed['freshCompilerCapturesPassed']=75;self.sync()
        with self.assertRaisesRegex(ValueError,'raw72/3 history'):self.bind()
        self.completed.update(allCommandsPassed=False,freshCompilerCapturesPassed=72);self.terminal['terminalExit']=0;self.sync()
        with self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):self.bind()

    def test_exact_raw_semantics_refuse_relabel_extra_or_selected_red(self):
        for ordinal,semantic in [(54,'PASS_FRESH_COMPILER_CAPTURE_ONLY'),(67,'PASS_FRESH_COMPILER_CAPTURE_ONLY'),
                                 (69,'PASS_FRESH_COMPILER_CAPTURE_ONLY'),(10,'RED_RETAINED'),
                                 (40,'RED_RETAINED'),(42,'RED_RETAINED')]:
            previous=self.phases[ordinal]['semantic'];self.phases[ordinal]['semantic']=semantic;self.sync()
            with self.subTest(ordinal=ordinal,semantic=semantic),self.assertRaisesRegex(ValueError,'raw72/3 phase semantics'):
                self.bind()
            self.phases[ordinal]['semantic']=previous;self.sync()

    def test_failed_phase_or_rewritten_raw_argv_refuse(self):
        phase=self.phases[42];phase['exit']=1;self.sync()
        with self.assertRaisesRegex(ValueError,'failed raw compiler'):self.bind()
        phase['exit']=0;phase['argv'][-2]='/absolute/input.compact';self.sync()
        with self.assertRaisesRegex(ValueError,'raw absolute argv/cwd'):self.bind()
        phase['argv'][-2]=str(self.registration.current_source.relative_to(self.root));phase['cwd']=str(self.root);self.sync()
        with self.assertRaisesRegex(ValueError,'raw absolute argv/cwd'):self.bind()

    def test_separate_reassessment_cannot_replace_or_relabel_raw(self):
        self.reassessment['originalAssessmentPASS']=75;self.sync()
        with self.assertRaisesRegex(ValueError,'separate read-only reassessment'):self.bind()
        self.reassessment['originalAssessmentPASS']=72;self.reassessment['diagnosticPathMappings'].pop();self.sync()
        with self.assertRaisesRegex(ValueError,'separate read-only reassessment'):self.bind()

    def test_partial_or_extra_raw_namespace_and_program_refuse(self):
        row=self.entry['capture']['files'].pop();self.sync()
        with self.assertRaisesRegex(ValueError,'partial or extra family capture'):self.bind()
        self.entry['capture']['files'].append(row);self.sync();self.owner.put(self.entry['capture']['directory']+'/unexpected.txt','extra')
        with self.assertRaisesRegex(ValueError,'partial or extra family capture'):self.bind()

    def test_nonempty_program_roster_refuses_even_with_rebound_authority(self):
        self.entry['programs']=[dict(path=self.local+'checked-programs/fabricated.json',bytes=2,sha256='0'*64,
                                     producerPath=self.prefix+'/contract/checked-programs/fabricated.json')]
        self.sync()
        with self.assertRaisesRegex(ValueError,'unexpected checked program'):self.bind()

    def test_formatter_failure_or_wrong_command_refuse(self):
        self.format_phase['exit']=1;self.sync()
        with self.assertRaisesRegex(ValueError,'formatted Rust'):self.bind()
        self.format_phase['exit']=0;self.format_phase['argv'][0]='/wrong/rustfmt';self.sync()
        with self.assertRaisesRegex(ValueError,'formatter command/hash'):self.bind()

    def test_capture_symlink_and_walk_error_refuse(self):
        binding=self.bind();directory=self.root/self.entry['capture']['directory'];backup=directory.with_name('backup')
        directory.rename(backup);directory.symlink_to(backup)
        with self.assertRaisesRegex(ValueError,'alias'):gate.unchanged(binding)
        directory.unlink();backup.rename(directory)
        with mock.patch.object(composite.os,'walk',side_effect=PermissionError('blocked capture')):
            with self.assertRaises(PermissionError):self.bind()

    def test_unknown_schema_cannot_fallback_to_legacy(self):
        self.owner.json('unknown.json',dict(schema=composite.SCHEMA+'-unknown',entries=[self.entry]))
        with self.assertRaisesRegex(ValueError,'unknown sidecar'):
            gate.load_bindings(self.root,'unknown.json',compiler_epoch_expectations={'owned_values':self.expectation})


    def test_genuine_terminal_field_shape_and_optional_null_limit(self):
        terminal=json.loads((self.root/(self.meta+'raw-terminal.json')).read_bytes())
        self.assertNotIn('survivingGroupPids',terminal)
        self.assertNotIn('limitError',terminal)
        self.assertEqual(terminal['survivingControlledProcesses'],[])
        self.assertEqual(terminal['resultSHA256'],digest((self.root/(self.meta+'raw-result.json')).read_bytes()))
        self.assertEqual(terminal['completedSHA256'],digest((self.root/(self.meta+'raw-completed.json')).read_bytes()))
        self.bind()
        self.terminal['limitError']=None;self.sync();self.bind()

    def test_wrong_terminal_survivor_field_cannot_replace_genuine_field(self):
        for field in ('survivingGroupPids','survivingControlledProcess'):
            self.terminal_omissions={'survivingControlledProcesses'};self.terminal_overrides={field:[]};self.sync()
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):
                self.bind()

    def test_missing_terminal_semantic_fields_refuse(self):
        for field in ('terminalExit','survivingControlledProcesses','resultSHA256','completedSHA256',
                      'compilerInvocations','compilerExitsZero','postAssessmentPass','postAssessmentRed'):
            self.terminal_omissions={field};self.sync()
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):
                self.bind()

    def test_nonempty_terminal_controlled_survivors_refuse(self):
        self.terminal['survivingControlledProcesses']=[{'pid':12345,'synthetic':True}];self.sync()
        with self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):self.bind()

    def test_terminal_result_and_completed_hash_joins_refuse(self):
        for field in ('resultSHA256','completedSHA256'):
            self.terminal_overrides={field:'0'*64};self.sync()
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):
                self.bind()

    def test_terminal_exact_invocation_exit_and_pass_counts_refuse_drift(self):
        for field,value in (('compilerInvocations',74),('compilerExitsZero',74),('postAssessmentPass',75),
                            ('compilerInvocations','75'),('compilerExitsZero',75.0),('postAssessmentPass',True)):
            self.terminal_overrides={field:value};self.sync()
            with self.subTest(field=field,value=value),self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):
                self.bind()

    def test_terminal_exact_red_history_refuses_reordering_or_relabelling(self):
        for red in ([],[54,67],[67,54,69],[54,67,69,70],[54,67,67]):
            self.terminal_overrides={'postAssessmentRed':red};self.sync()
            with self.subTest(red=red),self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):
                self.bind()

    def test_terminal_optional_limit_error_must_stay_null(self):
        for error in ('synthetic limit',False,0,''):
            self.terminal['limitError']=error;self.sync()
            with self.subTest(error=error),self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):
                self.bind()

    def test_terminal_exit_type_cannot_claim_original_failure_with_boolean(self):
        self.terminal['terminalExit']=True;self.sync()
        with self.assertRaisesRegex(ValueError,'raw failed assessment terminal'):self.bind()


if __name__=='__main__':unittest.main()
