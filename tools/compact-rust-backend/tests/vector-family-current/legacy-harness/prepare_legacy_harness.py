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
"""Derive finite private legacy harnesses from exact real production source."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess

DATA_SHA256 = "7cbd29f7fae2067d45665ca84b81071f76cceac43738c1b13e5d8e01b5254128"
sha = lambda b: hashlib.sha256(b).hexdigest()


def physical_file(path):
    if path.is_symlink() or not path.is_file() or path.resolve(strict=True) != path:
        raise ValueError("physical canonical source required: " + str(path))
    return path.read_bytes()


def derive(original, spec):
    if sha(original) != spec["wholeSourceSHA256"]:
        raise ValueError("real whole production source changed: " + spec["source"])
    text = original.decode()
    suffix = ""
    if spec["kind"] == "bridge":
        marker = "\n#[cfg(test)]\nmod tests {"
        if text.count(marker) != 1:
            raise ValueError("exact public production/test boundary required")
        prefix, suffix = text.split(marker, 1)
        suffix = marker + suffix
        text = prefix + "\n"
    if sha(text.encode()) != spec["productionPrefixSHA256"]:
        raise ValueError("production prefix changed")
    chunks = []
    position = 0
    for edit in spec["edits"]:
        if not (position <= edit["start"] <= edit["end"] <= len(text)) or text[edit["start"]:edit["end"]] != edit["old"]:
            raise ValueError("exact finite derivation premise changed")
        chunks.extend((text[position:edit["start"]], edit["new"]))
        position = edit["end"]
    chunks.append(text[position:])
    template = "".join(chunks)
    if sha(template.encode()) != spec["templateSHA256"]:
        raise ValueError("derived template changed")
    reverse = []
    position = offset = 0
    for edit in spec["edits"]:
        start = edit["start"] + offset
        end = start + len(edit["new"])
        if template[start:end] != edit["new"]:
            raise ValueError("whole inverse premise changed")
        reverse.extend((template[position:start], edit["old"]))
        position = end
        offset += len(edit["new"]) - (edit["end"] - edit["start"])
    reverse.append(template[position:])
    restored = "".join(reverse)
    if restored != text:
        raise ValueError("whole byte inverse failed")
    reconstructed = restored[:-1] + suffix if spec["kind"] == "bridge" else restored
    if reconstructed.encode() != original:
        raise ValueError("whole public source/tests reconstruction failed")
    return template


def main():
    if not __debug__:
        raise ValueError("qualification preparation requires assertions enabled")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-root", required=True, type=Path)
    ap.add_argument("--expected-head", required=True)
    ap.add_argument("--expected-tree", required=True)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--current-tool-context-v3", action="store_true")
    args = ap.parse_args()
    root = args.source_root.absolute()
    output = args.output.absolute()
    if root.resolve(strict=True) != root or output.exists() or output.is_symlink() or output.parent.resolve(strict=True) != output.parent:
        raise ValueError("physical source and new exclusive private output required")
    if output.is_relative_to(root):
        prefix = root / "target/current-vector-qualification"
        relative = output.relative_to(prefix) if output.is_relative_to(prefix) else None
        if (not args.current_tool_context_v3 or relative is None or len(relative.parts) != 2
                or relative.parts[-1] != "harness"
                or subprocess.run(["git", "-C", str(root), "check-ignore", "-q", str(output)]).returncode != 0):
            raise ValueError("only explicit v3 ignored target invocation/harness may be inside source")
    git = lambda *a: subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), *a], text=True).strip()
    if git("rev-parse", "HEAD") != args.expected_head or git("rev-parse", "HEAD^{tree}") != args.expected_tree or git("status", "--porcelain"):
        raise ValueError("actual bound clean source HEAD/tree required")
    data_path = Path(__file__).resolve().with_name("derivation.json")
    body = physical_file(data_path)
    if sha(body) != DATA_SHA256:
        raise ValueError("fixed derivation data changed")
    data = json.loads(body)
    if data["schema"] != "finite-source-derived-legacy-vector-harness/v1" or len(data["specs"]) != 3 or len(data["scope"]["entries"]) != 76:
        raise ValueError("complete finite legacy harness required")
    prepared = {}
    receipts = []
    for spec in data["specs"]:
        actual = physical_file(root / spec["source"])
        original = actual
        inverse = data["currentRoutingInverse"].get(spec["source"])
        if inverse is not None:
            if sha(actual) != inverse["currentSHA256"]:
                raise ValueError("current owner routing differs from exact inverse authority")
            text = actual.decode()
            for edit in reversed(inverse["edits"]):
                if text[edit["start"]:edit["end"]] != edit["old"]:
                    raise ValueError("current-routing inverse premise differs")
                text = text[:edit["start"]] + edit["new"] + text[edit["end"]:]
            original = text.encode()
            if sha(original) != inverse["canonicalSHA256"]:
                raise ValueError("canonical whole original owner inverse differs")
        template = derive(original, spec)
        text = template.replace("@@BIN_SUPPORT@@", str(root / "tools/compact-rust-backend/src/bin_support").replace("\\", "\\\\").replace('"', '\\"'))
        text = text.replace("@@ROOT_PY@@", repr(str(root))).replace("@@PYROOT_PY@@", repr(str(root / "tools/compact-rust-backend")))
        if "@@" in text:
            raise ValueError("unexpanded private harness path")
        if spec["kind"] == "owner":
            ast.parse(text)
        prepared[spec["output"]] = text.encode()
        receipts.append({"source": spec["source"], "wholeSHA256": sha(original), "templateSHA256": sha(template.encode()), "output": spec["output"], "materializedSHA256": sha(text.encode()), "wholeInverseExact": True, "actualOwnerSHA256": sha(actual), "currentRoutingInverseExact": inverse is not None})
    scope = data["materializedScopeBytes"].encode()
    if sha(scope) != data["scopeSHA256"] or json.loads(scope) != data["scope"]:
        raise ValueError("fixed76 scope changed")
    # Every original body and whole legacy IR remains an actual physical Root input.
    for row in data["scope"]["entries"]:
        if row["kind"] not in ("original", "frontend-refusal"):
            continue
        actual = physical_file(root / row["path"])
        if len(actual) != row["bytes"] or sha(actual) != row["sha256"]:
            raise ValueError("original legacy source changed")
        if row["kind"] == "original":
            ir = root / "tools/compact-rust-backend/tests" / row["family"] / "goldens" / row["name"] / "source-ir.json"
            if sha(physical_file(ir)) != row["irSHA256"]:
                raise ValueError("original whole legacy IR changed")
        elif "historicalLicense" in row:
            license = row["historicalLicense"]
            raw = physical_file(root / license["rawPath"])
            if sha(raw) != license["historicalSHA256"] or not actual.startswith(raw) or sha(actual[len(raw):]) != license["suffixSHA256"]:
                raise ValueError("exact original negative raw/license transport changed")
            if sha(physical_file(root / license["manifestPath"])) != license["manifestSHA256"] or sha(physical_file(root / license["helperPath"])) != license["helperSHA256"]:
                raise ValueError("original negative license law context changed")
    prepared["bridge/scope.json"] = scope
    cargo = data["bridgeCargoTemplate"].replace('ROOT/tools/compact-rust-backend/tests/vector-family-current/legacy-bridge/main.rs', str(output / "bridge/main.rs")).replace("ROOT/tools/compact-rust-backend", str(root / "tools/compact-rust-backend"))
    if "ROOT/" in cargo:
        raise ValueError("unexpanded private Cargo path")
    prepared["build/Cargo.toml"] = cargo.encode()
    # All preconditions and inverses finish before creating a private output.
    output.mkdir()
    for relative, payload in prepared.items():
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    receipt = {"schema": "private-source-derived-legacy-harness/v1", "status": "MATERIALIZED_ONLY_NOT_BUILT_OR_EXECUTED", "sourceHead": args.expected_head, "sourceTree": args.expected_tree, "sourceRoot": str(root), "harnessRoot": str(output), "derivationSHA256": DATA_SHA256, "inverses": receipts, "files": {p: {"bytes": len(b), "sha256": sha(b)} for p, b in prepared.items()}, "scope": "Genuine current production source-derived legacy originalAST tool; no public CLI/profile/Source/SDK/runtime/proof qualification."}
    (output / "derivation-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if git("rev-parse", "HEAD") != args.expected_head or git("rev-parse", "HEAD^{tree}") != args.expected_tree or git("status", "--porcelain"):
        raise ValueError("product source changed during harness preparation; preserve evidence")


if __name__ == "__main__":
    main()
