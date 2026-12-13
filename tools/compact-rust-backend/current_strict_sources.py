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

"""Fixed current input selection; original fixtures and assertions remain separate."""
import hashlib
import json
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "tools/compact-rust-backend/tests/strict-field-successors/api-current/sources.json"
TABLE_SHA256 = "de38bac1095dc61627889a33b8204f4da01eeed9d5b9871832c2a87252b22d0b"


def _file_stat(path):
    relative = path.relative_to(ROOT)
    if ".." in relative.parts or not stat.S_ISDIR(ROOT.lstat().st_mode):
        raise ValueError("physical source root required")
    parent = ROOT
    for part in relative.parts[:-1]:
        parent = parent / part
        if not stat.S_ISDIR(parent.lstat().st_mode):
            raise ValueError("physical source directory required")
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or not path.resolve(strict=True).is_relative_to(ROOT.resolve(strict=True)):
        raise ValueError("physical regular source file required")
    return st


def _rows():
    _file_stat(TABLE)
    body = TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != TABLE_SHA256:
        raise ValueError("current source selection table changed")
    data = json.loads(body)
    rows = data["entries"]
    if data["schema"] != "finite-current-strict-api-sources/v1" or len(rows) != 50:
        raise ValueError("complete current source selection required")
    if len({r["original"]["path"] for r in rows}) != 50:
        raise ValueError("duplicate original source")
    return data


def _checked(pin):
    relative = Path(pin["path"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("source path escaped checkout")
    path = ROOT / relative
    st = _file_stat(path)
    body = path.read_bytes()
    if not stat.S_ISREG(st.st_mode) or path.is_symlink() or len(body) != pin["bytes"] or hashlib.sha256(body).hexdigest() != pin["sha256"]:
        raise ValueError("current or retained original source changed: " + pin["path"])
    if st.st_mode & 0o111 != int(pin["mode"], 8) & 0o111:
        raise ValueError("source executable bits changed")
    return path


def selection(path):
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    row = next((r for r in _rows()["entries"] if r["original"]["path"] == relative), None)
    if row is None:
        raise ValueError("source outside the fixed current cohort: " + relative)
    original, current = _checked(row["original"]), _checked(row["current"])
    if original.name != current.name:
        raise ValueError("canonical source basename changed")
    return row


def source(path):
    return ROOT / selection(path)["current"]["path"]


def definitions(rows):
    result = []
    for spec in rows:
        row = selection(ROOT / spec["path"])
        if "sha256" in spec and spec["sha256"] != row["original"]["sha256"]:
            raise ValueError("original source declaration changed")
        result.append(dict(spec, path=row["current"]["path"], sha256=row["current"]["sha256"]))
    return result


def inputs():
    rows = _rows()
    return list(dict.fromkeys([TABLE, Path(__file__), *[_checked(r[k]) for r in rows["entries"] for k in ("original", "current")], _checked(dict(rows["strictRefusal"], mode="100644")), _checked(rows["constructorScope"]), *[_checked(pair[k]) for group in rows["goldens"] for pair in group["artifacts"] for k in ("original", "current")]]))


def strict_refusal():
    pin = dict(_rows()["strictRefusal"], mode="100644")
    return _checked(pin)


def scope_expectations():
    return _checked(_rows()["constructorScope"])


def goldens(path):
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    group = next((r for r in _rows()["goldens"] if r["currentSource"]["path"] == relative), None)
    if group is None:
        raise ValueError("source outside the fixed current golden cohort")
    _checked(group["originalSource"])
    _checked(group["currentSource"])
    selected = []
    for pair in group["artifacts"]:
        _checked(pair["original"])
        selected.append(_checked(pair["current"]))
    ir = next(p for p in selected if p.name == "source-ir.json")
    programs = ir.parent / "checked-programs"
    if {p.name for p in programs.iterdir()} != {p.name for p in selected if p.parent == programs}:
        raise ValueError("complete current Program golden membership changed")
    return ir.parent, programs


def current_environment(environment):
    _rows()
    key = "COMPACT_STRICT_API_SOURCE_EPOCH"
    if key in environment and environment[key] != TABLE_SHA256:
        raise ValueError("conflicting inherited current source epoch")
    environment[key] = TABLE_SHA256
    return TABLE_SHA256


def golden_inputs(original_fixture_root):
    rows = _rows()
    prefix = Path(original_fixture_root).relative_to(ROOT).as_posix() + "/"
    groups = [group for group in rows["goldens"] if all(pair["original"]["path"].startswith(prefix) for pair in group["artifacts"])]
    if len(groups) != 2:
        raise ValueError("complete selected current golden groups required")
    return [TABLE, *[_checked(pair[k]) for group in groups for pair in group["artifacts"] for k in ("original", "current")]]
