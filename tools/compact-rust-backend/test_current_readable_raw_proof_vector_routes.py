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

"""Source and refusal checks for seven separately signed PR841 RAW proof routes."""

import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_readable_raw_proof_runtime120 as proof


ROOT = proof.ROOT
BACKEND = ROOT / 'tools/compact-rust-backend'
FEATURES = {
    'aggregate_literal_projection_widening': 'aggregate-literal-projection-widening',
    'fold_vector_result_widening': 'fold-vector-result-widening',
    'stateful_local_vector_widening': 'stateful-local-vector-widening',
    'stateful_vector_value_widening': 'stateful-vector-value-widening',
    'struct_member_literal_widening': 'struct-member-literal-widening',
    'vector_alias_source_widening': 'vector-alias-source-widening',
    'vector_product_elements': 'vector-product-elements',
}
HELD = {'direct_stateful_vector_literal_returns', 'stateful_product_vector_widening'}


def route(name):
    return BACKEND / ('check_' + name + '_proof.py')


def cargo_argv(source):
    """Read complete literal owner Cargo argv, keeping the admitted tool path as cargo."""
    commands = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.List) or len(node.elts) < 2:
            continue
        if not isinstance(node.elts[1], ast.Constant) or node.elts[1].value not in {'check', 'build', 'clippy'}:
            continue
        try:
            argv = ['cargo'] + [ast.literal_eval(item) for item in node.elts[1:]]
        except (ValueError, TypeError):
            continue
        if '-p' in argv and argv[argv.index('-p') + 1] == 'compact-rust-proof-smoke':
            commands.append(argv)
    return commands


class VectorRouteSelection(unittest.TestCase):
    def invoke(self, name, *flags, marker=None):
        with tempfile.TemporaryDirectory(prefix='pr841-raw-vector-') as directory:
            output = Path(directory) / 'proof-output'
            argv = [sys.executable, '-B', str(route(name)),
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
            self.assertFalse(output.exists(), name + ': refusal must precede output')
            self.assertNotEqual(result.returncode, 0, name)
            return result

    def test_each_explicit_route_requires_distinct_signed_policy(self):
        self.assertFalse((ROOT / proof.POLICY).exists())
        for name in FEATURES:
            with self.subTest(route=name):
                result = self.invoke(name, '--current-readable-raw',
                                     '--current-readable-raw-profile', proof.PROFILE)
                self.assertIn('distinct signed PR841 RAW proof-input policy required', result.stderr)

    def test_each_route_refuses_profile_without_opt_in_or_inherited_marker(self):
        for name in FEATURES:
            with self.subTest(route=name):
                profile = self.invoke(name, '--current-readable-raw-profile', proof.PROFILE)
                self.assertIn('requires explicit --current-readable-raw', profile.stderr)
                inherited = self.invoke(name, marker=proof.PREFIX + '0' * 64)
                self.assertIn('explicit --current-readable-raw required', inherited.stderr)

    def test_each_old_v2_route_keeps_its_physical_pin_refusal(self):
        for name in FEATURES:
            with self.subTest(route=name):
                result = self.invoke(name, '--current-readable-raw')
                self.assertIn('physical current RAW pin identity differs', result.stderr)

    def test_actual_owner_cargo_features_and_policy_code_closure(self):
        marker = proof.PREFIX + '0' * 64
        self.assertEqual(len(set(proof.CODE)), len(proof.CODE))
        self.assertIn('tools/compact-rust-backend/current_vector_widening_sources.py', proof.CODE)
        with patch.object(proof, 'selected', return_value=True):
            for name, feature in FEATURES.items():
                with self.subTest(route=name):
                    path = route(name)
                    self.assertIn(str(path.relative_to(ROOT)), proof.CODE)
                    commands = cargo_argv(path.read_text())
                    self.assertGreaterEqual(len(commands), 4)
                    self.assertTrue(any('--all-features' in command for command in commands))
                    self.assertTrue(any('--no-default-features' in command for command in commands))
                    explicit = [command for command in commands if '--features' in command]
                    self.assertGreaterEqual(len(explicit), 2)
                    self.assertEqual({command[command.index('--features') + 1]
                                      for command in explicit}, {feature})
                    for command in commands:
                        selected = proof.cargo_command(command, {proof.MARKER: marker})
                        if '--all-features' in command:
                            self.assertEqual(selected, command)
                        elif '--features' in command:
                            index = command.index('--features')
                            self.assertEqual(selected[index + 1], feature + ',current-readable-raw')
                            self.assertEqual(selected[:index + 1], command[:index + 1])
                            self.assertEqual(selected[index + 2:], command[index + 2:])
                        else:
                            self.assertEqual(selected[-2:], ['--features', 'current-readable-raw'])
        for name in HELD:
            self.assertIn(str(route(name).relative_to(ROOT)), proof.CODE)
            self.assertIn('--current-readable-raw-profile', route(name).read_text())
            self.assertIn('pr841-runtime120-v1', route(name).read_text())


if __name__ == '__main__':
    unittest.main()
