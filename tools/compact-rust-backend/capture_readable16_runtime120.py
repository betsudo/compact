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

"""Capture the fixed readable16 generation cohort at the 120-source runtime.

This is an unarmed data capture. Matching old Rust/IR/Program goldens does not
qualify SDK packaging, TypeScript execution, proofs, native x86, or application.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import time

import current_extended_sources as readable
import current_readable_raw_runtime_successor as runtime120

ROOT = Path(__file__).resolve().parents[2]
SELECTORS = (
    "COMPACT_CURRENT_READABLE_RAW_EPOCH",
    "COMPACT_EXTENDED_API_SOURCE_EPOCH",
    "COMPACT_EXTENDED_READABLE_SDK_EPOCH",
    "COMPACT_EXTENDED_READABLE_SDK_PROFILE",
    "COMPACT_VECTOR_FAMILY_SOURCE_EPOCH",
    "COMPACT_VECTOR_QUALIFICATION_PROFILE",
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def source_state(compiler, scheme, receipt):
    head, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    need(not git("status", "--porcelain"), "clean capture source required")
    successor = runtime120.validate(runtime120.load_candidate())
    need(successor["sourceCommit"] == head
         and successor["runtimeSourceCount"] == 120
         and successor["contextSourceCount"] == 189
         and successor["qualified"] is False,
         "exact unarmed 69/120 source successor required")
    need(receipt["status"] == "passed"
         and receipt["head"] == head and receipt["tree"] == tree
         and receipt["compactc"] == {"path": str(compiler), "sha256": digest(compiler)}
         and receipt["compactc-scheme"] == {"path": str(scheme), "sha256": digest(scheme)},
         "exact source-bound compiler recipe required")
    need(digest(readable.READABLE_TABLE) == readable.READABLE_TABLE_SHA256,
         "readable16 source table differs")
    return {"head": head, "tree": tree, "successor": successor,
            "compilerSHA256": digest(compiler), "schemeSHA256": digest(scheme),
            "readableTableSHA256": digest(readable.READABLE_TABLE)}


def namespace(root):
    files = {}
    for path in root.rglob("*"):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        need(stat.S_ISREG(info.st_mode) and not path.is_symlink(),
             "ordinary generated member required: " + str(path))
        files[path.relative_to(root).as_posix()] = {
            "bytes": info.st_size, "sha256": digest(path),
            "mode": "100755" if info.st_mode & 0o111 else "100644",
        }
    return dict(sorted(files.items()))


def golden_members(row, actual):
    comparisons = []
    for pair in row["artifacts"]:
        golden_pin = pair["readable"]
        relative = Path(golden_pin["path"]).relative_to(row["root"]).as_posix()
        generated = ("contract/lib.rs" if relative == "lib.raw.rs" else
                     "contract/compact-rust-ir.json" if relative == "source-ir.json" else
                     "contract/" + relative)
        golden = ROOT / golden_pin["path"]
        need(digest(golden) == golden_pin["sha256"]
             and golden.stat().st_size == golden_pin["bytes"],
             "sealed readable golden differs: " + relative)
        observed = actual.get(generated)
        comparisons.append({
            "golden": relative, "generated": generated,
            "expectedSHA256": golden_pin["sha256"],
            "actualSHA256": observed["sha256"] if observed else None,
            "wholeEqual": observed is not None
                          and observed["sha256"] == golden_pin["sha256"]
                          and observed["bytes"] == golden_pin["bytes"],
        })
    need(len(comparisons) == len(row["artifacts"])
         and all(item["wholeEqual"] for item in comparisons),
         "readable16 generated golden differs: " + row["owner"])
    return comparisons


def _capture(compiler, receipt_path, output, tools):
    scheme = compiler.with_name("compactc-scheme")
    receipt = json.loads(receipt_path.read_bytes())
    before = source_state(compiler, scheme, receipt)
    table = readable._readable_rows()
    rows = table["entries"]
    need(len(rows) == 16 and len({row["owner"] for row in rows}) == 16,
         "complete readable16 cohort required")
    report = {"schema": "compact-runtime120-readable16-capture/v1",
              "status": "incomplete", "before": before, "rows": [],
              "controlledEnvironment": dict(sorted(os.environ.items())),
              "controlTools": tools,
              "compilerReceiptSHA256": digest(receipt_path),
              "sdkQualified": False, "proofExecuted": False,
              "nativeLinuxQualified": False, "applicationQualified": False}
    try:
        for row in rows:
            source = ROOT / row["currentSource"]["path"]
            need(digest(source) == row["currentSource"]["sha256"],
                 "current readable source differs")
            generated = output / row["owner"]
            command = [str(compiler), "--target", "rust", "--target", "ts",
                       "--rust-functional-ledger9", "--rust-runtime-root", str(ROOT),
                       "--skip-zk", row["currentSource"]["path"], str(generated)]
            started = time.monotonic()
            try:
                process = subprocess.run(command, cwd=ROOT, capture_output=True,
                                         timeout=300, env=os.environ.copy())
                exit_code, stdout_body, stderr_body = (
                    process.returncode, process.stdout, process.stderr)
            except subprocess.TimeoutExpired as error:
                exit_code, stdout_body, stderr_body = (
                    "TIMEOUT", error.stdout or b"", error.stderr or b"")
            stdout, stderr = output / (row["owner"] + ".stdout"), output / (row["owner"] + ".stderr")
            stdout.write_bytes(stdout_body)
            stderr.write_bytes(stderr_body)
            files = namespace(generated) if generated.exists() else {}
            result = {"owner": row["owner"], "source": row["currentSource"],
                      "command": command, "exit": exit_code,
                      "seconds": time.monotonic() - started,
                      "stdoutSHA256": digest(stdout), "stderrSHA256": digest(stderr),
                      "outputFiles": files}
            report["rows"].append(result)
            need(exit_code == 0, "compiler generation failed: " + row["owner"])
            result["goldenComparisons"] = golden_members(row, files)
        report["after"] = source_state(compiler, scheme, receipt)
        need(report["before"] == report["after"], "capture source/tools changed")
        for result in report["rows"]:
            need(namespace(output / result["owner"]) == result["outputFiles"],
                 "generated output changed during capture")
        report["comparisonCount"] = sum(len(row["goldenComparisons"])
                                        for row in report["rows"])
        need(report["comparisonCount"] == 108, "complete readable16 golden census required")
        report["status"] = "CAPTURE_ONLY_ALL_GOLDENS_EQUAL"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = repr(error)
        raise
    finally:
        with (output / "report.json").open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    return report


def capture(compiler, receipt_path, output):
    need(compiler.is_absolute() and compiler.is_file(), "absolute compiler required")
    scheme = compiler.with_name("compactc-scheme")
    need(scheme.is_file(), "companion Scheme compiler required")
    need(not output.exists() and not output.is_symlink(), "new output directory required")
    need(not output.resolve(strict=False).is_relative_to(ROOT),
         "capture output must be outside source checkout")
    need(not any(name in os.environ for name in SELECTORS),
         "inherited source/output selector refused")
    git_binary = shutil.which("git")
    sha_binary = shutil.which("sha256sum")
    shell_binary = shutil.which("sh")
    need(git_binary is not None and sha_binary is not None and shell_binary is not None,
         "git, sha256sum and shell required for controlled capture")
    git_binary = Path(git_binary).resolve(strict=True)
    sha_binary = Path(sha_binary).resolve(strict=True)
    shell_binary = Path(shell_binary).resolve(strict=True)
    tools = {str(path): digest(path)
             for path in (git_binary, sha_binary, shell_binary)}
    output.mkdir(parents=True)
    home, temporary = output / "control-home", output / "control-tmp"
    home.mkdir()
    temporary.mkdir()
    path = os.pathsep.join(dict.fromkeys((str(git_binary.parent),
                                          str(sha_binary.parent),
                                          str(shell_binary.parent), "/usr/bin", "/bin")))
    need(all(Path(shutil.which(name, path=path)).resolve(strict=True) == expected
             for name, expected in (("git", git_binary),
                                    ("sha256sum", sha_binary), ("sh", shell_binary))),
         "controlled tool search resolves a different executable")
    controlled = {
        "PATH": path, "HOME": str(home), "TMPDIR": str(temporary),
        "LANG": "C", "LC_ALL": "C", "TZ": "UTC",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_OPTIONAL_LOCKS": "0", "COMPACTC_SCHEME": str(scheme),
        "RUSTUP_TOOLCHAIN": "1.99.0",
    }
    inherited = os.environ.copy()
    try:
        os.environ.clear()
        os.environ.update(controlled)
        return _capture(compiler, receipt_path, output, tools)
    except Exception as error:
        (output / "preflight-or-capture-error.txt").write_text(repr(error) + "\n")
        raise
    finally:
        os.environ.clear()
        os.environ.update(inherited)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--compiler-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = capture(args.compiler, args.compiler_receipt, args.output.absolute())
    print(json.dumps({"status": report["status"], "report": str(args.output.absolute() / "report.json")}))


if __name__ == "__main__":
    main()
