#!/usr/bin/env python3

# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# 	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Owned-temp Cargo transport controls; no real Cargo/compiler execution."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import consumer_cargo as owner


REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
ROOT_LOCK = '\n'.join([
    'version = 4', '[[package]]', 'name = "ecdsa"', 'version = "0.17.0"',
    'source = "' + REGISTRY + '"', 'checksum = "' + 'a' * 64 + '"',
    '[[package]]', 'name = "ecdsa"', 'version = "0.16.9"',
    'source = "' + REGISTRY + '"', 'checksum = "' + 'b' * 64 + '"',
    '[[package]]', 'name = "k256"', 'version = "0.14.0"',
    'source = "' + REGISTRY + '"', 'checksum = "' + 'c' * 64 + '"', '',
])


class IntentConsumerLockTests(unittest.TestCase):
    def fixture(self, path):
        root, generated, consumer = path / "source", path / "generated", path / "consumer"
        root.mkdir()
        (root / "Cargo.toml").write_text(
            '[workspace]\n[patch.crates-io]\n'
            'midnight-test = { git = "https://example.invalid/sdk", rev = "abc" }\n')
        (root / "Cargo.lock").write_text(ROOT_LOCK)
        (generated / "contract").mkdir(parents=True)
        (generated / "contract/Cargo.toml").write_text(
            '[package]\nname="compact-contract-fixture"\nversion="0.1.0"\n'
            'edition="2024"\n[lib]\npath="lib.rs"\n')
        (generated / "contract/lib.rs").write_text('pub fn control() {}\n')
        metadata = {"workspace_root": str(consumer), "packages": [
            {"name": "compact-intent-check", "version": "0.1.0", "source": None,
             "manifest_path": str(consumer / "Cargo.toml")},
            {"name": "compact-contract-fixture", "version": "0.1.0", "source": None,
             "manifest_path": str(generated / "contract/Cargo.toml")},
            {"name": "ecdsa", "version": "0.17.0", "source": REGISTRY},
            {"name": "k256", "version": "0.14.0", "source": REGISTRY},
        ]}
        return root, generated, consumer, metadata

    def callbacks(self, root, consumer, metadata, events, *, resolve=None, check=None):
        def capture(command, **kwargs):
            events.append("metadata")
            self.assertEqual((consumer / "Cargo.lock").read_bytes(), (root / "Cargo.lock").read_bytes())
            self.assertEqual(command, ["cargo", "+1.99.0", "metadata", "--offline",
                "--manifest-path", str(consumer / "Cargo.toml"), "--format-version", "1"])
            self.assertTrue(kwargs["check"])
            (consumer / "Cargo.lock").write_text(ROOT_LOCK +
                '[[package]]\nname="compact-intent-check"\nversion="0.1.0"\n'
                '[[package]]\nname="compact-contract-fixture"\nversion="0.1.0"\n')
            if resolve is not None:
                resolve()
            return subprocess.CompletedProcess(command, 0, json.dumps(metadata), "")
        def run(*command, **kwargs):
            events.append("check")
            self.assertEqual(command, ("cargo", "+1.99.0", "check", "--locked", "--offline",
                "--manifest-path", str(consumer / "Cargo.toml")))
            self.assertEqual(kwargs["cwd"], consumer)
            if check is not None:
                check()
        return capture, run

    def test_seed_patches_resolution_then_locked_check_keeps_generated_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, generated, consumer, metadata = self.fixture(Path(tmp).resolve())
            before = owner._generated_snapshot(generated)
            events = []
            capture, run = self.callbacks(root, consumer, metadata, events)
            owner.check_generated_crate(generated, consumer, workspace=root, run=run, capture=capture)
            self.assertEqual(events, ["metadata", "check"])
            manifest = (consumer / "Cargo.toml").read_text()
            self.assertIn('[patch.crates-io]', manifest)
            self.assertIn('contract_under_test={package="compact-contract-fixture",path=', manifest)
            self.assertEqual(owner._generated_snapshot(generated), before)
            self.assertFalse((generated / "contract/Cargo.lock").exists())
            self.assertEqual((root / "Cargo.lock").read_text(), ROOT_LOCK)

    def test_external_identity_drift_refuses_before_check(self):
        for field, value in (("version", "0.18.0"), ("source", "git+https://example.invalid/ecdsa#other")):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root, generated, consumer, metadata = self.fixture(Path(tmp).resolve())
                metadata["packages"][2][field] = value
                events = []
                capture, run = self.callbacks(root, consumer, metadata, events)
                with self.assertRaisesRegex(ValueError, "resolved external identity differs"):
                    owner.check_generated_crate(generated, consumer, workspace=root, run=run, capture=capture)
                self.assertEqual(events, ["metadata"])

    def test_external_checksum_drift_refuses_before_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, generated, consumer, metadata = self.fixture(Path(tmp).resolve())
            events = []
            def resolve():
                lock = consumer / "Cargo.lock"
                lock.write_text(lock.read_text().replace('a' * 64, 'f' * 64))
            capture, run = self.callbacks(root, consumer, metadata, events, resolve=resolve)
            with self.assertRaisesRegex(ValueError, "external lock identity/checksum differs"):
                owner.check_generated_crate(generated, consumer, workspace=root, run=run, capture=capture)
            self.assertEqual(events, ["metadata"])

    def test_unexpected_local_dependency_refuses_before_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, generated, consumer, metadata = self.fixture(Path(tmp).resolve())
            extra = root / "unrelated.toml"
            extra.write_text('[package]\nname="unrelated"\nversion="0.1.0"\n')
            metadata["packages"].append({"name": "unrelated", "version": "0.1.0", "source": None,
                                         "manifest_path": str(extra)})
            events = []
            capture, run = self.callbacks(root, consumer, metadata, events)
            with self.assertRaisesRegex(ValueError, "unexpected local consumer dependency"):
                owner.check_generated_crate(generated, consumer, workspace=root, run=run, capture=capture)
            self.assertEqual(events, ["metadata"])

    def test_metadata_cannot_mutate_generated_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, generated, consumer, metadata = self.fixture(Path(tmp).resolve())
            events = []
            def resolve():
                manifest = generated / "contract/Cargo.toml"
                manifest.write_text(manifest.read_text() + '# changed\n')
            capture, run = self.callbacks(root, consumer, metadata, events, resolve=resolve)
            with self.assertRaisesRegex(ValueError, "generated assets or pinned consumer inputs changed"):
                owner.check_generated_crate(generated, consumer, workspace=root, run=run, capture=capture)
            self.assertEqual(events, ["metadata"])

    def test_failed_metadata_does_not_dispatch_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, generated, consumer, _ = self.fixture(Path(tmp).resolve())
            events = []
            def capture(command, **kwargs):
                events.append("metadata")
                raise subprocess.CalledProcessError(101, command, stderr="resolution refused")
            with self.assertRaises(subprocess.CalledProcessError):
                owner.check_generated_crate(generated, consumer, workspace=root,
                    run=lambda *a, **k: events.append("check"), capture=capture)
            self.assertEqual(events, ["metadata"])

    def test_check_generated_asset_mutation_refuses_at_final_barrier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, generated, consumer, metadata = self.fixture(Path(tmp).resolve())
            events = []
            capture, run = self.callbacks(root, consumer, metadata, events,
                check=lambda: (generated / "contract/lib.rs").write_text("changed"))
            with self.assertRaisesRegex(ValueError, "generated assets or pinned consumer inputs changed"):
                owner.check_generated_crate(generated, consumer, workspace=root, run=run, capture=capture)
            self.assertEqual(events, ["metadata", "check"])

    def test_locked_check_cannot_change_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, generated, consumer, metadata = self.fixture(Path(tmp).resolve())
            events = []
            def change_lock():
                lock = consumer / "Cargo.lock"
                lock.write_text(lock.read_text() + '# changed\n')
            capture, run = self.callbacks(root, consumer, metadata, events, check=change_lock)
            with self.assertRaisesRegex(ValueError, "locked consumer check changed"):
                owner.check_generated_crate(generated, consumer, workspace=root, run=run, capture=capture)
            self.assertEqual(events, ["metadata", "check"])


if __name__ == "__main__":
    unittest.main()
