#!/usr/bin/env python3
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

"""Strict proof for the maintained renamed/reordered String–Point Map reducer."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

import did_proof_gate as did
import did_reducer_proof as reducer
import local_parity_gate as common
import resolve_ledger_test_static as ledger_static

ROOT = common.ROOT
SOURCE = Path("examples/rust_backend/did_digest_read_reducer/contract.compact")
FIXTURE = Path("tests-rust-backend/did-digest-read-reducer/lib.rs")
FIXTURE_ROOT = Path("tests-rust-backend/did-digest-read-reducer")
CURRENT_FIXTURE = FIXTURE_ROOT / "current_generated.rs"
PACKAGE = "compact-rust-did-digest-read-reducer-fixture"
NAME = "verify"
GEOMETRY = {NAME: (7, 112)}


def require(condition, message):
    if not condition:
        raise common.GateError(message)


def read_json(path):
    value = json.loads(path.read_text())
    require(isinstance(value, dict), f"expected a JSON object: {path}")
    return value


def hashes(paths):
    return {str(path): common.sha256(path) for path in sorted(set(paths)) if path.is_file()}


def source_inventory():
    paths = [ROOT / SOURCE, ROOT / "Cargo.toml", ROOT / "Cargo.lock",
             ROOT / "tools/compact-rust-proof-smoke/Cargo.toml", Path(__file__),
             Path(common.__file__), Path(ledger_static.__file__), Path(did.__file__),
             Path(reducer.__file__)]
    for folder in ("runtime-rs", "runtime-rs-macros", "testkit-rs", "tools/compact-rust-backend/src",
                   "tools/compact-rust-proof-smoke/src", FIXTURE_ROOT):
        paths.extend(path for path in (ROOT / folder).rglob("*")
                     if path.suffix in (".rs", ".json", ".toml", ".mjs"))
    paths.extend(Path(reducer.__file__).with_name(name) for name in
                 ("test_did_reducer_proof.py", "current_fixture_test_support.py"))
    paths.extend([Path(reducer.normal_units.__file__),
                  Path(reducer.normal_units.__file__).with_name("test_normal_unit_identity.py")])
    paths.append(Path(__file__).with_name("test_did_digest_reducer_gate.py"))
    return hashes(paths)


def validate_summary(value):
    require(value.get("format") == "compact-did-digest-reducer-proof/v2"
            and value.get("status") == "passed" and value.get("strictness") == "default",
            "reducer did not pass default strictness")
    for field in ("deployed_constructor_data", "applied", "read_only_contract_data",
                  "changed_binding_rejected"):
        require(value.get(field) is True, f"reducer summary missing {field}")
    require(value.get("constructor_execution_proved") is False,
            "reducer constructor proof boundary changed")
    reducer.validate_call(value)
    require(type(value.get("final_state_bytes")) is int and value["final_state_bytes"] > 0,
            "reducer final state is empty")


def run_gate(directory, compiler, scheme, target, environment=None, *, command=common.run,
             snapshot=common.stable_copy):
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    receipt = {"format": "compact-did-digest-reducer-gate/v1", "status": "failed", "commands": [],
               "scope": "maintained generic String–Point Map reducer; default-strict deployment/read, constructor execution unproved"}
    env = dict(os.environ if environment is None else environment)
    try:
        for key in ("MIDNIGHT_PP", "MIDNIGHT_LEDGER_TEST_STATIC_DIR"):
            path = Path(env.get(key, ""))
            require(bool(env.get(key)) and path.is_absolute() and path.is_dir(),
                    f"{key} must be an absolute existing directory")
        require("MIDNIGHT_PROOF_SERVER" not in env, "DID reducer gate requires local proving")
        zkir = shutil.which("zkir-v3", path=env.get("PATH"))
        require(zkir is not None, "reducer proof gate requires zkir-v3")
        static_dir = Path(env["MIDNIGHT_LEDGER_TEST_STATIC_DIR"])
        dust_paths = []
        for name, digest in ledger_static.FIXTURE_HASHES.items():
            path = static_dir / "dust" / name
            declaration = path.with_name(path.name + ".sha256")
            require(path.is_file() and common.sha256(path) == digest,
                    f"upstream Dust fixture mismatch: {name}")
            require(declaration.read_text().split()[0] == digest,
                    f"upstream Dust digest declaration mismatch: {name}")
            dust_paths += [path, declaration]
        receipt["dust_fixture_hashes"] = hashes(dust_paths)
        receipt["source_hashes"] = source_inventory()
        receipt["normal_unit_identity_module"] = {"path": str(Path(reducer.normal_units.__file__).resolve()),
            "sha256": common.sha256(Path(reducer.normal_units.__file__))}
        receipt["git_head"] = common.git_head()
        (directory / "bin").mkdir()
        components = receipt["components"] = {}
        for name, path in (("compactc", compiler), ("compactc-scheme", scheme), ("zkir", Path(zkir))):
            components[name] = snapshot(path, directory / "bin" / name)
        env.update({"COMPACTC_SCHEME": components["compactc-scheme"]["snapshot"],
                    "COMPACT_RUST_RUNTIME_DIR": str(ROOT), "CARGO_TARGET_DIR": str(target.resolve()),
                    "CARGO_INCREMENTAL": "0", "RUSTUP_TOOLCHAIN": "1.99.0",
                    "PYTHONDONTWRITEBYTECODE": "1"})
        zkir = components["zkir"]["snapshot"]
        receipt["key_generation"] = {"mode": "direct-native-v3", "actual_zkir": zkir,
                                     "scope": "Fresh native keys and proofs."}
        def execute(argv, label, stdout_path=None):
            command([str(arg) for arg in argv], label, directory, receipt, env=env,
                    stdout_path=stdout_path)
        receipt["current_fixture_binding"] = reducer.current_fixture_binding(
            ROOT, str(FIXTURE_ROOT), str(SOURCE), PACKAGE)
        output = directory / "reducer"
        execute([components["compactc"]["snapshot"], "--target", "rust", "--feature-zkir-v3", "--skip-zk",
                 "--rust-runtime-root", ROOT, ROOT / SOURCE, output], "compile-reducer")
        execute(["rustfmt", "--edition", "2024", output / "contract/lib.rs"], "format-reducer")
        require((output / "contract/lib.rs").read_bytes() == (ROOT / CURRENT_FIXTURE).read_bytes(),
                "fresh reducer fixture differs")
        receipt["current_fixture_generated_hashes"] = reducer.current_output_binding(
            ROOT, output, receipt["current_fixture_binding"])
        report = read_json(output / "contract/rust-capabilities.json")
        common.validate_report(report, ROOT / SOURCE)
        rows = common.proof_cross_tab(report, read_json(output / "compiler/contract-info.json"),
                                      ROOT / SOURCE)
        require(len(rows) == 1 and rows[0]["name"] == NAME and rows[0]["proof"]
                and rows[0]["recorded"] and rows[0]["observed_call"],
                "renamed reducer proof/recording capability changed")
        receipt["capabilities"] = report
        receipt["generated_hashes"] = reducer.generated_hashes(output)
        reducer.require_zkir_version(execute, zkir, directory / "zkir-version.txt")
        model = reducer.model(execute, receipt, zkir, output, GEOMETRY)
        execute(["cargo", "+1.99.0", "test", "--locked", "--offline", "-p",
                 "compact-rust-did-digest-read-reducer-fixture"], "test-reducer-behavior")
        cargo_json = directory / "proof-runner-cargo.jsonl"
        execute(["cargo", "+1.99.0", "build", "--profile", "proof-checks", "--locked", "--offline", "-p",
                 "compact-rust-proof-smoke", "--message-format=json"], "build-proof-runner", cargo_json)
        receipt["current_fixture_compiled_units"] = reducer.compiled_fixture_binding(
            cargo_json, [receipt["current_fixture_binding"]], target)
        receipt["current_fixture_artifact_hashes"] = {
            name: digest for unit in receipt["current_fixture_compiled_units"].values()
            for name, digest in unit["artifact_hashes"].items()}
        receipt["current_fixture_artifact_hashes"].update(hashes([cargo_json]))
        components["proof-runner"] = snapshot(target.resolve() / "proof-checks/compact-rust-proof-smoke",
                                               directory / "bin/compact-rust-proof-smoke")
        runner = components["proof-runner"]["snapshot"]
        k, rows = model[NAME]
        receipt["parameter_hashes"] = reducer.prepare_parameters(
            execute, receipt, runner, directory / "proof-material.json", Path(env["MIDNIGHT_PP"]), {k})
        reducer.keygen(execute, receipt, zkir, output, NAME, (k, rows), "keygen-reducer")
        receipt["keygen"] = {"operation": NAME, "k": k, "rows": rows}
        artifacts = [output / f"keys/verify.{ext}" for ext in ("prover", "verifier")]
        artifacts += [output / f"zkir/verify.{ext}" for ext in ("zkir", "bzkir")]
        receipt["artifact_hashes"] = hashes(reducer.checked_file(path) for path in artifacts)
        execute([runner, "--did-digest-reducer", output], "prove-reducer")
        summary = read_json(output / "reducer-proof-result.json")
        validate_summary(summary)
        receipt["summary"] = summary
        receipt["result_hashes"] = hashes([
            output / "reducer-proof-result.json",
            reducer.checked_file(output / "reducer-deployment.bin"),
            reducer.checked_file(output / "reducer-ledger-after-deploy.bin"),
            *reducer.proof_artifacts(output, "reducer-final", summary, summary["final_state_bytes"]),
        ])
        require(source_inventory() == receipt["source_hashes"] and common.git_head() == receipt["git_head"],
                "source inventory or HEAD changed during reducer gate")
        did.unchanged(receipt["current_fixture_binding"]["source_hashes"])
        for field in ("current_fixture_artifact_hashes", "current_fixture_generated_hashes",
                      "artifact_hashes", "result_hashes", "generated_hashes",
                      "parameter_hashes", "dust_fixture_hashes"):
            did.unchanged(receipt[field])
        require(all(Path(row["snapshot"]).is_file() and
                    common.sha256(Path(row["snapshot"])) == row["sha256"]
                    for row in components.values()), "frozen tool changed during reducer gate")
        receipt["status"] = "passed"
    except (common.GateError, OSError, ValueError, KeyError, IndexError) as error:
        receipt["error"] = str(error)
    finally:
        (directory / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--scheme", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--cargo-target-dir", type=Path, required=True)
    args = parser.parse_args()
    receipt = run_gate(args.run_dir, args.compiler, args.scheme, args.cargo_target_dir)
    print(f"DID digest reducer gate {receipt['status']}; receipt {args.run_dir / 'receipt.json'}")
    return 0 if receipt["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
