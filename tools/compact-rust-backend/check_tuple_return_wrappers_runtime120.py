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

"""Fresh #516 source generation, four Rust routes and ordinary API refusals.

This finite local gate does not generate keys, execute proofs or claim complete
CI acceptance. Generated contracts remain unedited; consumers live separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from current_extended_sources_runtime120 import source as extended_source, inputs as extended_inputs
from current_extended_sources_runtime120 import goldens as extended_goldens, current_environment as extended_environment
from current_extended_sources_runtime120 import readable_sdk_profile as extended_readable_profile
from current_api_auxiliary_sources import source as auxiliary_source, inputs as auxiliary_inputs

from consumer_cargo import with_pinned_patches
import re
import shutil
import subprocess
import time
import tomllib

from check_functional_effects import generated_manifest_snapshot, scheme_compiler

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).with_name("tests") / "tuple_return_wrappers"
SOURCE = ROOT / "examples/rust_backend/tuple_return_wrappers.compact"
NEGATIVES = {"wrong_type": "E0308", "wrong_result": "E0308", "wrong_mixed_result": "E0308", "wrong_fold_vector": "E0308", "double_execute": "E0382"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readable-sdk", action="store_true", help="Select the fixed authenticated readable16 SDK epoch")
    parser.add_argument("--readable-sdk-profile", choices=("runtime120-readable16-v1",), help="Explicit current runtime cohort; requires --readable-sdk")
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--ts-runtime", type=Path, required=True, help="Execute pinned TS parity using this existing package")
    args = parser.parse_args()
    readable_sdk = bool(getattr(args, "readable_sdk", False))
    readable_profile = extended_readable_profile(readable_sdk, getattr(args, "readable_sdk_profile", None))
    selected_source = extended_source(SOURCE)
    output, report_path = args.output.absolute(), args.report.absolute()
    for path in [output, report_path]:
        if path.exists() or path.is_symlink():
            parser.error(f"destination must be absent: {path}")
    compiler = args.compiler.resolve(strict=True)
    environment = dict(os.environ)
    extended_environment(environment, readable_sdk=readable_sdk, readable_profile=readable_profile)
    environment.setdefault("RUSTUP_TOOLCHAIN", "1.99.0")
    scheme = scheme_compiler(compiler, environment)
    environment["COMPACTC_SCHEME"] = str(scheme)
    premises = [selected_source, Path(__file__), ROOT / "Cargo.lock", ROOT / "runtime-rs/Cargo.toml",
                ROOT / "runtime-rs/compatibility.json", ROOT / "runtime-rs-macros/Cargo.toml"]
    premises.extend(extended_inputs(readable_sdk=readable_sdk, readable_profile=readable_profile))
    premises.extend(auxiliary_inputs())
    for directory in [ROOT / "runtime-rs/src", ROOT / "runtime-rs-macros/src",
                      ROOT / "tools/compact-rust-backend/src", FIXTURES]:
        premises.extend(sorted(directory.rglob("*.rs")))
    premises.extend(sorted(FIXTURES.glob("*.compact")))
    premises.extend(sorted(FIXTURES.glob("*.mjs")))
    premises.extend(sorted(FIXTURES.glob("*.json")))
    premises.extend(sorted((ROOT / "compiler").glob("*.ss")))
    premises.extend([ROOT / "runtime/package.json", FIXTURES.parent / "vector_projection/report_libraries.mjs"])
    pins = {str(path.relative_to(ROOT)): digest(path) for path in premises}
    tool_pins = {str(path): digest(path) for path in [compiler, scheme]}
    output.mkdir(parents=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report = {"status": "incomplete", "scope": "Focused #516 source/consumer gate; no proof or full CI acceptance",
              "premises": pins, "tools": tool_pins, "commands": []}
    started = time.monotonic()

    def run(label, command, *, success=True, env=None):
        command = list(map(str, command))
        began = time.monotonic()
        process = subprocess.run(command, cwd=ROOT, env=environment if env is None else env,
                                 capture_output=True, text=True, timeout=300)
        (output / f"{label}.stdout").write_text(process.stdout)
        (output / f"{label}.stderr").write_text(process.stderr)
        report["commands"].append({"label": label, "command": command, "exit_code": process.returncode,
                                   "seconds": time.monotonic() - began})
        if success and process.returncode:
            raise RuntimeError(f"{label} failed; retained stdout/stderr in {output}")
        return process

    try:
        generated = output / "generated"
        run("generate", [compiler, "--target", "rust", "--target", "ts", "--rust-functional-ledger9",
                         "--rust-runtime-root", ROOT, "--skip-zk", selected_source.relative_to(ROOT), generated])
        report["generated"] = generated_manifest_snapshot(generated)
        if readable_sdk:
            golden_root, _ = extended_goldens(selected_source, readable_sdk=True, readable_profile=readable_profile)
            if (generated / "contract/lib.rs").read_bytes() != (golden_root / "lib.raw.rs").read_bytes():
                raise ValueError("readable whole Rust library differs")
        if args.ts_runtime:
            runtime = args.ts_runtime.resolve(strict=True)
            modules = output / "node_modules/@midnight-ntwrk"
            modules.mkdir(parents=True)
            (modules / "compact-runtime").symlink_to(runtime, target_is_directory=True)
            (output / "package.json").write_text('{"type":"module"}\n')
            capture = output / "ts-reference.json"
            version = json.loads((ROOT / "runtime/package.json").read_text())["version"]
            run("typescript", ["node", FIXTURES / "capture.mjs", "--generated", generated / "contract/index.js",
                               "--runtime", runtime, "--version", version, "--output", capture])
            environment["COMPACT_TUPLE_WRAPPERS_TS_REFERENCE"] = str(capture)
            environment["COMPACT_TUPLE_WRAPPERS_CASES"] = str(FIXTURES / "cases.json")
            observations = json.loads(capture.read_text())
            report["typescript"] = {"capture": str(capture), "sha256": digest(capture),
                                    "cases": len(observations["rows"]),
                                    "cost_scope": "Sum of actual TS query calls, including witness-view reads; raw last-query cost retained"}
            # Exercise the actual capture, including its imports and hashing.
            # Injected report names test portability; they are not a Linux run.
            injected = output / "ts-kernel-library-control.json"
            names = ["linux-vdso.so.1", "linux-gate.so.1"]
            capture_command = ["node", "--import", FIXTURES.parent / "vector_projection/report_libraries.mjs",
                               FIXTURES / "capture.mjs", "--generated", generated / "contract/index.js",
                               "--runtime", runtime, "--version", version]
            run("kernel-library-names", [*capture_command, "--output", injected],
                env=dict(environment, COMPACT_VECTOR_REPORT_LIBRARIES=json.dumps(names)))
            if sorted(json.loads(injected.read_text())["node"]["kernelVirtualLibraries"]) != sorted(names):
                raise ValueError("known kernel mapping names were not retained explicitly")
            missing = output / "missing-reported-library.so"
            refused_capture = output / "must-not-capture-missing-library.json"
            if missing.exists():
                raise ValueError("missing-library control premise is not absent")
            refused = run("unknown-library-refusal", [*capture_command, "--output", refused_capture],
                          success=False,
                          env=dict(environment, COMPACT_VECTOR_REPORT_LIBRARIES=json.dumps([str(missing)])))
            if not refused.returncode or "ENOENT" not in refused.stderr or str(missing) not in refused.stderr or refused_capture.exists():
                raise ValueError("unknown missing shared library did not fail before capture publication")
            report["typescript"]["library_report_controls"] = {
                "scope": "actual host capture with injected report names; not Linux qualification",
                "known_kernel_names_retained": names, "unknown_missing_library_refused": True}
        else:
            environment.pop("COMPACT_TUPLE_WRAPPERS_TS_REFERENCE", None)
            report["typescript"] = "NOT RUN; no --ts-runtime selected"
        package = tomllib.loads((generated / "contract/Cargo.toml").read_text())["package"]["name"]
        report["source_refusals"] = {}
        for name, messages in {
            "arity": ["mismatch between actual return type"],
            "narrow": ["cannot cast from type [Uint<16>, Uint<16>] to type [Uint<8>, Uint<8>]"],
            "pure_effect": ["marked pure but is actually impure"],
            "missing_disclose": ["potential witness-value disclosure must be declared but is not"],
        }.items():
            for target in ("rust", "ts"):
                refused = output / f"refused-{name}-{target}"
                process = run(f"{name}-{target}", [compiler, "--target", target, "--skip-zk",
                              (auxiliary_source(FIXTURES / f"{name}.compact") if target == "rust" and name in {"pure_effect", "missing_disclose"}
                               else FIXTURES / f"{name}.compact"), refused], success=False)
                if not process.returncode or not all(m in process.stderr for m in messages) or refused.exists():
                    raise ValueError(f"source {name} did not refuse at its source type/effect boundary")
                report["source_refusals"][f"{name}-{target}"] = messages
        lock = tomllib.loads((ROOT / "Cargo.lock").read_text())
        serde = next(row["version"] for row in lock["package"] if row["name"] == "serde_json")
        consumer = output / "consumer"
        (consumer / "tests").mkdir(parents=True)
        (consumer / "src/bin").mkdir(parents=True)
        (consumer / "src/lib.rs").write_text("")
        shutil.copyfile(FIXTURES / "consumer.rs", consumer / "tests/tuple_wrappers.rs")
        lines = ['[workspace]', '[package]', 'name="tuple-return-wrappers-consumer"', 'version="0.0.0"',
                 'edition="2024"', '[dependencies]',
                 f'wrapper_fixture={{package={json.dumps(package)},path={json.dumps(str(generated / "contract"))}}}',
                 f'serde_json="={serde}"', '[features]']
        lines.extend(f'{name}=[]' for name in NEGATIVES)
        for name in NEGATIVES:
            shutil.copyfile(FIXTURES / f"{name}.rs", consumer / f"src/bin/{name}.rs")
            lines.extend(['[[bin]]', f'name="{name}"', f'path="src/bin/{name}.rs"',
                          f'required-features=["{name}"]'])
        manifest = consumer / "Cargo.toml"
        manifest.write_text(with_pinned_patches("\n".join(lines) + "\n", ROOT))
        shutil.copyfile(ROOT / "Cargo.lock", consumer / "Cargo.lock")
        metadata = json.loads(run("resolve", ["cargo", "metadata", "--offline", "--format-version", "1",
                                               "--manifest-path", manifest]).stdout)
        allowed_local = {manifest.resolve(), (generated / "contract/Cargo.toml").resolve(),
                         (ROOT / "runtime-rs/Cargo.toml").resolve(), (ROOT / "runtime-rs-macros/Cargo.toml").resolve()}
        locked = {(p["name"], p["version"], p.get("source")): p.get("checksum") for p in lock["package"]}
        for item in metadata["packages"]:
            identity = (item["name"], item["version"], item.get("source"))
            if item.get("source") is None:
                if Path(item["manifest_path"]).resolve() not in allowed_local:
                    raise ValueError(f"unexpected local consumer dependency: {identity}")
            elif identity not in locked:
                raise ValueError(f"consumer dependency differs from repository lock: {identity}")
        child_lock = consumer / "Cargo.lock"
        for item in tomllib.loads(child_lock.read_text())["package"]:
            if item.get("source"):
                identity = (item["name"], item["version"], item["source"])
                if identity not in locked or item.get("checksum") != locked[identity]:
                    raise ValueError(f"consumer lock identity/checksum differs: {identity}")
        report["consumer_lock_sha256"] = digest(child_lock)
        result = run("consumer", ["cargo", "test", "--locked", "--offline", "--manifest-path", manifest,
                                   "--test", "tuple_wrappers", "--", "--show-output"]).stdout
        if re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored", result) != [("1", "0", "0")]:
            raise ValueError("unexpected generated-consumer accounting")
        run("consumer-clippy", ["cargo", "clippy", "--locked", "--offline", "--manifest-path", manifest,
                               "--test", "tuple_wrappers", "--", "-D", "warnings"])
        report["rust_consumer_tests"] = 1
        measured = re.findall(r"COMPACT_TUPLE_WRAPPERS (\d+) (\d+) (\d+)", result)
        if measured != [("42", "159", "68")]:
            raise ValueError(f"unexpected measured route accounting: {measured}")
        report["measured"] = {"cases": 42, "routes": 159, "replays": 68}
        if args.ts_runtime:
            report["typescript"]["changed_result_components_rejected"] = []
            for component in range(2):
                changed = json.loads(capture.read_text())
                next(row for row in changed["rows"] if row["id"] == "inferred-0")["output"]["valueAtoms"][component] = [42]
                wrong = output / f"ts-wrong-result-{component}.json"
                wrong.write_text(json.dumps(changed, indent=2) + "\n")
                environment["COMPACT_TUPLE_WRAPPERS_TS_REFERENCE"] = str(wrong)
                rejected = run(f"changed-ts-result-{component}", ["cargo", "test", "--locked", "--offline",
                               "--manifest-path", manifest, "--test", "tuple_wrappers",
                               "all_cases_match_live_ts_across_four_routes", "--", "--exact"],
                               success=False)
                environment["COMPACT_TUPLE_WRAPPERS_TS_REFERENCE"] = str(capture)
                if (not rejected.returncode or
                    not re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored", rejected.stdout) or
                    "tuple TS output mismatch inferred-0 route0" not in rejected.stdout):
                    raise ValueError(f"changed TS component {component} did not fail the actual Rust consumer")
                report["typescript"]["changed_result_components_rejected"].append(component)
        report["compile_fail"] = {}
        for name, expected in NEGATIVES.items():
            process = run(name, ["cargo", "check", "--locked", "--offline", "--manifest-path", manifest,
                                "--bin", name, "--features", name, "--message-format=json"], success=False)
            errors = []
            for line in process.stdout.splitlines():
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if item.get("reason") == "compiler-message" and item["message"]["level"] == "error":
                    errors.append((item["message"].get("code") or {}).get("code"))
            if not process.returncode or not errors or set(errors) != {expected}:
                raise ValueError(f"{name} did not refuse only with {expected}: {errors}")
            report["compile_fail"][name] = errors
        if generated_manifest_snapshot(generated) != report["generated"]:
            raise ValueError("generated assets changed during consumer execution")
        auxiliary_inputs()
        for relative, expected in pins.items():
            if digest(ROOT / relative) != expected:
                raise ValueError(f"source/runtime premise changed: {relative}")
        for tool, expected in tool_pins.items():
            if digest(tool) != expected:
                raise ValueError(f"compiler premise changed: {tool}")
        if digest(child_lock) != report["consumer_lock_sha256"]:
            raise ValueError("consumer lock changed after resolution")
        if args.ts_runtime and digest(capture) != report["typescript"]["sha256"]:
            raise ValueError("TS reference changed during Rust comparison")
        if args.ts_runtime:
            for path, expected in observations["runtime"]["files"].items():
                if digest(path) != expected:
                    raise ValueError(f"TS runtime changed during Rust comparison: {path}")
            node = observations["node"]
            for path, expected in {node["path"]: node["sha256"], **node["sharedLibraries"]}.items():
                if digest(path) != expected:
                    raise ValueError(f"Node tool/library changed: {path}")
        report["status"] = "passed"
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        report["seconds"] = time.monotonic() - started
        with report_path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(json.dumps({"status": report["status"], "rust_consumer_tests": 1,
                      "compile_fail": report["compile_fail"], "report": str(report_path)}))


if __name__ == "__main__":
    main()
