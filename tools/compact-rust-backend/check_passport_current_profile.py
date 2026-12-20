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

"""Execute the unchanged Passport pure API from an isolated generated SDK.

The historical oracle/provenance owner is retained, not repinned. Recording,
SNARK proofs and ledger application are not applicable to this pure library.
"""
import argparse
import hashlib
import json
import os
import math
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time
import tomllib

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "examples/rust_backend/vc_passport_adoption"
FIXTURE = ROOT / "tests-rust-backend/vc-passport-adoption"
ORACLE = FIXTURE / "oracle"
GUIDE = ROOT / "doc/rust/guides/examples/passport/consumer/src/lib.rs"
CONTROLS = Path(__file__).with_name("tests") / "passport_current_profile"
FORMAT_CONFIG = CONTROLS / "rustfmt.toml"
SOURCE_MANIFEST_SHA256 = "f122c9c890e841d50f2f2980df4229de584333a9eb6c9a4525794f8ce8a77f78"
ORACLE_PROVENANCE_SHA256 = "b35b1c5a9959086fcc30f29265b24602d4e2e34844074a9f23f16330ebd4fbd1"
COMMAND_TIMEOUT_SECONDS = 600
MAX_COMMAND_TIMEOUT_SECONDS = 900
TIMEOUT_DRAIN_SECONDS = 2
GUIDE_PACKAGE = GUIDE.parents[1]
FAMILIES = ("ts", "age", "request", "private-parts", "protocol", "roots", "bindings",
            "signed-flow", "authorization", "protocol-roundtrip", "complete-flow", "codec")
NEGATIVES = ("wrong_bytes", "wrong_shape")
LEDGER_VERSION = "9.1.0.1"
LEDGER_CRATE = "midnight-ledger-v9"
LEDGER_CRATE_VERSION = "1.0.1"
ONCHAIN_RUNTIME = "@midnightntwrk/onchain-runtime-v4"
ONCHAIN_VERSION = "4.0.1"
RUST_ONCHAIN_PACKAGES = ("midnight-onchain-runtime", "midnight-onchain-state", "midnight-onchain-vm")
CURRENT_RUST_SHA256 = "2476a4e7aee40e2f4c7ad7f326c2870b1100b477c3fa821c25e9f01b19f6b4fe"
HISTORICAL_RUST_SHA256 = "aa87431e9778970a739221f88fbb83970412576e1a72819d7183613db2621009"
CURRENT_IR_SHA256 = "5dc3614472862139020ceae5224dc683dfa0a4720d2b9ec36f183816d8136ad6"
HISTORICAL_LEDGER8_RECORD_SHA256 = "27633ea54526a6c4ffecef8d1102e554a89071df64628e96e0b798dcf44e22c1"
HISTORICAL_LEDGER9_BINDING_SHA256 = "fcf65fff58e9a2c0fbdc2ba13e01992888adc49d4c09adff459a41647e2ee136"



def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def original_source_files():
    manifest = SOURCE / "source-manifest.json"
    if digest(manifest) != SOURCE_MANIFEST_SHA256:
        raise ValueError("original Passport source manifest differs")
    pins = json.loads(manifest.read_text())["files"]
    if len(pins) != 17 or {p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob("*.compact")} != {p["path"] for p in pins}:
        raise ValueError("original Passport source membership differs")
    for pin in pins:
        if digest(SOURCE / pin["path"]) != pin["sha256"]:
            raise ValueError(f"original Passport source differs: {pin['path']}")
    return pins


def require_clean_source(receipt):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if receipt.get("source_head", head) != head:
        raise RuntimeError("source HEAD changed during Passport qualification")
    receipt["source_head"] = head
    receipt["source_dirty"] = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    if receipt["source_dirty"]:
        raise RuntimeError("clean source checkout required")


def compare_capture(actual, expected, profile):
    """Keep actual profile identity; compare every other original behavior field."""
    if actual.get("profile") != profile or set(actual) != set(expected):
        raise ValueError("Passport capture profile or field membership differs")
    for key in expected:
        if key != "profile" and actual[key] != expected[key]:
            raise ValueError(f"Passport capture behavior differs: {key}")


def reviewed_capture_binding(directory, runtime_package, source_manifest, generated,
                             formatted_rust, ledger8_record, runtime_version):
    """Bind the reviewed current cohort without changing the historical 0.17 record."""
    binding_path = directory / "binding.json"
    binding = json.loads(binding_path.read_text())
    expected = {
        "compact_runtime": runtime_version,
        "onchain_runtime": ONCHAIN_VERSION,
        "runtime_package_sha256": digest(runtime_package),
        "source_manifest_sha256": digest(source_manifest),
        "generated_rust_sha256": digest(formatted_rust),
        "generated_javascript_sha256": digest(generated / "index.js"),
        "generated_rust_ir_sha256": digest(generated / "compact-rust-ir.json"),
        "ledger8_generated_rust_record_sha256": digest(ledger8_record),
    }
    if (set(binding) != {"format", "captures", *expected}
            or binding.get("format") != "compact-passport-ledger9-capture-binding/v2"
            or any(binding.get(key) != value for key, value in expected.items())):
        raise ValueError("current Passport reviewed source/artifact binding differs")
    names = {f"branch-{family}-capture.json" for family in FAMILIES}
    if (set(binding.get("captures", {})) != names
            or any(binding["captures"][name] != digest(directory / name) for name in names)):
        raise ValueError("current Passport reviewed capture binding differs")
    return digest(binding_path)



def current_profile_source_binding():
    """Keep the current golden/Cargo selection separate from historical captures."""
    current = FIXTURE / "current_generated.rs"
    historical = FIXTURE / "lib.rs"
    manifest = FIXTURE / "Cargo.toml"
    record = FIXTURE / "generated-rust.json"
    binding = ORACLE / "ledger9-runtime0.18.0/binding.json"
    source_manifest = SOURCE / "source-manifest.json"
    paths = [current, historical, manifest, record, binding, source_manifest,
             ROOT / "runtime-rs/Cargo.toml", ROOT / "runtime-rs/compatibility.json",
             ROOT / "runtime-rs-macros/Cargo.toml"]
    if any(not p.is_file() or p.is_symlink() for p in paths):
        raise ValueError("missing or linked current/historical Passport input")
    if current.samefile(historical):
        raise ValueError("current and historical Passport Rust must be distinct files")
    for path, expected in ((current, CURRENT_RUST_SHA256), (historical, HISTORICAL_RUST_SHA256),
                           (record, HISTORICAL_LEDGER8_RECORD_SHA256),
                           (binding, HISTORICAL_LEDGER9_BINDING_SHA256),
                           (source_manifest, SOURCE_MANIFEST_SHA256)):
        if digest(path) != expected:
            raise ValueError(f"reviewed current/historical Passport input differs: {path}")
    specification = tomllib.loads(manifest.read_text())
    runtime = specification["dependencies"]["midnight-compact-runtime"]
    if (specification["package"]["name"] != "compact-rust-vc-passport-adoption-fixture"
            or specification["lib"]["path"] != "current_generated.rs"
            or (manifest.parent / runtime["path"]).resolve() != (ROOT / "runtime-rs").resolve()):
        raise ValueError("Passport golden Cargo selection/source SDK differs")
    return {"current_formatted_source": str(current), "historical_formatted_source": str(historical),
            "historical_ledger8_record": str(record), "historical_ledger9_binding": str(binding),
            "Cargo_selection_scope": "current golden fixture selection; actual execution uses isolated raw generated SDK",
            "source_hashes": {str(p): digest(p) for p in paths}}


def current_profile_generated_binding(contract, formatted, source_binding):
    for name, expected in source_binding["source_hashes"].items():
        if digest(name) != expected:
            raise ValueError("Passport current/historical source changed during generation")
    ir = contract / "compact-rust-ir.json"
    metadata = contract.parent / "compiler/rust-compatibility.json"
    if (digest(formatted) != CURRENT_RUST_SHA256 or digest(ir) != CURRENT_IR_SHA256
            or json.loads(metadata.read_text()).get("compatibility")
               != json.loads((ROOT / "runtime-rs/compatibility.json").read_text())):
        raise ValueError("Passport current whole Rust/IR/source SDK metadata differs")
    specification = tomllib.loads((contract / "Cargo.toml").read_text())
    if (specification["package"]["name"] != "compact-contract-digital-passport-credential"
            or specification["lib"]["path"] != "lib.rs"
            or (contract / specification["dependencies"]["midnight-compact-runtime"]["path"]).resolve()
               != (contract / "runtime-rs").resolve()):
        raise ValueError("Passport generated package must select raw current Rust and bundled SDK")
    return {str(p): digest(p) for p in (contract / "lib.rs", formatted, ir, metadata, contract / "Cargo.toml")}


def current_sdk_metadata_binding(contract, metadata):
    """Authenticate selected raw SDK sources and runtime/macro ownership, not proofs."""
    contract = contract.resolve()
    packages = metadata["packages"]
    if len({package["id"] for package in packages}) != len(packages):
        raise ValueError("duplicate Passport SDK package identity")
    nodes = {node["id"]: node for node in metadata["resolve"]["nodes"]}
    if len(nodes) != len(metadata["resolve"]["nodes"]):
        raise ValueError("duplicate Passport SDK metadata node")
    expected = ((contract, "compact-contract-digital-passport-credential", ["lib"]),
                (contract / "runtime-rs", "midnight-compact-runtime", ["lib"]),
                (contract / "runtime-rs-macros", "midnight-compact-runtime-macros", ["proc-macro"]))
    selected = {}
    for directory, name, kind in expected:
        manifest = directory / "Cargo.toml"
        source = directory / ("lib.rs" if directory == contract else "src/lib.rs")
        matches = [p for p in packages if Path(p["manifest_path"]).resolve() == manifest]
        if len(matches) != 1 or matches[0].get("source") is not None or matches[0]["name"] != name:
            raise ValueError("Passport isolated SDK package/manifest ownership differs")
        package = matches[0]
        specification = tomllib.loads(manifest.read_text())
        targets = [t for t in package["targets"] if t["kind"] == kind]
        if (package["version"] != specification["package"]["version"] or len(targets) != 1
                or Path(targets[0]["src_path"]).resolve() != source
                or targets[0]["name"] != name.replace("-", "_")
                or targets[0]["crate_types"] != kind or source.is_symlink() or not source.is_file()):
            raise ValueError("Passport isolated SDK target/current raw source differs")
        node = nodes[package["id"]]
        if (not isinstance(node["features"], list) or not all(isinstance(value, str) for value in node["features"])
                or len(node["features"]) != len(set(node["features"]))):
            raise ValueError("Passport isolated SDK features are ambiguous")
        selected[str(source)] = {"package_id": package["id"], "manifest_path": str(manifest),
            "target": targets[0], "features": sorted(node["features"]), "source_sha256": digest(source)}
    for directory, name, _ in expected[:2]:
        source = str(directory / ("lib.rs" if directory == contract else "src/lib.rs"))
        dependency = "midnight_compact_runtime" if directory == contract else "midnight_compact_runtime_macros"
        wanted = "midnight-compact-runtime" if directory == contract else "midnight-compact-runtime-macros"
        owner = selected[source]
        links = [d for d in nodes[owner["package_id"]]["deps"] if d["name"] == dependency]
        target = next(value for value in selected.values() if value["target"]["name"] == wanted.replace("-", "_"))
        if len(links) != 1 or links[0]["pkg"] != target["package_id"]:
            raise ValueError("Passport isolated SDK runtime/macro dependency ownership differs")
    return selected


def current_sdk_normal_binding(stdout, expected, target_directory):
    """Selected normal custody from original JSON positive twins; execution stays separate."""
    selected = {}; finished = []; destinations = set(); identities = set()
    manifests = {unit["manifest_path"] for unit in expected.values()}
    for line in stdout.splitlines():
        event = json.loads(line)
        if not isinstance(event, dict):
            raise ValueError("malformed Passport Cargo event")
        if event.get("reason") == "build-finished":
            finished.append(event.get("success"))
        if event.get("reason") != "compiler-artifact":
            continue
        unit = event.get("target", {}); profile = event.get("profile", {})
        if not isinstance(unit, dict) or not isinstance(profile, dict):
            raise ValueError("malformed Passport normal target/profile")
        source = unit.get("src_path")
        if source not in expected and event.get("manifest_path") not in manifests:
            continue
        if source not in expected:
            raise ValueError("Passport normal unit selected historical or foreign SDK source")
        if profile.get("test") is True:
            continue
        wanted = expected[source]
        features = event.get("features")
        if (source in selected or profile.get("test") is not False
                or profile.get("opt_level") != "0" or profile.get("debug_assertions") is not True
                or profile.get("overflow_checks") is not True
                or type(profile.get("debuginfo")) is not int or profile["debuginfo"] not in (0, 1, 2)
                or not isinstance(features, list) or not all(isinstance(value, str) for value in features)
                or len(features) != len(set(features))
                or event.get("manifest_path") != wanted["manifest_path"]
                or event.get("package_id") != wanted["package_id"]
                or any(unit.get(k) != wanted["target"][k] for k in ("src_path", "name", "kind", "crate_types"))
                or sorted(features) != wanted["features"]
                or type(event.get("fresh")) is not bool or digest(source) != wanted["source_sha256"]):
            raise ValueError("Passport normal SDK source/profile/features identity differs")
        names = event.get("filenames")
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError("malformed Passport normal artifact filenames")
        files = [Path(name) for name in names]
        if not files:
            raise ValueError("Passport normal SDK artifacts missing")
        for path in files:
            if (not path.is_file() or path.is_symlink() or path.stat().st_size == 0
                    or not path.resolve().is_relative_to(target_directory.resolve())):
                raise ValueError("Passport normal SDK artifact invalid or outside target")
            identity = (path.stat().st_dev, path.stat().st_ino)
            if path.resolve() in destinations or identity in identities:
                raise ValueError("Passport normal SDK artifact ownership is shared")
            destinations.add(path.resolve()); identities.add(identity)
        selected[source] = {"package_id": event["package_id"], "target": unit, "profile": profile,
            "features": event["features"], "fresh": event["fresh"],
            "source_sha256": wanted["source_sha256"], "artifact_hashes": {str(p): digest(p) for p in files}}
    if set(selected) != set(expected) or len(finished) != 1 or finished[0] is not True:
        raise ValueError("Passport normal SDK units or exact successful completion missing")
    return selected

def validate_dependencies(metadata, lock_path, allowed, qualified, required=()):
    """Existing consumer cohort policy, with every local manifest isolated."""
    resolved = set()
    for package in metadata["packages"]:
        identity = (package["name"], package["version"], package.get("source"))
        resolved.add(identity)
        if package.get("source") is None:
            if Path(package["manifest_path"]).resolve() not in allowed:
                raise ValueError(f"unexpected local Passport dependency: {identity}")
        elif identity not in qualified:
            raise ValueError(f"Passport dependency differs from qualified cohort: {identity}")
    if not set(required) <= resolved:
        raise ValueError("Passport consumer did not resolve the required native onchain packages")
    for package in tomllib.loads(lock_path.read_text())["package"]:
        if package.get("source"):
            identity = (package["name"], package["version"], package["source"])
            if identity not in qualified or package.get("checksum") != qualified[identity]:
                raise ValueError(f"Passport lock identity/checksum differs: {identity}")
    return digest(lock_path)



def cargo_target(environment, output):
    selected = Path(environment.get("CARGO_TARGET_DIR") or output / "cargo-target")
    selected = (selected if selected.is_absolute() else ROOT / selected).resolve()
    if selected.is_relative_to(ROOT) and not selected.is_relative_to(ROOT / "target"):
        raise ValueError("Cargo target must not enter selected source/oracle directories")
    if selected.is_relative_to(output.resolve()) and selected != (output / "cargo-target").resolve():
        raise ValueError("Cargo target must be outside qualification output or its dedicated cargo-target")
    return selected


def original_oracle_provenance():
    path = ORACLE / "provenance.json"
    if digest(path) != ORACLE_PROVENANCE_SHA256:
        raise ValueError("original Passport oracle provenance identity differs")
    provenance = json.loads(path.read_text())
    if len(provenance["oracle_files"]) != 39 or len(provenance["codec_sources"]) != 2:
        raise ValueError("original Passport oracle/codec pin inventory differs")
    return provenance


def ledger9_identity():
    runtime = ROOT / "runtime-rs"
    dependencies = tomllib.loads((runtime / "Cargo.toml").read_text())["dependencies"]
    ledger = dependencies.get(LEDGER_CRATE)
    compatibility = json.loads((runtime / "compatibility.json").read_text())
    if (ledger != {"version": f"={LEDGER_CRATE_VERSION}", "optional": True}
            or compatibility["ledger_version"] != f"ledger-{LEDGER_VERSION}"
            or compatibility["ledger_dependencies"].get(LEDGER_CRATE) != ledger["version"]
            or compatibility["ledger_git_sources"]):
        raise ValueError("Passport qualification requires the published Ledger 9 runtime cohort")
    if any(dependencies.get(name) != {"version": f"={ONCHAIN_VERSION}"}
           or compatibility["ledger_dependencies"].get(name) != f"={ONCHAIN_VERSION}"
           for name in RUST_ONCHAIN_PACKAGES):
        raise ValueError("Passport native onchain pins differ from the TypeScript pairing")
    packages = tomllib.loads((ROOT / "Cargo.lock").read_text())["package"]
    identities = {}
    for name, version in [(LEDGER_CRATE, LEDGER_CRATE_VERSION),
                          *((name, ONCHAIN_VERSION) for name in RUST_ONCHAIN_PACKAGES)]:
        locked = [row for row in packages if row["name"] == name]
        if (len(locked) != 1 or locked[0]["version"] != version
                or locked[0].get("source") != "registry+https://github.com/rust-lang/crates.io-index"
                or not re.fullmatch("[0-9a-f]{64}", locked[0].get("checksum", ""))):
            raise ValueError(f"Passport Ledger 9 registry lock identity differs: {name}")
        identities[name] = {key: locked[0][key] for key in ("name", "version", "source", "checksum")}
    return identities


def onchain_runtime_entry(run, node, runtime, label):
    # Resolve with ESM from the same parent module as the Compact runtime import.
    resolve = """
        import {fileURLToPath, pathToFileURL} from "node:url";
        process.stdout.write(fileURLToPath(
            import.meta.resolve(process.argv[1], pathToFileURL(process.argv[2]).href)));
    """
    result = run(label, [node, "--experimental-import-meta-resolve", "--input-type=module",
                         "-e", resolve, ONCHAIN_RUNTIME, (runtime / "dist/index.js").resolve(strict=True)])
    entry = Path(result.stdout).resolve(strict=True)
    package = json.loads((entry.parent / "package.json").read_text())
    if ((package["name"], package["version"]) != (ONCHAIN_RUNTIME, ONCHAIN_VERSION)
            or (entry.parent / package["exports"]["node"]).resolve(strict=True) != entry
            or not (entry.parent / "midnight_onchain_runtime_wasm_bg.wasm").is_file()):
        raise ValueError("Passport TS onchain runtime differs from the Ledger 9 pairing")
    return entry


def formatted_copy(source, destination, run):
    original = digest(source)
    shutil.copyfile(source, destination)
    run("format-generated-copy", ["rustfmt", "--edition", "2024", "--config-path", FORMAT_CONFIG, destination])
    if digest(source) != original:
        raise ValueError("formatting changed the original Passport SDK source")
    return digest(destination)


def rust_test_count(stdout, expected):
    summaries = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored", stdout)
    if sum(int(p) for p, _, _ in summaries) != expected or any(f != "0" or i != "0" for _, f, i in summaries):
        raise ValueError(f"Passport consumer execution inventory differs: {summaries}")
    return expected


def capture_case_count(rows):
    if [row["family"] for row in rows] != list(FAMILIES) or sum(row["cases"] for row in rows) != 202:
        raise ValueError("Passport live TypeScript case inventory differs")
    return 202


def typed_refusal(process, expected_path=None, expected_line=None):
    codes = []
    intended_span = expected_path is None
    for line in process.stdout.splitlines():
        row = json.loads(line)
        message = row.get("message", {})
        if row.get("reason") == "compiler-message" and message.get("level") == "error":
            codes.append((message.get("code") or {}).get("code"))
            intended_span = any(span.get("is_primary") and
                Path(span["file_name"]).name == Path(expected_path).name and
                span["line_start"] <= expected_line <= span["line_end"]
                for span in message.get("spans", [])) if expected_path else intended_span
    if process.returncode == 0 or codes != ["E0308"] or not intended_span:
        raise ValueError(f"Passport ordinary misuse did not independently refuse at intended E0308: {codes}")
    return codes


def cargo_configuration(environment):
    """Admit the selected toolchain without hidden lint/compiler substitutions."""
    forbidden = {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC", "RUSTC_WRAPPER",
                 "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTFLAGS",
                 "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_WARNINGS"}
    rejected = sorted(k for k in forbidden if environment.get(k))
    rejected += sorted(k for k,v in environment.items() if v and k.startswith("CARGO_TARGET_")
                       and k.endswith(("_RUSTFLAGS", "_RUNNER")))
    if rejected:
        raise ValueError("unsupported Passport Cargo compiler/lint overrides: " + ", ".join(rejected))
    paths = [parent / ".cargo" / name for parent in (ROOT, *ROOT.parents) for name in ("config", "config.toml")]
    home = Path(environment.get("CARGO_HOME", str(Path.home() / ".cargo")))
    paths += [home / name for name in ("config", "config.toml")]
    snapshots = {}
    for path in paths:
        snapshots[str(path)] = digest(path) if path.is_file() else None
        if not path.is_file():
            continue
        config = tomllib.loads(path.read_text())
        build = config.get("build", {})
        if any(k in build for k in ("rustflags", "rustc", "rustc-wrapper", "rustc-workspace-wrapper", "warnings")):
            raise ValueError("unsupported Passport Cargo compiler/lint configuration: " + str(path))
        if any(k in forbidden for k in config.get("env", {})) or any(
                key in value for value in config.get("target", {}).values()
                for key in ("rustflags", "runner")):
            raise ValueError("unsupported Passport Cargo target/environment configuration: " + str(path))
    return snapshots


def bundled_runtime_files(root):
    expected = {}
    for name in ("runtime-rs", "runtime-rs-macros"):
        package = root / name
        files = [package / filename for filename in ("Cargo.toml", "README.md", "LICENSE")]
        if name == "runtime-rs":
            files.append(package / "compatibility.json")
        files += [p for p in (package / "src").rglob("*") if p.is_file()]
        expected.update({str(p.relative_to(root)): digest(p) for p in files})
    return expected


def validate_runtime_bundle(contract, expected):
    actual = {}
    for name in ("runtime-rs", "runtime-rs-macros"):
        for path in (contract / name).rglob("*"):
            if path.is_symlink():
                raise ValueError("unexpected bundled Passport runtime symlink")
            if path.is_file():
                actual[str(path.relative_to(contract))] = digest(path)
    if actual != expected:
        raise ValueError("bundled Passport runtime membership or bytes differ")


def bounded_command(command, environment, *, timeout_seconds=None):
    """Bound communication, including pipes retained outside the owned group."""
    timeout = COMMAND_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds
    if (type(timeout) not in (int, float) or not 0 < timeout <= MAX_COMMAND_TIMEOUT_SECONDS
            or not math.isfinite(timeout)):
        raise ValueError("finite positive command budget at most 900 seconds required")
    process = subprocess.Popen([str(a) for a in command], cwd=ROOT, env=environment,
                               text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=os.name == "posix")
    stop_sent = False

    def stop_owned():
        nonlocal stop_sent
        if stop_sent:
            return
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGKILL)
            elif process.poll() is None:
                process.kill()
        except ProcessLookupError:
            pass
        stop_sent = True
    try:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as error:
            stop_owned()
            try:
                stdout, stderr = process.communicate(timeout=TIMEOUT_DRAIN_SECONDS)
            except subprocess.TimeoutExpired as drain:
                stdout, stderr = drain.stdout, drain.stderr
                process.stdout.close()
                process.stderr.close()
                process.wait(timeout=TIMEOUT_DRAIN_SECONDS)
            raise subprocess.TimeoutExpired(command, timeout,
                                            output=stdout, stderr=stderr) from error
    except BaseException:
        stop_owned()
        process.stdout.close()
        process.stderr.close()
        process.wait(timeout=TIMEOUT_DRAIN_SECONDS)
        raise
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--ts-runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.output.absolute()
    if output.exists() or output.is_symlink():
        raise ValueError("Passport qualification destination must be absent")
    output.mkdir(parents=True)
    receipt = {"format": "compact-passport-current-profile/v5", "status": "incomplete", "commands": [],
               "scope": "original pure Passport current-profile execution and isolated raw generated SDK consumer",
               "qualified_sdk_bytes": "raw compiler output; formatting is a separate retained copy",
               "proof_applicability": "not applicable: original source has no stateful exports",
               "historical_provenance": "historical generated-library record and original source/oracle pins remain separately bound",
               "limits": "sampled original behavior, not exhaustive protocol/branch coverage, network or security attestation"}
    env = dict(os.environ, RUSTUP_TOOLCHAIN="1.99.0", PYTHONDONTWRITEBYTECODE="1")
    env.setdefault("CARGO_BUILD_JOBS", "4")

    def run(label, command, *, success=True):
        start = time.monotonic()
        try:
            process = bounded_command([str(a) for a in command], env)
        except subprocess.TimeoutExpired as error:
            for stream, value in (("stdout", error.stdout), ("stderr", error.stderr)):
                text = value.decode(errors="replace") if isinstance(value, bytes) else value or ""
                (output / f"{label}.{stream}").write_text(text)
            receipt["commands"].append({"label": label, "command": [str(a) for a in command],
                                        "exit": None, "timed_out": True,
                                        "timeout_seconds": COMMAND_TIMEOUT_SECONDS,
                                        "seconds": time.monotonic() - start})
            raise RuntimeError(f"Passport command timed out: {label}") from error
        (output / f"{label}.stdout").write_text(process.stdout)
        (output / f"{label}.stderr").write_text(process.stderr)
        receipt["commands"].append({"label": label, "command": [str(a) for a in command],
                                    "exit": process.returncode, "seconds": time.monotonic() - start})
        if success and process.returncode:
            raise RuntimeError(f"Passport command failed: {label}: {process.stderr[-2000:]}")
        return process

    try:
        require_clean_source(receipt)
        if env.get("COMPACTC_SCHEME"):
            raise ValueError("original packaged Passport compiler requires no COMPACTC_SCHEME override")
        receipt["cargo_configuration_sha256"] = cargo_configuration(env)
        env["CARGO_TARGET_DIR"] = str(cargo_target(env, output))
        receipt["cargo_target_dir"] = env["CARGO_TARGET_DIR"]
        compiler = args.compiler.resolve(strict=True)
        runtime = args.ts_runtime.resolve(strict=True)
        if not shutil.which("node"):
            raise RuntimeError("Node.js is required for live Passport comparisons")
        node = Path(shutil.which("node")).resolve(strict=True)
        ts_package = json.loads((runtime / "package.json").read_text())
        ts_source = json.loads((ROOT / "runtime/package.json").read_text())
        if (ts_package["version"] != ts_source["version"]
                or ts_package["name"] != ts_source["name"]):
            raise ValueError("Passport TS runtime version differs from selected source")
        version = re.search(r"make-version 'compiler (\d+) (\d+) (\d+)", (ROOT / "compiler/compiler-version.ss").read_text())
        if version is None:
            raise ValueError("selected source compiler version is unavailable")
        selected_version = ".".join(version.groups())
        if run("compiler-version", [compiler, "--version"]).stdout.strip() != selected_version:
            raise ValueError("Passport compiler version differs from selected source")
        manifest = SOURCE / "source-manifest.json"
        pins = original_source_files()
        provenance = original_oracle_provenance()
        identities = ledger9_identity()
        receipt["current_profile_source_binding"] = current_profile_source_binding()
        receipt["ledger"] = identities[LEDGER_CRATE]
        receipt["rust_onchain_packages"] = [identities[name] for name in RUST_ONCHAIN_PACKAGES]
        required = [(row["name"], row["version"], row["source"]) for row in receipt["rust_onchain_packages"]]
        if any(package["dependencies"].get(ONCHAIN_RUNTIME) != ONCHAIN_VERSION
               for package in (ts_package, ts_source)):
            raise ValueError("Passport TS runtime must pin the selected onchain runtime")
        onchain = onchain_runtime_entry(run, node, runtime, "resolve-ts-onchain-runtime")
        if {p.stem for p in CONTROLS.glob("*.rs")} != set(NEGATIVES):
            raise ValueError("Passport typed refusal source membership differs")
        for name, expected in provenance["oracle_files"].items():
            if digest(ORACLE / name) != expected:
                raise ValueError(f"original Passport oracle differs: {name}")
        for name, record in provenance["codec_sources"].items():
            if digest(ORACLE / "upstream-codec-source" / name) != record["sha256"]:
                raise ValueError(f"original Passport codec source differs: {name}")
        paths = [Path(__file__), ROOT / "Cargo.toml", ROOT / "Cargo.lock", ROOT / "compiler/compiler-version.ss", manifest, GUIDE,
                 GUIDE_PACKAGE / "Cargo.toml", GUIDE_PACKAGE / "Cargo.lock",
                 ROOT / "runtime-rs/Cargo.toml", ROOT / "runtime-rs-macros/Cargo.toml",
                 ROOT / "runtime/package.json", FIXTURE / "lib.rs", FIXTURE / "current_generated.rs",
                 FIXTURE / "Cargo.toml", FIXTURE / "generated-rust.json",
                 Path(__file__).with_name("test_passport_current_profile.py"), *SOURCE.rglob("*.compact"), *ORACLE.rglob("*"),
                 *(FIXTURE / "tests").glob("*.rs"), *CONTROLS.glob("*.rs"), FORMAT_CONFIG]
        runtime_files = bundled_runtime_files(ROOT)
        paths += [ROOT / name for name in runtime_files]
        receipt["source_hashes"] = {str(p): digest(p) for p in paths if p.is_file()}
        scheme = compiler.with_name("compactc-scheme").resolve(strict=True)
        receipt["tools"] = {str(p): digest(p) for p in (compiler, scheme, node)}
        rust_tools = {}
        for name in ("cargo", "rustc", "rustfmt", "cargo-clippy", "clippy-driver"):
            path = Path(run("rustup-path-" + name, ["rustup", "which", "--toolchain", "1.99.0", name]).stdout.strip()).resolve(strict=True)
            rust_tools[name] = {"path": str(path), "sha256": digest(path)}
            receipt["tools"][str(path)] = digest(path)
        # Use the selected toolchain for Cargo's own rustc/clippy subprocesses too.
        env["PATH"] = str(Path(rust_tools["cargo"]["path"]).parent) + os.pathsep + env["PATH"]
        for name, command in (("cargo", ["cargo", "--version"]), ("rustc", ["rustc", "--version"]),
                              ("rustfmt", ["rustfmt", "--version"]), ("cargo-clippy", ["cargo", "clippy", "--version"]),
                              ("clippy-driver", ["clippy-driver", "--version"])):
            rust_tools[name]["version"] = run("version-" + name, command).stdout.strip()
        receipt["rust_tools"] = rust_tools
        receipt["tool_identity_limits"] = "selected executable hashes/reported versions; not transitive system-library or wrapper security attestation"
        receipt["ts_runtime_identity_limits"] = "Compact Runtime package.json/dist and resolved Onchain Runtime package files including WASM; other transitive packages are outside this inventory"
        receipt["timeout_process_scope"] = "owned POSIX process group" if os.name == "posix" else "direct child only"
        receipt["ts_runtime_hashes"] = {str(p): digest(p) for p in
            [runtime / "package.json", *(runtime / "dist").rglob("*"), *onchain.parent.rglob("*")] if p.is_file()}
        source = output / "passport-source"
        source.mkdir()
        shutil.copyfile(manifest, source / "source-manifest.json")
        for pin in pins:
            original = SOURCE / pin["path"]
            if digest(original) != pin["sha256"]:
                raise ValueError(f"original Passport source differs: {pin['path']}")
            target = source / pin["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, target)
        generated = output / "generated"
        run("generate", [compiler, "--target", "rust", "--target", "ts", "--feature-zkir-v3", "--skip-zk",
                         source / "src/digital-passport-credential.compact", generated])
        contract = generated / "contract"
        ir = json.loads((contract / "compact-rust-ir.json").read_text())
        coverage = json.loads((ORACLE / "coverage.json").read_text())
        exports = {row["export"] for row in coverage["exports"]}
        if (len(ir["circuits"]) != 89 or ir["stateful_circuits"] or ir["ledger_fields"] or ir["witnesses"]
                or len(exports) != 75 or set(re.findall(r"pub fn ([A-Za-z_][A-Za-z_0-9]*)", (contract / "lib.rs").read_text())) != exports
                or json.loads((contract / "rust-capabilities.json").read_text())["circuits"]):
            raise ValueError("Passport pure export/IR/capability inventory differs")
        receipt["inventory"] = {"internal_pure_circuits": 89, "public_pure_exports": 75, "stateful_exports": 0}
        validate_runtime_bundle(contract, runtime_files)
        receipt["bundled_runtime_hashes"] = runtime_files
        receipt["raw_generated_rust_sha256"] = digest(contract / "lib.rs")
        shutil.copyfile(contract / "lib.rs", output / "raw-generated-lib.rs")
        generated_hashes = {str(p): digest(p) for p in generated.rglob("*") if p.is_file()}
        receipt["formatted_generated_rust_sha256"] = formatted_copy(
            contract / "lib.rs", output / "formatted-generated-lib.rs", run)
        if receipt["formatted_generated_rust_sha256"] != digest(FIXTURE / "current_generated.rs"):
            raise ValueError("complete generated Passport Rust differs from the reviewed fixture")
        receipt["current_profile_artifact_hashes"] = current_profile_generated_binding(
            contract, output / "formatted-generated-lib.rs", receipt["current_profile_source_binding"])
        reviewed_dir = ORACLE / f"ledger9-runtime{ts_package['version']}"
        receipt["reviewed_capture_binding_sha256"] = reviewed_capture_binding(
            reviewed_dir, runtime / "package.json", manifest, contract,
            FIXTURE / "lib.rs", FIXTURE / "generated-rust.json",
            ts_package["version"])
        link = contract / "node_modules/@midnight-ntwrk/compact-runtime"
        link.parent.mkdir(parents=True)
        link.symlink_to(runtime, target_is_directory=True)
        expression = ("const m=await import(" + json.dumps((contract / "index.js").as_uri())
                      + ");process.stdout.write(JSON.stringify(Object.keys(m.pureCircuits).sort()));")
        surface = json.loads(run("typescript-exports", [node, "--input-type=module", "-e", expression]).stdout)
        if surface != sorted(exports):
            raise ValueError("Passport live TypeScript public export inventory differs")
        profile = f"current-{selected_version}-ledger{LEDGER_VERSION}"
        reviewed_profile = f"branch-ledger9-runtime{ts_package['version']}-onchain{ONCHAIN_VERSION}"
        receipt["typescript"] = []
        for family in FAMILIES:
            capture = output / f"{family}.json"
            script = ORACLE / ("capture.mjs" if family == "ts" else f"capture-{family}.mjs")
            command = [node, script, contract / "index.js"]
            if family == "age":
                command.append(ORACLE / "age-inputs.json")
            run(f"typescript-{family}", [*command, profile, capture])
            actual = json.loads(capture.read_text())
            compare_capture(actual, json.loads((ORACLE / f"upstream-{family}-capture.json").read_text()), profile)
            reviewed = json.loads((reviewed_dir / f"branch-{family}-capture.json").read_text())
            compare_capture(reviewed, actual, reviewed_profile)
            receipt["typescript"].append({"family": family, "cases": len(actual.get("rows", [])), "sha256": digest(capture)})
        if not link.is_symlink() or link.resolve() != runtime:
            raise ValueError("Passport TS runtime link changed during execution")
        receipt["typescript_case_count"] = capture_case_count(receipt["typescript"])
        consumer = output / "consumer"
        shutil.copytree(FIXTURE / "oracle", consumer / "oracle")
        (consumer / "tests").mkdir()
        for original in (FIXTURE / "tests").glob("*.rs"):
            if original.name != "provenance.rs":
                shutil.copyfile(original, consumer / "tests" / original.name)
        (consumer / "lib.rs").write_text("pub use passport::{pure_circuits, runtime, types};\n")
        lines = ['[workspace]', '[package]', 'name="compact-rust-vc-passport-adoption-fixture"',
                 'version="0.1.0"', 'edition="2024"', '[lib]', 'path="lib.rs"', '[dependencies]',
                 'passport={package="compact-contract-digital-passport-credential",path="../generated/contract"}',
                 'midnight-compact-runtime={path="../generated/contract/runtime-rs"}',
                 '[dev-dependencies]', 'hex="0.4"', 'serde_json="1"', 'sha2="0.10"', '[features]']
        for name in NEGATIVES:
            lines.append(f"{name}=[]")
        for name in NEGATIVES:
            shutil.copyfile(CONTROLS / f"{name}.rs", consumer / f"{name}.rs")
            lines += ['[[bin]]', f'name="{name}"', f'path="{name}.rs"', f'required-features=["{name}"]']
        consumer_manifest = consumer / "Cargo.toml"
        consumer_manifest.write_text("\n".join(lines) + "\n")
        lock = consumer / "Cargo.lock"
        shutil.copyfile(ROOT / "Cargo.lock", lock)
        metadata = json.loads(run("resolve", ["cargo", "metadata", "--offline", "--format-version", "1", "--manifest-path", consumer_manifest]).stdout)
        qualified = {(p["name"], p["version"], p.get("source")): p.get("checksum") for p in tomllib.loads((ROOT / "Cargo.lock").read_text())["package"]}
        allowed = {consumer_manifest.resolve(), (contract / "Cargo.toml").resolve(),
                   (contract / "runtime-rs/Cargo.toml").resolve(), (contract / "runtime-rs-macros/Cargo.toml").resolve()}
        if not all(path.is_relative_to(output.resolve()) for path in allowed):
            raise ValueError("Passport local manifest escapes isolated SDK")
        receipt["consumer_lock_sha256"] = validate_dependencies(metadata, lock, allowed, qualified, required)
        receipt["current_profile_consumer_SDK_sources"] = current_sdk_metadata_binding(contract, metadata)
        # Clippy on a consumer does not lint its SDK dependency as a selected
        # package. Select that unchanged generated crate independently as well.
        sdk_lock = contract / "Cargo.lock"
        if sdk_lock.exists():
            raise ValueError("unexpected generated Passport SDK lock")
        shutil.copyfile(ROOT / "Cargo.lock", sdk_lock)
        sdk_metadata = json.loads(run("sdk-resolve", ["cargo", "metadata", "--offline", "--format-version", "1", "--manifest-path", contract / "Cargo.toml"]).stdout)
        receipt["sdk_lock_sha256"] = validate_dependencies(sdk_metadata, sdk_lock, allowed, qualified, required)
        receipt["current_profile_generated_SDK_sources"] = current_sdk_metadata_binding(contract, sdk_metadata)
        receipt["sdk_lock_added_by_qualification"] = True
        generated_hashes[str(sdk_lock)] = receipt["sdk_lock_sha256"]
        run("sdk-clippy", ["cargo", "clippy", "--locked", "--offline", "--manifest-path", contract / "Cargo.toml", "--all-targets", "--", "-D", "warnings"])
        receipt["current_profile_artifact_hashes"].update({str(output / name): digest(output / name)
            for name in ("resolve.stdout", "sdk-resolve.stdout")})
        result = run("consumer", ["cargo", "test", "--locked", "--offline", "--manifest-path", consumer_manifest, "--", "--show-output"])
        receipt["adoption_rust_test_methods"] = rust_test_count(result.stdout, 16)
        # Execute the actual documented crate with its original manifest/source.
        # Its archived P1 lock remains historical; follow the guide's current
        # source-lock seeding recipe in this owned copy only.
        guide = output / "guide-consumer"
        (guide / "src").mkdir(parents=True)
        for relative in ("Cargo.toml", "Cargo.lock", "src/lib.rs"):
            shutil.copyfile(GUIDE_PACKAGE / relative, guide / relative)
        shutil.copyfile(guide / "Cargo.lock", output / "historical-guide-Cargo.lock")
        shutil.copyfile(ROOT / "Cargo.lock", guide / "Cargo.lock")
        guide_manifest = guide / "Cargo.toml"
        guide_metadata = json.loads(run("guide-resolve", ["cargo", "metadata", "--offline", "--format-version", "1", "--manifest-path", guide_manifest]).stdout)
        guide_lock = validate_dependencies(guide_metadata, guide / "Cargo.lock",
                                           (allowed - {consumer_manifest.resolve()}) | {guide_manifest.resolve()},
                                           qualified, required)
        guide_result = run("guide-consumer", ["cargo", "test", "--locked", "--offline", "--manifest-path", guide_manifest, "--", "--show-output"])
        guide_count = rust_test_count(guide_result.stdout, 2)
        run("guide-clippy", ["cargo", "clippy", "--locked", "--offline", "--manifest-path", guide_manifest, "--all-targets", "--", "-D", "warnings"])
        if ((guide / "Cargo.toml").read_bytes() != (GUIDE_PACKAGE / "Cargo.toml").read_bytes()
                or (guide / "src/lib.rs").read_bytes() != GUIDE.read_bytes()
                or digest(guide / "Cargo.lock") != guide_lock):
            raise ValueError("documented Passport crate changed during qualification")
        receipt["documented_crate"] = {"manifest_sha256": digest(guide_manifest), "source_sha256": digest(guide / "src/lib.rs"),
            "historical_lock_sha256": digest(output / "historical-guide-Cargo.lock"), "qualified_lock_sha256": guide_lock,
            "lock_policy": "documented qualified source-lock seeding; original historical P1 lock preserved separately", "methods": guide_count}
        receipt["rust_test_methods"] = receipt["adoption_rust_test_methods"] + guide_count
        # Change only an owned oracle copy. The unchanged Rust test must reject it,
        # then execute successfully again after exact-byte restoration.
        control_oracle = consumer / "oracle/upstream-ts-capture.json"
        pristine = control_oracle.read_bytes()
        changed = json.loads(pristine)
        row = next(row for row in changed["rows"] if row["name"] == "claim_root_changed_date")
        row["value"] = ("1" if row["value"][0] == "0" else "0") + row["value"][1:]
        changed_bytes = (json.dumps(changed, indent=2) + "\n").encode()
        (output / "changed-expectation-ts-capture.json").write_bytes(changed_bytes)
        selected_test = ["cargo", "test", "--locked", "--offline", "--manifest-path", consumer_manifest,
                         "--test", "pure_oracle", "constructors_and_hashes_match_independent_ts_capture",
                         "--", "--exact", "--show-output"]
        try:
            control_oracle.write_bytes(changed_bytes)
            refusal = run("changed-expectation", selected_test, success=False)
            if (refusal.returncode != 101 or "test result: FAILED." not in refusal.stdout
                    or "assertion `left == right` failed" not in refusal.stdout
                    or "constructors_and_hashes_match_independent_ts_capture" not in refusal.stdout):
                raise ValueError("changed Passport expectation did not fail the actual consumer assertion")
        finally:
            control_oracle.write_bytes(pristine)
        restored = run("restored-expectation", selected_test)
        rust_test_count(restored.stdout, 1)
        receipt["changed_expectation_control"] = {"rejected": True, "restored_passed": True,
            "original_sha256": hashlib.sha256(pristine).hexdigest(),
            "changed_sha256": hashlib.sha256(changed_bytes).hexdigest(), "row": "claim_root_changed_date",
            "scope": "one existing Rust test rerun against an owned changed oracle, then exact restoration; original authority unchanged"}
        run("clippy", ["cargo", "clippy", "--locked", "--offline", "--manifest-path", consumer_manifest, "--all-targets", "--", "-D", "warnings"])
        receipt["compile_fail"] = {}
        receipt["positive_twins"] = {}
        receipt["current_profile_normal_SDK_units"] = {}
        for name in NEGATIVES:
            path = consumer / f"{name}.rs"
            negative = path.read_text()
            replacement = negative.replace("FixedBytes::<63>::new([0; 63])", "FixedBytes::<64>::new([0; 64])") if name == "wrong_bytes" else negative.replace("rt::FixedBytes::<32>::new([0; 32])", "passport::types::DigitalPassportClaimCommitments::default()")
            if replacement == negative:
                raise ValueError("Passport positive twin source mutation missing")
            try:
                path.write_text(replacement)
                positive = run(name + "-positive", ["cargo", "check", "--locked", "--offline", "--manifest-path", consumer_manifest,
                    "--features", name, "--bin", name, "--message-format=json"])
                units = current_sdk_normal_binding(positive.stdout,
                    receipt["current_profile_generated_SDK_sources"], Path(env["CARGO_TARGET_DIR"]))
                receipt["current_profile_normal_SDK_units"][name] = units
                hashes = {path: sha for unit in units.values() for path, sha in unit["artifact_hashes"].items()}
                hashes[str(output / (name + "-positive.stdout"))] = digest(output / (name + "-positive.stdout"))
                if any(path in receipt["current_profile_artifact_hashes"] and
                       receipt["current_profile_artifact_hashes"][path] != sha for path, sha in hashes.items()):
                    raise ValueError("Passport normal SDK artifact changed across positive controls")
                receipt["current_profile_artifact_hashes"].update(hashes)
            finally:
                path.write_text(negative)
            if digest(path) != digest(CONTROLS / f"{name}.rs"):
                raise ValueError("Passport refusal source restoration differs")
            receipt["positive_twins"][name] = {"passed": True, "restored_sha256": digest(path)}
            process = run(name, ["cargo", "check", "--locked", "--offline", "--manifest-path", consumer_manifest,
                                 "--features", name, "--bin", name, "--message-format=json"], success=False)
            line = next(i for i, text in enumerate(negative.splitlines(), 1) if
                        ("FixedBytes::<63>" in text if name == "wrong_bytes" else "digitalPassportClaimRoot(" in text))
            receipt["compile_fail"][name] = typed_refusal(process, path, line)
        if digest(lock) != receipt["consumer_lock_sha256"]:
            raise ValueError("Passport consumer lock changed during execution")
        current_generated = {str(p): digest(p) for p in generated.rglob("*") if p.is_file() and "node_modules" not in p.parts}
        if current_generated != generated_hashes:
            raise ValueError("Passport generated SDK membership or bytes changed during execution")
        receipt["generated_hashes"] = generated_hashes
        if onchain_runtime_entry(run, node, runtime, "recheck-ts-onchain-runtime") != onchain:
            raise ValueError("Passport TS onchain runtime resolution changed during execution")
        for group in ("source_hashes", "tools", "ts_runtime_hashes", "current_profile_artifact_hashes"):
            for path, expected in receipt[group].items():
                if digest(path) != expected:
                    raise ValueError(f"Passport qualification input changed: {path}")
        if cargo_configuration(env) != receipt["cargo_configuration_sha256"]:
            raise ValueError("Passport Cargo configuration changed during execution")
        require_clean_source(receipt)
        receipt["status"] = "passed"
    except Exception as error:
        receipt["status"] = "failed"
        receipt["error"] = str(error)
        raise
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "receipt": str(output / "receipt.json")}))


if __name__ == "__main__":
    main()
