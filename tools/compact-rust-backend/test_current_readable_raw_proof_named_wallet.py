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

"""Named-shard and wallet RAW proof-input profile routing/refusal."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import check_compactc_target as cli
import current_readable_raw_proof_runtime120 as proof
from target_checks import native_pair_checks, recording_checks

ROOT = proof.ROOT
CLI = ROOT / 'tools/compact-rust-backend/check_compactc_target.py'
SHELL = ROOT / 'tools/compact-rust-backend/check_native_ci.sh'


class NamedWalletRawProofInput(unittest.TestCase):
    def test_named_shard_refuses_disposable_absent_policy_before_compiler_or_target(self):
        for selector in (('--scenario-shard', '0'), ('--coracle-guess',)):
            with self.subTest(selector=selector), tempfile.TemporaryDirectory() as directory:
                target = Path(directory) / 'not-created'
                with patch.dict(os.environ, COMPACTC='compiler-must-not-run',
                                CARGO_TARGET_DIR=str(target)), \
                     patch.object(proof, 'POLICY', str(Path(proof.POLICY).with_name('absent-selection-authority.json'))), \
                     patch.object(cli.sys, 'argv', [str(CLI), '--proof', *selector,
                                                    '--current-readable-raw',
                                                    '--current-readable-raw-profile', proof.PROFILE]):
                    os.environ.pop(proof.MARKER, None)
                    with self.assertRaisesRegex(ValueError, 'distinct signed PR841 RAW proof-input policy required'):
                        cli.main()
                self.assertFalse(target.exists())

    def test_named_profile_requires_explicit_flag_and_preserves_v2_refusal(self):
        for flags, expected in (
            (['--current-readable-raw-profile', proof.PROFILE],
             'requires explicit --current-readable-raw'),
            (['--current-readable-raw'], 'physical current RAW pin identity differs'),
        ):
            with self.subTest(flags=flags):
                env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
                env.pop(proof.MARKER, None)
                result = subprocess.run([sys.executable, '-B', str(CLI),
                                         '--scenario-shard', '0', *flags], cwd=ROOT,
                                        env=env, capture_output=True, text=True, timeout=45)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stderr)

    def test_profile_refuses_generic_unrelated_or_mixed_owner_before_policy(self):
        examples = ((), ('--proof',), ('--proof', '--core-only'),
                    ('--proof', '--effectful-return'), ('--scenario-shard', '0'),
                    ('--proof', '--scenario-shard', '3'),
                    ('--stateful-struct', '--proof'),
                    ('--coracle-guess',),
                    ('--coracle-guess', '--proof', '--shielded-send'))
        for owner in examples:
            with self.subTest(owner=owner), tempfile.TemporaryDirectory() as directory:
                target = Path(directory) / 'not-created'
                env = dict(os.environ, CARGO_TARGET_DIR=str(target),
                           PYTHONDONTWRITEBYTECODE='1')
                env.pop(proof.MARKER, None)
                result = subprocess.run(
                    [sys.executable, '-B', str(CLI), *owner,
                     '--current-readable-raw', '--current-readable-raw-profile', proof.PROFILE],
                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn('distinct signed PR841 RAW proof-input policy required', result.stderr)
                self.assertFalse(target.exists())

    def test_profile_admits_only_exact_parent_child_and_wallet_shapes(self):
        class ReachedAuthority(Exception):
            pass
        owners = [('--proof', '--scenario-shard', str(shard)) for shard in range(3)]
        owners.append(('--consumer', '--proof', '--core-only'))
        owners.extend((selector, *(('--proof',) if supports_proof else ()))
                      for selector, supports_proof in cli.NATIVE_SCENARIOS)
        self.assertEqual(len(owners), 30)
        with patch.object(proof, 'activate', side_effect=ReachedAuthority):
            for owner in owners:
                with self.subTest(owner=owner), patch.dict(os.environ), \
                     patch.object(cli.sys, 'argv', [str(CLI), *owner,
                                                    '--current-readable-raw',
                                                    '--current-readable-raw-profile', proof.PROFILE]):
                    os.environ.pop(proof.MARKER, None)
                    with self.assertRaises(ReachedAuthority):
                        cli.main()

    def test_named_fanout_preserves_original_shard_and_proof_flags(self):
        marker = proof.PREFIX + '0' * 64
        for shard in range(3):
            calls = []
            def activate(enabled, environment):
                self.assertTrue(enabled)
                environment[proof.MARKER] = marker
            with self.subTest(shard=shard), patch.dict(os.environ), \
                 patch.object(proof, 'activate', side_effect=activate), \
                 patch.object(cli, 'run', side_effect=lambda *args, **kwargs: calls.append(args)), \
                 patch.object(cli, 'check_complete_ir_binding'), \
                 patch.object(cli.native_targets, 'check') as native, \
                 patch.object(cli.sys, 'argv', [str(CLI), '--proof', '--scenario-shard', str(shard),
                                                '--current-readable-raw',
                                                '--current-readable-raw-profile', proof.PROFILE]):
                os.environ.pop(proof.MARKER, None)
                cli.main()
            native.assert_not_called()
            # The first command is the unchanged mixed-width IR preflight.
            self.assertEqual(calls[0][1:4], ('--target', 'rust', '--skip-zk'))
            scenarios = cli.select_native_scenario_shard(shard)
            self.assertEqual(calls[1:], [
                (sys.executable, str(CLI), selector,
                 *(('--proof',) if supports_proof else ()), '--current-readable-raw',
                 '--current-readable-raw-profile', proof.PROFILE)
                for selector, supports_proof in scenarios])

    def test_wallet_shell_refuses_failed_selector_before_any_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            for name in ('df', 'du', 'cargo', 'nix'):
                path = bin_dir / name
                path.write_text('#!/bin/sh\nprintf "%s\\n" "$0" >> "$TEST_LOG"\n')
                path.chmod(0o755)
            selector = bin_dir / 'python3'
            selector.write_text('#!/bin/sh\nprintf "selector refusal before owner\\n" >&2\nexit 71\n')
            selector.chmod(0o755)
            log = root / 'owners.log'
            env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'],
                       TEST_LOG=str(log), GITHUB_WORKSPACE=str(ROOT),
                       CARGO_TARGET_DIR=str(root / 'target'), RUNNER_TEMP=str(root),
                       PYTHONDONTWRITEBYTECODE='1')
            env.pop(proof.MARKER, None)
            result = subprocess.run(
                ['bash', str(SHELL), '--wallet-only', '--current-readable-raw',
                 '--current-readable-raw-profile=pr841-runtime120-v1'], cwd=ROOT,
                env=env, capture_output=True, text=True, timeout=45)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('selector refusal before owner', result.stderr)
            self.assertFalse(log.exists())

    def test_wallet_shell_rejects_ambiguous_profile_before_any_owner(self):
        profile = '--current-readable-raw-profile=pr841-runtime120-v1'
        for arguments in ((profile,), ('--current-readable-raw', profile),
                          ('--current-readable-raw', profile, profile),
                          ('--current-readable-raw', '--current-readable-raw-profile=unknown')):
            with self.subTest(arguments=arguments):
                result = subprocess.run(['bash', str(SHELL), *arguments], cwd=ROOT,
                                        capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('usage:', result.stderr)

    def test_wallet_shell_mock_preflight_and_exact_forwarding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            for name in ('python3', 'df', 'du', 'cargo', 'nix'):
                path = bin_dir / name
                path.write_text('#!/bin/sh\nprintf "%s %s\\n" "${0##*/}" "$*" >> "$TEST_LOG"\n')
                path.chmod(0o755)
            log = root / 'owners.log'
            env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'],
                       TEST_LOG=str(log), GITHUB_WORKSPACE=str(ROOT),
                       CARGO_TARGET_DIR=str(root / 'target'), RUNNER_TEMP=str(root))
            subprocess.run(['bash', str(SHELL), '--wallet-only', '--current-readable-raw',
                            '--current-readable-raw-profile=pr841-runtime120-v1'], cwd=ROOT,
                           env=env, check=True, capture_output=True, text=True)
            lines = log.read_text().splitlines()
            self.assertEqual(lines[0], 'python3 -I -')
            owner, = [line for line in lines if 'check_compactc_target.py --consumer --proof' in line]
            self.assertIn('--core-only --current-readable-raw --current-readable-raw-profile pr841-runtime120-v1', owner)
            self.assertEqual(owner.count('--current-readable-raw-profile'), 1)

    def test_version_dispatch_and_historical_formatted_assertions(self):
        marker = proof.PREFIX + '0' * 64
        for module in (native_pair_checks, recording_checks):
            previous = module._RAW_AUTHORITY
            module._RAW_AUTHORITY = None
            try:
                with self.subTest(module=module.__name__), \
                     patch.dict(os.environ, {proof.MARKER: marker}), \
                     patch.object(proof, 'selected', return_value=True) as selected, \
                     patch.object(proof, 'expected_formatted', return_value=b'current selected fixture') as formatted:
                    self.assertIs(module._current_raw_authority(), proof)
                    selected.assert_called()
                    selected.reset_mock()
                    original = b'existing flat fixture only'
                    self.assertEqual(module._formatted_fixture(
                        proof, original, 'typed:owner', b'old baseline', {}),
                        b'current selected fixture')
                    formatted.assert_called_once_with('typed:owner', b'old baseline', {})
                with patch.dict(os.environ, {proof.MARKER: 'historical-v2'}):
                    older = Mock()
                    older.expected_formatted.return_value = b'old selected fixture'
                    self.assertEqual(module._formatted_fixture(
                        older, b'flat', 'typed:owner', b'old baseline', {}),
                        b'old selected fixture')
                    older.expected_formatted.assert_called_once()
            finally:
                module._RAW_AUTHORITY = previous

    def test_selection_closure_binds_named_and_wallet_owner_code(self):
        expected = {
            'tools/compact-rust-backend/check_compactc_target.py',
            'tools/compact-rust-backend/check_native_ci.sh',
            'tools/compact-rust-backend/native_scenario_shards.json',
            *('tools/compact-rust-backend/target_checks/' + name + '.py'
              for name in ('application_checks', 'collection_proofs', 'generated_contract',
                           'intent_checks', 'native_pair_checks', 'native_targets',
                           'proof_artifacts', 'recording_checks', 'scalar_checks',
                           'shared_runtime', 'shielded')),
        }
        self.assertTrue(expected <= set(proof.CODE))
        self.assertEqual(len(proof.CODE), len(set(proof.CODE)))


if __name__ == '__main__':
    unittest.main()
