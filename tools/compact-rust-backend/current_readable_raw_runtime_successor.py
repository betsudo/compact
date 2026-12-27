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

"""Source-only candidate for the next RAW runtime cohort.

The sealed v1/v2 RAW output authority remains historical. This module only
checks the exact committed 120-file runtime source successor. It cannot select
RAW outputs, a readable SDK, proofs, or a new qualification epoch.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import current_readable_raw as previous

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "tools/compact-rust-backend/tests/current-readable-raw-v3/source-candidate.json"
MANIFEST_BYTES = 24440
MANIFEST_SHA256 = "dd037e6a878bed0d539217fcc44bb3d3ecbb63dfb348658a80d40f559e9f66d6"
ADDED = ("runtime-rs/src/recording/external_call.rs",
         "runtime-rs/src/transaction/external_call.rs")
CHANGED = ("runtime-rs/src/recording.rs", "runtime-rs/src/transaction.rs")
EXCLUDED = ("RAW_OUTPUT_REUSE", "READABLE_SDK", "VECTOR_PROOFS",
            "SDK_PROOF_VERIFICATION", "FUNDED_APPLICATION", "PUBLIC_ENTRYPOINT",
            "TWO_CONTRACT_FINALIZATION", "NATIVE_LINUX_INTEGRATION")


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def committed(root, revision, path):
    return subprocess.check_output(["git", "-C", str(root), "show", revision + ":" + path])


def committed_mode(root, revision, path):
    row = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-z",
                                   revision, "--", path])
    need(row.count(b"\0") == 1, "single committed runtime source required")
    metadata, name = row[:-1].split(b"\t", 1)
    need(name.decode() == path, "committed runtime source path differs")
    return metadata.split(b" ", 1)[0].decode()


def validate(value, *, root=ROOT, physical=None, git_read=None):
    """Validate the candidate without changing the historical selector."""
    physical = physical or previous._physical_file
    git_read = git_read or committed
    need(type(value) is dict and set(value) == {
        "schema", "status", "compilerSource69",
        "predecessor", "runtimeSourceCount", "contextSourceCount",
        "addedRuntimePaths", "changedRuntimePaths", "runtimePins", "notQualifiedFor",
    }, "exact source-candidate fields required")
    need(value["schema"] == "compact-current-readable-raw-runtime-source-candidate/v1"
         and value["status"] == "SOURCE_ONLY_UNQUALIFIED"
         and value["compilerSource69"] == previous.CURRENT_SOURCE69
         and value["predecessor"] == {
             "path": previous.TABLE.relative_to(root).as_posix(),
             "bytes": previous.TABLE_BYTES, "sha256": previous.TABLE_SHA256,
             "mode": "100644",
         }
         and value["runtimeSourceCount"] == 120
         and value["contextSourceCount"] == 189
         and value["addedRuntimePaths"] == list(ADDED)
         and value["changedRuntimePaths"] == list(CHANGED)
         and value["notQualifiedFor"] == list(EXCLUDED),
         "source-only predecessor/scope differs")
    old = previous._active_view()
    old_runtime = old["familySDK"]["sharedMetadata"]["runtimePins"]
    old_pins = {pin["path"]: pin for pin in old_runtime}
    old_context = {pin["path"]: pin for pin in old["contextPins"]}
    need(len(old_runtime) == len(old_pins) == 118
         and len(old_context) == 187
         and set(old_pins) <= set(old_context)
         and previous._compiler_epoch(old) == previous.CURRENT_SOURCE69,
         "sealed predecessor 69/118 source roster differs")
    pins = value["runtimePins"]
    need(type(pins) is list and len(pins) == 120
         and all(type(pin) is dict and set(pin) == {"path", "bytes", "sha256", "mode"}
                 for pin in pins), "complete 120-runtime pin rows required")
    names = [pin["path"] for pin in pins]
    need(names == sorted(names) and len(set(names)) == 120
         and set(names) == set(old_pins) | set(ADDED),
         "runtime source path roster differs")
    current = {pin["path"]: pin for pin in pins}
    need({name for name in old_pins if current[name] != old_pins[name]} == set(CHANGED)
         and all(current[name]["mode"] == "100644" for name in ADDED)
         and all(current[name]["mode"] == old_pins[name]["mode"] for name in old_pins),
         "only two existing changes and two new runtime sources allowed")
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    compiler = [pin for name, pin in old_context.items() if name not in old_pins]
    need(len(compiler) == 69 and sha(json.dumps(
        [{key: pin[key] for key in ("path", "bytes", "sha256")}
         for pin in sorted(compiler, key=lambda row: row["path"])],
        sort_keys=True, separators=(",", ":")).encode()) == previous.CURRENT_SOURCE69,
        "current compiler69 source roster differs")
    for pin in [*compiler, *pins]:
        name = pin["path"]
        need(type(name) is str and (name not in current or name.startswith(
                 ("runtime-rs/", "runtime-rs-macros/")))
             and not any(part in ("", ".", "..") for part in name.split("/"))
             and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 32 * 1024 * 1024
             and type(pin["sha256"]) is str and len(pin["sha256"]) == 64,
             "ordinary bounded compiler/runtime source pin required")
        body, actual = physical(name)
        need(actual == pin and sha(body) == pin["sha256"]
             and git_read(root, head, name) == body
             and committed_mode(root, head, name) == pin["mode"],
             "live committed compiler/runtime source differs: " + name)
    return {
        "status": value["status"], "sourceCommit": head,
        "compilerSource69": value["compilerSource69"],
        "runtimeSourceCount": 120, "contextSourceCount": 189,
        "addedRuntimePaths": list(ADDED), "changedRuntimePaths": list(CHANGED),
        "qualified": False, "rawOutputsReused": False,
    }


def load_candidate():
    body, actual = previous._physical_file(MANIFEST)
    need(actual == {"path": MANIFEST, "bytes": MANIFEST_BYTES,
                    "sha256": MANIFEST_SHA256, "mode": "100644"}
         and sha(body) == MANIFEST_SHA256,
         "source-only candidate manifest bytes differ")
    return json.loads(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = validate(load_candidate())
    if args.report is not None:
        with args.report.open("x") as output:
            json.dump(result, output, indent=2, sort_keys=True)
            output.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
