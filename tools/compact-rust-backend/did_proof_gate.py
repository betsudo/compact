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

"""Run original DID proof lifecycles with one frozen artifact inventory."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tomllib

import local_parity_gate as common
import normal_unit_identity as normal_units
import resolve_ledger_test_static as ledger_static

ROOT = common.ROOT
SOURCE_ROOT = Path("examples/rust_backend/did_adoption")
SOURCE = SOURCE_ROOT / "packages/contract/src/did.compact"
FIXTURE = Path("tests-rust-backend/did-adoption/current_generated.rs")
HISTORICAL_FIXTURE = Path("tests-rust-backend/did-adoption/lib.rs")
CURRENT_GENERATED_SHA256 = "ebec6360fe3c08b1d4e53d369830ae45cb7841c011841a45dbcd84bd627bc387"
HISTORICAL_GENERATED_SHA256 = "4a2f3e9a0f022dcc10fe66822ec6acef45282a1dc1b65f66df829b2d5a45bc5a"
NORMAL_FIXTURE_FEATURES = ["ledger-transaction"]
NORMAL_SDK_FEATURES = ["experimental-functional", "ledger-transaction"]
CURRENT_IR_SHA256 = "ad65ff16c41f6dcb129a5f2a9bf42cab746d64657217912c8b4b954176caa4eb"
KEYS = ("rotateControllerKey", "recoverControllerKey", "deactivate", "setAlsoKnownAs",
        "setService", "removeService", "setSchnorrJubjubVerificationMethod",
        "removeSchnorrJubjubVerificationMethod", "setVerificationMethod",
        "removeVerificationMethod", "verifySchnorrJubjubDigestSignature")
SCENARIOS = {
    "points": {"selector": "--did-point-lifecycle", "installed_operations": list(KEYS[:3]),
               "cases": ["rotate", "recover", "deactivate"], "operations": list(KEYS[:3])},
    "aliases": {"selector": "--did-alias-lifecycle", "installed_operations": list(KEYS[:4]),
                "cases": ["insert-unicode", "remove-unicode"],
                "operations": ["setAlsoKnownAs", "setAlsoKnownAs"]},
    "services": {"selector": "--did-service-lifecycle", "installed_operations": list(KEYS[:6]),
                 "cases": ["insert-unicode", "update-empty-fields", "remove-unicode"],
                 "operations": ["setService", "setService", "removeService"]},
    "schnorr-methods": {"selector": "--did-schnorr-method-lifecycle",
                        "installed_operations": list(KEYS[:8]),
                        "cases": ["insert-unicode", "update-point", "remove-unicode"],
                        "operations": ["setSchnorrJubjubVerificationMethod",
                                       "setSchnorrJubjubVerificationMethod",
                                       "removeSchnorrJubjubVerificationMethod"]},
    "jwk-methods": {"selector": "--did-jwk-method-lifecycle",
                    "installed_operations": list(KEYS[:-1]),
                    "cases": ["insert-unicode", "update-jwk", "remove-unicode"],
                    "operations": ["setVerificationMethod", "setVerificationMethod",
                                   "removeVerificationMethod"]},
    "digest": {"selector": "--did-digest-verification",
               "installed_operations": ["setSchnorrJubjubVerificationMethod",
                                        "verifySchnorrJubjubDigestSignature"],
               "cases": ["insert", "read-valid"],
               "operations": ["setSchnorrJubjubVerificationMethod",
                              "verifySchnorrJubjubDigestSignature"]},
}
EXPORTS = set(KEYS) | {"setVerificationMethodRelation"}
LARGE_CIRCUITS = {"setService", "setSchnorrJubjubVerificationMethod",
                  "setVerificationMethod", "setVerificationMethodRelation"}
EXPECTED_K = {name: 12 if name in LARGE_CIRCUITS else 11 for name in EXPORTS}
ZKIR_VERSION = "midnight-zkir 3.2.0"


def require(condition, message):
    if not condition:
        raise common.GateError(message)


def read_json(path):
    value = json.loads(path.read_text())
    require(isinstance(value, dict), f"expected a JSON object: {path}")
    return value


def hashes(paths):
    return {str(p): common.sha256(p) for p in sorted(set(paths)) if p.is_file()}


def unchanged(inventory):
    for name, digest in inventory.items():
        require(Path(name).is_file() and common.sha256(Path(name)) == digest,
                f"frozen input changed: {name}")


def prerequisites(env, *, zkir_name="zkir"):
    result = {}
    for name in ("MIDNIGHT_PP", "MIDNIGHT_LEDGER_TEST_STATIC_DIR"):
        path = Path(env.get(name, ""))
        require(bool(env.get(name)) and path.is_absolute() and path.is_dir()
                and os.access(path, os.R_OK), f"{name} must name an absolute readable directory")
        result[name] = str(path.resolve())
    zkir = shutil.which(zkir_name, path=env.get('PATH'))
    require(zkir is not None, f"proof gate requires {zkir_name} on PATH")
    result["zkir"] = str(Path(zkir).resolve())
    return result


def dust_fixture_inventory(directory):
    paths = []
    for name, digest in ledger_static.FIXTURE_HASHES.items():
        data = directory / "dust" / name
        declaration = data.with_name(data.name + ".sha256")
        require(data.is_file() and common.sha256(data) == digest,
                f"upstream Dust fixture mismatch: {name}")
        words = declaration.read_text().split()
        require(bool(words) and words[0] == digest,
                f"upstream Dust digest declaration mismatch: {name}")
        paths.extend([data, declaration])
    prover_declaration = directory / "dust/spend.prover.sha256"
    words = prover_declaration.read_text().split()
    require(bool(words) and words[0] == ledger_static.PROVER_HASH,
            "upstream Dust prover digest declaration mismatch")
    return hashes(paths + [prover_declaration])


def source_inventory():
    manifest = ROOT / SOURCE_ROOT / "source-manifest.json"
    data = read_json(manifest)
    require(data.get("format") == "compact-did-adoption-sources/v1", "unknown DID source manifest")
    paths = [manifest]
    for row in data["files"]:
        path = (manifest.parent / row["path"]).resolve()
        require(path.is_relative_to(manifest.parent.resolve()), "DID source path escapes its closure")
        require(path.is_file() and common.sha256(path) == row["sha256"],
                f"DID source manifest mismatch: {row['path']}")
        paths.append(path)
    require((ROOT / SOURCE).resolve() in paths, "DID entrypoint omitted from source closure")
    for folder in ("runtime-rs", "runtime-rs-macros", "tools/compact-rust-backend/src",
                   "tools/compact-rust-proof-smoke", "tests-rust-backend/did-adoption"):
        paths.extend(p for p in (ROOT / folder).rglob("*") if p.suffix in (".rs", ".json", ".toml"))
    paths.extend([ROOT / "Cargo.toml", ROOT / "Cargo.lock", ROOT / "tools/compact-rust-backend/Cargo.toml", Path(common.__file__), Path(ledger_static.__file__), Path(__file__), Path(normal_units.__file__),
                  Path(normal_units.__file__).with_name("test_normal_unit_identity.py"),
                  Path(__file__).with_name("test_did_proof_gate.py")])
    return hashes(paths)


def current_family_binding():
    current = (ROOT / FIXTURE).resolve()
    historical = (ROOT / HISTORICAL_FIXTURE).resolve()
    require(current != historical and current.is_file() and historical.is_file(),
            "current and historical DID fixture roles must be distinct files")
    require(common.sha256(current) == CURRENT_GENERATED_SHA256,
            "current DID whole generated source differs from the reviewed family")
    require(common.sha256(historical) == HISTORICAL_GENERATED_SHA256,
            "historical DID generated preimage changed")
    manifest = current.parent / "Cargo.toml"
    package = tomllib.loads(manifest.read_text())
    require(package["package"]["name"] == "compact-rust-did-adoption-fixture"
            and (manifest.parent / package["lib"]["path"]).resolve() == current,
            "DID Cargo library must select the exact current fixture")
    proof_manifest = ROOT / "tools/compact-rust-proof-smoke/Cargo.toml"
    proof = tomllib.loads(proof_manifest.read_text())
    dependency = proof["dependencies"]["compact-rust-did-adoption-fixture"]
    require((proof_manifest.parent / dependency["path"]).resolve() == manifest.parent
            and "ledger-transaction" in dependency.get("features", []),
            "proof runner must consume the current DID package with ledger-transaction")
    runtime = (ROOT / "runtime-rs").resolve()
    for owner, specification in ((manifest, package), (proof_manifest, proof)):
        require((owner.parent / specification["dependencies"]["midnight-compact-runtime"]["path"]).resolve()
                == runtime, "DID and proof runner must consume the same source SDK")
    sdk_manifest = runtime / "Cargo.toml"
    sdk_package = tomllib.loads(sdk_manifest.read_text())["package"]
    require(sdk_package["name"] == "midnight-compact-runtime", "unexpected source SDK package")
    sdk_source = runtime / "src/lib.rs"
    bound_paths = [current, historical, manifest, proof_manifest, sdk_manifest, sdk_source, ROOT / SOURCE]
    return {"current_source": str(current), "current_source_sha256": common.sha256(current),
            "historical_source": str(historical), "historical_source_sha256": common.sha256(historical),
            "package_manifest": str(manifest), "package_manifest_sha256": common.sha256(manifest),
            "proof_manifest": str(proof_manifest), "proof_manifest_sha256": common.sha256(proof_manifest),
            "SDK_source_root": str(runtime), "SDK_source": str(sdk_source),
            "SDK_manifest": str(sdk_manifest), "SDK_package": sdk_package["name"],
            "SDK_version": sdk_package["version"], "package": package["package"]["name"],
            "package_version": package["package"]["version"],
            "normal_features": list(NORMAL_FIXTURE_FEATURES), "SDK_normal_features": list(NORMAL_SDK_FEATURES),
            "source_hashes": hashes(bound_paths), "Compact_source": str(ROOT / SOURCE),
            "Compact_source_sha256": common.sha256(ROOT / SOURCE)}


def compiled_family_binding(cargo_json, binding, target):
    """Keep the DID family owner; delegate only normal-unit identity policy."""
    unchanged(binding["source_hashes"])
    expected = []
    for source, manifest, name, version, features in (
            (binding["current_source"], binding["package_manifest"], binding["package"],
             binding["package_version"], binding["normal_features"]),
            (binding["SDK_source"], binding["SDK_manifest"], binding["SDK_package"],
             binding["SDK_version"], binding["SDK_normal_features"])):
        expected.append({"source": source, "source_sha256": binding["source_hashes"][source],
                         "manifest": manifest, "manifest_sha256": binding["source_hashes"][manifest],
                         "package": name, "version": version, "features": features})
    try:
        return normal_units.bind_selected_normal_units(cargo_json, expected, Path(target).resolve())
    except normal_units.NormalUnitIdentityError as error:
        if error.code in ("missing", "source"):
            require(False, "proof build omitted the current DID or source SDK normal unit: " + str(error))
        if error.code in ("artifact", "artifact_shared"):
            require(False, "current DID/SDK normal artifacts missing: " + str(error))
        require(False, "current DID/SDK normal Cargo unit identity is ambiguous or incomplete: " + str(error))


def capability_inventory(output):
    report = read_json(output / "contract/rust-capabilities.json")
    common.validate_report(report, ROOT / SOURCE)
    rows = common.proof_cross_tab(report, read_json(output / "compiler/contract-info.json"), ROOT / SOURCE)
    require(len(rows) == 12 and {r["name"] for r in rows} == EXPORTS,
            "DID gate requires the complete twelve-export capability inventory")
    require(all(r["proof"] for r in rows), "DID proof applicability changed")
    # All exports record; relation proof scenarios belong to did_relation_gate.py.
    require({r["name"] for r in rows if r["recorded"]} == EXPORTS,
            "DID recorded inventory differs from the reviewed twelve-export scope")
    return report


def generated_artifacts(output, formatted):
    raw_circuits = sorted((output / "zkir").glob("*.zkir"))
    require({path.stem for path in raw_circuits} == EXPORTS, "DID raw circuit inventory differs")
    artifacts = [*raw_circuits, formatted, *(output / name for name in (
        "contract/lib.rs", "contract/compact-rust-ir.json", "compiler/contract-manifest.json"))]
    require(all(path.is_file() and not path.is_symlink() and path.stat().st_size > 0
                for path in artifacts), "missing or invalid DID compiler artifact")
    return hashes(artifacts)


def model_circuits(execute, receipt, zkir, output, expected_k):
    execute([zkir, "mock-compile-many", output / "zkir"], "model-" + output.name)
    rows = re.findall(r'circuit "([^"]+)" \(k=(\d+), rows=(\d+)\)',
                      Path(receipt["commands"][-1]["log"]).read_text())
    model = {name: (int(k), int(size)) for name, k, size in rows}
    require(len(model) == len(rows) and set(model) == set(expected_k)
            and all(k == expected_k[name] and size > 0 for name, (k, size) in model.items()),
            "DID v3 modeled circuit inventory or parameter recipe differs")
    return model


def validate_call(call):
    require(type(call.get("proof_bytes")) is int and call["proof_bytes"] > 0,
            "DID summary lacks nonempty proof")
    require(type(call.get("transaction_proof_bytes")) is int and call["transaction_proof_bytes"] > 0
            and type(call.get("transaction_proof_version")) is int
            and call["transaction_proof_version"] == 3
            and type(call.get("funded_dust_spends")) is int and call["funded_dust_spends"] == 1,
            "DID summary lacks a v3 transaction proof with one proved Dust spend")
    require(call.get("changed_binding_rejected") is True and call.get("applied") is True
            and call.get("replay_refusal") == "IntentAlreadyExists"
            and call.get("replay_unchanged") is True, "DID checked result missing")


def proof_artifacts(output, scenario, calls):
    paths = [output / f"did-{scenario}-{suffix}" for suffix in (
        "deployment.bin", "ledger-after-deploy.bin")]
    require(all(path.is_file() and not path.is_symlink() and path.stat().st_size > 0
                for path in paths), f"did-{scenario}: missing or invalid deployment artifact")
    for call in calls:
        stem = f"did-{scenario}-{call['case']}"
        proof = output / f"{stem}.proof"
        transaction_proof = output / f"{stem}-transaction-bound.proof"
        inputs = output / f"{stem}.inputs"
        transaction = output / f"{stem}-transaction.bin"
        after = output / f"{stem}-ledger-after.bin"
        replay = output / f"{stem}-ledger-replay.bin"
        artifacts = [proof, transaction_proof, inputs, transaction, after, replay]
        require(all(path.is_file() and not path.is_symlink() and path.stat().st_size > 0
                    for path in artifacts), f"{stem}: missing or invalid v3 proof artifact")
        require(proof.stat().st_size == call["proof_bytes"]
                and transaction_proof.stat().st_size == call["transaction_proof_bytes"]
                and common.sha256(proof) != common.sha256(transaction_proof),
                f"{stem}: standalone and transaction proofs differ from receipt")
        require(common.sha256(after) == common.sha256(replay), f"{stem}: replay bytes differ")
        paths.extend(artifacts)
    return paths


def validate_summary(summary, scenario):
    spec = SCENARIOS[scenario]
    require(summary.get("format") == "compact-did-proof-result/v2", "missing DID success format")
    for key, value in {"scenario": scenario, "selector": spec["selector"],
                       "installed_operations": spec["installed_operations"],
                       "v3_operations": [name for name in spec["installed_operations"]
                                         if name in spec["operations"]],
                       "strictness": "default", "deployment_applied": True,
                       "constructor_execution_proved": False}.items():
        require(summary.get(key) == value, f"DID summary mismatch: {key}")
    calls = summary.get("calls", [])
    require(isinstance(calls, list) and all(isinstance(row, dict) for row in calls),
            "DID summary calls must be an array of checked results")
    require([r.get("case") for r in calls] == spec["cases"], "DID summary omits or reorders cases")
    require([r.get("operation") for r in calls] == spec["operations"], "DID summary changes operations")
    for call in calls:
        validate_call(call)
    require(summary.get("final_state_file") == f"did-{scenario}-final-state.bin",
            "DID final public-state path is not the fixed scenario path")


def run_gate(directory, compiler, scheme, target, environment=None, *, command=common.run,
             snapshot=common.stable_copy):
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    receipt = {"format": "compact-did-proof-gate/v1", "status": "failed", "commands": [],
               "scenarios": {}, "key_operations": list(KEYS), "required_proof_call_count": 16,
               "scope": "offline default-strict deployment/calls; constructor execution unproved; eleven of twelve recorded exports"}
    env = dict(os.environ if environment is None else environment)
    try:
        require("MIDNIGHT_PROOF_SERVER" not in env, "DID v3 gate requires local proving")
        receipt["prerequisites"] = prerequisites(env, zkir_name="zkir-v3")
        receipt["source_hashes"] = source_inventory()
        receipt["normal_unit_identity_module"] = {"path": str(Path(normal_units.__file__).resolve()),
            "sha256": common.sha256(Path(normal_units.__file__))}
        receipt["current_family_source_binding"] = current_family_binding()
        receipt["dust_fixture_hashes"] = dust_fixture_inventory(
            Path(receipt["prerequisites"]["MIDNIGHT_LEDGER_TEST_STATIC_DIR"]))
        receipt["git_head"] = common.git_head()
        (directory / "bin").mkdir()
        components = receipt["components"] = {}
        for name, path in (("compactc", compiler), ("compactc-scheme", scheme),
                           ("zkir", Path(receipt["prerequisites"]["zkir"]))):
            components[name] = snapshot(path, directory / "bin" / name)
        env.update({"COMPACTC_SCHEME": components["compactc-scheme"]["snapshot"],
                    "COMPACT_RUST_RUNTIME_DIR": str(ROOT), "CARGO_TARGET_DIR": str(target.resolve()),
                    "CARGO_INCREMENTAL": "0", "RUSTUP_TOOLCHAIN": "1.99.0",
                    "PYTHONDONTWRITEBYTECODE": "1"})
        receipt["key_generation"] = {"mode": "direct-native", "actual_zkir": components["zkir"]["snapshot"], "scope": "Fresh native key generation; proofs and assertions always execute."}
        def execute(argv, label, stdout_path=None):
            command([str(v) for v in argv], label, directory, receipt, env=env, stdout_path=stdout_path)
        output = directory / "did"
        zkir = components["zkir"]["snapshot"]
        version = directory / "zkir-version.txt"
        execute([zkir, "--version"], "zkir-version", version)
        require(version.read_text().strip() == ZKIR_VERSION, "expected published ZKIR v3 3.2.0")
        execute([components["compactc"]["snapshot"], "--target", "rust", "--skip-zk",
                 "--rust-runtime-root", ROOT, ROOT / SOURCE, output], "compile-did")
        formatted = directory / "did-formatted.rs"
        shutil.copyfile(output / "contract/lib.rs", formatted)
        execute(["rustfmt", "--edition", "2024", formatted], "format-did")
        require(formatted.read_bytes() == (ROOT / FIXTURE).read_bytes(),
                "fresh DID fixture differs from the linked proof fixture")
        receipt["capabilities"] = capability_inventory(output)
        metadata = read_json(output / "compiler/rust-compatibility.json")
        require(metadata.get("compatibility") == read_json(ROOT / "runtime-rs/compatibility.json"),
                "generated runtime compatibility differs from current source record")
        receipt["generated_metadata"] = metadata
        receipt["generated_hashes"] = generated_artifacts(output, formatted)
        require(common.sha256(output / "contract/compact-rust-ir.json") == CURRENT_IR_SHA256,
                "current DID whole IR differs from the separately reviewed family")
        geometry = model_circuits(execute, receipt, zkir, output, EXPECTED_K)
        receipt["geometry"] = geometry
        cargo_json = directory / "proof-runner-cargo.jsonl"
        execute(["cargo", "+1.99.0", "build", "--profile", "proof-checks", "--locked", "--offline",
                 "-p", "compact-rust-proof-smoke", "--message-format=json"],
                "build-proof-runner", cargo_json)
        receipt["current_family_compiled_units"] = compiled_family_binding(cargo_json, receipt["current_family_source_binding"], target)
        receipt["current_family_artifact_hashes"] = {
            name: digest for unit in receipt["current_family_compiled_units"].values()
            for name, digest in unit["artifact_hashes"].items()}
        receipt["current_family_artifact_hashes"][str(cargo_json)] = common.sha256(cargo_json)
        components["proof-runner"] = snapshot(target.resolve() / "proof-checks/compact-rust-proof-smoke",
                                                directory / "bin/compact-rust-proof-smoke")
        runner = components["proof-runner"]["snapshot"]
        material = directory / "proof-material.json"
        execute([runner, "--prepare-proof-material", "--parameter-k", 11, "--parameter-k", 12],
                "prepare-proof-material", material)
        receipt["proof_material"] = read_json(material)
        prepared = receipt["proof_material"]
        require(prepared.get("format") == "compact-proof-material/v1" and prepared.get("mode") == "prepare",
                "proof preparation did not emit its structured receipt")
        require(Path(prepared["cache_directory"]).resolve() == Path(receipt["prerequisites"]["MIDNIGHT_PP"]),
                "proof preparation used a different material directory")
        require(prepared.get("asset_count") == len(prepared["assets"]) > 0
                and prepared.get("parameter_count") == len(prepared["parameters"]) > 0
                and {11, 12}.issubset({row["k"] for row in prepared["parameters"]}),
                "proof preparation receipt omits its material inventory")
        (output / "keys").mkdir(exist_ok=True)
        receipt["keygen"] = []
        for operation in KEYS:
            execute([zkir, "compile", output / f"zkir/{operation}.zkir",
                     output / f"keys/{operation}.prover", output / f"keys/{operation}.verifier"],
                    f"keygen-{operation}")
            log = Path(receipt["commands"][-1]["log"]).read_text()
            model = re.search(r"\(k=(\d+), rows=(\d+)\)", log)
            require(model is not None and tuple(map(int, model.groups())) == geometry[operation],
                    f"DID key generation geometry differs from the v3 model: {operation}")
            k, rows = geometry[operation]
            receipt["keygen"].append({"operation": operation, "k": k, "rows": rows})
        artifacts = [output / f"keys/{op}.{ext}" for op in KEYS for ext in ("prover", "verifier")]
        artifacts += [output / f"zkir/{op}.{ext}" for op in KEYS for ext in ("zkir", "bzkir")]
        require(all(p.is_file() and p.stat().st_size > 0 for p in artifacts), "missing generated proof material")
        cache = Path(receipt["prerequisites"]["MIDNIGHT_PP"])
        names = [row["name"] for row in receipt["proof_material"]["assets"] + receipt["proof_material"]["parameters"]]
        names += [f"bls_midnight_2p{row['k']}" for row in receipt["keygen"]]
        parameter_paths = [cache / name for name in names]
        require(all(p.is_file() for p in parameter_paths), "explicit proof cache is missing required material")
        receipt["material_hashes"] = hashes(artifacts + parameter_paths)
        receipt["result_hashes"] = {}
        for scenario, spec in SCENARIOS.items():
            summary_path = output / f"did-{scenario}-result.json"
            require(not summary_path.exists() and not (output / f"did-{scenario}-final-state.bin").exists(),
                    "stale DID scenario result")
            execute([runner, spec["selector"], output], f"prove-{scenario}")
            summary = read_json(summary_path)
            validate_summary(summary, scenario)
            final_state = output / summary["final_state_file"]
            require(final_state.is_file() and not final_state.is_symlink() and final_state.stat().st_size > 0,
                    "DID final public-state artifact missing or invalid")
            summary["final_state_sha256"] = common.sha256(final_state)
            receipt["scenarios"][scenario] = summary
            receipt["result_hashes"].update(hashes(
                [summary_path, final_state, *proof_artifacts(output, scenario, summary["calls"])]))
        require(set(receipt["scenarios"]) == set(SCENARIOS), "required DID scenario omitted")
        unchanged(receipt["source_hashes"])
        require(source_inventory() == receipt["source_hashes"], "source inventory additions or removals detected")
        unchanged(receipt["dust_fixture_hashes"])
        require(common.git_head() == receipt["git_head"], "git HEAD changed during DID gate")
        unchanged(receipt["generated_hashes"])
        unchanged(receipt["current_family_artifact_hashes"])
        unchanged(receipt["material_hashes"])
        unchanged(receipt["result_hashes"])
        unchanged({v["snapshot"]: v["sha256"] for v in components.values()})
        receipt["status"] = "passed"
    except (common.GateError, OSError, ValueError, KeyError) as error:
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
    try:
        receipt = run_gate(args.run_dir, args.compiler, args.scheme, args.cargo_target_dir)
    except OSError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f"DID proof gate {receipt['status']}; receipt {args.run_dir / 'receipt.json'}")
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
