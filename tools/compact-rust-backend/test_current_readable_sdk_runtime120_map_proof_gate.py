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

"""Fail-closed proof-only authority, child and build-admission controls."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_extended_sources_proof_runtime120 as helper
import current_readable_sdk_runtime120_map_proof_gate as gate
import check_map_size_expression as original


class MapProofGateTests(unittest.TestCase):
    def test_cli_refuses_unisolated_bytecode_before_local_imports(self):
        script = str(Path(gate.__file__))
        environment = dict(os.environ)
        environment.pop('PYTHONPYCACHEPREFIX', None)
        unisolated = subprocess.run(
            [sys.executable, '-B', script, '--help'], env=environment,
            capture_output=True, text=True, timeout=30)
        self.assertNotEqual(unisolated.returncode, 0)
        self.assertIn('Map proof gate requires pycache_prefix=/dev/null',
                      unisolated.stderr)
        self.assertFalse(unisolated.stdout)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            copied_gate = directory / 'map_gate.py'
            copied_gate.write_bytes(Path(script).read_bytes())
            marker = directory / 'shadow-ran'
            (directory / 'argparse.py').write_text(
                f'open({str(marker)!r}, "w").write("loaded")\n')
            shadowed = subprocess.run(
                [sys.executable, '-B', str(copied_gate), '--help'],
                env=environment, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(shadowed.returncode, 0)
            self.assertIn('Map proof gate requires pycache_prefix=/dev/null',
                          shadowed.stderr)
            self.assertFalse(marker.exists(), 'stdlib-name shadow ran before guard')
        isolated = subprocess.run(
            [sys.executable, '-B', '-X', 'pycache_prefix=/dev/null',
             script, '--help'], env=environment,
            capture_output=True, text=True, timeout=30)
        self.assertEqual(isolated.returncode, 0, isolated.stderr)
        self.assertIn('inspect-unsigned', isolated.stdout)

    def test_distinct_proof_grant_and_build_json_contract(self):
        self.assertEqual(gate.GRANT,
                         'ONE_DARWIN_ARM64_MAP_SIZE_PROOF_VERIFY_FUNDED_STRICT_REPLAY_ONLY')
        self.assertEqual(gate.BUILD_SCHEMA,
                         'compact-runtime120-map-size-build-admission/v1')
        self.assertEqual(gate.ENV, (
            'RUNTIME120_MAP_PROOF_AUTHORITY', 'RUNTIME120_MAP_PROOF_PREFLIGHT',
            'RUNTIME120_MAP_PROOF_GO', 'RUNTIME120_MAP_PROOF_CLAIM',
            'RUNTIME120_MAP_PROOF_CAP_FD'))
        self.assertNotEqual(gate.GRANT, gate.primitives.MAP_GRANT)
        admission = {
            'claim': '/absent/claim', 'sourceHead': 'a' * 40,
            'authority': {'sha256': 'b' * 64},
            'preflight': {'sha256': 'c' * 64},
            'go': {'sha256': 'd' * 64}}
        with patch.object(gate, 'inspect_signed', return_value=admission), \
             patch.object(gate, 'claimed_child', return_value=(
                 {}, {'sha256': 'e' * 64}, {})):
            result = gate.verify_build_grant('/absent/a', '/absent/p',
                                             '/absent/g', '/absent/claim')
        self.assertEqual(result, {
            'schema': gate.BUILD_SCHEMA, 'status': 'SIGNED_CLAIMED_BUILD_ADMITTED',
            'sourceHead': 'a' * 40, 'authoritySHA256': 'b' * 64,
            'preflightSHA256': 'c' * 64, 'goSHA256': 'd' * 64,
            'claimSHA256': 'e' * 64,
            'proofExecutionGranted': True, 'proofExecuted': False})

    def test_direct_checker_and_missing_or_mixed_grant_refuse(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, 'separate signed one-use'):
                helper.readable_sdk_profile(True, helper.PROFILE)
            with self.assertRaisesRegex(ValueError, 'separate signed one-use'):
                helper.source('/absent/source')
            with self.assertRaisesRegex(ValueError, 'separate signed one-use'):
                helper.inputs(readable_sdk=True, readable_profile=helper.PROFILE)
            with self.assertRaisesRegex(ValueError, 'separate signed one-use'):
                helper.goldens('/absent/source', readable_sdk=True,
                               readable_profile=helper.PROFILE)
        with patch.dict(os.environ, {'RUNTIME120_LOCAL_GO': 'nonproof'}, clear=True):
            with self.assertRaisesRegex(ValueError, 'separate signed one-use'):
                helper.readable_sdk_profile(True, helper.PROFILE)

    def test_runner_admission_rechecks_claim_and_finite_mode_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary).resolve(strict=True) / 'proof'
            claim = output.with_name('proof.go.claim')
            admission = {
                'claim': str(claim), 'sourceHead': 'a' * 40,
                'authority': {'sha256': 'b' * 64},
                'preflight': {'sha256': 'c' * 64},
                'go': {'sha256': 'd' * 64}}
            receipt = {'plan': {'output': str(output)}}
            with patch.object(gate, 'inspect_signed', return_value=admission) as signed, \
                 patch.object(gate, 'claimed_child', return_value=(
                     {}, {'sha256': 'e' * 64}, {})) as child, \
                 patch.object(gate, 'checked_receipt', return_value=(receipt, {})):
                row = gate.verify_runner_grant(
                    '/absent/a', '/absent/p', '/absent/g', str(claim),
                    'map', str(output / 'changed-ir'))
                self.assertEqual(row, {
                    'schema': gate.RUNNER_SCHEMA,
                    'status': 'SIGNED_CLAIMED_RUNNER_ADMITTED',
                    'sourceHead': 'a' * 40,
                    'authoritySHA256': 'b' * 64,
                    'preflightSHA256': 'c' * 64,
                    'goSHA256': 'd' * 64,
                    'claimSHA256': 'e' * 64,
                    'output': str(output),
                    'generated': str(output / 'changed-ir'),
                    'mode': 'map', 'proofExecutionGranted': True,
                    'proofExecuted': False})
                signed.assert_called_with('/absent/a', '/absent/p', '/absent/g',
                                          claim_state='present')
                child.assert_called_with(admission, '/absent/g', claim)
                with self.assertRaisesRegex(ValueError, 'runner root differs'):
                    gate.verify_runner_grant(
                        '/absent/a', '/absent/p', '/absent/g', str(claim),
                        'verify', str(output / 'changed-ir'))
                with self.assertRaisesRegex(ValueError, 'runner root differs'):
                    gate.verify_runner_grant(
                        '/absent/a', '/absent/p', '/absent/g', str(claim),
                        'map', str(Path(temporary).resolve(strict=True) / 'unrelated'))
                with self.assertRaisesRegex(ValueError, 'unknown Map proof runner mode'):
                    gate.verify_runner_grant(
                        '/absent/a', '/absent/p', '/absent/g', str(claim),
                        'other', str(output / 'generated'))

    def test_unsigned_and_invalid_signature_cannot_build_or_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve(strict=True)
            authority = directory / 'authority.json'
            signature = directory / 'authority.json.asc'
            authority.write_text('{}\n')
            signature.write_text('not a detached signature\n')
            authority.chmod(0o600)
            signature.chmod(0o600)
            before = sorted(path.name for path in directory.iterdir())
            with self.assertRaises((ValueError, OSError)):
                gate.inspect_unsigned(authority, directory / 'absent-preflight')
            with self.assertRaises((ValueError, OSError)):
                gate.verify_build_grant(authority, directory / 'absent-preflight',
                                        directory / 'absent-go', directory / 'absent-claim')
            with self.assertRaises((ValueError, OSError)):
                gate.verify_runner_grant(authority, directory / 'absent-preflight',
                                         directory / 'absent-go', directory / 'absent-claim',
                                         'map', directory / 'generated')
            with self.assertRaises((ValueError, OSError)):
                gate.execute(authority, directory / 'absent-preflight',
                             directory / 'absent-go')
            self.assertEqual(sorted(path.name for path in directory.iterdir()), before)
            self.assertFalse((directory / 'absent-claim').exists())
        run = subprocess.run([
            sys.executable, '-B', '-X', 'pycache_prefix=/dev/null',
            str(Path(gate.__file__)), gate.COMMAND,
            '--authority', '/absent/authority',
            '--preflight', '/absent/preflight',
            '--go', '/absent/go', '--claim', '/absent/claim',
        ], capture_output=True, text=True, timeout=30)
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(run.stdout)

    def test_claimed_child_requires_existing_bound_token_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            claim = Path(temporary).resolve(strict=True) / 'claim'
            admission = {'claim': str(claim)}
            with self.assertRaises((OSError, ValueError)):
                gate.claimed_child(admission, claim.parent / 'go', claim)

    def test_fixed_map_source_and_epoch_projection_after_capability(self):
        # This bypass is scoped to the test process and checks the selected
        # source/data functions only. It does not grant execution to the CLI.
        with patch.object(helper, '_capability', return_value={'case': gate.preflight.CASE}):
            source = helper.source(original.SOURCE)
            self.assertTrue(source.is_file())
            self.assertNotEqual(source, original.SOURCE)
            goldens, programs = helper.goldens(
                source, readable_sdk=True, readable_profile=helper.PROFILE)
            self.assertTrue((goldens / 'lib.raw.rs').is_file())
            self.assertEqual(len(list(programs.glob('*.json'))), 8)
            self.assertGreaterEqual(len(helper.inputs(
                readable_sdk=True, readable_profile=helper.PROFILE)), 838)
            environment = {}
            self.assertEqual(helper.current_environment(
                environment, readable_sdk=True, readable_profile=helper.PROFILE),
                gate.preflight.PROOF_EPOCH)
            self.assertEqual(environment[helper.PROOF_MARKER],
                             gate.preflight.PROOF_EPOCH)


if __name__ == '__main__':
    unittest.main()
