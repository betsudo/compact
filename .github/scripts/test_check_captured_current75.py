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

"""Cheap captured-format input/oracle/refusal controls; never runs a formatter."""
import copy
import io
import json
import os
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import check_captured_current75 as gate
sys.path.insert(0,str(gate.ROOT/'tools/compact-rust-backend'))
import source430_v2_evidence as roles


class CapturedCurrent75Controls(unittest.TestCase):
    def test_protected_reference_bijection_has_only_approved42_rust_override_and_complete67_programs(self):
        rows=gate.references();policy=gate.owner.policy_rows(json.loads((gate.ROOT/gate.owner.POLICY).read_bytes()))
        self.assertEqual(len(rows),75);self.assertEqual(sum(len(r['programs'])for r in rows),67)
        self.assertEqual([r['original']for r in rows],[r['original']for r in policy])
        self.assertEqual([r['currentSHA256']for r in rows],[r['currentSHA256']for r in policy])
        self.assertEqual(gate.sha(rows[42]['rust']),gate.RUST42)
        self.assertEqual(rows[40]['rustPin']['path'],'tools/compact-rust-backend/tests/current-emission/examples/rust_backend/effect_plan_owned_calls/lib.rs')
        self.assertTrue(all(sorted(r['programs'])==p['programNames']for r,p in zip(rows,policy)))
        # The production reader remains intentionally unarmed; no readiness fallback.
        import sys
        sys.path.insert(0,str(gate.ROOT/'tools/compact-rust-backend'))
        try:
            import current_emission_source430_gate as source430
            self.assertTrue(all(value is None for value in source430.ACTIVATION.values()))
            with self.assertRaises(ValueError):source430.activation_required()
        finally:sys.path.pop(0)

    def test_v1_default_and_missing_v2_independent_source_authority(self):
        self.assertIsNone(gate.current_source_boundary(SimpleNamespace(),lambda *_:self.fail('v1 must not read v2')))
        for kwargs in (dict(current_source_manifest=Path('/unused')),
                       dict(current_source_manifest_sha256='a'*64),dict(current_source_head='a'*40)):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                gate.current_source_boundary(SimpleNamespace(**kwargs),lambda *_:self.fail('missing independent authority must refuse before reads'))

    def test_explicit_v2_checker_authenticates_separate_archive_current_manifest_and_physical69(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve();compiler=[];source=[]
            hs=gate.sha(b'x')
            for i in range(239):
                path='compiler/%02d'%i if i<69 else 'old/%03d'%i
                source.append(dict(path=path,bytes=1,sha256=hs,state=[0,0,0,0,stat.S_IFREG|0o644,1,1,0,0]))
                if i<69:
                    p=root/path;p.parent.mkdir(exist_ok=True);p.write_bytes(b'x');compiler.append(dict(path=path,bytes=1,sha256=hs,mode=0o644))
            expected={'consumer.py':'consumer','verifier.py':'verifier'}
            for path in expected:(root/path).write_bytes(b'current')
            def git(*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL).decode().strip()
            git('init','-q');git('add','.')
            git('-c','user.name=Control','-c','user.email=control@example.invalid','-c','commit.gpgsign=false','commit','-qm','synthetic checker control')
            head=git('rev-parse','HEAD');source69=gate.sha(json.dumps([{k:r[k]for k in ('path','bytes','sha256')}for r in compiler],sort_keys=True,separators=(',',':')).encode())
            current=dict(schema='original7-current-source/v1',executionCommit=head,trackedSourceClean=True,
                rows=[dict(path=p,bytes=7,sha256=gate.sha(b'current'),mode=0o644,role=r)for p,r in expected.items()])
            archive=root/'archive.zip'
            with zipfile.ZipFile(archive,'w')as z:
                for name,body in [('observations/inputs-before.json',json.dumps(source).encode()),('observations/inputs-after.json',json.dumps(source).encode()),
                    *[('observations/source-inputs/'+r['path'],b'x')for r in source]]:
                    info=zipfile.ZipInfo(name);info.external_attr=(stat.S_IFREG|0o644)<<16;z.writestr(info,body)
            args=SimpleNamespace(receipt_zip=archive,current_source_head=head)
            for name,obj in [('current_source_manifest',current),('current_source_roles',expected),('compiler_source69',dict(schema='original7-compiler-source69/v1',source69=source69,rows=compiler))]:
                p=root/(name+'.json');p.write_bytes(json.dumps(obj).encode());setattr(args,name,p);setattr(args,name+'_sha256',gate.sha(p.read_bytes()))
            def watch(path,expected=None):
                pin=gate.file_pin(path)
                if expected is not None:self.assertEqual(pin['sha256'],expected)
                return pin
            with patch.object(gate,'ROOT',root),patch.object(gate,'ZIP_SHA',gate.sha(archive.read_bytes())),patch.multiple(roles,ARCHIVE239_SHA=gate.sha(archive.read_bytes()),ARCHIVE239_BYTES=archive.stat().st_size,SOURCE69=source69):
                result=gate.current_source_boundary(args,watch);self.assertEqual(len(result['archived']),239);self.assertEqual(result['executionCommit'],head)
                self.assertFalse(result['qualified']);(root/'consumer.py').write_bytes(b'changed')
                with self.assertRaises(ValueError):gate.current_source_boundary(args,watch)

    def test_whole_rust_and_complete_program_body_laws_refuse_change_missing_extra(self):
        expected=dict(rust=b'pub fn original() {}\n',programs={'program-0.json':b'{"whole":"unchanged"}\n'})
        self.assertTrue(all(gate.comparison(expected['rust'],expected['programs'],expected)[k]for k in ['rustEqual','programsEqual']))
        self.assertFalse(gate.comparison(b'pub fn changed() {}\n',expected['programs'],expected)['rustEqual'])
        for programs,key in [({},'missingPrograms'),({'program-0.json':b'{}'},'changedPrograms'),(dict(expected['programs'],**{'program-1.json':b'{}'}),'extraPrograms')]:
            with self.subTest(key=key):
                actual=gate.comparison(expected['rust'],programs,expected)
                self.assertFalse(actual['programsEqual']);self.assertTrue(actual[key])
        self.assertEqual(expected,dict(rust=b'pub fn original() {}\n',programs={'program-0.json':b'{"whole":"unchanged"}\n'}))

    def test_archive_namespace_duplicate_traversal_and_alias_refusals(self):
        def make(names):
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,'w')as z:
                for name,mode in names:
                    info=zipfile.ZipInfo(name);info.external_attr=mode<<16;z.writestr(info,b'whole')
            stream.seek(0);return zipfile.ZipFile(stream)
        with make([('observations/sdk/fixture-00/contract/lib.rs',stat.S_IFREG|0o644)])as z:
            self.assertEqual(len(gate.archive_index(z)),1)
        for names in [[('../outside',stat.S_IFREG|0o644)],[('/absolute',stat.S_IFREG|0o644)],[('a\\b',stat.S_IFREG|0o644)],[('alias',stat.S_IFLNK|0o777)],[('duplicate',stat.S_IFREG|0o644),('duplicate',stat.S_IFREG|0o644)]]:
            with self.subTest(names=names),make(names)as z,self.assertRaises(ValueError):gate.archive_index(z)

    def test_native_claim_requires_real_platform_and_captured_formatter_not_emulation(self):
        with patch.object(gate.sys,'platform','darwin'),patch.object(gate.platform,'machine',return_value='arm64'):
            self.assertEqual(gate.formatter_scope(False,'local','native')['scope'],'LOCAL_FORMATTER_COMPARISON_ONLY')
            with self.assertRaises(ValueError):gate.formatter_scope(True,'native','native')
        with patch.object(gate.sys,'platform','linux'),patch.object(gate.platform,'machine',return_value='aarch64'):
            with self.assertRaises(ValueError):gate.formatter_scope(True,'native','native')
        with patch.object(gate.sys,'platform','linux'),patch.object(gate.platform,'machine',return_value='x86_64'):
            with self.assertRaises(ValueError):gate.formatter_scope(True,'other','native')
            checked=gate.formatter_scope(True,'native','native');self.assertFalse(checked['GHAIssuer']);self.assertFalse(checked['nativeQualification']);self.assertTrue(checked['physicalNativeExecutionUnverified']);self.assertTrue(checked['externalCurrentNativeAttestationRequired'])

    def test_explicit_standing_case69_budget_and_original_edition_config(self):
        self.assertEqual([gate.case_seconds(i)for i in range(75)],[30]*69+[180]+[30]*5)
        for invalid in [-1,75,True]:
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):gate.case_seconds(invalid)
        self.assertEqual(gate.CONFIG,b'edition = "2024"\n');self.assertEqual(gate.sha(gate.CONFIG),gate.CONFIG_SHA)
        self.assertEqual(gate.SECONDS,600)
        actual=b'rustfmt 1.10.0-stable (b940084d7e 2026-09-28)\n'
        self.assertEqual(gate.FORMATTER_VERSION,actual);gate.check_formatter_version(actual)
        for changed in [actual.replace(b'-stable',b''),actual.replace(b'1.10.0',b'1.9.0'),actual.replace(b'-stable',b'-nightly'),actual.rstrip(b'\n'),actual+b' extra']:
            with self.subTest(version=changed),self.assertRaises(ValueError):gate.check_formatter_version(changed)

    def test_ordinary_input_alias_refused_and_read_pin_does_not_change_body(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve(strict=True);p=root/'input.rs';p.write_bytes(b'protected original')
            before=p.read_bytes();self.assertEqual(gate.file_pin(p)['sha256'],gate.sha(before));self.assertEqual(p.read_bytes(),before)
            alias=root/'alias';alias.symlink_to(p)
            with self.assertRaises(ValueError):gate.file_pin(alias)
            self.assertEqual(gate.check_shared_helper(p,gate.sha(before)),p)
            with self.assertRaises(ValueError):gate.check_shared_helper(p,'0'*64)
            with self.assertRaises(ValueError):gate.check_shared_helper(alias,gate.sha(before))

    def test_final_postserialization_deadline_and_guard_failure_remain_failed_with_raw_custody(self):
        with tempfile.TemporaryDirectory()as d:
            out=Path(d).resolve(strict=True);raw=out/'partial.stdout';raw.write_bytes(b'retained original')
            base=dict(status='CAPTURED_CURRENT75_FORMAT_ORACLES_MATCH_NOT_ADMITTED',error=None)
            calls=[]
            def late():
                calls.append(1)
                if len(calls)==3:raise ValueError('final600 deadline')
            result=copy.deepcopy(base);self.assertEqual(gate.final_result(out,result,late,lambda:None),'FAILED')
            self.assertIn('final600 deadline',json.loads((out/'result.json').read_bytes())['error']);self.assertEqual(raw.read_bytes(),b'retained original')
            def guard():raise ValueError('input final body drift')
            self.assertEqual(gate.final_result(out,copy.deepcopy(base),lambda:None,guard),'FAILED')
            self.assertEqual(raw.read_bytes(),b'retained original')

    def test_authorized30_floor_exact_boundaries_and_no_request_floor_override(self):
        self.assertEqual(gate.FREE_FLOOR,30*1024**3)
        self.assertEqual(gate.STARTUP_RESERVE,gate.FREE_FLOOR+512*1024**2)
        for startup,bound in [(False,gate.FREE_FLOOR),(True,gate.STARTUP_RESERVE)]:
            with self.subTest(startup=startup):
                with self.assertRaises(ValueError):gate.require_free(bound-1,startup=startup)
                gate.require_free(bound,startup=startup)
                gate.require_free(50*1024**3-1,startup=startup)
        for bad in [True,30.0,'30']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):gate.require_free(bad)

    def test_formatter_io_real_owned_child_and_timeout_close_without_faking_disk_free(self):
        with tempfile.TemporaryDirectory()as d:
            out=Path(d).resolve(strict=True);steps=[];deadline=time.monotonic()+15
            # Real measured free space; no disk_usage monkeypatch or captured-helper edits.
            measured=shutil.disk_usage(out).free;gate.require_free(measured)
            save,limits,run=gate.formatter_io(out,dict(os.environ),deadline,steps)
            run('real-child',[sys.executable,'-c',"import sys;sys.stdout.write('owned child done\\n')"],3,deadline)
            self.assertEqual((out/'real-child.stdout').read_bytes(),b'owned child done\n')
            self.assertEqual(steps[0]['exit'],0);self.assertIsNone(steps[0]['reason']);self.assertEqual(steps[0]['cwd'],str(gate.ROOT))
            with self.assertRaises(ValueError):
                run('real-timeout',[sys.executable,'-c','import time;time.sleep(10)'],0.2,deadline)
            self.assertEqual(len(steps),2);self.assertIsNotNone(steps[1]['reason']);self.assertIsNotNone(steps[1]['exit'])
            self.assertNotEqual(steps[1]['exit'],0);self.assertLess(steps[1]['seconds'],10)
            self.assertEqual(json.loads((out/'commands.json').read_bytes()),steps)
            self.assertEqual((out/'real-child.stdout').read_bytes(),b'owned child done\n')



if __name__=='__main__':unittest.main()
