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
"""Owned file/data controls only; no Nix, compiler, fake audit or Linux claim."""
import ast
import copy
import gzip
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import sys
import textwrap
import unittest
from unittest import mock

HERE=Path(__file__).parent

def historical_pr831_workflow():
    # The signed PR831 subject binds this frozen workflow, not its successor.
    fixture=HERE.parent.parent/'tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz'
    raw=fixture.read_bytes()
    if len(raw)!=27602 or hashlib.sha256(raw).hexdigest()!='c6ec2e79830b6852e72fa9e6975d2207fd637b2cd8169c8e2514ed41f3a89bb6':
        raise ValueError('historical PR831 workflow archive whole bytes differ')
    workflow=gzip.decompress(raw)
    if len(workflow)!=196370 or hashlib.sha256(workflow).hexdigest()!='6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d':
        raise ValueError('historical PR831 workflow whole bytes differ')
    return workflow

def historical_pr831_static_transport(raw=None):
    # PR831 signed these exact Code bytes. Its successor is a different live
    # source, so keep the old assertion on an authenticated frozen body.
    fixture=HERE/'test-data/pr831-source430-static-transport.py.gz'
    if raw is None:raw=fixture.read_bytes()
    if len(raw)!=5524 or hashlib.sha256(raw).hexdigest()!='d623cbd76f29b9728d62142ca8cd9229fd907c19fbc195445a50be7d428de660':
        raise ValueError('historical PR831 transport archive whole bytes differ')
    body=gzip.decompress(raw)
    if len(body)!=16324 or hashlib.sha256(body).hexdigest()!='ef8ba6ac0c578ddbd41a80424d2b179e4e3ff78f1bbc983b1b1c8362b5e36c54':
        raise ValueError('historical PR831 transport Code differs')
    return body

def historical_current75_code(raw):
    # Exact Git34816/F12 blobs keep the f70 lane testable in shallow checkouts.
    # This data is historical source, never current delegation or output credit.
    if len(raw)!=66501 or hashlib.sha256(raw).hexdigest()!='ce48d6265fb4dfbd46d3aec368f1e8fe3addaa0bfdb79b64297bdac28d3a675f':
        raise ValueError('historical current75 Code archive whole bytes differ')
    expected={
        '.github/current75-corpus/delegation.json',
        '.github/current75-corpus/delegation.json.asc',
        '.github/scripts/authorize_current_emission_corpus.py',
        '.github/scripts/current75_native_entry.py',
        '.github/scripts/current_emission_corpus_transport.py',
        '.github/scripts/current_emission_payload.py',
        '.github/scripts/stage_current_emission_ci.py',
        'tools/compact-rust-backend/current_artifact_gate.py',
        'tools/compact-rust-backend/current_emission_corpus_epoch_gate.py',
        'tools/compact-rust-backend/current_emission_derived_gate.py',
        'tools/compact-rust-backend/current_emission_gate.py',
        'tools/compact-rust-backend/fixture_inventory.py',
        'tools/compact-rust-backend/normal_unit_identity.py',
        'tools/compact-rust-backend/source_consumer_gate.py',
    }
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')as archive:
        members=archive.getmembers()
        if len(members)!=14 or {m.name for m in members}!=expected or sum(m.size for m in members)>1024**2:
            raise ValueError('historical current75 Code archive complete bounded namespace required')
        if not all(m.isfile()and m.mode==0o444 and not m.name.startswith('/')and '..'not in Path(m.name).parts for m in members):
            raise ValueError('historical current75 Code archive ordinary exact members required')
        return {m.name:archive.extractfile(m).read()for m in members}

def historical_e08_code(raw):
    # Genuine whole Git9c bodies; never compare this historical policy to live Code.
    if len(raw)!=144351 or hashlib.sha256(raw).hexdigest()!='2f644876f8352d21024638f44eb85c5abc8bd174b4d52f7d1d403cd08a98d89d':
        raise ValueError('historical E08 Code archive whole bytes differ')
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')as archive:
        members=archive.getmembers()
        if len(members)!=22 or len({m.name for m in members})!=22 or sum(m.size for m in members)>1024**2:
            raise ValueError('historical E08 Code archive complete bounded namespace required')
        if not all(m.isfile()and m.mode==0o444 and not m.name.startswith('/')and '..'not in Path(m.name).parts for m in members):
            raise ValueError('historical E08 Code archive ordinary exact members required')
        return {m.name:archive.extractfile(m).read()for m in members}

def historical_d2_code(raw):
    # Exact ff77 Git bodies; old D2 signature/Code/workflow are historical data.
    if len(raw)!=161603 or hashlib.sha256(raw).hexdigest()!='af92f782233f4ede06252b6c81f8929dd2dba49b0f102bb264b85314a3763ba5':
        raise ValueError('historical D2 Code archive whole bytes differ')
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz')as archive:
        members=archive.getmembers()
        if len(members)!=23 or len({m.name for m in members})!=23 or sum(m.size for m in members)!=696293:
            raise ValueError('historical D2 Code archive complete bounded namespace required')
        if not all(m.isfile()and m.mode==0o444 and not m.name.startswith('/')and '..'not in Path(m.name).parts for m in members):
            raise ValueError('historical D2 Code archive ordinary exact members required')
        return {m.name:archive.extractfile(m).read()for m in members}

def load(name):
    spec=importlib.util.spec_from_file_location(name,HERE/(name+'.py'));value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value

stage=load('stage_current_emission_ci')
routes=load('check_original_fixture_routes')

class FixtureLaneActivationTests(unittest.TestCase):
    def template(self):
        # Read the actual committed reviewed data bytes, never execute a payload.
        with tarfile.open(stage.ROOT/stage.ARCHIVE,'r:gz') as archive:
            with archive.extractfile(stage.TEMPLATE) as stream:return stream.read()

    def test_actual_template_hydration_changes_only_the_identity_slot(self):
        raw=self.template();identity=[17,29,1001,16877];bound=stage.hydrate_template(raw,identity)
        before=json.loads(raw);after=json.loads(bound)
        self.assertIsNone(before['stagingRootIdentity']);self.assertEqual(after.pop('stagingRootIdentity'),identity)
        before.pop('stagingRootIdentity');self.assertEqual(after,before)
        token=b'"stagingRootIdentity": null';left,right=raw.split(token)
        self.assertEqual(bound,left+b'"stagingRootIdentity": '+json.dumps(identity).encode()+right)

    def test_template_and_identity_refusals_do_not_issue_audit_facts(self):
        raw=self.template()
        for altered in (raw+b'\n',b'{}',raw.replace(b'null',b'false',1)):
            with self.subTest(template=len(altered)),self.assertRaises(ValueError):stage.hydrate_template(altered,[17,29,1001,16877])
        for identity in ([17,29,1001], [True,29,1001,16877], '17,29,1001,16877'):
            with self.subTest(identity=identity),self.assertRaises(ValueError):stage.hydrate_template(raw,identity)

    def test_independent_context_cannot_be_substituted_or_extended(self):
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id='1',run_attempt='3',producer_attempt='2',artifact_id='42')
        self.assertEqual(stage.context_value(json.dumps(context),'a'*40),context)
        bad=[dict(context,source_sha='b'*40),dict(context,producer_attempt='4'),dict(context,artifact_id='0'),dict(context,material='compiler-b4')]
        for value in bad:
            with self.subTest(value=value),self.assertRaises(ValueError):stage.context_value(json.dumps(value),'a'*40)

    def test_real_writer_refuses_overwrite_hardlink_and_other_roles(self):
        with tempfile.TemporaryDirectory() as directory:
            root=stage.payload.Root(Path(directory).resolve())
            try:
                stage.write_new(root,stage.STAGE,b'{}\n');path=root.path/stage.STAGE
                self.assertEqual(root.read(stage.STAGE)[0],b'{}\n');self.assertEqual(path.stat().st_mode&0o777,0o444)
                with self.assertRaises(FileExistsError):stage.write_new(root,stage.STAGE,b'new')
                with self.assertRaises(ValueError):stage.write_new(root,'outside-role.json',b'{}')
                alias=root.path/'alias';os.link(path,alias)
                with self.assertRaises(ValueError):root.read(stage.STAGE)
            finally:root.close()

    def test_byte_equal_replacement_is_not_the_produced_inode(self):
        with tempfile.TemporaryDirectory() as directory:
            root=stage.payload.Root(Path(directory).resolve());path=root.path/stage.STAGE;saved=root.path/'retained-file';real_fsync=os.fsync
            def replace(fd):
                real_fsync(fd);path.rename(saved);path.write_bytes(b'{}\n');path.chmod(0o444)
            try:
                with mock.patch.object(stage.os,'fsync',side_effect=replace):
                    with self.assertRaisesRegex(ValueError,'produced CI metadata rebound'):stage.write_new(root,stage.STAGE,b'{}\n')
                self.assertEqual(saved.read_bytes(),b'{}\n');self.assertEqual(path.read_bytes(),b'{}\n')
            finally:root.close()

    def test_only_b4_owner_adds_explicit_original_oracle_choice(self):
        # Inspect the actual owner command expression without dispatching a compiler.
        module = ast.parse((HERE / 'check_original_fixture_routes.py').read_text())
        main = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        assignment = next(n for n in main.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'command' for t in n.targets))
        branch = next(n.value for n in assignment.value.elts if isinstance(n, ast.Starred) and isinstance(n.value, ast.IfExp))
        code = compile(ast.Expression(branch), '<actual original route choice>', 'eval')
        self.assertEqual(eval(code, {'args': type('Args', (), {'route': 'b4'})()}), ['--original-b4-oracles'])
        self.assertEqual(eval(code, {'args': type('Args', (), {'route': 'modern'})()}), [])

    def test_actual_fixed_routes_cover_original289_without_overlap_or_basename(self):
        value=json.loads(routes.ROUTES.read_text());selected=routes.validated_routes(value)
        self.assertEqual((len(selected['b4']),len(selected['modern'])),(76,213))
        overlap=copy.deepcopy(value);overlap['routes']['modern'][0]=overlap['routes']['b4'][0]
        basename=copy.deepcopy(value);basename['routes']['b4'][0]=Path(basename['routes']['b4'][0]).name
        for altered in (overlap,basename):
            with self.assertRaises(ValueError):routes.validated_routes(altered)

    def test_workflow_imports_before_overlay_and_keeps_three_explicit_lanes(self):
        workflow=historical_pr831_workflow().decode()
        job=workflow.split('  fixture-freshness:\n',1)[1].split('  compiler-tests:\n',1)[0]
        labels=['Import current same-run compiler before payload overlay','Import B4 same-run compiler before payload overlay',
            'Capture clean actual compiler Source69 and independent context',
            'Check four stateful carrier compiler regressions with current same-run pair','Check modern213 original fixtures without fallback',
            'Check B4 original76 fixtures without fallback','Import reviewed public current75 data from trusted checkout',
            'Bind fresh Linux staging identity with unchanged historical audit',
            'Prepare current Rust and Program fixture inputs','Check full75 current fixtures with independent native import context']
        positions=[job.index(label) for label in labels];self.assertEqual(positions,sorted(positions))
        self.assertIn('needs: [compiler-linux, compiler-linux-b4]',job)
        self.assertIn('--emit-current-emission-material',job);self.assertIn('--material compiler-b4',job)
        self.assertIn("'--current-emission-compiler-import-context',os.environ['CURRENT_IMPORT_CONTEXT']",job)
        self.assertIn('--route modern',job);self.assertIn('--route b4',job)
        self.assertNotIn('--update',job);self.assertNotIn('continue-on-error',workflow)
        complete=workflow.split('  complete:\n',1)[1]
        self.assertIn('B4_PRODUCER_RESULT: ${{ needs.compiler-linux-b4.result }}',complete)
        self.assertIn('test "$B4_PRODUCER_RESULT" = success',complete)


    def test_native75_activation_uses_separate_closed_entries_and_explicit_final_lane(self):
        workflow=historical_pr831_workflow().decode()
        job=workflow.split('  fixture-freshness:\n',1)[1].split('  compiler-tests:\n',1)[0]
        activation=job.split('      - name: Prepare current Rust and Program fixture inputs\n',1)[1].split('      - name:',1)[0]
        final=job.split('      - name: Check full75 current fixtures with independent native import context\n',1)[1].split('      - name:',1)[0]
        self.assertIn('/usr/bin/python3.14 -I -S -B .github/scripts/source430_native_entry.py hydrate',activation)
        self.assertIn('--fixed-profile pr831-cohort-v1',activation)
        self.assertIn('--policy .github/pr831-cohort-fixture/delegation.json',activation)
        self.assertIn('--policy-signature .github/pr831-cohort-fixture/delegation.json.asc',activation)
        self.assertIn('--context "$CURRENT_IMPORT_CONTEXT"',activation)
        self.assertNotIn('current75_native_entry.py',activation)
        self.assertNotIn('current-emission-corpus-8a75',job)
        self.assertIn("'--current-emission-schema','corpus-pr831-cohort-v2'",final)
        self.assertIn("'--current-emission-v2-map'",final)
        self.assertIn("receipt['context']==json.loads(os.environ['CURRENT_IMPORT_CONTEXT'])",final)
        self.assertIn("b'Checked 75 fixtures; 0 stale; 0 failed'",final)
        self.assertEqual(job.count('check_fixture_outputs.py'),1)
        self.assertNotIn('--only',final);self.assertNotIn('--update',final)
        self.assertIn('      contents: read\n      actions: read',job)
        self.assertNotIn('contents: write',job);self.assertNotIn('continue-on-error',job)

    def test_historical_source430_and_current_e08_subjects_are_separate_and_whole_pinned(self):
        root=stage.ROOT
        current=json.loads((root/'.github/source430-fixture/delegation.json').read_bytes())
        prior=json.loads((root/'.github/source430/delegation.json').read_bytes())
        for field in set(prior)-{'workflow','events','inputs'}:self.assertEqual(current[field],prior[field])
        self.assertEqual(current['events'],['pull_request','schedule','workflow_dispatch'])
        self.assertEqual(current['workflow']['job'],'fixture-freshness')
        self.assertEqual(current['workflow']['path'],'.github/workflows/build-compiler.yml')
        # Source430 is now an immutable historical oracle; its Code/workflow
        # identities must not be relabelled as the current e08 invocation.
        historical_raw=(root/'.github/source430-fixture/delegation.json').read_bytes()
        self.assertEqual(len(historical_raw),8374)
        self.assertEqual(hashlib.sha256(historical_raw).hexdigest(),'14015b93e9941eb9c5e29d91a3dc4a482d98e2d9c20740a33db2edc3ed5e27a8')
        for role in set(prior['inputs'])-{'expectedRoles'}:self.assertEqual(current['inputs'][role],prior['inputs'][role])
        roles=json.loads((root/current['inputs']['expectedRoles']['path']).read_bytes())
        oldroles=json.loads((root/prior['inputs']['expectedRoles']['path']).read_bytes())
        expected=dict(oldroles)
        for name in ('delegation.json','delegation.json.asc','expected-roles.json'):
            expected['.github/source430-fixture/'+name]=expected.pop('.github/source430/'+name)
        self.assertEqual(roles,expected);self.assertEqual(len(roles),130)
        self.assertEqual(current['qualifiedFor'],['CURRENT75_BYTE_EQUALITY_INPUTS'])
        self.assertEqual(current['notQualifiedFor'],['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE','FULL_DEFAULT_NIX_SUITE'])
        live=json.loads((root/'.github/e08-fixture/delegation.json').read_bytes())
        self.assertEqual(live['schema'],'root-delegated-e08-rust-programs-hydration-policy/v1')
        self.assertEqual(live['historicalSignedSubject'],dict(path='.github/source430-fixture/delegation.json',bytes=len(historical_raw),sha256=hashlib.sha256(historical_raw).hexdigest()))
        for field in ('events','purpose','qualifiedFor','notQualifiedFor','source69SHA256','key','authorizedActions','python','systemTools'):
            self.assertEqual(live[field],current[field])
        self.assertEqual((live['workflow']['path'],live['workflow']['job']),('.github/workflows/build-compiler.yml','fixture-freshness'))
        historical_code=historical_e08_code((root/'.github/scripts/test-data/e08-historical-code-9c.tar.gz').read_bytes())
        old_pins=[live['workflow'],live['inputs']['expectedRoles'],live['bootstrap'],live['caller'],*live['code'].values()]
        self.assertEqual(set(historical_code),{pin['path']for pin in old_pins})
        for pin in old_pins:
            raw=historical_code[pin['path']];self.assertEqual(len(raw),pin['bytes']);self.assertEqual(hashlib.sha256(raw).hexdigest(),pin['sha256'])
        for role in set(current['inputs'])-{'expectedRoles'}:self.assertEqual(live['inputs'][role],current['inputs'][role])
        live_roles=json.loads(historical_code[live['inputs']['expectedRoles']['path']])
        expected=dict(roles)
        for name in ('delegation.json','delegation.json.asc','expected-roles.json'):
            expected['.github/e08-fixture/'+name]=expected.pop('.github/source430-fixture/'+name)
        self.assertEqual(live_roles,expected);self.assertEqual(len(live_roles),130)
        self.assertEqual(live['semanticBridge']['profile'],'e08')
        self.assertEqual(live['semanticBridge']['purpose'],'RUST_PROGRAMS_BYTE_EQUALITY_ONLY')
        self.assertEqual(live['semanticBridge']['historicalOracleSource69'],current['source69SHA256'])
        self.assertEqual(live['semanticBridge']['currentCompilerSource69'],'e08eca55e8c772d47b15fb8e074dbcd69ed2039bb2178c53ebaa579a2b79a24a')

    def test_current_d2_subject_is_separate_and_whole_live_pinned(self):
        root=stage.ROOT;path=root/'.github/d2-fixture/delegation.json'
        self.assertTrue(path.is_file(),'the current D2 delegation must be present')
        live=json.loads(path.read_bytes());old=json.loads((root/'.github/e08-fixture/delegation.json').read_bytes())
        self.assertEqual(live['schema'],'root-delegated-d2-rust-programs-hydration-policy/v1')
        for field in ('events','purpose','qualifiedFor','notQualifiedFor','source69SHA256','key','authorizedActions','python','systemTools'):
            self.assertEqual(live[field],old[field])
        self.assertEqual((live['workflow']['path'],live['workflow']['job']),('.github/workflows/build-compiler.yml','fixture-freshness'))
        self.assertEqual(live['historyBridge']['schema'],'d2-history-domains/v1')
        self.assertEqual([p['path']for p in live['historyBridge']['authorities']],['.github/scripts/test-data/current75-historical-code-f12.tar.gz','tools/compact-rust-backend/tests/current-emission-history-v1/source-data.tar.gz','tools/compact-rust-backend/tests/current-emission-history-v1/source-data.json'])
        pins=[live['workflow'],live['inputs']['expectedRoles'],live['bootstrap'],live['caller'],*live['code'].values(),*live['historyBridge']['authorities']]
        historical=historical_d2_code((root/'.github/scripts/test-data/d2-historical-code-ff77.tar.gz').read_bytes())
        self.assertEqual((len(path.read_bytes()),hashlib.sha256(path.read_bytes()).hexdigest()),(15997,'d628221e27ed9ced4b66a4a399bc18f34667767cbd0a831f86c947305fa368e9'))
        for pin in pins:
            raw=historical[pin['path']]if pin['path']in historical else(root/pin['path']).read_bytes();self.assertEqual(len(raw),pin['bytes']);self.assertEqual(hashlib.sha256(raw).hexdigest(),pin['sha256'])
        self.assertIn(b'BEGIN PGP SIGNATURE',(root/'.github/d2-fixture/delegation.json.asc').read_bytes())
        oldroles=json.loads((root/old['inputs']['expectedRoles']['path']).read_bytes());expected=dict(oldroles)
        for name in ('delegation.json','delegation.json.asc','expected-roles.json'):
            expected['.github/d2-fixture/'+name]=expected.pop('.github/e08-fixture/'+name)
        helpers={'tools/compact-rust-backend/host_placement.py',
                 'tools/compact-rust-backend/fixture_output_audit.py',
                 'tools/compact-rust-backend/current_emission_history_bridge.py',
                 'tools/compact-rust-backend/test_current_emission_history_bridge.py',
                 '.github/scripts/test-data/current75-historical-code-f12.tar.gz',
                 'tools/compact-rust-backend/tests/current-emission-history-v1/source-data.tar.gz',
                 'tools/compact-rust-backend/tests/current-emission-history-v1/source-data.json'}
        expected.update(dict.fromkeys(helpers,'verifier'))
        roles=json.loads((root/live['inputs']['expectedRoles']['path']).read_bytes())
        self.assertEqual(roles,expected);self.assertEqual(len(roles),137)
        self.assertEqual(set(roles)-set(oldroles),helpers|set('.github/d2-fixture/'+n for n in ('delegation.json','delegation.json.asc','expected-roles.json')))
        self.assertEqual({k for k,v in roles.items()if v=='consumer'},{k for k,v in oldroles.items()if v=='consumer'})
        self.assertEqual(live['semanticBridge']['profile'],'d2')
        self.assertEqual(live['semanticBridge']['historicalOracleSource69'],old['source69SHA256'])
        self.assertEqual(live['semanticBridge']['predecessorCompilerSource69'],old['semanticBridge']['currentCompilerSource69'])
        self.assertEqual(live['semanticBridge']['currentCompilerSource69'],'d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f')
        for name in ('subject','signature'):
            pin=live['predecessor'][name];raw=(root/pin['path']).read_bytes()
            self.assertEqual(pin['path'],'.github/e08-fixture/delegation.json'+('.asc'if name=='signature'else''))
            self.assertEqual(len(raw),pin['bytes']);self.assertEqual(hashlib.sha256(raw).hexdigest(),pin['sha256'])

    def test_pr831_historical_transport_archive_refuses_mutation(self):
        raw=(HERE/'test-data/pr831-source430-static-transport.py.gz').read_bytes()
        self.assertEqual(len(historical_pr831_static_transport(raw)),16324)
        for changed in (raw[:-1],raw[:100]+bytes([raw[100]^1])+raw[101:]):
            with self.assertRaisesRegex(ValueError,'historical PR831 transport archive whole bytes differ'):
                historical_pr831_static_transport(changed)

    def test_pr831_subject_binds_exact_current_closed_source_and_keeps_old_domains(self):
        root=stage.ROOT;live=json.loads((root/'.github/pr831-cohort-fixture/delegation.json').read_bytes())
        old=json.loads((root/'.github/d2-fixture/delegation.json').read_bytes())
        self.assertEqual(live['schema'],'root-delegated-pr831-cohort-rust-programs-hydration-policy/v1')
        for field in ('events','purpose','qualifiedFor','notQualifiedFor','source69SHA256','key','authorizedActions','python','systemTools'):
            self.assertEqual(live[field],old[field])
        workflow=historical_pr831_workflow()
        self.assertEqual((len(workflow),hashlib.sha256(workflow).hexdigest()),(live['workflow']['bytes'],live['workflow']['sha256']))
        transport_path='.github/scripts/source430_static_transport.py'
        historical_transport=historical_pr831_static_transport()
        for pin in [live['bootstrap'],live['caller'],live['inputs']['expectedRoles'],*live['code'].values(),*live['historyBridge']['authorities']]:
            raw=historical_transport if pin['path']==transport_path else(root/pin['path']).read_bytes()
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(pin['bytes'],pin['sha256']))
        live_transport=(root/transport_path).read_bytes()
        self.assertNotEqual((len(live_transport),hashlib.sha256(live_transport).hexdigest()),
                            (live['code'][transport_path]['bytes'],live['code'][transport_path]['sha256']))
        self.assertEqual(live['historyBridge'],old['historyBridge'])
        bridge=live['semanticBridge'];self.assertEqual(bridge['profile'],'pr831-cohort-v1')
        self.assertEqual(bridge['currentCompilerSource69'],'352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc')
        self.assertEqual(bridge['predecessorCompilerSource69'],old['semanticBridge']['currentCompilerSource69'])
        self.assertEqual(bridge['historicalOracleSource69'],old['semanticBridge']['historicalOracleSource69'])
        for kind in ('subject','signature'):
            pin=live['predecessor'][kind];raw=(root/pin['path']).read_bytes()
            self.assertEqual(pin['path'],'.github/d2-fixture/delegation.json'+('.asc'if kind=='signature'else''))
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(pin['bytes'],pin['sha256']))
        roles=json.loads((root/live['inputs']['expectedRoles']['path']).read_bytes())
        oldroles=json.loads((root/old['inputs']['expectedRoles']['path']).read_bytes())
        additions={'.github/pr831-cohort-fixture/delegation.json','.github/pr831-cohort-fixture/delegation.json.asc',
            '.github/pr831-cohort-fixture/expected-roles.json','tools/compact-rust-backend/tests/pr831-cohort-v1/raw-data-review.json',
            'tools/compact-rust-backend/tests/pr831-cohort-v1/format-data-review.json'}
        reuse_additions = {'tools/compact-rust-backend/tests/current-readable-raw-v1/manifest.json',
            *{'tools/compact-rust-backend/tests/current-readable-raw-v2/' + n
              for n in ('manifest.json', 'capture-data.json', 'data-review.json')}}
        self.assertEqual(len(roles), 146)
        self.assertTrue(all(roles[n] == 'verifier' for n in reuse_additions))
        previous_roles = {n: r for n, r in roles.items() if n not in reuse_additions}
        self.assertEqual(len(previous_roles),142);self.assertEqual({n:r for n,r in previous_roles.items()if n not in additions},oldroles)
        reuse = live['currentCompilerReuse']
        self.assertEqual(reuse['previousSource69'], bridge['currentCompilerSource69'])
        self.assertEqual(reuse['currentSource69'], '8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c')
        for name in ('baseTable', 'currentTable', 'captureData', 'dataReview'):
            pin = reuse[name]
            raw = (root / pin['path']).read_bytes()
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (pin['bytes'], pin['sha256']))
        self.assertTrue(all(roles[n]=='verifier'for n in additions))
        # This is unsigned Source/data inspection, never GPGV or native admission.

    def test_historical_d2_code_archive_refuses_tampering(self):
        raw=(stage.ROOT/'.github/scripts/test-data/d2-historical-code-ff77.tar.gz').read_bytes()
        self.assertEqual(len(historical_d2_code(raw)),23)
        with self.assertRaisesRegex(ValueError,'whole bytes differ'):historical_d2_code(raw+b'extra')

    def test_historical_e08_code_whole_archive_refuses_tampering(self):
        raw=(stage.ROOT/'.github/scripts/test-data/e08-historical-code-9c.tar.gz').read_bytes()
        self.assertEqual(len(historical_e08_code(raw)),22)
        changed=bytearray(raw);changed[len(changed)//2]^=1
        with self.assertRaisesRegex(ValueError,'whole bytes differ'):historical_e08_code(bytes(changed))
        with self.assertRaises(ValueError):historical_e08_code(raw+b'extra')

    def test_actual_d2_receipt_predicates_accept_current_and_refuse_stale_or_unverified(self):
        import current_emission_history_bridge as readable_bridge
        workflow=historical_d2_code((stage.ROOT/'.github/scripts/test-data/d2-historical-code-ff77.tar.gz').read_bytes())['.github/workflows/build-compiler.yml'].decode()
        final=workflow.split('      - name: Check full75 current fixtures with independent native import context\n',1)[1].split('      - name:',1)[0]
        # Execute the ACTUAL workflow prefix through every receipt assertion, before fixture outputs/subprocess work.
        prefix=final.split("          import hashlib, json, os, pathlib, subprocess, sys\n",1)[1].split("          prefix='tools/compact-rust-backend/",1)[0]
        program="import hashlib, json, os, pathlib, subprocess, sys\n"+textwrap.dedent(prefix)
        context=dict(source_sha='a'*40,run_id='2')
        receipt=dict(schema='root-delegated-d2-hydration-caller-receipt/v1',scope='BYTE_INPUT_CONSISTENCY_ONLY',
            fixedProfile='d2',oraclePurpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',
            currentReadableRust75=readable_bridge.readable75_contract(),
            historicalOracleSource69='430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8',
            currentCompilerSource69='d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f',
            predecessorCompilerSource69='e08eca55e8c772d47b15fb8e074dbcd69ed2039bb2178c53ebaa579a2b79a24a',
            predecessorDelegation=dict(verificationMethod='GPGV_EXACT_PINNED_PUBLIC_KEYRING',fingerprint='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844',
                policySHA256='1c9b2713f2ef1758b1d470a466714033c7f851a3463683ac70e6e5c8950186ae',
                signatureSHA256='459032beb89ed644a93dba1e18ee4f8276817f3352e36b31c7b6b7f98f7db187',
                keySHA256='b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62'),
            context=context,qualified=False,source69Issued=False)
        with tempfile.TemporaryDirectory()as tmp:
            path=Path(tmp)/'current-source430-authority';path.mkdir()
            def run(value):
                (path/'caller-receipt.json').write_text(json.dumps(value))
                with mock.patch.dict(os.environ,dict(GITHUB_WORKSPACE=str(stage.ROOT),RUNNER_TEMP=tmp,CURRENT_IMPORT_CONTEXT=json.dumps(context)),clear=True):exec(compile(program,'actual-workflow-d2-receipt','exec'),{})
            run(receipt)
            mutations=[(('schema',),'root-delegated-e08-hydration-caller-receipt/v1'),(('fixedProfile',),'e08'),
                (('currentCompilerSource69',),receipt['predecessorCompilerSource69']),
                (('historicalOracleSource69',),receipt['currentCompilerSource69']),
                (('predecessorCompilerSource69',),receipt['currentCompilerSource69']),
                (('oraclePurpose',),'PROOF'),(('qualified',),True),(('source69Issued',),True),
                (('context',),{}),(('scope',),'NATIVE')]
            mutations += [(('predecessorDelegation',key),'unverified')for key in receipt['predecessorDelegation']]
            mutations += [(('currentReadableRust75','purpose'),'PROOF'),
                (('currentReadableRust75','manifest','sha256'),'0'*64),
                (('currentReadableRust75','archive','sha256'),'0'*64)]
            for keys,value in mutations:
                changed=copy.deepcopy(receipt);target=changed
                for key in keys[:-1]:target=target[key]
                target[keys[-1]]=value
                with self.subTest(keys=keys),self.assertRaises(AssertionError):run(changed)
            changed=copy.deepcopy(receipt);del changed['predecessorDelegation']
            with self.assertRaises(KeyError):run(changed)
            changed=copy.deepcopy(receipt);del changed['currentReadableRust75']
            with self.assertRaises(KeyError):run(changed)

    def test_actual_pr831_receipt_predicates_accept_current_and_refuse_stale_or_unverified(self):
        import current_emission_history_bridge as readable_bridge
        workflow=historical_pr831_workflow().decode()
        final=workflow.split('      - name: Check full75 current fixtures with independent native import context\n',1)[1].split('      - name:',1)[0]
        # Execute the ACTUAL workflow prefix through every receipt assertion, before fixture outputs/subprocess work.
        prefix=final.split("          import hashlib, json, os, pathlib, subprocess, sys\n",1)[1].split("          prefix='tools/compact-rust-backend/",1)[0]
        program="import hashlib, json, os, pathlib, subprocess, sys\n"+textwrap.dedent(prefix)
        context=dict(source_sha='a'*40,run_id='2')
        receipt=dict(schema='root-delegated-pr831-current-compiler-reuse-caller-receipt/v1',scope='BYTE_INPUT_CONSISTENCY_ONLY',
            fixedProfile='pr831-cohort-v1',oraclePurpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',
            currentReadableRust75=readable_bridge.readable75_contract(),
            historicalOracleSource69='430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8',
            currentCompilerSource69='8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c',
            predecessorCompilerSource69='352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc',
            currentCompilerReuseSHA256='456cef2c9766d6d36aa63dcb25f09d441f3d55a22fbc58158956bd8bddb4380f',
            predecessorDelegation=dict(verificationMethod='GPGV_EXACT_PINNED_PUBLIC_KEYRING',fingerprint='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844',
                policySHA256='d628221e27ed9ced4b66a4a399bc18f34667767cbd0a831f86c947305fa368e9',
                signatureSHA256='237cffc37f954f63f87a4d4da28942c90cb6155c255b3ce652a4264bef2e405f',
                keySHA256='b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62'),
            context=context,qualified=False,source69Issued=False)
        with tempfile.TemporaryDirectory()as tmp:
            path=Path(tmp)/'current-source430-authority';path.mkdir()
            def run(value):
                (path/'caller-receipt.json').write_text(json.dumps(value))
                with mock.patch.dict(os.environ,dict(GITHUB_WORKSPACE=str(stage.ROOT),RUNNER_TEMP=tmp,CURRENT_IMPORT_CONTEXT=json.dumps(context)),clear=True):exec(compile(program,'actual-workflow-d2-receipt','exec'),{})
            run(receipt)
            mutations=[(('schema',),'root-delegated-d2-hydration-caller-receipt/v1'),(('fixedProfile',),'d2'),(('schema',),'root-delegated-e08-hydration-caller-receipt/v1'),(('fixedProfile',),'e08'),
                (('currentCompilerSource69',),receipt['predecessorCompilerSource69']),
                (('historicalOracleSource69',),receipt['currentCompilerSource69']),
                (('predecessorCompilerSource69',),receipt['currentCompilerSource69']),
                (('oraclePurpose',),'PROOF'),(('qualified',),True),(('source69Issued',),True),
                (('context',),{}),(('scope',),'NATIVE')]
            mutations += [(('currentCompilerReuseSHA256',), '0'*64),
                (('schema',), 'root-delegated-pr831-cohort-hydration-caller-receipt/v1')]
            mutations += [(('predecessorDelegation',key),'unverified')for key in receipt['predecessorDelegation']]
            mutations += [(('currentReadableRust75','purpose'),'PROOF'),
                (('currentReadableRust75','manifest','sha256'),'0'*64),
                (('currentReadableRust75','archive','sha256'),'0'*64)]
            for keys,value in mutations:
                changed=copy.deepcopy(receipt);target=changed
                for key in keys[:-1]:target=target[key]
                target[keys[-1]]=value
                with self.subTest(keys=keys),self.assertRaises(AssertionError):run(changed)
            changed=copy.deepcopy(receipt);del changed['predecessorDelegation']
            with self.assertRaises(KeyError):run(changed)
            changed=copy.deepcopy(receipt);del changed['currentReadableRust75']
            with self.assertRaises(KeyError):run(changed)
            changed=copy.deepcopy(receipt);del changed['currentCompilerReuseSHA256']
            with self.assertRaises(KeyError):run(changed)

    def test_published_input_fetch_refuses_draft_and_preserves_partial_failure(self):
        workflow=(stage.ROOT/'.github/workflows/build-compiler.yml').read_text()
        job=workflow.split('  fixture-freshness:\n',1)[1].split('  compiler-tests:\n',1)[0]
        fetch=job.split('      - name: Fetch published Source430 byte inputs\n',1)[1].split('      - name:',1)[0]
        self.assertLess(job.index('Fetch published Source430 byte inputs'),job.index('Import current same-run compiler'))
        self.assertIn("release['draft'] is False",fetch)
        self.assertIn("release['id']==481338911",fetch)
        self.assertIn("row['digest']=='sha256:'+sha",fetch)
        self.assertIn("hashlib.file_digest(f,'sha256').hexdigest()==sha",fetch)
        self.assertIn("status='FAILED_NOT_A_HANDOFF'",fetch)
        self.assertIn('partialSHA256=partial_sha',fetch)
        self.assertIn('timeout=min(80,remaining)',fetch)
        self.assertIn('GODEBUG: http2client=0',fetch)
        self.assertNotIn('--retry',fetch)
        self.assertIn('if: always()',job)
        self.assertIn('current-source430-fetch-diagnostics/',job)

    def test_actual_fetch_draft_shortbody_and_timeout_refusals(self):
        workflow=(stage.ROOT/'.github/workflows/build-compiler.yml').read_text()
        code=workflow.split("          python3 - <<'PY_SOURCE430_FIXTURE_FETCH'\n",1)[1].split('          PY_SOURCE430_FIXTURE_FETCH',1)[0]
        code=textwrap.dedent(code)
        tree=ast.parse(code)
        files=ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='files'for t in n.targets)))
        public=dict(id=481338911,tag_name='ledger9-source430-ci-inputs-20261214',draft=False,
            assets=[dict(id=v[0],name=v[1],size=v[2],digest='sha256:'+v[3],state='uploaded')for v in files.values()])
        for kind in ('draft','shortbody','timeout'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory()as d:
                value=copy.deepcopy(public);value['draft']=kind=='draft'
                def fetch(argv,**kwargs):
                    if kind=='timeout':raise __import__('subprocess').TimeoutExpired(argv,1,stderr=b'observed timeout')
                    kwargs['stdout'].write(b'x');return __import__('subprocess').CompletedProcess(argv,0,stderr=b'')
                with mock.patch.dict(os.environ,dict(RUNNER_TEMP=d,GITHUB_REPOSITORY='betsudo/compact')), \
                    mock.patch('subprocess.check_output',return_value=json.dumps(value).encode()), \
                    mock.patch('subprocess.run',side_effect=fetch)as calls:
                    with self.assertRaises((AssertionError,__import__('subprocess').TimeoutExpired)):exec(compile(tree,'exact-workflow-fetch','exec'),{})
                diagnostic=json.loads((Path(d)/'current-source430-fetch-diagnostics/failure.json').read_bytes())
                self.assertEqual(diagnostic['status'],'FAILED_NOT_A_HANDOFF')
                self.assertEqual(calls.call_count,0 if kind=='draft' else 1)
                self.assertEqual(diagnostic['partialBytes'],1 if kind=='shortbody' else 0)
                if kind=='shortbody':self.assertEqual(diagnostic['partialSHA256'],hashlib.sha256(b'x').hexdigest())
                if kind=='timeout':self.assertEqual((Path(d)/'current-source430-fetch-diagnostics/fetch.stderr').read_bytes(),b'observed timeout')

    def test_final_native75_policy_joins_exact_source_python_and_archive_inputs(self):
        root=stage.ROOT
        historical=historical_current75_code((HERE/'test-data/current75-historical-code-f12.tar.gz').read_bytes())
        policy=json.loads((root/'.github/current75-corpus/delegation.json').read_text())
        for path in ('.github/current75-corpus/delegation.json','.github/current75-corpus/delegation.json.asc'):
            self.assertEqual((root/path).read_bytes(),historical[path])
        self.assertEqual(policy['schema'],'root-delegated-current75-hydration-policy/v1')
        self.assertEqual(policy['purpose'],'CURRENT75_BYTE_EQUALITY_INPUTS_HYDRATION_ONLY')
        self.assertEqual(policy['repository'],'betsudo/compact')
        self.assertEqual(policy['events'],['pull_request','schedule','workflow_dispatch'])
        self.assertEqual(policy['authorizedActions'],['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS'])
        self.assertEqual(policy['notQualifiedFor'],['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE'])
        self.assertEqual(policy['python']['executable']['path'],'/usr/bin/python3.14')
        self.assertEqual(policy['python']['executable']['sha256'],'be9a2a5eada8c89c1c399fdfb8397179e877c20d8db0739c802f726d4d0e69fd')
        self.assertEqual(policy['python']['platformTrust'],'ROOT_ADMITTED_NON_JOB_WRITABLE_ISOLATED_PYTHON_STDLIB_BOUNDARY')
        self.assertEqual(policy['python']['flags'],dict(isolated=1,noSite=1,ignoreEnvironment=1,noUserSite=1,safePath=True,bytecodeOff=True,optimize=0))
        def pinned(pin):
            raw=historical[pin['path']]if pin['path']in historical else(root/pin['path']).read_bytes()
            self.assertEqual(len(raw),pin['bytes']);self.assertEqual(hashlib.sha256(raw).hexdigest(),pin['sha256'])
        pinned(policy['caller']);pinned(policy['bootstrap'])
        workflow=policy['workflow'];self.assertEqual(workflow['path'],'.github/workflows/build-compiler.yml');self.assertEqual(workflow['job'],'fixture-freshness')
        # Frozen f70/8a delegation remains historical, not authority for this new workflow.
        self.assertEqual({key:workflow[key] for key in ('path','bytes','sha256')}, {'path': '.github/workflows/build-compiler.yml', 'bytes': 184151, 'sha256': '940a9fd27488eb8cdc049cd5a3f67c8df94319cef4abf780a20bfc93075b5d55'})
        tree=ast.parse(historical['.github/scripts/authorize_current_emission_corpus.py'])
        declaration=next(node for node in tree.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='CODE_PINS' for target in node.targets))
        self.assertEqual(policy['code'],ast.literal_eval(declaration.value));self.assertEqual(len(policy['code']),10)
        for pin in policy['code'].values():pinned(pin)
        expected=dict(channel='.github/current75-corpus/channel.json',index='.github/current75-corpus/index49.json',recipe='.github/current75-corpus/recipe.json',sidecar='.github/current75-corpus/fixtures.candidate.json',template='.github/current75-corpus/admission-template.json')
        self.assertEqual(set(policy['inputs']),set(expected)|{'qualification','signature'})
        for role,path in expected.items():self.assertEqual(policy['inputs'][role]['path'],path);pinned(policy['inputs'][role])
        with tarfile.open(root/'tools/compact-rust-backend/tests/current75-corpus.tar.gz','r:gz') as archive:
            for role,suffix in [('qualification','qualification.json'),('signature','qualification.json.asc')]:
                pin=policy['inputs'][role];self.assertEqual(pin['path'],'tools/compact-rust-backend/tests/current-emission-corpus-8a75/'+suffix)
                names=[row for row in archive.getmembers() if row.isfile() and row.name.endswith('/'+suffix)]
                self.assertEqual(len(names),1);raw=archive.extractfile(names[0]).read()
                self.assertEqual(len(raw),pin['bytes']);self.assertEqual(hashlib.sha256(raw).hexdigest(),pin['sha256'])
        self.assertIn(b'BEGIN PGP SIGNATURE',(root/'.github/current75-corpus/delegation.json.asc').read_bytes())
        # Source/data consistency is not signature authority or runtime hydration.
        master=(root/'tools/compact-rust-backend/current_emission_corpus_epoch_fixtures.json').read_bytes()
        self.assertEqual(len(master),85);self.assertEqual(json.loads(master)['entries'],[])

    def test_old_f70_8a_codepins_close_inner_transport_and_outer_entry_without_430_authority(self):
        root=stage.ROOT
        historical=historical_current75_code((HERE/'test-data/current75-historical-code-f12.tar.gz').read_bytes())
        def literal(path,name):
            tree=ast.parse(historical[path])
            row=next(n for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id==name for t in n.targets))
            return ast.literal_eval(row.value)
        caller='.github/scripts/authorize_current_emission_corpus.py'
        transport_path='.github/scripts/current_emission_corpus_transport.py'
        code=literal(caller,'CODE_PINS');entry=literal('.github/scripts/current75_native_entry.py','PINS')
        policy=json.loads((root/'.github/current75-corpus/delegation.json').read_bytes())
        self.assertEqual(entry,{**code,caller:policy['caller']});self.assertEqual(policy['code'],code)
        tree=ast.parse(historical[transport_path])
        guard=next(n for n in tree.body if isinstance(n,ast.For)and isinstance(n.target,ast.Tuple)
            and [t.id for t in n.target.elts]==['name','expected'])
        guards=dict(ast.literal_eval(guard.iter))
        self.assertEqual(set(guards),{'current_emission_payload.py','stage_current_emission_ci.py'})
        for name,expected in guards.items():
            path='.github/scripts/'+name;body=historical[path]
            self.assertEqual(hashlib.sha256(body).hexdigest(),expected)
            self.assertEqual(code[path],dict(path=path,bytes=len(body),sha256=expected))
        # Import executes the real inner guards, which an outer-table-only test missed.
        with tempfile.TemporaryDirectory()as directory:
            frozen=Path(directory)
            for path,body in historical.items():
                destination=frozen/path;destination.parent.mkdir(parents=True,exist_ok=True)
                destination.write_bytes(body);destination.chmod(0o444)
            checked=subprocess.run([sys.executable,'-I','-S','-B','-c',
                "import sys;sys.path.insert(0,sys.argv[1]);import current_emission_corpus_transport as actual;"
                "assert actual.epoch.SOURCE69==sys.argv[2];assert actual.PREFIX==sys.argv[3]",
                str(frozen/'.github/scripts'),policy['source69SHA256'],
                'tools/compact-rust-backend/tests/current-emission-corpus-8a75/'],
                cwd=frozen,capture_output=True,timeout=30)
            self.assertEqual(checked.returncode,0,checked.stderr.decode())
        self.assertNotIn('tools/compact-rust-backend/current_emission_source430_gate.py',entry)
        self.assertNotIn('tools/compact-rust-backend/source430_v2_evidence.py',entry)
        local={Path(p).stem for p in entry}
        # All module-level imports of the supported old lane stay inside its11-code closure.
        for path in entry:
            for node in ast.parse(historical[path]).body:
                imports=[n.name.split('.')[0]for n in node.names]if isinstance(node,ast.Import)else [node.module.split('.')[0]]if isinstance(node,ast.ImportFrom)and node.module else []
                for name in imports:
                    candidates=['.github/scripts/'+name+'.py','tools/compact-rust-backend/'+name+'.py']
                    if any(p in historical or(root/p).is_file()for p in candidates):self.assertIn(name,local)

    def test_historical_current75_code_whole_archive_refuses_tampering(self):
        raw=(HERE/'test-data/current75-historical-code-f12.tar.gz').read_bytes()
        self.assertEqual(len(historical_current75_code(raw)),14)
        for changed in (raw+b'\n',raw[:-1],b'not an archive'):
            with self.subTest(bytes=len(changed)),self.assertRaisesRegex(ValueError,'whole bytes'):
                historical_current75_code(changed)

    def test_actual_payload_shell_passes_an_absolute_archive_to_reader_boundary(self):
        workflow=(stage.ROOT/'.github/workflows/build-compiler.yml').read_text()
        step=workflow.split('      - name: Import reviewed public current75 data from trusted checkout\n',1)[1].split('      - name:',1)[0]
        shell=textwrap.dedent(step.split('        run: |\n',1)[1])
        # Execute the configured handoff. Only the importer main is replaced by
        # its real read_input/hash_input boundary; no synthetic payload is admitted.
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory).resolve();workspace=base/'workspace';temporary=base/'temp';tools=base/'tools'
            workspace.mkdir();temporary.mkdir();tools.mkdir()
            archive=workspace/stage.ARCHIVE;archive.parent.mkdir(parents=True);body=b'owned handoff bytes, not a payload archive\n';archive.write_bytes(body)
            (temporary/'current-source-control.json').write_text(json.dumps(dict(archiveSHA256=stage.digest(body))))
            python=tools/'python3'
            python.write_text('#!'+sys.executable+'\n'+textwrap.dedent(f"""
                import argparse,importlib.util,json,os,sys
                if sys.argv[1:2]==['-c']:
                    os.execv({sys.executable!r},[{sys.executable!r},*sys.argv[1:]])
                assert sys.argv[1:3]==['-B','.github/scripts/current_emission_payload.py']
                parser=argparse.ArgumentParser()
                for name in ('root','archive','archive-sha256'):parser.add_argument('--'+name,required=True)
                args=parser.parse_args(sys.argv[3:])
                spec=importlib.util.spec_from_file_location('handoff_payload',{str((HERE/'current_emission_payload.py').resolve())!r})
                owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)
                parent,fd,state=owner.read_input(args.archive,owner.MAX_ARCHIVE)
                try:
                    assert owner.hash_input(parent,fd,__import__('pathlib').Path(args.archive).name,state)==args.archive_sha256
                    print(json.dumps(dict(root=args.root,archive=args.archive,readerBoundaryPassed=True)))
                finally:os.close(fd);parent.close()
            """));python.chmod(0o755)
            env=dict(os.environ,GITHUB_WORKSPACE=str(workspace),RUNNER_TEMP=str(temporary),PATH=str(tools)+':'+os.environ['PATH'])
            actual=stage.subprocess.run(['bash','-e','-o','pipefail','-c',shell],cwd=workspace,env=env,capture_output=True,timeout=20)
            self.assertEqual(actual.returncode,0,actual.stderr)
            observed=json.loads((temporary/'current-payload-import.json').read_text())
            self.assertEqual(observed,dict(root=str(workspace),archive=str(archive),readerBoundaryPassed=True))
            broken=shell.replace('"$GITHUB_WORKSPACE/'+stage.ARCHIVE+'"',stage.ARCHIVE)
            self.assertNotEqual(broken,shell)
            refused=stage.subprocess.run(['bash','-e','-o','pipefail','-c',broken],cwd=workspace,env=env,capture_output=True,timeout=20)
            self.assertNotEqual(refused.returncode,0)
            self.assertIn(b'canonical Root',refused.stderr)
            self.assertEqual(archive.read_bytes(),body)

    def source_capture_fixture(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        base=Path(temporary.name).resolve();project=base/'project';project.mkdir();home=base/'home';home.mkdir()
        env={key:value for key,value in os.environ.items() if not key.startswith('GIT_')}
        env.update(HOME=str(home),XDG_CONFIG_HOME=str(home/'xdg'),GIT_CONFIG_GLOBAL='/dev/null',
            GIT_CONFIG_SYSTEM='/dev/null',GIT_CONFIG_NOSYSTEM='1')
        def write(path,body):
            target=project/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(body)
        for path in stage.gate.safe.COMPILER_PATHS:write(path,('owned synthetic '+path+'\n').encode())
        write('flake.lock',b'owned synthetic lock\n');archive=b'owned synthetic bytes; never extracted\n'
        write(stage.ARCHIVE,archive)
        write(stage.CHANNEL,json.dumps(dict(schema='compact-current-emission-payload-channel/v1',
            archive='current-emission-payload.tar.gz',index_sha256=stage.payload.INDEX_SHA256,
            files=stage.payload.ROW_COUNT,body_bytes=stage.payload.TOTAL_BYTES,
            archive_bytes=len(archive),archive_sha256=stage.digest(archive))).encode())
        def git(*args):
            return stage.subprocess.run(['git',*args],cwd=project,env=env,check=True,stdout=stage.subprocess.PIPE).stdout
        git('init','-q');git('add','.')
        git('-c','user.name=Synthetic','-c','user.email=synthetic@example.invalid','-c','commit.gpgsign=false','commit','-qm','owned source capture fixture')
        context=dict(repository='betsudo/compact',source_sha=git('rev-parse','HEAD').decode().strip(),
            system='x86_64-linux',run_id='1',run_attempt='1',producer_attempt='1',artifact_id='1')
        write(stage.gate.NIX_IMPORT,json.dumps(dict(context=context)).encode())
        write(stage.gate.NIX_FORWARDER,b'owned synthetic forwarder; never executed\n')
        root=stage.payload.Root(project);self.addCleanup(root.close)
        return root,context,env

    def test_actual_owned_git_capture_binds_current_source_tree_without_qualification(self):
        root,context,env=self.source_capture_fixture()
        with mock.patch.object(stage,'ROOT',root.path),mock.patch.dict(stage.os.environ,env,clear=True):
            result=stage.capture_source(root,context)
            capture=json.loads(root.read(stage.CAPTURE)[0])
            self.assertEqual(capture['sourceTree'],stage.git('rev-parse','HEAD^{tree}').decode().strip())
        self.assertEqual(capture['sourceTree'],stage.gate.committed_tree(context['source_sha'],capture['commitObject']))
        self.assertEqual(len(capture['compilerSource']),69);self.assertTrue(capture['trackedSourceClean'])
        self.assertFalse(capture['qualified']);self.assertFalse(result['qualified']);self.assertFalse(result['compilerExecuted'])
        self.assertEqual(result['capture']['sha256'],stage.digest(root.read(stage.CAPTURE)[0]))

    def test_dirty_or_foreign_checkout_cannot_issue_current_source_capture(self):
        for change in ('dirty','source'):
            with self.subTest(change=change):
                root,context,env=self.source_capture_fixture()
                if change=='dirty':(root.path/'compiler/rust-ir-passes.ss').write_bytes(b'dirty tracked Source\n')
                else:context=dict(context,source_sha='a'*40)
                with mock.patch.object(stage,'ROOT',root.path),mock.patch.dict(stage.os.environ,env,clear=True):
                    with self.assertRaises(ValueError):stage.capture_source(root,context)
                self.assertFalse((root.path/stage.CAPTURE).exists())

    def test_mismatched_observed_tree_is_not_a_self_declared_epoch(self):
        root,context,env=self.source_capture_fixture();real_git=stage.git
        def wrong_tree(*args):
            return b'a'*40+b'\n' if args==('rev-parse',context['source_sha']+'^{tree}') else real_git(*args)
        with mock.patch.object(stage,'ROOT',root.path),mock.patch.dict(stage.os.environ,env,clear=True),mock.patch.object(stage,'git',side_effect=wrong_tree):
            with self.assertRaises(ValueError):stage.capture_source(root,context)
        self.assertFalse((root.path/stage.CAPTURE).exists())

if __name__=='__main__':unittest.main()
