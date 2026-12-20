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
"""Pure selected-tool metadata UNITs; no hosted/native-positive fixture."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import tempfile
import unittest

SOURCE = Path(__file__).with_name('inventory_current75_native_python.py')
ROOT = Path(__file__).resolve().parents[2]


def functions():
    # Exercise exact production functions without faking the collector's Linux,
    # X64, nonroot, isolated-Python or real-GHA top-level admission assertions.
    module = ast.parse(SOURCE.read_text())
    definitions = [n for n in module.body if isinstance(n, ast.FunctionDef)]
    scope = dict(os=os, stat=stat, hashlib=hashlib, json=json, shutil=shutil)
    exec(compile(ast.Module(body=definitions, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope


class SelectedToolInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='selected-tool-unit-')
        self.root = Path(self.temp.name).resolve()
        self.bin = self.root / 'bin'; self.bin.mkdir()
        self.api = functions()
        self.environment = dict(PATH=str(self.bin), CARGO_HOME=str(self.root / 'cargo'),
                                RUSTUP_HOME=str(self.root / 'rustup'), SECRET='MUST_NOT_APPEAR')

    def tearDown(self):
        self.temp.cleanup()

    def tool(self, name='node', machine=62):
        # Never executed: this is a small synthetic header/body metadata input.
        raw = bytearray(64); raw[:6] = b'\x7fELF\x02\x01'; raw[18:20] = machine.to_bytes(2, 'little')
        path = self.bin / name; path.write_bytes(raw + b'UNIT_ONLY_NOT_EXECUTED'); path.chmod(0o755)
        return path

    def capture(self):
        return self.api['selected_tool_inventory'](self.environment)

    def test_exact_five_roles_and_only_three_public_environment_values(self):
        path = self.tool(); value = self.capture(); row = value['roles']['node']['physical']
        self.assertEqual(set(value['roles']), {'rustc', 'cargo', 'node', 'nix', 'git'})
        self.assertEqual(set(value['environment']), {'PATH', 'CARGO_HOME', 'RUSTUP_HOME'})
        self.assertNotIn('MUST_NOT_APPEAR', json.dumps(value))
        self.assertFalse(value['qualified']); self.assertEqual(row['bytes'], path.stat().st_size)
        self.assertEqual(row['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual((row['mode'], row['uid'], row['gid']),
                         (0o755, os.getuid(), os.getgid()))
        self.assertEqual(row['elfMachine'], 62)
        self.api['selected_tools_final'](value)

    def test_missing_rust_and_nix_are_explicit_without_install_or_fallback(self):
        value = self.capture()
        for name in ('rustc', 'cargo', 'nix'):
            self.assertEqual(value['roles'][name]['status'], 'MISSING')
        self.assertFalse(value['rust199DirectPathsSelected'])
        self.api['selected_tools_final'](value)

    def test_wrong_architecture_remains_incompatible_metadata(self):
        self.tool(machine=183); value = self.capture()
        self.assertEqual(value['roles']['node']['physical']['elfMachine'], 183)
        self.assertFalse(value['roles']['node']['nativeX64ELFShape'])
        self.assertFalse(value['qualified'])

    def test_script_is_not_mislabelled_as_elf(self):
        p = self.bin / 'node'; p.write_bytes(b'#!/bin/sh\nexit 0\n'); p.chmod(0o755)
        row = self.capture()['roles']['node']
        self.assertIsNone(row['physical']['elfMachine'])
        self.assertFalse(row['nativeX64ELFShape'])

    def test_symlink_literal_and_real_physical_pin_are_separate(self):
        p = self.tool('actual-node'); (self.bin / 'node').symlink_to(p)
        row = self.capture()['roles']['node']
        self.assertEqual(row['literal']['linkTarget'], str(p))
        self.assertEqual(row['physical']['path'], str(p))

    def test_late_body_change_refuses(self):
        p = self.tool(); value = self.capture(); p.write_bytes(p.read_bytes() + b'changed')
        with self.assertRaisesRegex(ValueError, 'selected tool (resolution|body/state) changed'):
            self.api['selected_tools_final'](value)

    def test_late_resolution_change_and_new_missing_tool_refuse(self):
        p = self.tool('first'); link = self.bin / 'node'; link.symlink_to(p); value = self.capture()
        second = self.tool('second'); link.unlink(); link.symlink_to(second)
        with self.assertRaisesRegex(ValueError, 'resolution changed'):
            self.api['selected_tools_final'](value)
        link.unlink(); value = self.capture(); self.tool('nix')
        with self.assertRaisesRegex(ValueError, 'missing selected tool appeared'):
            self.api['selected_tools_final'](value)

    def test_oversized_and_special_selected_files_refuse(self):
        p = self.bin / 'node'
        with p.open('wb') as stream: stream.truncate(256 * 1024**2 + 1)
        with self.assertRaisesRegex(ValueError, 'bounded ordinary'):
            self.api['selected_tool_pin'](str(p))
        with self.assertRaisesRegex(ValueError, 'ordinary file'):
            self.api['selected_tool_pin'](str(self.bin))

    def test_bounded_environment_refuses(self):
        self.environment['PATH'] = 'x' * 16385
        with self.assertRaisesRegex(ValueError, 'bounded public'):
            self.capture()
        self.environment['PATH'] = ':'.join(['/none'] * 129)
        with self.assertRaisesRegex(ValueError, 'bounded explicit'):
            self.capture()

    def test_explicit_199_directory_selection_is_not_a_version_execution(self):
        directory = Path(self.environment['RUSTUP_HOME']) / 'toolchains/1.99.0-x86_64-unknown-linux-gnu/bin'
        directory.mkdir(parents=True)
        for name in ('rustc', 'cargo'): shutil.copyfile(self.tool(name), directory / name); (directory / name).chmod(0o755)
        self.environment['PATH'] = str(directory) + ':' + str(self.bin)
        self.assertTrue(self.capture()['rust199DirectPathsSelected'])
        shutil.rmtree(directory)
        self.assertFalse(self.capture()['rust199DirectPathsSelected'])

    def test_native_entry_guards_and_final_barrier_are_preserved(self):
        source = SOURCE.read_text(); tree = ast.parse(source)
        self.assertIn("sys.platform=='linux' and os.uname().machine=='x86_64' and os.getuid()!=0", source)
        self.assertIn("CURRENT75_NATIVE_INVENTORY_PYTHON", source)
        self.assertIn("qualified=False,productionCompatible=None", source)
        self.assertIsInstance(tree.body[-1], ast.Expr)
        self.assertIn("inventory120s final stdout deadline", ast.unparse(tree.body[-1]))
        self.assertEqual(ast.unparse(tree.body[-2]), 'selected_tools_final(selected_tools)')
        self.assertNotIn('subprocess', source)

    def test_historical_inverse_is_exact_and_refuses_changed_hunks(self):
        source = (ROOT / '.github/scripts/test_native_current75_observation.py').read_text()
        method = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                      and n.name == 'previous_selected_tool_inventory')
        scope = {}; exec(compile(ast.Module(body=[method], type_ignores=[]), '<inverse-unit>', 'exec'), scope)
        text = (ROOT / '.github/workflows/rust-backend-checks.yml').read_text()
        inverse = scope['previous_selected_tool_inventory']; restored = inverse(text)
        self.assertNotIn('tool_cargo_home=', restored)
        self.assertEqual(restored.count('CURRENT75_NATIVE_INVENTORY_PYTHON="$python"'), 1)
        with self.assertRaises(ValueError): inverse(text.replace('tool_cargo_home=', 'different=', 1))
        with self.assertRaises(ValueError): inverse(restored)

    def test_existing_metadata_route_is_only_environment_selection_not_setup(self):
        text = (ROOT / '.github/workflows/rust-backend-checks.yml').read_text()
        section = text.split('  native-platform-inventory:\n', 1)[1].split('  native-compiler-material-authorization:\n', 1)[0]
        self.assertIn('PATH="$tool_path" CARGO_HOME="$tool_cargo_home" RUSTUP_HOME="$tool_rustup_home"', section)
        self.assertIn('/usr/bin/timeout --signal=TERM --kill-after=5s 120s', section)
        self.assertIn('"$python" -I -S -B', section)
        self.assertIn('if: always()', section)
        for forbidden in ('nix build', 'cargo build', 'rustc --version', 'setup-node', 'rust-toolchain@'):
            self.assertNotIn(forbidden, section)


if __name__ == '__main__':
    if sys.argv[1:] == ['--metadata-smoke']:
        # Actual local filesystem reads through the production functions only.
        # This mode does not bypass/run the collector's hosted native admission.
        began = time.monotonic(); api = functions()
        value = api['selected_tool_inventory'](os.environ)
        api['selected_tools_final'](value)
        result = dict(status='LOCAL_UNQUALIFIED_METADATA_SMOKE_ONLY', qualified=False,
                      platform=sys.platform, machine=os.uname().machine, selected=value)
        raw = (json.dumps(result, sort_keys=True) + '\n').encode()
        if len(raw) > 900000: raise ValueError('bounded metadata smoke stdout')
        sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
        api['selected_tools_final'](value)
        if time.monotonic() - began >= 120: raise ValueError('metadata smoke120seconds')
    else:
        unittest.main()
