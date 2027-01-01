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
"""Mock-boundary tests; never export/import the host Nix store."""
import copy
from contextlib import contextmanager
import argparse
import base64
import hashlib
import json
import os
import tarfile
import textwrap
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('compiler_closure', Path(__file__).with_name('compiler_closure.py'))
owner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(owner)


class ReceiptTests(unittest.TestCase):
    def test_shell_material_is_fixed_and_separate_from_compiler(self):
        args = argparse.Namespace(system='x86_64-linux', material='compiler-shell')
        self.assertEqual(owner.installable(args), '.#devShells.x86_64-linux.compiler')
        args.system = 'aarch64-darwin'
        self.assertEqual(owner.installable(args), '.#devShells.aarch64-darwin.compiler')
        args.material = 'compiler'
        self.assertEqual(owner.installable(args), '.#compactc')
        args.material = '.#unreviewed'
        with self.assertRaises(ValueError):
            owner.installable(args)

    def test_shell_cannot_consume_compiler_artifact_or_other_shell_epoch(self):
        args = argparse.Namespace(material='compiler-shell', artifact_id='42', run_id='1',
            run_attempt='3', producer_attempt='2', system='x86_64-linux', source_sha='b'*40,
            artifact_zip=Path('unused.zip'))
        valid = dict(id=42, expired=False, workflow_run={'id': 1},
            name='compiler-shell-1-2-x86_64-linux-'+'b'*40, digest='sha256:'+'a'*64)
        names = [valid['name'].replace('compiler-shell-', 'compiler-', 1),
                 valid['name'].replace('-1-2-', '-2-2-'),
                 valid['name'].replace('-1-2-', '-1-3-'),
                 valid['name'].replace('x86_64-linux', 'aarch64-darwin'),
                 valid['name'].replace('b'*40, 'c'*40)]
        for name in names:
            with self.subTest(name=name), patch.object(owner, 'service_artifact', return_value=dict(valid, name=name)), patch.object(owner, 'sha', return_value='a'*64), patch.object(owner.zipfile, 'ZipFile') as unzip:
                with self.assertRaises(ValueError):
                    owner.unpack_artifact(args, Path('never-created'))
                unzip.assert_not_called()
        with patch.object(owner, 'service_artifact', return_value=valid), patch.object(owner, 'sha', return_value='a'*64), patch.object(owner.zipfile, 'ZipFile', side_effect=RuntimeError('valid shell identity')):
            with self.assertRaisesRegex(RuntimeError, 'valid shell identity'):
                owner.unpack_artifact(args, Path('never-created'))

    def test_shell_zip_over_decimal_bound_is_refused_before_writing(self):
        args = argparse.Namespace(material='compiler-shell', artifact_id='42', run_id='1',
            run_attempt='2', producer_attempt='2', system='x86_64-linux', source_sha='b'*40,
            artifact_zip=Path('unused.zip'))
        valid = dict(id=42, expired=False, workflow_run={'id': 1},
            name='compiler-shell-1-2-x86_64-linux-'+'b'*40, digest='sha256:'+'a'*64)
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory, patch.object(owner, 'service_artifact', return_value=valid), patch.object(owner, 'sha', return_value='a'*64), patch.object(owner.zipfile, 'ZipFile') as unzip:
            bundle = unzip.return_value.__enter__.return_value
            bundle.namelist.return_value = ['closure.nar-export', 'manifest.json']
            bundle.getinfo.side_effect = lambda name: SimpleNamespace(file_size=100 if name == 'manifest.json' else owner.SHELL_TRANSFER_LIMIT+1)
            target = Path(directory)/'must-not-exist'
            with self.assertRaisesRegex(ValueError, 'transfer bound'):
                owner.unpack_artifact(args, target)
            self.assertFalse(target.exists())

    def test_shell_identity_cannot_be_relabelled_as_runtime_material(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory)/'archive'
            archive.write_bytes(b'not a real export')
            root = '/nix/store/'+'a'*32+'-nix-shell'
            expected = dict(source_sha='b'*40, material='compiler-shell')
            value = dict(schema=1, identity=expected, derivation=root+'.drv', output=root,
                closure={root: 'sha256-'+base64.b64encode(bytes(32)).decode()}, archive_sha256=owner.sha(archive))
            owner.validate_receipt(value, expected, archive)
            with self.assertRaisesRegex(ValueError, 'identity mismatch'):
                owner.validate_receipt(value, dict(source_sha='b'*40), archive)

    def test_shell_import_checks_complete_roster_and_source_root_without_compiler_smoke(self):
        root = '/nix/store/'+'a'*32+'-nix-shell'
        dependency = '/nix/store/'+'c'*32+'-dependency'
        nar = 'sha256-'+base64.b64encode(bytes(32)).decode()
        args = argparse.Namespace(material='compiler-shell')
        expected = dict(source_sha='b'*40, material='compiler-shell')
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            archive = directory/'closure.nar-export'
            archive.write_bytes(b'boundary stub, not a real export')
            receipt = dict(schema=1, identity=expected, derivation=root+'.drv', output=root,
                closure={root: nar, dependency: nar}, archive_sha256=owner.sha(archive))
            (directory/'manifest.json').write_text(json.dumps(receipt))
            for mode in ('success', 'omitted-import', 'duplicate-import', 'warm-extra-requisite', 'wrong-deriver', 'wrong-nar'):
                imported = [root, dependency]
                if mode == 'omitted-import': imported = [root]
                if mode == 'duplicate-import': imported += [dependency]
                requisites = root+'\n'+dependency
                if mode == 'warm-extra-requisite': requisites += '\n/nix/store/'+'d'*32+'-omitted'
                deriver = root+'.drv' if mode != 'wrong-deriver' else dependency+'.drv'
                actual_info = receipt['closure'] if mode != 'wrong-nar' else {root: nar}
                with self.subTest(mode=mode), patch.object(owner, 'unpack_artifact'), patch.object(owner, 'identity', return_value=expected), patch.object(owner, 'text_import', return_value=imported), patch.object(owner, 'text', side_effect=[requisites, deriver]), patch.object(owner, 'info', return_value=actual_info), patch.object(owner, 'smoke') as compiler_smoke, patch('builtins.print'):
                    if mode == 'success':
                        owner.consume(args, expected, directory, receipt['derivation'], root)
                    else:
                        with self.assertRaises(ValueError):
                            owner.consume(args, expected, directory, receipt['derivation'], root)
                    compiler_smoke.assert_not_called()
            with patch.object(owner, 'unpack_artifact'), patch.object(owner, 'text_import') as imported:
                with self.assertRaisesRegex(ValueError, 'source output mismatch'):
                    owner.consume(args, expected, directory, receipt['derivation'], dependency)
                imported.assert_not_called()

    def test_build_failure_streams_diagnostics_and_preserves_machine_stdout(self):
        # Exercise a real failed child without reading or modifying a Nix store.
        script = (
            "import importlib.util, sys; "
            f"s=importlib.util.spec_from_file_location('handoff', {str(Path('.github/scripts/compiler_closure.py').resolve())!r}); "
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "m.text([sys.executable, '-c', "
            "\"import sys; print('/nix/store/machine-output'); "
            "print('compiler-build-diagnostic', file=sys.stderr); sys.exit(7)\"] )"
        )
        result = owner.subprocess.run([owner.sys.executable, '-c', script],
                                      capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('compiler-build-diagnostic', result.stderr.splitlines())
        self.assertEqual(result.stdout, '')

    def test_import_failure_streams_diagnostics_without_touching_a_store(self):
        script = (
            "import importlib.util, sys; "
            f"s=importlib.util.spec_from_file_location('handoff', {str(Path('.github/scripts/compiler_closure.py').resolve())!r}); "
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); original=m.run; "
            "m.run=lambda argv, **kwargs: original([sys.executable, '-c', "
            "\"import sys; print('/nix/store/machine-output'); "
            "print('import-failure-diagnostic', file=sys.stderr); sys.exit(7)\"], **kwargs); "
            "m.text_import(sys.stdin)"
        )
        result = owner.subprocess.run([owner.sys.executable, '-c', script],
                                      capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('import-failure-diagnostic', result.stderr.splitlines())
        self.assertEqual(result.stdout, '')

    def test_receipt_accepts_only_exact_identity_archive_and_roster(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory)/'closure'
            archive.write_bytes(b'official export stream placeholder')
            output = '/nix/store/' + 'a'*32 + '-compactc'
            expected = {'source_sha': 'b'*40, 'system': 'x86_64-linux'}
            receipt = dict(schema=1, identity=expected, derivation=output+'.drv', output=output,
                           closure={output:'sha256-' + base64.b64encode(bytes(32)).decode()}, archive_sha256=owner.sha(archive))
            owner.validate_receipt(receipt, expected, archive)
            for field, replacement in [('schema', 2), ('identity', {}), ('output', '/tmp/compiler'),
                                       ('derivation', '/tmp/derivation'), ('closure', {}),
                                       ('archive_sha256', '0'*64)]:
                with self.subTest(field=field):
                    changed = copy.deepcopy(receipt)
                    changed[field] = replacement
                    with self.assertRaises(ValueError):
                        owner.validate_receipt(changed, expected, archive)
            changed = dict(receipt, unexpected=True)
            with self.assertRaises(ValueError):
                owner.validate_receipt(changed, expected, archive)
            alias = Path(directory)/'symlink'
            alias.symlink_to(archive)
            with self.assertRaises(ValueError):
                owner.validate_receipt(receipt, expected, alias)

    def test_rejected_material_never_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            output = '/nix/store/' + 'a'*32 + '-compactc'
            expected = {'source_sha': 'b'*40, 'system': 'x86_64-linux', 'run_id':'1', 'run_attempt':'2'}
            archive = directory/'closure.nar-export'
            archive.write_bytes(b'export')
            valid = dict(schema=1, identity=expected, derivation=output+'.drv', output=output,
                         closure={output:'sha256-' + base64.b64encode(bytes(32)).decode()},
                         archive_sha256=owner.sha(archive))
            for changed in ('source_sha', 'system', 'run_id', 'run_attempt', 'archive', 'roster', 'nar', 'derivation', 'output'):
                value = copy.deepcopy(valid)
                if changed in expected:
                    value['identity'][changed] = 'wrong'
                elif changed == 'archive':
                    value['archive_sha256'] = '0'*64
                elif changed == 'roster':
                    value['closure'] = {}
                elif changed == 'nar':
                    value['closure'][output] = 'sha256-example'
                else:
                    value[changed] = '/nix/store/' + 'c'*32 + '-different' + ('.drv' if changed == 'derivation' else '')
                (directory/'manifest.json').write_text(json.dumps(value))
                with self.subTest(changed=changed), patch.object(owner, 'unpack_artifact'), patch.object(owner, 'text_import') as imported:
                    with self.assertRaises(ValueError):
                        owner.consume(argparse.Namespace(), expected, directory, valid['derivation'], output)
                    imported.assert_not_called()

    def test_runtime_requisite_omission_is_detected_even_on_warm_store(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            output = '/nix/store/' + 'a'*32 + '-compactc'
            archive = directory/'closure.nar-export'
            archive.write_bytes(b'export')
            receipt = dict(schema=1, identity={}, derivation=output+'.drv', output=output,
                closure={output:'sha256-' + base64.b64encode(bytes(32)).decode()}, archive_sha256=owner.sha(archive))
            (directory/'manifest.json').write_text(json.dumps(receipt))
            with patch.object(owner, 'unpack_artifact'), patch.object(owner, 'identity', return_value={}), patch.object(owner, 'text_import', return_value=[output]), patch.object(owner, 'text', return_value=output+'\n/nix/store/'+'d'*32+'-dependency'), patch.object(owner, 'smoke') as smoke:
                with self.assertRaisesRegex(ValueError, 'requisite roster'):
                    owner.consume(argparse.Namespace(), {}, directory, receipt['derivation'], output)
                smoke.assert_not_called()

    def test_same_run_service_identity_and_digest_are_required_before_extraction(self):
        args = argparse.Namespace(artifact_id='42', run_id='1', run_attempt='2', producer_attempt='2', system='x86_64-linux', source_sha='b'*40)
        for changed in ('id', 'expired', 'workflow_run', 'name', 'digest'):
            value = dict(id=42, expired=False, workflow_run={'id':1},
                         name='compiler-1-2-x86_64-linux-'+'b'*40, digest='sha256:'+'a'*64)
            value[changed] = {'id':2} if changed == 'workflow_run' else ('wrong' if changed != 'expired' else True)
            with self.subTest(changed=changed), patch.object(owner, 'service_artifact', return_value=value), patch.object(owner, 'sha', return_value='a'*64), patch.object(owner.zipfile, 'ZipFile') as unzip:
                args.artifact_zip = Path('unused.zip')
                with self.assertRaises(ValueError):
                    owner.unpack_artifact(args, Path('never-created'))
                unzip.assert_not_called()

    def test_smoke_checks_actual_layout_and_keeps_stdout_for_machine_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary)
            for name in ('compactc', 'compactc-scheme'):
                path = package/'bin'/name
                path.parent.mkdir(exist_ok=True)
                path.write_text('executable')
                path.chmod(0o755)
            for name in ('runtime-rs', 'runtime-rs-macros'):
                path = package/'share/compactc'/name/'Cargo.toml'
                path.parent.mkdir(parents=True)
                path.write_text('manifest')
            def fake_run(argv, **kwargs):
                if '--target' in argv:
                    target = Path(argv[-1])
                    (target/'contract').mkdir(parents=True)
                    (target/'contract/lib.rs').write_text('generated')
                    (target/'compiler').mkdir()
                    (target/'compiler/contract-manifest.json').write_text('{}')
            with patch.object(owner, 'run', side_effect=fake_run):
                owner.smoke(str(package))
        with patch.object(owner.subprocess, 'run') as child:
            owner.run(['compiler', '--help'])
            self.assertIs(child.call_args.kwargs['stdout'], owner.sys.stderr)

    def test_prior_producer_attempt_preserves_same_run_source_platform_binding(self):
        self.assertEqual(owner.producer_attempt('3', '1'), '1')
        self.assertEqual(owner.producer_attempt('3', '3'), '3')
        for bad in ('4', '0', '', 'bad'):
            with self.subTest(attempt=bad), self.assertRaises(ValueError):
                owner.producer_attempt('3', bad)
        args = argparse.Namespace(artifact_id='42', run_id='10', run_attempt='3', producer_attempt='1',
                                  system='x86_64-linux', source_sha='b'*40, artifact_zip=Path('unused.zip'))
        valid = dict(id=42, expired=False, workflow_run={'id':10},
                     name='compiler-10-1-x86_64-linux-'+'b'*40, digest='sha256:'+'a'*64)
        with patch.object(owner, 'service_artifact', return_value=valid), patch.object(owner, 'sha', return_value='a'*64), patch.object(owner.zipfile, 'ZipFile', side_effect=RuntimeError('validated prior-attempt ZIP')):
            with self.assertRaisesRegex(RuntimeError, 'validated prior-attempt ZIP'):
                owner.unpack_artifact(args, Path('never-created'))
        for changed in ('workflow_run', 'name'):
            value = copy.deepcopy(valid)
            value[changed] = {'id':9} if changed == 'workflow_run' else valid['name'].replace('b'*40, 'c'*40)
            with patch.object(owner, 'service_artifact', return_value=value), patch.object(owner.zipfile, 'ZipFile') as unzip:
                with self.assertRaises(ValueError):
                    owner.unpack_artifact(args, Path('never-created'))
                unzip.assert_not_called()

    def test_official_import_uses_stream_and_propagates_failure(self):
        with patch.object(owner, 'run') as execute:
            execute.return_value.stdout = '/nix/store/output\n'
            stream = object()
            self.assertEqual(owner.text_import(stream), ['/nix/store/output'])
            self.assertEqual(execute.call_args.args[0], ['nix-store', '--import'])
            self.assertIs(execute.call_args.kwargs['stdin'], stream)
            execute.side_effect = RuntimeError('import refused')
            with self.assertRaisesRegex(RuntimeError, 'import refused'):
                owner.text_import(stream)


class WorkflowOwnershipTests(unittest.TestCase):
    def test_runtime120_readable_cases_use_distinct_signed_ci_entry(self):
        import re
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        sdk = workflow.split('  generated-api:\n', 1)[1].split('  build:\n', 1)[0]
        proof = workflow.split('  build:\n', 1)[1].split('  product-proofs:\n', 1)[0]
        expected = {
            'sdk': {'constant-vector-projection', 'constant-valued-vector-indices',
                    'map-size-expression', 'direct-fold', 'field-return-wrappers',
                    'tuple-return-wrappers', 'unit-mutation-initializers'},
            'proof': {'literal-vector-projection', 'constant-valued-vector-indices',
                      'map-size-expression', 'direct-fold', 'field-return-wrappers',
                      'tuple-return-wrappers', 'unit-mutation-initializers'},
        }
        for kind, section in (('sdk', sdk), ('proof', proof)):
            with self.subTest(kind=kind):
                calls = re.findall(r'pr841_runtime120_ci_entry\.py run --kind '
                                   + kind + r' --case ([a-z-]+)', section)
                self.assertEqual(len(calls), 7)
                self.assertEqual(set(calls), expected[kind])
                self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC"', section)
                self.assertIn("free_disk: 'true'", section)
                self.assertIn('df -BG "$RUNNER_TEMP"', section)
                self.assertIn('mkdir -m 700 "$RUNNER_TEMP/pr841-runtime120-' + kind + '"', section)
                self.assertIn('${{ runner.temp }}/pr841-runtime120-' + kind
                              + '/compiler-recipe/receipt.json', section)
                self.assertIn('${{ runner.temp }}/pr841-runtime120-' + kind
                              + '/*.go.claim*', section)
                self.assertNotRegex(section, r'check_[a-z_]+_runtime120\.py --compiler')

    def test_wide_zero_api_upload_retains_generated_sources_on_its_runner(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        api = workflow.split('  generated-api:\n', 1)[1].split('  build:\n', 1)[0]
        self.assertIn('id: wide_zero_api\n', api)
        upload = api.split('      - name: Retain generated API diagnostics\n', 1)[1].split('      - name:', 1)[0]
        self.assertIn('if: always()\n', upload)
        paths = {line.strip() for line in upload.split('          path: |\n', 1)[1].splitlines()}
        for path in ('compact-wide-zero.json', 'compact-wide-zero/generated/',
                     'compact-wide-zero/conditional-generated/',
                     'compact-wide-zero/consumer/Cargo.lock', 'compact-wide-zero/typescript.json',
                     'compact-wide-zero/*.stdout', 'compact-wide-zero/*.stderr'):
            with self.subTest(path=path):
                self.assertIn('${{ runner.temp }}/' + path, paths)

    def test_wide_zero_proof_upload_uses_only_its_own_step_and_outputs(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        proof = workflow.split('  build:\n', 1)[1].split('  product-proofs:\n', 1)[0]
        self.assertIn('id: wide_zero_proof\n', proof)
        self.assertNotIn('steps.wide_zero_api.', proof)
        upload = proof.split('          name: wide-zero-failure-', 1)[0].rsplit('      - name:', 1)[1]
        condition = next(line.strip()[4:] for line in upload.splitlines() if line.strip().startswith('if: '))
        self.assertEqual(condition, "failure() && steps.wide_zero_proof.outcome == 'failure'")
        upload = proof.split('          name: wide-zero-failure-', 1)[1].split('      - name:', 1)[0]
        paths = {line.strip() for line in upload.split('          path: |\n', 1)[1].splitlines()}
        for path in ('receipt.json', 'logs/', 'generated/'):
            self.assertIn('${{ runner.temp }}/compact-wide-zero-proof/' + path, paths)
        self.assertNotIn('${{ runner.temp }}/compact-wide-zero.json', paths)
        self.assertFalse(any(path.startswith('${{ runner.temp }}/compact-wide-zero/') for path in paths))

    def test_named_consumers_require_same_platform_success_and_exact_artifact(self):
        workflow = (owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        for job, next_job, producer, system in (
            ('build-macos', 'license-check', 'compiler-darwin', 'aarch64-darwin'),
            ('constructor-vector', 'source-preflight', 'compiler-linux', 'x86_64-linux'),
            ('build', 'product-proofs', 'compiler-linux', 'x86_64-linux')):
            section = workflow.split('  '+job+':\n', 1)[1]
            if next_job:
                section = section.split('  '+next_job+':\n', 1)[0]
            if job in ('build', 'constructor-vector'):
                self.assertIn("if: ${{ !cancelled() && needs.", section)
            else:
                self.assertIn("if: ${{ !cancelled() && github.event_name == 'workflow_dispatch' && inputs.run_macos }}", section)
            first_step = section.split('    steps:\n', 1)[1].split('      - name: Checkout', 1)[0]
            self.assertIn('needs.'+producer+'.result', first_step)
            self.assertIn('test "$PRODUCER_RESULT" = success', first_step)
            self.assertIn('test -n "$PRODUCER_ARTIFACT"', first_step)
            self.assertIn('needs.'+producer+'.outputs.artifact-id', section)
            self.assertIn('--artifact-id "$ARTIFACT_ID"', section)
            self.assertIn('--system '+system, section)
            self.assertIn('ref: ${{ github.sha }}', section)
            self.assertNotIn('workflow_run:', section)
        apple = workflow.split('  build-macos:\n', 1)[1].split('  license-check:', 1)[0]
        self.assertNotIn('nix build', apple)
        self.assertIn('check_compactc_target.py --consumer', apple)
        compiler_tests = workflow.split('  compiler-tests:\n', 1)[1].split('  build:\n', 1)[0]
        self.assertIn('needs: compiler-linux', compiler_tests)
        for retained in ('./compiler/go', './srcMaps/test.sh', 'Check doc/compact-reference.mdx',
                         'Merge report as ZIP', 'name: Coverage Report'):
            self.assertIn(retained, compiler_tests)
        linux = workflow.split('  build:\n', 1)[1]
        api = workflow.split('  generated-api:\n', 1)[1].split('  build:\n', 1)[0]
        for retained in ('nix build', 'check_native_ci.sh'):
            self.assertIn(retained, linux)
        for retained in ('check_rejections.py', 'check_functional_effects.py',
                         'check_archive_consumer.py'):
            self.assertIn(retained, api)
        workspace = workflow.split('  workspace-rust:\n', 1)[1].split('  generated-api:\n', 1)[0]
        self.assertIn('cargo test --workspace --exclude compact --locked', workspace)
        self.assertIn('cargo clippy --workspace --exclude compact', workspace)
        self.assertNotIn('./compiler/go', linux)
        packages = workflow.split('  package-outputs:\n', 1)[1].split('  build:\n', 1)[0]
        self.assertIn('needs: compiler-linux', packages)
        self.assertIn('--artifact-id "$ARTIFACT_ID"', packages)
        self.assertIn('run: nix build\n', packages)
        self.assertIn('nix build .#compactc', linux)
        complete = workflow.split('  complete:\n', 1)[1]
        self.assertIn('name: Build and test compiler', complete)
        self.assertIn('compiler-tests', complete)
        self.assertIn('test "$COMPILER_TESTS_RESULT" = success', complete)
        self.assertIn('test "$PACKAGES_RESULT" = success', complete)
        self.assertIn('test "$GENERATED_API_RESULT" = success', complete)
        self.assertIn('test "$WORKSPACE_RUST_RESULT" = success', complete)
        e2e = workflow.split('  e2e-tests:\n', 1)[1].split('  complete:\n', 1)[0]
        self.assertIn('needs: compiler-linux', e2e)
        self.assertIn('nix build .#compactc', e2e)
        self.assertIn('nix develop .#compiler --command yarn test', e2e)
        self.assertIn('name: test-results-ctrf-summary', e2e)
        self.assertIn('name: event-file', e2e)
        self.assertNotIn('- name: Test E2E', workflow.split('  build:\n', 1)[1].split('  e2e-tests:\n', 1)[0])
        self.assertIn('test "$E2E_RESULT" = success', complete)
        native = (owner.ROOT/'tools/compact-rust-backend/check_native_ci.sh').read_text()
        self.assertIn('cargo test', native)
        self.assertIn('check_functional_effects.py --compiler "$COMPACTC"', api)
        self.assertIn('id: runtime-packages', api)
        self.assertIn("if: always() && steps.runtime-packages.outcome == 'success'", api)

    def test_macos_is_manual_opt_in_without_weakening_linux(self):
        from types import SimpleNamespace
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        dispatch = workflow.split('  workflow_dispatch:\n', 1)[1].split('  pull_request:', 1)[0]
        for setting in ('run_macos:', 'type: boolean', 'required: false', 'default: false'):
            self.assertIn(setting, dispatch)
        producer = workflow.split('  compiler-darwin:\n', 1)[1].split('  build-macos:', 1)[0]
        consumer = workflow.split('  build-macos:\n', 1)[1].split('  license-check:', 1)[0]
        conditions = [section.split('    if: ${{ ', 1)[1].split(' }}', 1)[0]
                      for section in (producer, consumer)]
        # Evaluate the literal configured job conditions over event/input/status
        # combinations. Explicit !cancelled() keeps an opted-in failed producer
        # from silently skipping its consumer's material-admission guard.
        for event in ('pull_request', 'schedule', 'workflow_dispatch'):
            for selected in (False, True):
                for cancelled in (False, True):
                    context = dict(github=SimpleNamespace(event_name=event),
                                   inputs=SimpleNamespace(run_macos=selected),
                                   cancelled=lambda: cancelled)
                    actual = [eval(condition.replace('&&', ' and ').replace('!', 'not '),
                                   {'__builtins__': {}}, context) for condition in conditions]
                    requested = event == 'workflow_dispatch' and selected
                    self.assertEqual(actual, [requested, requested and not cancelled])
        linux_producer = workflow.split('  compiler-linux:\n', 1)[1].split('  compiler-darwin:', 1)[0]
        linux = workflow.split('  build:\n', 1)[1]
        self.assertNotIn('if:', linux_producer)
        self.assertIn('needs: [license-check, source-preflight, python-controls, compiler-linux, fixture-freshness]', linux)
        self.assertNotIn('run_macos', linux)
        self.assertNotIn('compiler-darwin', linux)
        self.assertNotIn('continue-on-error', workflow)

    def test_opted_in_macos_refuses_missing_or_failed_material(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        consumer = workflow.split('  build-macos:\n', 1)[1].split('  license-check:', 1)[0]
        step = consumer.split('      - name: Require successful compiler producer\n', 1)[1].split('      - name:', 1)[0]
        shell = textwrap.dedent(step.split('        run: |\n', 1)[1])
        for result, artifact, attempt, success in (
                ('success', '42', '1', True), ('failure', '42', '1', False),
                ('abandoned', '', '', False), ('skipped', '', '', False),
                ('success', '', '1', False), ('success', '42', '', False)):
            env = dict(os.environ, PRODUCER_RESULT=result, PRODUCER_ARTIFACT=artifact,
                       PRODUCER_ATTEMPT=attempt)
            run = owner.subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell],
                                       env=env, capture_output=True, timeout=10)
            self.assertEqual(run.returncode == 0, success, (result, artifact, attempt))

    def test_reusable_output_is_upload_service_id_not_a_manifest_claim(self):
        producer = (owner.ROOT/'.github/workflows/compiler-producer.yml').read_text()
        self.assertIn('value: ${{ jobs.compiler.outputs.artifact-id }}', producer)
        self.assertIn('artifact-id: ${{ steps.upload.outputs.artifact-id }}', producer)
        self.assertIn('id: upload', producer)
        self.assertNotIn('strategy:', producer)
        self.assertNotIn('secrets:', producer)


class CompilerFanoutTests(unittest.TestCase):
    def test_shell_bundle_reaches_only_original_shell_consumers_before_first_use(self):
        import re
        workflow = (owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        jobs = dict(re.findall(r'^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)', workflow.split('jobs:\n', 1)[1], re.M | re.S))
        users = {name for name, body in jobs.items() if 'nix develop .#compiler' in body}
        self.assertEqual(users, {'constructor-vector', 'compiler-tests', 'generated-api',
            'build', 'product-proofs', 'component-vector-proof', 'outer-vector-proof',
            'native-scenarios', 'native-backend', 'e2e-tests', 'did-primitive-reducers'})
        for name, body in jobs.items():
            with self.subTest(job=name):
                action = 'uses: ./.github/actions/import-compiler-shell'
                if name == 'compiler-tests-b4':
                    # The fixed B4 default environment comes from its own
                    # producer. Every old .#compiler shell owner stays intact.
                    b4_action = 'uses: ./.github/actions/import-b4-shell'
                    self.assertIn('needs: [compiler-linux, compiler-linux-b4]', body)
                    self.assertNotIn(action, body)
                    self.assertEqual(body.count(b4_action), 1)
                    self.assertIn('artifact-id: ${{ needs.compiler-linux-b4.outputs.shell-artifact-id }}', body)
                    self.assertIn('producer-attempt: ${{ needs.compiler-linux-b4.outputs.producer-attempt }}', body)
                    self.assertIn('actions: read', body)
                    self.assertIn('ref: b4fe21fade2818ea77798033e206a6d03ca5e631', body)
                    b4_import = 'compiler_closure.py import --material compiler-b4'
                    prepare = 'scheme_ci.py prepare --owner b4'
                    entry = 'python3 -B "$GITHUB_WORKSPACE/.github/scripts/b4_shell.py" enter '
                    native_alias = 'ln -s "$GITHUB_WORKSPACE/.compiler-source-b4/obj" "$RUNNER_TEMP/scheme-b4-context/obj"'
                    self.assertEqual(body.count(entry), 2)
                    self.assertEqual(body.count('--manifest-sha256 "$B4_SHELL_MANIFEST_SHA256"'), 2)
                    self.assertEqual(body.count('--directory "$B4_SHELL_DIRECTORY"'), 2)
                    self.assertEqual(body.count('timeout --kill-after=30s 30m'), 2)
                    ordered = [b4_action, b4_import, prepare, 'cd .compiler-source-b4',
                               '--phase build --cwd "$GITHUB_WORKSPACE/.compiler-source-b4"',
                               '-- "$RUNNER_TEMP/scheme-b4/go-build"', native_alias,
                               'cd "$RUNNER_TEMP/scheme-b4-context"',
                               '--phase selected --cwd "$RUNNER_TEMP/scheme-b4-context"',
                               '-- "$RUNNER_TEMP/scheme-b4/go"', 'scheme_ci.py" verify --owner b4']
                    positions = [body.index(text) for text in ordered]
                    self.assertEqual(positions, sorted(positions))
                    for forbidden in ('nix develop', 'nix build', 'npm install', 'npm ci'):
                        self.assertNotIn(forbidden, body)
                    continue
                if name=='current-vector-native-legacy':
                    self.assertEqual(body.count(action),1)
                    self.assertLess(body.index(action),body.index('nix build --no-link --print-out-paths .#runtime.package'))
                    self.assertIn('artifact-id: ${{ needs.compiler-linux.outputs.shell-artifact-id }}',body)
                    self.assertIn('producer-attempt: ${{ needs.compiler-linux.outputs.producer-attempt }}',body)
                    continue
                if name not in users:
                    self.assertNotIn(action, body)
                    continue
                self.assertEqual(body.count(action), 1)
                self.assertLess(body.index('compiler_closure.py import'), body.index(action))
                self.assertLess(body.index(action), body.index('nix develop .#compiler'))
                self.assertIn('artifact-id: ${{ needs.compiler-linux.outputs.shell-artifact-id }}', body)
                self.assertIn('producer-attempt: ${{ needs.compiler-linux.outputs.producer-attempt }}', body)
                self.assertIn('actions: read', body)
        self.assertIn('export-shell: true', jobs['compiler-linux'])
        self.assertIn('export-shell: true', jobs['compiler-linux-b4'])
        self.assertNotIn('export-shell: true', jobs['compiler-darwin'])

    def test_shell_bundle_service_output_and_import_are_fail_closed(self):
        producer = (owner.ROOT/'.github/workflows/compiler-producer.yml').read_text()
        self.assertIn('value: ${{ jobs.compiler.outputs.shell-artifact-id }}', producer)
        self.assertIn('shell-artifact-id: ${{ steps.shell-upload.outputs.artifact-id }}', producer)
        self.assertIn('export --material compiler-shell', producer)
        self.assertEqual(producer.count('if: ${{ inputs.export-shell }}'), 2)
        action = (owner.ROOT/'.github/actions/import-compiler-shell/action.yml').read_text()
        script = textwrap.dedent(action.split('      run: |\n', 1)[1])
        # Execute the real configured Bash against boundary stubs, not a second
        # implementation. Missing identity, download and import failures stop.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'gh').write_text('#!/bin/bash\necho download >> "$EVENTS"\nexit "${DOWNLOAD_EXIT:-0}"\n')
            (root/'python3').write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> "$EVENTS"\nexit "${IMPORT_EXIT:-0}"\n')
            (root/'timeout').write_text('#!/bin/bash\nshift 2\nexec "$@"\n')
            (root/'sleep').write_text('#!/bin/bash\nexit 0\n')
            for name in ('gh', 'python3', 'timeout', 'sleep'):
                (root/name).chmod(0o755)
            env = dict(os.environ, PATH=str(root)+':'+os.environ['PATH'], EVENTS=str(root/'events'),
                RUNNER_TEMP=directory, ARTIFACT_ID='42', PRODUCER_ATTEMPT='2',
                REPOSITORY='betsudo/compact', SOURCE_SHA='b'*40, GITHUB_RUN_ID='10', GITHUB_RUN_ATTEMPT='3')
            for variable, value, expected_events in [('ARTIFACT_ID', '', 0), ('PRODUCER_ATTEMPT', '', 0), ('DOWNLOAD_EXIT', '71', 3), ('IMPORT_EXIT', '72', 2), ('IMPORT_EXIT', '0', 2)]:
                with self.subTest(variable=variable, value=value):
                    (root/'events').write_text('')
                    result = owner.subprocess.run(['bash', '-c', script], env=dict(env, **{variable: value}), capture_output=True, text=True)
                    self.assertEqual(result.returncode == 0, variable == 'IMPORT_EXIT' and value == '0')
                    events = (root/'events').read_text().splitlines()
                    self.assertEqual(len(events), expected_events)
                    if len(events) == 2:
                        self.assertIn('import --material compiler-shell --source-sha '+'b'*40+' --system x86_64-linux', events[1])
                        self.assertIn('--run-id 10 --run-attempt 3 --producer-attempt 2 --repository betsudo/compact --artifact-id 42', events[1])

    def test_consumers_keep_exact_platform_producers_and_complete_gates(self):
        caller = (owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        self.assertEqual(caller.count('uses: ./.github/workflows/compiler-producer.yml'), 3)
        self.assertIn('  compiler-linux-b4:', caller)
        self.assertIn('      compiler-material: compiler-b4', caller)
        self.assertIn('    needs: compiler-darwin', caller)
        self.assertIn('    needs: [license-check, source-preflight, python-controls, compiler-linux, fixture-freshness]', caller)
        for required in ('check_native_ci.sh', 'check_archive_consumer.py', 'check_rejections.py',
                         'cargo clippy --workspace', 'yarn test'):
            self.assertIn(required, caller)
        self.assertNotIn('continue-on-error', caller)
        self.assertIn('  pull_request:', caller.split('permissions:', 1)[0])
        self.assertNotIn('  push:', caller.split('permissions:', 1)[0])


class NestedProductWiringTests(unittest.TestCase):
    def test_component_vector_gate_requires_all_fifteen_proofs_and_parameters(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        linux = workflow.split('  component-vector-proof:\n', 1)[1].split('  outer-vector-proof:\n', 1)[0]
        before, step = linux.split('      - name: Qualify component-product Vector APIs and fifteen selected proofs\n', 1)
        step = step.split('      - name: Retain failed component-product Vector diagnostics', 1)[0]
        material = before.split('      - name: Prepare verified built-in proof material\n', 1)[1].split('      - name:', 1)[0]
        for k in (5, 6, 7, 8):
            self.assertIn('--parameter-k ' + str(k), material)
        self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC" --output "$RUNNER_TEMP/compact-component-product-vector-recipe"', step)
        self.assertIn('check_component_product_vector_proof.py --compiler-receipt "$RUNNER_TEMP/compact-component-product-vector-recipe/receipt.json"', step)
        self.assertIn('--ts-runtime "$TS_RUNTIME" --zkir "$ZKIR"', step)
        self.assertIn('ZKIR="$(nix build --no-link --print-out-paths .#zkir-v3)/bin/zkir"', step)
        self.assertNotIn('shutil.which("zkir")', step)
        self.assertLess(before.index('Import current component compiler and clean recipe'), before.index('Prepare verified built-in proof material'))
        for weakened in ('--prepare-only', 'continue-on-error', 'if:', '/lib/zkir'):
            self.assertNotIn(weakened, step)
        self.assertIn("steps.component_product_vector.outcome == 'failure'", linux)
        nested = workflow.split('  product-proofs:\n', 1)[1].split('  component-vector-proof:\n', 1)[0]
        self.assertNotIn('check_component_product_vector_proof.py', nested)
        self.assertEqual(workflow.count('check_component_product_vector_proof.py'), 1)
        self.assertIn('COMPONENT_VECTOR_RESULT: ${{ needs.component-vector-proof.result }}', workflow)
        self.assertIn('test "$COMPONENT_VECTOR_RESULT" = success', workflow)
        for role in ('recipe', 'proof'):
            self.assertGreaterEqual(linux.count('${{ runner.temp }}/compact-component-product-vector-' + role + '/'), 2)

    def test_outer_vector_gate_keeps_full_current_source_and_boundary_execution(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        linux = workflow.split('  outer-vector-proof:\n', 1)[1].split('  native-backend:\n', 1)[0]
        main = workflow.split('  build:\n', 1)[1].split('  product-proofs:\n', 1)[0]
        before, step = linux.split('      - name: Qualify outer-Vector product APIs and sixteen selected proofs\n', 1)
        step = step.split('      - name: Retain outer-Vector product proof diagnostics', 1)[0]
        self.assertIn('Import authenticated same-run compiler closure', before)
        self.assertIn('Prepare verified built-in proof material', before)
        material = before.split('      - name: Prepare verified built-in proof material\n', 1)[1].split('      - name:', 1)[0]
        for k in (5, 7, 8):
            self.assertIn('--parameter-k ' + str(k), material)
        self.assertLess(before.index('Import authenticated same-run compiler closure'), before.index('Prepare verified built-in proof material'))
        self.assertIn('ZKIR="$(env -u LD_LIBRARY_PATH nix build --no-link --print-out-paths .#zkir-v3)/bin/zkir"', step)
        self.assertNotIn('shutil.which("zkir")', step)
        self.assertIn('--ts-runtime "$TS_RUNTIME" --zkir "$ZKIR"', step)
        self.assertEqual(linux.count('check_outer_vector_product_proof.py'), 1)
        self.assertNotIn('check_outer_vector_product_semantics.py', linux)
        # The combined proof owner must actually call the complete native gate.
        proof_owner = (owner.ROOT / 'tools/compact-rust-backend/check_outer_vector_product_proof.py').read_text()
        self.assertIn('run_logged([sys.executable, str(Path(main_gate.__file__)),', proof_owner)
        self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC"', step)
        self.assertIn('check_outer_vector_product_proof.py --compiler-receipt "$RUNNER_TEMP/compact-outer-vector-product-recipe/receipt.json"', step)
        self.assertIn('--ts-runtime "$TS_RUNTIME"', step)
        for weakened in ('continue-on-error', 'if:', '--prepare-only', '/lib/zkir'):
            self.assertNotIn(weakened, step)
        upload = linux.split('      - name: Retain outer-Vector product proof diagnostics\n', 1)[1].split('      - name:', 1)[0]
        condition = next(line.strip()[4:] for line in upload.splitlines() if line.strip().startswith('if: '))
        self.assertEqual(condition, "always() && (steps.outer_vector_product_proof.outcome == 'success' || steps.outer_vector_product_proof.outcome == 'failure')")
        # The explicit always() removes GitHub's implicit success() dependency:
        # a successful gate must upload even when a subsequent step fails.
        for outcome, later_failed, expected in [('success', False, True), ('success', True, True), ('failure', True, True), ('skipped', True, False)]:
            with self.subTest(gate=outcome, later_failed=later_failed):
                expression = condition.replace('always()', 'True').replace('steps.outer_vector_product_proof.outcome', repr(outcome)).replace('&&', 'and').replace('||', 'or')
                self.assertEqual(eval(expression, {"__builtins__": {}}, {}), expected)
        self.assertNotIn('steps.runtime-packages', upload)
        self.assertNotIn('Qualify isolated witnessed functional SDK', linux)
        self.assertIn('Qualify isolated witnessed functional SDK', main)
        self.assertIn('product-proofs, component-vector-proof, outer-vector-proof, native-scenarios, native-backend, e2e-tests, build, constructor-vector, did-primitive-reducers, current-vector-native-legacy]', workflow)
        for role in ('recipe', 'proof'):
            self.assertEqual(linux.splitlines().count('            ${{ runner.temp }}/compact-outer-vector-product-' + role + '/'), 1)
        self.assertNotIn('Qualify component-product Vector APIs and fifteen selected proofs', main)
        product = workflow.split('  component-vector-proof:\n', 1)[1].split('  outer-vector-proof:\n', 1)[0]
        self.assertIn('Qualify component-product Vector APIs and fifteen selected proofs', product)
        self.assertIn('Qualify constant vector projection proofs', main)

    def test_outer_vector_literal_shell_forwards_tools_and_stops_on_failures(self):
        import os
        import subprocess
        import sys
        import textwrap
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        step = workflow.split('      - name: Qualify outer-Vector product APIs and sixteen selected proofs\n', 1)[1].split('      - name:', 1)[0]
        shell = textwrap.dedent(step.split('        run: |\n', 1)[1])
        # Execute the configured shell with observable command boundaries. This
        # is argument/failure propagation coverage, not a mock proof verdict.
        with tempfile.TemporaryDirectory(prefix='outer vector shell ') as directory:
            root = Path(directory)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            wrapper = '''import json, os, pathlib, sys
args = sys.argv[1:]
kind = pathlib.Path(sys.argv[0]).name
stage = 'recipe' if kind == 'python3' else ('zkir' if args[-1] == '.#zkir-v3' else ('runtime' if args[0] == 'build' else 'gate'))
with open(os.environ['TEST_LOG'], 'a') as log:
    log.write(json.dumps(dict(stage=stage, args=args, ld=os.environ.get('LD_LIBRARY_PATH'))) + "\\n")
if os.environ.get('TEST_FAIL') == stage:
    raise SystemExit({'recipe':71,'runtime':72,'zkir':73,'gate':74}[stage])
if stage == 'runtime': print('/mock/runtime-package')
if stage == 'zkir': print('/mock/zkir-package')
'''
            for name in ('python3', 'nix'):
                path = bin_dir / name
                path.write_text('#!' + sys.executable + '\n' + wrapper)
                path.chmod(0o755)
            for failure, expected in [('', 0), ('recipe', 71), ('zkir', 73), ('runtime', 72), ('gate', 74)]:
                with self.subTest(failure=failure):
                    log = root / ('log-' + (failure or 'success'))
                    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'],
                               TEST_LOG=str(log), TEST_FAIL=failure, COMPACTC='/mock/compiler with spaces/compactc',
                               RUNNER_TEMP=str(root / 'runner with spaces'), LD_LIBRARY_PATH='/untrusted/setup-python/lib')
                    result = subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell], env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    rows = [json.loads(line) for line in log.read_text().splitlines()]
                    stages = ['recipe', 'zkir', 'runtime', 'gate']
                    self.assertEqual([r['stage'] for r in rows], stages if not failure else stages[:stages.index(failure) + 1])
                    self.assertEqual(rows[0]['args'], ['tools/compact-rust-backend/record_compiler_recipe.py', '--compiler', env['COMPACTC'], '--output', env['RUNNER_TEMP'] + '/compact-outer-vector-product-recipe'])
                    for row in rows:
                        if row['stage'] in ('zkir', 'gate'):
                            self.assertIsNone(row['ld'])
                    if not failure:
                        self.assertEqual(rows[-1]['args'], ['develop', '.#compiler', '--command', 'python3', '-X', 'faulthandler', '-u', 'tools/compact-rust-backend/check_outer_vector_product_proof.py', '--compiler-receipt', env['RUNNER_TEMP'] + '/compact-outer-vector-product-recipe/receipt.json', '--ts-runtime', '/mock/runtime-package/lib/node_modules/@midnight-ntwrk/compact-runtime', '--zkir', '/mock/zkir-package/bin/zkir', '--output', env['RUNNER_TEMP'] + '/compact-outer-vector-product-proof'])

    def test_constructor_vector_literal_shell_forwards_tools_and_stops_on_failures(self):
        import os
        import subprocess
        import sys
        import textwrap
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        step = workflow.split('      - name: Qualify constructor Vector APIs and seventeen selected proof cases\n', 1)[1].split('      - name:', 1)[0]
        shell = textwrap.dedent(step.split('        run: |\n', 1)[1])
        # Execute the configured shell with observable command boundaries. This
        # is argument/failure propagation coverage, not a mock proof verdict.
        with tempfile.TemporaryDirectory(prefix='constructor vector shell ') as directory:
            root = Path(directory)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            wrapper = '''import json, os, pathlib, sys
args = sys.argv[1:]
kind = pathlib.Path(sys.argv[0]).name
if kind == 'python3':
    stage = 'recipe'
elif args[0] == 'build':
    stage = {'.#zkir-v3': 'zkir', '.#runtime.package': 'runtime'}[args[-1]]
else:
    stage = 'gate'
with open(os.environ['TEST_LOG'], 'a') as log:
    log.write(json.dumps(dict(stage=stage, args=args, ld=os.environ.get('LD_LIBRARY_PATH'), target=os.environ.get('CARGO_TARGET_DIR'))) + "\\n")
if os.environ.get('TEST_FAIL') == stage:
    raise SystemExit({'recipe':71,'runtime':72,'zkir':73,'gate':74}[stage])
if stage == 'runtime': print('/mock/runtime-package')
if stage == 'zkir': print('/mock/zkir-v3-package')
'''
            for name in ('python3', 'nix'):
                path = bin_dir / name
                path.write_text('#!' + sys.executable + '\n' + wrapper)
                path.chmod(0o755)
            for failure, expected in [('', 0), ('recipe', 71), ('zkir', 73), ('runtime', 72), ('gate', 74)]:
                with self.subTest(failure=failure):
                    log = root / ('log-' + (failure or 'success'))
                    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'],
                               TEST_LOG=str(log), TEST_FAIL=failure, COMPACTC='/mock/compiler with spaces/compactc',
                               RUNNER_TEMP=str(root / 'runner with spaces'), CARGO_TARGET_DIR='/mock/existing-shared-target', LD_LIBRARY_PATH='/untrusted/setup-python/lib')
                    result = subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell], env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    rows = [json.loads(line) for line in log.read_text().splitlines()]
                    stages = ['recipe', 'zkir', 'runtime', 'gate']
                    self.assertEqual([r['stage'] for r in rows], stages if not failure else stages[:stages.index(failure) + 1])
                    self.assertEqual(rows[0]['args'], ['tools/compact-rust-backend/record_compiler_recipe.py', '--compiler', env['COMPACTC'], '--output', env['RUNNER_TEMP'] + '/compact-constructor-vector-recipe'])
                    for row in rows:
                        if row['stage'] == 'gate':
                            self.assertIsNone(row['ld'])
                    for row in rows:
                        self.assertEqual(row['target'], env['RUNNER_TEMP'] + '/compact-constructor-vector-target' if row['stage']=='gate' else env['CARGO_TARGET_DIR'])
                    if not failure:
                        self.assertEqual(rows[-1]['args'], ['develop', '.#compiler', '--command', 'python3', '-X', 'faulthandler', '-u', 'tools/compact-rust-backend/check_constructor_vector_proof.py', '--compiler-receipt', env['RUNNER_TEMP'] + '/compact-constructor-vector-recipe/receipt.json', '--ts-runtime', '/mock/runtime-package/lib/node_modules/@midnight-ntwrk/compact-runtime', '--zkir', '/mock/zkir-v3-package/bin/zkir', '--output', env['RUNNER_TEMP'] + '/compact-constructor-vector-proof'])

    def test_constructor_gate_requires_material_full_execution_and_diagnostics(self):
        workflow=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        linux=workflow.split('  constructor-vector:\n',1)[1].split('  source-preflight:\n',1)[0]
        before,step=linux.split('      - name: Qualify constructor Vector APIs and seventeen selected proof cases\n',1)
        step=step.split('      - name:',1)[0]
        self.assertIn('Prepare verified built-in proof material',before)
        self.assertIn('Import authenticated same-run compiler closure',before)
        self.assertIn('Resolve locked ledger proof fixtures',before)
        self.assertIn('id: constructor_vector_proof',step)
        self.assertIn('check_constructor_vector_proof.py --compiler-receipt',step)
        self.assertIn('CARGO_TARGET_DIR="$RUNNER_TEMP/compact-constructor-vector-target" env -u LD_LIBRARY_PATH',step)
        for weakened in ('if:','continue-on-error','--prepare-only','/lib/zkir'):
            self.assertNotIn(weakened,step)
        upload=linux.split('      - name: Retain constructor Vector proof diagnostics\n',1)[1].split('      - name:',1)[0]
        condition=next(line.strip()[4:] for line in upload.splitlines() if line.strip().startswith('if: '))
        self.assertEqual(condition,"always() && (steps.constructor_vector_proof.outcome == 'success' || steps.constructor_vector_proof.outcome == 'failure')")
        for outcome,expected in [('success',True),('failure',True),('skipped',False),('cancelled',False)]:
            with self.subTest(outcome=outcome):
                expression=condition.replace('always()','True').replace('steps.constructor_vector_proof.outcome',repr(outcome)).replace('&&','and').replace('||','or')
                self.assertEqual(eval(expression,{"__builtins__":{}},{}),expected)
        self.assertIn('${{ runner.temp }}/compact-constructor-vector-recipe/',upload)
        self.assertIn('${{ runner.temp }}/compact-constructor-vector-proof/',upload)
        self.assertIn('!${{ runner.temp }}/compact-constructor-vector-proof/**/cargo-target/**',upload)
        legacy=workflow.split('  build:\n',1)[1].split('  product-proofs:\n',1)[0]
        self.assertNotIn('constructor_vector_proof', legacy)
        self.assertIn('Qualify isolated witnessed functional SDK',legacy)
        self.assertIn('Qualify component-product Vector APIs and fifteen selected proofs',workflow)
        self.assertIn('Qualify wide-zero multiplication proofs',legacy)

    def constructor_equality_step(self):
        # The stable step id owns the shell; a descriptive name may change.
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        marker = '        id: constructor_equality_proof\n'
        self.assertEqual(workflow.count(marker), 1)
        index = workflow.index(marker)
        start = workflow.rfind('      - name:', 0, index)
        end = workflow.find('      - name:', index)
        self.assertGreaterEqual(start, 0)
        return workflow, workflow[start:end if end >= 0 else None]

    def test_constructor_equality_literal_shell_forwards_tools_and_stops_on_failures(self):
        import os
        import subprocess
        import sys
        import textwrap
        workflow, step = self.constructor_equality_step()
        shell = textwrap.dedent(step.split('        run: |\n', 1)[1])
        # Execute the configured shell with observable command boundaries. This
        # is argument/failure propagation coverage, not a mock proof verdict.
        with tempfile.TemporaryDirectory(prefix='constructor equality shell ') as directory:
            root = Path(directory)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            wrapper = '''import json, os, pathlib, sys
args = sys.argv[1:]
kind = pathlib.Path(sys.argv[0]).name
if kind == 'python3':
    stage = 'recipe'
elif args[0] == 'build':
    stage = {'.#zkir-v3': 'zkir', '.#runtime.package': 'runtime'}[args[-1]]
else:
    stage = 'scope' if 'tools/compact-rust-backend/check_constructor_tuple_equality_scope.py' in args else 'gate'
with open(os.environ['TEST_LOG'], 'a') as log:
    log.write(json.dumps(dict(stage=stage, args=args, ld=os.environ.get('LD_LIBRARY_PATH'), target=os.environ.get('CARGO_TARGET_DIR'))) + "\\n")
if os.environ.get('TEST_FAIL') == stage:
    raise SystemExit({'recipe':71,'runtime':72,'zkir':73,'gate':74,'scope':75}[stage])
if stage == 'runtime': print('/mock/runtime-package')
if stage == 'zkir': print('/mock/zkir-v3-package')
'''
            for name in ('python3', 'nix'):
                path = bin_dir / name
                path.write_text('#!' + sys.executable + '\n' + wrapper)
                path.chmod(0o755)
            for failure, expected in [('', 0), ('recipe', 71), ('scope', 75), ('zkir', 73), ('runtime', 72), ('gate', 74)]:
                with self.subTest(failure=failure):
                    log = root / ('log-' + (failure or 'success'))
                    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'],
                               TEST_LOG=str(log), TEST_FAIL=failure, COMPACTC='/mock/compiler with spaces/compactc',
                               RUNNER_TEMP=str(root / 'runner with spaces'), CARGO_TARGET_DIR='/mock/existing-shared-target', LD_LIBRARY_PATH='/untrusted/setup-python/lib')
                    result = subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell], env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    rows = [json.loads(line) for line in log.read_text().splitlines()]
                    stages = ['recipe', 'scope', 'zkir', 'runtime', 'gate']
                    self.assertEqual([r['stage'] for r in rows], stages if not failure else stages[:stages.index(failure) + 1])
                    self.assertEqual(rows[0]['args'], ['tools/compact-rust-backend/record_compiler_recipe.py', '--compiler', env['COMPACTC'], '--output', env['RUNNER_TEMP'] + '/compact-constructor-equality-recipe'])
                    for row in rows:
                        if row['stage'] in ('scope', 'gate'):
                            self.assertIsNone(row['ld'])
                    for row in rows:
                        self.assertEqual(row['target'], env['RUNNER_TEMP'] + '/compact-constructor-equality-target' if row['stage']=='gate' else env['CARGO_TARGET_DIR'])
                    if not failure:
                        self.assertEqual(rows[1]['args'], ['develop', '.#compiler', '--command', 'python3', '-X', 'faulthandler', '-u', 'tools/compact-rust-backend/check_constructor_tuple_equality_scope.py', '--compiler-receipt', env['RUNNER_TEMP'] + '/compact-constructor-equality-recipe/receipt.json', '--output', env['RUNNER_TEMP'] + '/compact-constructor-tuple-scope'])
                        self.assertEqual(rows[-1]['args'], ['develop', '.#compiler', '--command', 'python3', '-X', 'faulthandler', '-u', 'tools/compact-rust-backend/check_constructor_equality_proof.py', '--compiler-receipt', env['RUNNER_TEMP'] + '/compact-constructor-equality-recipe/receipt.json', '--ts-runtime', '/mock/runtime-package/lib/node_modules/@midnight-ntwrk/compact-runtime', '--zkir', '/mock/zkir-v3-package/bin/zkir', '--output', env['RUNNER_TEMP'] + '/compact-constructor-equality-proof'])

    def test_constructor_equality_gate_requires_material_full_execution_and_diagnostics(self):
        workflow=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        linux=workflow.split('  build:\n',1)[1]
        _,step=self.constructor_equality_step()
        before=linux[:linux.index(step)]
        self.assertIn('Prepare verified built-in proof material',before)
        self.assertIn('Import authenticated same-run compiler closure',before)
        self.assertIn('Resolve locked ledger proof fixtures',before)
        self.assertEqual(linux.count('        id: constructor_equality_proof\n'),1)
        self.assertNotIn('id: constructor_vector_proof',linux)
        required=workflow.split('  complete:\n',1)[1]
        self.assertIn('needs.constructor-vector.result',required)
        self.assertIn('needs.build.result',required)
        self.assertIn('id: constructor_equality_proof',step)
        self.assertIn('check_constructor_equality_proof.py --compiler-receipt',step)
        self.assertIn('CARGO_TARGET_DIR="$RUNNER_TEMP/compact-constructor-equality-target" env -u LD_LIBRARY_PATH',step)
        for weakened in ('if:','continue-on-error','--prepare-only','/lib/zkir'):
            self.assertNotIn(weakened,step)
        upload=linux.split('      - name: Retain constructor equality proof diagnostics\n',1)[1].split('      - name:',1)[0]
        condition=next(line.strip()[4:] for line in upload.splitlines() if line.strip().startswith('if: '))
        self.assertEqual(condition,"always() && (steps.constructor_equality_proof.outcome == 'success' || steps.constructor_equality_proof.outcome == 'failure')")
        for outcome,expected in [('success',True),('failure',True),('skipped',False),('cancelled',False)]:
            with self.subTest(outcome=outcome):
                expression=condition.replace('always()','True').replace('steps.constructor_equality_proof.outcome',repr(outcome)).replace('&&','and').replace('||','or')
                self.assertEqual(eval(expression,{"__builtins__":{}},{}),expected)
        self.assertIn('${{ runner.temp }}/compact-constructor-equality-recipe/',upload)
        self.assertIn('${{ runner.temp }}/compact-constructor-equality-proof/',upload)
        self.assertIn('!${{ runner.temp }}/compact-constructor-equality-proof/**/cargo-target/**',upload)
        self.assertLess(linux.index('Retain constructor equality proof diagnostics'),linux.index('Qualify isolated witnessed functional SDK'))
        self.assertIn('Qualify component-product Vector APIs and fifteen selected proofs',workflow)
        self.assertIn('Qualify wide-zero multiplication proofs',linux)

    def test_source_map_gate_is_required_and_retains_publication_evidence(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        api = workflow.split('  generated-api:\n', 1)[1].split('  build:\n', 1)[0]
        before, step = api.split('      - name: Check complete Counter source-map publication\n', 1)
        step = step.split('      - name: Package source-map publication diagnostics', 1)[0]
        self.assertIn('Import authenticated same-run compiler closure', before)
        self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC"', step)
        self.assertIn('check_source_map_publication.py --compiler-receipt "$RUNNER_TEMP/compact-source-map-recipe/receipt.json"', step)
        for weakened in ('continue-on-error', 'if:', '--prepare-only', '/lib/zkir'):
            self.assertNotIn(weakened, step)
        upload = api.split('      - name: Retain source-map publication diagnostics\n', 1)[1].split('      - name:', 1)[0]
        self.assertIn("if: always() && (steps.source_map_publication.outcome == 'success' || steps.source_map_publication.outcome == 'failure')", upload)
        self.assertNotIn('steps.runtime-packages', upload)
        self.assertIn('test "$GENERATED_API_RESULT" = success', workflow)
        self.assertIn('path: ${{ runner.temp }}/compact-source-map-diagnostics.tar.gz', upload)
        self.assertNotIn('compact-source-map-publication/', upload)
        self.assertIn('Qualify component-product Vector APIs and fifteen selected proofs', workflow)

    def test_required_compiler_status_fails_closed_for_every_dependency_outcome(self):
        import itertools
        import re
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        required = workflow.split('  complete:\n', 1)[1]
        self.assertIn('name: Build and test compiler', required)
        self.assertEqual(workflow.count('name: Build and test compiler\n'), 1)
        self.assertIn('constructor-vector, did-primitive-reducers, current-vector-native-legacy]', required)
        self.assertIn('CONSTRUCTOR_RESULT: ${{ needs.constructor-vector.result }}', required)
        self.assertIn('DID_REDUCERS_RESULT: ${{ needs.did-primitive-reducers.result }}', required)
        self.assertIn("DID_REDUCERS_REQUESTED: ${{ github.event_name == 'workflow_dispatch' && inputs.run_did_primitive_reducers }}", required)
        self.assertIn('if: ${{ always() }}', required)
        self.assertNotIn('continue-on-error', workflow)
        shell = textwrap.dedent(required.split('        run: |\n', 1)[1])
        all_names = re.findall(r'test "\$([A-Z0-9_]+)" = success', shell)
        self.assertEqual(len(all_names), len(set(all_names)))
        self.assertIn('CONSTRUCTOR_RESULT', all_names)
        self.assertIn('PYTHON_RESULT', all_names)
        self.assertIn('DID_REDUCERS_RESULT', all_names)
        names = ('LICENSE_RESULT', 'PRODUCER_RESULT', 'NATIVE_RESULT', 'CONSTRUCTOR_RESULT')
        baseline = dict.fromkeys(all_names, 'success')
        # Preserve the original four-owner combination coverage and require
        # the merged graph's other owners to succeed at the same time. The
        # opt-in DID owner must be skipped normally and succeed when requested.
        for requested in (False, True):
            did_status = 'success' if requested else 'skipped'
            for outcomes in itertools.product(('success', 'failure', 'skipped', 'cancelled', ''), repeat=4):
                with self.subTest(requested=requested, outcomes=outcomes):
                    env = dict(os.environ, **(baseline | dict(zip(names, outcomes)) |
                        {'DID_REDUCERS_REQUESTED': str(requested).lower(),
                         'DID_REDUCERS_RESULT': did_status}))
                    run = owner.subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell],
                                               env=env, capture_output=True, timeout=10)
                    self.assertEqual(run.returncode == 0, all(x == 'success' for x in outcomes))
            for status in ('success', 'failure', 'skipped', 'cancelled', ''):
                with self.subTest(requested=requested, did_status=status):
                    env = dict(os.environ, **(baseline |
                        {'DID_REDUCERS_REQUESTED': str(requested).lower(),
                         'DID_REDUCERS_RESULT': status}))
                    run = owner.subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell],
                                               env=env, capture_output=True, timeout=10)
                    self.assertEqual(run.returncode == 0, status == did_status)
        for status in ('success', 'failure', 'skipped', 'cancelled', ''):
            with self.subTest(python_status=status):
                env = dict(os.environ, **(baseline | {
                    'PYTHON_RESULT': status, 'DID_REDUCERS_REQUESTED': 'false',
                    'DID_REDUCERS_RESULT': 'skipped'}))
                run = owner.subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell],
                                           env=env, capture_output=True, timeout=10)
                self.assertEqual(run.returncode == 0, status == 'success')

    def test_required_product_jobs_run_every_migrated_ledger9_gate(self):
        import re
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        jobs = {
            'product-proofs': ('compact-nested-component-products-recipe', (
                'stateful_local_vector_widening', 'stateful_vector_value_widening')),
            'component-vector-proof': ('compact-component-product-vector-recipe', (
                'stateful_product_vector_widening', 'direct_stateful_vector_literal_returns', 'fold_vector_result_widening', 'vector_alias_source_widening')),
            'outer-vector-proof': ('compact-outer-vector-product-recipe', (
                'vector_product_elements', 'aggregate_literal_projection_widening', 'struct_member_literal_widening')),
        }
        complete = workflow.split('  complete:\n', 1)[1]
        for job, (recipe, gates) in jobs.items():
            with self.subTest(job=job):
                self.assertIn(f'needs.{job}.result', complete)
                steps = re.split(r'^  [a-z][a-z-]+:\n', workflow.split(f'  {job}:\n', 1)[1],
                                 maxsplit=1, flags=re.M)[0]
                self.assertIn('runs-on: ubuntu-latest', steps)
                configured = steps.split('      - name: Qualify migrated Ledger 9 Vector proofs\n', 1)[1].split('      - name:', 1)[0]
                shell = textwrap.dedent(configured.split('        run: |\n', 1)[1])
                owner.subprocess.run(['bash', '-n'], input=shell, text=True, check=True)
                self.assertIn(f'for gate in {" ".join(gates)}; do', shell)
                if job=='component-vector-proof':
                    self.assertIn(f'receipt="$RUNNER_TEMP/{recipe}/receipt.json"',shell)
                    self.assertIn('if [ "$gate" = stateful_product_vector_widening ]; then receipt="$RUNNER_TEMP/compact-nested-component-products-recipe/receipt.json"; fi',shell)
                    self.assertIn('--compiler-receipt "$receipt"',shell)
                else:self.assertIn(f'--compiler-receipt "$RUNNER_TEMP/{recipe}/receipt.json"',shell)
                self.assertIn('check_${gate}_proof.py', shell)
                self.assertEqual(shell.count('--current-readable-raw '), 1)
                self.assertIn('--ts-runtime "$TS_RUNTIME" --zkir "$ZKIR"', shell)
                self.assertNotIn('--prepare-only', shell)
                self.assertIn('${{ runner.temp }}/compact-ledger9-vector-proofs/', steps)

    def test_constructor_is_an_independent_required_same_producer_consumer(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        constructor = workflow.split('  constructor-vector:\n', 1)[1].split('  source-preflight:\n', 1)[0]
        legacy = workflow.split('  build:\n', 1)[1].split('  product-proofs:\n', 1)[0]
        for consumer in (constructor, legacy):
            self.assertIn('compiler-linux', consumer.split('    steps:',1)[0])
            self.assertIn("if: ${{ !cancelled() && needs.", consumer)
            self.assertIn('needs.compiler-linux.outputs.artifact-id', consumer)
            self.assertIn('needs.compiler-linux.outputs.producer-attempt', consumer)
            self.assertIn('--source-sha "$SOURCE_SHA" --system x86_64-linux', consumer)
            self.assertIn('--run-id "$GITHUB_RUN_ID" --run-attempt "$GITHUB_RUN_ATTEMPT"', consumer)
            self.assertIn('ref: ${{ github.sha }}', consumer)
        self.assertIn('needs: [license-check, source-preflight, python-controls, compiler-linux]', constructor)
        self.assertIn('timeout-minutes: 180', constructor)
        self.assertIn("skip_cache: 'true'", constructor)
        self.assertNotIn('secrets.', constructor)
        self.assertNotIn('CARGO_TARGET_DIR: ${{ runner.', constructor)
        self.assertIn('Select external Cargo bootstrap target', constructor)
        self.assertNotIn('Qualify outer-Vector product APIs', constructor)
        self.assertIn('Check and test native Rust backend', workflow.split('  native-backend:\n',1)[1].split('  e2e-tests:\n',1)[0])
        self.assertIn('Rehearse Rust runtime packages', workflow.split('  generated-api:\n',1)[1].split('  build:\n',1)[0])
        self.assertIn('Test E2E', workflow.split('  e2e-tests:\n',1)[1])

    def test_constructor_bootstrap_target_uses_runtime_environment(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        constructor = workflow.split('  constructor-vector:\n', 1)[1].split('  source-preflight:\n', 1)[0]
        start = constructor.index('      - name: Select external Cargo bootstrap target\n')
        self.assertLess(start, constructor.index('      - name: Resolve locked ledger proof fixtures'))
        step = constructor[start:].split('      - name:', 2)[1]
        shell = textwrap.dedent(step.split('        run: |\n', 1)[1])
        with tempfile.TemporaryDirectory(prefix='runner temp $quote with spaces ') as directory:
            root = Path(directory)
            exported = root / 'github-env'
            run = owner.subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell],
                                       env=dict(os.environ, RUNNER_TEMP=str(root), GITHUB_ENV=str(exported)),
                                       capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(exported.read_text(),
                             'CARGO_TARGET_DIR=' + str(root / 'constructor-vector-bootstrap-target') + '\n')

    def test_literal_source_map_packaging_preserves_names_bytes_and_partial_failures(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        step = workflow.split('      - name: Package source-map publication diagnostics\n', 1)[1].split('      - name:', 1)[0]
        self.assertIn("if: always() && (steps.source_map_publication.outcome == 'success' || steps.source_map_publication.outcome == 'failure')", step)
        self.assertNotIn('continue-on-error', step)
        script = textwrap.dedent(step.split('        run: |\n', 1)[1])
        # Execute the literal workflow shell on physical adversarial paths. The
        # archive transports diagnostics; it does not normalize test inputs.
        with tempfile.TemporaryDirectory(prefix='archive quote" β ') as temporary:
            root = Path(temporary)
            env = dict(os.environ, RUNNER_TEMP=str(root))
            archive = root / 'compact-source-map-diagnostics.tar.gz'
            result = owner.subprocess.run(['bash', '-e', '-c', script], env=env, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(archive.exists())
            recipe = root / 'compact-source-map-recipe/receipt.json'
            recipe.parent.mkdir()
            recipe.write_bytes(b'{"partial":true}\n')
            result = owner.subprocess.run(['bash', '-e', '-c', script], env=env, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with tarfile.open(archive) as retained:
                self.assertEqual(retained.extractfile(recipe.relative_to(root).as_posix()).read(), recipe.read_bytes())
            publication = root / 'compact-source-map-publication'
            publication.mkdir()
            names = ['combined-literal"quote β space-relative-absolute.stderr', 'line\nbreak:*.stdout', 'maps/quote" β /main.js.map', 'nested/cargo-target/retain.txt']
            expected = {recipe.relative_to(root).as_posix(): recipe.read_bytes()}
            for name in names:
                path = publication / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'raw\r\n\xff\x00')
                expected[path.relative_to(root).as_posix()] = path.read_bytes()
            excluded = publication / 'cargo-target/debug/build-output'
            excluded.parent.mkdir(parents=True)
            excluded.write_bytes(b'reproducible build material')
            result = owner.subprocess.run(['bash', '-e', '-c', script], env=env, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with tarfile.open(archive) as retained:
                files = {item.name: retained.extractfile(item).read() for item in retained if item.isfile()}
            self.assertEqual(files, expected)
            # A packaging error remains a real CI failure.
            mock_bin = root / 'mock-bin'
            mock_bin.mkdir()
            tar = mock_bin / 'tar'
            tar.write_text('#!/bin/sh\nexit 7\n')
            tar.chmod(0o755)
            result = owner.subprocess.run(['bash', '-e', '-c', script], env=dict(env, PATH=str(mock_bin) + os.pathsep + env['PATH']), capture_output=True)
            self.assertEqual(result.returncode, 7)

    def test_nested_component_gate_keeps_required_material_and_fresh_proof_execution(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        linux = workflow.split('  build:\n', 1)[1]
        before, step = linux.split('      - name: Qualify nested component product APIs and four selected proofs\n', 1)
        step = step.split('      - name: Retain failed nested component product diagnostics', 1)[0]
        material = before.split('      - name: Prepare verified built-in proof material\n', 1)[1].split('      - name:', 1)[0]
        for k in (6, 7, 8):
            self.assertIn('--parameter-k ' + str(k), material)
        self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC" --output "$RUNNER_TEMP/compact-nested-component-products-recipe"', step)
        self.assertIn('check_nested_component_products_proof.py --compiler-receipt "$RUNNER_TEMP/compact-nested-component-products-recipe/receipt.json"', step)
        self.assertIn('--ts-runtime "$TS_RUNTIME" --zkir "$ZKIR"', step)
        self.assertIn('ZKIR="$(nix build --no-link --print-out-paths .#zkir-v3)/bin/zkir"', step)
        self.assertNotIn('shutil.which("zkir")', step)
        for weakened in ('--prepare-only', 'continue-on-error', 'if:', '/lib/zkir'):
            self.assertNotIn(weakened, step)
        self.assertIn("steps.nested_component_products.outcome == 'failure'", linux)
        self.assertIn('${{ runner.temp }}/compact-nested-component-products-recipe/', linux)
        self.assertIn('${{ runner.temp }}/compact-nested-component-products-proof/', linux)

    def test_full_linux_gate_uses_current_imported_compiler_and_complete_proofs(self):
        workflow = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        linux = workflow.split('  product-proofs:\n', 1)[1].split('  outer-vector-proof:\n', 1)[0]
        before, step = linux.split('      - name: Qualify complete nested-product APIs and selected proofs\n', 1)
        step = step.split('      - name: Retain failed nested-product', 1)[0]
        self.assertIn('--prepare-proof-material --parameter-k 6 --parameter-k 8', before)
        self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC"', step)
        launcher = (owner.ROOT / 'tools/compact-rust-backend/pr841_first_owner_launcher.py').read_bytes()
        self.assertIn('pr841_first_owner_launcher.py', step)
        self.assertIn('nix develop .#compiler --command /usr/bin/env -u LD_LIBRARY_PATH -u NODE_PATH -u NODE_OPTIONS /usr/bin/python3.14', step)
        self.assertIn(hashlib.sha256(launcher).hexdigest(), step)
        self.assertIn('OWNER = "tools/compact-rust-backend/check_vector_component_products_proof.py"',
                      launcher.decode())
        self.assertIn('path = OWNER if action == "owner" else CHILD', launcher.decode())
        self.assertIn(' owner ', step)
        self.assertIn('--compiler-receipt "$RUNNER_TEMP/compact-vector-component-products-recipe/receipt.json"', step)
        self.assertIn('ZKIR="$(nix build --no-link --print-out-paths .#zkir-v3)/bin/zkir"', step)
        self.assertNotIn('shutil.which("zkir")', step)
        self.assertIn('--zkir "$ZKIR"', step)
        self.assertNotIn('/lib/zkir', step)
        self.assertNotIn('if:', step)
        self.assertNotIn('--prepare-only', step)
        self.assertNotIn('continue-on-error', step)
        self.assertIn('steps.vector_component_products.outcome == \'failure\'', linux)
        self.assertIn('vector-component-products-failure-${{ github.sha }}-attempt-${{ github.run_attempt }}', linux)
        self.assertGreaterEqual(linux.count('${{ runner.temp }}/compact-vector-component-products-proof/'), 2)
        license_job = workflow.split('  license-check:\n', 1)[1].split('  build:\n', 1)[0]
        self.assertIn('python3 -m unittest discover -s scripts -p test_header_regressions.py', license_job)
        self.assertLess(license_job.index('Test exact header-regression accounting'),
                        license_job.index('Reject new header violations on pull requests'))


class ShellDownloadControls(unittest.TestCase):
    """Execute the composite shell with transport/import boundaries stubbed."""

    def test_bounded_retries_discard_partial_downloads_and_fail_closed(self):
        action = (owner.ROOT / '.github/actions/import-compiler-shell/action.yml').read_text()
        shell = textwrap.dedent(action.split('      run: |\n', 1)[1])
        stub = r'''
import json, os, pathlib, sys
name = pathlib.Path(sys.argv[0]).name
root = pathlib.Path(os.environ['RUNNER_TEMP'])
with (root/'commands.jsonl').open('a') as stream:
    stream.write(json.dumps([name, *sys.argv[1:]])+'\n')
if name == 'timeout':
    assert sys.argv[1:4] == ['--kill-after=10s', '10m', 'gh']
    count_file = root/'attempts'
    count = int(count_file.read_text())+1 if count_file.exists() else 1
    count_file.write_text(str(count))
    if os.environ['CASE'] == 'timeout' and count == 1:
        print('timed-out partial transfer')
        sys.exit(124)
    os.execvp('gh', ['gh', *sys.argv[4:]])
elif name == 'gh':
    assert sys.argv[1:] == ['api', 'repos/betsudo/compact/actions/artifacts/42/zip']
    count = int((root/'attempts').read_text())
    if os.environ['CASE'] == 'exhausted' or (os.environ['CASE'] == 'retry' and count == 1):
        print('incomplete archive')
        sys.exit(42)
    print('complete archive')
elif name == 'python3':
    assert (root/'compiler-shell-material.zip').read_text() == 'complete archive\n'
    assert not (root/'compiler-shell-material.zip.partial').exists()
    assert sys.argv[1:6] == ['-B', '.github/scripts/compiler_closure.py', 'import', '--material', 'compiler-shell']
    for flag, value in [('--source-sha', 'b'*40), ('--system', 'x86_64-linux'),
                        ('--run-id', '1'), ('--run-attempt', '2'),
                        ('--producer-attempt', '1'), ('--repository', 'betsudo/compact'),
                        ('--artifact-id', '42')]:
        assert sys.argv[sys.argv.index(flag)+1] == value
    if os.environ['CASE'] == 'import-refused':
        sys.exit(43)
elif name != 'sleep':
    raise AssertionError(name)
'''
        for case, attempts, imported, code in [('success', 1, True, 0), ('retry', 2, True, 0),
                ('timeout', 2, True, 0), ('exhausted', 3, False, 1), ('import-refused', 1, True, 43)]:
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix='shell download ') as directory:
                root = Path(directory)
                bindir = root/'stub tools'
                bindir.mkdir()
                for name in ('timeout', 'gh', 'python3', 'sleep'):
                    executable = bindir/name
                    executable.write_text('#!'+owner.sys.executable+'\n'+textwrap.dedent(stub))
                    executable.chmod(0o755)
                env = dict(os.environ, PATH=str(bindir)+os.pathsep+os.environ['PATH'],
                           RUNNER_TEMP=str(root), CASE=case, ARTIFACT_ID='42',
                           PRODUCER_ATTEMPT='1', GH_TOKEN='boundary-placeholder',
                           REPOSITORY='betsudo/compact', SOURCE_SHA='b'*40,
                           GITHUB_RUN_ID='1', GITHUB_RUN_ATTEMPT='2')
                result = owner.subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', shell],
                                              env=env, capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(int((root/'attempts').read_text()), attempts)
                commands = [json.loads(line) for line in (root/'commands.jsonl').read_text().splitlines()]
                self.assertEqual(sum(command[0] == 'python3' for command in commands), int(imported))
                self.assertFalse((root/'compiler-shell-material.zip.partial').exists())
                self.assertEqual((root/'compiler-shell-material.zip').exists(), imported)
                if code == 0:
                    self.assertIn('authentication, evaluation and import completed', result.stdout)
                elif not imported:
                    self.assertIn('exhausted three bounded attempts', result.stderr)
                else:
                    self.assertNotIn('authentication, evaluation and import completed', result.stdout)
                self.assertNotIn('boundary-placeholder', result.stdout+result.stderr)


class RunnerResourceControls(unittest.TestCase):
    """Exercise the configured admission decisions; never run builds/proofs."""
    def jobs(self):
        import re
        text = (owner.ROOT / '.github/workflows/build-compiler.yml').read_text()
        return dict(re.findall(r'^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)',
                               text.split('\njobs:\n', 1)[1], re.M | re.S))

    def test_expensive_jobs_require_every_declared_prerequisite_success(self):
        import itertools
        import re
        jobs = self.jobs()
        full = ['license-check', 'source-preflight', 'python-controls', 'compiler-linux', 'fixture-freshness']
        expected = {name: full for name in ('generated-api', 'build', 'product-proofs',
                    'component-vector-proof', 'outer-vector-proof', 'native-scenarios', 'native-backend')}
        expected['component-vector-proof'] = full + ['current-vector-native-legacy']
        expected.update({name: ['compiler-linux'] for name in ('compiler-tests', 'package-outputs', 'e2e-tests')})
        expected['fixture-freshness'] = ['compiler-linux', 'compiler-linux-b4']
        expected['compiler-tests-b4'] = ['compiler-linux', 'compiler-linux-b4']
        expected.update({'constructor-vector': ['license-check', 'source-preflight', 'python-controls', 'compiler-linux'],
                         'python-controls': ['license-check', 'source-preflight'],
                         'workspace-rust': ['license-check', 'source-preflight']})
        for name, deps in expected.items():
            with self.subTest(job=name):
                header = jobs[name].split('    steps:', 1)[0]
                configured = re.search(r'^    needs: (.+)$', header, re.M).group(1).strip('[]').split(',')
                self.assertEqual([x.strip() for x in configured], deps)
                condition = re.search(r'^    if: \$\{\{ (.*) \}\}$', header, re.M).group(1)
                self.assertEqual(set(re.findall(r'needs\.([\w-]+)\.result', condition)), set(deps))
                expression = re.sub(r'needs\.([\w-]+)\.result', lambda m: 'states['+repr(m[1])+']', condition)
                expression = expression.replace('!cancelled()', 'not cancelled').replace('&&', ' and ')
                samples = [dict.fromkeys(deps, 'success')]
                samples += [dict.fromkeys(deps, 'success') | {dep: failed}
                            for dep in deps for failed in ('failure', 'cancelled', 'skipped', '')]
                for states in samples:
                    for cancelled in (False, True):
                        actual = eval(expression, {'__builtins__': {}}, dict(states=states, cancelled=cancelled))
                        self.assertEqual(actual, not cancelled and all(s == 'success' for s in states.values()))
        did = jobs['did-primitive-reducers']
        did_header = did.split('    steps:', 1)[0]
        self.assertIn('needs: [compiler-linux, build]', did_header)
        condition = re.search(r'^    if: \$\{\{ (.*) \}\}$', did_header, re.M).group(1)
        self.assertEqual(set(re.findall(r'needs\.([\w-]+)\.result', condition)),
                         {'compiler-linux', 'build'})
        expression = re.sub(r'needs\.([\w-]+)\.result',
                            lambda m: 'states['+repr(m[1])+']', condition)
        expression = (expression.replace('!cancelled()', 'not cancelled')
                     .replace('&&', ' and ').replace('github.event_name', 'event')
                     .replace('inputs.run_did_primitive_reducers', 'requested'))
        for event, requested, producer, build, cancelled in itertools.product(
                ('pull_request', 'workflow_dispatch'), (False, True),
                ('success', 'failure', 'cancelled', 'skipped', ''),
                ('success', 'failure', 'cancelled', 'skipped', ''), (False, True)):
            states = {'compiler-linux': producer, 'build': build}
            actual = eval(expression, {'__builtins__': {}},
                          dict(states=states, event=event, requested=requested, cancelled=cancelled))
            self.assertEqual(actual, not cancelled and event == 'workflow_dispatch'
                             and requested and producer == build == 'success')
        # Failed/skipped consumers must still fail the existing always-run gate.
        complete = jobs['complete']
        self.assertIn('if: ${{ always() }}', complete)
        required = re.search(r'^    needs: \[(.+)\]$', complete, re.M).group(1)
        self.assertEqual({x.strip() for x in required.split(',')},
                         set(expected) | {'license-check', 'source-preflight',
                                          'compiler-linux', 'compiler-linux-b4', 'did-primitive-reducers', 'current-vector-native-legacy'})
        self.assertNotIn('continue-on-error', complete)

    def test_native_vector_actual_dag_owner_move_and_authority_order(self):
        import re
        jobs=self.jobs();native=jobs['current-vector-native-legacy'];component=jobs['component-vector-proof'];product=jobs['product-proofs']
        header=native.split('    steps:',1)[0]
        self.assertIn('name: Current original Vector owners',header)
        self.assertIn('runs-on: ubuntu-latest',header)
        self.assertIn('needs: [license-check, source-preflight, compiler-linux, fixture-freshness]',header)
        self.assertNotIn('    if:',header);self.assertNotIn('continue-on-error',native);self.assertNotIn('HOLD',native)
        for name in ('test_native_vector_authority.py','test_native_vector_qualification_inputs.py','test_native_vector_legacy.py'):
            self.assertIn('python3 -B .github/scripts/'+name,jobs['source-preflight'])
        self.assertLess(component.index('native_vector_pr841_closed_entry.py completed'),component.index('PYRESTORE'))
        self.assertLess(component.index('native_vector_pr841_closed_entry.py issue'),component.index('Prepare verified built-in proof material'))
        self.assertIn('staging.prepare(root,boot,required=True)',component)
        self.assertIn("recipe=native/'recipe/receipt.json'",component)
        self.assertIn('Qualify component-product Vector APIs and fifteen selected proofs',component)
        product_loop=re.search(r'for gate in (.*?); do',product).group(1).split()
        family_loop=re.search(r'for gate in (.*?); do',component).group(1).split()
        self.assertEqual(product_loop,['stateful_local_vector_widening','stateful_vector_value_widening'])
        self.assertEqual(family_loop,['stateful_product_vector_widening','direct_stateful_vector_literal_returns','fold_vector_result_widening','vector_alias_source_widening'])
        self.assertEqual(sum(loop.count('stateful_product_vector_widening')for loop in(product_loop,family_loop)),1)
        self.assertIn('receipt="$RUNNER_TEMP/compact-nested-component-products-recipe/receipt.json"',component)
        for name in ('CONTEXT','CONTEXT_SHA256','VIEW','VIEW_SHA256'):
            self.assertEqual(component.count('COMPACT_VECTOR_QUALIFICATION_'+name+'='),1)
        self.assertIn('test "$CURRENT_VECTOR_NATIVE_RESULT" = success',jobs['complete'])
    def test_actual_native_custody_pack_restore_preserves_two_source_shaped_aliases(self):
        import hashlib,re,shutil,stat,zipfile
        workflow=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        def code(tag):return textwrap.dedent(re.search(r"<<'"+tag+r"'\n(.*?)^\s*"+tag+r"$",workflow,re.M|re.S).group(1))
        pack,restore=code('PYCUSTODY'),code('PYRESTORE')
        with tempfile.TemporaryDirectory(prefix='vector-custody-source-alias-unit-')as directory:
            root=Path(directory).resolve();base=root/'target/current-vector-qualification';suffix='99-1';boot=base/('component-bootstrap-'+suffix);boot.mkdir(parents=True)
            native=base/('native-bootstrap-'+suffix);runtime=native/'runtime';runtime.mkdir(parents=True);(runtime/'package.json').write_text('{"UNIT_ONLY":true}');(runtime/'package.json').chmod(0o444)
            issuer=base/('pr841-native-bootstrap-'+suffix);(issuer/'authority').mkdir(parents=True)
            (issuer/'authority/native-job-inputs.json').write_text('{"UNIT_ONLY_NOT_NATIVE_AUTHORITY":true}')
            (issuer/'authority/source430-transfer.json').write_text('{"UNIT_ONLY_NOT_SOURCE430_AUTHORITY":true}')
            outputs=base/('pr841-native-owners-'+suffix)
            for family in ('product','literal'):
                where=outputs/'owners'/family/'node_modules/@midnight-ntwrk';where.mkdir(parents=True);alias=where/'compact-runtime';alias.symlink_to(runtime,target_is_directory=True)
                if stat.S_IMODE(alias.lstat().st_mode)!=0o777:os.lchmod(alias,0o777)
                self.assertEqual(stat.S_IMODE(alias.lstat().st_mode),0o777)
            executable=outputs/'target/debug/UNIT-elf';executable.parent.mkdir(parents=True);executable.write_bytes(b'UNIT NOT AN ELF');executable.chmod(0o755)
            source=root/'tools/compact-rust-backend/tests/current-emission-native/ci-source.json';source.parent.mkdir(parents=True);source.write_bytes(b'COMPONENT OWN SOURCE-V2')
            env=dict(GITHUB_WORKSPACE=str(root),GITHUB_RUN_ID='99',GITHUB_RUN_ATTEMPT='1',VECTOR_BOOTSTRAP=str(boot))
            try:
                with patch.dict(os.environ,env):exec(compile(pack,'actual-YAML-native-pack','exec'),{})
                transport=base/('native-transport-'+suffix);bundle=boot/'native.zip'
                with zipfile.ZipFile(bundle,'w')as z:
                    for path in sorted(transport.rglob('*')):
                        if path.is_file():z.write(path,path.relative_to(transport).as_posix())
                digest=hashlib.sha256(bundle.read_bytes()).hexdigest()
                (boot/'completed-entry.json').write_text(json.dumps(dict(status='PR841_COMPLETED_NATIVE_SERVICE_PINS_ADMITTED_NOT_QUALIFIED',archive=dict(sha256=digest))))
                shutil.rmtree(native);shutil.rmtree(issuer);shutil.rmtree(outputs)
                with patch.dict(os.environ,env):exec(compile(restore,'actual-YAML-selective-restore','exec'),{})
                self.assertEqual(source.read_bytes(),b'COMPONENT OWN SOURCE-V2')
                self.assertEqual(stat.S_IMODE(executable.stat().st_mode),0o755)
                self.assertEqual(stat.S_IMODE((runtime/'package.json').stat().st_mode),0o444)
                for family in('product','literal'):
                    alias=outputs/'owners'/family/'node_modules/@midnight-ntwrk/compact-runtime'
                    self.assertTrue(alias.is_symlink());self.assertEqual(os.readlink(alias),str(runtime))
                shutil.rmtree(native);shutil.rmtree(issuer);shutil.rmtree(outputs)
                # Digest-matched ZIP cannot add a component Source-v2 overwrite member.
                with zipfile.ZipFile(bundle,'a')as z:z.writestr('tools/compact-rust-backend/tests/current-emission-native/ci-source.json',b'FORGED')
                digest=hashlib.sha256(bundle.read_bytes()).hexdigest();(boot/'completed-entry.json').write_text(json.dumps(dict(status='PR841_COMPLETED_NATIVE_SERVICE_PINS_ADMITTED_NOT_QUALIFIED',archive=dict(sha256=digest))))
                (boot/'native-custody.tar.gz').unlink()
                with patch.dict(os.environ,env),self.assertRaises(AssertionError):exec(compile(restore,'actual-YAML-selective-restore','exec'),{})
                self.assertEqual(source.read_bytes(),b'COMPONENT OWN SOURCE-V2')
            finally:
                for path in root.rglob('*'):
                    if path.is_dir()and not path.is_symlink():path.chmod(0o755)
    def test_actual_native_runtime_copy_applies_portable_manifest_modes(self):
        import hashlib,re,stat
        workflow=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text();code=textwrap.dedent(re.search(r"<<'PYRUNTIME'\n(.*?)^\s*PYRUNTIME$",workflow,re.M|re.S).group(1))
        with tempfile.TemporaryDirectory(prefix='vector-runtime-mode-unit-')as directory:
            root=Path(directory).resolve();source=root/'source';source.mkdir();target=root/'target';manifest=root/'.github/vector-native-pr841-v1/runtime.json';manifest.parent.mkdir(parents=True)
            rows=[]
            for i in range(437):
                path=source/('UNIT-'+str(i));path.write_bytes(b'UNIT_ONLY_NOT_NATIVE_RUNTIME');path.chmod(0o644);rows.append(dict(path=path.name,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),mode=0o444))
            # A real Nix package also carries unadmitted development files.
            # The provider must project the signed runtime, not copy its parent.
            (source/'node_modules/dev-only').mkdir(parents=True)
            (source/'node_modules/dev-only/index.js').write_bytes(b'UNADMITTED DEVELOPMENT DEPENDENCY')
            (source/'.gitignore').write_bytes(b'UNADMITTED DOTFILE')
            manifest.write_text(json.dumps(dict(version='0.18.0',rows=rows)))
            with patch.dict(os.environ,dict(GITHUB_WORKSPACE=str(root))),patch('sys.argv',['unit',str(source),str(target)]):exec(compile(code,'actual-YAML-runtime-copy','exec'),{})
            self.assertEqual(len(list(target.iterdir())),437)
            self.assertEqual({p.name for p in target.iterdir()},{r['path']for r in rows})
            self.assertTrue((source/'node_modules/dev-only/index.js').is_file())
            for path in target.iterdir():self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o444);self.assertEqual(path.read_bytes(),b'UNIT_ONLY_NOT_NATIVE_RUNTIME')
    def test_actual_native_runtime_projection_refuses_bad_sources_before_output(self):
        import hashlib,re
        workflow=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text();code=textwrap.dedent(re.search(r"<<'PYRUNTIME'\n(.*?)^\s*PYRUNTIME$",workflow,re.M|re.S).group(1))
        self.assertIn('.github/vector-native-pr841-v1/runtime.json', code)
        for change in('body','missing','leaf-alias','ancestor-alias','duplicate','escape','old-count'):
            with self.subTest(change=change),tempfile.TemporaryDirectory(prefix='vector-runtime-refusal-unit-')as directory:
                root=Path(directory).resolve();source=root/'source';source.mkdir();target=root/'target';manifest=root/'.github/vector-native-pr841-v1/runtime.json';manifest.parent.mkdir(parents=True)
                rows=[]
                for i in range(437):
                    path=source/'files'/('UNIT-'+str(i));path.parent.mkdir(exist_ok=True);path.write_bytes(b'UNIT_ONLY_NOT_NATIVE_RUNTIME');rows.append(dict(path=path.relative_to(source).as_posix(),bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),mode=0o444))
                first=source/rows[0]['path']
                if change=='body':first.write_bytes(b'CHANGED')
                elif change=='missing':first.unlink()
                elif change=='leaf-alias':first.rename(source/'aliased-body');(source/'aliased-body').write_bytes(b'CHANGED');first.symlink_to(source/'aliased-body')
                elif change=='ancestor-alias':(source/'files').rename(source/'physical-files');(source/'physical-files'/first.name).write_bytes(b'CHANGED');(source/'files').symlink_to(source/'physical-files',target_is_directory=True)
                elif change=='duplicate':rows[-1]=dict(rows[0])
                elif change=='escape':rows[0]['path']='../escaped'
                else:rows=rows[:418]
                manifest.write_text(json.dumps(dict(version='0.18.0',rows=rows)))
                expected = FileNotFoundError if change == 'missing' else AssertionError
                with patch.dict(os.environ,dict(GITHUB_WORKSPACE=str(root))),patch('sys.argv',['unit',str(source),str(target)]),self.assertRaises(expected):
                    exec(compile(code,'actual-YAML-runtime-projection-refusal','exec'),{})
                self.assertFalse(target.exists())
    def test_actual_native_runtime_projection_resolves_nix_dependency_provider(self):
        import hashlib,re,stat
        workflow=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text();code=textwrap.dedent(re.search(r"<<'PYRUNTIME'\n(.*?)^\s*PYRUNTIME$",workflow,re.M|re.S).group(1))
        with tempfile.TemporaryDirectory(prefix='vector-nix-runtime-provider-unit-')as directory:
            root=Path(directory).resolve();source=root/'source';source.mkdir();dependencies=root/'nix-node-modules';dependencies.mkdir();(source/'node_modules').symlink_to(dependencies,target_is_directory=True)
            target=root/'target';manifest=root/'.github/vector-native-pr841-v1/runtime.json';manifest.parent.mkdir(parents=True);rows=[]
            for i in range(437):
                name=('node_modules/dep/'if i<275 else'')+('UNIT-'+str(i));path=source/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'UNIT_ONLY_NOT_NATIVE_RUNTIME');rows.append(dict(path=name,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),mode=0o444))
            manifest.write_text(json.dumps(dict(version='0.18.0',rows=rows)))
            with patch.dict(os.environ,dict(GITHUB_WORKSPACE=str(root))),patch('sys.argv',['unit',str(source),str(target)]):exec(compile(code,'actual-YAML-nix-runtime-projection','exec'),{})
            files={p.relative_to(target).as_posix():p for p in target.rglob('*')if p.is_file()}
            self.assertEqual(set(files),{r['path']for r in rows})
            self.assertTrue((source/'node_modules').is_symlink())
            self.assertFalse((target/'node_modules').is_symlink())
            for row in rows:
                path=files[row['path']];self.assertFalse(path.is_symlink());self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o444);self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),row['sha256'])
    def test_actual_native_failure_pack_keeps_partial_raw_without_success_input(self):
        import gzip,hashlib,re,tarfile
        workflow=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        code=textwrap.dedent(re.search(r"<<'PYFAILURE'\n(.*?)^\s*PYFAILURE$",workflow,re.M|re.S).group(1))
        jobs=self.jobs();native=jobs['current-vector-native-legacy']
        self.assertIn('name: Retain partial native failure bodies without success admission\n        if: failure()',native)
        self.assertIn('name: vector-native-pr841-failure-',native)
        with tempfile.TemporaryDirectory(prefix='vector-partial-native-failure-unit-')as directory:
            root=Path(directory).resolve();base=root/'target/current-vector-qualification';boot=base/'native-bootstrap-99-1';boot.mkdir(parents=True)
            (boot/'driver.stderr').write_bytes(b'ACTUAL UNIT FAILURE RAW')
            issuer=base/'pr841-native-bootstrap-99-1/authority';issuer.mkdir(parents=True)
            (issuer/'native-job-inputs.json').write_bytes(b'EXCLUDE SUCCESS ROLE')
            (issuer/'source430-transfer.json').write_bytes(b'EXCLUDE SOURCE430 ROLE')
            raw=base/'pr841-native-owners-99-1/owners/product/raw/command.stderr';raw.parent.mkdir(parents=True);raw.write_bytes(b'PARTIAL ORIGINAL OWNER STDERR')
            env=dict(GITHUB_WORKSPACE=str(root),GITHUB_RUN_ID='99',GITHUB_RUN_ATTEMPT='1')
            with patch.dict(os.environ,env):exec(compile(code,'actual-YAML-failure-pack','exec'),{})
            transport=base/'native-failure-99-1';index=json.loads((transport/'failure.json').read_bytes());archive=transport/'partial-custody.tar.gz'
            self.assertEqual(index['status'],'FAILED_NATIVE_RAW_CUSTODY_NOT_AUTHORITY');self.assertEqual(index['sha256'],hashlib.sha256(archive.read_bytes()).hexdigest())
            self.assertEqual(set(index['excludedSuccessMembers']), {
                'pr841-native-bootstrap-99-1/authority/native-job-inputs.json',
                'pr841-native-bootstrap-99-1/authority/source430-transfer.json'})
            with tarfile.open(archive,'r:gz')as tar:
                rows={m.name:m for m in tar}
                for role in index['excludedSuccessMembers']:self.assertNotIn(role,rows)
                self.assertEqual(tar.extractfile('native-bootstrap-99-1/driver.stderr').read(),b'ACTUAL UNIT FAILURE RAW')
                self.assertEqual(tar.extractfile(raw.relative_to(base).as_posix()).read(),b'PARTIAL ORIGINAL OWNER STDERR')
            with gzip.open(archive,'rb')as body:
                while body.read(65536):pass
    def test_cheap_controls_precede_producer_and_workspace_allocations(self):
        jobs = self.jobs()
        for producer in ('compiler-linux', 'compiler-linux-b4', 'compiler-darwin'):
            self.assertIn('needs: [license-check, source-preflight]', jobs[producer])
        self.assertIn('run: python3 -B .github/scripts/test_compiler_closure.py', jobs['source-preflight'])
        for name, cap in [('license-check', 10), ('source-preflight', 10), ('complete', 5)]:
            self.assertIn('timeout-minutes: '+str(cap), jobs[name])
        # Keep all proof/native/package/E2E owners and their existing time budgets.
        for name in ('build', 'constructor-vector'):
            self.assertIn('timeout-minutes: 180', jobs[name])
        self.assertIn('check_constructor_tuple_equality_proof.py', jobs['build'])

    def test_current75_held_entry_source_check_is_early_and_noninvoking(self):
        job=self.jobs()['source-preflight']
        label='      - name: Check held current75 entry source without invocation\n'
        self.assertLess(job.index('      - name: Checkout exact source'),job.index(label))
        self.assertLess(job.index(label),job.index('      - name: Setup Python'))
        step=job.split(label,1)[1].split('      - name:',1)[0]
        self.assertIn('be9a2a5eada8c89c1c399fdfb8397179e877c20d8db0739c802f726d4d0e69fd  /usr/bin/python3.14',step)
        self.assertIn('/usr/bin/sha256sum --check --strict',step)
        self.assertIn('test -f .github/scripts/source430_pr841_native_entry.py',step)
        self.assertIn('test -f .github/scripts/authorize_source430_pr841_inputs.py',step)
        self.assertNotIn('/usr/bin/python3.14 -I',step)
        self.assertNotIn('/usr/bin/timeout',step)
        for token in ('--policy ', '--policy-signature ', '--context ', 'nix ', 'compactc ', 'continue-on-error', 'if:'):
            self.assertNotIn(token,step)
        retained=job.split('      - name: Retain held current75 entry source diagnostics\n',1)[1].split('      - name:',1)[0]
        self.assertIn('if: always()',retained)
        self.assertIn('current75-entry-python.sha256.log',retained)
        self.assertNotIn('current75-entry-help.',retained)
        self.assertIn('timeout-minutes: 10',job)
        for producer in ('compiler-linux','compiler-linux-b4'):
            self.assertIn('needs: [license-check, source-preflight]',self.jobs()[producer])

    def test_pr_and_manual_scopes_preserve_distinct_tested_trees(self):
        import re
        for filename in ('build-compiler.yml', 'rust-backend-checks.yml'):
            text = (owner.ROOT / '.github/workflows' / filename).read_text()
            group = re.search(r'^  group: (.+)$', text, re.M).group(1)
            self.assertIn('cancel-in-progress: true', text)
            def render(fields):
                return re.sub(r'\$\{\{\s*(.*?)\s*\}\}',
                    lambda m: next((fields.get(x.strip(), '') for x in m[1].split('||') if fields.get(x.strip(), '')), ''), group)
            common = {'github.workflow': filename}
            branch = 'codex/resource-control-test'
            pr = common | {'github.event.pull_request.number': '722', 'github.ref': 'refs/pull/722/merge'}
            manual = common | {'github.ref': 'refs/heads/'+branch}
            # Same-head PRs against different bases require separate merge checks;
            # a manual head checkout cannot replace either merge qualification.
            self.assertNotEqual(render(pr), render(pr | {'github.event.pull_request.number': '723'}))
            self.assertNotEqual(render(pr), render(manual))
            self.assertEqual(render(manual), render(dict(manual)))
            self.assertNotEqual(render(manual), render(manual | {'github.ref': 'refs/heads/codex/other-branch'}))





class B4MaterialTests(unittest.TestCase):
    """Real temporary Git/file refusals plus explicit service/NAR boundary controls."""
    @staticmethod
    def _commit(root):
        root.mkdir(parents=True, exist_ok=True)
        (root/'flake.nix').write_text('fixture issuer, never a build input')
        (root/'flake.lock').write_text('{}')
        for argv in (['git','init','-q',str(root)],
                     ['git','-C',str(root),'add','flake.nix','flake.lock'],
                     ['git','-C',str(root),'-c','commit.gpgsign=false','-c','core.hooksPath=/dev/null',
                      '-c','user.name=Control','-c','user.email=control@example.invalid','commit','-qm','owned context']):
            owner.subprocess.run(argv,check=True,capture_output=True)

    @contextmanager
    def _issuer(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();template=root/'empty-git-template';template.mkdir()
            config=dict(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_SYSTEM=os.devnull,GIT_CONFIG_NOSYSTEM='1',
                GIT_TEMPLATE_DIR=str(template),GIT_TERMINAL_PROMPT='0',GIT_AUTHOR_DATE='2000-01-01T00:00:00Z',
                GIT_COMMITTER_DATE='2000-01-01T00:00:00Z')
            with patch.dict(os.environ,config),patch.object(owner,'ROOT',root):
                self._commit(root);yield root

    def test_b4_literal_is_not_current_issuer_authority(self):
        with self._issuer():
            args=argparse.Namespace(source_sha='b4fe21fade2818ea77798033e206a6d03ca5e631',
                system='x86_64-linux',run_id='1',run_attempt='1',material='compiler-b4')
            # Genuine HEAD mismatch refuses before any Nix invocation.
            with self.assertRaisesRegex(ValueError,'checkout SHA mismatch'):
                owner.identity(args)

    def test_b4_secondary_directory_cannot_inherit_the_issuer_git_root(self):
        with self._issuer() as root:
            (root/'.compiler-source-b4').mkdir()
            with self.assertRaisesRegex(ValueError,'own Git root'):
                owner.legacy_source_identity()

    def test_b4_secondary_git_root_refuses_a_different_real_commit(self):
        with self._issuer() as root:
            self._commit(root/'.compiler-source-b4')
            with self.assertRaisesRegex(ValueError,'B4 checkout SHA mismatch'):
                owner.legacy_source_identity()

    def test_b4_secondary_checkout_alias_is_refused_before_git_use(self):
        with self._issuer() as root, tempfile.TemporaryDirectory() as outside:
            (root/'.compiler-source-b4').symlink_to(Path(outside).resolve(),target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'fixed B4 checkout required'):
                owner.legacy_source_identity()

    def test_b4_material_cannot_evaluate_on_a_different_host_platform(self):
        for host,system in [('darwin','x86_64-linux'),('linux','aarch64-darwin')]:
            with self.subTest(host=host,system=system), patch.object(owner.sys,'platform',host):
                with self.assertRaisesRegex(ValueError,'native x86_64 Linux'):
                    owner.installable(argparse.Namespace(material='compiler-b4',system=system))

    def test_b4_receipt_cannot_swap_issuer_compiler_or_schema(self):
        expected=dict(material='compiler-b4',system='x86_64-linux',run_id='10',run_attempt='2',
            issuer=dict(source_sha='b'*40,flake_sha256='c'*64,lock_sha256='d'*64),
            compiler=dict(source_sha='b4fe21fade2818ea77798033e206a6d03ca5e631',
                flake_sha256=owner.B4_FLAKE_SHA256,lock_sha256=owner.B4_LOCK_SHA256))
        with tempfile.TemporaryDirectory() as directory:
            archive=Path(directory)/'archive';archive.write_bytes(b'boundary placeholder, not a Nix export')
            output='/nix/store/'+'a'*32+'-compactc'
            value=dict(schema=2,identity=expected,derivation=output+'.drv',output=output,
                closure={output:'sha256-'+base64.b64encode(bytes(32)).decode()},archive_sha256=owner.sha(archive))
            owner.validate_receipt(value,expected,archive)
            for change in ('schema','issuer','compiler','material'):
                altered=copy.deepcopy(value)
                if change=='schema':altered['schema']=1
                elif change=='issuer':altered['identity']['issuer']['source_sha']=owner.B4_SHA
                elif change=='compiler':altered['identity']['compiler']['source_sha']='b'*40
                else:altered['identity']['material']='compiler'
                with self.subTest(change=change), self.assertRaisesRegex(ValueError,'identity mismatch'):
                    owner.validate_receipt(altered,expected,archive)

    def test_b4_service_zip_requires_both_revisions_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            directory=Path(directory);archive=directory/'artifact.zip'
            with owner.zipfile.ZipFile(archive,'w') as bundle:
                bundle.writestr('manifest.json',b'{}');bundle.writestr('closure.nar-export',b'placeholder')
            args=argparse.Namespace(material='compiler-b4',artifact_id='42',run_id='10',
                run_attempt='3',producer_attempt='2',system='x86_64-linux',source_sha='b'*40,artifact_zip=archive)
            name='compiler-b4-10-2-x86_64-linux-'+'b'*40+'-b4fe21fade2818ea77798033e206a6d03ca5e631'
            service=dict(id=42,expired=False,workflow_run={'id':10},name=name,digest='sha256:'+owner.sha(archive))
            names=[name.replace('compiler-b4-','compiler-',1),name.replace('b'*40,'c'*40),
                   name.replace('b4fe21fade2818ea77798033e206a6d03ca5e631','d'*40),name.replace('-10-2-','-11-2-')]
            for index,bad in enumerate(names):
                target=directory/f'refused-{index}'
                with self.subTest(name=bad),patch.object(owner,'service_artifact',return_value=dict(service,name=bad)):
                    with self.assertRaises(ValueError):owner.unpack_artifact(args,target)
                    self.assertFalse(target.exists())
            with patch.object(owner,'service_artifact',return_value=service):
                target=directory/'accepted-boundary';owner.unpack_artifact(args,target)
                self.assertEqual((target/'closure.nar-export').read_bytes(),b'placeholder')

    def test_b4_cannot_emit_current_native_material(self):
        args=argparse.Namespace(material='compiler-b4',system='x86_64-linux')
        with patch.object(owner,'write_new_current_material') as writer,patch.object(owner,'run') as command:
            with self.assertRaisesRegex(ValueError,'native Linux compiler import only'):
                owner.emit_current_emission_material(args,{}, {}, {})
            writer.assert_not_called();command.assert_not_called()

    def test_b4_reusable_workflow_executes_fixed_input_refusals(self):
        producer=(owner.ROOT/'.github/workflows/compiler-producer.yml').read_text()
        step=producer.split('      - name: Validate fixed platform input\n',1)[1].split('      - uses:',1)[0]
        shell=textwrap.dedent(step.split('        run: |\n',1)[1])
        cases=[('compiler','x86_64-linux','true',True),('compiler','aarch64-darwin','false',True),
               ('compiler-b4','x86_64-linux','false',True),('compiler-b4','x86_64-linux','true',True),
               ('compiler-b4','aarch64-darwin','false',False),('.#other','x86_64-linux','false',False)]
        for material,system,export_shell,success in cases:
            with self.subTest(material=material,system=system,export_shell=export_shell):
                env=dict(os.environ,COMPILER_MATERIAL=material,NIX_SYSTEM=system,EXPORT_SHELL=export_shell)
                result=owner.subprocess.run(['bash','-e','-o','pipefail','-c',shell],env=env,capture_output=True,timeout=10)
                self.assertEqual(result.returncode==0,success)


class B4RecordedShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys
        spec = importlib.util.spec_from_file_location('b4_recorded_shell',
                Path(__file__).with_name('b4_shell.py'))
        cls.shell = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'compiler_closure': owner}):
            spec.loader.exec_module(cls.shell)

    def manifest(self, archive):
        p = '/nix/store/' + 'a'*32
        record, bash, drv = p+'-shell-env', p+'-bash', p+'-shell.drv'
        expected = dict(material='compiler-b4-shell', system='x86_64-linux')
        value = dict(schema=self.shell.SCHEMA, identity=expected,
            source_shell=dict(attribute='devShells.x86_64-linux.default', derivation=drv, output=p+'-shell'),
            recorded=dict(output=record, deriver=drv, sha256='b'*64),
            bash=dict(path=bash+'/bin/bash', root=bash, sha256='c'*64),
            roots=sorted([record,bash]), closure={record:'sha256-'+'A'*43+'=', bash:'sha256-'+'A'*43+'='},
            archive_sha256=owner.sha(archive))
        return expected, value

    def test_receipt_refuses_other_role_architecture_roots_bash_and_archive(self):
        with tempfile.TemporaryDirectory() as name:
            archive=Path(name)/'closure.nar-export'; archive.write_bytes(b'fixed material')
            expected,value=self.manifest(archive)
            self.shell.validate(value,expected,archive)
            bad=[]
            for key,replacement in [('schema','other'),('identity',dict(expected,system='aarch64-linux')),
                                    ('archive_sha256','0'*64),('roots',[]),('closure',{})]:
                item=copy.deepcopy(value);item[key]=replacement;bad.append(item)
            for section,key,replacement in [('bash','path','/bin/bash'),('bash','sha256','no'),
                    ('recorded','output','/tmp/env'),('source_shell','attribute','devShells.x86_64-linux.compiler')]:
                item=copy.deepcopy(value);item[section][key]=replacement;bad.append(item)
            for item in bad:
                with self.subTest(item=item):
                    with self.assertRaises(ValueError):self.shell.validate(item,expected,archive)
            with self.assertRaises(ValueError):self.shell.load('{"identity":1,"identity":2}')

    def test_nix_recognized_variants_preserve_values_and_drop_only_raw_unknowns(self):
        data=dict(variables=dict(
            plain=dict(type='var',value='literal'), exported=dict(type='exported',value='line\nvalue'),
            sequence=dict(type='array',value=['a','b']),
            mapping=dict(type='associative',value={'key':'value'}),
            anyCapturedUnknownName=dict(type='unknown')),bashFunctions={'f':'echo literal'})
        expected=copy.deepcopy(data);del expected['variables']['anyCapturedUnknownName']
        self.assertEqual(self.shell.recognized_environment(data,raw=True),expected)
        self.assertEqual(self.shell.recognized_environment(expected,raw=False),expected)
        self.assertIn('anyCapturedUnknownName',data['variables'])
        with self.assertRaises(ValueError):self.shell.recognized_environment(data,raw=False)

    def test_environment_normalization_refuses_unsupported_shapes_and_types(self):
        original=dict(variables={'x':dict(type='var',value='literal')},bashFunctions={})
        bad=[]
        for descriptor in [dict(type='unknown',value='discard-me'),dict(type='future'),
                dict(type='var',value=1),dict(type='var',value='literal',extra=True),
                dict(type='array',value=['a',1]),dict(type='associative',value={'x':1}),
                dict(type='associative',value=[]),dict(type='exported')]:
            item=copy.deepcopy(original);item['variables']['x']=descriptor;bad.append(item)
        item=copy.deepcopy(original);item['structuredAttrs']={};bad.append(item)
        item=copy.deepcopy(original);item['bashFunctions']['f']=1;bad.append(item)
        for item in bad:
            with self.subTest(item=item):
                with self.assertRaises(ValueError):self.shell.recognized_environment(item,raw=True)

    def test_captured_bash_must_be_explicit_store_binary(self):
        root='/nix/store/'+'a'*32+'-bash'
        data=dict(variables=dict(BASH=dict(type='var',value=root+'/bin/bash')),bashFunctions={})
        self.assertEqual(self.shell.environment(data),(root+'/bin/bash',root))
        for path in ('/usr/bin/bash','/bin/bash',root+'/bin/sh',root+'/bin/bash/other'):
            with self.subTest(path=path):
                data['variables']['BASH']['value']=path
                with self.assertRaises(ValueError):self.shell.environment(data)

    def test_recorded_reader_never_selects_flake_or_develop(self):
        record=Path('/nix/store/'+'a'*32+'-shell-env')
        for json_mode in (False,True):
            argv=self.shell.nix_record(record,json_mode=json_mode)
            self.assertEqual(argv[:2],['nix','print-dev-env'])
            self.assertIn('--offline',argv)
            self.assertEqual(argv[argv.index('substitute')+1],'false')
            self.assertEqual(argv[argv.index('--max-jobs')+1],'0')
            self.assertEqual(argv[-1],str(record))
            self.assertEqual('--json' in argv,json_mode)
            self.assertNotIn('--profile',argv)
            self.assertNotIn('develop',argv)

    def test_same_run_role_and_full_b4_identity_are_separate(self):
        args=argparse.Namespace(run_id='10',run_attempt='3',producer_attempt='2',system='x86_64-linux',
                                source_sha='b'*40,artifact_id='42',artifact_zip=Path('unused'))
        name=self.shell.artifact_name(args,'2')
        self.assertEqual(name,'compiler-b4-shell-10-2-x86_64-linux-'+'b'*40+'-'+owner.B4_SHA)
        valid=dict(id=42,expired=False,workflow_run=dict(id=10),name=name,digest='sha256:'+'c'*64)
        bad=[dict(valid,name=name.replace('compiler-b4-shell-','compiler-shell-')),
             dict(valid,name=name.replace(owner.B4_SHA,'d'*40)),dict(valid,workflow_run=dict(id=11)),
             dict(valid,digest='sha256:'+'d'*64),dict(valid,expired=True)]
        for metadata in bad:
            with patch.object(owner,'service_artifact',return_value=metadata),patch.object(self.shell,'sha',return_value='c'*64):
                with tempfile.TemporaryDirectory() as temporary:
                    directory=Path(temporary)/'must-not-exist'
                    with self.assertRaises(ValueError):self.shell.unpack(args,directory)
                    self.assertFalse(directory.exists())

    def test_entry_refuses_missing_authenticated_manifest_before_effects(self):
        args=argparse.Namespace(manifest_sha256=None)
        with patch.object(self.shell,'read_record') as reader,patch.object(self.shell,'command') as executor:
            with self.assertRaises(ValueError):self.shell.enter(args,{},Path('/nonexistent'))
            reader.assert_not_called();executor.assert_not_called()

    def test_producer_and_native_owner_have_fixed_recorded_environment_routes(self):
        producer=(owner.ROOT/'.github/workflows/compiler-producer.yml').read_text()
        self.assertIn('if [ "$COMPILER_MATERIAL" = compiler-b4 ]; then',producer)
        self.assertIn('b4_shell.py export',producer)
        self.assertIn('Check recorded-shell Nix version before producer realization',producer)
        self.assertIn("nix (Nix) 2.34.4",producer)
        self.assertIn('compiler-b4-shell-{0}-{1}-{2}-{3}-'+owner.B4_SHA,producer)
        action=(owner.ROOT/'.github/actions/import-b4-shell/action.yml').read_text()
        self.assertIn('b4_shell.py import',action)
        for flag in ('--repository "$REPOSITORY"','--artifact-id "$ARTIFACT_ID"',
                     '--producer-attempt "$PRODUCER_ATTEMPT"','--github-env "$GITHUB_ENV"'):
            self.assertIn(flag,action)
        self.assertNotIn('nix develop',action)
        caller=(owner.ROOT/'.github/workflows/build-compiler.yml').read_text()
        aggregate=caller.split('  complete:\n',1)[1]
        # Original required conjunction must retain the historical owner.
        self.assertIn('B4_COMPILER_TESTS_RESULT: ${{ needs.compiler-tests-b4.result }}',aggregate)
        self.assertIn('test "$B4_COMPILER_TESTS_RESULT" = success',aggregate)


if __name__ == '__main__':
    unittest.main()
