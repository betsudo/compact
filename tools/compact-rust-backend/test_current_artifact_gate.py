# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Synthetic ordinary Source/Cargo-event controls; never compile or execute Rust."""
import copy
from dataclasses import replace
import errno
import os
from unittest import mock
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import current_artifact_gate as gate
import fixture_inventory as inventory


def digest(data):
    return hashlib.sha256(data).hexdigest()


class CurrentArtifactTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.compiler_commit = 'b'*40  # Synthetic future epoch, never a real compiler claim.
        self.family = gate.FAMILIES['owned_values']
        self.directory = self.family['directory']
        self.local = self.directory+'/current/'
        original = self.family['original']
        current = str(Path(original).with_suffix('.ledger9.compact'))
        original_pin = self.put(original,'export pure circuit x(): Field { return 0; }\n')
        current_pin = self.put(current,'export pure circuit x(): Field { return 0 as Field; }\n')
        legacy = self.put('historical/retained-ir.json','{"historical":true}\n')
        root_stat = self.root.lstat()
        self.registration = inventory.SourceRegistration(
            source=self.root/original, role=inventory.SourceRole.GENERATED_CONSUMER,
            source_sha256=original_pin['sha256'], manifest=None, package=None, library=None,
            generated_library=None, retained_ir=self.root/legacy['path'], retained_ir_sha256=legacy['sha256'],
            build_script=None, generated_artifact=None, consumer=None, namespace=None, compiler_tests=(),
            input_fingerprints=tuple((self.root/r['path'],r['sha256']) for r in (original_pin,current_pin,legacy)),
            frontend_flags=(), qualification='Synthetic validator boundary only',
            current_source=self.root/current,current_source_sha256=current_pin['sha256'],registry_root=self.root,
            registry_root_identity=(root_stat.st_dev,root_stat.st_ino,root_stat.st_uid,root_stat.st_mode))
        compiler_rows=[self.put(p,'synthetic compiler Source '+p+'\n') for p in sorted(gate.COMPILER_PATHS)]
        self.compatibility={'synthetic':'SDK metadata, not runtime execution'}
        self.sdk=[self.put('runtime-rs/Cargo.toml','[package]\nname="midnight-compact-runtime"\nversion="0.2.0"\n'),
                  self.put('runtime-rs/src/lib.rs','// synthetic Source SDK\n'),
                  self.json('runtime-rs/compatibility.json',self.compatibility)]
        cargo=('[package]\nname="'+self.family['package']+'"\nversion="0.1.0"\n'
               '[workspace]\n[lib]\npath="current_fixture.rs"\n'
               '[features]\nledger-transaction=["midnight-compact-runtime/ledger-transaction"]\n'
               '[dependencies]\nmidnight-compact-runtime={path="../../../../runtime-rs"}\n')
        self.consumer=[self.put(self.directory+'/Cargo.toml',cargo),
                       self.put(self.directory+'/Cargo.lock','# synthetic lock data\n'),
                       self.put(self.directory+'/current_fixture.rs','// synthetic include owner\n'),
                       self.put(self.family['support'],'// synthetic independent reference\n'),
                       self.put(self.directory+'/tests/owned_values.rs','// synthetic scenario Source\n')]
        prefix='outputs/synthetic-owned-values'
        self.raw_rows=[]
        def asset(local, producer, data):
            row=self.put(self.local+local,data);self.raw_rows.append(dict(row,path=prefix+'/'+producer))
            return dict(row,producerPath=prefix+'/'+producer)
        ir=asset('compact-rust-ir.json','contract/compact-rust-ir.json','{"current":true}\n')
        rust=asset('raw/lib.rs','contract/lib.rs','// synthetic raw Rust\n')
        compatibility=asset('rust-compatibility.json','compiler/rust-compatibility.json',json.dumps({'compatibility':self.compatibility}))
        self.entry={'family':'owned_values','currentSourceSHA256':current_pin['sha256'],
                    'compilerCommit':self.compiler_commit,
                    'compilerSourceRoster':self.json(self.local+'epoch/compiler-source69.json',{'buildCommit':self.compiler_commit,'rows':compiler_rows}),
                    'producerPhase':'synthetic-owned-values','outputPrefix':prefix,
                    'assets':{'ir':ir,'rawRust':rust,'rust':self.put(self.local+'current_generated.rs','// synthetic formatted Rust\n'),
                              'runtimeCompatibility':compatibility},'programs':[],
                    'consumerInputs':self.consumer,'sdkInputs':self.sdk}
        self.produced={'compilerSourceCommit':self.compiler_commit,'currentSourceCommit':'a'*40,
                       'selectedInputs':[dict(originalSource=original,originalSHA256=original_pin['sha256'],
                         currentSource=current,currentSHA256=current_pin['sha256'],frontendFlags=[])],
                       'phases':[dict(name='synthetic-owned-values',argv=['synthetic-compiler','--target','rust','--skip-zk',
                         '--feature-zkir-v3',current,'/synthetic-software/'+prefix],exit=0,semantic='PASS_COMPILE_ONLY',
                         limitError=None,postcheckError=None,survivingGroupPids=[])]}
        self.manifest={'compilerSourceCommit':self.compiler_commit,'currentSourceCommit':'a'*40,'rows':self.raw_rows}
        code_source=self.put(self.local+'epoch/producer-source.py','# synthetic producer Source, never run\n')
        artifacts=self.json(self.local+'epoch/compiler-code-artifacts.json',{'sourceCommit':self.compiler_commit,
             'artifacts':[dict(path='cargo-target/debug/compactc',bytes=1,sha256='0'*64)]+
                         [dict(path=f'obj/synthetic-{i}.so',bytes=1,sha256='0'*64) for i in range(64)]})
        plan=self.json(self.local+'epoch/producer-plan.json',{'compilerSourceCommit':self.compiler_commit,
             'currentSourceCommit':'a'*40,'compilerRoot':'/synthetic-compiler-root',
             'compilerArtifacts':artifacts,'compilerSource69':self.entry['compilerSourceRoster']})
        admission=self.json(self.local+'epoch/producer-admission.json',{'planSHA256':plan['sha256'],
             'driverSHA256':code_source['sha256'],'compilerCommit':self.compiler_commit,'sourceCommit':'a'*40})
        self.entry.update(producerSource=code_source,producerPlan=plan,producerAdmission=admission,compilerArtifacts=artifacts)
        self.produced['phases'][0]['argv'][0]='/synthetic-compiler-root/cargo-target/debug/compactc'
        self.compiler_roster=json.loads((self.root/self.entry['compilerSourceRoster']['path']).read_bytes())
        self.compiler_artifacts=json.loads((self.root/artifacts['path']).read_bytes())
        self.plan=json.loads((self.root/plan['path']).read_bytes())
        self.admission=json.loads((self.root/admission['path']).read_bytes())
        self.produced['phases'][0]['cwd']=str(self.root)
        self.produced['producerCwd']=str(self.root)
        self.plan['currentRoot']=str(self.root)
        self.admission['currentRoot']=str(self.root)

        self.format={'rows':[dict(originalSource=original,currentSource=current,rawSHA256=rust['sha256'],
                    formattedSHA256=self.entry['assets']['rust']['sha256'],format=dict(exit=0,limitError=None,
                    postcheckError=None,survivingGroupPids=[]))]}
        self.sync()

    def put(self,path,data):
        data=data.encode() if isinstance(data,str) else data
        q=self.root/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data)
        return {'path':path,'bytes':len(data),'sha256':digest(data)}

    def json(self,path,value):
        return self.put(path,json.dumps(value,indent=2)+'\n')

    def sync(self):
        # Synthetic transport rebinding is explicit: semantic mutations below
        # must reach the real join checks instead of an unrelated stale hash.
        self.entry['compilerSourceRoster']=self.json(self.local+'epoch/compiler-source69.json',self.compiler_roster)
        self.entry['compilerArtifacts']=self.json(self.local+'epoch/compiler-code-artifacts.json',self.compiler_artifacts)
        self.plan['compilerSource69']=self.entry['compilerSourceRoster']
        self.plan['compilerArtifacts']=self.entry['compilerArtifacts']
        self.entry['producerPlan']=self.json(self.local+'epoch/producer-plan.json',self.plan)
        self.admission['planSHA256']=self.entry['producerPlan']['sha256']
        self.entry['producerAdmission']=self.json(self.local+'epoch/producer-admission.json',self.admission)
        for field,name,value in [('producerResult','producer-result.json',self.produced),
                                 ('producerManifest','producer-software.json',self.manifest),
                                 ('formatResult','format-result.json',self.format)]:
            self.entry[field]=self.json(self.local+'epoch/'+name,value)
        value=self.root.lstat()
        self.expectation=gate.CompilerEpochExpectation(
            compiler_commit=self.compiler_commit,source_commit='a'*40,source_root=self.root,
            source_root_identity=(value.st_dev,value.st_ino,value.st_uid,value.st_mode),
            pin_bytes=json.dumps({key:self.entry[key] for key in gate.EPOCH_PIN_KEYS},sort_keys=True).encode())

    def bind(self):
        return gate.validate_entry(self.root,self.entry,self.registration,
                                   compiler_epoch_expectation=self.expectation)

    def test_positive_whole_current_binding_and_postpin_drift(self):
        binding=self.bind();gate.unchanged(binding)
        (self.root/self.entry['assets']['rust']['path']).write_text('changed current Rust')
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.unchanged(binding)

    def test_binding_authority_is_immutable_after_validation(self):
        binding=self.bind();expected=binding.entry['assets']['rust']['sha256']
        self.entry['assets']['rust']['sha256']='0'*64
        copy=binding.entry;copy['assets']['rust']['sha256']='1'*64
        self.assertEqual(binding.entry['assets']['rust']['sha256'],expected)
        gate.unchanged(binding)

    def test_unknown_partial_and_empty_never_qualify(self):
        for mutation in ('unknown','partial'):
            entry=copy.deepcopy(self.entry)
            if mutation=='unknown':entry['extra']='not admitted'
            else:del entry['assets']
            with self.subTest(mutation=mutation),self.assertRaisesRegex(ValueError,'partial or unknown'):
                gate.validate_entry(self.root,entry,self.registration,
                                    compiler_epoch_expectation=self.expectation)
        self.json('sidecar.json',{'schema':gate.SCHEMA,'entries':[]})
        with self.assertRaisesRegex(ValueError,'UNREGISTERED'):gate.load_bindings(self.root,'sidecar.json',
                                   compiler_epoch_expectations={'owned_values':self.expectation})
        self.json('sidecar.json',{'schema':gate.SCHEMA,'entries':[{'family':'not-reviewed'}]})
        with self.assertRaisesRegex(ValueError,'unknown'):gate.load_bindings(self.root,'sidecar.json',
                                   compiler_epoch_expectations={'owned_values':self.expectation})

    def test_original_registry_fields_cannot_be_replaced_by_current_data(self):
        self.json('sidecar.json',{'schema':gate.SCHEMA,'entries':[self.entry]})
        # Synthetic malformed historical table; never edits a real registry.
        self.json('tools/compact-rust-backend/fixture_registry.json',
                  {'schema_version':1,'sources':[{'source':str(i),'source_sha256':'0'*64} for i in range(291)]})
        with self.assertRaisesRegex(ValueError,'original291 registry fields changed'):
            gate.load_bindings(self.root,'sidecar.json',
                                   compiler_epoch_expectations={'owned_values':self.expectation})

    def test_old_ir_cannot_qualify_current_source_even_with_rebound_manifest(self):
        row=self.entry['assets']['ir'];old=(self.registration.retained_ir).read_bytes()
        row.update(self.put(row['path'],old));self.raw_rows[0].update(bytes=row['bytes'],sha256=row['sha256']);self.sync()
        with self.assertRaisesRegex(ValueError,'historical IR'):self.bind()

    def test_wrong_source_and_nonportable_producer_refuse(self):
        self.produced['selectedInputs'][0]['currentSHA256']='0'*64;self.sync()
        with self.assertRaisesRegex(ValueError,'wrong Source'):self.bind()
        self.produced['selectedInputs'][0]['currentSHA256']=self.entry['currentSourceSHA256']
        self.produced['phases'][0]['argv'][-2]=str(self.registration.current_source);self.sync()
        with self.assertRaisesRegex(ValueError,'nonportable'):self.bind()

    def test_asset_program_and_format_mismatch_refuse(self):
        self.manifest['rows'][0]['sha256']='0'*64;self.sync()
        with self.assertRaisesRegex(ValueError,'genuine producer inventory'):self.bind()
        self.manifest['rows'][0]['sha256']=self.entry['assets']['ir']['sha256']
        self.manifest['rows'].append(dict(path=self.entry['outputPrefix']+'/contract/checked-programs/run.json',bytes=2,sha256='0'*64));self.sync()
        with self.assertRaisesRegex(ValueError,'checked programs'):self.bind()
        self.manifest['rows'].pop();self.format['rows'][0]['format']['exit']=1;self.sync()
        with self.assertRaisesRegex(ValueError,'formatted Rust'):self.bind()

    def test_failed_or_refused_producer_is_not_a_current_artifact(self):
        for exit in (1,255,-6):
            self.produced['phases'][0]['exit']=exit;self.sync()
            with self.subTest(exit=exit),self.assertRaisesRegex(ValueError,'failed producer'):self.bind()

    def test_aliases_and_wrong_consumer_or_sdk_closure_refuse(self):
        current=self.registration.current_source;data=current.read_bytes();backup=self.root/'backup.compact';backup.write_bytes(data)
        current.unlink();current.symlink_to(backup)
        with self.assertRaisesRegex(ValueError,'alias'):self.bind()
        current.unlink();current.write_bytes(data)
        import os
        current.unlink();os.link(backup,current)
        with self.assertRaisesRegex(ValueError,'unaliased'):self.bind()
        current.unlink();current.write_bytes(data)
        self.put(self.directory+'/build.rs','// cannot use old retained IR build\n')
        with self.assertRaisesRegex(ValueError,'historical build script'):self.bind()

    def test_explicit_future_epoch_and_immutable_root_pin_authority(self):
        binding=self.bind()
        self.assertEqual(binding.entry['compilerCommit'],'b'*40)
        self.assertEqual(binding.compiler_epoch_expectation.compiler_commit,'b'*40)
        expectation_copy=self.expectation.pins
        expectation_copy['compilerArtifacts']['sha256']='0'*64
        gate.unchanged(binding)
        with self.assertRaisesRegex(ValueError,'explicit Root compiler expectation'):
            gate.validate_entry(self.root,self.entry,self.registration,compiler_epoch_expectation=None)
        with self.assertRaisesRegex(ValueError,'unreviewed current compiler'):
            gate.validate_entry(self.root,self.entry,self.registration,
                compiler_epoch_expectation=replace(self.expectation,compiler_commit='9'*40))
        wrong=self.expectation.pins
        wrong['compilerArtifacts']['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'admitted compiler pins'):
            gate.validate_entry(self.root,self.entry,self.registration,
                compiler_epoch_expectation=replace(self.expectation,pin_bytes=json.dumps(wrong).encode()))

    def test_each_rebound_stale_compiler_epoch_refuses(self):
        for document,field in [(self.compiler_roster,'buildCommit'),
                               (self.compiler_artifacts,'sourceCommit'),
                               (self.plan,'compilerSourceCommit'),
                               (self.admission,'compilerCommit'),
                               (self.produced,'compilerSourceCommit'),
                               (self.manifest,'compilerSourceCommit')]:
            previous=document[field]
            document[field]='9'*40
            self.sync()
            with self.subTest(field=field,document=id(document)),self.assertRaisesRegex(
                    ValueError,'compiler69 identity|artifact epoch|actor/admission|producer compiler epoch'):
                self.bind()
            document[field]=previous
            self.sync()

    def test_missing_or_wrong_producer_cwd_and_admitted_root_refuse(self):
        for document,field in [(self.produced['phases'][0],'cwd'),(self.produced,'producerCwd'),
                               (self.plan,'currentRoot'),(self.admission,'currentRoot')]:
            previous=document[field]
            for mutation in ('missing','wrong'):
                if mutation=='missing':document.pop(field)
                else:document[field]=str(self.root/'not-the-admitted-source')
                self.sync()
                with self.subTest(field=field,mutation=mutation),self.assertRaisesRegex(ValueError,'producer cwd'):
                    self.bind()
                document[field]=previous
            self.sync()
        with self.assertRaisesRegex(ValueError,'admitted Source root differs'):
            gate.validate_entry(self.root,self.entry,self.registration,
                compiler_epoch_expectation=replace(self.expectation,source_root=self.root/'wrong'))
        with self.assertRaisesRegex(ValueError,'root identity changed'):
            gate.validate_entry(self.root,self.entry,self.registration,
                compiler_epoch_expectation=replace(self.expectation,source_root_identity=(0,0,0,0)))
        binding=self.bind()
        self.plan['currentRoot']=str(self.root/'changed-after-binding')
        self.json(self.entry['producerPlan']['path'],self.plan)
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.unchanged(binding)

    def test_sdk_traversal_error_cannot_hide_a_partial_closure(self):
        blocked=self.root/'runtime-rs/src/unreadable'
        self.put('runtime-rs/src/unreadable/omitted.rs','// Must not disappear from the SDK census.\n')
        real_scandir=os.scandir
        attempts=[]
        def scan(path):
            if Path(path)==blocked:
                attempts.append(path)
                raise PermissionError(errno.EACCES,'synthetic real directory scan failure',str(path))
            return real_scandir(path)
        # Other scans and every validator/pin/read remain real. Without onerror,
        # os.walk silently skips this subtree and the incomplete self.sdk passes.
        with mock.patch.object(gate.os,'scandir',side_effect=scan):
            with self.assertRaisesRegex(PermissionError,'directory scan failure'):self.bind()
        self.assertEqual([Path(path) for path in attempts],[blocked])

    def cargo(self,binding):
        target=self.root/'owned-software-target';target.mkdir();events=[];packages=[]
        for name,folder,source,version,features in [
          (self.family['package'],self.directory,self.directory+'/current_fixture.rs','0.1.0',['ledger-transaction']),
          ('midnight-compact-runtime','runtime-rs','runtime-rs/src/lib.rs','0.2.0',['ledger-transaction'])]:
            manifest=self.root/folder/'Cargo.toml';identity=f'path+{manifest.parent.as_uri()}#{name}@{version}'
            packages.append(dict(name=name,id=identity,version=version,manifest_path=str(manifest)))
            artifact=target/'proof-checks/deps'/('lib'+name.replace('-','_')+'.rlib')
            self.put(artifact.relative_to(self.root).as_posix(),'synthetic ordinary artifact; never executed')
            events.append(dict(reason='compiler-artifact',package_id=identity,manifest_path=str(manifest),
                target=dict(src_path=str(self.root/source),kind=['lib'],crate_types=['lib'],name=name.replace('-','_')),
                profile=dict(opt_level='0',debuginfo=0,debug_assertions=True,overflow_checks=True,test=False),
                features=features,fresh=False,filenames=[str(artifact)]))
        events.append(dict(reason='build-finished',success=True))
        metadata={'packages':packages,'resolve':{'nodes':[{'id':packages[0]['id'],'dependencies':[packages[1]['id']]}]}}
        mp=target/'metadata.json';jp=target/'cargo.jsonl'
        self.put(mp.relative_to(self.root).as_posix(),json.dumps(metadata))
        self.put(jp.relative_to(self.root).as_posix(),'\n'.join(json.dumps(e) for e in events)+'\n')
        artifact=Path(events[0]['filenames'][0]);dep=artifact.with_name(artifact.name[3:]).with_suffix('.d')
        needed=[self.root/self.directory/'current_fixture.rs',self.root/self.local/'current_generated.rs',
                self.root/self.local/'compact-rust-ir.json',self.root/self.family['support']]
        self.put(dep.relative_to(self.root).as_posix(),str(artifact)+': '+' '.join(str(p) for p in needed)+'\n')
        return target,mp,jp,dep,events,metadata

    def test_real_normal_unit_and_depfile_checks_then_missing_include_refusal(self):
        binding=self.bind();target,meta,events,dep,_,_=self.cargo(binding)
        result=gate.bind_compiled(binding,meta,events,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        self.assertEqual(len(result['units']),2);self.assertEqual(len(result['includeDependencies']),1)
        dep.write_text('artifact: '+str(self.root/self.directory/'current_fixture.rs')+'\n')
        with self.assertRaisesRegex(ValueError,'omits current Rust/IR'):gate.bind_compiled(binding,meta,events,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))

    def test_wrong_cargo_unit_failed_command_and_foreign_depfile_refuse(self):
        binding=self.bind();target,meta,messages,dep,events,_=self.cargo(binding)
        for code in (1,2,-9):
            with self.subTest(code=code),self.assertRaisesRegex(ValueError,'failed Cargo'):
                gate.bind_compiled(binding,meta,messages,target,dict(exit=code))
        events[0]['target']['src_path']=str(self.root/'historical/lib.rs')
        messages.write_text('\n'.join(json.dumps(e) for e in events)+'\n')
        with self.assertRaises(gate.normal.NormalUnitIdentityError):
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        events[0]['target']['src_path']=str(self.root/self.directory/'current_fixture.rs')
        messages.write_text('\n'.join(json.dumps(e) for e in events)+'\n');dep.write_text('artifact: /outside/unadmitted.rs\n')
        with self.assertRaisesRegex(ValueError,'outside Software'):
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))




    def root_cargo(self,binding):
        # Reproduce the real Cargo1.99 canary transport: advertised root rlib
        # plus hashed deps rmeta, with a separate identical ordinary deps rlib.
        target,meta,messages,old_dep,events,metadata=self.cargo(binding)
        crate=self.family['package'].replace('-','_')
        published=target/'proof-checks'/('lib'+crate+'.rlib')
        rmeta=target/'proof-checks/deps'/('lib'+crate+'-0123456789abcdef.rmeta')
        peer=rmeta.with_suffix('.rlib');body=b'synthetic library transport, never compiled'
        self.put(published.relative_to(self.root).as_posix(),body)
        self.put(peer.relative_to(self.root).as_posix(),body)
        self.put(rmeta.relative_to(self.root).as_posix(),b'synthetic metadata transport')
        root_dep=published.with_suffix('.d')
        deps_dep=rmeta.with_name(rmeta.name[3:]).with_suffix('.d')
        for artifact,dep in [(published,root_dep),(rmeta,deps_dep)]:
            self.put(dep.relative_to(self.root).as_posix(),str(artifact)+': '+old_dep.read_text().split(': ',1)[1])
        events[0]['filenames']=[str(published),str(rmeta)]
        messages.write_text('\n'.join(json.dumps(e) for e in events)+'\n')
        return target,meta,messages,published,rmeta,peer,root_dep,deps_dep,events

    def test_exact_published_root_rlib_and_hashed_metadata_bind_without_event_rewrite(self):
        binding=self.bind();target,meta,messages,published,rmeta,peer,_,_,_=self.root_cargo(binding)
        before=messages.read_bytes()
        result=gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        self.assertEqual(len(result['units']),2);self.assertEqual(len(result['includeDependencies']),2)
        self.assertEqual(result['publishedArtifacts'],[dict(artifact=str(published),peer=str(peer),sha256=digest(published.read_bytes()))])
        self.assertEqual(published.read_bytes(),peer.read_bytes());self.assertNotEqual(published.stat().st_ino,peer.stat().st_ino)
        self.assertEqual(published.stat().st_nlink,1);self.assertEqual(peer.stat().st_nlink,1)
        self.assertEqual(messages.read_bytes(),before)

    def test_published_root_filename_or_root_metadata_role_cannot_be_substituted(self):
        binding=self.bind();target,meta,messages,published,_,_,_,_,events=self.root_cargo(binding)
        for name in ['libunknown.rlib',published.with_suffix('.rmeta').name,'libmidnight_compact_runtime.rlib']:
            with self.subTest(name=name):
                path=published.with_name(name);self.put(path.relative_to(self.root).as_posix(),published.read_bytes())
                events[0]['filenames'][0]=str(path);messages.write_text('\n'.join(json.dumps(e) for e in events)+'\n')
                with self.assertRaises(ValueError):gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))

    def test_sdk_event_cannot_advertise_the_selected_consumer_root_library(self):
        binding=self.bind();target,meta,messages,published,_,_,_,_,events=self.root_cargo(binding)
        events[1]['filenames']=[str(published)];messages.write_text('\n'.join(json.dumps(e) for e in events)+'\n')
        with self.assertRaisesRegex(ValueError,'unowned root'):
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))

    def test_root_advertisement_requires_exact_consumer_source_package_and_unit(self):
        binding=self.bind();target,meta,messages,_,_,_,_,_,events=self.root_cargo(binding)
        original=copy.deepcopy(events[0])
        mutations=[('package_id','foreign-package'),('src_path',str(self.root/'historical/lib.rs')),('name','foreign_crate'),('kind',['bin']),('crate_types',['rlib'])]
        for field,value in mutations:
            with self.subTest(field=field):
                events[0]=copy.deepcopy(original)
                if field=='package_id':events[0][field]=value
                else:events[0]['target'][field]=value
                messages.write_text('\n'.join(json.dumps(e) for e in events)+'\n')
                with self.assertRaises(ValueError):gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))

    def test_published_root_requires_matching_same_unit_peer_bytes_and_metadata(self):
        binding=self.bind();target,meta,messages,published,_,peer,_,_,events=self.root_cargo(binding)
        peer.write_bytes(b'wrong actual peer bytes')
        with self.assertRaisesRegex(ValueError,'rlib bytes differ'):
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        peer.unlink()
        with self.assertRaises(OSError):gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        peer.write_bytes(published.read_bytes());events[0]['filenames']=[str(published)]
        messages.write_text('\n'.join(json.dumps(e) for e in events)+'\n')
        with self.assertRaisesRegex(ValueError,'same-unit metadata peer'):
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))

    def test_published_root_library_rejects_symlink_and_hardlink_aliases(self):
        binding=self.bind();target,meta,messages,published,_,peer,_,_,_=self.root_cargo(binding)
        body=published.read_bytes()
        for hardlink in (False,True):
            with self.subTest(hardlink=hardlink):
                published.unlink()
                if hardlink:os.link(peer,published)
                else:published.symlink_to(peer)
                with self.assertRaises(ValueError):gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
                published.unlink();published.write_bytes(body)

    def test_hashed_peer_rejects_symlink_and_hardlink_aliases(self):
        binding=self.bind();target,meta,messages,published,_,peer,_,_,_=self.root_cargo(binding)
        body=peer.read_bytes()
        for hardlink in (False,True):
            with self.subTest(hardlink=hardlink):
                peer.unlink()
                if hardlink:os.link(published,peer)
                else:peer.symlink_to(published)
                with self.assertRaises(ValueError):gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
                peer.unlink();peer.write_bytes(body)

    def test_root_and_hashed_depfiles_each_require_complete_current_includes(self):
        binding=self.bind();target,meta,messages,_,_,_,root_dep,deps_dep,_=self.root_cargo(binding)
        for dep in (root_dep,deps_dep):
            body=dep.read_text();dep.write_text('artifact: '+str(self.root/self.directory/'current_fixture.rs')+'\n')
            with self.subTest(depfile=dep),self.assertRaisesRegex(ValueError,'omits current Rust/IR'):
                gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
            dep.write_text(body)

    def test_published_depfile_cannot_use_stripped_lib_basename_fallback(self):
        binding=self.bind();target,meta,messages,published,_,_,root_dep,_,_=self.root_cargo(binding)
        stripped=published.with_name(published.name[3:]).with_suffix('.d')
        self.assertNotEqual(root_dep,stripped)
        root_dep.rename(stripped)
        with self.assertRaises(FileNotFoundError) as error:
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        self.assertEqual(error.exception.filename,str(root_dep))
        self.assertTrue(stripped.is_file())

    def test_hashed_depfile_still_requires_its_existing_stripped_lib_basename(self):
        binding=self.bind();target,meta,messages,_,rmeta,_,_,deps_dep,_=self.root_cargo(binding)
        prefixed=rmeta.with_suffix('.d')
        self.assertNotEqual(deps_dep,prefixed)
        deps_dep.rename(prefixed)
        with self.assertRaises(FileNotFoundError) as error:
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        self.assertEqual(error.exception.filename,str(deps_dep))
        self.assertTrue(prefixed.is_file())

    def test_manifest_relative_direct_and_absolute_transitive_depfiles_bind(self):
        binding=self.bind();target,meta,messages,_,rmeta,_,root_dep,deps_dep,_=self.root_cargo(binding)
        # Exact closed real owned-calls token pattern; this existing synthetic
        # fixture is owned-values, so only its explicitly selected support role
        # is substituted. No genuine Cargo output is changed by this unit test.
        calls_tokens=('current_fixture.rs',
            '../../../../tests-rust-backend/effect-plan-owned-calls-source/support.rs',
            'current/current_generated.rs','current/compact-rust-ir.json')
        tokens=(calls_tokens[0],'../../../../'+self.family['support'],*calls_tokens[2:])
        deps_dep.write_text(str(rmeta)+': '+' '.join(tokens)+'\n')
        # Real published depfiles include transitive absolute runtime inputs;
        # their required direct include set is a subset, not the entire roster.
        root_dep.write_text(root_dep.read_text().rstrip()+' '+str(self.root/'runtime-rs/src/lib.rs')+'\n')
        before=(messages.read_bytes(),root_dep.read_bytes(),deps_dep.read_bytes())
        result=gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))
        self.assertEqual(len(result['includeDependencies']),2)
        self.assertEqual((messages.read_bytes(),root_dep.read_bytes(),deps_dep.read_bytes()),before)
        self.assertEqual({row['depfile'] for row in result['includeDependencies']},{str(root_dep),str(deps_dep)})

    def test_manifest_relative_depfile_escape_still_refuses(self):
        binding=self.bind();target,meta,messages,_,rmeta,_,_,deps_dep,_=self.root_cargo(binding)
        tokens=('current_fixture.rs','../../../../'+self.family['support'],
                'current/current_generated.rs','current/compact-rust-ir.json','../../../../../outside.rs')
        deps_dep.write_text(str(rmeta)+': '+' '.join(tokens)+'\n')
        with self.assertRaisesRegex(ValueError,'depfile input outside Software roots'):
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))

    def test_source_root_relative_depfile_cannot_trigger_alternate_base_fallback(self):
        binding=self.bind();target,meta,messages,_,rmeta,_,_,deps_dep,_=self.root_cargo(binding)
        # These would satisfy the includes only with the old, wrong Source-root
        # interpretation. The single pinned manifest-parent base must refuse.
        tokens=(self.directory+'/current_fixture.rs',self.family['support'],
                self.local+'current_generated.rs',self.local+'compact-rust-ir.json')
        deps_dep.write_text(str(rmeta)+': '+' '.join(tokens)+'\n')
        with self.assertRaisesRegex(ValueError,'omits current Rust/IR/reference inputs'):
            gate.bind_compiled(binding,meta,messages,target,dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[]))

if __name__ == '__main__':
    unittest.main()
