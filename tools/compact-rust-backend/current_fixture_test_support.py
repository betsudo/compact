# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Finite data-only fixtures for the three protected-family owner mocks."""
import hashlib
import json
from pathlib import Path


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))


def fixture_data(root, fixture, source, package, ir="full IR"):
    """Create distinct historical/current inputs; callers patch only finite pins."""
    put(root / fixture / "lib.rs", "historical fixture")
    put(root / fixture / "current_generated.rs", "fresh fixture")
    put(root / source, "source")
    put(root / fixture / "Cargo.toml", f'[package]\nname="{package}"\nversion="0.1.0"\n'
        '[lib]\npath="current_generated.rs"\n[features]\nledger-transaction=["midnight-compact-runtime/ledger-transaction"]\n'
        '[dependencies.midnight-compact-runtime]\npath="../../runtime-rs"\n')
    put(root / "runtime-rs/Cargo.toml", '[package]\nname="midnight-compact-runtime"\nversion="0.2.0"\n[features]\nexperimental-functional=[]\nledger-transaction=[]\n')
    put(root / "runtime-rs/src/lib.rs", "SDK source")
    put(root / "runtime-rs/compatibility.json", {"runtime_abi": 50})
    put(root / "Cargo.toml", '[profile.proof-checks]\ninherits="dev"\ndebug=0\ndebug-assertions=true\noverflow-checks=true\n')
    put(root / "Cargo.lock", "locked mock dependency identities")
    proof = root / "tools/compact-rust-proof-smoke/Cargo.toml"
    if not proof.exists():
        put(proof, '[dependencies.midnight-compact-runtime]\npath="../../runtime-rs"\nfeatures=["ledger-transaction"]\n')
    with proof.open("a") as stream:
        stream.write(f'[dependencies.{package}]\npath="../../{fixture}"\nfeatures=["ledger-transaction"]\n')
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    ir_bytes = (ir if isinstance(ir, str) else json.dumps(ir)).encode()
    return {"source": source, "package": package,
            "current_sha256": digest(root / fixture / "current_generated.rs"),
            "historical_sha256": digest(root / fixture / "lib.rs"),
            "IR_sha256": hashlib.sha256(ir_bytes).hexdigest(),
            "source_sha256": digest(root / source)}


def cargo_events(target, bindings):
    """Represent actual Cargo JSON shape with non-executable mock artifact files."""
    units = {}
    for binding in bindings:
        for source, manifest, name, version, features in (
                (binding["current_source"], binding["package_manifest"], binding["package"], binding["package_version"], binding["normal_features"]),
                (binding["SDK_source"], binding["SDK_manifest"], binding["SDK_package"], binding["SDK_version"], binding["SDK_normal_features"])):
            artifact = target / "proof-checks/deps" / ("lib" + name.replace("-", "_") + ".rlib")
            put(artifact, "mock normal artifact: " + name)
            units[source] = {"reason": "compiler-artifact", "package_id": f"path+{Path(manifest).parent.as_uri()}#{name}@{version}",
                "manifest_path": manifest, "target": {"src_path": source, "kind": ["lib"], "crate_types": ["lib"], "name": name.replace("-", "_")},
                "profile": {"opt_level": "0", "debuginfo": 0, "debug_assertions": True, "overflow_checks": True, "test": False},
                "features": list(features), "fresh": False, "filenames": [str(artifact)]}
    return [*units.values(), {"reason": "build-finished", "success": True}]


def put_cargo_events(path, target, bindings):
    put(path, "\n".join(json.dumps(row) for row in cargo_events(target, bindings)) + "\n")
