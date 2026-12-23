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
"""Finite typed refusal sources; whole-owner admission needs fresh diagnostics."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parents[2]
TABLE = "tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v2.json"
TABLE_SHA256 = "efcd8edaffd69998e34316aca9f4a1784b26bbb4ad849f2cf4fd648dc3a83066"
PROFILE_FLAGS = ["--target", "rust", "--skip-zk", "--rust-runtime-root", "SOURCE_ROOT"]

def _sha(body):
    return hashlib.sha256(body).hexdigest()

def _file(relative):
    part = PurePosixPath(relative)
    if part.is_absolute() or ".." in part.parts or str(part) != relative:
        raise ValueError("canonical relative refusal input required")
    path = ROOT / relative
    if path.is_symlink() or path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("physical refusal input required: " + relative)
    return path, path.read_bytes()

def _table():
    _, body = _file(TABLE)
    if _sha(body) != TABLE_SHA256:
        raise ValueError("fixed refusal table changed")
    data = json.loads(body)
    rows = data["rows"]
    if data["schema"] != "finite-current-vector-refusals/v1" or len(rows) != 14 or len({r["original"] for r in rows}) != 14 or len({r["current"] for r in rows}) != 14:
        raise ValueError("complete fixed14 refusal scope required")
    for row in rows:
        _, original = _file(row["original"])
        _, current = _file(row["current"])
        if len(original) != row["originalBytes"] or _sha(original) != row["originalSHA256"] or len(current) != row["currentBytes"] or _sha(current) != row["currentSHA256"]:
            raise ValueError("refusal whole source identity changed")
        if "historicalLicense" in row:
            license = row["historicalLicense"]
            _, raw = _file(license["rawPath"])
            if _sha(raw) != license["historicalSHA256"] or not original.startswith(raw) or _sha(original[len(raw):]) != license["suffixSHA256"]:
                raise ValueError("exact original negative raw/license transport changed")
            for path, digest in [(license["manifestPath"], license["manifestSHA256"]), (license["helperPath"], license["helperSHA256"])]:
                if _sha(_file(path)[1]) != digest:
                    raise ValueError("historical negative license context changed")
        text = original.decode()
        chunks, offset = [], 0
        for edit in row["edits"]:
            start, end = edit["start"], edit["end"]
            if not (offset <= start <= end <= len(text)) or text[start:end] != edit["old"] or not re.fullmatch(r"seen=[12];", edit["old"]) or edit["new"] != "seen=(" + edit["old"][-2] + " as Field);":
                raise ValueError("only exact existing seen Field literal casts are allowed")
            chunks.extend((text[offset:start], edit["new"]))
            offset = end
        chunks.append(text[offset:])
        if "".join(chunks).encode() != current or not row["edits"]:
            raise ValueError("complete refusal source inverse differs")
    return data

def _row(original, data):
    path = Path(original).absolute()
    if path.resolve(strict=True) != path or path.is_symlink():
        raise ValueError("physical original refusal path required")
    found = [row for row in data["rows"] if ROOT / row["original"] == path]
    if len(found) != 1:
        raise ValueError("original refusal outside fixed14")
    return found[0]

def _bound(data):
    context = data["qualification"]
    if context["status"] != "BOUND" or context["profile"] != "public-rust-forced-zkir-v3":
        raise ValueError("current refusal diagnostics UNBOUND; stop before owner work/output")
    for key in ["source69SHA256", "publicCLISHA256", "captureDataSHA256", "independentReviewSHA256"]:
        if not isinstance(context[key], str) or not re.fullmatch(r"[0-9a-f]{64}", context[key]):
            raise ValueError("fresh refusal source/diagnostic review context required")
    _, raw = _file(".github/scheme-ci/current.json")
    source69 = json.loads(raw)["source69"]
    actual = []
    for source in source69:
        _, body = _file(source["path"])
        actual.append(dict(path=source["path"], bytes=len(body), sha256=_sha(body)))
    if len(actual) != 69 or _sha(json.dumps(actual, sort_keys=True, separators=(",", ":")).encode()) != context["source69SHA256"]:
        raise ValueError("fresh diagnostic frontend source context differs")
    if _sha(_file("tools/compact-rust-backend/src/bin/compactc.rs")[1]) != context["publicCLISHA256"]:
        raise ValueError("fresh diagnostic public Rust profile source differs")
    for row in data["rows"]:
        diagnostic = row["typedDiagnostic"]
        if not isinstance(diagnostic, dict) or diagnostic.get("sourceSHA256") != row["currentSHA256"] or diagnostic.get("profileFlags") != PROFILE_FLAGS or diagnostic.get("exit") not in (1, 255) or not isinstance(diagnostic.get("stdout"), str) or not isinstance(diagnostic.get("stderr"), str) or not diagnostic["stderr"]:
            raise ValueError("all14 fresh whole typed diagnostic observations required")
        # Purpose tokens come only from the unchanged original laws. They omit
        # old file/line/column transport; exact fresh stderr remains unmodified.
        if not row["purposeSubstrings"] or not all(token.casefold() in diagnostic["stderr"].casefold() for token in row["purposeSubstrings"]):
            raise ValueError("typed refusal does not establish its original diagnostic purpose")
        if row["family"] == "stateful_product_vector_widening" and diagnostic["stdout"] != row["originalOwnerLaw"]["stdout"]:
            raise ValueError("current product refusal stdout law changed")
    return data

def source(original):
    """Capture-only source selection is permitted without diagnostic admission."""
    data = _table()
    return ROOT / _row(original, data)["current"]

def expected(original):
    data = _bound(_table())
    return _row(original, data)["typedDiagnostic"]

def inputs():
    """Whole owners/proof wrappers must call before creating output or runtime."""
    data = _bound(_table())
    paths = [Path(__file__), ROOT / TABLE, ROOT / ".github/scheme-ci/current.json",
             ROOT / "tools/compact-rust-backend/src/bin/compactc.rs"]
    # Carry every dependency actually consumed by _bound into owner/proof
    # pre/post guards and downstream build dependency records.
    source69 = json.loads(_file(".github/scheme-ci/current.json")[1])["source69"]
    paths.extend(ROOT / row["path"] for row in source69)
    for row in data["rows"]:
        paths.extend((ROOT / row["original"], ROOT / row["current"]))
    # The original product historical/raw/license contract is kept separately.
    paths.extend((ROOT / "tools/compact-rust-backend/historical_source_licenses.py", ROOT / "tools/compact-rust-backend/tests/historical-source-licenses.json", ROOT / "tools/compact-rust-backend/tests/stateful_product_vector_widening/frontend-refusals.json"))
    paths.extend(ROOT / (row["original"] + ".raw") for row in data["rows"] if row["family"] == "stateful_product_vector_widening")
    return paths
