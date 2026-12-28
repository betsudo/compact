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

"""Focused original Vector Data runner controls with disposable outputs."""

import json
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

import current_readable_raw as historical
import current_readable_raw_runtime_data as runtime_data
import current_readable_raw_runtime_view as view
import current_vector_family_sources as vector
import current_vector_stable_member_check as checker


class VectorStableMemberCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.projection = view.validate(view.load_manifest())

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='compact-vector-stable-data-')
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name).resolve() / 'output'
        environment = mock.patch.dict(os.environ, {}, clear=False)
        environment.start()
        self.addCleanup(environment.stop)
        for key in checker.FORBIDDEN_PARENT:
            os.environ.pop(key, None)

    def context(self):
        head, tree = '1' * 40, '2' * 40
        identity = mock.patch.object(checker.runner, 'source_identity',
                                     return_value=(head, tree))
        compiler = mock.patch.object(checker.runner, 'bound_compiler',
                                     return_value=(Path('/fake/compactc'), {
                                         'path': '/fake/receipt.json', 'sha256': '3' * 64,
                                         'compilerSHA256': '4' * 64}))
        disk = mock.patch.object(checker.shutil, 'disk_usage',
                                 return_value=SimpleNamespace(free=checker.runner.MIN_FREE + 1))
        return identity, compiler, disk

    def assert_missing_x86_verifier_refuses_before_compiler(self, family, name):
        if platform.system() != 'Linux' or platform.machine() != 'x86_64':
            return False
        path = checker.authority.verifier.GPGV_BINARIES['Linux/x86_64']['path']
        binary = Path(path)
        if binary.exists() or binary.is_symlink():
            return False
        identity, compiler, disk = self.context()
        with identity, compiler, disk, mock.patch.object(checker.runner,
                'invoke_compiler') as invoke:
            with self.assertRaises(FileNotFoundError) as refusal:
                checker.run(family, name, Path('/fake/receipt.json'), self.output)
            self.assertEqual(refusal.exception.filename, path)
            invoke.assert_not_called()
        self.assertFalse(self.output.exists())
        return True

    def generated(self, family, name, output):
        golden = next(row for row in vector._rows()['goldens']
                      if (row['family'], row['name']) == (family, name))
        raw_pin = next(row['currentRaw'] for row in self.projection['table']['familySDK']['entries']
                       if row['id'] == family + '/' + name)
        generated = output / 'generated'
        generated.mkdir()
        for row in golden['currentSdkFiles'] + golden['currentRootBoundFiles']:
            relative = row['relative']
            body = historical._physical(row['pin'])
            if relative == 'contract/lib.rs':
                body = historical._physical(raw_pin)
            elif relative == 'compiler/contract-info.json':
                old = b'"compiler-version": "0.31.225"'
                self.assertEqual(body.count(old), 1)
                body = body.replace(old, b'"compiler-version": "0.31.227"', 1)
            elif relative == 'compiler/rust-compatibility.json':
                body = historical._physical(runtime_data.METADATA['shared-source'])
            target = generated / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        return generated

    def fake_compiler(self, family, name, *, alter=None):
        def invoke(argv, child_env, output):
            self.assertEqual(argv[0], '/fake/compactc')
            self.assertEqual(tuple(argv[1:-2]), checker.OPTIONS)
            self.assertNotIn('--proof', argv)
            self.assertFalse(any(key.startswith('COMPACT_') for key in child_env))
            (output / 'compiler.stdout').write_bytes(b'')
            (output / 'compiler.stderr').write_bytes(b'')
            generated = self.generated(family, name, output)
            if alter is not None:
                alter(generated)
            return 0
        return invoke

    def test_two_original_commands_are_closed_no_proof_shapes(self):
        for family, name in sorted(checker.CASES):
            with self.subTest(case=family + '/' + name):
                owning_sources = json.loads((checker.ROOT / 'tools/compact-rust-backend/tests'
                    / family / 'sources.json').read_bytes())
                specification = [row for row in owning_sources if row['source'] == name]
                self.assertEqual(len(specification), 1)
                self.assertIs(specification[0]['stateful'], True)
                original, current = checker.original_case(family, name)
                self.assertTrue(original['path'].endswith(name + '.compact'))
                argv = checker.command(Path('/fake/compactc'), current, self.output)
                self.assertEqual(tuple(argv[1:-2]), checker.OPTIONS)
                self.assertEqual(argv[-2], current['path'])
                self.assertIn('--skip-zk', argv)
                self.assertNotIn('--proof', argv)
                self.assertEqual(tuple(argv[1:-2]), (
                    '--target', 'rust', '--target', 'ts', '--skip-zk',
                    '--feature-zkir-v3', '--rust-runtime-root', str(checker.ROOT),
                    '--rust-functional-ledger9', '--rust-require-recording'))
        with self.assertRaisesRegex(ValueError, 'outside bounded original Vector Data roster'):
            checker.original_case('other', 'case')

    def test_changed_original_case_runs_signed_data_comparison(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        if self.assert_missing_x86_verifier_refuses_before_compiler(family, name):
            return
        identity, compiler, disk = self.context()
        with identity, compiler, disk, mock.patch.object(checker.runner,
                'invoke_compiler', side_effect=self.fake_compiler(family, name)):
            report = checker.run(family, name, Path('/fake/receipt.json'), self.output)
        self.assertEqual(report['status'], 'PASS_STABLE_MEMBERS_DATA_ONLY')
        self.assertEqual(report['comparison']['status'], 'SIGNED_STABLE_MEMBERS_MATCH')
        self.assertFalse(report['comparison']['comparison']['olderRustGoldenEqual'])
        self.assertEqual(report['comparison']['comparison']['programsMatched'], 1)
        self.assertEqual(report['currentSource']['sha256'],
                         '0a44b22efddf050e83f7b85a9776a89ce8fe3c8f43d336746bfec720a3b1c364')
        self.assertEqual(report['compilerLogs']['compiler.stderr']['bytes'], 0)
        self.assertTrue((self.output / 'receipt.json').is_file())
        self.assertFalse(report['qualified'] or report['sdkQualified']
                         or report['proofExecuted'] or report['source430Issued'])

    def test_unchanged_original_case_runs_signed_data_comparison(self):
        family, name = 'stateful_product_vector_widening', 'read_only'
        if self.assert_missing_x86_verifier_refuses_before_compiler(family, name):
            return
        identity, compiler, disk = self.context()
        with identity, compiler, disk, mock.patch.object(checker.runner,
                'invoke_compiler', side_effect=self.fake_compiler(family, name)):
            report = checker.run(family, name, Path('/fake/receipt.json'), self.output)
        self.assertTrue(report['comparison']['comparison']['olderRustGoldenEqual'])
        self.assertFalse(report['nativeLinuxQualified'])

    def test_inherited_profile_refuses_before_recipe(self):
        with mock.patch.dict(os.environ, {'COMPACT_VECTOR_QUALIFICATION_PROFILE': 'pr831-cohort-v1'}), \
                mock.patch.object(checker.runner, 'bound_compiler') as bound:
            with self.assertRaisesRegex(ValueError, 'inherited Compact selector/profile'):
                checker.run('direct_stateful_vector_literal_returns', 'empty',
                            Path('/fake/receipt.json'), self.output)
            bound.assert_not_called()
            self.assertFalse(self.output.exists())

    def test_stale_recipe_refuses_before_source_or_output(self):
        receipt = self.output.parent / 'stale.json'
        receipt.write_text(json.dumps({'head': '0' * 40, 'tree': '1' * 40}))
        with self.assertRaisesRegex(ValueError, 'stale compiler recipe source identity'):
            checker.runner.bound_compiler(receipt, '2' * 40, '3' * 40)

    def test_missing_signature_refuses_before_compiler(self):
        identity, compiler, disk = self.context()
        with identity, compiler, disk, mock.patch.object(checker.authority,
                'SIGNATURE', checker.authority.SIGNATURE + '.absent'), \
                mock.patch.object(checker.runner, 'invoke_compiler') as invoke:
            with self.assertRaisesRegex(ValueError, 'signed Vector stable-member authority required'):
                checker.run('direct_stateful_vector_literal_returns', 'empty',
                            Path('/fake/receipt.json'), self.output)
            invoke.assert_not_called()
            self.assertFalse(self.output.exists())

    def test_stale_source_refuses_before_compiler(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        source = next(row['current']['path'] for row in vector._rows()['entries']
                      if (row['family'], row['name']) == (family, name))
        physical = historical._physical
        def stale(pin):
            if pin['path'] == source:
                raise ValueError('stale Vector source')
            return physical(pin)
        identity, compiler, disk = self.context()
        with identity, compiler, disk, mock.patch.object(historical,
                '_physical', side_effect=stale), \
                mock.patch.object(checker.runner, 'invoke_compiler') as invoke:
            with self.assertRaisesRegex(ValueError, 'stale Vector source'):
                checker.run(family, name, Path('/fake/receipt.json'), self.output)
            invoke.assert_not_called()
            self.assertFalse(self.output.exists())

    def test_changed_member_preserves_typed_refusal(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        if self.assert_missing_x86_verifier_refuses_before_compiler(family, name):
            return
        def changed(generated):
            member = generated / 'contract/lib.rs'
            member.write_bytes(member.read_bytes() + b'\n')
        identity, compiler, disk = self.context()
        with identity, compiler, disk, mock.patch.object(checker.runner,
                'invoke_compiler', side_effect=self.fake_compiler(family, name, alter=changed)):
            with self.assertRaisesRegex(ValueError, 'generated Vector member differs'):
                checker.run(family, name, Path('/fake/receipt.json'), self.output)
        refusal = json.loads((self.output / 'refusal.json').read_text())
        self.assertEqual(refusal['status'], 'REFUSED_STABLE_MEMBERS_DATA_ONLY')
        self.assertFalse(refusal['qualified'])

    def test_extra_member_refuses(self):
        family, name = 'stateful_product_vector_widening', 'read_only'
        if self.assert_missing_x86_verifier_refuses_before_compiler(family, name):
            return
        def extra(generated):
            (generated / 'contract/extra.rs').write_bytes(b'extra')
        identity, compiler, disk = self.context()
        with identity, compiler, disk, mock.patch.object(checker.runner,
                'invoke_compiler', side_effect=self.fake_compiler(family, name, alter=extra)):
            with self.assertRaisesRegex(ValueError, 'namespace differs'):
                checker.run(family, name, Path('/fake/receipt.json'), self.output)
        self.assertTrue((self.output / 'refusal.json').is_file())

    def test_signed_subject_replacement_during_compiler_refuses(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        replaced = {'value': False}
        generate = self.fake_compiler(family, name)
        def invoke(argv, child_env, output):
            result = generate(argv, child_env, output)
            replaced['value'] = True
            return result
        def signed():
            return ('after-subject', 'after-signature') if replaced['value'] else (
                'before-subject', 'before-signature')
        identity, compiler, disk = self.context()
        with identity, compiler, disk, \
                mock.patch.object(checker.authority, '_signed_context', side_effect=signed), \
                mock.patch.object(checker.authority, 'compare_signed',
                                  return_value={'status': 'SIGNED_STABLE_MEMBERS_MATCH'}), \
                mock.patch.object(checker.runner, 'invoke_compiler', side_effect=invoke):
            with self.assertRaisesRegex(ValueError,
                                        'signed Vector authority changed during compiler execution'):
                checker.run(family, name, Path('/fake/receipt.json'), self.output)
        self.assertTrue(replaced['value'])
        self.assertTrue((self.output / 'refusal.json').is_file())
        self.assertFalse((self.output / 'receipt.json').exists())

    def test_signed_subject_replacement_during_receipt_refuses(self):
        family, name = 'direct_stateful_vector_literal_returns', 'empty'
        contexts = iter((('before-subject', 'before-signature'),
                         ('before-subject', 'before-signature'),
                         ('after-subject', 'after-signature')))
        identity, compiler, disk = self.context()
        with identity, compiler, disk, \
                mock.patch.object(checker.authority, '_signed_context',
                                  side_effect=lambda: next(contexts)), \
                mock.patch.object(checker.authority, 'compare_signed',
                                  return_value={'status': 'SIGNED_STABLE_MEMBERS_MATCH'}), \
                mock.patch.object(checker.runner, 'invoke_compiler',
                                  side_effect=self.fake_compiler(family, name)):
            with self.assertRaisesRegex(ValueError,
                                        'signed Vector authority changed during receipt binding'):
                checker.run(family, name, Path('/fake/receipt.json'), self.output)
        self.assertFalse((self.output / 'receipt.json').exists())
        self.assertTrue((self.output / 'refusal.json').is_file())


if __name__ == '__main__':
    unittest.main()
