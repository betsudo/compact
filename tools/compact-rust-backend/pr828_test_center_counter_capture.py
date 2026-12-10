#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# 	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Capture the exact test-center Counter raw Rust, IR, and ZKIR publication.

Source-only until staged, independently reviewed and dispatched. This does not
run Cargo, prove circuits, or update the checked-in positional baseline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import time
import tomllib

SOURCE_HEAD = "2ab6c94a42e2668f45dddafdf9876d48605fbbe1"
SOURCE_HASHES = {
    "increment": ("test-center/test-contracts/counter.compact", "b29ea6b55f0c49fac6ababaf4ddc77f7a8a450aee38a9ee0ca871213fa5a9f61",
                  ("--target", "rust", "--rust-require-recording")),
}
PIN_FILE = "tools/compact-rust-proof-smoke/src/test_center_counter.rs"
PIN_FILE_SHA256 = "177dc210ffebf989217138ac41b0dc40d148585b32c6394ea10005add06b7117"
PINNED = {
    "contract/compact-rust-ir.json": "0a649c2ab82955c45e0d75640732246c839b75fb4c4a7c85b1d827c64197a4e6",
    "contract/lib.rs": "796517c4f63d33370cb41a3ea60d8120387767b9cea454151a1ee73872eda627",
    "zkir/increment.zkir": "56ab0643bca927981a73605c349d8f6c437019136007ad59dcf8e929a57b7923",
}
CHECKER_SHA256 = "e3b07629d262dee6212fe3fd400e8eaf27599f2a716a41fe81e31d88ce59c76a"
ROOT_LOCK_SHA256 = "3896eb2c06d7ce6fe118958ec9c8ec52ecf63bcea5a0bdf6fd004a5476f9b899"
BASE_CRYPTO_REV = "1791bde2615462be3674a6f0e66d2346355a777e"


def sha(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"regular file required: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tool_sha(path: Path) -> tuple[str, str]:
    target = path.resolve(strict=True)
    if not str(target).startswith("/nix/store/") or not os.access(path, os.X_OK):
        raise ValueError(f"authenticated Nix executable required: {path}")
    return str(target), sha(target)


def inventory(root: Path) -> dict[str, str]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"regular output directory required: {root}")
    rows = {}
    total = 0
    for path in sorted(root.rglob("*")):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f"nonregular generated entry: {path}")
        if path.stat().st_size > 16 * 1024**2:
            raise ValueError(f"generated file exceeds 16 MiB retention ceiling: {path}")
        total += path.stat().st_size
        if total > 64 * 1024**2:
            raise ValueError("generated publication exceeds 64 MiB retention ceiling")
        rows[path.relative_to(root).as_posix()] = sha(path)
    return rows


def run_bounded(command: list[str], cwd: Path, label: str, receipt: dict, output: Path) -> None:
    stdout, stderr = output / f"{label}.stdout", output / f"{label}.stderr"
    row = {"label": label, "command": command, "stdout": str(stdout), "stderr": str(stderr)}
    receipt["commands"].append(row)
    streams = {name: {"seen": 0, "kept": 0, "hash": hashlib.sha256(), "truncated": False, "complete": False}
               for name in ("stdout", "stderr")}
    cap = 8 * 1024**2
    start = time.monotonic()
    reason = None
    with stdout.open("xb") as out, stderr.open("xb") as err:
        try:
            process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, start_new_session=True)
        except BaseException as error:
            row["spawn_error"] = repr(error)
            raise
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ, ("stdout", out))
        selector.register(process.stderr, selectors.EVENT_READ, ("stderr", err))
        killed_at = None

        def stop(why: str) -> None:
            nonlocal reason, killed_at
            if reason is None:
                reason, killed_at = why, time.monotonic()
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

        try:
            while selector.get_map():
                if time.monotonic() - start > 300:
                    stop("wall_timeout_300_seconds")
                if killed_at is not None and time.monotonic() - killed_at > 10:
                    break
                for key, _ in selector.select(timeout=0.25):
                    name, file = key.data
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    state = streams[name]
                    if not chunk:
                        state["complete"] = True
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                        continue
                    state["seen"] += len(chunk)
                    state["hash"].update(chunk)
                    kept = chunk[:max(0, cap - state["kept"])]
                    if kept:
                        file.write(kept)
                        state["kept"] += len(kept)
                    if len(kept) != len(chunk):
                        state["truncated"] = True
                        stop(f"{name}_exceeded_8_mib")
        finally:
            for key in list(selector.get_map().values()):
                selector.unregister(key.fileobj)
                key.fileobj.close()
            selector.close()
            if process.poll() is None:
                stop(reason or "pipe_drain_incomplete")
            try:
                exit_code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                stop(reason or "process_unreaped")
                exit_code = process.wait(timeout=5)
    row.update(exit_code=exit_code, stop_reason=reason, elapsed_seconds=round(time.monotonic() - start, 3))
    for name, path in (("stdout", stdout), ("stderr", stderr)):
        state = streams[name]
        row[name + "_stream"] = {"observed_bytes": state["seen"], "retained_bytes": state["kept"],
                                 "observed_sha256": state["hash"].hexdigest(),
                                 "retained_sha256": sha(path), "truncated": state["truncated"],
                                 "complete": state["complete"]}
    if reason or exit_code or any(s["truncated"] or not s["complete"] for s in streams.values()):
        raise RuntimeError(f"{label} failed, exceeded log cap, timed out, or left output incomplete")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--diagnostic-head", required=True)
    args = parser.parse_args()
    root, compiler = args.root.resolve(strict=True), args.compiler.absolute()
    scratch, output = args.scratch.absolute(), args.output.absolute()
    if not __debug__ or any(path.exists() or path.is_symlink() for path in (scratch, output)):
        parser.error("nonoptimized Python and absent scratch/evidence directories required")
    output.mkdir(mode=0o700)
    scratch.mkdir(mode=0o700)
    receipt = {"schema": "pr828-test-center-counter-capture/v1", "status": "INCOMPLETE",
               "source_head": SOURCE_HEAD, "diagnostic_head": args.diagnostic_head,
               "scope": "one complete raw test-center Counter publication; no proof or application",
               "commands": [], "cases": {}}
    began = time.monotonic()
    try:
        head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain",
                                         "--untracked-files=no"], text=True).strip()
        if head != SOURCE_HEAD or dirty:
            raise ValueError("exact clean source checkout required")
        for path, digest in ((root / PIN_FILE, PIN_FILE_SHA256),
                             (root / "tools/compact-rust-backend/check_compactc_target.py", CHECKER_SHA256),
                             (root / "Cargo.lock", ROOT_LOCK_SHA256)):
            if sha(path) != digest:
                raise ValueError(f"exact source premise changed: {path}")
        lock = tomllib.loads((root / "Cargo.lock").read_text())
        base_crypto = [p for p in lock["package"] if p["name"] == "midnight-base-crypto"]
        if (len(base_crypto) != 1 or BASE_CRYPTO_REV not in base_crypto[0].get("source", "")
                or "sha2 0.11.1" not in base_crypto[0]["dependencies"]):
            raise ValueError("locked base-crypto SHA-256 premise changed")
        pin_source = (root / PIN_FILE).read_text()
        if any(value not in pin_source for value in PINNED.values()):
            raise ValueError("test-center Counter pinned product digest changed")
        if not compiler.is_file() or compiler.name != "compactc":
            raise ValueError("imported compactc required")
        receipt["compiler_resolved_path"], receipt["compiler_sha256"] = tool_sha(compiler)
        receipt["scheme_resolved_path"], receipt["scheme_sha256"] = tool_sha(
            compiler.parent / "compactc-scheme")
        receipt["diagnostic_script_sha256"] = sha(Path(__file__))
        receipt["pin_file_sha256"] = PIN_FILE_SHA256
        receipt["root_lock_sha256"] = ROOT_LOCK_SHA256
        receipt["hash_algorithm"] = "SHA-256 of exact raw file bytes; locked base-crypto persistent_hash uses Sha256::digest"
        sys.path.insert(0, str(root / "tools/compact-rust-backend"))
        from check_functional_effects import generated_manifest_snapshot
        for name, (source_rel, source_digest, flags) in SOURCE_HASHES.items():
            row = {"source": source_rel, "source_sha256": source_digest,
                   "flags": list(flags), "status": "INCOMPLETE"}
            receipt["cases"][name] = row
            try:
                source = root / source_rel
                if sha(source) != source_digest:
                    raise ValueError("original source bytes changed")
                raw = scratch / name
                command = [str(compiler), *flags, str(source), str(raw)]
                run_bounded(command, root, name, receipt, output)
                assets = generated_manifest_snapshot(raw)
                pre_map = inventory(raw)
                expected_paths = tuple(PINNED)
                retained = output / "files" / name
                retained.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(raw, retained, symlinks=False)
                if inventory(retained) != pre_map:
                    raise ValueError("retained complete raw publication differs")
                for relative in expected_paths:
                    source_file = raw / relative
                    destination = retained / relative
                    actual = sha(source_file)
                    if sha(destination) != actual:
                        raise ValueError("retained raw byte copy differs")
                    row.setdefault("products", {})[relative] = {
                        "expected_sha256": PINNED[relative], "actual_sha256": actual,
                        "match": actual == PINNED[relative],
                        "bytes": source_file.stat().st_size, "retained": str(destination)}
                if inventory(raw) != pre_map or generated_manifest_snapshot(raw) != assets:
                    raise ValueError("generated publication changed during retention")
                row["authenticated_assets"] = assets
                row["complete_raw_files_sha256"] = pre_map
                row["retained_complete_raw_publication"] = str(retained)
                ir_and_zkir = ("contract/compact-rust-ir.json", f"zkir/{name}.zkir")
                row["status"] = ("PASS_IR_ZKIR_PINNED_LIB_CAPTURED" if all(
                    row["products"][key]["match"] for key in ir_and_zkir)
                    else "FAIL_IR_OR_ZKIR_PIN_DRIFT")
            except BaseException as error:
                row["status"] = "FAIL_OR_INCOMPLETE"
                row["error"] = repr(error)
        if (subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() != SOURCE_HEAD
                or subprocess.check_output(["git", "-C", str(root), "status", "--porcelain",
                                           "--untracked-files=no"], text=True).strip()
                or tool_sha(compiler) != (receipt["compiler_resolved_path"], receipt["compiler_sha256"])
                or tool_sha(compiler.parent / "compactc-scheme") !=
                    (receipt["scheme_resolved_path"], receipt["scheme_sha256"])):
            raise ValueError("source or imported compiler changed during capture")
        if all(row["status"] == "PASS_IR_ZKIR_PINNED_LIB_CAPTURED" for row in receipt["cases"].values()):
            receipt["status"] = "PASS_COUNTER_RAW_CAPTURED_IR_ZKIR_PINNED"
        else:
            receipt["status"] = "FAIL_OR_INCOMPLETE"
            raise RuntimeError("at least one generation or IR/ZKIR pin failed")
    except BaseException as error:
        receipt["status"] = "FAIL_OR_INCOMPLETE"
        receipt["error"] = repr(error)
        raise
    finally:
        receipt["elapsed_seconds"] = round(time.monotonic() - began, 3)
        path = output / "capture.json"
        with path.open("x") as stream:
            json.dump(receipt, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps({"status": receipt["status"], "receipt": str(path),
                          "sha256": sha(path)}))


if __name__ == "__main__":
    main()
