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

"""Source and refusal checks for the distinct nested PR841 RAW proof route."""

import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import check_nested_component_products_proof as nested
import current_extended_sources as extended
import current_readable_raw_proof_runtime120 as proof
from test_current_readable_raw_proof_vector_routes import cargo_argv


ROOT = proof.ROOT
ROUTE = ROOT / 'tools/compact-rust-backend/check_nested_component_products_proof.py'


class NestedRouteSelection(unittest.TestCase):
    def invoke(self, *flags, marker=None):
        with tempfile.TemporaryDirectory(prefix='pr841-raw-nested-') as directory:
            output = Path(directory) / 'proof-output'
            argv = [sys.executable, '-B', str(ROUTE),
                    '--compiler-receipt', str(Path(directory) / 'absent-receipt'),
                    '--ts-runtime', str(Path(directory) / 'absent-runtime'),
                    '--zkir', str(Path(directory) / 'absent-zkir'),
                    '--output', str(output), *flags]
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
            env.pop(proof.MARKER, None)
            if marker is not None:
                env[proof.MARKER] = marker
            result = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True,
                                    text=True, timeout=45)
            self.assertFalse(output.exists(), 'refusal must precede proof output')
            self.assertNotEqual(result.returncode, 0)
            return result

    def test_nested_profile_requires_distinct_signed_policy_before_output(self):
        self.assertFalse((ROOT / proof.POLICY).exists())
        result = self.invoke('--current-readable-raw',
                             '--current-readable-raw-profile', proof.PROFILE)
        self.assertIn('distinct signed PR841 RAW proof-input policy required', result.stderr)

    def test_nested_mixed_and_old_markers_refuse(self):
        profile = self.invoke('--current-readable-raw-profile', proof.PROFILE)
        self.assertIn('requires explicit --current-readable-raw', profile.stderr)
        inherited = self.invoke(marker=proof.PREFIX + '0' * 64)
        self.assertIn('explicit --current-readable-raw required', inherited.stderr)
        old = self.invoke('--current-readable-raw')
        self.assertIn('physical current RAW pin identity differs', old.stderr)

    def test_nested_actual_cargo_commands_and_historical_extended_profile(self):
        source = ROUTE.read_text()
        commands = cargo_argv(source)
        self.assertGreaterEqual(len(commands), 5)
        marker = proof.PREFIX + '0' * 64
        with patch.object(proof, 'selected', return_value=True):
            for command in commands:
                selected = proof.cargo_command(command, {proof.MARKER: marker})
                if '--all-features' in command:
                    self.assertEqual(selected, command)
                elif '--features' in command:
                    index = command.index('--features')
                    self.assertEqual(command[index + 1],
                                     'nested-component-products,extended-current-api')
                    self.assertEqual(selected[index + 1],
                                     'nested-component-products,extended-current-api,current-readable-raw')
                    self.assertEqual(selected[:index + 1], command[:index + 1])
                    self.assertEqual(selected[index + 2:], command[index + 2:])
                else:
                    self.assertIn('--no-default-features', command)
                    self.assertEqual(selected[-2:], ['--features', 'current-readable-raw'])
        calls = [node for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                 and node.func.id == 'extended_environment']
        self.assertEqual(len(calls), 1)
        self.assertFalse(calls[0].keywords)
        env = {}
        with patch.object(extended, '_rows', return_value={}):
            self.assertEqual(extended.current_environment(env), extended.TABLE_SHA256)
        self.assertEqual(env, {'COMPACT_EXTENDED_API_SOURCE_EPOCH': extended.TABLE_SHA256})

    def test_custom_runner_dispatches_new_cargo_and_child_without_native_override(self):
        marker = proof.PREFIX + '0' * 64
        env = {proof.MARKER: marker}
        completed = subprocess.CompletedProcess(['unused'], 0, '', '')
        cargo = ['cargo', 'check', '-p', 'compact-rust-proof-smoke', '--features',
                 'nested-component-products,extended-current-api']
        child = [sys.executable, str(Path(nested.main_gate.__file__)),
                 '--compiler-receipt', '/unavailable', '--output', '/unavailable-output']
        with tempfile.TemporaryDirectory(prefix='pr841-nested-dispatch-') as directory, \
             patch.object(proof, 'selected', return_value=True), \
             patch.object(nested, 'bounded_command', return_value=completed):
            receipt = {'commands': []}
            nested.run_logged(cargo, 'cargo', Path(directory), receipt, env=env)
            nested.run_logged(child, 'native-child', Path(directory), receipt, env=env)
            self.assertEqual(receipt['commands'][0]['argv'][-1],
                             'nested-component-products,extended-current-api,current-readable-raw')
            self.assertEqual(receipt['commands'][1]['argv'], child)
        self.assertEqual({str(Path(nested.main_gate.__file__).relative_to(ROOT)),
                          str(ROUTE.relative_to(ROOT)),
                          'tools/compact-rust-backend/current_extended_sources.py'} - set(proof.CODE), set())

    def test_custom_runner_retains_old_v2_dispatch(self):
        command = ['cargo', 'metadata', '--locked']
        completed = subprocess.CompletedProcess(['unused'], 0, '', '')
        with tempfile.TemporaryDirectory(prefix='pr841-nested-old-') as directory, \
             patch.object(proof.old, 'owner_command', return_value=command) as old_owner, \
             patch.object(nested, 'bounded_command', return_value=completed):
            receipt = {'commands': []}
            env = {proof.MARKER: 'historical-v2-marker'}
            nested.run_logged(command, 'old', Path(directory), receipt, env=env)
            old_owner.assert_called_once_with(command, env)
            self.assertEqual(receipt['commands'][0]['argv'], command)


if __name__ == '__main__':
    unittest.main()
