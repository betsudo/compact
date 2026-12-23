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

"""Source-header/graph prerequisite for original List<Names> on released SDK1.

This module never invokes Cargo, a compiler, SDK code, a resolver or a material
reader. It does not construct a context/preimage or authorize a funded run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = "tools/compact-rust-backend/fixtures/upstream-672/list-enum-original/list_enum.compact"
FIXTURE_SHA256 = "f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
API_PACKAGE = "ledger9-original-list-sdk1-funded-api"
LEDGER_REV = "1791bde2615462be3674a6f0e66d2346355a777e"
ZK_REV = "96834aaca24b561053343bf50b4fc1743ddc26ef"
# Fixed source-header profiles only; neither profile grants execution authority.
RUNTIME_SOURCE_PROFILES = {
    "f11": (LEDGER_REV, ZK_REV),
    "pr831-cohort-v1": ("054aaad9a514bc2716fbf19649d4831395608738",
                       "33b39fa72b806bb398f499fcd9f761b526c9aae6"),
}
SDK1 = {
    "midnight-base-crypto": "1.1.1", "midnight-coin-structure": "3.0.1",
    "midnight-onchain-runtime": "4.0.1", "midnight-onchain-state": "4.0.1",
    "midnight-onchain-vm": "4.0.1", "midnight-serialize": "1.2.1",
    "midnight-storage": "3.0.0", "midnight-storage-core": "1.2.3",
    "midnight-transient-crypto": "3.0.1", "midnight-circuits": "7.3.0",
    "midnight-curves": "0.3.1", "midnight-proofs": "0.8.3",
    "midnight-zk-stdlib": "2.4.0", "midnight-zswap": "9.0.1",
    "midnight-ledger-v9": "1.0.1", "midnight-ledger-static": "10.0.0",
    # The old funded consumer resolved3.2.1. Do not inherit that epoch silently.
    "midnight-zkir": "3.2.0",
}
ZK_NAMES = {"midnight-circuits", "midnight-curves", "midnight-proofs", "midnight-zk-stdlib"}
RUNTIME_NAMES = set(SDK1) - {"midnight-ledger-static", "midnight-zkir"}
CURRENT = {**SDK1, "midnight-storage": "3.1.0", "midnight-transient-crypto": "3.1.0",
           "midnight-proofs": "0.8.2", "midnight-ledger-v9": "1.0.2"}


class TransportError(ValueError):
    """Fixed, nondata source/graph refusal."""


def require(ok: bool, code: str) -> None:
    if not ok:
        raise TransportError(code)


def original_source_binding(body: bytes) -> dict:
    require(len(body) == 1618 and hashlib.sha256(body).hexdigest() == FIXTURE_SHA256,
            "ORIGINAL_LIST_ENUM_SOURCE_CHANGED")
    return {"source": FIXTURE, "sha256": FIXTURE_SHA256, "bytes": len(body)}


def runtime_manifest(body: str, *, source_profile: str = "f11") -> tuple[str, list[dict]]:
    """Transport ONLY one explicit fixed source-header profile to SDK1.

    The f11 default remains historical. The pr831-cohort-v1 sibling requires
    the exact reviewed current Ledger/ZK revisions; it inherits no old evidence.

    Return source text and explicit header deltas. Preserve optional/features and
    every non-SDK line; never alter Rust implementation, guards or workspace lock.
    """
    require(type(source_profile) is str and source_profile in RUNTIME_SOURCE_PROFILES,
            "UNKNOWN_RUNTIME_SOURCE_PROFILE")
    ledger_revision, zk_revision = RUNTIME_SOURCE_PROFILES[source_profile]
    doc = tomllib.loads(body)
    require(doc["package"]["name"] == "midnight-compact-runtime"
            and doc["package"]["version"] == "0.2.0", "WRONG_RUNTIME_PACKAGE")
    declared = {k for k in doc["dependencies"] if k.startswith("midnight-")
                and k != "midnight-compact-runtime-macros"}
    require(declared == RUNTIME_NAMES, "RUNTIME_SDK_ROSTER_CHANGED")
    section = ""
    changes = []
    lines = []
    for line in body.splitlines(keepends=True):
        table = re.fullmatch(r"\[([^\]]+)\]\s*", line.strip())
        if table:
            section = table.group(1)
        match = re.match(r"^([a-z0-9-]+)\s*=\s*(\{.*\})\s*$", line.rstrip("\n"))
        if section not in {"dependencies", "dev-dependencies"} or not match or match[1] not in RUNTIME_NAMES:
            lines.append(line)
            continue
        name = match[1]
        old = tomllib.loads("item = " + match[2])["item"]
        revision = zk_revision if name in ZK_NAMES else ledger_revision
        repository = "midnight-zk" if name in ZK_NAMES else "midnight-ledger"
        require(old.get("version") == "=" + CURRENT[name]
                and old.get("git") == "https://github.com/betsudo/" + repository
                and old.get("rev") == revision, "UNEXPECTED_CURRENT_RUNTIME_SDK_HEADER")
        require(set(old) <= {"version", "git", "rev", "optional", "features", "default-features"},
                "UNREVIEWED_RUNTIME_DEPENDENCY_ATTRIBUTE")
        new = {k: v for k, v in old.items() if k not in {"git", "rev"}}
        new["version"] = "=" + SDK1[name]
        encoded = ", ".join(k + " = " + json.dumps(v) for k, v in new.items())
        lines.append(name + " = { " + encoded + " }\n")
        changes.append({"section": section, "name": name, "before": old, "after": new})
    require({x["name"] for x in changes if x["section"] == "dependencies"} == RUNTIME_NAMES,
            "INCOMPLETE_RUNTIME_HEADER_TRANSPORT")
    result = "".join(lines)
    after = tomllib.loads(result)
    for section in ["dependencies", "dev-dependencies"]:
        for name, value in doc.get(section, {}).items():
            if name not in RUNTIME_NAMES:
                require(after[section][name] == value, "NON_SDK_DEPENDENCY_CHANGED")
    return result, changes


def release_metadata(metadata: dict) -> dict:
    """Check actual future locked metadata; allow SDK's named legacy coexistence.

    This is version/role transport evidence, not proof execution or physical
    registry archive authentication. Root must separately bind lock/checksums.
    """
    packages = {p["id"]: p for p in metadata["packages"]}
    nodes = {n["id"]: n for n in metadata["resolve"]["nodes"]}
    root_id = metadata["resolve"]["root"]
    require(root_id in packages and packages[root_id]["name"] == API_PACKAGE,
            "WRONG_ISOLATED_API_ROOT")
    # Legacy SDK packages are legitimate graph members, including Dust routes.
    # Their verification features must be checked along every selected edge,
    # rather than only on the current-version roles listed below.
    reachable = set()
    pending = [root_id]
    while pending:
        selected = pending.pop()
        if selected in reachable:
            continue
        require(selected in nodes, "REACHABLE_SELECTED_NODE_MISSING")
        node = nodes[selected]
        require("mock-verify" not in node["features"], "REACHABLE_MOCK_VERIFY_REFUSED")
        reachable.add(selected)
        pending.extend(dependency["pkg"] for dependency in node["deps"])
    current = {}
    for name, version in SDK1.items():
        matches = [p for p in packages.values() if p["name"] == name and p["version"] == version]
        require(len(matches) == 1, "REQUIRED_RELEASED_SDK_PACKAGE_MISSING_OR_DUPLICATED")
        package = matches[0]
        require(package["source"] == "registry+https://github.com/rust-lang/crates.io-index",
                "RELEASED_SDK_ROLE_IS_NOT_REGISTRY")
        require(package["id"] in nodes and "mock-verify" not in nodes[package["id"]]["features"],
                "SDK_MOCK_OR_UNSELECTED_ROLE")
        current[name] = package["id"]
    def edge_id(owner: str, alias: str, target: str) -> None:
        row = next((d for d in nodes[owner]["deps"] if d["name"] == alias), None)
        require(row is not None and row["pkg"] == target, "WRONG_CURRENT_SDK_ALIAS_EDGE")
    runtime = [p for p in packages.values() if p["name"] == "midnight-compact-runtime"]
    require(len(runtime) == 1 and runtime[0]["source"] is None, "ISOLATED_RUNTIME_REQUIRED")
    runtime_id = runtime[0]["id"]
    edge_id(root_id, "midnight_compact_runtime", runtime_id)
    edge_id(root_id, "midnight_ledger", current["midnight-ledger-v9"])
    for name in RUNTIME_NAMES:
        edge_id(runtime_id, name.replace("-", "_"), current[name])
    for owner, alias, target in [
        ("midnight-ledger-v9", "transient_crypto", "midnight-transient-crypto"),
        ("midnight-ledger-v9", "storage", "midnight-storage"),
        ("midnight-ledger-v9", "onchain_runtime", "midnight-onchain-runtime"),
        ("midnight-ledger-v9", "zkir_v3", "midnight-zkir"),
        ("midnight-onchain-state", "transient_crypto", "midnight-transient-crypto"),
    ]:
        edge_id(current[owner], alias, current[target])
    features = set(nodes[current["midnight-ledger-v9"]]["features"])
    require({"proof-verifying", "proving", "test-utilities"} <= features,
            "REQUIRED_LEDGER_FEATURES_MISSING")
    return {"schema": "original-list-sdk1-source-transport/v1", "selected_sdk": SDK1,
            "selected_package_ids": current, "legacy_versions_may_coexist": True,
            "context_constructed": False, "proof_or_funding_admitted": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, help="Root's fresh locked SDK1 metadata JSON")
    parser.add_argument("--runtime-manifest-output", type=Path,
                        help="create a NEW transported source header; never overwrite")
    parser.add_argument("--runtime-source-profile", choices=tuple(RUNTIME_SOURCE_PROFILES),
                        default="f11", help="fixed source headers only; historical f11 is the default")
    args = parser.parse_args()
    source = original_source_binding((ROOT / FIXTURE).read_bytes())
    transported, changes = runtime_manifest((ROOT / "runtime-rs/Cargo.toml").read_text(),
                                            source_profile=args.runtime_source_profile)
    result = {"source": source, "runtime_source_profile": args.runtime_source_profile,
              "header_changes": changes,
              "fresh_frontend_raw_ir_model_required": True,
              "old_f148_k10_d30e_credit_transferred": False,
              "context_capture_implemented": False, "execution_authority": False}
    if args.metadata is not None:
        result["actual_metadata"] = release_metadata(json.loads(args.metadata.read_bytes()))
    if args.runtime_manifest_output is not None:
        with args.runtime_manifest_output.open("x") as output:
            output.write(transported)
        result["transported_runtime_manifest_sha256"] = hashlib.sha256(transported.encode()).hexdigest()
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (TransportError, KeyError, TypeError, json.JSONDecodeError, tomllib.TOMLDecodeError):
        raise SystemExit("ORIGINAL_LIST_SDK1_SOURCE_TRANSPORT_REFUSED")
