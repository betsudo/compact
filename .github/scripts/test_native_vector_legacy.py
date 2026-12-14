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

"""UNIT-only driver refusals and process policy; no Cargo or owner execution."""
import ast
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('native_vector_legacy', Path(__file__).with_name('native_vector_legacy.py'))
driver = importlib.util.module_from_spec(spec); spec.loader.exec_module(driver)


class DriverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='scope76-driver-unit-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_native_requires_actual_platform_and_current_run(self):
        env = dict(RUNNER_OS='Linux', RUNNER_ARCH='X64', GITHUB_EVENT_NAME='workflow_dispatch',
                   GITHUB_SHA='1'*40, SOURCE_SHA='1'*40, GITHUB_RUN_ID='1', GITHUB_RUN_ATTEMPT='1', GITHUB_REPOSITORY='unit/repo')
        result = driver.execution_context('native-linux-x64','1'*40,env,'Linux','x86_64',501)
        self.assertTrue(result['native']); self.assertFalse(result['qualified'])
        for change in ({'SOURCE_SHA':'2'*40},{'RUNNER_ARCH':'ARM64'},{'GITHUB_REPOSITORY':'../repo'},{'GITHUB_RUN_ATTEMPT':'0'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                driver.execution_context('native-linux-x64','1'*40,dict(env,**change),'Linux','x86_64',501)
        with self.assertRaises(ValueError):
            driver.execution_context('native-linux-x64','1'*40,env,'Linux','aarch64',501)
        with self.assertRaises(ValueError):
            driver.execution_context('native-linux-x64','1'*40,env,'Linux','x86_64',0)

    def test_build_events_require_actual_pr_merge_parents(self):
        env=dict(RUNNER_OS='Linux',RUNNER_ARCH='X64',GITHUB_EVENT_NAME='pull_request',GITHUB_SHA='2'*40,SOURCE_SHA='2'*40,GITHUB_RUN_ID='1',GITHUB_RUN_ATTEMPT='1',GITHUB_REPOSITORY='unit/repo')
        event=dict(pull_request=dict(head=dict(sha='1'*40),base=dict(sha='3'*40)))
        result=driver.execution_context('native-linux-x64','2'*40,env,'Linux','x86_64',501,event,['3'*40,'1'*40])
        self.assertEqual(result['checkoutRole'],'pull_request_merge');self.assertEqual(result['eventSHA'],'2'*40)
        self.assertEqual(result['serviceHeadSHA'],'1'*40);self.assertEqual(result['prBaseSHA'],'3'*40)
        for parents in (None,[],['1'*40,'3'*40],['3'*40,'4'*40]):
            with self.assertRaises(ValueError):
                driver.execution_context('native-linux-x64','2'*40,env,'Linux','x86_64',501,event,parents)
        with self.assertRaises(ValueError):
            driver.execution_context('native-linux-x64','1'*40,dict(env,SOURCE_SHA='1'*40),'Linux','x86_64',501,event,['3'*40,'1'*40])
        with self.assertRaises(ValueError):
            driver.execution_context('native-linux-x64','2'*40,env,'Linux','x86_64',501,{})
        for event_name in ('schedule','workflow_dispatch'):
            result=driver.execution_context('native-linux-x64','1'*40,dict(env,GITHUB_EVENT_NAME=event_name,GITHUB_SHA='1'*40,SOURCE_SHA='1'*40),'Linux','x86_64',501,{})
            self.assertEqual(result['checkoutRole'],'event_commit')
        for event_name in ('push','pull_request_target','unknown'):
            with self.assertRaises(ValueError):
                driver.execution_context('native-linux-x64','2'*40,dict(env,GITHUB_EVENT_NAME=event_name),'Linux','x86_64',501,event,['3'*40,'1'*40])

    def test_shallow_commit_parent_headers_are_exact(self):
        raw=('tree '+'4'*40+'\nparent '+'3'*40+'\nparent '+'1'*40+'\nauthor UNIT\n\nparent '+'5'*40+'\n').encode()
        self.assertEqual(driver.commit_parents(raw),['3'*40,'1'*40])
        with self.assertRaises(ValueError):driver.commit_parents(raw.replace(b'parent '+b'3'*40,b'parent short',1))

    def test_local_arm_never_promotes_to_native(self):
        result = driver.execution_context('local-linux-arm64','1'*40,{},'Linux','aarch64',501)
        self.assertEqual(result,dict(platform='LOCAL_LINUX_ARM64',native=False,qualified=False))
        with self.assertRaises(ValueError):
            driver.execution_context('local-linux-arm64','1'*40,{},'Linux','x86_64',501)

    def test_whole_pin_tamper_and_alias_refuse(self):
        path = self.root/'input'; path.write_bytes(b'UNIT')
        row = driver.pin(path); self.assertEqual(driver.pinned(row),path)
        path.write_bytes(b'EDIT')
        with self.assertRaises(ValueError): driver.pinned(row)
        path.unlink(); (self.root/'real').write_bytes(b'UNIT'); path.symlink_to(self.root/'real')
        with self.assertRaises(ValueError): driver.pinned(row)

    def test_private_lock_keeps_external_identity_and_checksum(self):
        original=self.root/'root.lock'; private=self.root/'private.lock'
        text='[[package]]\nname="unit"\nversion="1"\nsource="registry+unit"\nchecksum="abc"\n'
        original.write_text(text); private.write_text(text+'[[package]]\nname="private"\nversion="1"\n')
        driver.validate_lock(original,private)
        private.write_text(text.replace('"abc"','"changed"'))
        with self.assertRaises(ValueError): driver.validate_lock(original,private)

    def test_artifact_exact_name_target_elf_and_uniqueness(self):
        target=self.root/'target'; target.mkdir(); binary=target/'bridge'
        binary.write_bytes(b'\x7fELF\x02\x01'+b'\0'*12+(183).to_bytes(2,'little'))
        event=dict(reason='compiler-artifact',target=dict(name='bridge'),package_id='UNIT',executable=str(binary))
        log=self.root/'cargo.json'; log.write_text(json.dumps(event)+'\n')
        self.assertEqual(driver.select_artifact(log,'bridge',target,183)['elfMachine'],183)
        with self.assertRaises(ValueError): driver.select_artifact(log,'bridge',target,62)
        log.write_text((json.dumps(event)+'\n')*2)
        with self.assertRaises(ValueError): driver.select_artifact(log,'bridge',target,183)

    def test_original_owner_complete_domain_and_head(self):
        receipt=dict(status='legacy_ast_passed',head='1'*40,tree='2'*40,sources=list(range(25)),rust_tests=32,pure_routes=1,stateful_routes=124)
        driver.validate_owner(receipt,'product','1'*40,'2'*40)
        for change in ({'sources':list(range(24))},{'rust_tests':31},{'stateful_routes':123},{'head':'3'*40}):
            with self.assertRaises(ValueError): driver.validate_owner(dict(receipt,**change),'product','1'*40,'2'*40)
        with self.assertRaises(ValueError): driver.validate_owner(receipt,'literal','1'*40,'2'*40)

    def controller(self):
        for name in ('output','target','home'):(self.root/name).mkdir()
        phases=driver.Phases(self.root,self.root/'output',self.root/'target',self.root/'home',{},lambda:None,seconds=10)
        return phases

    def test_phase_failure_retains_raw_and_stops_before_next(self):
        phases=self.controller()
        with patch.object(phases,'limits',return_value=None):
            with self.assertRaisesRegex(ValueError,'bounded phase failed'):
                phases.run('first',[sys.executable,'-c','import sys;print("UNIT raw");sys.exit(7)'],3)
        self.assertIn(b'UNIT raw',(phases.output/'first.stdout').read_bytes())
        self.assertEqual(phases.steps[0]['exit'],7)
        self.assertFalse((phases.output/'next.stdout').exists())

    def test_phase_deadline_drains_and_retains_failure(self):
        phases=self.controller()
        with patch.object(phases,'limits',return_value=None):
            with self.assertRaises(ValueError):
                phases.run('timeout',[sys.executable,'-c','import time;time.sleep(30)'],.1)
        self.assertIsNotNone(phases.steps[0]['reason'])
        self.assertIsNotNone(phases.steps[0]['exit'])
        self.assertTrue((phases.output/'commands.json').is_file())

    def test_actual_main_final_tail_refuses_late_serialization_or_stdout(self):
        # Execute the real main tail, without any build/owner preparation.
        module=ast.parse(Path(driver.__file__).read_bytes())
        main=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        function=ast.parse('def final_tail(result,phases):\n    pass\n').body[0]
        function.body=copy.deepcopy(main.body[-2:])
        for delay_at in ('serialization','stdout','none'):
            with self.subTest(delay_at=delay_at),tempfile.TemporaryDirectory(prefix='scope76-final-unit-') as name:
                root=Path(name)
                for child in ('output','target','cargo-home'):(root/child).mkdir()
                phases=driver.Phases(root,root/'output',root/'target',root/'cargo-home',{},lambda:None)
                clock=[.99]; phases.deadline=1.0; emitted=[]
                original_json=driver.json.dumps
                def serialize(*args,**kwargs):
                    body=original_json(*args,**kwargs)
                    if delay_at=='serialization':clock[0]+=.02
                    return body
                def emit(body,*,flush):
                    self.assertTrue(flush);emitted.append(body)
                    if delay_at=='stdout':clock[0]+=.02
                namespace=dict(json=driver.json,print=emit)
                exec(compile(ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[])),str(driver.__file__),'exec'),namespace)
                result=dict(status='BOTH_ORIGINAL_SCOPE76_OWNERS_PASSED_NOT_ADMITTED',error=None)
                phases.save('result.json',result)
                with patch.object(driver.time,'monotonic',side_effect=lambda:clock[0]),patch.object(driver.json,'dumps',side_effect=serialize),patch.object(driver.shutil,'disk_usage',return_value=type('Space',(),dict(free=2**40))()):
                    exit_code=namespace['final_tail'](result,phases)
                if delay_at=='none':self.assertEqual(exit_code,0)
                else:
                    self.assertEqual(exit_code,1)
                    self.assertEqual(json.loads((phases.output/'result.json').read_bytes())['status'],'FAILED_RETAINED')
                self.assertEqual(len(emitted),0 if delay_at=='serialization' else 1)

    def test_late_cap_classification_refuses(self):
        phases=self.controller(); (phases.target/'unit').write_bytes(b'12')
        with patch.object(driver,'TARGET_CAP',1),self.assertRaisesRegex(ValueError,'cap'):
            phases.limits()


if __name__ == '__main__':
    unittest.main()
