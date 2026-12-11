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
import copy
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
            'Capture clean actual compiler Source69 and independent context','Check modern213 original fixtures without fallback',
            'Check B4 original76 fixtures without fallback','Import reviewed public current75 data from trusted checkout',
            'Bind fresh Linux staging identity with unchanged historical audit','Check full75 current fixtures with independent native import context']
        positions=[job.index(label) for label in labels];self.assertEqual(positions,sorted(positions))
        self.assertIn('needs: [compiler-linux, compiler-linux-b4]',job)
        self.assertIn('--emit-current-emission-material',job);self.assertIn('--material compiler-b4',job)
        self.assertIn('--current-emission-compiler-import-context "$CURRENT_IMPORT_CONTEXT"',job)
        self.assertIn('--route modern',job);self.assertIn('--route b4',job)
        self.assertNotIn('--update',job);self.assertNotIn('continue-on-error',workflow)
        complete=workflow.split('  complete:\n',1)[1]
        self.assertIn('B4_PRODUCER_RESULT: ${{ needs.compiler-linux-b4.result }}',complete)
        self.assertIn('test "$B4_PRODUCER_RESULT" = success',complete)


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

if __name__=='__main__':unittest.main()
