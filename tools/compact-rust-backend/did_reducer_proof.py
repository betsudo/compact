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

"""Current Ledger 9 proof material and result checks for the DID reducers."""

from pathlib import Path
import json
import re
import tomllib

import did_proof_gate as did
import local_parity_gate as common
import normal_unit_identity as normal_units


def checked_file(path):
    did.require(path.is_file() and not path.is_symlink() and path.stat().st_size > 0,
                f"missing, linked or empty DID reducer artifact: {path}")
    return path


def require_zkir_version(execute, zkir, path):
    execute([zkir, "--version"], "zkir-version", path)
    did.require(path.read_text().strip() == "midnight-zkir 3.2.0",
                "expected published ZKIR v3 3.2.0")


def model(execute, receipt, zkir, output, geometry):
    raw = {checked_file(path).stem for path in (output / "zkir").glob("*.zkir")}
    did.require(raw == geometry.keys(), f"{output.name}: raw v3 circuit inventory differs")
    actual = did.model_circuits(execute, receipt, zkir, output,
                                {name: shape[0] for name, shape in geometry.items()})
    did.require(actual == geometry, f"{output.name}: exact v3 circuit geometry changed")
    return actual


def prepare_parameters(execute, receipt, runner, path, cache, selected_k):
    flags = [argument for k in sorted(selected_k) for argument in ("--parameter-k", k)]
    execute([runner, "--prepare-proof-material", *flags], "prepare-" + path.stem, path)
    prepared = did.read_json(path)
    did.require(prepared.get("format") == "compact-proof-material/v1"
                and prepared.get("mode") == "prepare"
                and prepared.get("verification") == "all files checked against locked upstream SHA256 tables"
                and prepared.get("requested_parameter_k") == sorted(selected_k)
                and selected_k <= {row["k"] for row in prepared["parameters"]}
                and Path(prepared["cache_directory"]).resolve() == cache.resolve(),
                "DID reducer proof material or parameter recipe differs")
    receipt[path.stem.replace("-", "_")] = prepared
    return did.hashes(checked_file(cache / row["name"])
                      for row in prepared["assets"] + prepared["parameters"])


def generated_hashes(output):
    contract = output / "contract"
    program_dir = contract / "checked-programs"
    programs = []
    # The maintained reducers use the ordinary Rust target. Functional
    # profiles additionally emit checked-program files.
    if program_dir.exists() or program_dir.is_symlink():
        did.require(program_dir.is_dir() and not program_dir.is_symlink(),
                    f"{output.name}: invalid checked-program directory")
        programs = sorted(program_dir.iterdir())
        did.require(programs and [p.name for p in programs] ==
                    sorted(f"program-{i}.json" for i in range(len(programs))),
                    f"{output.name}: checked-program inventory differs")
    paths = [contract / "lib.rs", contract / "compact-rust-ir.json",
             contract / "rust-capabilities.json", output / "compiler/contract-info.json",
             output / "compiler/contract-manifest.json",
             *programs, *sorted((output / "zkir").glob("*.zkir"))]
    return did.hashes(checked_file(path) for path in paths)


def keygen(execute, receipt, zkir, output, operation, expected, label):
    (output / "keys").mkdir(exist_ok=True)
    execute([zkir, "compile", output / f"zkir/{operation}.zkir",
             output / f"keys/{operation}.prover", output / f"keys/{operation}.verifier"], label)
    match = re.search(r"\(k=(\d+), rows=(\d+)\)",
                      Path(receipt["commands"][-1]["log"]).read_text())
    did.require(match is not None and tuple(map(int, match.groups())) == expected,
                f"{output.name}/{operation}: key generation differs from v3 model")


def validate_call(call):
    did.validate_call(call)
    for flag in ("separate_verification", "corrupt_proof_rejected"):
        did.require(call.get(flag) is True, f"DID reducer result missing {flag}")


def proof_artifacts(output, stem, call, state_bytes):
    proof = checked_file(output / f"{stem}.proof")
    transaction_proof = checked_file(output / f"{stem}-transaction.proof")
    inputs = checked_file(output / f"{stem}.inputs")
    transaction = checked_file(output / f"{stem}-transaction.bin")
    state = checked_file(output / f"{stem}-state.bin")
    after = checked_file(output / f"{stem}-ledger-after.bin")
    replay = checked_file(output / f"{stem}-ledger-replay.bin")
    did.require(proof.stat().st_size == call["proof_bytes"]
                and transaction_proof.stat().st_size == call["transaction_proof_bytes"]
                and state.stat().st_size == state_bytes
                and common.sha256(proof) != common.sha256(transaction_proof),
                f"{stem}: standalone proof, transaction proof or final state differs from receipt")
    did.require(common.sha256(after) == common.sha256(replay), f"{stem}: replay bytes differ")
    return [proof, transaction_proof, inputs, transaction, state, after, replay]


NORMAL_FIXTURE_FEATURES = ["ledger-transaction"]
NORMAL_SDK_FEATURES = ["experimental-functional", "ledger-transaction"]

# Exact eleven protected siblings. Historical lib.rs remains the capture preimage.
CURRENT_FIXTURES = {
    'tests-rust-backend/did-digest-read-reducer': {
        'source': 'examples/rust_backend/did_digest_read_reducer/contract.compact',
        'package': 'compact-rust-did-digest-read-reducer-fixture',
        'current_sha256': '88aefe90da63c8ab85920a3948a3ed2be722b2ab40d6e6d871b3e266c0daf8a5',
        'historical_sha256': '5df9d759299caee60ce431ae3fc1f5a4825307e35a7787e52365270ce209f892',
        'IR_sha256': '9bc240271ed05032bf814fd502fd781aba880ef2cbca0305284bb429fbfb9007',
        'source_sha256': '31dabfffc6f4a374aa9e703f385eba033612d92be3b826941220561b0cb74db8',
    },
    'tests-rust-backend/jubjub-scalar-cell': {
        'source': 'examples/rust_backend/jubjub_scalar_cell.compact',
        'package': 'compact-rust-jubjub-scalar-cell-fixture',
        'current_sha256': '4f55e6b87f4bb801d43533a0b5e8e041aa78c071b378fbed737c178efb58e9aa',
        'historical_sha256': '36ce4524978abbb04435a00b28a1a0ada8e3f0fce74239e235f7f504b3fd669c',
        'IR_sha256': 'f66b6ea958f99005924af2217df734e327ad2c4fce07e2ac7bb556999a24eb03',
        'source_sha256': '317ad54dd2b7d7d44ee0a56a411bd2d4dd7df7785769f47f3b4a0ee159171c01',
    },
    'tests-rust-backend/did-service-map-reducer': {
        'source': 'tools/compact-rust-backend/tests/map-composition/service_mutation.compact',
        'package': 'compact-rust-did-service-map-reducer-fixture',
        'current_sha256': 'e970e69855dee2fbba9ffda6f9b4bd8a80985a04b7e207e321a76b79ef312dc1',
        'historical_sha256': '25e45dad98301b127d4fa18dfbbaaf301ec2c65020327245d244b136c000f54a',
        'IR_sha256': '95285609c94c1d29368ac8df1de4a0ec0522cffee0fa19cbd4cf243d8914844a',
        'source_sha256': '976cf5dc624bf853175b032590925e34fcd9e93c82e660f61ebe96419a3540d9',
    },
    'tests-rust-backend/did-enum-map-reducer': {
        'source': 'tools/compact-rust-backend/tests/map-nested-product/nested-enum-wide.compact',
        'package': 'compact-rust-did-enum-map-reducer-fixture',
        'current_sha256': '049890267739abf891acd871fd2e04451cb35e747fd7589613eda98c9db3807d',
        'historical_sha256': '9378293f271a100274ccd33eb01bd55551d4d306db672d2a5f6aaccaeffe2c9c',
        'IR_sha256': '111730a06c1f7477fdb6a58f2ca5661ee8a4c94b53f5d73bb7c7364ba48ee20e',
        'source_sha256': 'fa3d21da3db95d995d88dacb9f0d282bd2a0d74e8f44d201e9998368ef766a1c',
    },
    'tests-rust-backend/did-nested-map-reducer': {
        'source': 'tools/compact-rust-backend/tests/map-nested-product/nested-enum.compact',
        'package': 'compact-rust-did-nested-map-reducer-fixture',
        'current_sha256': 'ed7ebd52649514a12de87d44bd5e50b778eb147b95bb1fa3d8ad2aed3fd781ef',
        'historical_sha256': 'b3e958f76a1a994a5a317dd0e42aa851247e670e02a357d03de329f8fe8b5287',
        'IR_sha256': 'e91ebef2545970c4bcde86a52b0d779bb7c6ed9fa3684fcce3ad22f444e1572a',
        'source_sha256': '9be89300f16afe87853910611bf5e8d84f702d0756b1158b2d3749fa342550aa',
    },
    'tests-rust-backend/did-point-map-reducer': {
        'source': 'tools/compact-rust-backend/tests/map-point-composition/point_nested.compact',
        'package': 'compact-rust-did-point-map-reducer-fixture',
        'current_sha256': 'dfed779836d3949692fb326b3574706b71b41bcc0f5809b24d914d5d456b26cd',
        'historical_sha256': '60386cfb2df4d64b77ae2907674b3cbe22dae857033ce71d61c5f343df49815b',
        'IR_sha256': '65299258deee4d07205eb2a2227afc1e046a2222cfd137ae74ded99d0729d9ec',
        'source_sha256': 'd270124dd6e2eb619bfe5e4a86ed1e8be8d54a13c7321178481fe83f9b7bfa56',
    },
    'tests-rust-backend/did-point-digest-reducer': {
        'source': 'tools/compact-rust-backend/tests/point-composition/point_digest.compact',
        'package': 'compact-rust-did-point-digest-reducer-fixture',
        'current_sha256': '69e0ddb74842b3df28d28086d9de5f7de1e09c7eb50cd3b3addb36738a019c37',
        'historical_sha256': 'cc38f0591388fb21b69813850cc5093c68686a4f2ecd3acdbc5f1b4f59d7384b',
        'IR_sha256': 'c26aae1c8ac5ddec069c442f48ce4a05d263200aaa26f9005857dd393f016029',
        'source_sha256': 'a25583542fa4663943c5bec61144911c2014df7019e44cae0d071b97198f994d',
    },
    'tests-rust-backend/did-point-guard-reducer': {
        'source': 'tools/compact-rust-backend/tests/point-composition/point_guard.compact',
        'package': 'compact-rust-did-point-guard-reducer-fixture',
        'current_sha256': '803ef64033abda98a9e424057997396421df492fdc111522cd4f42b5003c135e',
        'historical_sha256': 'cbaab1a50c9d07e38b35c7010e9c4b39ee8097da79ef99dc5733b61d4dc090a9',
        'IR_sha256': 'a12bfafae9702b59e67e4b461e9ab400c2107855ecef4a23f74a71a04a47385d',
        'source_sha256': 'fa46c08ef5a54c8fe987be9bc1ffa40f223f663630d5bc73f73050a7ecacaf55',
    },
    'tests-rust-backend/did-alias-digest-reducer': {
        'source': 'tools/compact-rust-backend/tests/set-composition/opaque_digest.compact',
        'package': 'compact-rust-did-alias-digest-reducer-fixture',
        'current_sha256': '0845ed93d7d2767d9c28433db7012fbf0f6aaf1e4c4745f05825949fb5978432',
        'historical_sha256': '14cfaa8dd77fa4e964d646b5f6c92b663a28eb0860eb2279830cfa9c453f3bde',
        'IR_sha256': '5adb13dcab72977752ee6f0d5ab1b6a9913b4ab8de8cb48826086d5dba96150c',
        'source_sha256': 'a37c43c298b2f72e5cc28cf94c56ab4eaa4e16757d577acdf023be5f81f7a3c7',
    },
    'tests-rust-backend/did-alias-guard-reducer': {
        'source': 'tools/compact-rust-backend/tests/set-composition/pure_unit_guard.compact',
        'package': 'compact-rust-did-alias-guard-reducer-fixture',
        'current_sha256': '564d9c4b1ae23b1b78b55152ee70a1fb902fa51b337c713d4bcf25dae997eedf',
        'historical_sha256': '11a5bcc2e36d39ad93d991c282f596176cf7b19907ffbf2e8522be6852501eff',
        'IR_sha256': '66e98b56f43bbc7e3a8c9813eb20686f5b8284d5df6f64711a03ca5638cfa96f',
        'source_sha256': '411bb785786295d6a6fbd83f8d97b6a791a0b1c57f78792629853dcf311d3e91',
    },
    'tests-rust-backend/did-alias-set-reducer': {
        'source': 'tools/compact-rust-backend/tests/set-composition/set_string.compact',
        'package': 'compact-rust-did-alias-set-reducer-fixture',
        'current_sha256': '8d1d58df562e2ac33b00056c663edbfe5f2b597b79a5b9fb44321dfbe47a5ba6',
        'historical_sha256': '62bf9fa7a582001a436c365c2d57ce2b7b9c70b09543f28b5f5e9ba2ac181dda',
        'IR_sha256': '7c8b0005e64ffa4c1c969e26a02517d2d882fd2d13b43c27e26b7258d241942e',
        'source_sha256': '04694fd4192ac63d14afacb5fb478b073dbcb977eaae262d0b4d3c6740f6aa98',
    },
}


def current_fixture_binding(root, fixture, source, package):
    """Validate explicitly named current/historical roles before Cargo or proofs."""
    did.require(fixture in CURRENT_FIXTURES, "unreviewed current fixture directory")
    expected = CURRENT_FIXTURES[fixture]
    did.require((source, package) == (expected["source"], expected["package"]),
                "current fixture source/package differs from reviewed family")
    root = root.resolve()
    current = root / fixture / "current_generated.rs"
    historical = root / fixture / "lib.rs"
    manifest = current.parent / "Cargo.toml"
    proof_manifest = root / "tools/compact-rust-proof-smoke/Cargo.toml"
    runtime = root / "runtime-rs"
    runtime_manifest = runtime / "Cargo.toml"
    paths = [current, historical, manifest, proof_manifest, root / source,
             runtime_manifest, runtime / "src/lib.rs", runtime / "compatibility.json",
             root / "Cargo.toml", root / "Cargo.lock"]
    for path in paths:
        checked_file(path)
        did.require(path.resolve().is_relative_to(root), "current fixture input escapes source root")
    did.require(not current.samefile(historical), "current and historical fixture files must be distinct")
    for path, digest in ((current, expected["current_sha256"]),
                         (historical, expected["historical_sha256"]),
                         (root / source, expected["source_sha256"])):
        did.require(common.sha256(path) == digest, f"reviewed whole fixture input changed: {path}")
    specification = tomllib.loads(manifest.read_text())
    proof = tomllib.loads(proof_manifest.read_text())
    did.require(specification["package"]["name"] == package
                and specification["lib"]["path"] == "current_generated.rs",
                "Cargo library must select the exact current fixture")
    dependency = proof["dependencies"][package]
    did.require((proof_manifest.parent / dependency["path"]).resolve() == manifest.parent
                and "ledger-transaction" in dependency.get("features", []),
                "proof runner must consume the current fixture with ledger-transaction")
    did.require("midnight-compact-runtime/ledger-transaction"
                in specification.get("features", {}).get("ledger-transaction", []),
                "fixture must forward ledger-transaction to the source SDK")
    for owner, value in ((manifest, specification), (proof_manifest, proof)):
        sdk = value["dependencies"]["midnight-compact-runtime"]
        did.require((owner.parent / sdk["path"]).resolve() == runtime,
                    "fixture and proof runner must consume the same source SDK")
    did.require("ledger-transaction" in proof["dependencies"]["midnight-compact-runtime"].get("features", []),
                "proof runner source SDK lacks ledger-transaction")
    sdk_package = tomllib.loads(runtime_manifest.read_text())["package"]
    did.require(sdk_package["name"] == "midnight-compact-runtime", "unexpected source SDK package")
    profile = tomllib.loads((root / "Cargo.toml").read_text())["profile"]["proof-checks"]
    did.require(profile.get("inherits") == "dev" and profile.get("debug") == 0
                and profile.get("debug-assertions") is True and profile.get("overflow-checks") is True,
                "proof-checks source profile changed")
    return {"current_source": str(current), "historical_source": str(historical),
            "package_manifest": str(manifest), "package": package,
            "package_version": specification["package"]["version"],
            "Compact_source": str(root / source), "IR_sha256": expected["IR_sha256"],
            "SDK_source": str(runtime / "src/lib.rs"), "SDK_manifest": str(runtime_manifest),
            "SDK_package": sdk_package["name"], "SDK_version": sdk_package["version"],
            "normal_features": list(NORMAL_FIXTURE_FEATURES), "SDK_normal_features": list(NORMAL_SDK_FEATURES),
            "source_hashes": did.hashes(paths)}


def current_output_binding(root, output, binding):
    """Whole IR and SDK metadata are current inputs, never historical proof aliases."""
    did.unchanged(binding["source_hashes"])
    ir = checked_file(output / "contract/compact-rust-ir.json")
    metadata_path = checked_file(output / "compiler/rust-compatibility.json")
    did.require(common.sha256(ir) == binding["IR_sha256"], "current fixture whole IR differs")
    metadata = did.read_json(metadata_path)
    did.require(metadata.get("compatibility") == did.read_json(root / "runtime-rs/compatibility.json"),
                "generated runtime compatibility differs from current source SDK")
    return did.hashes([ir, metadata_path])


def compiled_fixture_binding(cargo_json, bindings, target):
    """Keep finite family ownership; delegate only normal-unit identity policy."""
    expected = []
    for binding in bindings:
        did.unchanged(binding["source_hashes"])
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
        did.require(False, str(error))
