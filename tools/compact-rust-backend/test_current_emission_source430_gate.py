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

"""Synthetic refusal controls; no qualification or generated workload."""
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import current_emission_source430_gate as gate

class Source430Controls(unittest.TestCase):
    def raw(self):
        old={p:dict(path=gate.history.RAW_ROOT+'/'+p,bytes=v['oldBytes'],sha256=v['oldSHA256'])for p,v in gate.OVERRIDES.items()}
        for n in range(10086-len(old)):
            p='outputs/fixture-control/checked-programs/program-%05d.json'%n
            old[p]=dict(path=gate.history.RAW_ROOT+'/'+p,bytes=1,sha256='a'*64)
        patches={p:dict(path=gate.PREFIX+'raw/'+p,bytes=v['bytes'],sha256=v['sha256'])for p,v in gate.OVERRIDES.items()}
        return old,patches,{p:patches.get(p,v)['sha256']for p,v in old.items()}
    def test_four_case42_only_and_base_unchanged(self):
        old,patches,fresh=self.raw();before=copy.deepcopy(old);merged=gate.merge_raw(old,patches,fresh)
        self.assertEqual(old,before);self.assertEqual(sum(merged[p]!=old[p]for p in old),4)
        self.assertTrue(all('/fixture-42/'in p for p in patches))
    def test_operand_and_program_drift_refuse(self):
        old,patches,fresh=self.raw();path=next(p for p in old if p not in patches);fresh[path]='b'*64
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        old,patches,fresh=self.raw();path=next(iter(patches));fresh[path]='b'*64
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
    def test_missing_extra_namespace_and_physical_alias_refuse(self):
        old,patches,fresh=self.raw();fresh.pop(next(iter(fresh)))
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        old,patches,fresh=self.raw();patches['outputs/fixture-40/extra']=next(iter(patches.values()))
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
        old,patches,fresh=self.raw();p=next(iter(patches));patches[p]['path']=old[p]['path']
        with self.assertRaises(ValueError):gate.merge_raw(old,patches,fresh)
    def test_null_qualification_refuses_before_historical_loading(self):
        with mock.patch.object(gate.history,'load_bindings')as old:
            with self.assertRaisesRegex(ValueError,'UNARMED'):
                gate.load_bindings('/unused',gate.ADMISSION,'a'*64,'compiler',reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context={})
            old.assert_not_called()
    def test_wrong_source_and_native_relabel_refuse(self):
        value=dict(schema='compact-source430-local-paired-capture-index/v1',sourceHead=gate.SOURCE_HEAD,source69=gate.SOURCE69,source69Issued=False,nativeCapture=False,qualified=False,commands=150,SDKCommands=75,rawCommands=75,ordinals=list(range(75)),fullIRPairsEqual=75,fullOriginsPairsEqual=75)
        gate.capture_index(value);value['source69']='f'*64
        with self.assertRaises(ValueError):gate.capture_index(value)
        value['source69']=gate.SOURCE69;value['nativeCapture']=True
        with self.assertRaises(ValueError):gate.capture_index(value)
    def test_bulk_artifact_streams_and_refuses_body_or_alias_drift(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();artifact=root/'artifact';body=b'x'*(2*1024**2+3);artifact.write_bytes(body)
            pin=dict(path='artifact',bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
            with mock.patch.object(gate.safe,'read',side_effect=AssertionError('bulk must not buffer through metadata reader')):
                gate.bulk_pin(root,pin)
            artifact.write_bytes(b'y'+body[1:])
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin)
            artifact.unlink();(root/'target').write_bytes(body);artifact.symlink_to(root/'target')
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin)
    def test_old_domain_cannot_select_new_reader(self):
        with self.assertRaises(ValueError):gate.load_bindings('/unused','old-domain/admission.json','a'*64,'compiler',reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64)
if __name__=='__main__':unittest.main()
