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
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tarfile
import tempfile
import sys
import textwrap
import unittest
from unittest import mock

HERE=Path(__file__).parent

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

    def test_actual_fixed_routes_cover_original289_without_overlap_or_basename(self):
        value=json.loads(routes.ROUTES.read_text());selected=routes.validated_routes(value)
        self.assertEqual((len(selected['b4']),len(selected['modern'])),(76,213))
        overlap=copy.deepcopy(value);overlap['routes']['modern'][0]=overlap['routes']['b4'][0]
        basename=copy.deepcopy(value);basename['routes']['b4'][0]=Path(basename['routes']['b4'][0]).name
        for altered in (overlap,basename):
            with self.assertRaises(ValueError):routes.validated_routes(altered)

    def test_workflow_imports_before_overlay_and_keeps_three_explicit_lanes(self):
        workflow=(stage.ROOT/'.github/workflows/build-compiler.yml').read_text()
        job=workflow.split('  fixture-freshness:\n',1)[1].split('  compiler-tests:\n',1)[0]
        labels=['Import current same-run compiler before payload overlay','Import B4 same-run compiler before payload overlay',
            'Capture clean actual compiler Source69 and independent context',
            'Check four stateful carrier compiler regressions with current same-run pair','Check modern213 original fixtures without fallback',
            'Check B4 original76 fixtures without fallback','Import reviewed public current75 data from trusted checkout',
            'Bind fresh Linux staging identity with unchanged historical audit',
            'Import and externally authorize the reviewed current75 corpus','Check full75 current fixtures with independent native import context']
        positions=[job.index(label) for label in labels];self.assertEqual(positions,sorted(positions))
        self.assertIn('needs: [compiler-linux, compiler-linux-b4]',job)
        self.assertIn('--emit-current-emission-material',job);self.assertIn('--material compiler-b4',job)
        self.assertIn('--current-emission-compiler-import-context "$CURRENT_IMPORT_CONTEXT"',job)
        self.assertIn('--route modern',job);self.assertIn('--route b4',job)
        self.assertNotIn('--update',job);self.assertNotIn('continue-on-error',workflow)
        complete=workflow.split('  complete:\n',1)[1]
        self.assertIn('B4_PRODUCER_RESULT: ${{ needs.compiler-linux-b4.result }}',complete)
        self.assertIn('test "$B4_PRODUCER_RESULT" = success',complete)


    def test_native75_activation_uses_separate_closed_entries_and_explicit_final_lane(self):
        workflow=(stage.ROOT/'.github/workflows/build-compiler.yml').read_text()
        job=workflow.split('  fixture-freshness:\n',1)[1].split('  compiler-tests:\n',1)[0]
        activation=job.split('      - name: Import and externally authorize the reviewed current75 corpus\n',1)[1].split('      - name:',1)[0]
        final=job.split('      - name: Check full75 current fixtures with independent native import context\n',1)[1].split('      - name:',1)[0]
        self.assertIn("CURRENT75_NATIVE_PYTHON: '/usr/bin/python3.14'",activation)
        self.assertIn('set -euo pipefail',activation)
        self.assertIn(': "${CURRENT75_NATIVE_PYTHON:?',activation)
        self.assertIn('"$CURRENT75_NATIVE_PYTHON" -I -S -B "$entry" authorize',activation)
        self.assertIn('"$CURRENT75_NATIVE_PYTHON" -I -S -B "$entry" hydrate',activation)
        self.assertLess(activation.index('current_emission_corpus_transport.py" unpack'),activation.index('"$entry" authorize'))
        self.assertLess(activation.index('"$entry" authorize'),activation.index('"$entry" hydrate'))
        self.assertIn('--policy .github/current75-corpus/delegation.json',activation)
        self.assertIn('--policy-signature .github/current75-corpus/delegation.json.asc',activation)
        self.assertIn('--launch-policy .github/current75-corpus/delegation.json',activation)
        self.assertIn('--launch-policy-signature .github/current75-corpus/delegation.json.asc',activation)
        self.assertIn('["authorization"]["sha256"]',activation)
        self.assertIn('--authorization "$RUNNER_TEMP/current75-corpus-authority/authorization.json"',activation)
        self.assertIn('--authorization-sha256 "$auth_sha"',activation)
        self.assertNotIn('--preview',activation);self.assertNotIn('continue-on-error',job)
        self.assertIn('--current-emission-schema corpus-epoch-v1',final)
        self.assertIn('--current-emission-admission tools/compact-rust-backend/tests/current-emission-corpus-8a75/admission.json',final)
        self.assertIn('--current-emission-reproduction-admission tools/compact-rust-backend/tests/current-emission-corpus-8a75/reproduction.json',final)
        self.assertEqual(final.count('current-corpus-hydrate.json'),2)
        self.assertIn('--current-emission-compiler-import-context "$CURRENT_IMPORT_CONTEXT"',final)
        self.assertEqual(job.count('check_fixture_outputs.py'),1)
        self.assertNotIn('--only',final);self.assertNotIn('--update',final)

    def test_final_native75_policy_joins_exact_source_python_and_archive_inputs(self):
        root=stage.ROOT
        policy=json.loads((root/'.github/current75-corpus/delegation.json').read_text())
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
            raw=(root/pin['path']).read_bytes()
            self.assertEqual(len(raw),pin['bytes']);self.assertEqual(hashlib.sha256(raw).hexdigest(),pin['sha256'])
        pinned(policy['caller']);pinned(policy['bootstrap'])
        workflow=policy['workflow'];self.assertEqual(workflow['path'],'.github/workflows/build-compiler.yml');self.assertEqual(workflow['job'],'fixture-freshness')
        pinned({key:workflow[key] for key in ('path','bytes','sha256')})
        tree=ast.parse((root/'.github/scripts/authorize_current_emission_corpus.py').read_bytes())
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
        def literal(path,name):
            tree=ast.parse((root/path).read_bytes())
            row=next(n for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id==name for t in n.targets))
            return ast.literal_eval(row.value)
        caller='.github/scripts/authorize_current_emission_corpus.py'
        transport_path='.github/scripts/current_emission_corpus_transport.py'
        code=literal(caller,'CODE_PINS');entry=literal('.github/scripts/current75_native_entry.py','PINS')
        policy=json.loads((root/'.github/current75-corpus/delegation.json').read_bytes())
        self.assertEqual(entry,{**code,caller:policy['caller']});self.assertEqual(policy['code'],code)
        tree=ast.parse((root/transport_path).read_bytes())
        guard=next(n for n in tree.body if isinstance(n,ast.For)and isinstance(n.target,ast.Tuple)
            and [t.id for t in n.target.elts]==['name','expected'])
        guards=dict(ast.literal_eval(guard.iter))
        self.assertEqual(set(guards),{'current_emission_payload.py','stage_current_emission_ci.py'})
        for name,expected in guards.items():
            path='.github/scripts/'+name;body=(root/path).read_bytes()
            self.assertEqual(hashlib.sha256(body).hexdigest(),expected)
            self.assertEqual(code[path],dict(path=path,bytes=len(body),sha256=expected))
        # Import executes the real inner guards, which an outer-table-only test missed.
        actual=load('current_emission_corpus_transport')
        self.assertEqual(actual.epoch.SOURCE69,policy['source69SHA256'])
        self.assertEqual(actual.PREFIX,'tools/compact-rust-backend/tests/current-emission-corpus-8a75/')
        self.assertNotIn('tools/compact-rust-backend/current_emission_source430_gate.py',entry)
        self.assertNotIn('tools/compact-rust-backend/source430_v2_evidence.py',entry)
        local={Path(p).stem for p in entry}
        # All module-level imports of the supported old lane stay inside its11-code closure.
        for path in entry:
            for node in ast.parse((root/path).read_bytes()).body:
                imports=[n.name.split('.')[0]for n in node.names]if isinstance(node,ast.Import)else [node.module.split('.')[0]]if isinstance(node,ast.ImportFrom)and node.module else []
                for name in imports:
                    candidates=[root/'.github/scripts'/(name+'.py'),root/'tools/compact-rust-backend'/(name+'.py')]
                    if any(p.is_file()for p in candidates):self.assertIn(name,local)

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
