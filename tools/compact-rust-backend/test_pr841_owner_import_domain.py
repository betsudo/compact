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

"""Source-only retained-import controls for the first PR841 proof owner."""

from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
DOMAIN = ROOT / "tools/compact-rust-backend/pr841_owner_import_domain.py"

PROBE = r'''
import importlib
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile

source, action = Path(sys.argv[1]), sys.argv[2]
domain_path = source / "tools/compact-rust-backend/pr841_owner_import_domain.py"
spec = importlib.util.spec_from_file_location("owner_import_domain", domain_path)
domain_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(domain_module)
paths = set(domain_module.module_paths().values()) | {domain_module.DIRECT}
assert len(paths) == 52 and len(domain_module.SIBLINGS) == 40
assert len(domain_module.TARGET_CHECKS) == 11
pins = {}
manifest = source / "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv"
for line in manifest.read_text().splitlines():
    mode, size, digest, path = line.split("\t")
    if path in paths:
        pins[path] = dict(path=path, bytes=int(size), sha256=digest, mode=mode)
assert set(pins) == paths

with tempfile.TemporaryDirectory(prefix="pr841-owner-import-") as directory:
    # Import-time fixture checks in the original owner need the real checkout;
    # mutation cases instead run against disposable exact Code copies.
    root = source if action == "positive" else Path(directory).resolve()
    if root != source:
        for path in paths:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / path, target)
    changed = root / domain_module.module_paths()["target_checks.proof_artifacts"]
    if action == "bad-pin":
        changed.write_bytes(changed.read_bytes() + b"# changed\n")
    if action == "symlink":
        changed.unlink()
        changed.symlink_to(source / domain_module.module_paths()["target_checks.proof_artifacts"])
    try:
        domain = domain_module.OwnerImportDomain(root, pins)
    except (OSError, ValueError):
        assert action in ("bad-pin", "symlink")
        print("refused-before-activation")
    else:
        assert action not in ("bad-pin", "symlink")
        try:
            domain.activate()
            if action == "positive":
                owner = importlib.import_module("check_vector_component_products_proof")
                child = importlib.import_module("check_vector_component_products")
                assert owner.__file__ == str(root / domain_module.module_paths()[owner.__name__])
                assert child.__file__ == str(root / domain_module.module_paths()[child.__name__])
                import target_checks.collection_proofs
                assert target_checks.collection_proofs.__name__ == "target_checks.collection_proofs"
                direct = importlib.util.spec_from_file_location(
                    domain_module.DIRECT_NAME, root / domain_module.DIRECT)
                module = importlib.util.module_from_spec(direct)
                direct.loader.exec_module(module)
                assert module.__name__ == domain_module.DIRECT_NAME
                domain.check()
                print("positive-retained")
            else:
                try:
                    if action == "unknown-checkout":
                        (root / "tools/compact-rust-backend/evil_local.py").write_text("RAISED=True\n")
                        sys.path.insert(0, str(root / "tools/compact-rust-backend"))
                        importlib.import_module("evil_local")
                    elif action == "unknown-package":
                        (root / "tools/compact-rust-backend/target_checks/evil.py").write_text("RAISED=True\n")
                        importlib.import_module("target_checks.evil")
                    elif action == "direct-bypass":
                        importlib.util.spec_from_file_location(
                            "other", root / domain_module.DIRECT)
                    elif action == "post-capture-mutation":
                        changed.write_bytes(changed.read_bytes() + b"# changed\n")
                        domain.check()
                    elif action == "rebound":
                        moved = changed.with_suffix(".old")
                        changed.rename(moved)
                        shutil.copy2(moved, changed)
                        domain.check()
                    else:
                        raise AssertionError("unknown case")
                except (OSError, ValueError, ModuleNotFoundError):
                    print("refused-" + action)
                else:
                    raise AssertionError("untrusted case admitted: " + action)
        finally:
            domain.close()
'''


class OwnerImportDomainTests(unittest.TestCase):
    def test_retained_namespace_relative_import_and_direct_role(self):
        self.probe("positive", "positive-retained")

    def test_unknown_checkout_module_stays_closed_after_sys_path_insert(self):
        self.probe("unknown-checkout", "refused-unknown-checkout")

    def test_unknown_namespace_child_stays_closed(self):
        self.probe("unknown-package", "refused-unknown-package")

    def test_direct_file_loader_cannot_bypass_retained_code(self):
        self.probe("direct-bypass", "refused-direct-bypass")

    def test_pre_activation_pin_change_and_symlink_refuse(self):
        self.probe("bad-pin", "refused-before-activation")
        self.probe("symlink", "refused-before-activation")

    def test_post_capture_mutation_and_name_rebound_refuse(self):
        self.probe("post-capture-mutation", "refused-post-capture-mutation")
        self.probe("rebound", "refused-rebound")

    def probe(self, action, expected):
        result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", PROBE,
                                 str(ROOT), action], capture_output=True, text=True,
                                timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), expected)


if __name__ == "__main__":
    unittest.main()
