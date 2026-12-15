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

"""Fixed seven-family current selections; historical sources and oracles stay intact."""
import hashlib
import json
from pathlib import Path
import re

from current_strict_sources import ROOT, _checked, _file_stat

TABLE = ROOT / "tools/compact-rust-backend/tests/strict-field-successors/vector-widening-current/sources.json"
TABLE_SHA256 = "7bb16bde6b73fef19ca44a076e59093526eb1f5d48c191e6039da6a7bf134f13"
FAMILIES = {"stateful_local_vector_widening": (24, 7), "stateful_vector_value_widening": (23, 7),
            "fold_vector_result_widening": (18, 4), "vector_alias_source_widening": (20, 5),
            "stateful_vector_product_elements": (19, 2), "aggregate_literal_projection_widening": (21, 4),
            "struct_member_literal_widening": (18, 5)}


def _rows():
    _file_stat(TABLE)
    body = TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != TABLE_SHA256:
        raise ValueError("fixed current vector-widening source table changed")
    data = json.loads(body)
    if data["schema"] != "finite-current-vector-widening-sources/v1":
        raise ValueError("current vector-widening source table schema changed")
    entries, refusals = data["entries"], data["refusals"]
    if len(entries) != 143 or len(refusals) != 34:
        raise ValueError("complete 143 positive and 34 refusal selections required")
    if any(sum(row["family"] == family for row in entries) != counts[0]
           or sum(row["family"] == family for row in refusals) != counts[1]
           for family, counts in FAMILIES.items()):
        raise ValueError("exact vector-widening family membership required")
    controls = data["controls"]
    if len(controls) != 3:
        raise ValueError("exact three positive scope controls required")
    all_rows = entries + refusals + controls
    if len({r["original"]["path"] for r in all_rows}) != 180 or len({r["current"]["path"] for r in all_rows}) != 180:
        raise ValueError("unique original/current vector-widening sources required")
    return data


def selection(path):
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    data = _rows()
    row = next((r for r in data["entries"] + data["refusals"] + data["controls"]
                if r["original"]["path"] == relative), None)
    if row is None:
        raise ValueError("source outside the fixed vector-widening cohort: " + relative)
    original, current = _checked(row["original"]), _checked(row["current"])
    if original.name != current.name:
        raise ValueError("canonical vector-widening source basename changed")
    return row


def source(path):
    return _checked(selection(path)["current"])


def goldens(path):
    row = selection(path)
    if row["historicalIR"] is not None:
        _checked(row["historicalIR"])
    ir = _checked(row["currentIR"])
    _checked(row["currentOrigins"])
    programs = [_checked(pin) for pin in row["currentPrograms"]]
    directory = ROOT / row["currentProgramDirectory"]
    if row["currentProgramPresent"]:
        _file_stat(directory / "program-0.json")
        if {p.name for p in directory.iterdir()} != {p.name for p in programs}:
            raise ValueError("complete current vector-widening Program membership changed")
    elif programs or directory.exists() or directory.is_symlink():
        raise ValueError("captured absent current Program directory changed")
    if any(p.parent != directory for p in programs):
        raise ValueError("current vector-widening Program escaped its captured directory")
    return ir, directory


def origin_count(path):
    value = selection(path)["currentOriginCount"]
    if type(value) is not int or value < 0:
        raise ValueError("captured current origin count required")
    return value


def artifacts(path):
    return _checked(selection(path)["currentSDKArtifacts"])


def inputs():
    data = _rows()
    result = [TABLE, Path(__file__)]
    for row in data["entries"] + data["refusals"] + data["controls"]:
        result.extend(_checked(row[key]) for key in ("original", "current"))
    for row in data["entries"]:
        result.extend(_checked(row[key]) for key in
                      ("currentIR", "currentOrigins", "currentSDKArtifacts"))
        if row["historicalIR"] is not None:
            result.append(_checked(row["historicalIR"]))
        result.extend(_checked(pin) for pin in row["capturedSDK"])
        goldens(ROOT / row["original"]["path"])
    return list(dict.fromkeys(result))


def _field_literals(text):
    text = re.sub(r"seen=([123]);", r"seen=(\1 as Field);", text)
    return re.sub(r"seen==([01])", r"seen==(\1 as Field)", text)


def mutate(path, old, new):
    """Apply the unchanged owner mutation to its explicitly typed companion."""
    row = selection(path)
    original = _checked(row["original"]).read_text()
    current = _checked(row["current"]).read_text()
    if original.count(old) != 1 or current.count(_field_literals(old)) != 1:
        raise ValueError("original/current producer mutation premise changed")
    return current.replace(_field_literals(old), _field_literals(new))


def expected(path):
    row = selection(path)
    if "observedExit" not in row:
        raise ValueError("a captured current refusal selection is required")
    return {"exit": row["observedExit"], "stderr": row["observedStderr"],
            "stdout": row.get("observedStdout", "")}
