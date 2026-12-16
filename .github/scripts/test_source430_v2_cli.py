#!/usr/bin/env python3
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

"""Pure explicit-v2 dispatch, map custody and refusal controls; no compiler work."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/compact-rust-backend'))
import current_emission_source430_gate as gate
import check_fixture_outputs as checker
import stage_current_emission_ci as stager


class ExplicitV2CLIControls(unittest.TestCase):
    def context(self):
        return dict(repository='betsudo/compact',source_sha='c'*40,system='x86_64-linux',
                    run_id='2',run_attempt='1',producer_attempt='1',artifact_id='3')

    def value(self):
        pin=lambda name:dict(path=gate.PREFIX+name,bytes=1,sha256='a'*64)
        return dict(schema='source430-explicit-v2-input-map/v1',
                    current_sources=pin('current-sources.json'),
                    expected_roles={'consumer.py':'consumer','verifier.py':'verifier'},
                    archived_capture=pin('archived239.zip'),
                    qualification_pins={k:pin(k+'.json')for k in gate.ACTIVATION})

    def write(self,root,value):
        name=gate.PREFIX+'invocation-map.json';p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
        raw=json.dumps(value,sort_keys=True).encode();p.write_bytes(raw)
        return name,hashlib.sha256(raw).hexdigest()

    def load(self,root,name,hs):
        return gate.load_bindings_v2_map(root,gate.ADMISSION,'a'*64,'compiler',
            reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,
            compiler_import_context=self.context(),authority_map_path=name,authority_map_sha256=hs)

    def test_explicit_map_dispatches_all_roles_and_held_map_pin(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();value=self.value();name,hs=self.write(root,value)
            with mock.patch.object(gate,'load_bindings',return_value={'sentinel':True})as load:
                self.assertEqual(self.load(root,name,hs),{'sentinel':True})
            args=load.call_args.kwargs['_v2_inputs']
            for key in ('current_sources','expected_roles','archived_capture','qualification_pins'):
                self.assertEqual(args[key],value[key])
            self.assertEqual(args['authority_map']['path'],name)
            self.assertEqual(args['authority_map']['sha256'],hs)
            self.assertTrue(all(v is None for v in gate.ACTIVATION.values()))

    def test_missing_extra_or_duplicate_roles_and_digest_refuse_before_loading(self):
        for mutation in ('digest','missing','extra','qualification','schema','duplicate'):
            with self.subTest(mutation=mutation),tempfile.TemporaryDirectory()as d:
                root=Path(d).resolve();value=self.value()
                if mutation=='missing':value.pop('current_sources')
                if mutation=='extra':value['fallback']={}
                if mutation=='qualification':value['qualification_pins'].pop('nativeSourceV2')
                if mutation=='schema':value['schema']='legacy'
                name,hs=self.write(root,value)
                if mutation=='digest':hs='f'*64
                if mutation=='duplicate':
                    p=root/name;raw=p.read_bytes().replace(b'{',b'{"schema":"duplicate",',1)
                    p.write_bytes(raw);hs=hashlib.sha256(raw).hexdigest()
                with mock.patch.object(gate,'load_bindings')as old,self.assertRaises(ValueError):
                    self.load(root,name,hs)
                old.assert_not_called()

    def test_archived_context_and_map_alias_refuse_before_loading(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();name,hs=self.write(root,self.value())
            context=self.context();context['run_id']=gate.v2.ARCHIVED_RUN
            with mock.patch.object(gate,'load_bindings')as old,self.assertRaisesRegex(ValueError,'archived'):
                gate.load_bindings_v2_map(root,gate.ADMISSION,'a'*64,'compiler',
                    reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,
                    compiler_import_context=context,authority_map_path=name,authority_map_sha256=hs)
            old.assert_not_called()
            p=root/name;target=p.with_name('target');p.rename(target);p.symlink_to(target)
            with mock.patch.object(gate,'load_bindings')as old,self.assertRaises(ValueError):self.load(root,name,hs)
            old.assert_not_called()

    def test_map_bound_and_outside_namespace_refuse_before_loading(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();name,hs=self.write(root,self.value())
            with mock.patch.object(gate,'load_bindings')as old,self.assertRaises(ValueError):
                self.load(root,'outside.json',hs)
            old.assert_not_called()
            p=root/name;p.write_bytes(p.read_bytes()+b' '*(1024**2))
            with mock.patch.object(gate,'load_bindings')as old,self.assertRaisesRegex(ValueError,'1MiB'):
                self.load(root,name,hashlib.sha256(p.read_bytes()).hexdigest())
            old.assert_not_called()

    def test_map_finally_barrier_rejects_mutation_even_on_loader_failure(self):
        for fail in (False,True):
            with self.subTest(fail=fail),tempfile.TemporaryDirectory()as d:
                root=Path(d).resolve();name,hs=self.write(root,self.value())
                def change(*args,**kwargs):
                    with (root/name).open('ab')as f:f.write(b' ')
                    if fail:raise RuntimeError('downstream')
                    return {}
                with mock.patch.object(gate,'load_bindings',side_effect=change),self.assertRaises(ValueError):
                    self.load(root,name,hs)

    def test_shared_final_barrier_covers_map_body_and_exact_namespace(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();name,hs=self.write(root,self.value())
            pin=dict(path=name,bytes=(root/name).stat().st_size,sha256=hs)
            snap=gate.Snapshot(gate.canonical([pin]),gate.canonical({name:gate.history.file_state(root,pin)}),
                gate.canonical([name]),{},gate.canonical([]))
            bindings={i:gate.Binding(root,None,'unused',(),snap,b'[]')for i in range(75)}
            with mock.patch.object(gate.history,'finish_batch'):
                gate.finish_batch(bindings)
                extra=root/(gate.PREFIX+'unpinned-map.json');extra.write_text('{}')
                with self.assertRaisesRegex(ValueError,'namespace'):gate.finish_batch(bindings)
                extra.unlink();(root/name).write_bytes(b'changed')
                with self.assertRaises(ValueError):gate.finish_batch(bindings)

    def checker_call(self,argv):
        with mock.patch.object(sys,'argv',['check_fixture_outputs.py',*argv]),mock.patch.dict(checker.os.environ,{'COMPACTC':'/unused/compiler'}),\
             mock.patch.object(checker.fixture_inventory,'source_registry',return_value=[]),mock.patch('sys.stdout',new_callable=io.StringIO),mock.patch('sys.stderr',new_callable=io.StringIO):
            return checker.main()

    def test_checker_missing_mismatched_or_nonv2_map_rejected_before_inventory(self):
        base=['--fixture-source','current','--current-emission-schema','corpus-source430-v2',
            '--current-emission-admission','admission','--current-emission-admission-sha256','a'*64,
            '--current-emission-reproduction-admission','repro','--current-emission-reproduction-admission-sha256','b'*64,
            '--current-emission-compiler-import-context',json.dumps(self.context())]
        for suffix in ([],['--current-emission-v2-map','map']):
            with mock.patch.object(checker.current_emission_source430_gate,'load_bindings_v2_map')as load,self.assertRaises(SystemExit):
                self.checker_call(base+suffix)
            load.assert_not_called()
        with self.assertRaises(SystemExit):
            self.checker_call(['--current-emission-v2-map','map','--current-emission-v2-map-sha256','a'*64])

    def test_checker_explicit_route_and_unchanged_default(self):
        args=['--fixture-source','current','--current-emission-schema','corpus-source430-v2',
            '--current-emission-admission','admission','--current-emission-admission-sha256','a'*64,
            '--current-emission-reproduction-admission','repro','--current-emission-reproduction-admission-sha256','b'*64,
            '--current-emission-compiler-import-context',json.dumps(self.context()),
            '--current-emission-v2-map','map','--current-emission-v2-map-sha256','d'*64]
        with mock.patch.object(checker.current_emission_source430_gate,'load_bindings_v2_map',side_effect=ValueError('sentinel'))as load:
            self.assertEqual(self.checker_call(args),1)
        self.assertEqual(load.call_args.kwargs['authority_map_path'],'map')
        self.assertEqual(load.call_args.kwargs['authority_map_sha256'],'d'*64)
        with mock.patch.object(checker.current_emission_source430_gate,'load_bindings_v2_map')as load:
            self.assertEqual(self.checker_call([]),0)
        load.assert_not_called()

    def test_stager_explicit_route_and_existing_final_barrier(self):
        args=type('Args',(),dict(mode='validate-corpus-source430-v2',epoch_admission='admission',epoch_admission_sha256='a'*64,
            epoch_reproduction='repro',epoch_reproduction_sha256='b'*64,current_emission_v2_map='map',current_emission_v2_map_sha256='d'*64))()
        root=mock.Mock();bindings={i:object()for i in range(75)}
        with mock.patch.object(stager,'git',return_value=('c'*40+'\n').encode()),\
             mock.patch.object(gate,'load_bindings_v2_map',return_value=bindings)as load,\
             mock.patch.object(gate,'finish_batch')as finish:
            result=stager.validate_corpus_epoch(root,self.context(),args)
        self.assertEqual(result['corpusBindings'],75)
        self.assertEqual(load.call_args.kwargs['authority_map_path'],'map')
        finish.assert_called_once_with(bindings)

    def test_stager_map_pair_is_required_only_for_explicit_v2_before_root_open(self):
        base=['--source-sha','c'*40,'--compiler-import-context',json.dumps(self.context())]
        for args in ([ 'validate-corpus-source430-v2',*base],
                     ['validate-corpus-source430-v2',*base,'--current-emission-v2-map','map'],
                     ['capture',*base,'--current-emission-v2-map','map','--current-emission-v2-map-sha256','a'*64]):
            with mock.patch.object(sys,'argv',['stage_current_emission_ci.py',*args]),\
                 mock.patch.object(stager.payload,'Root')as root,mock.patch('sys.stderr',new_callable=io.StringIO),\
                 self.assertRaises(SystemExit):stager.main()
            root.assert_not_called()


if __name__=='__main__':unittest.main()
