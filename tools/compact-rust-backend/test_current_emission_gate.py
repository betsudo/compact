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

"""Finite75 Source/golden/admission tests; never execute compiler, Rust or SDK."""
import contextlib
import copy
import errno
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import current_emission_gate as gate
import check_fixture_outputs as checker
import fixture_inventory as inventory

ROOT=Path(__file__).resolve().parents[2]


def digest(value):
    return hashlib.sha256(value).hexdigest()


class CurrentEmissionTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name).resolve()
        self.cohort=json.loads((ROOT/gate.COHORT).read_text())
        self.put(gate.COHORT,(ROOT/gate.COHORT).read_bytes())
        self.put(gate.TOOLS+'fixture_registry.json',(ROOT/gate.TOOLS/'fixture_registry.json').read_bytes())
        for row in self.cohort:
            for path in (row['original'],row['current']):self.put(path,(ROOT/path).read_bytes())
        compiler=self.put('synthetic-compiler/compactc',b'Synthetic Software, never executed.\n')
        source=[self.put(path,'Synthetic compiler Source, never compiled.\n') for path in sorted(gate.safe.COMPILER_PATHS)]
        self.admission={'schema':'compact-current-emission-admission/v1','compilerCommit':'b'*40,
            'sourceCommit':'a'*40,'compilerExecutable':compiler['path'],'compilerSoftware':[compiler],
            'compilerSource':source,'host':{'system':gate.sys.platform,'machine':gate.platform.machine()}}
        self.sidecar={'schema':'compact-current-emission-fixtures/v1','entries':[]}
        self.produced={'schema':'compact-current-emission-producer/v1','compilerCommit':'b'*40,
            'sourceCommit':'a'*40,'inputs':copy.deepcopy(self.cohort),'phases':[],'outputs':[]}
        self.formatted={'schema':'compact-current-emission-format/v1','rows':[]}
        for index,row in enumerate(self.cohort):
            stem=Path(row['original']).with_suffix('').as_posix()
            prefix='outputs/current-emission/'+stem;destination=gate.GOLDENS+'/'+stem
            raw=self.put(prefix+'/contract/lib.rs','// synthetic current Rust '+str(index)+'\n')
            rust=self.put(destination+'/lib.rs',(self.root/raw['path']).read_bytes())
            self.produced['outputs'].extend([raw,self.put(prefix+'/contract/compact-rust-ir.json','{"schema_version":20}\n'),
                self.put(prefix+'/contract/rust-capabilities.json','{"schema_version":3,"circuits":[]}\n'),
                self.put(prefix+'/compiler/rust-compatibility.json','{"synthetic":true}\n')])
            programs=[]
            if '--rust-functional-ledger9' in row['flags']:
                contents=json.dumps({'file':row['current'],'synthetic':'whole bytes, not a proof'})+'\n'
                program=self.put(destination+'/checked-programs/case.json',contents);programs.append(program)
                self.produced['outputs'].append(self.put(prefix+'/contract/checked-programs/case.json',contents))
            self.sidecar['entries'].append(dict(original=row['original'],currentSHA256=row['currentSHA256'],
                outputPrefix=prefix,rust=rust,programs=programs))
            self.produced['phases'].append(dict(original=row['original'],cwd='.',argv=[compiler['path'],'--target','rust',
                '--skip-zk','--feature-zkir-v3',*row['flags'],row['current'],prefix],status=self.success()))
            self.formatted['rows'].append(dict(original=row['original'],rawRust=raw,formattedRust=rust,status=self.success()))
        self.reference_entries=copy.deepcopy(self.sidecar['entries'])
        self.sync()

    def success(self):
        return dict(exit=0,limitError=None,postcheckError=None,survivingGroupPids=[])

    def put(self,path,value):
        value=value.encode() if isinstance(value,str) else value
        q=self.root/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(value)
        return dict(path=path,bytes=len(value),sha256=digest(value))

    def json(self,path,value):
        return self.put(path,json.dumps(value,indent=2)+'\n')

    def sync(self):
        self.admission['sidecar']=self.json(gate.SIDECAR,self.sidecar)
        self.admission['producer']=self.json('admitted/producer.json',self.produced)
        self.admission['formatter']=self.json('admitted/formatter.json',self.formatted)
        self.admission_pin=self.json('admitted/admission.json',self.admission)

    def load(self):
        return gate.load_bindings(self.root,self.admission_pin['path'],self.admission_pin['sha256'],
                                  str(self.root/self.admission['compilerExecutable']))

    def test_positive_all75_exact_original_and_current_identities(self):
        # Both independently selected current readers must freeze the same registry.
        self.assertEqual(gate.ORIGINAL_FIELDS_SHA256, gate.safe.ORIGINAL_FIELDS_SHA256)
        bindings=self.load()
        self.assertEqual(len(bindings),75)
        self.assertEqual(set(bindings),{self.root/r['original'] for r in self.cohort})
        self.assertEqual(sum(bool(b.programs) for b in bindings.values()),27)
        self.assertTrue(all(b.fixture.is_relative_to(self.root/gate.GOLDENS) for b in bindings.values()))

    def test_unregistered_missing_extra_and_duplicate_cohort_refuse(self):
        original=copy.deepcopy(self.sidecar['entries'])
        for entries,message in [([], 'UNREGISTERED'),(original[:-1],'cohort'),(original+[original[0]],'cohort')]:
            self.sidecar['entries']=entries;self.sync()
            with self.subTest(message=message),self.assertRaisesRegex(ValueError,message):self.load()
        self.sidecar['entries']=original
        self.sidecar['entries'][0]['original']='examples/unknown.compact';self.sync()
        with self.assertRaisesRegex(ValueError,'cohort'):self.load()

    def test_foreign_host_admission_refuses_before_execution(self):
        self.admission['host']={'system':'foreign','machine':'foreign'};self.sync()
        with self.assertRaisesRegex(ValueError,'admission host differs'):self.load()

    def test_external_digest_and_compiler_cannot_be_inferred(self):
        with self.assertRaisesRegex(ValueError,'digest'):
            gate.load_bindings(self.root,self.admission_pin['path'],'0'*64,str(self.root/'synthetic-compiler/compactc'))
        with self.assertRaisesRegex(ValueError,'executable differs'):
            gate.load_bindings(self.root,self.admission_pin['path'],self.admission_pin['sha256'],str(self.root/'other'))
        self.put('synthetic-compiler/compactc','changed admitted Software')
        with self.assertRaisesRegex(ValueError,'pin changed'):self.load()

    def test_original_fields_and_current_pair_hash_are_frozen(self):
        p=self.root/(gate.TOOLS+'fixture_registry.json');raw=p.read_bytes();data=json.loads(raw)
        data['sources'][0]['qualification']='changed old original field';p.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,'original291'):self.load()
        p.write_bytes(raw)
        self.put(self.cohort[0]['current'],'different current source')
        with self.assertRaisesRegex(ValueError,'input changed'):self.load()

    def test_failed_phase_wrong_epoch_and_absolute_source_argument_refuse(self):
        phase=self.produced['phases'][0];original=copy.deepcopy(phase)
        for key,value in [('status',dict(self.success(),exit=1)),('cwd','/Users/synthetic'),
                          ('argv',phase['argv'][:-2]+['/'+phase['argv'][-2],phase['argv'][-1]])]:
            phase.clear();phase.update(copy.deepcopy(original));phase[key]=value;self.sync()
            with self.subTest(key=key),self.assertRaises(ValueError):self.load()
        phase.clear();phase.update(original);self.produced['compilerCommit']='c'*40;self.sync()
        with self.assertRaisesRegex(ValueError,'epoch/input'):self.load()

    def test_rust_drift_alias_and_escaping_admission_refuse(self):
        entry=self.sidecar['entries'][0];path=self.root/entry['rust']['path'];raw=path.read_bytes()
        path.write_bytes(raw+b'one byte')
        with self.assertRaisesRegex(ValueError,'pin changed'):self.load()
        path.unlink();backup=self.root/'backup.rs';backup.write_bytes(raw);path.symlink_to(backup)
        with self.assertRaisesRegex(ValueError,'alias'):self.load()
        with self.assertRaisesRegex(ValueError,'unsafe'):
            gate.load_bindings(self.root,'../admission.json',self.admission_pin['sha256'],'synthetic-compiler/compactc')

    def test_complete_raw_program_rosters_and_no_label_normalization(self):
        entry=next(e for e in self.sidecar['entries'] if e['programs']);program=entry['programs'][0]
        # Explicitly rebind the sidecar/formatter envelope so raw producer equality
        # is the refusing check, rather than a stale transport hash.
        changed=self.put(program['path'],b'{"file":"rewritten-label"}\n');entry['programs'][0]=changed;self.sync()
        with self.assertRaisesRegex(ValueError,'raw checked program differs'):self.load()

    def test_extra_output_and_program_files_refuse(self):
        self.produced['outputs'].append(self.put('outputs/extra.json','{}'));self.sync()
        with self.assertRaisesRegex(ValueError,'producer output roster'):self.load()
        self.produced['outputs'].pop();(self.root/'outputs/extra.json').unlink();self.sync()
        self.put(gate.GOLDENS+'/extra/no-extension','must not disappear')
        with self.assertRaisesRegex(ValueError,'golden output roster'):self.load()

    def test_unlisted_raw_producer_file_cannot_hide_a_partial_inventory(self):
        entry=self.sidecar['entries'][0]
        self.put(entry['outputPrefix']+'/unlisted.bin','not in producer manifest')
        with self.assertRaisesRegex(ValueError,'producer output roster'):self.load()

    def test_postbinding_mutation_and_new_namespace_file_refuse(self):
        bindings=self.load();binding=next(iter(bindings.values()))
        self.put(gate.GOLDENS+'/extra/new.json','{}')
        with self.assertRaisesRegex(ValueError,'roster changed'):gate.unchanged(binding)
        (self.root/gate.GOLDENS/'extra/new.json').unlink()
        binding.fixture.write_bytes(binding.fixture.read_bytes()+b'changed')
        with self.assertRaisesRegex(ValueError,'pin changed'):gate.unchanged(binding)

    def test_directory_scan_permission_error_propagates(self):
        real_scandir=gate.os.scandir;blocked=self.root/gate.GOLDENS
        def scan(path):
            if Path(path)==blocked:raise PermissionError(errno.EACCES,'synthetic scan refusal',str(path))
            return real_scandir(path)
        with mock.patch.object(gate.os,'scandir',side_effect=scan):
            with self.assertRaisesRegex(PermissionError,'synthetic scan refusal'):self.load()

    def test_fresh_programs_rejects_nonjson_and_nested_outputs(self):
        self.assertEqual(gate.fresh_programs(self.root),{})
        self.put('contract/checked-programs/case.json','{"file":"raw-label"}\n')
        self.assertEqual(gate.fresh_programs(self.root),{'case.json':b'{"file":"raw-label"}\n'})
        self.put('contract/checked-programs/hidden.bin','must not disappear')
        with self.assertRaisesRegex(ValueError,'unexpected fresh'):gate.fresh_programs(self.root)
        (self.root/'contract/checked-programs/hidden.bin').unlink()
        self.put('contract/checked-programs/nested/case.json','{}')
        with self.assertRaisesRegex(ValueError,'unexpected fresh'):gate.fresh_programs(self.root)

    def test_failed_or_rebound_formatter_cannot_admit_current_rust(self):
        record=self.formatted['rows'][0];record['status']['exit']=1;self.sync()
        with self.assertRaisesRegex(ValueError,'failed or incomplete'):self.load()
        record['status']=self.success();record['rawRust']=dict(record['rawRust'],sha256='0'*64);self.sync()
        with self.assertRaisesRegex(ValueError,'formatter raw/current'):self.load()

    def checker(self, *, update=False, drift=False, admission=True, paired=True,
                index=0, compiler_name=None, unrelated_path=None, temporary_factory=None, internal_link=False):
        row=self.cohort[index];info=self.root.lstat();retained=self.put('retained/original.rs','// retained unchanged\n')
        registration=inventory.SourceRegistration(source=self.root/row['original'],role=inventory.SourceRole.FLAT_LIBRARY,
            source_sha256=row['originalSHA256'],manifest=None,package=None,library=self.root/retained['path'],
            generated_library=self.root/retained['path'],retained_ir=None,retained_ir_sha256=None,build_script=None,
            generated_artifact=None,consumer=None,namespace=None,compiler_tests=(),input_fingerprints=tuple(
                (self.root/row[p],row[h]) for p,h in ([('original','originalSHA256'),('current','currentSHA256')] if paired else [('original','originalSHA256')])),
            frontend_flags=tuple(row['flags']),qualification='Synthetic Source transport only',
            current_source=self.root/row['current'] if paired else None,current_source_sha256=row['currentSHA256'] if paired else None,registry_root=self.root,
            registry_root_identity=(info.st_dev,info.st_ino,info.st_uid,info.st_mode))
        commands=[];expected=self.reference_entries[index]
        def transport(command,**kwargs):
            commands.append(command)
            if command[0]!='rustfmt':
                if update:raise AssertionError('paired update must not execute a producer')
                output=Path(command[-1])/'contract';output.mkdir()
                raw=(self.root/expected['rust']['path']).read_bytes() if paired else b'// retained unchanged\n'
                (output/'lib.rs').write_bytes(raw+(b'changed' if drift else b''))
                (output/'rust-capabilities.json').write_text('{"schema_version":3,"circuits":[]}')
                if expected['programs']:
                    (output/'checked-programs').mkdir()
                    for p in expected['programs']:
                        program=output/'checked-programs'/Path(p['path']).name
                        contents=(self.root/p['path']).read_bytes()
                        if internal_link:
                            backup=output/'ordinary-program-copy.json';backup.write_bytes(contents)
                            program.symlink_to(backup)
                        else:program.write_bytes(contents)
            return subprocess.CompletedProcess(command,0,'','')
        argv=['check_fixture_outputs.py','--only',Path(row['original']).name]
        if admission:argv+=['--current-emission-admission',self.admission_pin['path'],'--current-emission-admission-sha256',self.admission_pin['sha256']]
        if update:argv+=['--update']
        environment={'COMPACTC':compiler_name if compiler_name is not None else str(self.root/'synthetic-compiler/compactc')}
        if unrelated_path is not None:environment['PATH']=str(unrelated_path)
        factory=temporary_factory if temporary_factory is not None else tempfile.TemporaryDirectory
        errors=io.StringIO()
        with mock.patch.object(checker,'ROOT',self.root),mock.patch.object(checker.fixture_inventory,'source_registry',return_value=(registration,)),mock.patch.object(checker,'run',side_effect=transport),mock.patch.dict(checker.os.environ,environment),mock.patch.object(checker.sys,'argv',argv),mock.patch.object(checker.tempfile,'TemporaryDirectory',side_effect=factory),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(errors):
            result=checker.main()
        self.last_checker_stderr=errors.getvalue()
        self.assertEqual((self.root/retained['path']).read_bytes(),b'// retained unchanged\n')
        return result,commands

    def test_checker_bare_compiler_executes_admitted_absolute_file_despite_path(self):
        compiler=self.put('compactc','admitted synthetic compiler; never executed')
        self.admission['compilerExecutable']='compactc';self.admission['compilerSoftware']=[compiler]
        for phase in self.produced['phases']:phase['argv'][0]='compactc'
        self.sync()
        unrelated=self.root/'unrelated-bin';self.put('unrelated-bin/compactc','wrong PATH compiler; never executed')
        result,commands=self.checker(compiler_name='compactc',unrelated_path=unrelated)
        self.assertEqual(result,0)
        self.assertEqual(commands[0][0],str(self.root/'compactc'))
        self.assertNotEqual(commands[0][0],str(unrelated/'compactc'))

    def test_checker_canonicalizes_owned_temp_ancestor_but_refuses_internal_links(self):
        real_parent=self.root/'owned-temp-parent';real_parent.mkdir()
        alias_parent=self.root/'temp-parent-alias';alias_parent.symlink_to(real_parent,target_is_directory=True)
        real_temporary=tempfile.TemporaryDirectory;exposed=[]
        @contextlib.contextmanager
        def temporary(*args,**kwargs):
            with real_temporary(*args,dir=real_parent,**kwargs) as actual:
                alias=alias_parent/Path(actual).name;exposed.append(alias)
                yield str(alias)
        index=next(i for i,row in enumerate(self.cohort) if '--rust-functional-ledger9' in row['flags'])
        result,commands=self.checker(index=index,temporary_factory=temporary)
        self.assertEqual(result,0)
        self.assertEqual(len(exposed),1)
        self.assertEqual(Path(commands[0][-1]).parent,real_parent)
        self.assertNotEqual(Path(commands[0][-1]).parent,alias_parent)
        result,commands=self.checker(index=index,temporary_factory=temporary,internal_link=True)
        self.assertEqual(result,1)
        self.assertIn('alias',self.last_checker_stderr)
        self.assertEqual(Path(commands[0][-1]).parent,real_parent)

    def test_checker_explicit_current_lane_and_full_byte_refusal(self):
        result,commands=self.checker();self.assertEqual(result,0)
        self.assertEqual(commands[0][-2],self.cohort[0]['current'])
        self.assertIn('--feature-zkir-v3',commands[0])
        self.assertEqual(self.checker(drift=True)[0],1)

    def test_checker_keeps_unpaired_retained_route_and_default_pair_red(self):
        result,commands=self.checker(paired=False);self.assertEqual(result,0)
        self.assertEqual(commands[0][-2],str(self.root/self.cohort[0]['original']))
        self.assertEqual(self.checker(admission=False)[0],1)

    def test_checker_missing_current_data_never_falls_back_and_update_cannot_run(self):
        self.sidecar['entries']=[];self.sync()
        result,commands=self.checker();self.assertEqual(result,1);self.assertEqual(commands,[])
        result,commands=self.checker(update=True);self.assertEqual(result,1);self.assertEqual(commands,[])


if __name__=='__main__':
    unittest.main()
