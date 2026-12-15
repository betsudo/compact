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

"""Authored synthetic controls only; no native/Nix/formatter products invoked."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import current_emission_corpus_epoch_gate as gate


class CorpusEpochTests(unittest.TestCase):
    def raw(self):
        old={p:dict(path=gate.history.RAW_ROOT+'/'+p,bytes=v['oldBytes'],sha256=v['oldSHA256'])
             for p,v in gate.OVERRIDES.items()}
        for n in range(10086-len(old)):
            p='outputs/synthetic-%05d'%n;old[p]=dict(path=gate.history.RAW_ROOT+'/'+p,bytes=1,sha256='a'*64)
        patches={p:dict(path=gate.PREFIX+'raw/'+p,bytes=v['bytes'],sha256=v['sha256']) for p,v in gate.OVERRIDES.items()}
        fresh={p:patches.get(p,v)['sha256'] for p,v in old.items()}
        return old,patches,fresh

    def test_exact_seven_compose_without_mutating_old_channel(self):
        old,patches,fresh=self.raw();before=copy.deepcopy(old)
        result=gate.merge_raw(old,patches,fresh)
        self.assertEqual(len(result),10086);self.assertEqual(old,before)
        self.assertEqual(sum(result[p]!=v for p,v in old.items()),7)

    def test_eighth_or_missing_override_refuses(self):
        old,patches,fresh=self.raw();patches['outputs/extra']=next(iter(patches.values()))
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        patches.pop('outputs/extra');patches.pop(next(iter(patches)))
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)

    def test_unchanged_program_or_label_bytes_cannot_be_rebaselined(self):
        old,patches,fresh=self.raw();p=next(p for p in old if p not in patches);fresh[p]='b'*64
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)

    def test_wrong_old_predecessor_and_logical_namespace_refuse(self):
        old,patches,fresh=self.raw();p=next(iter(patches));old[p]['sha256']='b'*64
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        old,patches,fresh=self.raw();fresh.pop(next(iter(fresh)))
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)

    def test_raw_override_alias_or_unrelated_physical_path_refuses(self):
        old,patches,fresh=self.raw();p=next(iter(patches));patches[p]['path']=gate.history.RAW_ROOT+'/'+p
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)

    def native(self):
        raw={};rust={};ir={}
        for family,n in [('owned_calls',40),('owned_values',42)]:
            raw['outputs/fixture-%02d/contract/lib.rs'%n]={'sha256':'a'*64}
            raw['outputs/fixture-%02d/contract/compact-rust-ir.json'%n]={'sha256':'b'*64}
            rust[family]='a'*64;ir[family]='b'*64
        return dict(schema='compact-current75-native7-derived-audit/v1',rawReceipt={},independentReview={},
            tests=copy.deepcopy(gate.TEST_NAMES),sourceInputs=[{}],normalArtifacts=[{}],
            sourceAndDependencyFootprintsVerified=True,rust=rust,ir=ir,
            compiledRust={f:{'kind':'RAW_EXACT','sha256':'a'*64} for f in rust},
            scope='DARWIN_NATIVE_SEVEN_ORIGINAL_ASSERTIONS_ONLY'),raw

    def test_exact_seven_native_tests_and_new_inputs_are_required(self):
        value,raw=self.native();gate.runtime_audit(value,raw)
        value['tests']['owned_values'].pop()
        with self.assertRaises(ValueError):gate.runtime_audit(value,raw)

    def test_old_native_rust_or_missing_normal_footprint_refuses(self):
        value,raw=self.native();value['rust']['owned_values']='c'*64
        with self.assertRaises(ValueError):gate.runtime_audit(value,raw)
        value,raw=self.native();value['normalArtifacts']=[]
        with self.assertRaises(ValueError):gate.runtime_audit(value,raw)

    def snapshot(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);root=Path(temp.name).resolve()
        path=root/gate.PREFIX/'meta.json';path.parent.mkdir(parents=True);path.write_bytes(b'{}')
        pin=dict(path=path.relative_to(root).as_posix(),bytes=2,sha256=hashlib.sha256(b'{}').hexdigest())
        states={pin['path']:gate.history.file_state(root,pin)}
        old={n:object() for n in range(75)}
        snap=gate.Snapshot(gate.canonical([pin]),gate.canonical(states),gate.canonical([pin['path']]),old)
        bindings={n:gate.Binding(root,object(),'unused',(),snap,b'[]') for n in range(75)}
        return root,path,bindings

    def test_final_barrier_delegates_complete_history_and_rehashes_new_bytes(self):
        root,path,bindings=self.snapshot()
        with mock.patch.object(gate.history,'finish_batch') as old:
            result=gate.finish_batch(bindings);old.assert_called_once_with(next(iter(bindings.values())).snapshot.old)
        self.assertEqual(result['newPinsRehashed'],1)

    def test_final_barrier_rejects_replaced_identical_entry(self):
        root,path,bindings=self.snapshot();body=path.read_bytes();path.rename(root/'saved-old-entry');path.write_bytes(body)
        with mock.patch.object(gate.history,'finish_batch'):
            with self.assertRaisesRegex(ValueError,'identity changed'):gate.finish_batch(bindings)

    def test_final_barrier_rejects_extra_new_namespace(self):
        root,path,bindings=self.snapshot();(path.parent/'extra').write_text('x')
        with mock.patch.object(gate.history,'finish_batch'):
            with self.assertRaises(ValueError):gate.finish_batch(bindings)

    def test_null_external_digest_refuses_before_historical_load(self):
        with mock.patch.object(gate.history,'load_bindings') as old:
            with self.assertRaises(ValueError):gate.load_bindings(Path('/unused'),gate.ADMISSION,None,'compiler',
                reproduction_path=gate.REPRODUCTION,reproduction_sha256=None,compiler_import_context=None)
            old.assert_not_called()


if __name__=='__main__':unittest.main()
