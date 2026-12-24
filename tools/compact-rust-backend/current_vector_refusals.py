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
BASE_TABLE = "tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v2.json"
BASE_TABLE_SHA256 = "efcd8edaffd69998e34316aca9f4a1784b26bbb4ad849f2cf4fd648dc3a83066"
TABLE = "tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v3.json"
TABLE_SHA256 = "f0ee8b1f1dca6ac6704ebfd3d0d8daeea8d61e85ede00008e05c98a6e4684559"
DATA = "tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v3.data.json"
REVIEW = "tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v3.review.json"
CURRENT_SOURCE69 = "8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c"
CURRENT_CLI = "98ecbb8ba2e13d5d630aa5a525c77439c14a1b2464432b9da02f9611df180d42"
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

def _base_table():
    _, body = _file(BASE_TABLE)
    if _sha(body) != BASE_TABLE_SHA256:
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

def _pinned(pin, relative):
    if (type(pin) is not dict or set(pin) != {"path", "bytes", "sha256"}
            or pin["path"] != relative or type(pin["bytes"]) is not int
            or not 0 < pin["bytes"] <= 128 * 1024
            or not isinstance(pin["sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])):
        raise ValueError("fixed current refusal role required")
    _, body = _file(relative)
    if len(body) != pin["bytes"] or _sha(body) != pin["sha256"]:
        raise ValueError("current refusal role bytes differ")
    return json.loads(body)

def _table():
    # The original table/rows/diagnostics remain an immutable historical base.
    base = _base_table()
    _, body = _file(TABLE)
    if _sha(body) != TABLE_SHA256:
        raise ValueError("fixed current refusal bridge changed")
    bridge = json.loads(body)
    if (set(bridge) != {"schema", "state", "baseTable", "captureData",
                        "independentDataReview", "qualification", "scope"}
            or bridge["schema"] != "current-vector-refusal-epoch-bridge/v1"
            or bridge["baseTable"] != dict(path=BASE_TABLE, bytes=41303,
                                            sha256=BASE_TABLE_SHA256)
            or bridge["state"] not in ("UNBOUND", "BOUND")
            or bridge["scope"] != "Fresh current14 typed diagnostics only; no complete owner, native, SDK or proof admission."):
        raise ValueError("exact current refusal bridge/base required")
    data = _pinned(bridge["captureData"], DATA)
    review = _pinned(bridge["independentDataReview"], REVIEW)
    context = bridge["qualification"]
    if (type(context) is not dict
            or set(context) != {"status", "profile", "source69SHA256", "publicCLISHA256",
                                "captureDataSHA256", "independentReviewSHA256"}
            or context != dict(status=bridge["state"], profile="public-rust-forced-zkir-v3",
                               source69SHA256=CURRENT_SOURCE69, publicCLISHA256=CURRENT_CLI,
                               captureDataSHA256=bridge["captureData"]["sha256"],
                               independentReviewSHA256=bridge["independentDataReview"]["sha256"])):
        raise ValueError("current refusal qualification roles differ")
    if (data.get("schema") != "current-vector-refusal-observations/v1"
            or data.get("status") != "COMPLETE_FRESH14_DATA_ONLY"
            or data.get("source69SHA256") != CURRENT_SOURCE69
            or data.get("publicCLISHA256") != CURRENT_CLI
            or data.get("baseTableSHA256") != BASE_TABLE_SHA256
            or data.get("qualified") is not False
            or data.get("sourceInstallCacheUnchanged") is not True
            or data.get("allClientsReapedAndContainerStopped") is not True
            or data.get("architecture") != {"CLI": "native-linux-aarch64", "Scheme": "linux-x86_64-emulated"}
            or type(data.get("observations")) is not list
            or len(data["observations"]) != 14):
        raise ValueError("complete fresh current14 Data required")
    for observation, row in zip(data["observations"], base["rows"], strict=True):
        diagnostic = row["typedDiagnostic"]
        expected = dict(id=row["id"], current=row["current"], sourceSHA256=row["currentSHA256"],
                        profileFlags=PROFILE_FLAGS, exit=diagnostic["exit"],
                        stdoutSHA256=_sha(diagnostic["stdout"].encode()),
                        stderrSHA256=_sha(diagnostic["stderr"].encode()),
                        originalPurposePassed=True, outputDestinationAbsent=True)
        if observation != expected:
            raise ValueError("fresh current14 diagnostic identity/purpose differs")
    if (review.get("schema") != "current-vector-refusal-data-review/v1"
            or review.get("producerDataSHA256") != bridge["captureData"]["sha256"]
            or review.get("source69SHA256") != CURRENT_SOURCE69
            or review.get("publicCLISHA256") != CURRENT_CLI):
        raise ValueError("independent current14 review roles differ")
    # Capture-only callers can use the exact source inverse before admission.
    # This current view never rewrites the original table or its capture history.
    return dict(base, qualification=context, currentBridgeReview=review)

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
    review = data["currentBridgeReview"]
    if (review.get("status") != "ACCEPT_FRESH14_TYPED_DATA_ONLY"
            or review.get("actual14DiagnosticsVerified") is not True
            or review.get("qualified") is not False
            or not isinstance(review.get("independentEvidenceSHA256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", review["independentEvidenceSHA256"])):
        raise ValueError("fresh current14 independent Data review UNBOUND")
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
    paths = [Path(__file__), ROOT / TABLE, ROOT / BASE_TABLE, ROOT / DATA, ROOT / REVIEW,
             ROOT / ".github/scheme-ci/current.json",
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
