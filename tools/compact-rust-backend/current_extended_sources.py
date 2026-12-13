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
from pathlib import Path
from current_strict_sources import ROOT, _file_stat, _checked

TABLE = ROOT / "tools/compact-rust-backend/tests/strict-field-successors/api-followup/sources.json"
TABLE_SHA256 = "76090933012682613be41f95026f4a9384499e3ccb438f3ec0583a815c51198c"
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


def inputs():
    rows = _rows()
    _file_stat(Path(__file__))
    return list(dict.fromkeys([TABLE, Path(__file__), _checked(GUARD), *[_checked(r[k]) for r in rows["entries"] for k in ("original", "current")], *[_checked(pair[k]) for group in rows["goldens"] for pair in group["artifacts"] for k in ("original", "current")], *[_checked(group["rawRust"]) for group in rows["goldens"] if "rawRust" in group]]))


def goldens(path):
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


def current_environment(environment):
    _rows()
    key = "COMPACT_EXTENDED_API_SOURCE_EPOCH"
    if key in environment and environment[key] != TABLE_SHA256:
        raise ValueError("conflicting inherited extended current source epoch")
    environment[key] = TABLE_SHA256
    return TABLE_SHA256
