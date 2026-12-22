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

"""Separate finite follow-up inputs; primary50 and its epoch stay unchanged."""
import hashlib
import json
import os
import stat
from pathlib import Path
from current_strict_sources import ROOT, _file_stat, _checked

TABLE = ROOT / "tools/compact-rust-backend/tests/strict-field-successors/api-followup/sources.json"
TABLE_SHA256 = "50e486a07fbd0a05a361fddbf7212cda1e352b2046824ec36b65cdda64fd30e4"
SOURCE_COUNT = 68
GOLDEN_COUNT = 20
GUARD = {'path': 'tools/compact-rust-backend/current_strict_sources.py', 'bytes': 5879, 'sha256': '70d821599713c9f3e47455d0cabd60098d8ec35f5872aaf50a7aedac5f3686d1', 'mode': '100644'}


def _rows():
    _checked(GUARD)
    _file_stat(TABLE)
    body = TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != TABLE_SHA256:
        raise ValueError("extended current source selection table changed")
    data = json.loads(body)
    rows = data["entries"]
    if data["schema"] != "finite-current-extended-api-sources/v1" or len(rows) != SOURCE_COUNT:
        raise ValueError("complete extended current source selection required")
    if len({r["original"]["path"] for r in rows}) != SOURCE_COUNT or len({r["current"]["path"] for r in rows}) != SOURCE_COUNT:
        raise ValueError("duplicate extended original or current source")
    if len(data["goldens"]) != GOLDEN_COUNT:
        raise ValueError("complete extended golden cohort required")
    declarations = {r["original"]["path"]: r["current"]["path"] for r in rows}
    if len({g["currentSource"]["path"] for g in data["goldens"]}) != GOLDEN_COUNT:
        raise ValueError("duplicate extended current golden group")
    for group in data["goldens"]:
        if declarations.get(group["originalSource"]["path"]) != group["currentSource"]["path"]:
            raise ValueError("extended golden source differs from finite source cohort")
        if "rawRust" in group:
            if _checked(group["rawRust"]).name != "lib.raw.rs":
                raise ValueError("current-only raw Rust golden basename changed")
    return data


def selection(path):
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    row = next((r for r in _rows()["entries"] if r["original"]["path"] == relative), None)
    if row is None:
        raise ValueError("source outside the fixed extended current cohort: " + relative)
    original, current = _checked(row["original"]), _checked(row["current"])
    if original.name != current.name:
        raise ValueError("canonical extended source basename changed")
    return row


def source(path):
    return ROOT / selection(path)["current"]["path"]


def definitions(rows):
    result = []
    for spec in rows:
        row = selection(ROOT / spec["path"])
        if "sha256" in spec and spec["sha256"] != row["original"]["sha256"]:
            raise ValueError("original extended source declaration changed")
        result.append(dict(spec, path=row["current"]["path"], sha256=row["current"]["sha256"]))
    return result


def inputs(*, readable_sdk=False, readable_profile=None):
    profile = readable_sdk_profile(readable_sdk, readable_profile)
    rows = _rows()
    _file_stat(Path(__file__))
    extra = _readable_inputs(profile) if readable_sdk else []
    return list(dict.fromkeys([*extra, TABLE, Path(__file__), _checked(GUARD), *[_checked(r[k]) for r in rows["entries"] for k in ("original", "current")], *[_checked(pair[k]) for group in rows["goldens"] for pair in group["artifacts"] for k in ("original", "current")], *[_checked(group["rawRust"]) for group in rows["goldens"] if "rawRust" in group]]))


def goldens(path, *, readable_sdk=False, readable_profile=None):
    readable_sdk_profile(readable_sdk, readable_profile)
    if readable_sdk:
        return _readable_goldens(path)
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    group = next((r for r in _rows()["goldens"] if r["currentSource"]["path"] == relative), None)
    if group is None:
        raise ValueError("source outside the fixed extended current golden cohort")
    _checked(group["originalSource"])
    _checked(group["currentSource"])
    selected = []
    for pair in group["artifacts"]:
        _checked(pair["original"])
        selected.append(_checked(pair["current"]))
    ir = next(p for p in selected if p.name == "source-ir.json")
    programs = ir.parent / "checked-programs"
    if {p.name for p in programs.iterdir()} != {p.name for p in selected if p.parent == programs}:
        raise ValueError("complete extended current Program golden membership changed")
    return ir.parent, programs


def current_environment(environment, *, readable_sdk=False, readable_profile=None):
    profile = readable_sdk_profile(readable_sdk, readable_profile)
    _rows()
    key = "COMPACT_EXTENDED_API_SOURCE_EPOCH"
    if key in environment and environment[key] != TABLE_SHA256:
        raise ValueError("conflicting inherited extended current source epoch")
    readable_key = "COMPACT_EXTENDED_READABLE_SDK_EPOCH"
    if PROFILE_MARKER in environment and (profile is None or environment[PROFILE_MARKER] != profile):
        raise ValueError("conflicting inherited readable SDK profile; explicit profile required")
    if readable_sdk:
        _readable_rows()
        if profile is not None:
            _readable_inputs(profile)
        if readable_key in environment and environment[readable_key] != READABLE_TABLE_SHA256:
            raise ValueError("conflicting inherited readable SDK epoch")
    elif readable_key in environment:
        raise ValueError("readable SDK epoch requires explicit readable SDK selection")
    environment[key] = TABLE_SHA256
    if readable_sdk:
        environment[readable_key] = READABLE_TABLE_SHA256
    if profile is not None:
        environment[PROFILE_MARKER] = profile
    return TABLE_SHA256


READABLE_TABLE = ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/sources.json'
READABLE_TABLE_SHA256 = '58a875e7345bcf995ce42365523e3c7c9c7dcda85765849e60421142edd07a99'
READABLE_OWNERS = ('constant-valued-vector-indices-source', 'constant-vector-projection-source', 'direct-fold-captured-source', 'direct-fold-counter-capture-source', 'direct-fold-counter-local-capture-source', 'direct-fold-effectful-reducer-source', 'direct-fold-empty-ordered-source', 'direct-fold-inline-branch-source', 'direct-fold-inline-effectful-source', 'direct-fold-multiple-inputs-source', 'direct-fold-single-source', 'direct-fold-witness-reducer-source', 'field-return-wrappers-source', 'map-size-expression-source', 'tuple-return-wrappers-source', 'unit-mutation-initializers-source')


def _readable_rows():
    old = _rows()
    _file_stat(READABLE_TABLE)
    body = READABLE_TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != READABLE_TABLE_SHA256:
        raise ValueError("readable SDK selection table changed")
    data = json.loads(body)
    if data["schema"] != "finite-readable-extended-sdk/v1" or len(data["entries"]) != 16:
        raise ValueError("complete fixed readable16 SDK cohort required")
    if data["oldTable"]["path"] != TABLE.relative_to(ROOT).as_posix() or data["oldTable"]["sha256"] != TABLE_SHA256:
        raise ValueError("readable SDK does not retain original extended table")
    _checked(data["oldTable"])
    rows = data["entries"]
    if tuple(row["owner"] for row in rows) != READABLE_OWNERS or len({r["currentSource"]["path"] for r in rows}) != 16:
        raise ValueError("readable SDK owner membership changed")
    for row in rows:
        group = next((g for g in old["goldens"] if g["currentSource"] == row["currentSource"]), None)
        if group is None or group["originalSource"] != row["originalSource"]:
            raise ValueError("readable SDK source differs from old cohort")
        _checked(row["originalSource"])
        _checked(row["currentSource"])
        if row["captureSource"]["sha256"] != row["currentSource"]["sha256"]:
            raise ValueError("readable SDK capture/current source mismatch")
        old_artifacts = {p["current"]["path"]: p["current"] for p in group["artifacts"]}
        if len(row["artifacts"]) != len(old_artifacts) or len({p["original"]["path"] for p in row["artifacts"]}) != len(old_artifacts):
            raise ValueError("complete readable SDK companion artifacts required")
        for pair in row["artifacts"]:
            original, selected = pair["original"], pair["readable"]
            if old_artifacts.get(original["path"]) != original:
                raise ValueError("readable SDK companion outside retained old artifacts")
            _checked(original)
            path = _checked(selected)
            relative = path.relative_to(ROOT / row["root"])
            if relative.as_posix() != Path(original["path"]).relative_to(Path(group["artifacts"][0]["current"]["path"]).parent).as_posix():
                raise ValueError("readable SDK artifact layout changed")
            changed = relative.as_posix() == "lib.raw.rs"
            if pair["changed"] != changed:
                raise ValueError("readable SDK only changes whole Rust library")
            if not changed and any(selected[k] != original[k] for k in ("bytes", "sha256", "mode")):
                raise ValueError("readable SDK nonRust companion differs from old bytes")
        _checked(row["sdkManifest"])
        _checked(row["sdkLibrary"])
    return data


PR831_PROFILE = "pr831-cohort-v1"
PROFILE_MARKER = "COMPACT_EXTENDED_READABLE_SDK_PROFILE"
PR831_AUTHORITY = {
    "path": "tools/compact-rust-backend/tests/current-readable-raw-v1/manifest.json",
    "bytes": 453184, "mode": "100644",
    "sha256": "eafdcd207786236179f27a4f51e6778ed341ef16e8163e10d9b07d8f0665c222",
}
PR831_HELPER = {
    "path": "tools/compact-rust-backend/current_readable_raw.py",
    "bytes": 19585, "mode": "100644",
    "sha256": "8852859f449f42723f45baf4141e9cf0adc50fa248a0749e1c4560907518ae12",
}
PR831_RUNTIME_SUCCESSORS = frozenset((
    "runtime-rs/Cargo.toml", "runtime-rs/compatibility.json",
    "runtime-rs/src/secp256r1_recovery.rs",
))


def readable_sdk_profile(readable_sdk, profile=None):
    if profile is not None and profile != PR831_PROFILE:
        raise ValueError("unknown explicit readable SDK profile")
    if profile is not None and not readable_sdk:
        raise ValueError("readable SDK profile requires explicit readable SDK selection")
    return profile


def _pr831_runtime(data):
    # Reuse the existing sealed current shared-runtime authority; never render
    # new pin expectations from the live runtime or alter the historical table.
    authority = _checked(PR831_AUTHORITY)
    helper = _checked(PR831_HELPER)
    import current_readable_raw as raw
    if (Path(raw.__file__) != helper or raw.TABLE != authority
            or raw.TABLE_SHA256 != PR831_AUTHORITY["sha256"]):
        raise ValueError("fixed pr831 current readable authority differs")
    captured = raw._table()
    runtime = captured["familySDK"]["sharedMetadata"]["runtimePins"]
    current = {pin["path"]: pin for pin in runtime}
    historical = {pin["path"]: pin for pin in data["runtime"]}
    if len(current) != 118 or len(historical) != 836 or not set(current) <= set(historical):
        raise ValueError("complete fixed pr831 runtime contexts required")
    changed = {path for path, pin in current.items() if pin != historical[path]}
    if changed != PR831_RUNTIME_SUCCESSORS:
        raise ValueError("only exact three pr831 runtime pin successors permitted")
    # Retain all physical authority premises, using the same complete pin walk
    # as current_readable_raw.inputs, without selecting its unrelated RAW lane.
    premises = {authority, helper}
    def collect(value):
        if isinstance(value, dict):
            if {"path", "bytes", "sha256", "mode"} <= value.keys():
                premises.add(_checked(value))
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)
    collect(captured)
    selected = [current[pin["path"]] if pin["path"] in PR831_RUNTIME_SUCCESSORS else pin
                for pin in data["runtime"]]
    return selected, sorted(premises)


def _readable_inputs(profile=None):
    readable_sdk_profile(True, profile)
    data = _readable_rows()
    runtime, authority = _pr831_runtime(data) if profile is not None else (data["runtime"], [])
    return [READABLE_TABLE, *authority, *[_checked(pin) for pin in runtime],
            *[_checked(pin) for pin in data["provenance"]],
            *[_checked(r[k]) for r in data["entries"] for k in ("sdkManifest", "sdkLibrary")],
            *[_checked(p[k]) for r in data["entries"] for p in r["artifacts"] for k in ("original", "readable")]]


def _readable_members(root):
    """Inspect the complete ordinary-file namespace without following aliases."""
    relative = root.relative_to(ROOT)
    current = ROOT
    if not stat.S_ISDIR(current.lstat().st_mode):
        raise ValueError("readable SDK golden root is not physical")
    for part in relative.parts:
        if part in (".", ".."):
            raise ValueError("readable SDK golden directory escaped checkout")
        current = current / part
        if not stat.S_ISDIR(current.lstat().st_mode):
            raise ValueError("readable SDK golden directory alias or special member")
    def walk_error(error):
        raise error
    found = set()
    for folder, children, files in os.walk(root, followlinks=False, onerror=walk_error):
        for name in children:
            if not stat.S_ISDIR((Path(folder) / name).lstat().st_mode):
                raise ValueError("readable SDK golden directory alias or special member")
        for name in files:
            path = Path(folder) / name
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError("readable SDK golden file alias or special member")
            found.add(path.relative_to(root).as_posix())
    return found


def _readable_goldens(path):
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    row = next((r for r in _readable_rows()["entries"] if r["currentSource"]["path"] == relative), None)
    if row is None:
        raise ValueError("source outside fixed readable16 SDK cohort")
    selected = [_checked(p["readable"]) for p in row["artifacts"]]
    root = ROOT / row["root"]
    if _readable_members(root) != {p.relative_to(root).as_posix() for p in selected}:
        raise ValueError("complete readable SDK golden membership changed")
    programs = root / "checked-programs"
    if {p.name for p in programs.iterdir()} != {p.name for p in selected if p.parent == programs}:
        raise ValueError("complete readable SDK Program golden membership changed")
    return root, programs
