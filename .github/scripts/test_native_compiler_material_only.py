# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Cheap route/service/ZIP controls. Never invoke GitHub, Nix or a compiler."""
import copy
import json
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('material_only', Path(__file__).with_name('native_compiler_material_only.py'))
owner = importlib.util.module_from_spec(spec); spec.loader.exec_module(owner)
ROOT = Path(__file__).resolve().parents[2]


class MaterialOnlyTests(unittest.TestCase):
    def environment(self):
        return dict(GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_SHA='a'*40, EXPECTED_SHA='a'*40,
                    GITHUB_REPOSITORY='betsudo/compact', GITHUB_RUN_ID='12', GITHUB_RUN_ATTEMPT='3',
                    ARTIFACT_ID='45', COMPILER_PRODUCER_ATTEMPT='2')

    def test_exact_manual_sha_and_numeric_attempt_authority(self):
        env = self.environment(); self.assertEqual(owner.request_environment(env)['system'], 'x86_64-linux')
        for key, value in [('GITHUB_EVENT_NAME','pull_request'), ('EXPECTED_SHA','b'*40),
                           ('GITHUB_SHA','main'), ('COMPILER_PRODUCER_ATTEMPT','4'),
                           ('ARTIFACT_ID','45/zip'), ('GITHUB_REPOSITORY','bad/path/extra')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                owner.request_environment(dict(env, **{key:value}))

    def test_service_binds_run_head_attempt_platform_and_digest(self):
        context = owner.request_environment(self.environment())
        value = dict(id=45, expired=False, workflow_run=dict(id=12,head_sha='a'*40),
                     name='compiler-12-2-x86_64-linux-'+'a'*40,digest='sha256:'+'b'*64,size_in_bytes=100)
        owner.validate_service(value, context)
        for patch in [dict(id=46), dict(expired=True), dict(workflow_run=dict(id=13,head_sha='a'*40)),
                      dict(workflow_run=dict(id=12,head_sha='c'*40)), dict(digest='unbound'),
                      dict(name=value['name'].replace('x86_64-linux','aarch64-darwin')),
                      dict(name=value['name'].replace('-12-2-','-12-3-')), dict(size_in_bytes=owner.MAX_ZIP+1)]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                owner.validate_service(dict(value, **patch), context)

    def test_exact_zip_roster_no_links_or_path_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'material.zip'
            with zipfile.ZipFile(path,'w') as archive:
                archive.writestr('manifest.json','{}'); archive.writestr('closure.nar-export',b'x')
            self.assertEqual(len(owner.inspect_zip(path)),2)
            with zipfile.ZipFile(path,'w') as archive:
                archive.writestr('../manifest.json','{}'); archive.writestr('closure.nar-export',b'x')
            with self.assertRaises(ValueError): owner.inspect_zip(path)
            with zipfile.ZipFile(path,'w') as archive:
                info=zipfile.ZipInfo('manifest.json'); info.create_system=3;info.external_attr=0o120777<<16
                archive.writestr(info,'target'); archive.writestr('closure.nar-export',b'x')
            with self.assertRaises(ValueError): owner.inspect_zip(path)

    def test_receipt_final_deadline_and_partial_raw_custody_stay_unqualified(self):
        with tempfile.TemporaryDirectory() as temporary:
            output=Path(temporary)
            (output/'service-artifact.stdout').write_bytes(b'{"partial":true}')
            (output/'artifact-zip.stdout').write_bytes(b'partial zip bytes')
            result=dict(status='FAILED',error='download interrupted',qualified=False,source69Issued=False)
            self.assertEqual(owner.seal_result(output,result,0,clock=lambda:1),'FAILED')
            stored=json.loads((output/'result.json').read_bytes())
            self.assertFalse(stored['qualified']);self.assertEqual(stored['error'],'download interrupted')
            self.assertEqual(stored['rawMaterial']['artifactZIP']['path'],'artifact-zip.stdout')
            self.assertEqual(stored['rawMaterial']['artifactZIP']['bytes'],17)
            self.assertEqual((output/'artifact-zip.stdout').read_bytes(),b'partial zip bytes')
            self.assertEqual(len(list(output.glob('artifact-zip.stdout'))),1)
            result=dict(status='NATIVE_COMPILER_MATERIAL_IMPORTED_NOT_QUALIFIED',error=None,qualified=False,source69Issued=False)
            self.assertEqual(owner.seal_result(output,result,0,clock=lambda:601),'FAILED')
            stored=json.loads((output/'result.json').read_bytes())
            self.assertFalse(stored['qualified']);self.assertIn('final receipt hashing',stored['error'])
            self.assertEqual((output/'artifact-zip.stdout').read_bytes(),b'partial zip bytes')
            with self.assertRaises(ValueError):
                owner.seal_result(output,dict(result,qualified=True),0,clock=lambda:1)

    def test_final_hash_failure_cannot_leave_a_pass_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            output=Path(temporary);(output/'artifact-zip.stdout').write_bytes(b'partial')
            result=dict(status='NATIVE_COMPILER_MATERIAL_IMPORTED_NOT_QUALIFIED',error=None,qualified=False,source69Issued=False)
            with patch.object(owner,'sha',side_effect=OSError('retained hash read failed')):
                self.assertEqual(owner.seal_result(output,result,0,clock=lambda:1),'FAILED')
            stored=json.loads((output/'result.json').read_bytes())
            self.assertFalse(stored['qualified']);self.assertIn('hash read failed',stored['error'])
            self.assertEqual((output/'artifact-zip.stdout').read_bytes(),b'partial')

    def test_fixed_workflow_graph_and_required_names(self):
        text=(ROOT/'.github/workflows/rust-backend-checks.yml').read_text()
        from test_native_captured_consumers import previous_workflow
        text=previous_workflow(text)
        self.assertIn("inputs.native_compiler_material_only == true && 'Material-only omitted / '",text)
        self.assertEqual(text.count("!(github.event_name == 'workflow_dispatch' && (inputs.current75_inventory_only == true || inputs.native_compiler_material_only == true || inputs.native_current75_observation_only == true))"),3)
        self.assertIn('needs: [checks, public-python]',text)
        self.assertIn('Rust AST / required',text)
        self.assertIn('Native compiler material only / authorization',text)
        self.assertIn('Public native x86 Python and tool inventory',text)
        self.assertEqual(text.count('inputs.current75_inventory_only != true && inputs.native_current75_observation_only != true }}'),2)
        self.assertIn("inputs.native_compiler_material_only == true && inputs.native_current75_observation_only != true }}",text)
        self.assertIn('uses: ./.github/workflows/compiler-producer.yml\n    with:\n      system: x86_64-linux\n      compiler-material: compiler\n      export-shell: false',text)
        self.assertIn('timeout-minutes: 15',text)
        self.assertLess(text.index('Check material-only route contracts'),text.index('  native-compiler-material-producer:'))
        self.assertIn('ARTIFACT_ID: ${{ needs.native-compiler-material-producer.outputs.artifact-id }}',text)
        self.assertIn('COMPILER_PRODUCER_ATTEMPT: ${{ needs.native-compiler-material-producer.outputs.producer-attempt }}',text)
        self.assertIn('test "$EXPECTED_SHA" = "$SOURCE_SHA"',text)
        producer=(ROOT/'.github/workflows/compiler-producer.yml').read_text()
        self.assertIn('timeout-minutes: 180',producer)
        # Reconstruct the exact preexisting graph to protect inventory authorization,
        # normal PR/default/push behavior, old steps/actions and unchanged required names.
        # Remove only the new observation domain first; retain the exact prior
        # material workflow hash, then run its unchanged inventory-graph inverse.
        run_name_line="run-name: ${{ github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && format('Native current75 observations + modern213 | {0} | attempt {1}', github.ref_name, github.run_attempt) || '' }}\n"
        self.assertEqual(text.count(run_name_line),1)
        self.assertIn('name: Rust Backend Checks\n'+run_name_line,text)
        prefix=text.replace(run_name_line,'',1).split('\n  native-current75-observation-authorization:',1)[0]
        added=prefix[prefix.index('      native_current75_observation_only:'):prefix.index('      expected_sha:')]
        prefix=prefix.replace(added,'',1)
        prefix=prefix.replace("'For explicit material or observation mode, exact workflow SHA; must equal github.sha'", "'For material-only mode, exact workflow SHA; must equal github.sha'",1)
        prefix=prefix.replace("${{ github.workflow }}-${{ github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && 'native-observation-' || '' }}", "${{ github.workflow }}-",1)
        prefix=prefix.replace('(inputs.current75_inventory_only == true || inputs.native_compiler_material_only == true || inputs.native_current75_observation_only == true)', '(inputs.current75_inventory_only == true || inputs.native_compiler_material_only == true)')
        prefix=prefix.replace(" || github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && 'Observation-only omitted / '",'')
        prefix=prefix.replace('inputs.current75_inventory_only == true && inputs.native_current75_observation_only != true }}', 'inputs.current75_inventory_only == true }}')
        prefix=prefix.replace('inputs.native_compiler_material_only == true && inputs.native_current75_observation_only != true }}', 'inputs.native_compiler_material_only == true }}')
        prefix=prefix.replace('inputs.current75_inventory_only != true && inputs.native_current75_observation_only != true }}', 'inputs.current75_inventory_only != true }}')
        from test_native_current75_observation import previous_pr828_readability
        prefix=previous_pr828_readability(prefix)
        import hashlib
        self.assertEqual(hashlib.sha256(prefix.encode()).hexdigest(),'99ed5b33308fa95ba9ac81798da2ec3b153a88d3082c819c96b235d3a66f18a2')
        prefix=prefix.split('\n  native-compiler-material-authorization:',1)[0]
        prefix=prefix.replace('# Normal jobs provide bounded Rust feedback; adoption proofs, wallet handoff\n# and release qualification remain in their existing full gates. The explicit\n# manual native route imports compiler material only, with qualified:false.','# Bounded Rust feedback only. Compiler regeneration, adoption proofs, wallet\n# handoff and release qualification remain in their existing full gates.')
        added=prefix[prefix.index('      native_compiler_material_only:'):prefix.index('  # No path filters:')]
        prefix=prefix.replace(added,'')
        old="github.event_name == 'workflow_dispatch' && inputs.current75_inventory_only == true"
        prefix=prefix.replace("github.event_name == 'workflow_dispatch' && (inputs.current75_inventory_only == true || inputs.native_compiler_material_only == true)",old)
        prefix=prefix.replace(" || github.event_name == 'workflow_dispatch' && inputs.native_compiler_material_only == true && 'Material-only omitted / '",'')
        prefix=prefix.replace(" || github.event_name == 'workflow_dispatch' && inputs.native_compiler_material_only == true && 'compiler-material-'",'')
        import hashlib
        self.assertEqual(hashlib.sha256(prefix.encode()).hexdigest(),'53b76983930cd5c3fb7a8d119c7668566ace1c43c0a6751533f67d0eb41d2f4c')


if __name__ == '__main__':
    unittest.main()
