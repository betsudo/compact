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

"""Early refusal and original-owner preservation for the two native family proofs."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import current_readable_raw_proof_runtime120 as raw


ROOT = raw.ROOT
ROUTES = (
    'check_stateful_product_vector_widening_proof.py',
    'check_direct_stateful_vector_literal_returns_proof.py',
)
PROFILE_KEY = 'COMPACT_VECTOR_QUALIFICATION_PROFILE'


class NativeFamilyProofRoutes(unittest.TestCase):
    def invoke(self, route, *flags, native_profile=None):
        with tempfile.TemporaryDirectory(prefix='pr841-native-vector-proof-') as directory:
            output = Path(directory) / 'proof-output'
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
            env.pop(raw.MARKER, None)
            env.pop(PROFILE_KEY, None)
            if native_profile is not None:
                env[PROFILE_KEY] = native_profile
            command = [sys.executable, '-B',
                       str(ROOT / 'tools/compact-rust-backend' / route),
                       '--compiler-receipt', str(Path(directory) / 'absent-receipt'),
                       '--ts-runtime', str(Path(directory) / 'absent-runtime'),
                       '--zkir', str(Path(directory) / 'absent-zkir'),
                       '--output', str(output), *flags]
            result = subprocess.run(command, cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=45)
            self.assertNotEqual(result.returncode, 0, route)
            self.assertFalse(output.exists(), route + ': refusal must precede output')
            return result

    def test_new_routes_require_explicit_matching_native_and_raw_profiles(self):
        for route in ROUTES:
            with self.subTest(route=route):
                missing_raw = self.invoke(route, '--current-readable-raw-profile', raw.PROFILE,
                                          native_profile=raw.PROFILE)
                self.assertIn('requires explicit --current-readable-raw', missing_raw.stderr)
                missing_native = self.invoke(route, '--current-readable-raw',
                                             '--current-readable-raw-profile', raw.PROFILE)
                self.assertIn('matching PR841 native Vector profile required', missing_native.stderr)

    def test_missing_distinct_input_signature_refuses_before_output(self):
        self.assertFalse((ROOT / raw.POLICY).exists())
        for route in ROUTES:
            with self.subTest(route=route):
                result = self.invoke(route, '--current-readable-raw',
                                     '--current-readable-raw-profile', raw.PROFILE,
                                     native_profile=raw.PROFILE)
                self.assertIn('distinct signed PR841 RAW proof-input policy required',
                              result.stderr)

    def test_historical_v2_opt_in_keeps_original_pin_refusal(self):
        for route in ROUTES:
            with self.subTest(route=route):
                result = self.invoke(route, '--current-readable-raw')
                self.assertIn('physical current RAW pin identity differs', result.stderr)


if __name__ == '__main__':
    unittest.main()
