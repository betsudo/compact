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

"""UNRUN synthetic import consistency and real owned-temp file guards only.

No authentic artifact, Nix import, compiler, formatter or production admission.
"""
import argparse
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import current_emission_derived_gate as gate
import test_current_emission_derived_gate as base

spec=importlib.util.spec_from_file_location('native_import_owner',Path(__file__).resolve().parents[2]/'.github/scripts/compiler_closure.py')
owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)


class NativeImportReproductionControls(unittest.TestCase):
    def setUp(self):
        # Existing metadata fixture has no execution/signature authority.
        self.d=base.DerivedEmissionTests('test_positive_all75_keeps_absolute_raw_facts_and_distinct_epochs')
        self.d.setUp();self.addCleanup(self.d.doCleanups)
        self.context=dict(repository='betsudo/compact',source_sha='c'*40,system='x86_64-linux',run_id='100',run_attempt='3',producer_attempt='1',artifact_id='42')
        self.output='/nix/store/'+'a'*32+'-synthetic-package'
        forwarder=self.d.put(gate.NIX_FORWARDER,owner.native_forwarder_body(self.output));(self.d.root/gate.NIX_FORWARDER).chmod(0o555)
        lock=self.d.put('flake.lock',b'synthetic lock, never evaluated\n')
        producer=dict(source_sha=self.context['source_sha'],system='x86_64-linux',run_id='100',run_attempt='1',
            flake_sha256=hashlib.sha256((self.d.root/'flake.nix').read_bytes()).hexdigest(),lock_sha256=lock['sha256'])
        nar='sha256-'+base64.b64encode(bytes(32)).decode()
        self.receipt=dict(schema='compact-compiler-import-forwarder/v1',context=copy.deepcopy(self.context),producer=producer,
            artifact=dict(id='42',name='compiler-100-1-x86_64-linux-'+'c'*40,run_id='100',digest='sha256:'+'1'*64,zipSHA256='1'*64),
            nix=dict(output=self.output,derivation=self.output+'.drv',closure={self.output:nar},archiveSHA256='2'*64),
            packageFiles=[dict(path=self.output+'/'+p,bytes=1,sha256='3'*64) for p in ('bin/compactc','bin/compactc-scheme','share/compactc/runtime-rs/Cargo.toml','share/compactc/runtime-rs-macros/Cargo.toml')],
            forwarder=forwarder,interpreter='/bin/sh',materialScope='VERIFIED_SAME_RUN_NIX_IMPORT_AND_ORDINARY_FORWARDER_SMOKE_ONLY',
            nixTrust='IMPORTED_IMMUTABLE_STORE_SERVICE_BOUNDARY_NOT_CONSUMED_IMAGE_PROOF',qualified=False)
        source=self.d.reproduction['compilerSource']
        self.d.reproduction=dict(schema=gate.NIX_REPRODUCTION,host=dict(system='linux',machine='x86_64'),
            rawLineage=dict(rustCommit=gate.RUST,schemeCommit=gate.SCHEME,inputCommit=gate.INPUT),
            compilerBuildCommit=self.context['source_sha'],compilerExecutable=gate.NIX_FORWARDER,compilerMaterial={},compilerSource=source)
        self.sync()

    def sync(self):
        self.d.reproduction['compilerMaterial']=self.d.json(gate.NIX_IMPORT,self.receipt);self.d.sync()

    def load(self,context):
        with self.d.authority_fixture(),mock.patch.object(gate.legacy.sys,'platform','linux'),mock.patch.object(gate.legacy.platform,'machine',return_value='x86_64'):
            return gate.load_bindings(self.d.root,self.d.stage_pin['path'],self.d.stage_pin['sha256'],str(self.d.root/self.d.reproduction['compilerExecutable']),
                reproduction_path=self.d.reproduction_pin['path'],reproduction_sha256=self.d.reproduction_pin['sha256'],compiler_import_context=context)

    def test_native_build_revision_stays_separate_from_raw_owners(self):
        bindings=self.load(self.context);self.assertEqual(len(bindings),75);gate.finish_batch(bindings)
        self.assertNotEqual(self.d.reproduction['compilerBuildCommit'],gate.RUST)
        self.assertEqual(self.d.plan['compilerSourceCommit'],gate.RUST)
        self.assertEqual(self.d.reproduction['rawLineage'],dict(rustCommit=gate.RUST,schemeCommit=gate.SCHEME,inputCommit=gate.INPUT))

    def test_missing_or_different_independent_context_cannot_self_authenticate(self):
        for context in (None,{},dict(self.context,source_sha=gate.RUST),dict(self.context,run_id='101'),dict(self.context,artifact_id='43'),dict(self.context,producer_attempt='2'),dict(self.context,run_attempt='4'),dict(self.context,repository='other/repo')):
            with self.subTest(context=context),self.assertRaises(ValueError):self.load(context)

    def test_same_run_zip_source_closure_and_package_join_refusals(self):
        original=copy.deepcopy(self.receipt)
        for change in ('source','zip','artifact','nar','output','runtime','qualification'):
            self.receipt=copy.deepcopy(original)
            if change=='source':self.receipt['producer']['source_sha']=gate.RUST
            elif change=='zip':self.receipt['artifact']['digest']='sha256:'+'0'*64
            elif change=='artifact':self.receipt['artifact']['name']=self.receipt['artifact']['name'].replace('-1-','-3-')
            elif change=='nar':self.receipt['nix']['closure'][self.output]='sha256-not-canonical'
            elif change=='output':self.receipt['nix']['closure']={}
            elif change=='runtime':self.receipt['packageFiles'].pop()
            else:self.receipt['qualified']=True
            self.sync()
            with self.subTest(change=change),self.assertRaises(ValueError):self.load(self.context)

    def test_forwarder_role_body_and_alias_cannot_be_substituted(self):
        self.d.reproduction['compilerExecutable']=self.output+'/bin/compactc';self.sync()
        with self.assertRaises(ValueError):self.load(self.context)
        self.d.reproduction['compilerExecutable']=gate.NIX_FORWARDER
        (self.d.root/gate.NIX_FORWARDER).unlink()
        self.receipt['forwarder']=self.d.put(gate.NIX_FORWARDER,b'#!/bin/sh\nexit 0\n');(self.d.root/gate.NIX_FORWARDER).chmod(0o555);self.sync()
        with self.assertRaises(ValueError):self.load(self.context)
        path=self.d.root/gate.NIX_FORWARDER;path.unlink();path.symlink_to(self.d.root/'flake.nix')
        with self.assertRaises(ValueError):self.load(self.context)

    def test_source69_flake_and_legacy_context_cannot_be_ignored(self):
        self.d.reproduction['compilerSource']=self.d.reproduction['compilerSource'][:-1];self.sync()
        with self.assertRaises(ValueError):self.load(self.context)
        self.d.reproduction['compilerSource']=copy.deepcopy(self.d.fixture.admission['compilerSource']);self.sync()
        (self.d.root/'flake.lock').write_bytes(b'changed actual lock')
        with self.assertRaises(ValueError):self.load(self.context)
        self.d.reproduction['schema']='compact-current-emission-reproduction/v1';self.sync()
        with self.assertRaises(ValueError):self.load(self.context)

    def test_forwarder_and_receipt_are_in_the_existing_immutable_barrier(self):
        bindings=self.load(self.context);(self.d.root/gate.NIX_FORWARDER).chmod(0o755)
        with self.assertRaises(ValueError):gate.finish_batch(bindings)

    def test_import_context_cli_cannot_select_legacy_or_update_lane(self):
        for extra in ([],['--update'],['--fixture-source','original']):
            argv=['check_fixture_outputs.py','--current-emission-compiler-import-context',json.dumps(self.context),*extra]
            with self.subTest(extra=extra),mock.patch.object(base.checker.sys,'argv',argv),mock.patch.object(base.checker,'run') as command:
                with self.assertRaises(SystemExit):base.checker.main()
                command.assert_not_called()


    def source_epoch(self):
        # Synthetic owned-Git observations only, never a service/Nix admission.
        self.historical69=copy.deepcopy(self.d.reproduction['compilerSource'])
        changed='compiler/rust-ir-passes.ss'
        self.current_body=b'owned synthetic NEW compiler Source, never executed\n'
        current=self.d.put(changed,self.current_body)
        current69=[current if pin['path']==changed else copy.deepcopy(pin) for pin in self.historical69]
        commit=b'tree '+b'd'*40+b'\nauthor Synthetic <synthetic@example.invalid> 0 +0000\ncommitter Synthetic <synthetic@example.invalid> 0 +0000\n\nOwned synthetic commit object, never a repository claim.\n'
        self.context['source_sha']=hashlib.sha1(b'commit '+str(len(commit)).encode()+b'\0'+commit).hexdigest()
        self.receipt['context']=copy.deepcopy(self.context)
        self.receipt['producer']['source_sha']=self.context['source_sha']
        self.receipt['artifact']['name']='compiler-100-1-x86_64-linux-'+self.context['source_sha']
        self.sync()
        self.d.put(gate.PAYLOAD_CHANNEL,b'owned synthetic channel, not an admission\n')
        self.d.put(gate.PAYLOAD_ARCHIVE,b'owned synthetic archive bytes, never extracted\n')
        info=self.d.root.lstat()
        paths=gate.safe.COMPILER_PATHS|{'flake.lock',gate.PAYLOAD_CHANNEL,gate.PAYLOAD_ARCHIVE,gate.NIX_IMPORT,gate.NIX_FORWARDER}
        self.epoch=dict(schema=gate.NIX_SOURCE_CAPTURE,context=copy.deepcopy(self.context),
            rootIdentity=[info.st_dev,info.st_ino,info.st_uid,info.st_mode],compilerSource=current69,
            states={path:gate.file_state(self.d.root,{'path':path}) for path in paths},archiveSHA256='e'*64,
            sourceTree='d'*40,commitObject=base64.b64encode(commit).decode(),trackedSourceClean=True,qualified=False)
        self.d.reproduction.update(schema=gate.NIX_SOURCE_REPRODUCTION,compilerSource=current69,
            sourceDelta=gate.compiler_source_delta(self.historical69,current69),compilerBuildTree='d'*40,
            compilerBuildCommit=self.context['source_sha'])
        self.save_epoch()

    def save_epoch(self):
        self.d.reproduction['sourceEpoch']=self.d.json(gate.NIX_SOURCE,self.epoch)
        # Do not rewrite the already captured import receipt or its physical state.
        self.d.sync()

    def test_new_source_epoch_keeps_historical_raw_and_all75_goldens(self):
        self.source_epoch()
        original=self.d.stage['lineage']['rustSource69'].copy()
        raw=(self.d.root/self.d.stage['raw']['result']['path']).read_bytes()
        bindings=self.load(self.context)
        self.assertEqual(len(bindings),75);gate.finish_batch(bindings)
        self.assertEqual(self.d.stage['lineage']['rustSource69'],original)
        self.assertEqual((self.d.root/self.d.stage['raw']['result']['path']).read_bytes(),raw)
        self.assertEqual(self.d.reproduction['sourceDelta'][0]['path'],'compiler/rust-ir-passes.ss')
        self.assertNotEqual(self.historical69,self.d.reproduction['compilerSource'])
        self.assertFalse(self.epoch['qualified'])

    def test_old_native_schema_still_refuses_a_new_source_body(self):
        self.source_epoch();self.d.reproduction['schema']=gate.NIX_REPRODUCTION
        for key in ('sourceEpoch','sourceDelta','compilerBuildTree'):self.d.reproduction.pop(key)
        self.d.sync()
        with self.assertRaises(ValueError):self.load(self.context)

    def test_foreign_commit_tree_dirty_scope_and_copied_context_refuse(self):
        self.source_epoch();baseline=copy.deepcopy(self.epoch)
        for change in ('source','tree','object','dirty','qualified','context','root','state'):
            self.epoch=copy.deepcopy(baseline)
            if change=='source':self.epoch['context']['source_sha']='b'*40
            elif change=='tree':self.epoch['sourceTree']='b'*40
            elif change=='object':self.epoch['commitObject']=base64.b64encode(b'tree '+b'b'*40+b'\n').decode()
            elif change=='dirty':self.epoch['trackedSourceClean']=False
            elif change=='qualified':self.epoch['qualified']=True
            elif change=='context':self.epoch['context']['repository']='other/repository'
            elif change=='root':self.epoch['rootIdentity'][1]+=1
            else:self.epoch['states']['compiler/rust-ir-passes.ss'][1]+=1
            self.save_epoch()
            with self.subTest(change=change),self.assertRaises(ValueError):self.load(self.context)

    def test_source_roster_missing_duplicate_extra_and_foreign_digest_refuse(self):
        self.source_epoch();baseline=copy.deepcopy(self.epoch)
        for change in ('missing','duplicate','extra','digest'):
            self.epoch=copy.deepcopy(baseline);rows=self.epoch['compilerSource']
            if change=='missing':rows.pop()
            elif change=='duplicate':rows.append(copy.deepcopy(rows[0]))
            elif change=='extra':rows.append(dict(path='foreign/compiler.ss',bytes=1,sha256='1'*64))
            else:rows[0]['sha256']='1'*64
            self.d.reproduction['compilerSource']=copy.deepcopy(rows);self.save_epoch()
            with self.subTest(change=change),self.assertRaises(ValueError):self.load(self.context)

    def test_delta_empty_missing_path_or_wrong_old_new_identity_refuses(self):
        self.source_epoch();baseline=copy.deepcopy(self.d.reproduction['sourceDelta'])
        for change in ('empty','missing-path','old','new','duplicate'):
            delta=copy.deepcopy(baseline)
            if change=='empty':delta=[]
            elif change=='missing-path':delta[0].pop('path')
            elif change=='old':delta[0]['historicalSHA256']='1'*64
            elif change=='new':delta[0]['currentSHA256']='2'*64
            else:delta.append(copy.deepcopy(delta[0]))
            self.d.reproduction['sourceDelta']=delta;self.d.sync()
            with self.subTest(change=change),self.assertRaises(ValueError):self.load(self.context)

    def test_current_source_body_substitution_is_not_an_epoch_exception(self):
        self.source_epoch();self.d.put('compiler/rust-ir-passes.ss',b'foreign current Source body\n')
        with self.assertRaises(ValueError):self.load(self.context)

    def test_new_source_and_capture_remain_in_final_immutable_barrier(self):
        self.source_epoch();bindings=self.load(self.context)
        self.d.put('compiler/rust-ir-passes.ss',self.current_body+b'changed\n')
        with self.assertRaises(ValueError):gate.finish_batch(bindings)

    def test_new_epoch_does_not_relabel_failed_historical_raw_capture(self):
        self.source_epoch();self.d.result['qualified']=True;self.d.sync()
        with self.assertRaises(ValueError):self.load(self.context)


class ImportForwarderOwnedFileControls(unittest.TestCase):
    def test_forwarder_uses_only_exact_validated_package_context(self):
        output='/nix/store/'+'a'*32+'-compactc'
        body=owner.native_forwarder_body(output)
        self.assertIn(('export COMPACTC_SCHEME='+output+'/bin/compactc-scheme\n').encode(),body)
        self.assertIn(('export COMPACT_RUST_RUNTIME_DIR='+output+'/share/compactc\n').encode(),body)
        self.assertTrue(body.endswith(('exec '+output+'/bin/compactc "$@"\n').encode()))
        for path in ('/tmp/compactc',output+'/../other',output+';echo-unsafe',output+'$(id)'):
            with self.subTest(path=path),self.assertRaises(ValueError):owner.native_forwarder_body(path)

    def test_real_owned_writer_refuses_overwrite_links_and_other_roles(self):
        with tempfile.TemporaryDirectory() as temporary,mock.patch.object(owner,'ROOT',Path(temporary).resolve()):
            body=b'public synthetic executable bytes; never run\n'
            pin=owner.write_new_current_material(owner.FORWARDER,body,0o555);path=owner.ROOT/owner.FORWARDER
            self.assertEqual(owner.ordinary_material_bytes(path),body);self.assertEqual(pin['sha256'],hashlib.sha256(body).hexdigest());self.assertEqual(path.stat().st_mode&0o777,0o555)
            with self.assertRaises(FileExistsError):owner.write_new_current_material(owner.FORWARDER,body,0o555)
            with self.assertRaises(ValueError):owner.write_new_current_material('../outside',body,0o555)
            alias=owner.ROOT/'hardlink';os.link(path,alias)
            with self.assertRaises(ValueError):owner.ordinary_material_bytes(path)
            alias.unlink();alias.symlink_to(path)
            with self.assertRaises(OSError):owner.ordinary_material_bytes(alias)

    def test_failed_authentication_boundaries_never_emit_material(self):
        output='/nix/store/'+'a'*32+'-synthetic'
        nar='sha256-'+base64.b64encode(bytes(32)).decode()
        expected=dict(source_sha='c'*40,system='x86_64-linux',run_id='1',run_attempt='1')
        args=argparse.Namespace(emit_current_emission_material=True)
        for failure in ('nar','deriver','smoke','source'):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as temporary:
                directory=Path(temporary);archive=directory/'closure.nar-export';archive.write_bytes(b'SYNTHETIC NOT A NIX EXPORT')
                value=dict(schema=1,identity=expected,output=output,derivation=output+'.drv',closure={output:nar},archive_sha256=owner.sha(archive))
                (directory/'manifest.json').write_text(json.dumps(value))
                with mock.patch.object(owner,'unpack_artifact'),mock.patch.object(owner,'identity',return_value={} if failure=='source' else expected),mock.patch.object(owner,'text_import',return_value=[output]),mock.patch.object(owner,'text',side_effect=[output,output+('.wrong.drv' if failure=='deriver' else '.drv')]),mock.patch.object(owner,'info',return_value={} if failure=='nar' else {output:nar}),mock.patch.object(owner,'smoke_material',side_effect=ValueError('synthetic smoke failure') if failure=='smoke' else None),mock.patch.object(owner,'emit_current_emission_material') as emit:
                    with self.assertRaises(ValueError):owner.consume(args,expected,directory,value['derivation'],output)
                    emit.assert_not_called()

    def test_real_root_rebind_retains_both_copies_and_refuses(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary).resolve()/'declared';root.mkdir();saved=root.with_name('retained-root');body=b'public synthetic Root-rebind bytes\n'
            real_fsync=os.fsync
            def rebind(handle):
                real_fsync(handle);root.rename(saved);root.mkdir();replacement=root/owner.FORWARDER;replacement.parent.mkdir(parents=True);replacement.write_bytes(body);replacement.chmod(0o555)
            with mock.patch.object(owner,'ROOT',root),mock.patch.object(owner.os,'fsync',side_effect=rebind):
                with self.assertRaisesRegex(ValueError,'Root/ancestor/parent rebound'):owner.write_new_current_material(owner.FORWARDER,body,0o555)
            self.assertEqual((saved/owner.FORWARDER).read_bytes(),body);self.assertEqual((root/owner.FORWARDER).read_bytes(),body)

    def test_real_final_parent_rebind_retains_both_copies_and_refuses(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary).resolve();parent=(root/owner.FORWARDER).parent;saved=parent.with_name('retained-parent');body=b'public synthetic parent-rebind bytes\n'
            real_fsync=os.fsync
            def rebind(handle):
                real_fsync(handle);parent.rename(saved);parent.mkdir();replacement=parent/'compactc';replacement.write_bytes(body);replacement.chmod(0o555)
            with mock.patch.object(owner,'ROOT',root),mock.patch.object(owner.os,'fsync',side_effect=rebind):
                with self.assertRaisesRegex(ValueError,'Root/ancestor/parent rebound'):owner.write_new_current_material(owner.FORWARDER,body,0o555)
            self.assertEqual((saved/'compactc').read_bytes(),body);self.assertEqual((parent/'compactc').read_bytes(),body)

    def test_real_byte_equal_file_substitution_is_not_written_inode(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary).resolve();path=root/owner.FORWARDER;saved=root/'retained-written-file';body=b'public synthetic named-entry bytes\n'
            real_fsync=os.fsync
            def substitute(handle):
                real_fsync(handle);path.rename(saved);path.write_bytes(body);path.chmod(0o555)
            with mock.patch.object(owner,'ROOT',root),mock.patch.object(owner.os,'fsync',side_effect=substitute):
                with self.assertRaisesRegex(ValueError,'fd/body/named entry rebound'):owner.write_new_current_material(owner.FORWARDER,body,0o555)
            self.assertEqual(saved.read_bytes(),body);self.assertEqual(path.read_bytes(),body)


if __name__=='__main__':unittest.main()

