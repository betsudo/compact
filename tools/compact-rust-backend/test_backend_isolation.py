#!/usr/bin/env python3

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

"""Proof-profile selection must preserve workload and failure propagation."""
"""Keep the primary compiler and required gates independent of the experiment."""
from pathlib import Path
import gzip
import hashlib
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


class BackendIsolation(unittest.TestCase):
    def test_ordinary_gate_imports_without_experiment_modules(self):
        # Exercise the real import graph, including retained application gates.
        code = '''
import importlib.abc, sys
class RefuseExperiment(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith(('forge_', 'qualify_linux_', 'run_native_ci_forge')):
            raise ImportError('deferred experiment import: ' + fullname)
sys.meta_path.insert(0, RefuseExperiment())
import check_compactc_target, did_proof_gate, did_relation_gate
import did_digest_reducer_gate, did_primitive_reducer_gate, acc_jubjub_gate
'''
        subprocess.run([sys.executable, "-B", "-c", code],
                       cwd=Path(__file__).resolve().parent, check=True)

    def test_compiler_and_package_have_no_cache_entrypoint(self):
        for relative in ("compiler/compactc.ss", "compiler/config-params.ss",
                         "compiler/passes.ss", "flake.nix",
                         "tools/compact-rust-backend/src/bin/compactc.rs",
                         "tools/compact-rust-backend/compactc-launcher.sh"):
            source = (ROOT / relative).read_text()
            for token in ("zkir-cache", "COMPACT_ZKIR", "key_cache"):
                self.assertNotIn(token, source, relative)
        self.assertFalse((ROOT / "tools/compact-rust-backend/src/bin/compact-zkir-cache.rs").exists())
        self.assertFalse((ROOT / "tools/compact-rust-backend/src/bin_support/key_cache").exists()
                         and any((ROOT / "tools/compact-rust-backend/src/bin_support/key_cache").iterdir()))

    def test_required_workflows_have_no_experiment_route(self):
        for name in ("build-compiler.yml", "compiler-producer.yml", "rust-backend-checks.yml"):
            source = (ROOT / ".github/workflows" / name).read_text().lower()
            self.assertNotIn("forge", source, name)
            self.assertNotIn("native-snapshot", source, name)
            self.assertNotIn("prepare_native_seed", source, name)
        gate = (ROOT / "tools/compact-rust-backend/check_native_ci.sh").read_text()
        for command in ("--consumer --proof", "check_wallet_handoff.mjs",
                        "check_rejections.py",
                        "cargo test --workspace", "cargo clippy --workspace"):
            self.assertIn(command, gate)
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        fixture_job = workflow.split("  fixture-freshness:\n", 1)[1].split("  build:\n", 1)[0]
        self.assertIn("needs: compiler-linux", fixture_job)
        self.assertIn("--artifact-id \"$ARTIFACT_ID\"", fixture_job)
        self.assertIn("--source-sha \"$SOURCE_SHA\"", fixture_job)
        self.assertNotIn("check_fixture_outputs.py", fixture_job)
        self.assertEqual(workflow.count("check_fixture_outputs.py"), 0)
        self.assertNotIn("check_fixture_outputs.py", gate)
        archived = gzip.decompress((ROOT / "tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz").read_bytes())
        self.assertEqual(hashlib.sha256(archived).hexdigest(),
                         "6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d")
        self.assertEqual(archived.count(b"check_fixture_outputs.py"), 1)
        archived_fixture_job = archived.decode().split("  fixture-freshness:\n", 1)[1].split("  compiler-tests:\n", 1)[0]
        self.assertIn("'--current-emission-schema','corpus-pr831-cohort-v2'", archived_fixture_job)
        self.assertIn("--fixed-profile pr831-cohort-v1", archived_fixture_job)
        self.assertIn("--policy .github/pr831-cohort-fixture/delegation.json", archived_fixture_job)
        self.assertNotIn("'--current-emission-schema','corpus-source430-v2'", archived_fixture_job)
        self.assertIn("'--current-emission-compiler-import-context',os.environ['CURRENT_IMPORT_CONTEXT']", archived_fixture_job)
        # Keep the archived fixture assertions and bind the current owner too.
        exact_fixture_job = workflow.split("  fixture-freshness:\n", 1)[1].split("  compiler-tests:\n", 1)[0]
        self.assertIn("needs: [compiler-linux, compiler-linux-b4]", exact_fixture_job)
        self.assertIn("needs.compiler-linux.result == 'success'", exact_fixture_job)
        self.assertIn("needs.compiler-linux-b4.result == 'success'", exact_fixture_job)
        self.assertIn("--current-emission-schema corpus-pr841-runtime120-v1", exact_fixture_job)
        self.assertIn("--fixed-profile pr841-runtime120-v1", exact_fixture_job)
        self.assertIn("--policy .github/pr841-source430-fixture/delegation.json", exact_fixture_job)
        self.assertNotIn("--fixed-profile pr831-cohort-v1", exact_fixture_job)
        self.assertIn("--current-emission-compiler-import-context \"$CURRENT_IMPORT_CONTEXT\"", exact_fixture_job)
        preflight_tail = workflow.split("  source-preflight:\n", 1)[1]
        preflight_job = re.split(r"(?m)^  [a-z0-9-]+:$", preflight_tail, maxsplit=1)[0]
        self.assertNotIn("needs:", preflight_job)
        self.assertIn("check_oracle_acceptance.py", preflight_job)
        self.assertIn("python3 -B tools/compact-rust-backend/test_backend_isolation.py", preflight_job)
        self.assertIn("Check CHANGELOG.md top entry matches version files", preflight_job)
        build_job = workflow.split("  build:\n", 1)[1]
        self.assertIn("needs.source-preflight.result", build_job)
        self.assertIn('test "$PREFLIGHT_RESULT" = success', build_job)

    def test_local_test_drivers_have_no_experiment_route(self):
        for driver in ROOT.glob("run-*-test*.sh"):
            self.assertNotIn("forge_circuits", driver.read_text(), driver.name)


if __name__ == "__main__":
    unittest.main()
