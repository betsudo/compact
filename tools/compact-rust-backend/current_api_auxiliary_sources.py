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

"""Finite API-only auxiliary companions; no primary/extended epoch or golden changes."""
import hashlib
import json
from pathlib import Path
from current_strict_sources import ROOT, _file_stat, _checked

TABLE = ROOT / "tools/compact-rust-backend/tests/api-auxiliary-current/sources.json"
TABLE_SHA256 = '42fe5becf354bfbe9ec027c33259dd135d4befbeb5b1e0604fbdc63b1bdf2897'
SOURCE_COUNT = 4
GUARD = {'path': 'tools/compact-rust-backend/current_strict_sources.py', 'bytes': 5879, 'sha256': '70d821599713c9f3e47455d0cabd60098d8ec35f5872aaf50a7aedac5f3686d1', 'mode': '100644'}


def _rows():
    _checked(GUARD)
    _file_stat(TABLE)
    body = TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != TABLE_SHA256:
        raise ValueError("API auxiliary source table changed")
    data = json.loads(body)
    if set(data) != {"schema", "entries"} or data["schema"] != "finite-current-api-auxiliary-sources/v1" or len(data["entries"]) != SOURCE_COUNT:
        raise ValueError("exact four API auxiliary sources required")
    rows = data["entries"]
    if len({r["original"]["path"] for r in rows}) != SOURCE_COUNT or len({r["current"]["path"] for r in rows}) != SOURCE_COUNT:
        raise ValueError("duplicate API auxiliary source")
    for row in rows:
        if set(row) != {"role", "original", "current"}:
            raise ValueError("unknown API auxiliary source declaration")
        original, current = _checked(row["original"]), _checked(row["current"])
        if original.name != current.name:
            raise ValueError("canonical API auxiliary basename changed")
    return rows


def source(path):
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    row = next((r for r in _rows() if r["original"]["path"] == relative), None)
    if row is None:
        raise ValueError("source outside finite API auxiliary cohort: " + relative)
    return _checked(row["current"])


def inputs():
    rows = _rows()
    _file_stat(Path(__file__))
    return list(dict.fromkeys([TABLE, Path(__file__), _checked(GUARD), *[_checked(r[k]) for r in rows for k in ("original", "current")]]))
