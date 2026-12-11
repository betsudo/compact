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

"""Source-role and consumer-origin controls; no compiler or Cargo execution."""
import copy

"""Real registry/pin refusals; only subprocess transport is stubbed."""

import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import fixture_inventory as inventory
import check_fixture_outputs as outputs
import check_positive_source_scope as positive
import local_parity_gate as local
import parity_inventory as parity
import source_consumer_gate as custody


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CurrentSourceVariants(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.enterContext(mock.patch.object(inventory, 'SPECIAL_FIXTURES', {}))
        self.source = self.write('examples/rust_backend/example.compact',
                                 'export pure circuit x(): Boolean { return true; }\n')
        self.library = self.write('consumer/lib.rs', '// unchanged oracle\n')
        self.manifest = self.write('consumer/Cargo.toml',
                                   '[package]\nname="fixture"\nversion="0.1.0"\n[lib]\npath="lib.rs"\n')
        self.registry = self.root / 'tools/compact-rust-backend/fixture_registry.json'
        self.row = {'source': self.relative(self.source), 'source_sha256': sha(self.source),
                    'role': 'flat_library', 'frontend_outcome': 'accepted', 'frontend_flags': [],
                    'qualification': 'Registration only; current execution remains unqualified.',
                    'manifest': self.relative(self.manifest), 'library': self.relative(self.library),
                    'generated_library': self.relative(self.library)}

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def relative(self, path):
        return path.relative_to(self.root).as_posix()

    def load(self, rows=None):
        self.registry.parent.mkdir(parents=True, exist_ok=True)
        self.registry.write_text(json.dumps({'schema_version': 1,
                                            'sources': [self.row] if rows is None else rows}))
        return inventory.source_registry(self.root)

    def variant(self):
        current = self.write('examples/rust_backend/example.ledger9.compact',
                             'export pure circuit x(): Boolean { return false; }\n')
        self.row.update(current_source=self.relative(current), current_source_sha256=sha(current))
        return current

    def test_absence_preserves_original_api_and_valid_pair_keeps_one_identity(self):
        original, = self.load()
        self.assertEqual(original.compile_source, self.source)
        self.assertEqual(original.compile_source_sha256, sha(self.source))
        current = self.variant()
        row, = self.load()
        self.assertEqual(row.source, self.source)
        self.assertEqual(row.source_sha256, sha(self.source))
        self.assertEqual(row.compile_source, current)
        self.assertEqual(row.compile_source_sha256, sha(current))
        self.assertEqual({path for path, _ in row.input_fingerprints}, {self.source, current})
        self.assertEqual(inventory.fixture_map(self.root), {self.source: self.library})
        self.assertEqual(inventory.emission_fixture(row, self.root), self.library)
        self.assertEqual(parity.source_paths(self.root), [self.source])

    def test_partial_malformed_missing_wrong_parent_and_escape_refuse(self):
        current = self.variant()
        valid = copy.deepcopy(self.row)
        for field in ('current_source', 'current_source_sha256'):
            broken = copy.deepcopy(valid)
            del broken[field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'paired'):
                self.load([broken])
        for value in (None, '', '0' * 63, 'F' * 64, '0' * 64):
            broken = copy.deepcopy(valid)
            broken['current_source_sha256'] = value
            with self.subTest(hash=value), self.assertRaisesRegex(ValueError, 'binding changed'):
                self.load([broken])
        for value in ('../escape.compact', str(current), self.relative(self.source),
                      'other/example.ledger9.compact', 'examples/rust_backend/example.other.compact'):
            broken = copy.deepcopy(valid)
            broken['current_source'] = value
            with self.subTest(path=value), self.assertRaisesRegex(ValueError, 'sibling'):
                self.load([broken])
        current.unlink()
        with self.assertRaisesRegex(ValueError, 'missing registry input'):
            self.load([valid])

    def test_symlink_and_hardlink_aliases_refuse(self):
        current = self.variant()
        current.unlink()
        current.symlink_to(self.source)
        self.row['current_source_sha256'] = sha(self.source)
        with self.assertRaisesRegex(ValueError, 'alias'):
            self.load()
        current.unlink()
        os.link(self.source, current)
        with self.assertRaisesRegex(ValueError, 'unaliased'):
            self.load()

    def test_original_and_current_mutations_refuse_loader_and_live_pin_guard(self):
        current = self.variant()
        rows = self.load()
        for path in (self.source, current):
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'binding changed'):
                self.load()
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'input changed'):
                custody.check_input_fingerprints(rows)
            path.write_bytes(original)
        self.assertEqual(len(custody.check_input_fingerprints(rows)), 2)

    def test_current_repin_cannot_hide_mutated_original(self):
        current = self.variant()
        self.source.write_text(self.source.read_text() + '\n')
        self.row['current_source_sha256'] = sha(current)
        with self.assertRaisesRegex(ValueError, 'binding changed'):
            self.load()

    def test_duplicate_owner_cross_identity_and_unknown_fields_refuse(self):
        self.variant()
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.load([self.row, copy.deepcopy(self.row)])
        broken = copy.deepcopy(self.row)
        broken['current_source'] = broken['source']
        with self.assertRaisesRegex(ValueError, 'sibling'):
            self.load([broken])
        broken = copy.deepcopy(self.row)
        broken['current_source_override'] = True
        with self.assertRaisesRegex(ValueError, 'fields'):
            self.load([broken])

    def test_orphan_top_level_and_nested_siblings_are_not_exempt(self):
        orphan = self.write('examples/rust_backend/orphan.ledger9.compact', 'unreviewed\n')
        with self.assertRaisesRegex(ValueError, 'undeclared current'):
            self.load()
        orphan.unlink()
        nested = self.write('nested/direct_fold/example.compact', self.source.read_text())
        self.source.unlink()
        self.row.update(source=self.relative(nested), source_sha256=sha(nested))
        self.write('nested/direct_fold/orphan.ledger9.compact', 'unreviewed\n')
        with mock.patch.object(inventory, 'SPECIAL_FIXTURES',
                               {self.relative(nested): self.relative(self.library)}):
            with self.assertRaisesRegex(ValueError, 'undeclared current'):
                self.load()

    def test_unknown_ordinary_source_still_requires_registration(self):
        self.variant()
        self.write('examples/rust_backend/unknown.compact', 'unreviewed\n')
        with self.assertRaisesRegex(ValueError, 'unclassified/missing'):
            self.load()

    def test_validated_exclusion_applies_to_membership_not_selectors(self):
        current = self.variant()
        self.load()
        manifest = {'source_glob': 'examples/rust_backend/*.compact',
                    'positive_sources': [{'source': self.relative(self.source)}]}
        self.assertEqual(positive.cohort_membership_failures(manifest, self.root), [])
        self.row['current_source_sha256'] = '0' * 64
        # Persist the mutation without calling the loader under test first.
        self.registry.write_text(json.dumps({'schema_version': 1, 'sources': [self.row]}))
        with self.assertRaisesRegex(ValueError, 'binding changed'):
            positive.cohort_membership_failures(manifest, self.root)
        self.row['current_source_sha256'] = sha(current)
        self.load()
        with mock.patch.object(local, 'ROOT', self.root), mock.patch.object(local, 'SOURCES', self.source.parent):
            self.assertEqual(local.select_sources(['example'], False), [(self.source, self.library)])
            with self.assertRaisesRegex(local.GateError, 'no generated fixture'):
                local.select_sources(['example.ledger9.compact'], False)

    def test_generated_consumer_and_probe_accept_only_the_same_paired_contract(self):
        current = self.variant()
        ir = self.write('tests/input-ir.json', '{"schema_version":20}\n')
        build = self.write('consumer/build.rs', '// retained input\n')
        library = self.write('consumer/lib.rs', 'include!(concat!(env!("OUT_DIR"), "/contract.rs"));\n')
        row = {key: value for key, value in self.row.items() if key != 'generated_library'}
        row.update(role='generated_consumer', retained_ir=self.relative(ir), retained_ir_sha256=sha(ir),
                   build_script=self.relative(build), generated_artifact='contract.rs',
                   consumer=self.relative(library), namespace=None,
                   consumer_input_sha256={self.relative(path): sha(path)
                                          for path in (self.manifest, library, build)})
        generated, = self.load([row])
        self.assertEqual(generated.compile_source, current)
        test = self.write('tests/probe.rs', '// compiler acceptance source\n')
        probe = {key: value for key, value in self.row.items()
                 if key not in ('manifest', 'library', 'generated_library')}
        probe.update(role='compiler_probe', retained_ir=self.relative(ir), retained_ir_sha256=sha(ir),
                     compiler_tests=[self.relative(test)], compiler_test_sha256={self.relative(test): sha(test)})
        checked, = self.load([probe])
        self.assertEqual(checked.compile_source, current)

    def test_import_or_declaration_changes_are_not_body_only_current_inputs(self):
        current = self.variant()
        for text in ('include "../unadmitted";\nexport pure circuit x(): Boolean { return false; }\n',
                     'export pure circuit x(value: Boolean): Boolean { return value; }\n'):
            current.write_text(text)
            self.row['current_source_sha256'] = sha(current)
            row, = self.load()
            with self.assertRaisesRegex(ValueError, 'separate review'):
                custody.check_input_fingerprints([row])

    def test_local_and_capability_producers_use_current_argv_and_flags(self):
        current = self.variant()
        self.row['frontend_flags'] = ['--feature-zkir-v3']
        row, = self.load()
        commands = []
        with mock.patch.object(local, 'ROOT', self.root), mock.patch.object(local, 'run',
                side_effect=lambda command, *args, **kwargs: commands.append(command)):
            local.compile_fixture(Path('/software/compiler'), row, self.root / 'output', self.root, {}, {})
        self.assertEqual(commands[0][-2], str(current))
        self.assertIn('--feature-zkir-v3', commands[0])
        def capability(command, **kwargs):
            commands.append(command)
            output = Path(command[-1])
            (output / 'contract').mkdir()
            (output / 'compiler').mkdir()
            (output / 'contract/rust-capabilities.json').write_text('{"schema_version":3,"circuits":[]}')
            (output / 'compiler/contract-info.json').write_text('{"circuits":[]}')
            return subprocess.CompletedProcess(command, 0, '', '')
        with mock.patch.object(parity.subprocess, 'run', side_effect=capability):
            parity.compile_capabilities(Path('/software/compiler'), self.source, self.root)
        self.assertEqual(commands[-1][-2], str(current))
        self.assertIn('--feature-zkir-v3', commands[-1])

    def test_positive_producer_preserves_original_negative_argv_and_real_postguard(self):
        current = self.variant()
        row, = self.load()
        commands = []
        def transport(command, **kwargs):
            commands.append(command)
            return subprocess.CompletedProcess(command, 0, '', '')
        with mock.patch.object(positive, 'ROOT', self.root), mock.patch.object(positive.subprocess, 'run', side_effect=transport):
            positive.compile_source(Path('/software/compiler'), self.source, 'ts', self.root / 'out', registration=row)
            positive.compile_source(Path('/software/compiler'), self.source, 'ts', self.root / 'negative')
        self.assertEqual(commands[0][-2], str(current))
        self.assertEqual(commands[1][-2], str(self.source))
        def mutate(command, **kwargs):
            current.write_text(current.read_text() + '\n')
            return subprocess.CompletedProcess(command, 0, '', '')
        with mock.patch.object(positive, 'ROOT', self.root), mock.patch.object(positive.subprocess, 'run', side_effect=mutate):
            with self.assertRaisesRegex(ValueError, 'input changed'):
                positive.compile_source(Path('/software/compiler'), self.source, 'ts', self.root / 'out', registration=row)

    def output_main(self, transport, *arguments):
        output = io.StringIO()
        with mock.patch.object(outputs, 'ROOT', self.root), mock.patch.object(outputs, 'run', side_effect=transport), \
             mock.patch.dict(os.environ, {'COMPACTC': '/software/compiler'}), \
             mock.patch.object(sys, 'argv', ['check_fixture_outputs.py', '--only', self.source.name, *arguments]), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            result = outputs.main()
        return result, output.getvalue()

    def test_fixture_success_count_is_one_identity_and_output_labels_are_unchanged(self):
        current = self.variant()
        self.row['frontend_flags'] = ['--feature-zkir-v3']
        self.load()
        emitted = '// actual input: ' + str(current) + '\n'
        self.library.write_text(emitted)
        commands = []
        def transport(command, **kwargs):
            commands.append(command)
            if command[0] == '/software/compiler':
                output = Path(command[-1])
                (output / 'contract').mkdir()
                (output / 'contract/lib.rs').write_text(emitted)
                (output / 'contract/rust-capabilities.json').write_text('{"schema_version":3,"circuits":[]}')
            return subprocess.CompletedProcess(command, 0, '', '')
        result, stdout = self.output_main(transport)
        self.assertEqual(result, 0)
        self.assertIn('Checked 1 fixtures; 0 stale; 0 failed', stdout)
        self.assertEqual(commands[0][-2], str(current))
        self.assertIn('--feature-zkir-v3', commands[0])
        self.assertEqual(self.library.read_text(), emitted)

    def test_fixture_mutation_is_not_counted_as_success_and_update_never_runs(self):
        current = self.variant()
        self.load()
        def mutate(command, **kwargs):
            current.write_text(current.read_text() + '\n')
            return subprocess.CompletedProcess(command, 0, '', '')
        result, stdout = self.output_main(mutate)
        self.assertEqual(result, 1)
        self.assertIn('Checked 0 fixtures', stdout)
        self.row['current_source_sha256'] = sha(current)
        self.load()
        original = self.library.read_bytes()
        def forbidden(*args, **kwargs):
            raise AssertionError('paired update must not execute a producer')
        result, stdout = self.output_main(forbidden, '--update')
        self.assertEqual(result, 1)
        self.assertIn('Checked 0 fixtures', stdout)
        self.assertEqual(self.library.read_bytes(), original)

    def test_consumer_comparison_reports_identity_and_current_without_weakening_bytes(self):
        current = self.variant()
        row, = self.load()
        artifacts = [self.write('output/' + name + '.rs', '// exact generated code\n')
                     for name in ('generated', 'formatted', 'artifact', 'expected')]
        receipt = custody.compare_consumer_artifact(row, *artifacts)
        self.assertEqual(receipt['source'], str(self.source))
        self.assertEqual(receipt['compile_source'], str(current))
        self.assertEqual(receipt['compile_source_sha256'], sha(current))
        artifacts[-1].write_text('// mismatch\n')
        with self.assertRaisesRegex(ValueError, 'differs from compiled consumer'):
            custody.compare_consumer_artifact(row, *artifacts)

    def test_postload_same_byte_aliases_refuse_through_real_producer_postguard(self):
        current = self.variant()
        rows = self.load()
        row, = rows
        payload = current.read_bytes()
        backup = self.write('same-byte-backup.txt', payload.decode())
        for kind in ('current_symlink', 'current_hardlink', 'original_symlink', 'ancestor'):
            parent = self.source.parent
            held = parent.with_name(parent.name + '-held')
            original = self.source.read_bytes()
            def transport(*args, **kwargs):
                if kind == 'current_symlink':
                    current.unlink()
                    current.symlink_to(backup)
                elif kind == 'current_hardlink':
                    current.unlink()
                    os.link(backup, current)
                elif kind == 'original_symlink':
                    self.source.unlink()
                    self.source.symlink_to(self.write('original-backup.txt', original.decode()))
                else:
                    parent.rename(held)
                    parent.symlink_to(held, target_is_directory=True)
            try:
                with self.subTest(kind=kind), mock.patch.object(local, 'ROOT', self.root), \
                     mock.patch.object(local, 'run', side_effect=transport):
                    with self.assertRaisesRegex(ValueError, 'alias|unaliased'):
                        local.compile_fixture(Path('/software/compiler'), row, self.root / 'out', self.root, {}, {})
            finally:
                if kind == 'ancestor':
                    if parent.is_symlink():
                        parent.unlink()
                        held.rename(parent)
                elif kind == 'original_symlink':
                    self.source.unlink()
                    self.source.write_bytes(original)
                else:
                    current.unlink()
                    current.write_bytes(payload)
            self.assertEqual(len(custody.check_input_fingerprints(rows)), 2)

    def test_postload_root_alias_refuses_and_missing_root_cannot_fallback(self):
        from dataclasses import replace
        self.variant()
        row, = self.load()
        with self.assertRaisesRegex(ValueError, 'original registry root binding'):
            custody.check_input_fingerprints([replace(row, registry_root=None)])
        held = self.root.with_name(self.root.name + '-held')
        def transport(*args, **kwargs):
            self.root.rename(held)
            self.root.symlink_to(held, target_is_directory=True)
        try:
            with mock.patch.object(local, 'ROOT', self.root), mock.patch.object(local, 'run', side_effect=transport):
                with self.assertRaisesRegex(ValueError, 'registry root ancestor is an alias'):
                    local.compile_fixture(Path('/software/compiler'), row, self.root / 'out', self.root, {}, {})
        finally:
            if self.root.is_symlink():
                self.root.unlink()
                held.rename(self.root)
        self.assertEqual(len(custody.check_input_fingerprints([row])), 2)

    def storage_baseline(self):
        text = ('import CompactStandardLibrary;\n'
                'export sealed ledger saved: Field;\n'
                'export struct Pair { first: Field; second: Uint<8>; }\n'
                'export enum Color { red, blue }\n'
                'export type Index = Uint<8>;\n'
                'export type Label = Opaque<"string">;\n'
                'module Nested { export type Inner = Uint<16>; }\n'
                'export pure circuit x(): Boolean { return true; }\n')
        self.source.write_text(text)
        self.row['source_sha256'] = sha(self.source)
        current = self.variant()
        current.write_text(text.replace('return true;', 'return false;'))
        self.row['current_source_sha256'] = sha(current)
        return current, current.read_text()

    def test_non_body_signature_positive_and_storage_type_shape_mutations(self):
        current, text = self.storage_baseline()
        row, = self.load()
        self.assertEqual(len(custody.check_input_fingerprints([row])), 2)
        mutations = [('sealed ledger', 'ledger'), ('saved: Field', 'saved: Uint<8>'),
                     ('first: Field; second: Uint<8>;', 'second: Uint<8>; first: Field;'),
                     ('first: Field;', 'first: Boolean;'), ('red, blue', 'blue, red'),
                     ('red, blue', 'red, green'), ('Index = Uint<8>', 'Index = Uint<16>'),
                     ('Opaque<"string">', 'Opaque<"Uint8Array">'), ('Inner = Uint<16>', 'Inner = Field')]
        for before, after in mutations:
            current.write_text(text.replace(before, after))
            self.row['current_source_sha256'] = sha(current)
            row, = self.load()
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, 'non-body declarations'):
                custody.check_input_fingerprints([row])

    def test_unsupported_inline_body_remains_compared_and_fails_closed(self):
        original = ('module One { export pure circuit inline(): Boolean { return true; } }\n'
                    'export pure circuit x(): Boolean { return true; }\n')
        self.source.write_text(original)
        self.row['source_sha256'] = sha(self.source)
        current = self.variant()
        current.write_text(original.replace('inline(): Boolean { return true;',
                                            'inline(): Boolean { return false;'))
        self.row['current_source_sha256'] = sha(current)
        row, = self.load()
        with self.assertRaisesRegex(ValueError, 'non-body declarations'):
            custody.check_input_fingerprints([row])



    def test_positive_entry_rejects_postload_alias_before_any_receipt_input_read(self):
        from types import SimpleNamespace
        current = self.variant()
        self.load()
        backup = self.write('same-byte-entry-backup.txt', current.read_text())
        compiler = self.write('software/compiler', 'ordinary test SoftwareCode, never executed\n')
        manifest_path = self.write('scope.json', json.dumps({
            'suite': 'entry-pre-read-custody',
            'positive_sources': [{'source': self.relative(self.source),
                                  'expected_ts': 'success', 'expected_rust': 'success',
                                  'proof_circuits': []}],
            'expected_rejections': [],
        }))
        # Fixture data arms the mutation when check() iterates the positive IDs,
        # after its real registry load. No registry or custody validator is patched.
        manifest = json.loads(manifest_path.read_text())
        armed = [False]
        reads_after_arm = []
        class ArmAfterRegistry(list):
            def __iter__(items):
                if not armed[0]:
                    current.unlink()
                    current.symlink_to(backup)
                    armed[0] = True
                return super().__iter__()
        manifest['positive_sources'] = ArmAfterRegistry(manifest['positive_sources'])
        real_read_bytes = Path.read_bytes
        def observe_real_read(path):
            if armed[0] and path in (self.source, current):
                reads_after_arm.append(str(path))
            return real_read_bytes(path)
        with mock.patch.object(positive, 'ROOT', self.root), \
             mock.patch.object(positive, 'json', SimpleNamespace(loads=lambda text: manifest)), \
             mock.patch.object(positive.subprocess, 'check_output', return_value='94760\n'), \
             mock.patch.object(positive.subprocess, 'run',
                               side_effect=AssertionError('compiler must not execute after alias')), \
             mock.patch.object(Path, 'read_bytes', new=observe_real_read):
            with self.assertRaisesRegex(ValueError, 'alias'):
                positive.check(compiler, manifest_path)
        self.assertTrue(armed[0])
        self.assertEqual(reads_after_arm, [])



if __name__ == '__main__':
    unittest.main()
