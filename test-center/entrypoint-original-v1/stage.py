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

"""Stage the intact pinned EntryPoint owner; never compile, install or execute it."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

HERE = Path(__file__).resolve().parent
PROVENANCE_SHA256 = "8b1a1cd6acb60b5a2701656ed829c35a28407b789c221e865d61e1a3978463ed"
ROLES = ("Callee", "Caller")
PROFILES = ("released-compact-0.36.0-runtime-0.21.0-sdk-9.1.0.1",
            "current-fork-private-v3-contract-statements")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def relative(value):
    p = PurePosixPath(value)
    require(isinstance(value, str) and value and not p.is_absolute()
            and all(part not in ("", ".", "..") for part in value.split("/"))
            and "\\" not in value, "unsafe relative path")
    return p


def read(path):
    path = Path(path).absolute()
    for p in (path, *path.parents):
        require(not p.is_symlink(), f"symlink input: {p}")
    with path.open("rb") as f:
        before = os.fstat(f.fileno())
        require(stat.S_ISREG(before.st_mode), f"not a regular file: {path}")
        data = f.read()
        after = os.fstat(f.fileno())
    final = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode)
    require(identity(before) == identity(after) == identity(final), f"input changed: {path}")
    return data, stat.S_IMODE(before.st_mode)


def pin(path, data, mode):
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "mode": mode}


def snapshot():
    raw, mode = read(HERE / "source-provenance.json")
    require(hashlib.sha256(raw).hexdigest() == PROVENANCE_SHA256, "snapshot table drift")
    manifest = json.loads(raw)
    require(manifest["schema"] == "compact-original-entrypoint-source-snapshot/v1",
            "unknown snapshot")
    inputs = [pin(HERE / "source-provenance.json", raw, mode)]
    paths = set()
    for row in manifest["files"] + manifest["spans"]:
        rel = relative(row["path"])
        require(str(rel) not in paths, "duplicate snapshot path")
        paths.add(str(rel))
        data, mode = read(HERE / str(rel))
        actual = pin(row["path"], data, mode)
        require(actual == {k: row[k] for k in actual}, f"snapshot drift: {rel}")
        inputs.append(pin(HERE / str(rel), data, mode))
    return manifest, inputs


def stage(spec_path, output):
    provenance, inputs = snapshot()
    raw, mode = read(spec_path)
    spec = json.loads(raw)
    require(set(spec) == {"schema", "sourceProfile", "contracts"}, "unknown stage input fields")
    require(spec["schema"] == "compact-original-entrypoint-bundles/v1", "unknown input schema")
    require(spec["sourceProfile"] in PROFILES, "explicit recognized source profile required")
    require(set(spec["contracts"]) == set(ROLES), "exact Callee and Caller inputs required")
    inputs.append(pin(spec_path, raw, mode))
    # Read and bind everything before creating the fresh output. No dependency installation.
    writes = {}

    def add(dst, source, allow_identical=False):
        dst = str(relative(dst))
        data, mode = read(source)
        require(dst not in writes or (allow_identical and writes[dst] == (data, mode)),
                f"conflicting output: {dst}")
        writes[dst] = (data, mode)
        inputs.append(pin(source, data, mode))

    upstream = HERE / "upstream/test-center"
    for name in ("ccc-util.ts", "util.ts", "key-provider.ts", "package.json", "package-lock.json",
                 "vitest.config.ts", "tsconfig.json", "tsconfig.test.json", "run-test",
                 "fixtures/verifier-keys/README.md", "fixtures/verifier-keys/template.verifier"):
        add("test-center/" + name, upstream / name)
    for role in ROLES:
        item = spec["contracts"][role]
        require(set(item) == {"bundle", "registeredSources"}, f"unknown {role} fields")
        bundle = Path(item["bundle"]).absolute()
        root = f"compiler/javascript-code/test1/{role}"
        for suffix in ("js", "d.ts", "js.map"):
            add(f"{root}/contract/index.{suffix}", bundle / f"contract/index.{suffix}")
        zkir = bundle / "zkir"
        require(zkir.is_dir() and not zkir.is_symlink(), f"missing regular ZKIR directory: {role}")
        count = 0
        for directory, dirs, files in os.walk(zkir, followlinks=False):
            require(all(not (Path(directory) / n).is_symlink() for n in dirs), "symlink ZKIR directory")
            for name in sorted(files):
                src = Path(directory) / name
                add(f"{root}/zkir/{src.relative_to(zkir).as_posix()}", src)
                count += 1
        require(count > 0, f"empty ZKIR tree: {role}")
        require(isinstance(item["registeredSources"], list) and item["registeredSources"],
                f"actual registered source map required: {role}")
        fixture_seen = set()
        for source in item["registeredSources"]:
            require(set(source) == {"path", "file"}, "unknown registered source fields")
            original_path = source["path"]
            rel = relative(original_path[2:] if original_path.startswith("./") else original_path)
            add(f"{root}/src/{rel}", source["file"], allow_identical=True)
            if rel.name == role + ".compact":
                fixture_seen.add(str(rel))
                require(len(fixture_seen) == 1, f"ambiguous original fixture: {role}")
                original, _ = read(upstream / f"composable/EntryPoint/{role}.compact")
                require(writes[f"{root}/src/{rel}"][0] == original, f"original fixture drift: {role}")
        require(fixture_seen, f"registered original fixture missing: {role}")
    prelude, _ = read(HERE / "upstream/compiler/prelude.ts.raw")
    assertion, _ = read(upstream / "ts/composable/entry-point.ts")
    # Same import order, object scope, relative contractDir and line indentation as stage-javascript.
    wrapper = prelude
    for role in ROLES:
        wrapper += (f"import * as _$1{role.lower()}Code from '../compiler/javascript-code/test1/"
                    f"{role}/contract/index.js'\n").encode()
    wrapper += b"{\n"
    for role in ROLES:
        wrapper += (f"  const {role.lower()}Code = {{ ..._$1{role.lower()}Code, "
                    f"contractDir: '../compiler/javascript-code/test1/{role}' }};\n").encode()
    # Diagnostic describe label is the only staging label adapter; original test names stay intact.
    wrapper += b"  describe('pinned compiler/test.ss EntryPoint group', () => {\n"
    wrapper += b"".join(b"    " + line + b"\n" for line in assertion.splitlines())
    wrapper += b"  })\n}\n"
    writes["compiler/javascript-tests.ts"] = (wrapper, 0o644)
    output = Path(output).absolute()
    for p in output.parents:
        require(not p.is_symlink(), f"symlink output parent: {p}")
    output.mkdir(exist_ok=False)
    outputs = []
    for rel, (data, mode) in sorted(writes.items()):
        path = output / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
        path.chmod(mode)
        outputs.append(pin(rel, data, mode))
    receipt = {"schema": "compact-original-entrypoint-stage-receipt/v1",
               "status": "STAGED_NOT_EXECUTED", "sourceProfile": spec["sourceProfile"],
               "upstreamRevision": provenance["revision"], "inputs": inputs, "outputs": outputs,
               "adapter": pin(__file__, *read(__file__)),
               "adaptations": ["dedicated group diagnostic describe label only",
                               "supplied bundle directories replace original testdir build directories"],
               "notQualified": ["generated invocation", "ZKIR check", "genuine proofs/keys",
                                "funded joint transaction", "released SDK1 interoperability"]}
    (output / "stage-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-source", help="verify only pinned local source/resource bytes")
    command = commands.add_parser("stage", help="copy existing bundles; never compile/install/run")
    command.add_argument("--inputs", required=True, type=Path)
    command.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "check-source":
        manifest, pins = snapshot()
        print(json.dumps({"status": "SOURCE_IDENTITY_ONLY", "revision": manifest["revision"],
                          "snapshotFiles": len(pins) - 1}))
    else:
        receipt = stage(args.inputs, args.output)
        print(json.dumps({"status": receipt["status"], "outputs": len(receipt["outputs"])}))


if __name__ == "__main__":
    main()
