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

"""Fresh direct #674 proofs, independent verification and default-strict application.

The complete required native/CI suites remain separate. Constructor execution
is not proved. No proof, verification verdict or transaction is reused.
"""
import argparse
import copy
import json
import os
from pathlib import Path
from current_extended_sources_literal_vector_proof_runtime120 import source as extended_source, inputs as extended_inputs
from current_extended_sources_literal_vector_proof_runtime120 import goldens as extended_goldens, current_environment as extended_environment
from current_extended_sources_literal_vector_proof_runtime120 import readable_sdk_profile as extended_readable_profile
import re
import shutil
import subprocess
import tomllib

import local_parity_gate as common
import resolve_ledger_test_static as ledger_static
from check_constant_vector_projection import SOURCE, digest
from check_functional_effects import generated_manifest_snapshot, scheme_compiler
from did_proof_gate import dust_fixture_inventory, hashes, unchanged

ROOT = common.ROOT
FIXTURE = ROOT / "tests-rust-backend/constant-vector-projection-source"
PROOF_RESULT_FORMAT = "compact-vector-projection-proof/v2"


def require(value, message):
    if not value:
        raise common.GateError(message)


def validate_proof_summary(summary, source_label):
    require(isinstance(summary, dict), "invalid vector proof summary object")
    require(summary.get("format") == PROOF_RESULT_FORMAT and summary.get("status") == "passed"
            and summary.get("source") == source_label
            and summary.get("constructor_execution_proved") is False, "invalid vector proof summary")
    rows = summary.get("calls")
    require(isinstance(rows, list) and len(rows) == 2 and all(isinstance(row, dict) for row in rows),
            "missing proof branch")
    require([row.get("select_first") for row in rows] == [False, True]
            and all(type(row.get("select_first")) is bool for row in rows), "wrong selected proof branches")
    for row in rows:
        require(row.get("expected") == (17 if row["select_first"] else 41)
                and type(row.get("expected")) is int, "wrong source-selected proof result")
        require(type(row.get("proof_bytes")) is int and row["proof_bytes"] > 0
                and type(row.get("transaction_proof_bytes")) is int and row["transaction_proof_bytes"] > 0
                and row.get("transaction_proof_version") == 3
                and type(row.get("positive_fee_dust_spends")) is int and row["positive_fee_dust_spends"] == 1
                and all(row.get(key) is True for key in ["transaction_proof_distinct", "changed_binding_rejected", "changed_result_rejected",
                    "changed_input_same_geometry", "changed_input_rejected", "changed_proof_bytes_rejected",
                    "replay_unchanged"])
                and row.get("strict_application") == "default"
                and row.get("replay_refusal") == "IntentAlreadyExists", "incomplete proof/application controls")


def changed_projection_ir(original):
    """Change the proved witnessed selection; retain whole-source IR binding."""
    changed = copy.deepcopy(original)
    circuit = next((row for row in changed.get("stateful_circuits", [])
                    if row.get("name") == "witnessed"), None)
    require(isinstance(circuit, dict), "missing proved witnessed circuit")
    require(circuit.get("parameters") == [{"name": "select_first", "ty": {"kind": "boolean"}}]
            and circuit.get("result") == {"kind": "field"}
            and circuit.get("return_value") == {"kind": "cell_read", "field": "stored", "index": 0},
            "index mutation requires the genuine witnessed result")
    bindings, writes = [], []

    def walk(action):
        require(isinstance(action, dict), "malformed witnessed action")
        if action.get("kind") == "sequence":
            for child in action.get("actions", []):
                walk(child)
        elif action.get("kind") == "let":
            bindings.extend(action.get("bindings", []))
            walk(action.get("action"))
        elif action.get("kind") == "cell_write":
            writes.append(action)
        else:
            require(False, "unexpected witnessed action geometry")

    for action in circuit.get("actions", []):
        walk(action)
    items = [row for row in bindings if row.get("name") == "items"]
    selected = [row for row in bindings if row.get("name") == "selected"]
    require(len(items) == len(selected) == 1 and items[0].get("ty") == {
        "kind": "vector", "length": 2, "element": {"kind": "field"}}
        and items[0].get("value") == {"kind": "witness_call", "name": "values", "arguments": []}
        and selected[0].get("ty") == {"kind": "field"}
        and writes == [{"kind": "cell_write", "field": "stored", "index": 0,
                        "value": {"kind": "parameter", "name": "selected"}}],
        "index mutation requires the genuine witnessed input and stored selection")
    choice = selected[0].get("value", {})
    require(choice.get("kind") == "if" and choice.get("condition") == {
        "kind": "parameter", "name": "select_first"}, "missing witnessed selection")
    branches = []
    for name, index in [("then", 0), ("otherwise", 1)]:
        node = choice.get(name, {})
        while node.get("kind") == "coerce":
            require(node.get("ty") == {"kind": "field"}, "unexpected projection coercion")
            node = node.get("value", {})
        require(node.get("kind") == "tuple_index" and type(node.get("index")) is int
                and node["index"] == index
                and node.get("value") == {"kind": "parameter", "name": "items"},
                "index mutation requires the genuine witnessed projection")
        branches.append(node)
    branches[0]["index"] = 1
    return changed


def run(args):
    readable_sdk = bool(getattr(args, "readable_sdk", False))
    readable_profile = extended_readable_profile(readable_sdk, getattr(args, "readable_sdk_profile", None))
    constant_indices = getattr(args, "constant_valued_indices", False)
    original_source = ROOT / "examples/rust_backend/constant_valued_vector_indices.compact" if constant_indices else SOURCE
    source = extended_source(original_source)
    golden_root, golden_programs = extended_goldens(source, readable_sdk=readable_sdk, readable_profile=readable_profile)
    fixture = ROOT / "tests-rust-backend/constant-valued-vector-indices-source" if constant_indices else FIXTURE
    selector = "--constant-valued-vector-indices" if constant_indices else "--constant-vector-projection"
    source_label = "constant-valued-vector-indices" if constant_indices else "literal-vector-projection"
    output = args.output.absolute()
    require(not output.exists() and not output.is_symlink(), "proof destination must be absent")
    output.mkdir(parents=True)
    receipt = {"format": "compact-vector-projection-proof-gate/v2", "status": "incomplete", "commands": [],
               "source": str(source.relative_to(ROOT)), "source_label": source_label, "selector": selector,
               "scope": "two source-bound functional-derived call proofs and default-strict funded local transactions",
               "constructor_execution_proved": False, "full_integration_acceptance": "OPEN"}
    env = dict(os.environ, RUSTUP_TOOLCHAIN="1.99.0", CARGO_INCREMENTAL="0", PYTHONDONTWRITEBYTECODE="1")
    extended_environment(env, readable_sdk=readable_sdk, readable_profile=readable_profile)
    try:
        require("MIDNIGHT_PROOF_SERVER" not in env, "Ledger 9 Vector proof requires local proving")
        receipt["source_head"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        receipt["source_dirty"] = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
        target = args.target_dir.absolute()
        env["CARGO_TARGET_DIR"] = str(target)
        require(bool(env.get("MIDNIGHT_PP")) and Path(env["MIDNIGHT_PP"]).is_absolute(), "MIDNIGHT_PP required")
        paths = [source, ROOT / "Cargo.toml", ROOT / "Cargo.lock", Path(__file__),
                 ROOT / "tools/compact-rust-backend/check_constant_vector_projection.py",
                 ROOT / "tools/compact-rust-backend/check_functional_effects.py",
                 Path(common.__file__), Path(ledger_static.__file__),
                 ROOT / "tools/compact-rust-backend/did_proof_gate.py",
                 ROOT / "tools/compact-rust-backend/Cargo.toml"]
        paths.extend(extended_inputs(readable_sdk=readable_sdk, readable_profile=readable_profile))
        for directory in ["runtime-rs", "runtime-rs-macros", "tools/compact-rust-backend/src",
                          "tools/compact-rust-proof-smoke", "tests-rust-backend"]:
            paths += [p for p in (ROOT / directory).rglob("*") if p.suffix in {".rs", ".toml", ".json"}]
        receipt["source_hashes"] = hashes(paths)
        compiler = args.compiler.resolve(strict=True)
        scheme = scheme_compiler(compiler, env)
        selected_zkir = args.zkir or shutil.which("zkir-v3", path=env.get("PATH"))
        require(selected_zkir is not None, "official direct zkir-v3 must be selected")
        (output / "bin").mkdir()
        components = receipt["components"] = {}
        for name, path in [("compactc", compiler), ("compactc-scheme", scheme), ("zkir", Path(selected_zkir).resolve(strict=True))]:
            components[name] = common.stable_copy(path, output / "bin" / name)
        env["COMPACTC_SCHEME"] = components["compactc-scheme"]["snapshot"]

        def execute(argv, label, stdout=None):
            common.run(list(map(str, argv)), label, output, receipt, env=env, stdout_path=stdout)

        execute(["cargo", "metadata", "--locked", "--offline", "--format-version", "1"],
                "cargo-metadata", output / "cargo-metadata.json")
        ledger = ledger_static.resolve(json.loads((output / "cargo-metadata.json").read_text()),
                                       tomllib.loads((ROOT / "Cargo.lock").read_text()))
        static = Path(ledger["static_directory"])
        env["MIDNIGHT_LEDGER_TEST_STATIC_DIR"] = str(static)
        receipt["ledger_static"] = ledger
        receipt["dust_fixture_hashes"] = dust_fixture_inventory(static)
        execute(["cargo", "build", "--profile", "proof-checks", "--locked", "--offline", "-p", "compact-rust-proof-smoke", "--features", "extended-readable-api" if readable_sdk else "extended-current-api"], "build-runner")
        components["runner"] = common.stable_copy(target / "proof-checks/compact-rust-proof-smoke", output / "bin/proof-runner")
        runner = components["runner"]["snapshot"]
        generated = output / "generated"
        execute([components["compactc"]["snapshot"], "--target", "rust", "--rust-functional-ledger9",
                 "--rust-runtime-root", ROOT, "--skip-zk", source.relative_to(ROOT), generated], "generate")
        receipt["generated"] = generated_manifest_snapshot(generated)
        formatted = output / "formatted-lib.rs"
        shutil.copyfile(generated / "contract/lib.rs", formatted)
        execute(["rustfmt", "--edition", "2024", formatted], "format-generated")
        # Formatting is the only transformation; full IR and program bytes are exact.
        require((generated / "contract/lib.rs").read_bytes() == (golden_root / "lib.raw.rs").read_bytes(), "linked Rust fixture differs")
        require((generated / "contract/compact-rust-ir.json").read_bytes() == (golden_root / "source-ir.json").read_bytes(), "complete linked IR differs")
        fresh = {p.name: p.read_bytes() for p in (generated / "contract/checked-programs").glob("*.json")}
        retained = {p.name: p.read_bytes() for p in golden_programs.glob("*.json")}
        require(len(fresh) == 5 and fresh == retained, "complete linked functional programs differ")
        receipt["formatted_rust_sha256"] = digest(formatted)
        receipt["generated_hashes"] = hashes([generated / path for path in receipt["generated"]["assets"]] +
                                             [generated / "compiler/contract-manifest.json", formatted])
        negative = output / "changed-ir"
        (negative / "contract").mkdir(parents=True)
        changed = json.loads((generated / "contract/compact-rust-ir.json").read_text())
        changed["contractName"] = "changed-vector-proof-source"
        (negative / "contract/compact-rust-ir.json").write_text(json.dumps(changed))
        refused = subprocess.run([runner, selector, str(negative)], cwd=ROOT,
                                 env=env, capture_output=True, text=True, timeout=30)
        (output / "changed-ir.stdout").write_text(refused.stdout)
        (output / "changed-ir.stderr").write_text(refused.stderr)
        require(refused.returncode != 0 and "Proof artifact IR differs from the generated source fixture" in refused.stderr,
                "changed full IR did not refuse before absent keys/state")
        require(not (negative / "keys").exists() and not list(negative.glob("vector-*")),
                "changed IR refusal created proof/state outputs")
        receipt["changed_ir_refusal"] = {"exit_code": refused.returncode, "before_keys_or_state": True}
        negative = output / "changed-index"
        (negative / "contract").mkdir(parents=True)
        changed = changed_projection_ir(json.loads((generated / "contract/compact-rust-ir.json").read_text()))
        (negative / "contract/compact-rust-ir.json").write_text(json.dumps(changed))
        refused = subprocess.run([runner, selector, str(negative)], cwd=ROOT,
                                 env=env, capture_output=True, text=True, timeout=30)
        (output / "changed-index.stdout").write_text(refused.stdout)
        (output / "changed-index.stderr").write_text(refused.stderr)
        require(refused.returncode != 0 and "Proof artifact IR differs from the generated source fixture" in refused.stderr,
                "changed in-range index did not refuse before absent keys/state")
        require(not (negative / "keys").exists() and not list(negative.glob("vector-*")),
                "changed index refusal created proof/state outputs")
        receipt["changed_index_refusal"] = {"exit_code": refused.returncode, "before_keys_or_state": True,
                                            "same_type_in_range": True}
        negative = output / "changed-program"
        shutil.copytree(generated / "contract/checked-programs", negative / "contract/checked-programs")
        shutil.copyfile(generated / "contract/compact-rust-ir.json", negative / "contract/compact-rust-ir.json")
        program = negative / "contract/checked-programs/program-0.json"
        program.write_bytes(program.read_bytes() + b" ")
        refused = subprocess.run([runner, selector, str(negative)], cwd=ROOT,
                                 env=env, capture_output=True, text=True, timeout=30)
        (output / "changed-program.stdout").write_text(refused.stdout)
        (output / "changed-program.stderr").write_text(refused.stderr)
        require(refused.returncode != 0 and "checked program differs from the linked fixture" in refused.stderr
                and not (negative / "keys").exists() and not list(negative.glob("vector-*")),
                "changed Vector checked program did not refuse before keys/state")
        receipt["changed_program_refusal"] = {"exit_code": refused.returncode, "before_keys_or_state": True}
        zkir = components["zkir"]["snapshot"]
        version = output / "zkir-version.stdout"
        execute([zkir, "--version"], "zkir-version", version)
        require(version.read_text().strip() == "midnight-zkir 3.2.0", "expected published ZKIR v3 3.2.0")
        source_ir = generated / "zkir/witnessed.zkir"
        execute([zkir, "mock-compile", source_ir], "model-witnessed")
        model = re.search(r"\(k=(\d+), rows=(\d+)\)", Path(receipt["commands"][-1]["log"]).read_text())
        require(model is not None, "Vector model omitted circuit geometry")
        k, rows = map(int, model.groups())
        require(k == 7 and rows == 71, "Vector v3 model differs from the k7/71-row recipe")
        material = output / "proof-material.json"
        execute([runner, "--prepare-proof-material", "--verify-only", "--parameter-k", k],
                "verify-proof-material", material)
        selected = json.loads(material.read_text())
        require(selected["mode"] == "verify-only"
                and selected["verification"] == "all files checked against locked upstream SHA256 tables"
                and any(row["k"] == k for row in selected["parameters"]), "Vector proof material was not verified")
        require(Path(selected["cache_directory"]).resolve() == Path(env["MIDNIGHT_PP"]).resolve(),
                "unexpected parameter directory")
        (generated / "keys").mkdir()
        execute([zkir, "compile", source_ir,
                 generated / "keys/witnessed.prover", generated / "keys/witnessed.verifier"], "keygen")
        keygen = re.search(r"\(k=(\d+), rows=(\d+)\)", Path(receipt["commands"][-1]["log"]).read_text())
        require(keygen is not None and keygen.groups() == model.groups(), "Vector keygen model differs from preflight")
        receipt["keygen"] = {"mode": "fresh direct native v3", "circuit": "witnessed", "k": k, "rows": rows}
        material_paths = [Path(selected["cache_directory"]) / row["name"] for row in selected["assets"] + selected["parameters"]]
        artifacts = [generated / f"keys/witnessed.{ext}" for ext in ("prover", "verifier")]
        artifacts += [generated / f"zkir/witnessed.{ext}" for ext in ("zkir", "bzkir")]
        require(all(p.is_file() and p.stat().st_size for p in material_paths + artifacts), "proof material missing")
        receipt["material_hashes"] = hashes(material_paths + artifacts)
        execute([runner, selector, generated], "prove-verify-apply")
        summary = json.loads((generated / "vector-proof-result.json").read_text())
        validate_proof_summary(summary, source_label)
        receipt["proof_result"] = summary
        result_paths = [generated / "vector-proof-result.json"]
        for index, row in enumerate(summary["calls"]):
            base = generated / f"vector-{index}"
            paths = [Path(f"{base}{suffix}") for suffix in (
                ".proof", ".preimage", ".inputs", "-transaction.proof", "-transaction.bin",
                "-state.bin", "-ledger-after.bin", "-ledger-replay.bin")]
            require(all(path.is_file() and path.stat().st_size for path in paths), "Vector result artifact missing")
            proof, _, _, transaction_proof, _, _, after, replay = paths
            require(proof.stat().st_size == row["proof_bytes"]
                    and transaction_proof.stat().st_size == row["transaction_proof_bytes"]
                    and digest(proof) != digest(transaction_proof) and digest(after) == digest(replay),
                    "Vector retained proof or replay bytes differ from the report")
            result_paths.extend(paths)
        receipt["result_hashes"] = hashes(result_paths)
        verification = output / "verify-standalone.stdout"
        execute([runner, "--vector-projection-verify", generated], "verify-standalone", verification)
        require(verification.read_text().splitlines() == [
            f"Vector {index}: separate v3 verification passed; corrupt proof refused" for index in range(2)
        ], "Vector standalone verification coverage differs")
        unchanged(receipt["result_hashes"])
        unchanged(receipt["source_hashes"])
        unchanged(receipt["dust_fixture_hashes"])
        unchanged(receipt["material_hashes"])
        unchanged(receipt["generated_hashes"])
        for component in components.values():
            unchanged({component["source"]: component["sha256"], component["snapshot"]: component["sha256"]})
        receipt["status"] = "passed"
    except Exception as error:
        receipt["error"] = str(error)
        raise
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "receipt": str(output / "receipt.json")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readable-sdk", action="store_true", help="Select the fixed authenticated readable16 SDK epoch")
    parser.add_argument("--readable-sdk-profile", choices=("runtime120-readable16-literal-vector-proof-v1",), help="Explicit current runtime cohort; requires --readable-sdk")
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--zkir", type=Path)
    parser.add_argument("--target-dir", type=Path, default=Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target")))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--constant-valued-indices", action="store_true",
                        help="Qualify the distinct complete alias/arithmetic source; default retains literal #674")
    run(parser.parse_args())
