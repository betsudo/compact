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
import io,json,os,stat,subprocess,zipfile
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
    def qualification_pins(self):
        return {key:dict(path=gate.PREFIX+'evidence/'+key+'.json',bytes=1,sha256='a'*64)for key in gate.ACTIVATION}

    def test_explicit_v2_refuses_missing_external_map_before_history_or_source_reads(self):
        kwargs=dict(reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context={},
            current_sources=None,expected_roles={},archived_capture=None)
        with mock.patch.object(gate.history,'load_bindings')as old:
            with self.assertRaises(TypeError):gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs)
            for pins in (None,{},dict(self.qualification_pins(),extra=None),dict(self.qualification_pins(),rootPolicy=None)):
                with self.subTest(pins=pins),self.assertRaises(ValueError):
                    gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs,qualification_pins=pins)
            old.assert_not_called()
        self.assertEqual(gate.ACTIVATION,dict.fromkeys(['originalSeven','nativeSourceV2','rootPolicy','issuance']))
        self.assertIsNone(gate.ORIGINAL_SEVEN_DATA_VERDICT)
        with self.assertRaisesRegex(ValueError,'UNARMED'):gate.activation_required()

    def test_v2_map_and_admission_are_independent_exact_and_do_not_embed_current_hashes_in_code(self):
        pins=self.qualification_pins();external=gate.v2_qualification_pins(pins)
        self.assertEqual(gate.admission_qualification(copy.deepcopy(external),external),external)
        pins['rootPolicy']['sha256']='f'*64
        with self.assertRaises(ValueError):gate.admission_qualification(pins,external)
        for change in (None,dict(external,issuance=None),dict(external,extra={})):
            with self.subTest(change=change),self.assertRaises(ValueError):gate.admission_qualification(change,external)
        for bad in (dict(path='/absolute',bytes=1,sha256='a'*64),dict(path='relative',bytes=True,sha256='a'*64),
                    dict(path='relative',bytes=4*1024**2+1,sha256='a'*64),dict(path='relative',bytes=1,sha256=None)):
            with self.subTest(bad=bad),self.assertRaises(ValueError):gate.v2_qualification_pins(dict(external,rootPolicy=bad))
        # Runtime policy identity is invocation data. Actual gate/helper Code can remain in the full current roster.
        first=copy.deepcopy(external);second=copy.deepcopy(external);second['rootPolicy']['sha256']='b'*64
        self.assertNotEqual(gate.v2_qualification_pins(first),gate.v2_qualification_pins(second))
        self.assertTrue(all(v is None for v in gate.ACTIVATION.values()))

    def test_explicit_v2_requires_complete_roles_and_separate_whole_source_pins(self):
        kwargs=dict(reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context={},
            current_sources=None,expected_roles={},archived_capture=None,qualification_pins=self.qualification_pins())
        with mock.patch.object(gate,'activation_required'),mock.patch.object(gate,'load_bindings')as old:
            for change in ({},{'expected_roles':{'one':'consumer'}},{'expected_roles':{'one':'consumer','two':'verifier'}}):
                with self.subTest(change=change),self.assertRaises(ValueError):
                    gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**dict(kwargs,**change))
            old.assert_not_called()

    def test_v2_archived_current_context_refuses_before_loading_and_explicit_valid_route_forwards(self):
        pin=dict(path=gate.PREFIX+'evidence/source.json',bytes=1,sha256='a'*64)
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id=gate.v2.ARCHIVED_RUN,
            run_attempt='1',producer_attempt='1',artifact_id='1')
        kwargs=dict(reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64,compiler_import_context=context,
            current_sources=pin,expected_roles={'a.py':'consumer','b.py':'verifier'},archived_capture=dict(pin,path=gate.PREFIX+'evidence/archived239.zip'),qualification_pins=self.qualification_pins())
        with mock.patch.object(gate,'activation_required'),mock.patch.object(gate,'load_bindings',return_value='explicit-adapter')as old:
            with self.assertRaisesRegex(ValueError,'archived'):
                gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs)
            old.assert_not_called();context['run_id']='999'
            self.assertEqual(gate.load_bindings_v2('/unused',gate.ADMISSION,'a'*64,'compiler',**kwargs),'explicit-adapter')
            self.assertEqual(old.call_args.kwargs['_v2_inputs']['expected_roles'],kwargs['expected_roles'])
            self.assertIs(old.call_args.kwargs['compiler_import_context'],context)

    def test_explicit_v2_bulk_over64_streams_without_metadata_and_rechecks_after_interpretation(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();artifact=root/'large'
            with artifact.open('wb')as f:f.truncate(65*1024**2)
            with artifact.open('rb')as f:hs=hashlib.file_digest(f,'sha256').hexdigest()
            pin=dict(path='large',bytes=artifact.stat().st_size,sha256=hs)
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin)
            seen=[]
            with mock.patch.object(gate.safe,'read',side_effect=AssertionError('bulk metadata buffering')):
                gate.bulk_pin(root,pin,limit=gate.v2.V2_BULK_FILE_BYTES,reader=lambda f:seen.append(len(f.read(7))))
            self.assertEqual(seen,[7]);self.assertEqual(gate.v2.V2_BULK_BYTES,163753574)
            def mutate(stream):
                artifact.unlink();artifact.write_bytes(b'else')
            with self.assertRaises(ValueError):gate.bulk_pin(root,pin,limit=gate.v2.V2_BULK_FILE_BYTES,reader=mutate)
            with self.assertRaises(ValueError):gate.bulk_pin(root,dict(pin,bytes=gate.v2.V2_BULK_FILE_BYTES+1),limit=gate.v2.V2_BULK_FILE_BYTES)

    def boundary_fixture(self,root):
        # Synthetic boundary fixtures exercise production validation, never authenticate real evidence.
        roles={'consumer.py':'consumer','verifier.py':'verifier'}
        for path in roles:(root/path).write_bytes(('current '+path).encode())
        def git(*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL).decode().strip()
        git('init','-q');git('-c','user.name=Control','-c','user.email=control@example.invalid','add','.')
        git('-c','user.name=Control','-c','user.email=control@example.invalid','commit','-qm','synthetic Source control')
        head=git('rev-parse','HEAD')
        current=dict(schema='original7-current-source/v1',executionCommit=head,trackedSourceClean=True,
            rows=[dict(path=p,bytes=(root/p).stat().st_size,sha256=hashlib.sha256((root/p).read_bytes()).hexdigest(),mode=0o644,role=r)for p,r in roles.items()])
        sources=[dict(path='compiler/%02d'%i,bytes=1,sha256=hashlib.sha256(b'x').hexdigest())for i in range(69)]
        sources +=[dict(path='consumer.py'if i==0 else 'archive/%03d'%i,bytes=1,sha256=hashlib.sha256(b'x').hexdigest())for i in range(170)]
        for r in sources:r['state']=[0,0,0,0,stat.S_IFREG|0o644,1,1,0,0]
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w')as z:
            manifest=json.dumps(sources).encode()
            for path,body in [('observations/inputs-before.json',manifest),('observations/inputs-after.json',manifest),
                              *[('observations/source-inputs/'+r['path'],b'x')for r in sources]]:
                info=zipfile.ZipInfo(path);info.external_attr=(stat.S_IFREG|0o644)<<16;z.writestr(info,body)
        body=raw.getvalue();archive=root/'archive.zip';archive.write_bytes(body)
        pin=dict(path='archive.zip',bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
        compiler=[{k:r[k]for k in ('path','bytes','sha256')}for r in sources[:69]]
        source69=hashlib.sha256(gate.canonical(compiler)).hexdigest()
        def stream(p,reader):gate.bulk_pin(root,p,limit=gate.v2.V2_BULK_FILE_BYTES,reader=reader)
        return pin,compiler,current,head,roles,source69,stream

    def test_archived239_current_roles_and_physical69_have_separate_boundaries(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();pin,compiler,current,head,roles,source69,stream=self.boundary_fixture(root)
            with mock.patch.multiple(gate.v2,ARCHIVE239_SHA=pin['sha256'],ARCHIVE239_BYTES=pin['bytes'],SOURCE69=source69):
                rows,archived=gate.v2.source_boundary(pin,stream,compiler,current,head,roles)
                self.assertEqual(rows,current['rows']);self.assertEqual(len(archived),239)
                self.assertNotEqual(next(r['sha256']for r in archived if r['path']=='consumer.py'),rows[0]['sha256'])
                gate.v2.authenticate_current(root,current,head)
                for mutate in ('missing-role','wrong-head','unclean','compiler-drift','archive-drift'):
                    c=copy.deepcopy(current);cs=copy.deepcopy(compiler);p=dict(pin)
                    if mutate=='missing-role':c['rows'].pop()
                    elif mutate=='wrong-head':c['executionCommit']='a'*40
                    elif mutate=='unclean':c['trackedSourceClean']=False
                    elif mutate=='compiler-drift':cs[0]['sha256']='b'*64
                    else:p['sha256']='f'*64
                    with self.subTest(mutate=mutate),self.assertRaises(ValueError):gate.v2.source_boundary(p,stream,cs,c,head,roles)
                # A boolean and matching manifest cannot mask a dirty actual host.
                (root/'consumer.py').write_bytes(b'dirty')
                with self.assertRaisesRegex(ValueError,'clean commit'):gate.v2.authenticate_current(root,current,head)
                with self.assertRaises(ValueError):gate.v2.authenticate_current(root,current,head,history_overlay=True)

    def test_old_domain_cannot_select_new_reader(self):
        with self.assertRaises(ValueError):gate.load_bindings('/unused','old-domain/admission.json','a'*64,'compiler',reproduction_path=gate.REPRODUCTION,reproduction_sha256='b'*64)
if __name__=='__main__':unittest.main()
