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

"""Pure source/metadata controls. No SDK, key, context or vector construction."""
import unittest
import hashlib
import tomllib

from list_original_sdk1_transport import (
    API_PACKAGE, ROOT, SDK1, RUNTIME_NAMES, TransportError,
    original_source_binding, release_metadata, runtime_manifest,
)


HISTORICAL_RUNTIME = ROOT / "tools/compact-rust-backend/tests/list-original-sdk1-transport/f11-runtime-Cargo.toml"
HISTORICAL_RUNTIME_SHA256 = "8379871eb16d6d20fb94ce0d04d5b3d4807b8c29153d07973a9ec17d2fc909e9"


def historical_runtime():
    body = HISTORICAL_RUNTIME.read_bytes()
    if hashlib.sha256(body).hexdigest() != HISTORICAL_RUNTIME_SHA256:
        raise AssertionError("exact f11 runtime Cargo fixture required")
    return body.decode()


def graph():
    packages = [{"id": "api", "name": API_PACKAGE, "version": "0.1.0", "source": None},
                {"id": "runtime", "name": "midnight-compact-runtime", "version": "0.2.0", "source": None}]
    packages += [{"id": name, "name": name, "version": version,
                  "source": "registry+https://github.com/rust-lang/crates.io-index"}
                 for name, version in SDK1.items()]
    nodes = {p["id"]: {"id": p["id"], "features": [], "deps": []} for p in packages}
    def link(owner, alias, target):
        nodes[owner]["deps"].append({"name": alias, "pkg": target})
    link("api", "midnight_compact_runtime", "runtime")
    link("api", "midnight_ledger", "midnight-ledger-v9")
    for name in RUNTIME_NAMES:
        link("runtime", name.replace("-", "_"), name)
    for owner, alias, target in [
        ("midnight-ledger-v9", "transient_crypto", "midnight-transient-crypto"),
        ("midnight-ledger-v9", "storage", "midnight-storage"),
        ("midnight-ledger-v9", "onchain_runtime", "midnight-onchain-runtime"),
        ("midnight-ledger-v9", "zkir_v3", "midnight-zkir"),
        ("midnight-onchain-state", "transient_crypto", "midnight-transient-crypto"),
    ]:
        link(owner, alias, target)
    nodes["midnight-ledger-v9"]["features"] = ["proof-verifying", "proving", "test-utilities"]
    return {"packages": packages, "resolve": {"root": "api", "nodes": list(nodes.values())}}


class SourceTransportTests(unittest.TestCase):
    def test_exact_original_fixture_and_changed_assertion_refuse(self):
        body = (ROOT / "tools/compact-rust-backend/fixtures/upstream-672/list-enum-original/list_enum.compact").read_bytes()
        original_source_binding(body)
        with self.assertRaises(TransportError):
            original_source_binding(body.replace(b"Size should be 2", b"Size should be 3", 1))

    def test_runtime_transport_retains_features_and_non_sdk_inputs(self):
        before = historical_runtime()
        after, changes = runtime_manifest(before)
        parsed = tomllib.loads(after)
        self.assertTrue(parsed["dependencies"]["midnight-ledger-v9"]["optional"])
        self.assertEqual(parsed["dependencies"]["midnight-proofs"]["version"], "=0.8.3")
        self.assertNotIn("git", parsed["dependencies"]["midnight-storage"])
        self.assertEqual(parsed["dependencies"]["midnight-storage"]["version"], "=3.0.0")
        self.assertEqual(parsed["features"], tomllib.loads(before)["features"])
        self.assertEqual({x["name"] for x in changes}, RUNTIME_NAMES)

    def test_unreviewed_current_header_or_new_sdk_owner_refuses(self):
        body = historical_runtime()
        for changed in [body.replace("=0.8.2", "=0.8.4"), body.replace("1791bde2615462be3674a6f0e66d2346355a777e", "0" * 40),
                        body.replace("[dependencies]\n", '[dependencies]\nmidnight-unreviewed = "1"\n') ]:
            self.assertNotEqual(changed, body)
            with self.assertRaises(TransportError):
                runtime_manifest(changed)

    def test_explicit_pr831_runtime_transport_retains_features_and_non_sdk_inputs(self):
        before = (ROOT / "runtime-rs/Cargo.toml").read_text()
        after, changes = runtime_manifest(before, source_profile="pr831-cohort-v1")
        parsed = tomllib.loads(after)
        self.assertTrue(parsed["dependencies"]["midnight-ledger-v9"]["optional"])
        self.assertEqual(parsed["dependencies"]["midnight-proofs"]["version"], "=0.8.3")
        self.assertNotIn("git", parsed["dependencies"]["midnight-storage"])
        self.assertEqual(parsed["dependencies"]["midnight-storage"]["version"], "=3.0.0")
        self.assertEqual(parsed["features"], tomllib.loads(before)["features"])
        self.assertEqual({x["name"] for x in changes}, RUNTIME_NAMES)
        for section in ("dependencies", "dev-dependencies"):
            for name, value in tomllib.loads(before)[section].items():
                if name not in RUNTIME_NAMES:
                    self.assertEqual(parsed[section][name], value)

    def test_explicit_pr831_refuses_changed_revisions_versions_repositories_or_roster(self):
        body = (ROOT / "runtime-rs/Cargo.toml").read_text()
        for changed in [
            body.replace("=0.8.2", "=0.8.4"),
            body.replace("054aaad9a514bc2716fbf19649d4831395608738", "0" * 40, 1),
            body.replace("33b39fa72b806bb398f499fcd9f761b526c9aae6", "0" * 40, 1),
            body.replace("054aaad9a514bc2716fbf19649d4831395608738",
                         "1791bde2615462be3674a6f0e66d2346355a777e", 1),
            body.replace("33b39fa72b806bb398f499fcd9f761b526c9aae6",
                         "96834aaca24b561053343bf50b4fc1743ddc26ef", 1),
            body.replace("https://github.com/betsudo/midnight-ledger",
                         "https://github.com/unreviewed/midnight-ledger", 1),
            body.replace("[dependencies]\n", '[dependencies]\nmidnight-unreviewed = "1"\n'),
        ]:
            self.assertNotEqual(changed, body)
            with self.assertRaisesRegex(TransportError,
                                        "UNEXPECTED_CURRENT_RUNTIME_SDK_HEADER|RUNTIME_SDK_ROSTER_CHANGED"):
                runtime_manifest(changed, source_profile="pr831-cohort-v1")

    def test_fixed_profiles_refuse_cross_epoch_and_unknown_selection(self):
        current = (ROOT / "runtime-rs/Cargo.toml").read_text()
        historical = historical_runtime()
        with self.assertRaisesRegex(TransportError, "UNEXPECTED_CURRENT_RUNTIME_SDK_HEADER"):
            runtime_manifest(current)
        with self.assertRaisesRegex(TransportError, "UNEXPECTED_CURRENT_RUNTIME_SDK_HEADER"):
            runtime_manifest(historical, source_profile="pr831-cohort-v1")
        for profile in ("", "current", "pr831-cohort-v2", None, []):
            with self.assertRaisesRegex(TransportError, "UNKNOWN_RUNTIME_SOURCE_PROFILE"):
                runtime_manifest(current, source_profile=profile)

    def test_legacy_presence_is_not_a_global_single_version_refusal(self):
        data = graph()
        data["packages"].append({"id": "legacy", "name": "midnight-transient-crypto", "version": "2.2.0", "source": "registry+https://github.com/rust-lang/crates.io-index"})
        data["resolve"]["nodes"].append({"id": "legacy", "deps": [], "features": []})
        state = next(n for n in data["resolve"]["nodes"] if n["id"] == "midnight-onchain-state")
        state["deps"].append({"name": "transient_crypto_old", "pkg": "legacy"})
        self.assertFalse(release_metadata(data)["proof_or_funding_admitted"])

    def test_reachable_legacy_mock_verification_refuses(self):
        data = graph()
        data["packages"].append({"id": "legacy", "name": "midnight-transient-crypto",
                                 "version": "2.2.0", "source": "registry+https://github.com/rust-lang/crates.io-index"})
        data["resolve"]["nodes"].append({"id": "legacy", "deps": [], "features": ["mock-verify"]})
        state = next(n for n in data["resolve"]["nodes"] if n["id"] == "midnight-onchain-state")
        state["deps"].append({"name": "transient_crypto_old", "pkg": "legacy"})
        with self.assertRaisesRegex(TransportError, "REACHABLE_MOCK_VERIFY_REFUSED"):
            release_metadata(data)

    def test_wrong_current_alias_even_with_right_package_present_refuses(self):
        data = graph()
        node = next(n for n in data["resolve"]["nodes"] if n["id"] == "midnight-ledger-v9")
        node["deps"][0]["pkg"] = "midnight-proofs"
        with self.assertRaises(TransportError):
            release_metadata(data)

    def test_git_role_mock_feature_or_wrong_zkir_epoch_refuses(self):
        for kind in ["git", "mock", "zkir"]:
            data = graph()
            if kind == "git":
                next(p for p in data["packages"] if p["name"] == "midnight-proofs")["source"] = "git+unreviewed"
            elif kind == "mock":
                next(n for n in data["resolve"]["nodes"] if n["id"] == "midnight-ledger-v9")["features"].append("mock-verify")
            else:
                next(p for p in data["packages"] if p["name"] == "midnight-zkir")["version"] = "3.2.1"
            with self.assertRaises(TransportError):
                release_metadata(data)


if __name__ == "__main__":
    unittest.main()
