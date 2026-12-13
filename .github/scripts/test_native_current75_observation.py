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

"""Cheap fixed native-route controls; no compiler/Nix/service/dispatch work."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import native_current75_observation as owner


class NativeObservationControls(unittest.TestCase):
    def test_explicit_mode_exact_sha_and_same_run_identity(self):
        env=dict(GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_SHA='a'*40,EXPECTED_SHA='a'*40,
                 GITHUB_REPOSITORY='betsudo/compact',GITHUB_RUN_ID='12',GITHUB_RUN_ATTEMPT='2',
                 NATIVE_CURRENT75_OBSERVATION_ONLY='true',NATIVE_COMPILER_MATERIAL_ONLY='false',CURRENT75_INVENTORY_ONLY='false')
        self.assertEqual(owner.context(env)['system'],'x86_64-linux')
        owner.phase_finished(120,'bootstrap120',clock=lambda:119.9)
        for end,label in [(120,'bootstrap120'),(600,'observations600'),(600,'modern213600')]:
            with self.subTest(phase=label),self.assertRaises(ValueError):owner.phase_finished(end,label,clock=lambda:end)
        for change in [dict(GITHUB_EVENT_NAME='pull_request'),dict(EXPECTED_SHA='b'*40),dict(NATIVE_CURRENT75_OBSERVATION_ONLY='false'),dict(NATIVE_COMPILER_MATERIAL_ONLY='true'),dict(CURRENT75_INVENTORY_ONLY='true'),dict(GITHUB_RUN_ID='0'),dict(GITHUB_REPOSITORY='../x')]:
            with self.subTest(change=change),self.assertRaises(ValueError):owner.context(dict(env,**change))

    def test_full_policy_profile_source_and_program_domain(self):
        raw=(Path(__file__).parent/'native_current75_observation.json').read_bytes();value=json.loads(raw)
        self.assertEqual(owner.digest(raw),owner.POLICY_SHA256)
        self.assertEqual(len(owner.policy_rows(value)),75)
        for kind in ['source','profile','ordinal','program','unknown']:
            bad=copy.deepcopy(value)
            if kind=='source':bad['cases'][0]['current']='../outside.compact'
            if kind=='profile':bad['cases'][0]['frontendFlags']=['--target','typescript']
            if kind=='ordinal':bad['cases'][0]['ordinal']=1
            if kind=='program':bad['cases'][0]['programNames']=['program-0.json']
            if kind=='unknown':bad['cases'][0]['command']='shell'
            with self.subTest(kind=kind),self.assertRaises(ValueError):owner.policy_rows(bad)

    def test_whole_raw_pair_and_capability_refusal_barrier(self):
        keys=('name','proof_required','recorded','observed_call','recording_status','recording_unavailable','observed_call_unavailable')
        cap=dict(zip(keys,('run',True,False,False,'unavailable',{'code':'old-refusal'}, {'code':'old-observed-refusal'})))
        case=dict(capabilities=[cap],programNames=[],zkirNames=['run.zkir'])
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve(strict=True);sdk=root/'sdk';raw=root/'raw'
            formatter=root/'rustfmt';formatter.write_bytes(b'actual formatter');formatter.chmod(0o755)
            self.assertEqual(owner.formatter_command('/fixed/rustup'),['/fixed/rustup','which','--toolchain','1.99.0','rustfmt'])
            self.assertEqual(owner.formatter_path(str(formatter).encode()),formatter)
            alias=root/'rustfmt-shim';alias.symlink_to(formatter)
            with self.assertRaises(ValueError):owner.formatter_path(str(alias).encode())
            alias.unlink()
            for path in [sdk,raw]:
                (path/'contract').mkdir(parents=True)
                for name in ['compact-rust-ir.json','compact-rust-origins.raw.json']:(path/'contract'/name).write_bytes(b'{"whole":"unchanged"}')
            (sdk/'contract/rust-capabilities.json').write_text(json.dumps(dict(schema_version=3,circuits=[cap])))
            (sdk/'run.zkir').write_text('unchanged')
            self.assertTrue(owner.check_pair(case,sdk,raw)['wholeIRPair'])
            (raw/'contract/compact-rust-ir.json').write_bytes(b'{ "whole":"unchanged"}')
            with self.assertRaises(ValueError):owner.check_pair(case,sdk,raw)
            (raw/'contract/compact-rust-ir.json').write_bytes(b'{"whole":"unchanged"}')
            (sdk/'contract/checked-programs').mkdir();(sdk/'contract/checked-programs/program-0.json').write_text('{}')
            with self.assertRaises(ValueError):owner.check_pair(case,sdk,raw)
            (sdk/'contract/checked-programs/program-0.json').unlink()
            altered=dict(cap,recording_unavailable=None)
            (sdk/'contract/rust-capabilities.json').write_text(json.dumps(dict(schema_version=3,circuits=[altered])))
            with self.assertRaises(ValueError):owner.check_pair(case,sdk,raw)

    def test_final_deadline_free_floor_and_hash_failure_preserve_raw_failed(self):
        with tempfile.TemporaryDirectory()as d:
            out=Path(d);(out/'partial.stderr').write_bytes(b'original failure bytes')
            base=dict(status='NATIVE_CURRENT75_OBSERVATIONS_AND_MODERN213_PASSED_NOT_ADMITTED',error=None,qualified=False,source69Issued=False)
            for name,clock,free in [('deadline',lambda:1321,lambda:51*1024**3),('floor',lambda:1,lambda:49*1024**3)]:
                with self.subTest(name=name):
                    result=dict(base);self.assertEqual(owner.seal_result(out,result,0,clock=clock,free=free),'FAILED')
                    self.assertEqual(json.loads((out/'result.json').read_bytes())['status'],'FAILED')
                    self.assertEqual((out/'partial.stderr').read_bytes(),b'original failure bytes')
            with patch.object(owner,'digest',side_effect=OSError('retained hash failed')):
                self.assertEqual(owner.seal_result(out,dict(base),0,clock=lambda:1,free=lambda:51*1024**3),'FAILED')
            with self.assertRaises(ValueError):owner.seal_result(out,dict(base,qualified=True),0)

    def test_output_namespace_alias_and_final_cap_are_refusals(self):
        with tempfile.TemporaryDirectory()as d:
            out=Path(d);(out/'regular').write_bytes(b'kept')
            (out/'alias').symlink_to('regular')
            with self.assertRaises(ValueError):owner.tree_rows(out)
            (out/'alias').unlink()
            base=dict(status='NATIVE_CURRENT75_OBSERVATIONS_AND_MODERN213_PASSED_NOT_ADMITTED',error=None,qualified=False,source69Issued=False)
            with patch.object(owner,'MAX_OUTPUT',1):
                self.assertEqual(owner.seal_result(out,base,0,clock=lambda:1,free=lambda:51*1024**3),'FAILED')
            self.assertEqual((out/'regular').read_bytes(),b'kept')

    def test_registered_workflow_fixed_producer_cheap_controls_and_old_names(self):
        workflow=(Path(__file__).resolve().parents[1]/'workflows/rust-backend-checks.yml').read_text()
        auth=workflow.split('  native-current75-observation-authorization:\n',1)[1].split('  native-current75-observation-producer:\n',1)[0]
        producer=workflow.split('  native-current75-observation-producer:\n',1)[1].split('  native-current75-observation-consumer:\n',1)[0]
        self.assertIn('test_native_current75_observation.py',auth);self.assertIn('native_current75_observation.py authorize',auth)
        self.assertIn('needs: [native-current75-observation-authorization]',producer)
        for fixed in ['system: x86_64-linux','compiler-material: compiler','export-shell: false']:self.assertIn(fixed,producer)
        self.assertNotIn('inputs.system',producer);self.assertNotIn('inputs.command',workflow)
        self.assertIn('Observation-only omitted / ',workflow);self.assertIn("'native-observation-'",workflow)
        self.assertIn('Rust AST / required',workflow);self.assertIn('Native compiler material only / authorization',workflow)
        self.assertIn('needs.native-current75-observation-producer.outputs.producer-attempt',workflow)
        self.assertNotIn('gh workflow run',workflow)


if __name__=='__main__':unittest.main()
