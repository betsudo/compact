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

"""Check one signed v3 source's RAW Rust output; grant no SDK or proof result.

Each invocation runs one original captured compiler command and checks all
owner descriptors attached to that source. An exact-head existing Nix compiler
receipt binds the executable. Generated TS, ZKIR, formatted Rust and other
artifacts are deliberately outside this result.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import time

import collection_gate_binding as binding
import current_readable_raw as historical
import current_readable_raw_runtime_view as view
import current_readable_raw_v3_selector as selector


ROOT = Path(__file__).resolve().parents[2]
MARKER = selector.MARKER
CAPTURE_OPTIONS = (
    ("--target", "rust", "--skip-zk"),
    ("--target", "rust", "--rust-require-recording", "--skip-zk"),
    ("--target", "rust", "--target", "ts", "--skip-zk",
     "--rust-runtime-root", "$ROOT", "--rust-functional-ledger9",
     "--rust-require-recording"),
    ("--target", "rust", "--target", "ts", "--skip-zk",
     "--feature-zkir-v3", "--rust-runtime-root", "$ROOT",
     "--rust-functional-ledger9", "--rust-require-recording"),
)
SCOPE = "RAW_OUTPUT_EXPECTATIONS_ONLY"
MAX_LOG = 4 * 1024 * 1024
MAX_FILE = 64 * 1024 * 1024
MAX_OUTPUT = 128 * 1024 * 1024
MAX_FILES = 1024
MIN_FREE = 50 * 1024 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def source_identity():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    require(not git("status", "--porcelain", "--untracked-files=normal"),
            "exact clean source required for RAW observation")
    return git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")


def bound_compiler(receipt_path, head, tree):
    original = Path(receipt_path).absolute()
    require(not original.is_symlink(), "ordinary compiler receipt required")
    path = original.resolve(strict=True)
    require(path.is_file(), "ordinary compiler receipt required")
    receipt = json.loads(path.read_bytes())
    require(receipt.get("head") == head and receipt.get("tree") == tree,
            "stale compiler recipe source identity")
    compiler = Path(receipt["compactc"]["path"]).resolve(strict=True)
    scheme = Path(receipt["compactc-scheme"]["path"]).resolve(strict=True)
    require(compiler.name == "compactc" and scheme.name == "compactc-scheme",
            "one exact compiler package required")
    binding.compiler_recipe(path, compiler, scheme, source_head=head, current_head=head)
    return compiler, {"path": str(path), "sha256": sha(path.read_bytes()),
                      "compilerSHA256": sha(compiler.read_bytes())}


def source_command(source, compiler, generated):
    """Allow only the four original captured no-proof command shapes."""
    argv = source["argv"]
    require(type(argv) is list and len(argv) >= 6 and argv[0] == "$COMPILER"
            and argv[-1] == "$OUTPUT" and tuple(argv[1:-2]) in CAPTURE_OPTIONS,
            "exact no-proof RAW capture command required")
    name = source["sourcePin"]["path"]
    require(argv[-2] in (name, "$ROOT/" + name)
            and source["cwd"] == "$ROOT" and all(type(arg) is str for arg in argv),
            "exact pinned RAW source command required")
    source_path = ROOT / name
    require(source_path.is_file() and not source_path.is_symlink(),
            "ordinary pinned RAW source required")
    tokens = [str(compiler), *[str(ROOT) if part == "$ROOT" else part
                               for part in argv[1:-2]], str(source_path), str(generated)]
    require(tokens[0] == str(compiler) and tokens[-2] == str(source_path)
            and tokens[-1] == str(generated), "closed compiler argv differs")
    return tokens


def _stop_group(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    os.killpg(pgid, signal.SIGTERM)
    until = time.monotonic() + 2
    while time.monotonic() < until:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    os.killpg(pgid, signal.SIGKILL)
    until = time.monotonic() + 2
    while time.monotonic() < until:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    raise ValueError("compiler process group survived termination")


def _output_budget(generated):
    if not generated.exists():
        return 0
    require(stat.S_ISDIR(generated.lstat().st_mode),
            "ordinary compiler output directory required")
    count, total = 0, 0
    for directory, dirs, files in os.walk(generated, followlinks=False):
        for name in (*dirs, *files):
            info = (Path(directory) / name).lstat()
            require(stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode),
                    "compiler produced special or linked output")
            require(not stat.S_ISREG(info.st_mode) or info.st_size <= MAX_FILE,
                    "compiler output file exceeded RAW observation budget")
            count += 1
            total += info.st_size if stat.S_ISREG(info.st_mode) else 0
            require(count <= MAX_FILES and total <= MAX_OUTPUT,
                    "compiler output count or bytes exceeded RAW observation budget")
    return total


def _live_budget(output):
    require((output / "compiler.stdout").stat().st_size <= MAX_LOG
            and (output / "compiler.stderr").stat().st_size <= MAX_LOG,
            "compiler log exceeded RAW observation budget")
    _output_budget(output / "generated")
    require(shutil.disk_usage(ROOT).free >= MIN_FREE,
            "Data free space fell below RAW observation floor")


def invoke_compiler(command, child_env, output):
    def file_limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
    with (output / "compiler.stdout").open("xb") as stdout, \
            (output / "compiler.stderr").open("xb") as stderr:
        process = subprocess.Popen(command, cwd=ROOT, env=child_env,
                                   stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                   start_new_session=True, preexec_fn=file_limit, close_fds=True)
        deadline = time.monotonic() + 300
        failure = cleanup_error = None
        leftover = False
        try:
            while True:
                _live_budget(output)
                remaining = deadline - time.monotonic()
                require(remaining > 0, "captured RAW compiler command timed out")
                try:
                    code = process.wait(timeout=min(0.2, remaining))
                    _live_budget(output)
                    break
                except subprocess.TimeoutExpired:
                    continue
        except BaseException as error:
            failure = error
        finally:
            try:
                leftover = _stop_group(process.pid)
            except BaseException as error:
                cleanup_error = error
            finally:
                try:
                    process.wait(timeout=3)
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
        if failure is not None:
            if cleanup_error is not None:
                failure.add_note("compiler cleanup also failed: " + repr(cleanup_error))
            raise failure
        if cleanup_error is not None:
            raise cleanup_error
    require(not leftover, "compiler left live child processes")
    return code


def run(source_id, compiler_receipt, output):
    require(MARKER not in os.environ, "inherited current RAW marker is forbidden")
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink()
            and output.parent.resolve(strict=True) == output.parent
            and not output.is_relative_to(ROOT), "fresh external output directory required")
    head, tree = source_identity()
    compiler, recipe = bound_compiler(compiler_receipt, head, tree)
    projected = view.validate(view.load_manifest())["table"]
    require(len(projected["owners"]) == selector.SELECTED_OWNER_ROWS
            and len(projected["sources"]) == selector.SELECTED_SOURCE_ROWS,
            "complete signed v3 RAW owner and source census required")
    sources = [row for row in projected["sources"] if row["id"] == source_id]
    require(len(sources) == 1, "one exact v3 RAW source ID required")
    source = sources[0]
    owners = [row for row in projected["owners"] if row["sourceID"] == source_id]
    require(owners, "v3 RAW source has no selected owner")
    for pin in (source["sourcePin"], *source["originalPins"]):
        historical._physical(pin)
    generated = output / "generated"
    command = source_command(source, compiler, generated)
    child_env = dict(os.environ)
    for name in list(child_env):
        if name.startswith("COMPACT_"):
            child_env.pop(name)
    selector.activate(True, os.environ, raw_v3=True)
    try:
        output.mkdir(mode=0o700)
        require(invoke_compiler(command, child_env, output) == 0,
                "captured RAW compiler command failed")
        library = generated / "contract/lib.rs"
        info = library.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_size <= 32 * 1024 * 1024,
                "ordinary bounded generated RAW library required")
        actual = library.read_bytes()
        def stamp(value):
            return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                    value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        require(len(actual) == info.st_size and stamp(library.lstat()) == stamp(info),
                "generated RAW library changed during read")
        require(not (generated / "keys").exists(), "RAW-only command produced keys")
        results = []
        for owner in owners:
            baseline = historical._physical(owner["baseline"])
            if owner["baseline"]["sha256"] == owner["historicalLibrarySHA256"]:
                expected = selector.expected_library(owner["id"], baseline)
                require(actual == expected, "generated RAW library differs: " + owner["id"])
            else:
                expected = selector.expected_artifacts(
                    owner["id"], baseline,
                    {"contract/lib.rs": owner["historicalLibrarySHA256"]})
                require(sha(actual) == expected["contract/lib.rs"],
                        "generated RAW library differs: " + owner["id"])
            results.append({"owner": owner["id"], "baselineSHA256": sha(baseline),
                            "rawSHA256": sha(actual)})
        for pin in (source["sourcePin"], *source["originalPins"]):
            historical._physical(pin)
        require(source_identity() == (head, tree), "RAW source changed during generation")
        authority = {name: historical._physical_file(name)[1] for name in (
            selector.AUTHORITY, selector.SIGNATURE, selector.KEY["path"],
            selector.KEYRING["path"],
            Path(selector.__file__).relative_to(ROOT).as_posix())}
        logs = {name: {"bytes": (output / name).stat().st_size,
                       "sha256": sha((output / name).read_bytes())}
                for name in ("compiler.stdout", "compiler.stderr")}
        report = {"schema": "compact-signed-v3-raw-output-observation/v1",
                  "status": "PASS_RAW_OUTPUT_ONLY", "scope": SCOPE,
                  "head": head, "tree": tree, "sourceID": source_id,
                  "sourcePin": source["sourcePin"], "ownerRows": results,
                  "selectedOwnerRows": len(results), "totalOwnerRows": selector.SELECTED_OWNER_ROWS,
                  "selectedSourceRows": 1, "totalSourceRows": selector.SELECTED_SOURCE_ROWS,
                  "compilerRecipe": recipe, "command": command,
                  "authorityPins": authority, "compilerLogs": logs,
                  "generatedRawBytes": len(actual),
                  "generatedRawSHA256": sha(actual), "qualified": False,
                  "sdkQualified": False, "source430Issued": False,
                  "vectorProofExecuted": False, "nativeLinuxQualified": False}
        (output / "receipt.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        return report
    except BaseException as error:
        if output.is_dir():
            (output / "refusal.json").write_text(json.dumps({
                "schema": "compact-signed-v3-raw-output-refusal/v1",
                "sourceID": source_id, "status": "REFUSED_RAW_OUTPUT_ONLY",
                "errorType": type(error).__name__, "error": str(error),
                "qualified": False}, sort_keys=True, indent=2) + "\n")
        raise
    finally:
        os.environ.pop(MARKER, None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--compiler-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    report = run(args.source_id, args.compiler_receipt, args.output)
    print(json.dumps({"status": report["status"], "sourceID": report["sourceID"],
                      "ownerRows": report["selectedOwnerRows"],
                      "receipt": str(args.output / "receipt.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
