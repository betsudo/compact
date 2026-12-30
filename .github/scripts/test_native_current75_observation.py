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
import ast
import copy
import hashlib
import itertools
import os
import re
import stat
import textwrap
import zipfile
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import native_current75_observation as owner


def previous_pr841_zkir_runtime_material(text):
    """Invert only the bounded public material route for historical graph laws."""
    marker = '  pr841-zkir-runtime-material:\n'
    if marker not in text:
        return text
    start, end = text.index(marker), text.index('  native-platform-inventory:\n', text.index(marker))
    job = text[start:end]
    if hashlib.sha256(job.encode()).hexdigest() != 'e0d6235d26d583fc69bd69cf044b1db20efc3188ca7fc297ca8dd9d641ce5224':
        raise ValueError('exact PR841 public material job required')
    text = text[:start] + text[end:]
    added_input = ("      pr841_zkir_runtime_material_only:\n"
                   "        description: 'With inventory-only, export exact public PR841 x86 ZKIR/runtime Nix material; no proofs'\n"
                   "        type: boolean\n        required: false\n        default: false\n")
    added_run = ("github.event_name == 'workflow_dispatch' && inputs.pr841_zkir_runtime_material_only == true && "
                 "format('PR841 public x86 ZKIR/runtime material | {0} | attempt {1}', github.ref_name, github.run_attempt) || ")
    added_group = "${{ github.event_name == 'workflow_dispatch' && inputs.pr841_zkir_runtime_material_only == true && 'pr841-zkir-runtime-material-' || '' }}"
    old_inventory = "    if: ${{ github.event_name == 'workflow_dispatch' && inputs.current75_inventory_only == true && inputs.native_current75_observation_only != true && inputs.native_captured_consumers_only != true && inputs.source430_inputs_only != true }}\n"
    new_inventory = old_inventory.replace('inputs.current75_inventory_only == true && ',
                                          'inputs.current75_inventory_only == true && inputs.pr841_zkir_runtime_material_only != true && ')
    for new, old in ((added_input, ''), (added_run, ''), (added_group, ''),
                     (new_inventory, old_inventory)):
        if text.count(new) != 1:
            raise ValueError('exact PR841 public material route required')
        text = text.replace(new, old, 1)
    standard = ' || inputs.pr841_zkir_runtime_material_only == true)) }}'
    manual = ' && inputs.pr841_zkir_runtime_material_only != true }}'
    if text.count(standard) != 4 or text.count(manual) != 7:
        raise ValueError('exact PR841 material isolation guards required')
    text = text.replace(standard, ')) }}').replace(manual, ' }}')
    return text


def previous_pr828_readability(text):
    """Invert only the exact later readability hunk for historical hashes."""
    accepted = 'tools/compact-rust-backend/tests/readability/accepted-pr828-b37a2d117.json'
    command = '            ' + accepted + ' \\\n'
    baseline = '            tools/compact-rust-backend/tests/readability/baseline.json \\\n'
    check = r"""          python3 - <<'PY'
          import json, os, pathlib
          accepted = json.loads(pathlib.Path(
              'tools/compact-rust-backend/tests/readability/accepted-pr828-b37a2d117.json'
          ).read_text())
          current = json.loads((pathlib.Path(os.environ['RUST_CHECK_RECEIPTS']) /
                                'readability.json').read_text())
          def source_pins(report):
              rows = {(row['name'], row['path']): row['source_sha256']
                      for row in report['files']}
              assert len(rows) == len(report['files']), 'duplicate readability case'
              return rows
          assert accepted['corpus_sha256'] == current['corpus_sha256']
          assert source_pins(accepted) == source_pins(current), \
              'reviewed generated source bytes changed'
          assert current['comparison']['passed'], 'readability comparison failed'
          PY
"""
    if text.count(command) != 1 or text.count(check) != 1 or text.count(accepted) != 2:
        raise ValueError('exact later PR828 readability hunk required')
    return text.replace(command, baseline, 1).replace(check, '', 1)



def previous_public_owner_lanes(text):
    """Invert only the exact live lane hunk; historical workflow hashes stay exact."""
    text = previous_pr841_zkir_runtime_material(text)
    if '\n  public-corpus:\n' not in text:
        return text
    first, end = text.index('  public-python:\n'), text.index('  native-platform-inventory:\n')
    current = text[first:end]
    if hashlib.sha256(current.encode()).hexdigest() != '96fd95999f5f4c125b4492690404fd0747e62aaac699efc5fe6231bf36814b64':
        raise ValueError('exact public owner-lane hunk required')
    general = current.split('  public-corpus:\n', 1)[0]
    general = general.replace('    outputs:\n      summary: ${{ steps.public.outputs.summary }}\n', '', 1)
    general = general.replace('        id: public\n', '', 1).replace(' --lane general', '', 1)
    general = general.replace('rust-public-python-general-${{ github.sha }}-attempt-${{ github.run_attempt }}',
                              'rust-public-python-${{ github.sha }}', 1)
    required = "  required:\n    name: Rust AST / required\n    if: ${{ always() && !(github.event_name == 'workflow_dispatch' && (inputs.current75_inventory_only == true || inputs.native_compiler_material_only == true || inputs.native_current75_observation_only == true || inputs.native_captured_consumers_only == true || inputs.source430_inputs_only == true)) }}\n    needs: [checks, public-python]\n    runs-on: ubuntu-latest\n    permissions: {}\n    timeout-minutes: 5\n    steps:\n      - name: Require every prerequisite to succeed\n        env:\n          RESULTS: ${{ toJSON(needs) }}\n        run: |\n          python3 - <<'PYTHON'\n          import json, os\n          results = json.loads(os.environ['RESULTS'])\n          assert set(results) == {'checks', 'public-python'}, 'missing prerequisite'\n          failed = {name: item['result'] for name, item in results.items()\n                    if item['result'] != 'success'}\n          assert not failed, f'Rust AST checks failed or were incomplete: {failed}'\n          PYTHON\n\n"
    return text[:first] + general + required + text[end:]


def previous_selected_tool_inventory(text):
    """Invert only the two metadata-step hunks for historical whole-file laws."""
    selection='          # Preserve the selected public tool environment separately from secure\n          # Python selection. No tool is installed or executed by this route.\n          tool_cargo_home="${CARGO_HOME:-$HOME/.cargo}"\n          tool_rustup_home="${RUSTUP_HOME:-$HOME/.rustup}"\n          tool_path="$tool_rustup_home/toolchains/1.99.0-x86_64-unknown-linux-gnu/bin:$tool_cargo_home/bin:/nix/var/nix/profiles/default/bin:$PATH"\n'
    invocation='          PATH="$tool_path" CARGO_HOME="$tool_cargo_home" RUSTUP_HOME="$tool_rustup_home" \\\n            CURRENT75_NATIVE_INVENTORY_PYTHON="$python" \\\n'
    original='          CURRENT75_NATIVE_INVENTORY_PYTHON="$python" \\\n'
    if text.count(selection)!=1 or text.count(invocation)!=1:
        raise ValueError('exact selected-tool inventory hunks required')
    return text.replace(selection,'',1).replace(invocation,original,1)


def previous_standard_job_names(text):
    """Restore only the three former names for exact historical graph inverses."""
    text=previous_public_owner_lanes(text)
    prefix="${{ github.event_name == 'workflow_dispatch' && inputs.source430_inputs_only == true && 'Source430-inputs omitted / ' || github.event_name == 'workflow_dispatch' && inputs.native_captured_consumers_only == true && 'Captured-consumers omitted / ' || github.event_name == 'workflow_dispatch' && inputs.current75_inventory_only == true && 'Inventory-only omitted / ' || github.event_name == 'workflow_dispatch' && inputs.native_compiler_material_only == true && 'Material-only omitted / ' || github.event_name == 'workflow_dispatch' && inputs.native_current75_observation_only == true && 'Observation-only omitted / ' || '' }}"
    for name in ('Rust / ${{ matrix.lane }}','Rust / public Python controls','Rust AST / required'):
        line='    name: '+name+'\n'
        if text.count(line)!=1:raise ValueError('exact three standard job labels required')
        text=text.replace(line,'    name: '+prefix+name+'\n',1)
    return text


def previous_source430_workflow(text):
    """Finite Source430 handoff inverse for unchanged historical graph assertions."""
    text=previous_public_owner_lanes(text)
    if 'tool_cargo_home' in text:text=previous_selected_tool_inventory(text)
    if '    name: Rust / public Python controls\n'in text:text=previous_standard_job_names(text)
    if '      source430_inputs_only:\n' not in text:return text
    added="      source430_inputs_only:\n        description: 'Modifier for observation-only: fixed Source430 inputs and separate delegated byte-oracle check; no activation'\n        type: boolean\n        required: false\n        default: false\n"
    text=text.replace(added,'',1)
    text=text.replace("github.event_name == 'workflow_dispatch' && inputs.source430_inputs_only == true && format('Source430 delegated inputs + native observations | {0} | attempt {1}', github.ref_name, github.run_attempt) || ",'',1)
    text=text.replace("${{ github.event_name == 'workflow_dispatch' && inputs.source430_inputs_only == true && 'source430-inputs-' || '' }}",'',1)
    text=text.replace("github.event_name == 'workflow_dispatch' && inputs.source430_inputs_only == true && 'Source430-inputs omitted / ' || ",'')
    text=text.replace(' || inputs.source430_inputs_only == true))','))')
    text=text.replace(' && inputs.source430_inputs_only != true }}',' }}')
    text=text.replace('(inputs.native_current75_observation_only == true || inputs.source430_inputs_only == true)','inputs.native_current75_observation_only == true',1)
    begin=text.index('  native-current75-observation-authorization:');end=text.index('  native-current75-observation-producer:')
    auth=text[begin:end].replace('      contents: write','      contents: read',1)
    auth=auth.replace('    outputs:\n      source430-artifact-id: ${{ steps.source430-upload.outputs.artifact-id }}\n','',1)
    first=auth.index('          SOURCE430_INPUTS_ONLY:');auth=auth[:first]+'        run: python3 -B .github/scripts/native_current75_observation.py authorize\n\n'
    text=text[:begin]+auth+text[end:]
    first=text.index('      - name: Verify same-run Source430 handoff');end=text.index('      - name: Import exactly the successful same-run current producer material',first)
    text=text[:first]+text[end:]
    first=text.index('          SOURCE430_INPUTS_ONLY:');end=text.index('      - name: Retain raw native observation receipts and any failure',first)
    text=text[:first]+'        run: python3 -B .github/scripts/native_current75_observation.py observe --output "$RUNNER_TEMP/native-current75-observation/observations"\n'+text[end:]
    return text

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
        for name in ('Rust / ${{ matrix.lane }}','Rust / public Python controls','Rust AST / required'):self.assertIn('    name: '+name+'\n',workflow)
        self.assertNotIn('omitted / ', '\n'.join(line for line in workflow.splitlines()if line.startswith('    name: ')))
        self.assertIn("'native-observation-'",workflow)
        self.assertIn('Rust AST / required',workflow);self.assertIn('Native compiler material only / authorization',workflow)
        self.assertIn('needs.native-current75-observation-producer.outputs.producer-attempt',workflow)
        self.assertNotIn('gh workflow run',workflow)

    def test_source430_options_are_explicit_complete_and_observe_only(self):
        from types import SimpleNamespace
        from itertools import product
        fields=('source430_policy','source430_policy_signature','source430_inputs_root')
        values=('.github/source430/delegation.json','.github/source430/delegation.json.asc',Path('/fixed/input'))
        for present in product((False,True),repeat=3):
            args=SimpleNamespace(mode='observe',**{k:v if yes else None for k,v,yes in zip(fields,values,present)})
            if not any(present):self.assertFalse(owner.source430_options(args))
            elif all(present):self.assertTrue(owner.source430_options(args))
            else:
                with self.assertRaises(ValueError):owner.source430_options(args)
        for change in (dict(mode='authorize'),dict(source430_policy='../escape'),dict(source430_policy_signature='different.asc'),dict(source430_inputs_root=Path('relative'))):
            args=SimpleNamespace(mode='observe',**dict(zip(fields,values)));vars(args).update(change)
            with self.assertRaises(ValueError):owner.source430_options(args)

    def source430_fixture(self,base):
        from types import SimpleNamespace
        root=base/'source';root.mkdir();out=base/'out';out.mkdir();inputs=base/'inputs';inputs.mkdir()
        def put(name,raw):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
            return dict(path=name,bytes=len(raw),sha256=owner.digest(raw))
        def raw(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id='22',run_attempt='1',producer_attempt='1',artifact_id='42')
        sources=[]
        for name,role in [('unit/consumer.py','consumer'),('unit/verifier.py','verifier')]:sources.append(dict(put(name,b'unit, not production Source'),mode=0o644,role=role))
        current=dict(schema='original7-current-source/v1',executionCommit=context['source_sha'],trackedSourceClean=True,rows=sources)
        outputs={p:put(p,raw(current)if p.endswith('authority/current-source.json')else b'{}')for p in owner.SOURCE430_FILES}
        static=[put(owner.SOURCE430_PREFIX+'unit-static/file-%03d'%i,b'unit static, no authority')for i in range(108)]
        static.append(put('tools/compact-rust-backend/current_emission_source430_fixtures.json',b'{}'))
        index_raw=raw(dict(staticFiles=static,controlFiles=[]));(inputs/'index.json').write_bytes(index_raw)
        index_pin=dict(path='index.json',bytes=len(index_raw),sha256=owner.digest(index_raw));subject=raw(dict(inputs=dict(staticIndex=index_pin)))
        s=root.lstat();receipt=dict(schema='root-delegated-source430-hydration-caller-receipt/v1',scope='BYTE_INPUT_CONSISTENCY_ONLY',context=context,
            qualified=False,source69Issued=False,signaturePurpose='ROOT_DELEGATION',delegation=dict(verificationMethod='GPGV_EXACT_PINNED_PUBLIC_KEYRING',fingerprint=owner.SOURCE430_SIGNER,policySHA256=owner.digest(subject)),
            rootIdentity=[s.st_dev,s.st_ino,s.st_uid,s.st_mode],outputs=outputs,currentSources=outputs[owner.SOURCE430_PREFIX+'authority/current-source.json'])
        args=SimpleNamespace(mode='observe',source430_policy='.github/source430/delegation.json',source430_policy_signature='.github/source430/delegation.json.asc',source430_inputs_root=inputs)
        return root,out,args,context,outputs,static,subject,receipt

    def test_source430_production_commands_actual_receipt_pins_retention_and_barriers(self):
        with tempfile.TemporaryDirectory()as d:
            root,out,args,ctx,outputs,static,subject,receipt=self.source430_fixture(Path(d).resolve(strict=True))
            calls=[];saved={};states=[];limits=[];checker_env=[]
            def run(label,argv,seconds,end):
                calls.append((label,argv,seconds,end));p=out/(label+'.stdout')
                if label=='source430-hydrate':
                    e=out/'source430-authority';(e/'delegation-gpg').mkdir();(e/'delegation-gpg/policy.json').write_bytes(subject);(e/'caller-receipt.json').write_text(json.dumps(receipt))
                    p.write_text(json.dumps(dict(status='SOURCE430_DELEGATED_INPUTS_HYDRATED_NOT_QUALIFIED',qualified=False,receipt=str(e/'caller-receipt.json'))))
                else:checker_env.append(dict(env));p.write_bytes(b'Checked 75 fixtures; 0 stale; 0 failed\n')
                return p
            def save(name,value):saved[name]=copy.deepcopy(value)
            began=owner.time.monotonic()
            with patch.object(owner,'ROOT',root),patch.object(owner.time,'monotonic',return_value=began):
                env={};owner.check_source430(args,out,ctx,Path('/fixed/forwarder'),'/fixed/scheme','/fixed/package',env,run,save,lambda:limits.append(True),began+900,states)
                self.assertEqual(len(states),118);owner.source430_final(states)
                (root/static[0]['path']).write_bytes(b'changed after validated owner')
                with self.assertRaises(ValueError):owner.source430_final(states)
            self.assertEqual([x[0]for x in calls],['source430-hydrate','source430-current75']);self.assertTrue(limits)
            self.assertEqual(calls[0][1][:7],['/usr/bin/python3.14','-I','-S','-B','.github/scripts/source430_native_entry.py','hydrate','--policy'])
            self.assertEqual(calls[0][1][-2:],['--evidence-root',str(out/'source430-authority')]);self.assertEqual((out/'source430-authority').stat().st_mode&0o777,0o700)
            argv=calls[1][1];self.assertIn('corpus-source430-v2',argv);self.assertEqual(argv[argv.index('--fixture-source')+1],'current')
            self.assertNotIn('--update',argv);self.assertNotIn('--only',argv)
            for pathflag,hashflag,name in [('--current-emission-admission','--current-emission-admission-sha256','admission.json'),('--current-emission-reproduction-admission','--current-emission-reproduction-admission-sha256','reproduction.json'),('--current-emission-v2-map','--current-emission-v2-map-sha256','authority/qualification-map.json')]:
                self.assertEqual(argv[argv.index(pathflag)+1],outputs[owner.SOURCE430_PREFIX+name]['path']);self.assertEqual(argv[argv.index(hashflag)+1],outputs[owner.SOURCE430_PREFIX+name]['sha256'])
            self.assertEqual(checker_env[0]['COMPACTC'],'/fixed/forwarder');self.assertEqual(env,{});self.assertEqual(calls[0][2:],(600,began+600));self.assertEqual(calls[1][2:],(600,began+600))
            self.assertEqual((out/'source430-static-index.json').read_bytes(),(args.source430_inputs_root/'index.json').read_bytes());self.assertEqual(saved['source430-check.json']['checked'],75);self.assertFalse(saved['source430-check.json']['qualified'])
            self.assertEqual(len(list((out/'source430-installed').rglob('*.json'))),6);self.assertTrue((out/'source430-installed'/next(p for p in outputs if p.endswith('.asc'))).exists())

    def test_source430_rejects_missing_actual_authority_drift_and_partial_owner(self):
        for failure in ('unsigned','missing-output','changed-output','static-alias','hardlink','post-owner-drift','checked74','late'):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory()as d:
                root,out,args,ctx,outputs,static,subject,receipt=self.source430_fixture(Path(d).resolve(strict=True));calls=[]
                if failure=='unsigned':receipt['delegation']['verificationMethod']='CALLER_DIGEST_ONLY'
                if failure=='missing-output':receipt['outputs'].pop(next(iter(receipt['outputs'])))
                if failure=='changed-output':(root/next(iter(outputs))).write_bytes(b'changed')
                if failure in ('static-alias','hardlink'):
                    target=root/static[0]['path'];target.unlink()
                    if failure=='static-alias':target.symlink_to(root/static[1]['path'])
                    else:__import__('os').link(root/static[1]['path'],target)
                def run(label,argv,seconds,end):
                    calls.append(label);p=out/(label+'.stdout')
                    if label=='source430-hydrate':
                        e=out/'source430-authority';(e/'delegation-gpg').mkdir();(e/'delegation-gpg/policy.json').write_bytes(subject);(e/'caller-receipt.json').write_text(json.dumps(receipt))
                        p.write_text(json.dumps(dict(status='SOURCE430_DELEGATED_INPUTS_HYDRATED_NOT_QUALIFIED',qualified=False,receipt=str(e/'caller-receipt.json'))))
                    else:
                        p.write_bytes(b'Checked 74 fixtures; 0 stale; 0 failed\n'if failure=='checked74'else b'Checked 75 fixtures; 0 stale; 0 failed\n')
                        if failure=='post-owner-drift':(root/static[0]['path']).write_bytes(b'post-owner drift')
                    return p
                with patch.object(owner,'ROOT',root),patch.object(owner.time,'monotonic',return_value=100):
                    if failure=='late':
                        with patch.object(owner,'phase_finished',side_effect=ValueError('strict Source430600 late')),self.assertRaises(ValueError):owner.check_source430(args,out,ctx,Path('/fixed/forwarder'),'/fixed/scheme','/fixed/package',{},run,lambda *a:None,lambda:None,1000,[])
                    else:
                        with self.assertRaises(ValueError):owner.check_source430(args,out,ctx,Path('/fixed/forwarder'),'/fixed/scheme','/fixed/package',{},run,lambda *a:None,lambda:None,1000,[])
                if failure in ('unsigned','missing-output','changed-output','static-alias','hardlink'):self.assertEqual(calls,['source430-hydrate'])
                self.assertTrue((out/'source430-hydrate.stdout').exists())



    def source430_workflow(self):
        return (Path(owner.ROOT)/'.github/workflows/rust-backend-checks.yml').read_text()

    def source430_inline(self, tag):
        source=self.source430_workflow().split("<<'"+tag+"'\n",1)[1].split('\n          '+tag,1)[0]
        return textwrap.dedent(source)

    def test_source430_modifier_routes_fail_before_any_heavy_job(self):
        workflow=self.source430_workflow()
        jobs=dict(re.findall(r'^  ([a-z0-9-]+):\n(.*?)(?=^  [a-z0-9-]+:|\Z)',workflow,re.M|re.S))
        conditions={k:re.search(r'^    if: (.+)$',v,re.M).group(1) for k,v in jobs.items() if re.search(r'^    if: ',v,re.M)}
        flags=('source430_inputs_only','native_current75_observation_only','native_captured_consumers_only','native_compiler_material_only','current75_inventory_only')
        names=('SOURCE430_INPUTS_ONLY','NATIVE_CURRENT75_OBSERVATION_ONLY','NATIVE_CAPTURED_CONSUMERS_ONLY','NATIVE_COMPILER_MATERIAL_ONLY','CURRENT75_INVENTORY_ONLY')
        mode=compile(self.source430_inline('PY_SOURCE430_MODE'),'<workflow modifier>','exec')
        def enabled(job,values,event='workflow_dispatch'):
            expr=conditions[job].removeprefix('${{ ').removesuffix(' }}').replace('always()','True')
            expr=expr.replace('github.event_name',repr(event))
            for k,v in values.items():expr=expr.replace('inputs.'+k,str(v))
            expr=expr.replace('true','True').replace('false','False').replace('&&',' and ').replace('||',' or ')
            expr=re.sub(r'!(?!=)',' not ',expr)
            return eval(expr,{'__builtins__':{}},{})
        others=('checks','public-python','required','pr841-zkir-runtime-material','native-platform-inventory','native-compiler-material-authorization','native-compiler-material-producer','native-compiler-material-import','native-captured-consumers')
        for bits in itertools.product((False,True),repeat=5):
            values=dict(zip(flags,bits));env={k:str(v).lower() for k,v in zip(names,bits)}
            values['pr841_zkir_runtime_material_only']=False
            if not bits[0]:continue
            self.assertTrue(enabled('native-current75-observation-authorization',values))
            for job in others:self.assertFalse(enabled(job,values),job)
            valid=bits==(True,True,False,False,False)
            with patch.dict(os.environ,env,clear=True):
                if valid:exec(mode,{})
                else:
                    with self.assertRaises(AssertionError):exec(mode,{})
            # Both heavy observation jobs depend on authorization success (no always override).
            for job in ('native-current75-observation-producer','native-current75-observation-consumer'):
                block=jobs[job]
                self.assertIn('native-current75-observation-authorization',block)
                self.assertNotIn('always()',conditions[job])
                self.assertEqual(enabled(job,values),bits[1] and not bits[2])
        zeros=dict.fromkeys(flags+('pr841_zkir_runtime_material_only',),False)
        for event in ('pull_request','push'):
            for job in ('checks','public-python','required'):self.assertTrue(enabled(job,zeros,event))
        auth=workflow.split('  native-current75-observation-authorization:\n',1)[1].split('\n  native-current75-observation-producer:',1)[0]
        self.assertLess(auth.index('PY_SOURCE430_MODE'),auth.index('Fetch fixed draft'))
        self.assertIn('timeout-minutes: 2',auth)

    def test_three_standard_names_have_an_exact_whole_workflow_inverse(self):
        workflow=previous_selected_tool_inventory(self.source430_workflow())
        restored=previous_pr828_readability(previous_standard_job_names(workflow))
        self.assertEqual(hashlib.sha256(restored.encode()).hexdigest(),'e3b6c8beff6270c66b08921127e1464d0cc4265023bc25df945661c64bd0e77b')
        for name in ('Rust / ${{ matrix.lane }}','Rust / public Python controls','Rust AST / required'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                previous_standard_job_names(workflow.replace('    name: '+name+'\n','    name: changed\n',1))

    def test_pr841_public_material_route_is_exact_and_isolated(self):
        workflow=self.source430_workflow()
        previous=previous_pr841_zkir_runtime_material(workflow)
        self.assertEqual(hashlib.sha256(previous.encode()).hexdigest(),
                         '07c1657cb1a887f3e3b6f9d4ddd6090710eeea9706f23d9602f8d74b2de1b9ef')
        with self.assertRaisesRegex(ValueError,'exact PR841 public material job'):
            previous_pr841_zkir_runtime_material(workflow.replace('compression-level: 0','compression-level: 1',1))
        with self.assertRaisesRegex(ValueError,'exact PR841 material isolation guards'):
            previous_pr841_zkir_runtime_material(workflow.replace(' || inputs.pr841_zkir_runtime_material_only == true)) }}', ')) }}',1))
        jobs=dict(re.findall(r'^  ([a-z0-9-]+):\n(.*?)(?=^  [a-z0-9-]+:|\Z)',workflow,re.M|re.S))
        conditions={k:re.search(r'^    if: (.+)$',v,re.M).group(1) for k,v in jobs.items() if re.search(r'^    if: ',v,re.M)}
        flags=('current75_inventory_only','pr841_zkir_runtime_material_only','native_compiler_material_only',
               'native_current75_observation_only','native_captured_consumers_only','source430_inputs_only')
        material='pr841-zkir-runtime-material'
        for bits in itertools.product((False,True),repeat=len(flags)):
            values=dict(zip(flags,bits))
            enabled={}
            for job,condition in conditions.items():
                expr=condition.removeprefix('${{ ').removesuffix(' }}').replace('always()','True')
                expr=expr.replace('github.event_name',repr('workflow_dispatch'))
                for flag,value in values.items():expr=expr.replace('inputs.'+flag,str(value))
                expr=expr.replace('true','True').replace('false','False').replace('&&',' and ').replace('||',' or ')
                expr=re.sub(r'!(?!=)',' not ',expr)
                enabled[job]=eval(expr,{'__builtins__':{}},{})
            expected=(values['current75_inventory_only'] and values['pr841_zkir_runtime_material_only']
                      and not any(values[flag] for flag in flags[2:]))
            self.assertEqual(enabled[material],expected)
            if values['pr841_zkir_runtime_material_only']:
                self.assertFalse(any(value for job,value in enabled.items() if job!=material),values)

    def test_source430_whole_inverse_preserves_all_prior_workflow_bytes(self):
        previous=previous_pr828_readability(previous_source430_workflow(previous_selected_tool_inventory(self.source430_workflow())))
        self.assertEqual(hashlib.sha256(previous.encode()).hexdigest(),'e58f66cdbf7a484ef37eb38be02efc10fea84b78a842ddbf312f61112c0b46b2')

    def test_pr828_readability_inverse_refuses_changed_hunk(self):
        workflow=self.source430_workflow()
        self.assertIn('tests/readability/baseline.json',previous_pr828_readability(workflow))
        with self.assertRaisesRegex(ValueError,'exact later PR828 readability hunk'):
            previous_pr828_readability(workflow.replace("source_pins(accepted) == source_pins(current)",
                                                       "source_pins(accepted) == source_pins(other)",1))
        with self.assertRaisesRegex(ValueError,'exact later PR828 readability hunk'):
            previous_pr828_readability(workflow.replace('accepted-pr828-b37a2d117.json','changed.json',1))

    def test_source430_permission_fixed_asset_and_cli_handoff(self):
        workflow=self.source430_workflow()
        jobs=dict(re.findall(r'^  ([a-z0-9-]+):\n(.*?)(?=^  [a-z0-9-]+:|\Z)',workflow,re.M|re.S))
        self.assertEqual([k for k,v in jobs.items() if 'contents: write' in v],['native-current75-observation-authorization'])
        auth=jobs['native-current75-observation-authorization'];consumer=jobs['native-current75-observation-consumer']
        self.assertIn('contents: read\n      actions: read',consumer)
        self.assertIn('compression-level: 0',auth);self.assertIn('include-hidden-files: true',auth)
        self.assertIn('source430-artifact-id: ${{ steps.source430-upload.outputs.artifact-id }}',auth)
        self.assertIn('needs.native-current75-observation-authorization.outputs.source430-artifact-id',consumer)
        self.assertIn('source430-fetch.outputs.root',auth)
        self.assertIn('GODEBUG: http2client=0',auth)
        self.assertNotIn('GODEBUG:',consumer)
        self.assertIn('remaining=100-(time.monotonic()-started)',self.source430_inline('PY_SOURCE430_FETCH'))
        self.assertNotIn('Range:',self.source430_inline('PY_SOURCE430_FETCH'))
        for flag in ('--source430-policy .github/source430/delegation.json','--source430-policy-signature .github/source430/delegation.json.asc','--source430-inputs-root "$RUNNER_TEMP/source430-inputs"'):self.assertIn(flag,consumer)
        fetch=ast.parse(self.source430_inline('PY_SOURCE430_FETCH'))
        install=ast.parse(self.source430_inline('PY_SOURCE430_INSTALL'))
        def assignment(tree,name):
            return ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)))
        files=assignment(fetch,'files');pins=assignment(install,'FILES')
        self.assertEqual({k:v[1:] for k,v in files.items()},pins)
        self.assertEqual([v[0] for v in files.values()],[878737873,878737861,878737866,None])
        self.assertEqual(sum(v[0] for v in pins.values()),84495755)
        self.assertNotIn('releases/assets',consumer)
        self.assertIn('resource.RLIMIT_FSIZE',self.source430_inline('PY_SOURCE430_FETCH'))
        self.assertIn('resource.RLIMIT_FSIZE',self.source430_inline('PY_SOURCE430_INSTALL'))

    def test_source430_artifact_metadata_and_closed_extraction_refusals(self):
        tree=ast.parse(self.source430_inline('PY_SOURCE430_INSTALL'))
        funcs=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[])
        pins={'a':(3,hashlib.sha256(b'abc').hexdigest()),'.hidden/b':(1,hashlib.sha256(b'b').hexdigest()),'c':(1,hashlib.sha256(b'c').hexdigest()),'d':(1,hashlib.sha256(b'd').hexdigest())}
        ns=dict(FILES=pins,zipfile=zipfile,stat=stat,hashlib=hashlib,re=re)
        exec(compile(funcs,'<workflow artifact helpers>','exec'),ns)
        meta=dict(id=9,expired=False,name='source430-inputs-12-attempt-2-'+('a'*40),workflow_run=dict(id=12,head_sha='a'*40),size_in_bytes=100,digest='sha256:'+'b'*64)
        check=ns['validate_source430_artifact'];check(meta,'9','12','2','a'*40)
        for changes in (dict(id=8),dict(expired=True),dict(name='other'),dict(workflow_run=dict(id=13,head_sha='a'*40)),dict(workflow_run=dict(id=12,head_sha='c'*40)),dict(size_in_bytes=96*1024**2+1),dict(digest=None)):
            with self.assertRaises((AssertionError,TypeError)):check(dict(meta,**changes),'9','12','2','a'*40)
        rows=[('a',b'abc',stat.S_IFREG|0o644),('.hidden/b',b'b',stat.S_IFREG|0o644),('c',b'c',0),('d',b'd',0)]
        for failure in (None,'traversal','extra','duplicate','alias','wrong-body','wrong-size'):
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)/'out';root.mkdir(mode=0o700);archive=Path(tmp)/'in.zip';entries=list(rows)
                if failure=='traversal':entries[0]=('../a',b'abc',0)
                elif failure=='extra':entries.append(('extra',b'',0))
                elif failure=='duplicate':entries[-1]=entries[0]
                elif failure=='alias':entries[0]=('a',b'abc',stat.S_IFLNK|0o777)
                elif failure=='wrong-body':entries[0]=('a',b'ABC',0)
                elif failure=='wrong-size':entries[0]=('a',b'abcd',0)
                with zipfile.ZipFile(archive,'w') as z:
                    for name,body,mode in entries:
                        i=zipfile.ZipInfo(name);i.create_system=3;i.external_attr=mode<<16;z.writestr(i,body)
                if failure:
                    with self.assertRaises(AssertionError):ns['install_source430'](archive,root)
                else:
                    ns['install_source430'](archive,root)
                    self.assertEqual({p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()},set(pins))
                    for p in root.rglob('*'):
                        if p.is_file():self.assertEqual(stat.S_IMODE(p.stat().st_mode),0o444)



    def test_source430_fetch_failure_retains_compact_facts_not_partial_handoff(self):
        import subprocess
        fetch=compile(self.source430_inline('PY_SOURCE430_FETCH'),'<workflow fetch failure>','exec')
        def failed(argv,*,stdout,**kwargs):
            stdout.write(b'partial asset');stdout.flush()
            self.assertLessEqual(kwargs['timeout'],80)
            self.assertEqual(os.environ['GODEBUG'],'http2client=0')
            return subprocess.CompletedProcess(argv,1,stderr=b'HTTP transport failure')
        with tempfile.TemporaryDirectory() as tmp:
            env=dict(RUNNER_TEMP=tmp,GITHUB_REPOSITORY='betsudo/compact',GITHUB_OUTPUT=str(Path(tmp)/'step-output'),GODEBUG='http2client=0')
            with patch.dict(os.environ,env,clear=True),patch.object(subprocess,'run',side_effect=failed):
                with self.assertRaises(AssertionError):exec(fetch,{})
            diagnostic=Path(tmp)/'source430-fetch-diagnostics'
            value=json.loads((diagnostic/'failure.json').read_text())
            self.assertEqual(value['status'],'FAILED_NOT_A_HANDOFF');self.assertEqual(value['assetID'],878737873)
            self.assertEqual(value['returncode'],1);self.assertEqual(value['partialBytes'],13)
            self.assertEqual(value['partialSHA256'],hashlib.sha256(b'partial asset').hexdigest())
            self.assertEqual((diagnostic/'fetch.stderr').read_bytes(),b'HTTP transport failure')
            self.assertFalse((Path(tmp)/'step-output').exists())
        workflow=self.source430_workflow()
        failure=workflow.split('      - name: Retain compact Source430 fetch failure before producer',1)[1].split('      - name: Hand fixed Source430 inputs',1)[0]
        self.assertIn("always() && inputs.source430_inputs_only == true && steps.source430-fetch.outcome == 'failure'",failure)
        self.assertIn('source430-fetch-diagnostics/',failure)
        self.assertNotIn('source430-fetch.outputs.root',failure)


if __name__=='__main__':unittest.main()
