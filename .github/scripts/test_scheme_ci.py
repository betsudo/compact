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
"""Cheap fail-closed controls for fixed Scheme ownership wiring."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
ROOT=Path(__file__).resolve().parents[2]
s=importlib.util.spec_from_file_location('scheme_ci',ROOT/'.github/scripts/scheme_ci.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class SchemeOwnerControls(unittest.TestCase):
    def test_exact_current_recipe_and_canonical_input_refusal(self):
        raw=(ROOT/'compiler/test.ss').read_bytes();out=m.project(raw,'current')
        self.assertEqual(m.digest(out),'188e33465c406e5aa848ecb8e154f5e6fd8ecfa11cb4b1c6adb0e424378d09fc')
        with self.assertRaises(ValueError): m.project(raw+b' ','current')
    def test_tampered_recipe_cannot_change_ownership(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,'current.json').write_text('{}')
            with mock.patch.object(m,'DATA',Path(d)):
                with self.assertRaises(ValueError):m.spec('current')
    def test_census_missing_extra_or_failed_group_refuses(self):
        rows=m.spec('b4')['orderedSummaries'];line=lambda r:f'//// Completed {r[0]} with {r[1]}/{r[2]} passing in 0.1s.\n';good=''.join(map(line,rows))
        self.assertEqual(m.census(good,'b4'),rows)
        for bad in [good+line(rows[0]),''.join(map(line,rows[:-1])),good.replace('143/143','142/143',1),good+'test 1 failed at bad\n']:
            with self.assertRaises(ValueError):m.census(bad,'b4')
    def test_go_adapter_has_exact_single_inverse(self):
        raw=(ROOT/'compiler/go').read_bytes();out=m.adapter(raw,'.scheme-ci-current.ss')
        self.assertEqual(out.replace(b'(load "compiler/.scheme-ci-current.ss")',b'(load "compiler/test.ss")'),raw)
        with self.assertRaises(ValueError):m.adapter(raw+raw,'.scheme-ci-current.ss')
    def test_historical_context_excludes_unselected_host_discovery(self):
        s=m.spec('b4');self.assertEqual(len(s['sourceContext']),85)
        self.assertFalse(any(r['path'].endswith('.test.ts') for r in s['sourceContext']))
        self.assertEqual(s['summarizedCompilerOwners'],327);self.assertEqual(s['compilerMemberInvocations'],331)
        self.assertEqual(sum(r[2] for r in s['orderedSummaries']),329)
    def test_external_owner_keeps_separate_complete_inputs(self):
        owner=m.external_owner(ROOT)
        self.assertEqual(owner['checks'],45)
        self.assertEqual(len(m.spec('current')['source69']),69)
        self.assertEqual(len(owner['inputs']),6)
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(m,'sources'):
                with self.assertRaises(FileNotFoundError):m.external_owner(Path(d))
    def test_external_census_refuses_missing_duplicate_or_failure(self):
        good='External contract call IR: 45 checks passed; invocation/proof admission remains unavailable.\n'
        m.external_census(good,{'checks':45})
        for bad in ['',good+good,good.replace('45','44'),good+'Exception: failed\n']:
            with self.assertRaises(ValueError):m.external_census(bad,{'checks':45})
    def test_binding_owner_pins_helper_and_nix_tool(self):
        owner=m.binding_owner(ROOT)
        self.assertEqual(owner['checks'],29)
        self.assertEqual([r['path'] for r in owner['inputs']],
                         ['compiler/test-contract-call-binding.ss','flake.lock'])
        self.assertEqual(owner['command'],['nix','develop','--command','scheme',
                         '--compile-imported-libraries','--script','compiler/test-contract-call-binding.ss'])
        with tempfile.TemporaryDirectory() as d:
            for row in owner['inputs']:
                p=Path(d,row['path']);p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes((ROOT/row['path']).read_bytes())
            with mock.patch.object(m,'sources'):
                self.assertEqual(m.binding_owner(Path(d)),owner)
                for row in owner['inputs']:
                    p=Path(d,row['path']);raw=p.read_bytes();p.write_bytes(raw+b' ')
                    with self.assertRaises(ValueError):m.binding_owner(Path(d))
                    p.write_bytes(raw)
    def test_binding_census_refuses_missing_duplicate_or_failure(self):
        good='Contract call binding recipe: 29 checks passed; transport/runtime/proof qualification remains separate.\n'
        m.binding_census(good,{'checks':29})
        for bad in ['',good+good,good.replace('29','28'),good+'Exception: failed\n',
                    good+'test 1 failed at bad\n']:
            with self.assertRaises(ValueError):m.binding_census(bad,{'checks':29})
    def test_external_source_invocation_is_required_in_source_shell(self):
        w=(ROOT/'.github/workflows/build-compiler.yml').read_text()
        self.assertEqual((len(w.encode()),m.digest(w.encode())),
                         (196370,'6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d'))
        start=w.index('      - name: Run compiler tests\n')
        block=w[start:w.index('      - name:',start+1)]
        self.assertIn('set -o pipefail',block)
        self.assertIn('nix develop --command scheme --script compiler/test-rust-external-contract-call-ir.ss',block)
        self.assertIn('"$RUNNER_TEMP/scheme-current/external-output"',block)
        self.assertLess(block.index('check-external'),block.index('compiler/test-rust-external-contract-call-ir.ss'))
        self.assertLess(block.index('compiler/test-rust-external-contract-call-ir.ss'),block.index('verify-external'))
        self.assertNotIn('check-binding',block)
        self.assertNotIn('verify-binding',block)
        self.assertNotIn('continue-on-error',block)
    def test_external_hook_runs_and_verifies_distinct_binding_owner(self):
        external='External contract call IR: 45 checks passed; invocation/proof admission remains unavailable.\n'
        binding='Contract call binding recipe: 29 checks passed; transport/runtime/proof qualification remains separate.\n'
        head=m.subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);log=out/'external.log';log.write_text(external)
            args=m.argparse.Namespace(action='verify-external',owner='current',root=ROOT,out=out,
                                      b4_root=None,log=log)
            def execute(command, **options):
                self.assertEqual(command,['timeout','--kill-after=30s','300s',*m.binding_owner(ROOT)['command']])
                self.assertEqual(options['cwd'],ROOT)
                options['stdout'].write(binding.encode())
                return m.subprocess.CompletedProcess(command,0)
            with mock.patch.object(m.argparse.ArgumentParser,'parse_args',return_value=args), \
                 mock.patch.object(m.subprocess,'run',side_effect=execute) as run, \
                 mock.patch.object(m.subprocess,'check_output',return_value=head):
                m.main()
                run.assert_called_once()
            self.assertEqual((out/'binding.log').read_text(),binding)
            self.assertEqual(json.loads((out/'binding-result.json').read_text())['checks'],29)
            self.assertEqual(json.loads((out/'external-result.json').read_text())['checks'],45)
    def test_external_hook_fails_closed_before_receipts(self):
        external='External contract call IR: 45 checks passed; invocation/proof admission remains unavailable.\n'
        binding='Contract call binding recipe: 29 checks passed; transport/runtime/proof qualification remains separate.\n'
        for body,code in ((binding,1),(binding+binding,0)):
            with self.subTest(code=code,body=body),tempfile.TemporaryDirectory() as d:
                out=Path(d);log=out/'external.log';log.write_text(external)
                args=m.argparse.Namespace(action='verify-external',owner='current',root=ROOT,out=out,
                                          b4_root=None,log=log)
                def execute(command, **options):
                    options['stdout'].write(body.encode())
                    return m.subprocess.CompletedProcess(command,code)
                with mock.patch.object(m.argparse.ArgumentParser,'parse_args',return_value=args), \
                     mock.patch.object(m.subprocess,'run',side_effect=execute), \
                     self.assertRaises(ValueError):
                    m.main()
                self.assertTrue((out/'binding.log').is_file())
                self.assertFalse((out/'binding-result.json').exists())
                self.assertFalse((out/'external-result.json').exists())
    def test_both_owners_remain_required_and_profiled(self):
        w=(ROOT/'.github/workflows/build-compiler.yml').read_text();complete=w.split('  complete:\n',1)[1]
        self.assertIn('compiler-tests-b4, package-outputs',complete)
        self.assertIn('test "$B4_COMPILER_TESTS_RESULT" = success',complete)
        self.assertIn('scheme_ci.py check --root .',w);self.assertIn('go-build',w)
        self.assertIn('test -d coverage',w);self.assertIn('Check doc/compact-reference.mdx',w)
        self.assertNotIn('continue-on-error',w)
if __name__=='__main__':unittest.main()
