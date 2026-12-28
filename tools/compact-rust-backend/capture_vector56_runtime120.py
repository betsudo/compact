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

"""Capture original Vector56 SDK outputs at an exact runtime120 source head.

This tool produces unarmed Data. It deliberately never calls the signed Vector
SDK selector, which excludes Linux/x86_64. Even equal output bytes do not grant
SDK, proof, source-owner, or native integration qualification.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import time

import capture_readable16_runtime120 as control
import current_readable_raw as physical
import current_vector_family_sources as vector
import current_vector_output_data as stable_data
import current_vector_sdk_successor as sdk_template

ROOT = Path(__file__).resolve().parents[2]
SMOKE_CASES = (
    "direct_stateful_vector_literal_returns/empty",
    "stateful_product_vector_widening/read_only",
)
ROOT_BOUND = sdk_template.ROOT_BOUND
MAX_LOG_BYTES = 2 * 1024 * 1024


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def receipt_stamp(path):
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
         "ordinary single-link compiler receipt required")
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def unchanged_receipt(path, expected_body, expected_stamp):
    need(receipt_stamp(path) == expected_stamp,
         "compiler receipt physical identity changed during capture")
    body = path.read_bytes()
    need(body == expected_body and receipt_stamp(path) == expected_stamp,
         "compiler receipt bytes changed during capture")
    return json.loads(body)


def committed(pin, head):
    path = pin["path"]
    body = subprocess.check_output(["git", "-C", str(ROOT), "show", head + ":" + path])
    need(hashlib.sha256(body).hexdigest() == pin["sha256"]
         and len(body) == pin["bytes"], "committed Vector pin differs: " + path)
    need(physical._physical_file(path)[1] == pin,
         "physical Vector pin differs: " + path)


def case_rows():
    table = vector._rows()
    rows = [*table["entries"], *table["retained"]]
    names = [row["family"] + "/" + row["name"] for row in rows]
    need(len(rows) == len(set(names)) == 56
         and set(names) == {row["family"] + "/" + row["name"]
                            for row in table["goldens"]},
         "complete original Vector56 source/golden roster required")
    need(sum(name == "stateful_product_vector_widening/pure_control"
             for name in names) == 1,
         "one original pure Vector control required")
    return table, rows


def namespace(root):
    files, total = {}, 0
    for path in root.rglob("*"):
        info = path.lstat()
        need(stat.S_ISDIR(info.st_mode) or
             (stat.S_ISREG(info.st_mode) and info.st_nlink == 1),
             "ordinary single-link generated member required")
        if stat.S_ISDIR(info.st_mode):
            continue
        need(info.st_size <= 16 * 1024 * 1024,
             "oversized generated Vector member")
        total += info.st_size
        need(total <= 128 * 1024 * 1024, "oversized generated Vector tree")
        files[path.relative_to(root).as_posix()] = {
            "bytes": info.st_size, "sha256": digest(path),
            "mode": "100755" if info.st_mode & 0o111 else "100644",
        }
    return dict(sorted(files.items()))


def stable_projection(group, generated, view, current):
    """Data-only ordinary-member comparison with one shared source preflight."""
    label = group["family"] + "/" + group["name"]
    source = next(row for row in view["entries"] if row["id"] == label)
    source_pin = current.get("current", current.get("source"))
    need(source["current"] == source_pin, "Vector source/Data view differs")
    raw = stable_data._pin(source["currentRaw"])
    rows = {row["relative"]: row["pin"] for row in group["currentSdkFiles"]}
    roots = {row["relative"]: row["pin"] for row in group["currentRootBoundFiles"]}
    need(len(rows) == len(group["currentSdkFiles"])
         and set(roots) == set(ROOT_BOUND)
         and not set(rows) & set(roots), "complete Vector member roster required")
    expected = {relative: stable_data._pin(pin) for relative, pin in rows.items()}
    need(hashlib.sha256(expected["contract/lib.rs"]).hexdigest()
         == group["currentGeneratedRust"]["sha256"],
         "retained Vector Rust golden differs")
    expected["contract/lib.rs"] = raw
    old_info = expected["compiler/contract-info.json"]
    need(old_info.count(stable_data._METADATA_VERSION_OLD) == 1,
         "one Vector compiler metadata version required")
    expected["compiler/contract-info.json"] = old_info.replace(
        stable_data._METADATA_VERSION_OLD,
        stable_data._METADATA_VERSION_NEW, 1)
    expected["compiler/rust-compatibility.json"] = stable_data._pin(
        stable_data.runtime_data.METADATA["shared-source"])
    need(hashlib.sha256(expected["contract/compact-rust-ir.json"]).hexdigest()
         == group["currentIR"]["sha256"], "Vector IR golden differs")
    programs = {"contract/checked-programs/" + Path(pin["path"]).name: pin
                for pin in group["currentPrograms"]}
    need({name for name in rows if name.startswith("contract/checked-programs/")}
         == set(programs), "complete Vector Program roster required")
    for relative, pin in programs.items():
        need(hashlib.sha256(expected[relative]).hexdigest() == pin["sha256"],
             "Vector Program golden differs")
    observed = namespace(generated)
    need(set(observed) == set(rows) | set(roots),
         "complete generated Vector namespace differs")
    comparisons = {relative: {
        "expectedSHA256": hashlib.sha256(body).hexdigest(),
        "actualSHA256": observed[relative]["sha256"],
        "wholeEqual": observed[relative]["bytes"] == len(body)
                      and observed[relative]["sha256"] == hashlib.sha256(body).hexdigest(),
    } for relative, body in sorted(expected.items())}
    return {"schema": "compact-runtime120-vector-stable-data/v1",
            "status": "STABLE_MEMBERS_MATCH_UNQUALIFIED_DATA" if
                      all(row["wholeEqual"] for row in comparisons.values())
                      else "STABLE_MEMBERS_DIFFER_UNQUALIFIED_DATA",
            "case": label, "members": comparisons,
            "stableMembersMatched": sum(row["wholeEqual"] for row in comparisons.values()),
            "qualified": False, "sdkQualified": False, "proofExecuted": False}


def root_projection(group, generated, patch):
    """Compare the three root-dependent roles as Data, without SDK admission."""
    roots = {row["relative"]: row["pin"]
             for row in group["currentRootBoundFiles"]}
    need(set(roots) == set(ROOT_BOUND), "three Vector root roles required")
    for pin in roots.values():
        need(physical._physical_file(pin["path"])[1] == pin,
             "captured Vector root template differs")
    files = {relative: (generated / relative).read_bytes()
             for relative in namespace(generated)}
    expected = {
        "contract/Cargo.toml": sdk_template._cargo(
            (ROOT / roots["contract/Cargo.toml"]["path"]).read_bytes(), patch),
        "contract/index.js.map": sdk_template._map(
            (ROOT / roots["contract/index.js.map"]["path"]).read_bytes()),
    }
    expected["compiler/contract-manifest.json"] = sdk_template._manifest(
        (ROOT / roots["compiler/contract-manifest.json"]["path"]).read_bytes(),
        {relative: (body,) for relative, body in files.items()})
    return {relative: {
        "expectedSHA256": hashlib.sha256(body).hexdigest(),
        "actualSHA256": hashlib.sha256(files[relative]).hexdigest(),
        "wholeEqual": files[relative] == body,
    } for relative, body in sorted(expected.items())}


def controlled_environment(output, scheme):
    tools = {}
    for name in ("git", "sha256sum", "sh"):
        executable = shutil.which(name)
        need(executable is not None, "missing controlled tool: " + name)
        path = Path(executable).resolve(strict=True)
        tools[name] = {"path": str(path), "sha256": digest(path)}
    home, temporary = output / "control-home", output / "control-tmp"
    home.mkdir()
    temporary.mkdir()
    search = os.pathsep.join(dict.fromkeys(
        [str(Path(row["path"]).parent) for row in tools.values()] + ["/usr/bin", "/bin"]))
    for name, row in tools.items():
        found = shutil.which(name, path=search)
        need(found is not None and Path(found).resolve(strict=True) == Path(row["path"]),
             "controlled tool resolution differs: " + name)
    return {
        "PATH": search, "HOME": str(home), "TMPDIR": str(temporary),
        "LANG": "C", "LC_ALL": "C", "TZ": "UTC",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_OPTIONAL_LOCKS": "0", "COMPACTC_SCHEME": str(scheme),
        "RUSTUP_TOOLCHAIN": "1.99.0",
    }, tools


def capture(compiler, receipt_path, output, smoke=False):
    need(compiler.is_absolute() and compiler.is_file(), "absolute compiler required")
    scheme = compiler.with_name("compactc-scheme")
    need(scheme.is_file(), "companion Scheme compiler required")
    need(not output.exists() and not output.is_symlink(), "new output required")
    need(not output.resolve(strict=False).is_relative_to(ROOT),
         "capture output must be outside source checkout")
    need(not any(name in os.environ for name in control.SELECTORS),
         "inherited source/output selector refused")
    output.mkdir(parents=True)
    inherited = os.environ.copy()
    report = {
        "schema": "compact-runtime120-vector56-capture/v1",
        "status": "incomplete", "mode": "two-case-smoke" if smoke else "full-56",
        "platform": platform.system() + "/" + platform.machine(),
        "compilerReceiptSHA256": None,
        "controlTools": {}, "controlledEnvironment": {},
        "rows": [], "sdkQualified": False, "proofExecuted": False,
        "nativeLinuxQualified": False, "applicationQualified": False,
    }
    try:
        receipt_before = receipt_stamp(receipt_path)
        receipt_body = receipt_path.read_bytes()
        need(receipt_stamp(receipt_path) == receipt_before,
             "compiler receipt changed during initial read")
        report["compilerReceiptSHA256"] = hashlib.sha256(receipt_body).hexdigest()
        controlled, tools = controlled_environment(output, scheme)
        report["controlTools"] = tools
        report["controlledEnvironment"] = controlled
        os.environ.clear()
        os.environ.update(controlled)
        receipt = json.loads(receipt_body)
        before = control.source_state(compiler, scheme, receipt)
        table, rows = case_rows()
        head = before["head"]
        need(physical._physical_file(str(vector.TABLE.relative_to(ROOT)))[1]["sha256"]
             == vector.TABLE_SHA256, "Vector56 table differs")
        for row in rows:
            for name in ("original", "current", "source"):
                if name in row:
                    committed(row[name], head)
        report["before"] = before
        report["vectorTableSHA256"] = vector.TABLE_SHA256
        view_result = sdk_template.runtime_view.validate(
            sdk_template.runtime_view.load_manifest())
        need(view_result["status"] == "UNARMED_DATA_REVIEWED"
             and view_result["qualified"] is False,
             "unarmed Vector Data view required")
        family_view = view_result["table"]["familySDK"]
        need(len(family_view["entries"]) == 56,
             "complete reviewed Vector56 Data view required")
        selected = [row for row in rows
                    if not smoke or row["family"] + "/" + row["name"] in SMOKE_CASES]
        need(len(selected) == (2 if smoke else 56), "selected Vector case count differs")
        goldens = {(row["family"], row["name"]): row for row in table["goldens"]}
        for row in selected:
            label = row["family"] + "/" + row["name"]
            source = row.get("current", row.get("source"))["path"]
            generated = output / row["family"] / row["name"]
            pure = label == "stateful_product_vector_widening/pure_control"
            command = [str(compiler), "--target", "rust", "--target", "ts",
                       "--skip-zk", "--feature-zkir-v3", "--rust-runtime-root", str(ROOT)]
            if not pure:
                command += ["--rust-functional-ledger9", "--rust-require-recording"]
            command += [source, str(generated)]
            generated.parent.mkdir(parents=True, exist_ok=True)
            started = time.monotonic()
            try:
                process = subprocess.run(command, cwd=ROOT, capture_output=True,
                                         timeout=300, env=controlled)
                code, out, err = process.returncode, process.stdout, process.stderr
            except subprocess.TimeoutExpired as error:
                code, out, err = "TIMEOUT", error.stdout or b"", error.stderr or b""
            stdout = generated.parent / (row["name"] + ".stdout")
            stderr = generated.parent / (row["name"] + ".stderr")
            stdout.write_bytes(out[:MAX_LOG_BYTES])
            stderr.write_bytes(err[:MAX_LOG_BYTES])
            result = {"case": label, "source": source, "profile": "pure" if pure else "recording",
                      "command": command, "exit": code, "seconds": time.monotonic()-started,
                      "stdoutSHA256": hashlib.sha256(out).hexdigest(),
                      "stderrSHA256": hashlib.sha256(err).hexdigest(),
                      "stdoutBytes": len(out), "stderrBytes": len(err),
                      "stdoutCapturedBytes": stdout.stat().st_size,
                      "stderrCapturedBytes": stderr.stat().st_size,
                      "stdoutTruncated": len(out) > MAX_LOG_BYTES,
                      "stderrTruncated": len(err) > MAX_LOG_BYTES}
            report["rows"].append(result)
            need(len(out) <= MAX_LOG_BYTES and len(err) <= MAX_LOG_BYTES,
                 "Vector compiler log exceeds bound: " + label)
            need(code == 0, "Vector generation failed: " + label)
            result["outputFiles"] = namespace(generated)
            try:
                result["stableComparison"] = stable_projection(
                    goldens[(row["family"], row["name"])], generated,
                    family_view, row)
                result["rootProjection"] = root_projection(
                    goldens[(row["family"], row["name"])], generated,
                    family_view["cargoPatch"])
                need(result["stableComparison"]["status"] ==
                     "STABLE_MEMBERS_MATCH_UNQUALIFIED_DATA",
                     "stable Vector members differ")
                need(all(item["wholeEqual"] for item in result["rootProjection"].values()),
                     "root projection differs")
            except Exception as error:
                result["comparisonError"] = repr(error)
        after_receipt = unchanged_receipt(
            receipt_path, receipt_body, receipt_before)
        report["after"] = control.source_state(compiler, scheme, after_receipt)
        need(report["before"] == report["after"], "capture source/tools changed")
        for row in report["rows"]:
            family, name = row["case"].split("/", 1)
            need(namespace(output / family / name) == row["outputFiles"],
                 "Vector output changed during capture: " + row["case"])
        report["stableMembersMatched"] = sum(
            row.get("stableComparison", {}).get("stableMembersMatched", 0)
            for row in report["rows"])
        report["rootBoundMembersMatched"] = sum(
            sum(item["wholeEqual"] for item in row.get("rootProjection", {}).values())
            for row in report["rows"])
        need(all("comparisonError" not in row for row in report["rows"]),
             "Vector output comparison differs; see retained report")
        if not smoke:
            need(report["stableMembersMatched"] == 565
                 and report["rootBoundMembersMatched"] == 168,
                 "complete Vector56 stable/root-bound comparison census required")
        report["status"] = "CAPTURE_ONLY_SMOKE_MATCH" if smoke else "CAPTURE_ONLY_VECTOR56_EQUAL"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = repr(error)
        raise
    finally:
        os.environ.clear()
        os.environ.update(inherited)
        with (output / "report.json").open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--compiler-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--smoke-two", action="store_true")
    args = parser.parse_args()
    report = capture(args.compiler, args.compiler_receipt, args.output.absolute(),
                     smoke=args.smoke_two)
    print(json.dumps({"status": report["status"], "report": str(args.output.absolute() / "report.json")}))


if __name__ == "__main__":
    main()
