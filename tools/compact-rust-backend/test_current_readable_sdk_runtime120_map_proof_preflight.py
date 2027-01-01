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

"""Unarmed proof preflight and reserved build-admission refusals."""

import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_readable_sdk_runtime120_map_proof_gate as gate
import current_readable_sdk_runtime120_map_proof_preflight as preflight


class MapProofPreflightTests(unittest.TestCase):
    def test_proof_grant_interface_is_distinct_and_unarmed(self):
        self.assertEqual(preflight.PROFILE, 'runtime120-readable16-proof-v1')
        self.assertEqual(preflight.PROOF_EPOCH,
                         '0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0')
        self.assertEqual(gate.COMMAND, 'verify-build-grant')
        self.assertEqual(gate.AUTHORITY_SCHEMA,
                         'compact-runtime120-map-size-local-proof-authority/v1')
        self.assertEqual(gate.GO_SCHEMA,
                         'compact-runtime120-map-size-local-proof-go/v1')
        self.assertEqual(gate.GRANT,
                         'ONE_DARWIN_ARM64_MAP_SIZE_PROOF_VERIFY_FUNDED_STRICT_REPLAY_ONLY')
        self.assertTrue(all(name.startswith('RUNTIME120_MAP_PROOF_') for name in gate.ENV))
        with self.assertRaises((ValueError, OSError)):
            gate.verify_build_grant('/absent/authority', '/absent/preflight',
                                    '/absent/go', '/absent/claim')
        run = subprocess.run([
            sys.executable, '-B', '-X', 'pycache_prefix=/dev/null',
            str(Path(gate.__file__)), gate.COMMAND,
            '--authority', '/abs/a', '--preflight', '/abs/p',
            '--go', '/abs/g', '--claim', '/abs/c',
        ], capture_output=True, text=True, timeout=30)
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(run.stdout)

    def test_source_closure_and_k7_parameter_refusals(self):
        bindings = preflight._source_paths()
        self.assertEqual(set(bindings), {
            'proofChecker', 'originalProofChecker', 'proofDerivation',
            'proofHelper', 'proofPreflight', 'proofBuildGate', 'proofAuditor', 'rustBuild',
            'claimPrimitives', 'signatureVerifier', 'goldenPolicyCode',
            'rustSelection', 'goldenSubject', 'goldenSignature',
            'candidateManifest', 'source', 'lockfile'})
        self.assertEqual(bindings['proofChecker']['sha256'],
                         '559df19a25f7591e4d606f071257cb58d63a6d862ed66389b07775eb98e28a29')
        owner = preflight._owner_pins()
        self.assertEqual(len(owner['originalGoldens']), 10)
        self.assertTrue(owner['readableSource']['path'].endswith('.compact'))
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root).resolve(strict=True)
            (directory / preflight.K7_NAME).write_bytes(b'changed parameter')
            with self.assertRaisesRegex(ValueError, 'locked Map k7 parameter differs'):
                preflight.verified_k7(directory)
        actual = Path('/Users/ysh/.cache/midnight/zk-params')
        if actual.is_dir():
            self.assertEqual(preflight.verified_k7(actual)['sha256'],
                             preflight.K7_SHA256)

    def test_mixed_environment_refuses_before_tool_or_output_use(self):
        supported = (platform.system(), platform.machine()) in {
            ('Darwin', 'arm64'), ('Linux', 'aarch64')}
        refusal = ('mixed proof selector' if supported
                   else 'runtime120 proof source preflight host differs')
        with patch.dict(os.environ, {'RUNTIME120_LOCAL_GO': 'unrelated'}, clear=False):
            with self.assertRaisesRegex(ValueError, refusal):
                preflight.snapshot('/nonexistent/compiler', '/nonexistent/recipe',
                                   '/nonexistent/zkir', '/nonexistent/parameters',
                                   '/nonexistent/output', '/nonexistent/target')


if __name__ == '__main__':
    unittest.main()
