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
import hashlib
from contextlib import contextmanager
import copy
import ctypes
import os
import signal
import subprocess
import time
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('native_vector_legacy', Path(__file__).with_name('native_vector_legacy.py'))
driver = importlib.util.module_from_spec(spec); spec.loader.exec_module(driver)


def exact_test_predecessor(body, projection):
    """Test-only whole-current/unique-hunk/whole-predecessor inverse."""
    driver.need(len(body)==projection['currentBytes']
        and hashlib.sha256(body).hexdigest()==projection['currentSHA256'], 'exact test predecessor current source required')
    value=body.decode()
    for edit in projection['predecessorReconstruction']:
        driver.need(edit['current'] and value.count(edit['current'])==1, 'unique exact test predecessor edit required')
        value=value.replace(edit['current'],edit['previous'],1)
    previous=value.encode()
    driver.need(len(previous)==projection['previousBytes']
        and hashlib.sha256(previous).hexdigest()==projection['previousSHA256'], 'complete test predecessor differs')
    return previous


def pre_pr839_body(live, name, *, body=None):
    """Recover an exact sealed cohort body from this branch's live source."""
    fixture=Path(__file__).with_name('test-fixtures')/'native-vector-legacy/pre-pr839-compiler-source-inverse-v1.json'
    raw=fixture.read_bytes()
    driver.need(hashlib.sha256(raw).hexdigest()=='b4037214805d86660390deec78b3e7242e95ae649d7adcb39f0dc7c5ef3c4cb2',
                'immutable pre-PR839 test inverse required')
    value=json.loads(raw)
    driver.need(value['schema']=='test-only-pre-pr839-compiler-source-inverse/v1'
                and value['baseCommit']=='ecf003dfd61493fc5f13950a0b5c96f2dab6569d',
                'exact pre-PR839 test base required')
    projection=value['sources'][name]
    body=(live/name).read_bytes() if body is None else body
    return exact_test_predecessor(body,projection)


def historical_rust_ir_body(live, *, body=None, checkpoint=None):
    fixture=Path(__file__).with_name('test-fixtures')/'native-vector-legacy/rust-ir-predecessor-v1.json'
    checkpoint=fixture.read_bytes() if checkpoint is None else checkpoint
    driver.need(hashlib.sha256(checkpoint).hexdigest()=='01f0518911671877ea658c6c1374df726a7f4fc4362fb1a3b03a99c3440c78c1',
                'immutable test predecessor checkpoint required')
    projection=json.loads(checkpoint)
    driver.need(projection['schema']=='test-only-rust-ir-source-predecessor/v1'
        and projection['path']=='compiler/rust-ir-passes.ss', 'exact test predecessor owner required')
    body=pre_pr839_body(live,projection['path'],body=body)
    return exact_test_predecessor(body,projection)



@contextmanager
def historical_source_root(*, current=False):
    """Retained physical69 with exact test inverses; no Git/network/epoch patch."""
    live=Path(__file__).absolute().parents[2]
    if current:
        rows=copy.deepcopy(json.loads((live/'.github/scheme-ci/current.json').read_bytes())['source69'])
        inverse=json.loads((Path(__file__).with_name('test-fixtures')/
            'native-vector-legacy/pre-pr839-compiler-source-inverse-v1.json').read_bytes())['sources']
        for row in rows:
            if row['path'] in inverse:
                row['bytes']=inverse[row['path']]['previousBytes']
                row['sha256']=inverse[row['path']]['previousSHA256']
        expected=driver.CURRENT_SOURCE69
    else:
        raw=(live/'tools/compact-rust-backend/tests/d2-historical-source69.json').read_bytes()
        assert hashlib.sha256(raw).hexdigest()=='20be92f37ec8d300ac1e0685e85b73093f1df2c1389d430c1f894a22bec3f563'
        value=json.loads(raw);rows=value['source69']
        assert value['schema']=='retained-d2-source69-test-fixture/v1' and len(rows)==69
        assert value['nativeSource69SHA256']==driver.SOURCE69
        expected=driver.SOURCE69
    assert len(rows)==69
    assert driver.canonical(sorted(({k:row[k] for k in ('path','bytes','sha256')}for row in rows),
        key=lambda row:row['path']))==expected
    with tempfile.TemporaryDirectory(prefix='scope76-original-d2-source69-')as directory:
        root=Path(directory).resolve()
        for row in rows:
            relative=Path(row['path'])
            assert not relative.is_absolute() and '..'not in relative.parts
            source=(live/'tools/compact-rust-backend/tests/d2-historical-flake.nix')if not current and row['path']=='flake.nix'else live/relative
            assert source.is_file() and not source.is_symlink() and source.stat().st_mode&0o777==row['mode']
            if row['path']=='compiler/rust-ir-passes.ss' and not current:
                body=historical_rust_ir_body(live)
            elif (current and row['path'] in inverse) or (not current and row['path'] in (
                    'compiler/circuit-passes.ss','compiler/contract-entry-point.ss')):
                body=pre_pr839_body(live,row['path'])
            else:
                body=source.read_bytes()
            assert len(body)==row['bytes']and hashlib.sha256(body).hexdigest()==row['sha256'],row['path']
            target=root/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(body);target.chmod(row['mode'])
        recipe=root/'.github/scheme-ci/current.json';recipe.parent.mkdir(parents=True,exist_ok=True)
        recipe.write_text(json.dumps(dict(source69=rows))+'\n')
        yield root


class DriverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='scope76-driver-unit-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def child_helper_fixture(self):
        import current_emission_payload as payload
        from types import SimpleNamespace
        rows={}
        for index,name in enumerate(driver.PR831_CHILD_HELPERS):
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
            body=('UNIT child helper '+str(index)).encode();path.write_bytes(body);path.chmod(0o644)
            rows[name]=dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),mode=0o644)
        root=payload.Root(self.root);self.addCleanup(root.close)
        return SimpleNamespace(root=root),rows

    def test_current_child_helpers_bind_before_launch_and_keep_default_d2(self):
        stage,rows=self.child_helper_fixture()
        with patch.object(driver,'PR831_CHILD_HELPERS',rows):
            held=driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE)
            try:
                self.assertEqual(len(held.held),2);held.check()
                descriptors=[row[1]for row in held.held]
            finally:held.close()
            for fd in descriptors:
                with self.assertRaises(OSError):os.fstat(fd)
            path=self.root/next(iter(rows));path.write_text('changed before launch')
            with self.assertRaisesRegex(ValueError,'reviewed current child helper differs'):
                driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE)
            # Default historical mode must not inspect or select current helpers.
            with patch.object(stage.root,'parent',side_effect=AssertionError('D2 must not read current helpers')):
                default=driver.CurrentChildHelpers(stage);default.check();default.close()
            with self.assertRaises(ValueError):driver.CurrentChildHelpers(stage,fixed_profile='unknown')
            with patch.object(driver,'PR831_CHILD_HELPERS',dict(rows,unexpected={})):
                with self.assertRaisesRegex(ValueError,'exact two'):
                    driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE)

    def test_current_child_helpers_refuse_mode_alias_and_partial_open(self):
        stage,rows=self.child_helper_fixture();names=list(rows)
        path=self.root/names[-1]
        with patch.object(driver,'PR831_CHILD_HELPERS',rows):
            path.chmod(0o755)
            with self.assertRaisesRegex(ValueError,'reviewed current child helper differs'):
                driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE)
            path.chmod(0o644);other=path.with_suffix('.retained');path.rename(other);path.symlink_to(other)
            with self.assertRaises(OSError):driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE)

    def test_current_child_helpers_final_guard_refuses_body_and_inode_mutation(self):
        for mutation in ('body','inode','ancestor'):
            with self.subTest(mutation=mutation):
                stage,rows=self.child_helper_fixture()
                with patch.object(driver,'PR831_CHILD_HELPERS',rows):
                    held=driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE)
                    try:
                        path=self.root/next(iter(rows))
                        if mutation=='body':path.write_bytes(b'X'*path.stat().st_size)
                        elif mutation=='inode':
                            body=path.read_bytes();path.unlink();path.write_bytes(body);path.chmod(0o644)
                        else:
                            parent=path.parent;retained=parent.with_name(parent.name+'-retained');parent.rename(retained);parent.symlink_to(retained,target_is_directory=True)
                        with self.assertRaises((ValueError,OSError)):held.check()
                        phases=driver.Phases(self.root,self.root/'UNUSED-evidence',self.root/'UNUSED-target',self.root/'UNUSED-home',{},held.check)
                        with patch.object(driver.subprocess,'Popen',side_effect=AssertionError('must refuse before launch'))as launch:
                            with self.assertRaises((ValueError,OSError)):phases.run('product-owner',['UNEXECUTED'],1)
                            launch.assert_not_called()
                    finally:held.close()
                    if mutation=='ancestor':parent.unlink();retained.rename(parent)

    def test_actual_current_child_binding_precedes_phase_launch_and_reaches_final_guard(self):
        function=next(n for n in ast.parse(Path(driver.__file__).read_bytes()).body if isinstance(n,ast.FunctionDef)and n.name=='main')
        calls=[n for n in ast.walk(function)if isinstance(n,ast.Call)]
        binding=next(n for n in calls if isinstance(n.func,ast.Name)and n.func.id=='CurrentChildHelpers')
        runs=[n for n in calls if isinstance(n.func,ast.Attribute)and isinstance(n.func.value,ast.Name)and n.func.value.id=='phases'and n.func.attr=='run']
        self.assertTrue(runs);self.assertTrue(all(binding.lineno<n.lineno for n in runs))
        guard=next(n for n in function.body if isinstance(n,ast.FunctionDef)and n.name=='guard')
        self.assertTrue(any(isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and isinstance(n.func.value,ast.Name)and n.func.value.id=='child_helpers'and n.func.attr=='check'for n in ast.walk(guard)))
        self.assertTrue(any(isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and isinstance(n.func.value,ast.Name)and n.func.value.id=='child_helpers'and n.func.attr=='close'for n in ast.walk(function)))

    def test_explicit_pr831_source69_never_changes_default_d2(self):
        rows=[]
        for i in range(69):
            name='compiler/UNIT-PR831-%02d.ss'%i;p=self.root/name;p.parent.mkdir(exist_ok=True);p.write_text('UNIT '+str(i));p.chmod(0o644)
            rows.append(dict(path=name,bytes=p.stat().st_size,sha256=driver.sha(p),mode=0o644))
        recipe=self.root/'.github/scheme-ci/current.json';recipe.parent.mkdir(parents=True);recipe.write_text(json.dumps(dict(source69=rows)))
        digest=driver.canonical([{k:r[k]for k in ('path','bytes','sha256')}for r in rows])
        with patch.object(driver,'PR831_SOURCE69',digest):
            self.assertEqual(len(driver.source69(self.root,fixed_profile='pr831-cohort-v1')),69)
            with self.assertRaises(ValueError):driver.source69(self.root)
            with self.assertRaises(ValueError):driver.source69(self.root,fixed_profile='unknown')
            (self.root/rows[0]['path']).write_text('changed')
            with self.assertRaises(ValueError):driver.source69(self.root,fixed_profile='pr831-cohort-v1')
        self.assertEqual(driver.SOURCE69,'d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f')

    def test_active_source69_requires_explicit_admitted_domain_and_keeps_old_defaults(self):
        live=Path(__file__).absolute().parents[2]
        with historical_source_root(current=True) as root:
            rows=driver.source69(root,fixed_profile=driver.PR831_PROFILE,
                                 admitted_source69=driver.CURRENT_SOURCE69)
        self.assertEqual(len(rows),69)
        self.assertEqual(driver.canonical(sorted(rows,key=lambda row:row['path'])),driver.CURRENT_SOURCE69)
        with self.assertRaisesRegex(ValueError,'actual69 compiler bodies fixed profile required'):
            driver.source69(live,fixed_profile=driver.PR831_PROFILE,
                            admitted_source69=driver.CURRENT_SOURCE69)
        with self.assertRaises(ValueError):driver.source69(live,fixed_profile=driver.PR831_PROFILE)
        for profile,epoch in [('d2',driver.CURRENT_SOURCE69),(driver.PR831_PROFILE,'0'*64),
                              ('unknown',driver.CURRENT_SOURCE69)]:
            with self.subTest(profile=profile,epoch=epoch),self.assertRaises(ValueError):
                driver.source69(live,fixed_profile=profile,admitted_source69=epoch)
        with patch.dict(os.environ,COMPACT_VECTOR_FAMILY_SOURCE_EPOCH=driver.CURRENT_SOURCE69):
            self.assertEqual(driver.fixed_source69('d2'),driver.SOURCE69)
            self.assertEqual(driver.fixed_source69(driver.PR831_PROFILE),driver.PR831_SOURCE69)

    @contextmanager
    def cohort_fixture(self,current):
        path=Path(__file__).absolute().parents[2]/'tools/compact-rust-backend/current_vector_qualification.py'
        spec=importlib.util.spec_from_file_location('unit_closed_native_qualification',path)
        q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)
        def pin(name,n=1,sha='1'*64):return dict(path='UNIT/'+name,bytes=n,sha256=sha,mode='100644')
        data={name:(value if value is not None else (1,'1'*64))for name,value in q.CURRENT_DATA.items()}
        extras={name:(value if value is not None else pin(name+'.json'))for name,value in q.CURRENT_EXTRA.items()}
        refusal=q.CURRENT_REFUSAL or pin('current-refusal.json')
        with patch.multiple(q,ROOT=self.root,CURRENT_DATA=data,CURRENT_EXTRA=extras,CURRENT_REFUSAL=refusal):
            selected=q.CURRENT_DATA if current else q.PR831_DATA
            cohort=dict(schema=q.CURRENT_COHORT_SCHEMA if current else 'fixed-pr831-cohort-context/v1',
                state='BOUND_EXACT_CURRENT_COHORT_INPUTS',profile=q.PR831_PROFILE,
                baseTable=q.PR831_BASE,currentCompilerSource69=q.CURRENT_SOURCE69 if current else q.PR831_SOURCE69,
                predecessorCompilerSource69=q.PR831_SOURCE69 if current else driver.SOURCE69,
                currentRefusalTable=q.CURRENT_REFUSAL if current else q.PR831_REFUSAL,
                currentReadableRaw=q.CURRENT_RAW if current else q.PR831_RAW,
                fixtureProfile=q.PR831_PROFILE,allCurrentAfterimageCodeClosure=pin('code.json'),scope=q.PR831_SCOPE)
            for name,(n,sha)in selected.items():cohort[name]=pin(name+'.json',n,sha)
            if current:cohort.update(q.CURRENT_EXTRA)
            yield q,cohort

    def bound_cohort_files(self,cohort):
        path=self.root/'cohort.json';path.write_text(json.dumps(cohort))
        role=driver.pin(path)
        admission=self.root/'admission.json';admission.write_text(json.dumps(dict(profile=driver.PR831_PROFILE,cohortContext=role)))
        return role,driver.pin(admission)

    def test_pinned_closed_cohort_selects_only_its_exact_old_or_active_epoch(self):
        for current,expected in [(False,driver.PR831_SOURCE69),(True,driver.CURRENT_SOURCE69)]:
            with self.subTest(current=current),self.cohort_fixture(current)as(q,cohort):
                role,admission=self.bound_cohort_files(cohort)
                self.assertEqual(driver.admitted_cohort_source69(self.root,role,admission,qualification=q),expected)
                self.assertEqual(driver.PR831_SOURCE69,'352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc')

    def test_pinned_cohort_refuses_mixed_raw_source_unknown_shape_and_parent(self):
        for current in (False,True):
            with self.cohort_fixture(current)as(q,cohort):
                mutations=[lambda v:v.update(currentCompilerSource69=driver.PR831_SOURCE69 if current else driver.CURRENT_SOURCE69),
                    lambda v:v.update(currentReadableRaw=q.PR831_RAW if current else q.CURRENT_RAW),
                    lambda v:v.update(schema='fixed-pr831-cohort-context/v99'),
                    lambda v:v.update(unknown=True)]
                for change in mutations:
                    bad=copy.deepcopy(cohort);change(bad);role,admission=self.bound_cohort_files(bad)
                    with self.subTest(current=current,change=change),self.assertRaises(ValueError):
                        driver.admitted_cohort_source69(self.root,role,admission,qualification=q)
                role,admission=self.bound_cohort_files(cohort)
                (self.root/'admission.json').write_text(json.dumps(dict(profile=driver.PR831_PROFILE,cohortContext=dict(role,sha256='0'*64))))
                admission=driver.pin(self.root/'admission.json')
                with self.assertRaisesRegex(ValueError,'verified parent admission'):
                    driver.admitted_cohort_source69(self.root,role,admission,qualification=q)
                role,admission=self.bound_cohort_files(cohort)
                (self.root/'cohort.json').write_text('{}')
                with patch.object(driver.subprocess,'Popen',side_effect=AssertionError('unadmitted cohort must not launch'))as launch:
                    with self.assertRaises(ValueError):driver.admitted_cohort_source69(self.root,role,admission,qualification=q)
                    launch.assert_not_called()

    def test_active_child_helpers_are_separate_and_unbound_until_reviewed(self):
        stage,rows=self.child_helper_fixture()
        with patch.object(driver,'CURRENT_CHILD_HELPERS',{name:None for name in rows}), \
                patch.object(stage.root,'parent',side_effect=AssertionError('UNBOUND must refuse before opening')):
            with self.assertRaisesRegex(ValueError,'UNBOUND'):
                driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE,
                                           admitted_source69=driver.CURRENT_SOURCE69)
        with patch.object(driver,'CURRENT_CHILD_HELPERS',rows),patch.object(driver,'PR831_CHILD_HELPERS',{name:None for name in rows}):
            held=driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE,
                                           admitted_source69=driver.CURRENT_SOURCE69)
            try:self.assertEqual(held.pins,rows);held.check()
            finally:held.close()
            with self.assertRaisesRegex(ValueError,'UNBOUND'):
                driver.CurrentChildHelpers(stage,fixed_profile=driver.PR831_PROFILE)

    def test_fixed_d2_source69_keeps_membership_body_mode_and_alias_refusals(self):
        self.assertEqual(driver.SOURCE69, 'd2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f')
        # UNIT-only synthetic rows exercise the unchanged physical guard. The
        # runtime fixed epoch is never derived from an invocation-supplied digest.
        rows=[]
        for i in range(69):
            name='compiler/UNIT-%02d.ss'%i;path=self.root/name;path.parent.mkdir(exist_ok=True)
            path.write_bytes(('UNIT SOURCE '+str(i)).encode());path.chmod(0o644)
            rows.append(dict(path=name,bytes=path.stat().st_size,sha256=driver.sha(path),mode=0o644))
        recipe=self.root/'.github/scheme-ci/current.json';recipe.parent.mkdir(parents=True)
        def save(value):recipe.write_text(json.dumps(dict(source69=value)))
        save(rows)
        digest=driver.canonical([{k:r[k]for k in('path','bytes','sha256')}for r in rows])
        with patch.object(driver,'SOURCE69',digest):
            self.assertEqual(len(driver.source69(self.root)),69)
            path=self.root/rows[0]['path'];original=path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):driver.source69(self.root)
            path.write_bytes(original);path.chmod(0o444)
            with self.assertRaises(ValueError):driver.source69(self.root)
            path.chmod(0o644);save(rows[:-1])
            with self.assertRaises(ValueError):driver.source69(self.root)
            save(rows[:-1]+[rows[0]])
            with self.assertRaises(ValueError):driver.source69(self.root)
            bad=copy.deepcopy(rows);bad[0]['path']='../escape';save(bad)
            with self.assertRaises(ValueError):driver.source69(self.root)
            save(rows);physical=self.root/'held-source';path.rename(physical);path.symlink_to(physical)
            with self.assertRaises(ValueError):driver.source69(self.root)

    def test_actual_current_source69_bodies_and_modes(self):
        # Keep the original fixed d2 physical body/mode law on its own snapshot.
        with historical_source_root() as root:
            rows = driver.source69(root)
            self.assertEqual(len(rows), 69)
            self.assertEqual(driver.canonical(sorted(rows, key=lambda row: row['path'])),
                             driver.SOURCE69)
            self.assertNotEqual(driver.SOURCE69, 'e08eca55e8c772d47b15fb8e074dbcd69ed2039bb2178c53ebaa579a2b79a24a')
            self.assertNotEqual(driver.SOURCE69, '0'*64)

    def test_testonly_inverse_restores_original_source_and_refuses_wrong_current(self):
        live=Path(__file__).absolute().parents[2]
        previous=historical_rust_ir_body(live)
        self.assertEqual(len(previous),295168)
        self.assertEqual(hashlib.sha256(previous).hexdigest(),
                         'f1e7658013732ff0a34cca7c7fbc309ffc30445370626fdd4abd438af5809d15')
        current=(live/'compiler/rust-ir-passes.ss').read_bytes()
        for body in (current+b'\n// drift\n',previous):
            with self.subTest(bytes=len(body)),self.assertRaises(ValueError):
                historical_rust_ir_body(live,body=body)
        with self.assertRaises(ValueError):historical_rust_ir_body(live,checkpoint=b'{}')

    def test_testonly_inverse_keeps_hunk_and_whole_predecessor_guards(self):
        live=Path(__file__).absolute().parents[2]
        fixture=Path(__file__).with_name('test-fixtures')/'native-vector-legacy/rust-ir-predecessor-v1.json'
        projection=json.loads(fixture.read_bytes())
        current=pre_pr839_body(live,'compiler/rust-ir-passes.ss')
        self.assertEqual(len(projection['predecessorReconstruction']),7)
        edit=projection['predecessorReconstruction'][0]
        partial=current.decode().replace(edit['current'],edit['previous'],1).encode()
        with self.assertRaises(ValueError):exact_test_predecessor(partial,projection)
        duplicate=current+edit['current'].encode();forged=copy.deepcopy(projection)
        forged.update(currentBytes=len(duplicate),currentSHA256=hashlib.sha256(duplicate).hexdigest())
        with self.assertRaisesRegex(ValueError,'unique exact'):
            exact_test_predecessor(duplicate,forged)
        forged=copy.deepcopy(projection);forged['previousSHA256']='0'*64
        with self.assertRaisesRegex(ValueError,'complete test predecessor'):
            exact_test_predecessor(current,forged)
        with self.assertRaises(ValueError):historical_rust_ir_body(live,checkpoint=json.dumps(forged).encode())

    def test_runtime_count_requires437_not_old_or_neighbor_counts(self):
        node=next(n for n in ast.walk(ast.parse(Path(driver.__file__).read_text()))
                  if isinstance(n,ast.Expr)and isinstance(n.value,ast.Call)
                  and isinstance(n.value.func,ast.Name)and n.value.func.id=='need'
                  and any(isinstance(v,ast.Name)and v.id=='before_runtime'for v in ast.walk(n)))
        code=compile(ast.Module(body=[node],type_ignores=[]),'actual-runtime-count-guard','exec')
        exec(code,dict(need=driver.need,before_runtime={str(i):{}for i in range(437)}))
        for count in(418,434,435,436,438):
            with self.subTest(count=count),self.assertRaises(ValueError):
                exec(code,dict(need=driver.need,before_runtime={str(i):{}for i in range(count)}))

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

    def test_delegated_entry_steps_supply_the_explicit_execution_sha(self):
        # UNIT environment contract only: no service, platform or issuer admission.
        workflow=(Path(__file__).absolute().parents[2]/'.github/workflows/build-compiler.yml').read_text()
        labels=('Run check_stateful_product_vector_widening and check_direct_stateful_vector_literal_returns through delegated native entry',
                'Authenticate completed native Vector service and whole artifact')
        head='1'*40
        base=dict(RUNNER_OS='Linux',RUNNER_ARCH='X64',GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_SHA=head,
                  GITHUB_RUN_ID='1',GITHUB_RUN_ATTEMPT='1',GITHUB_REPOSITORY='unit/repo')
        for label in labels:
            with self.subTest(step=label):
                step=workflow.split('      - name: '+label+'\n',1)[1].split('      - name:',1)[0]
                declared=step.split('        env:\n',1)[1].split('        run:',1)[0]
                self.assertEqual(declared.count('          SOURCE_SHA:'),1)
                self.assertIn('          SOURCE_SHA: ${{ github.sha }}\n',declared)
                # SOURCE_SHA is step-scoped, so a preceding preparation env is insufficient.
                with self.assertRaisesRegex(ValueError,'explicit current checkout/producer execution SHA required'):
                    driver.execution_context('native-linux-x64',head,base,'Linux','x86_64',501)
                with self.assertRaisesRegex(ValueError,'explicit current checkout/producer execution SHA required'):
                    driver.execution_context('native-linux-x64',head,dict(base,SOURCE_SHA='2'*40),'Linux','x86_64',501)
                result=driver.execution_context('native-linux-x64',head,dict(base,SOURCE_SHA=base['GITHUB_SHA']),'Linux','x86_64',501)
                self.assertEqual(result['sourceHead'],head);self.assertEqual(result['eventSHA'],head)
                self.assertFalse(result['qualified']);self.assertTrue(result['nativeIssuerAdmissionRequired'])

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

    def test_procfs_group_state_parser_and_read_errors(self):
        proc = self.root/'proc'; proc.mkdir()
        for pid, state in enumerate(('Z', 'R', 'S', 'D', 'T', 'I', 'X'), 100):
            path = proc/str(pid); path.mkdir()
            # Embedded ')' in comm must not shift the ppid/pgrp/state fields.
            tail = [state, '42', '77']+['0']*16+['999']
            (path/'stat').write_text(str(pid)+' (unit ) process) '+' '.join(tail))
        with patch.object(driver.platform, 'system', return_value='Linux'), patch.object(driver, 'Path', return_value=proc):
            rows = driver.Phases.group_members(77)
            self.assertEqual([row['state'] for row in rows], ['Z', 'R', 'S', 'D', 'T', 'I', 'X'])
            self.assertEqual([row['state'] for row in rows if row['state'] != 'Z'], ['R', 'S', 'D', 'T', 'I', 'X'])
            self.assertTrue(all(row['ppid']==42 and row['startTicks']==999 for row in rows))
            (proc/'100/stat').write_text('malformed')
            with self.assertRaises(ValueError):driver.Phases.group_members(77)
            with patch.object(Path, 'read_text', side_effect=PermissionError('UNIT unreadable procfs')):
                with self.assertRaises(PermissionError):driver.Phases.group_members(77)

    def test_drain_enumeration_error_and_live_member_still_refuse(self):
        child = type('Child', (), dict(pid=77, returncode=0, wait=lambda self, **kw: 0))()
        for failed in ('unreadable', 'live-D'):
            evidence = {}
            with self.subTest(failed=failed), patch.object(driver.os, 'killpg'), patch.object(driver.time, 'sleep'), patch.object(driver.time, 'monotonic', side_effect=[0, 4]):
                values = PermissionError('UNIT unreadable') if failed=='unreadable' else None
                with patch.object(driver.Phases, 'group_members', side_effect=values, return_value=[dict(pid=78, pgid=77, state='D')]):
                    with self.assertRaises(ValueError):driver.Phases.drain(child, evidence)
            self.assertEqual([row['stage'] for row in evidence['snapshots']], ['before-TERM', 'after-wait', 'after-KILL', 'final'])
            self.assertEqual(bool(evidence['errors']), failed=='unreadable')

    def test_real_linux_zombie_normal_and_resistant_descendant(self):
        if sys.platform != 'linux':
            # Parser/error controls above remain portable; real procfs runs on Linux.
            return
        self.assertNotEqual(os.getpid(),1,'fixture must never alter PID1 subreaper policy')
        libc = ctypes.CDLL(None, use_errno=True)
        previous = ctypes.c_int()
        self.assertEqual(libc.prctl(37, ctypes.byref(previous), 0, 0, 0), 0)  # GET_CHILD_SUBREAPER
        self.assertEqual(libc.prctl(36, 1, 0, 0, 0), 0)  # Only this test process; never PID1.
        owned = []; reports = []
        try:
            normal = subprocess.Popen([sys.executable, '-c', 'pass'], start_new_session=True)
            owned.append(normal);normal.wait(timeout=5); evidence={};driver.Phases.drain(normal,evidence)
            self.assertEqual(evidence['snapshots'][-1]['members'], []);reports.append(dict(case='normal', evidence=evidence))
            zombie = subprocess.Popen([sys.executable, '-c',
                'import os,time; p=os.fork(); (os._exit(0) if p==0 else None); time.sleep(.1)'], start_new_session=True)
            owned.append(zombie);zombie.wait(timeout=5)
            before=driver.Phases.group_members(zombie.pid)
            self.assertTrue(before and all(row['state']=='Z' for row in before))
            os.killpg(zombie.pid,0)  # Old existence check genuinely succeeds on zombies.
            evidence={};driver.Phases.drain(zombie,evidence)
            self.assertTrue(evidence['snapshots'][-1]['members'])
            self.assertTrue(all(row['state']=='Z' for row in evidence['snapshots'][-1]['members']))
            reports.append(dict(case='zombie-only', killpgZeroSucceeded=True, evidence=evidence))
            phases=self.controller()
            command='import os,signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); os.fork(); time.sleep(30)'
            original_popen=subprocess.Popen
            def own_popen(*args,**kwargs):
                child=original_popen(*args,**kwargs);owned.append(child);return child
            with patch.object(phases,'limits',return_value=None),patch.object(driver.subprocess,'Popen',side_effect=own_popen):
                with self.assertRaises(ValueError):phases.run('resistant-timeout',[sys.executable,'-c',command],.3)
            row=phases.steps[0];self.assertIn('command/whole deadline',row['reason']);self.assertNotEqual(row['exit'],0)
            group=row['processGroup'];self.assertGreaterEqual(len(group['snapshots'][0]['members']),2)
            self.assertTrue(any(member['state']!='Z' for member in group['snapshots'][0]['members']))
            self.assertTrue(all(member['state']=='Z' for member in group['snapshots'][-1]['members']))
            reports.append(dict(case='timeout-resistant-descendant', phase=row))
            # Reap only adopted fixture descendants after their complete state evidence is retained.
            reaped=[]
            for report in reports:
                group=report.get('evidence',report.get('phase',{}).get('processGroup'))
                for member in group['snapshots'][-1]['members']:
                    pid,status=os.waitpid(member['pid'],0);reaped.append(pid)
                    self.assertEqual(pid,member['pid'])
                self.assertEqual(driver.Phases.group_members(group['pgid']),[])
            print('LINUX_PROCESS_GROUP_CONTROLS '+json.dumps(dict(cases=reports,reaped=reaped),sort_keys=True),flush=True)
        finally:
            try:
                for child in owned:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    child.wait(timeout=5)
                    for member in driver.Phases.group_members(child.pid):
                        try:os.waitpid(member['pid'],0)
                        except ChildProcessError:pass
            finally:
                self.assertEqual(libc.prctl(36,previous.value,0,0,0),0)
                restored=ctypes.c_int();self.assertEqual(libc.prctl(37,ctypes.byref(restored),0,0,0),0)
                self.assertEqual(restored.value,previous.value)
            groups_empty=all(not driver.Phases.group_members(child.pid)for child in owned)
            self.assertTrue(groups_empty)
            print('LINUX_FIXTURE_CLEANUP '+json.dumps(dict(pid=os.getpid(),subreaperRestored=restored.value,previousSubreaper=previous.value,ownedGroupsEmpty=groups_empty)),flush=True)

    def test_real_linux_sequential_owner_orphans_reaped_and_policy_restored(self):
        if sys.platform != 'linux':
            return
        self.assertNotEqual(os.getpid(),1)
        libc=ctypes.CDLL(None,use_errno=True);previous=ctypes.c_int()
        self.assertEqual(libc.prctl(37,ctypes.byref(previous),0,0,0),0)
        phases=self.controller();reports=[];owned=[];original_popen=subprocess.Popen
        def own_popen(*args,**kwargs):
            child=original_popen(*args,**kwargs);owned.append(child);return child
        def restored(expected=previous.value):
            current=ctypes.c_int();self.assertEqual(libc.prctl(37,ctypes.byref(current),0,0,0),0)
            self.assertEqual(current.value,expected)
        # No SDK/owner assertion fixture: these are actual process lifecycle probes.
        orphan_code='import os,time\nfor i in range(24):\n p=os.fork()\n if p==0:os._exit(0)\ntime.sleep(.1)\n'
        unrelated=subprocess.Popen([sys.executable,'-c','pass'],start_new_session=True)
        try:
            until=time.monotonic()+5
            while not any(row['state']=='Z'for row in driver.Phases.group_members(unrelated.pid)):
                self.assertLess(time.monotonic(),until);time.sleep(.01)
            with patch.object(phases,'limits',return_value=None),patch.object(driver.subprocess,'Popen',side_effect=own_popen):
                for index in range(3):
                    # Each run gets distinct raw evidence paths, with the exact production owner label.
                    if index:
                        for suffix in ('stdout','stderr'):(phases.output/('product-owner.'+suffix)).rename(phases.output/('product-owner-'+str(index-1)+'.'+suffix))
                    phases.run('product-owner',[sys.executable,'-c',orphan_code],10)
                    row=phases.steps[-1];group=row['processGroup'];self.assertEqual(len(group['reapedAdoptedChildren']),24)
                    self.assertEqual(group['snapshots'][-1]['members'],[]);self.assertEqual(group['errors'],[])
                    self.assertEqual(group['subreaper'],dict(previous=previous.value,restored=previous.value))
                    self.assertEqual(driver.Phases.group_members(group['pgid']),[]);restored();reports.append(row)
                code='import os,signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); os.fork(); time.sleep(30)'
                with self.assertRaises(ValueError):phases.run('literal-owner',[sys.executable,'-c',code],.3)
                row=phases.steps[-1];self.assertIn('command/whole deadline',row['reason']);self.assertNotEqual(row['exit'],0)
                self.assertEqual(row['processGroup']['snapshots'][-1]['members'],[])
                self.assertEqual(len(row['processGroup']['reapedAdoptedChildren']),1);restored();reports.append(row)
                # Fail-closed procfs inspection still restores this process's policy.
                for suffix in ('stdout','stderr'):(phases.output/('literal-owner.'+suffix)).rename(phases.output/('resistant-owner.'+suffix))
                with patch.object(driver.Phases,'group_members',side_effect=PermissionError('UNIT unreadable procfs')):
                    with self.assertRaises(ValueError):phases.run('literal-owner',[sys.executable,'-c','pass'],5)
                row=phases.steps[-1];self.assertIn('enumeration/drain failed',row['reason']);restored();reports.append(row)
            self.assertEqual(libc.prctl(36,1,0,0,0),0)
            with patch.object(phases,'limits',return_value=None),patch.object(driver.subprocess,'Popen',side_effect=own_popen):
                for suffix in ('stdout','stderr'):(phases.output/('product-owner.'+suffix)).rename(phases.output/('previous-product-owner.'+suffix))
                phases.run('product-owner',[sys.executable,'-c',orphan_code],10)
                row=phases.steps[-1];self.assertEqual(row['processGroup']['subreaper'],dict(previous=1,restored=1))
                self.assertEqual(len(row['processGroup']['reapedAdoptedChildren']),24);restored(1);reports.append(row)
                for suffix in ('stdout','stderr'):(phases.output/('literal-owner.'+suffix)).rename(phases.output/('previous-unreadable-owner.'+suffix))
                with patch.object(driver.Phases,'group_members',side_effect=PermissionError('UNIT unreadable preenabled')):
                    with self.assertRaises(ValueError):phases.run('literal-owner',[sys.executable,'-c','pass'],5)
                row=phases.steps[-1];self.assertEqual(row['processGroup']['subreaper'],dict(previous=1,restored=1));restored(1);reports.append(row)
            unrelated_pid,unrelated_status=os.waitpid(unrelated.pid,os.WNOHANG)
            self.assertEqual(unrelated_pid,unrelated.pid);unrelated.returncode=os.waitstatus_to_exitcode(unrelated_status)
            self.assertTrue(all(not driver.Phases.group_members(child.pid)for child in owned))
            print('LINUX_UNRELATED_CHILD_PRESERVED '+json.dumps(dict(pid=unrelated_pid,waitStatus=unrelated_status)),flush=True)
            print('LINUX_OWNER_SUBREAPER_CONTROLS '+json.dumps(dict(phases=reports,previousSubreaper=previous.value,restored=True,ownedGroupsEmpty=True),sort_keys=True),flush=True)
        finally:
            try:
                for child in owned:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    child.wait(timeout=5)
                    while True:
                        try:pid,status=os.waitpid(-child.pid,os.WNOHANG)
                        except ChildProcessError:break
                        if pid==0:break
            finally:
                self.assertEqual(libc.prctl(36,previous.value,0,0,0),0);restored()
                print('LINUX_OWNER_SUBREAPER_RESTORED '+json.dumps(dict(original=previous.value,restored=previous.value)),flush=True)
                if unrelated.returncode is None:
                    try:os.killpg(unrelated.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    unrelated.wait(timeout=5)

    def test_owner_subreaper_setup_refusal_keeps_diagnostic_and_raw(self):
        phases=self.controller()
        failed=type('Libc',(),dict(prctl=lambda *args:-1))()
        with patch.object(phases,'limits',return_value=None),patch.object(driver.platform,'system',return_value='Linux'),patch.object(driver.ctypes,'CDLL',return_value=failed),patch.object(driver.subprocess,'Popen',side_effect=AssertionError('must refuse before launch')):
            with self.assertRaises(ValueError):phases.run('product-owner',[sys.executable,'-c','pass'],5)
        row=phases.steps[-1];self.assertIn('cannot read owner subreaper state',row['reason']);self.assertIsNone(row['exit'])
        self.assertEqual((phases.output/'product-owner.stdout').read_bytes(),b'')
        self.assertEqual((phases.output/'product-owner.stderr').read_bytes(),b'')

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
