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

    def test_genuine_failed_case00_optional_omission_preserves_required_and_gap_refusals(self):
        fixture=Path(__file__).parent/'test-data/native-current75-failed-case00-rust-capabilities.json'
        genuine=fixture.read_bytes()
        self.assertEqual(owner.digest(genuine),'5c0a658974e1ab51c57564f76bed09f6faa70198cc61b8808a64bdc358760a98')
        cap=json.loads(genuine);case=json.loads((Path(__file__).parent/'native_current75_observation.json').read_bytes())['cases'][0]
        self.assertEqual(case['ordinal'],0)
        self.assertNotIn('recording_unavailable',cap['circuits'][0]);self.assertNotIn('observed_call_unavailable',cap['circuits'][0])
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve(strict=True);sdk=root/'sdk';raw=root/'raw'
            for path in [sdk,raw]:
                (path/'contract').mkdir(parents=True)
                for name in ['compact-rust-ir.json','compact-rust-origins.raw.json']:(path/'contract'/name).write_bytes(b'{"unit-pair":"unrelated whole-byte barrier"}')
            (sdk/'test.zkir').write_text('unit fixture, not a compiler result')
            target=sdk/'contract/rust-capabilities.json';target.write_bytes(genuine)
            self.assertTrue(owner.check_pair(case,sdk,raw)['wholeIRPair'])
            for key in ['name','proof_required','recorded','observed_call','recording_status']:
                bad=copy.deepcopy(cap);del bad['circuits'][0][key];target.write_text(json.dumps(bad))
                with self.subTest(missing_required=key),self.assertRaises(KeyError):owner.check_pair(case,sdk,raw)
            for key in ['recording_unavailable','observed_call_unavailable']:
                bad=copy.deepcopy(cap);bad['circuits'][0][key]={'code':'unexpected real gap','ir_node':'Expr::Unit','path':'return','detail':'must not be discarded'};target.write_text(json.dumps(bad))
                with self.subTest(injected_gap=key),self.assertRaises(ValueError):owner.check_pair(case,sdk,raw)
            bad=copy.deepcopy(cap);bad['schema_version']=4;target.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):owner.check_pair(case,sdk,raw)

    def test_genuine_case03_unique_name_comparison_preserves_all_refusal_laws_and_raw_order(self):
        fixture=Path(__file__).parent/'test-data/native-current75-failed-case03-rust-capabilities.json'
        genuine=fixture.read_bytes()
        self.assertEqual(owner.digest(genuine),'db0dffd82838fe11818988cd4e2d300f4180f67b75ec5ee17b18417ef76da1eb')
        cap=json.loads(genuine);case=json.loads((Path(__file__).parent/'native_current75_observation.json').read_bytes())['cases'][3]
        actual_names=[row['name'] for row in cap['circuits']]
        self.assertEqual(len(actual_names),16);self.assertEqual(len(set(actual_names)),16)
        self.assertNotEqual(actual_names,[row['name'] for row in case['capabilities']])
        self.assertEqual(sorted(actual_names),[row['name'] for row in case['capabilities']])
        with tempfile.TemporaryDirectory()as d:
            root=Path(d).resolve(strict=True);sdk=root/'sdk';raw=root/'raw'
            # Unit scaffolding only: the genuine full SDK/raw pair stays in the failed replay evidence.
            for path in [sdk,raw]:
                (path/'contract').mkdir(parents=True)
                for name in ['compact-rust-ir.json','compact-rust-origins.raw.json']:(path/'contract'/name).write_bytes(b'{"unit-pair":"unchanged ordering barrier"}')
            for name in case['zkirNames']:(sdk/name).write_bytes(b'unit roster scaffold, not compiler output')
            target=sdk/'contract/rust-capabilities.json';target.write_bytes(genuine)
            before=copy.deepcopy(case)
            checked=owner.check_pair(case,sdk,raw)
            self.assertEqual(checked['capabilities'],cap['circuits']);self.assertEqual(target.read_bytes(),genuine);self.assertEqual(case,before)
            reversed_cap=copy.deepcopy(cap);reversed_cap['circuits'].reverse();target.write_text(json.dumps(reversed_cap))
            reversed_bytes=target.read_bytes();self.assertEqual(owner.check_pair(case,sdk,raw)['capabilities'],reversed_cap['circuits']);self.assertEqual(target.read_bytes(),reversed_bytes)
            reversed_policy=copy.deepcopy(case);reversed_policy['capabilities'].reverse()
            self.assertTrue(owner.check_pair(reversed_policy,sdk,raw)['wholeIRPair']);self.assertEqual(reversed_policy['capabilities'],list(reversed(case['capabilities'])))
            for side in ['actual','policy']:
                for mutation in ['duplicate','missing','extra','empty','nonstring']:
                    bad=copy.deepcopy(cap);expected=copy.deepcopy(case)
                    rows=bad['circuits'] if side=='actual' else expected['capabilities']
                    if mutation=='duplicate':rows.append(copy.deepcopy(rows[0]))
                    elif mutation=='missing':rows.pop()
                    elif mutation=='extra':rows.append(dict(rows[0],name='unexpectedExport'))
                    elif mutation=='empty':rows[0]['name']=''
                    else:rows[0]['name']=1
                    target.write_text(json.dumps(bad))
                    with self.subTest(side=side,mutation=mutation),self.assertRaises(ValueError):owner.check_pair(expected,sdk,raw)
            for side in ['actual','policy']:
                for key in ['proof_required','recorded','observed_call','recording_status','recording_unavailable','observed_call_unavailable']:
                    bad=copy.deepcopy(cap);expected=copy.deepcopy(case)
                    rows=bad['circuits'] if side=='actual' else expected['capabilities']
                    row=next(row for row in rows if row['name']==actual_names[0])
                    row[key]=False if key in ['proof_required','recorded','observed_call'] else 'unavailable' if key=='recording_status' else {'code':'unexpected-gap','ir_node':'Expr::Unit','path':'return','detail':'must remain exact'}
                    target.write_text(json.dumps(bad))
                    with self.subTest(side=side,changed_law=key),self.assertRaises(ValueError):owner.check_pair(expected,sdk,raw)
            target.write_bytes(genuine);self.assertEqual(owner.check_pair(case,sdk,raw)['capabilities'],cap['circuits']);self.assertEqual(target.read_bytes(),genuine)

    def test_retention_whitelist_keeps_indexed_hidden_files_and_excludes_duplicate_nar(self):
        workflow=(Path(__file__).resolve().parents[1]/'workflows/rust-backend-checks.yml').read_text()
        retain=workflow.split('      - name: Retain raw native observation receipts and any failure\n',1)[1]
        self.assertIn('include-hidden-files: true',retain)
        self.assertIn('path: |\n            ${{ runner.temp }}/native-current75-observation/material/\n            ${{ runner.temp }}/native-current75-observation/observations/\n',retain)
        self.assertNotIn('path: ${{ runner.temp }}/native-current75-observation/\n',retain)
        self.assertNotIn('material-nix-import',retain);self.assertNotIn('github.workspace',retain)
        with tempfile.TemporaryDirectory()as d:
            root=Path(d)
            files=['material/artifact-zip.stdout','observations/source-inputs/.github/scripts/native_current75_observation.py','observations/sdk/.fixture-00.compactc.lock','material-nix-import/closure.nar-export']
            for name in files:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'' if name.endswith('.lock')else b'kept')
            selected={prefix+'/'+r['path']:r['bytes'] for prefix in ['material','observations']for r in owner.tree_rows(root/prefix)}
            self.assertIn(files[0],selected);self.assertIn(files[1],selected);self.assertEqual(selected[files[2]],0);self.assertNotIn(files[3],selected)

    def test_shared_observations_keep_reached_prefix_on_pair_failure(self):
        cases=[dict(ordinal=i,current='case-%d.compact'%i,frontendFlags=[])for i in range(2)]
        observed=[];calls=[];saved=[]
        def run(label,argv,seconds,end):calls.append((label,argv))
        def save(name,value):saved.append((name,list(value)))
        with tempfile.TemporaryDirectory()as d,patch.object(owner,'check_pair',side_effect=[{'wholeIRPair':True},ValueError('pair1 refusal')]):
            with self.assertRaisesRegex(ValueError,'pair1 refusal'):
                owner.observe_current75(cases,Path(d),Path('/fixed/compactc'),'/fixed/scheme',run,save,10**20,observed,[])
        self.assertEqual([x['ordinal']for x in observed],[0]);self.assertEqual(len(calls),4)
        self.assertEqual(saved[0][0],'current75.json');self.assertEqual(saved[0][1],observed)
        self.assertEqual(calls[0][1][1:5],['--target','rust','--skip-zk','--feature-zkir-v3'])
    def test_shared_complete75_uses_explicit_same_mutable_steps(self):
        cases=[dict(ordinal=i,current='case-%d.compact'%i,frontendFlags=[])for i in range(75)]
        observed=[];steps=[]
        def run(label,argv,seconds,end):steps.append(dict(label=label))
        with tempfile.TemporaryDirectory()as d,patch.object(owner,'check_pair',return_value={'wholeIRPair':True}):
            owner.observe_current75(cases,Path(d),Path('/fixed/compactc'),'/fixed/scheme',run,lambda *a:None,10**20,observed,steps)
        self.assertEqual([x['ordinal']for x in observed],list(range(75)));self.assertEqual(len(steps),150)
        self.assertEqual([s['label']for s in steps[:2]],['sdk-00','raw-00'])

    def test_shared_modern_scope_uses_original_owner_and_exact_accounting(self):
        with tempfile.TemporaryDirectory()as d:
            out=Path(d);stdout=out/'owner.stdout';stdout.write_bytes(b'Checked 213 fixtures; 0 stale; 0 failed\n');env={};calls=[]
            def run(label,argv,seconds,end):calls.append((label,argv,seconds));return stdout
            owner.check_modern213(out,env,'/fixed/package','/fixed/package/bin/compactc-scheme',run,10**20)
            self.assertEqual(calls[0][0],'modern213');self.assertEqual(calls[0][1][-4:],['--route','modern','--package','/fixed/package']);self.assertEqual(calls[0][2],600)
            self.assertEqual(env['COMPACTC'],'/fixed/package/bin/compactc')
            stdout.write_bytes(b'Checked 212 fixtures; 0 stale; 0 failed\n')
            # New independent output directory: the original exclusive tmp mkdir stays strict.
            (out/'modern-tmp').rmdir()
            with self.assertRaises(ValueError):owner.check_modern213(out,env,'/fixed/package','/fixed/package/bin/compactc-scheme',run,10**20)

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
