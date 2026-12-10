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

"""Finite proof-checks normal-unit identity admission; stdlib only.

Callers own source-authenticated family/SDK tables and exact expected feature
sets. This module does not discover packages, resolve Cargo, run tools, or
choose fallback policy. It validates only explicitly selected normal units.
"""
import hashlib
import json
from pathlib import Path
import re
import stat


class NormalUnitIdentityError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _require(value, code, message):
    if not value:
        raise NormalUnitIdentityError(code, message)


def _file(path, code):
    path = Path(path)
    try:
        value = path.lstat()
    except OSError as error:
        raise NormalUnitIdentityError(code, "normal artifact/input missing: " + str(path)) from error
    _require(stat.S_ISREG(value.st_mode) and not path.is_symlink() and value.st_size > 0,
             code, "normal artifact/input missing, linked or empty: " + str(path))
    return value


def _digest(path, code):
    before = _file(path, code)
    try:
        value = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError as error:
        raise NormalUnitIdentityError(code, "normal artifact/input unreadable: " + str(path)) from error
    after = _file(path, code)
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    _require(all(getattr(before, field) == getattr(after, field) for field in fields),
             code, "normal artifact/input changed while hashing: " + str(path))
    return value, after


def bind_selected_normal_units(cargo_json, expectations, target):
    """Authenticate fixed expected sources and actual proof-checks Cargo events.

    Expected records are internal caller data, not a registry/schema/resolver.
    All controls below are mandatory; no minimum-feature or profile opt-outs.
    """
    target = Path(target)
    _require(target.is_absolute(), "unit", "normal target must be absolute")
    target_root = target.resolve() / "proof-checks"
    expected = {}
    manifests = {}
    keys = {"source", "source_sha256", "manifest", "manifest_sha256", "package", "version", "features"}
    for row in expectations:
        _require(isinstance(row, dict) and set(row) == keys, "unit", "incomplete expected normal identity")
        for field in ("source", "manifest"):
            value = row[field]
            _require(isinstance(value, str) and Path(value).is_absolute()
                     and str(Path(value).resolve()) == value, "unit", "expected normal path is not canonical")
        for field in ("source_sha256", "manifest_sha256"):
            _require(isinstance(row[field], str) and re.fullmatch(r"[0-9a-f]{64}", row[field]),
                     "unit", "expected normal whole hash is invalid")
        _require(isinstance(row["package"], str) and bool(row["package"])
                 and isinstance(row["version"], str) and bool(row["version"]), "unit", "expected package identity missing")
        features = row["features"]
        _require(isinstance(features, list) and all(isinstance(value, str) for value in features)
                 and len(features) == len(set(features)) and "ledger-transaction" in features,
                 "unit", "expected normal features must be an exact ledger-transaction set")
        _require(row["source"] not in expected or expected[row["source"]] == row,
                 "unit", "selected families disagree on normal identity")
        _require(row["manifest"] not in manifests or manifests[row["manifest"]] == row["source"],
                 "unit", "selected normal manifest owns multiple sources")
        expected[row["source"]] = row
        manifests[row["manifest"]] = row["source"]
        for field in ("source", "manifest"):
            actual, _ = _digest(row[field], "unit")
            _require(actual == row[field + "_sha256"], "unit", "admitted whole normal input changed")
    _require(bool(expected), "missing", "proof build needs selected current fixtures")
    try:
        lines = Path(cargo_json).read_text().splitlines()
    except OSError as error:
        raise NormalUnitIdentityError("unit", "normal Cargo capture missing") from error
    _file(cargo_json, "unit")
    selected = {}; finished = []; destinations = set(); physical_files = set()
    profile_keys = {"opt_level", "debuginfo", "debug_assertions", "overflow_checks", "test"}
    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, TypeError) as error:
            raise NormalUnitIdentityError("unit", "malformed Cargo event") from error
        _require(isinstance(event, dict), "unit", "malformed Cargo event")
        if event.get("reason") == "build-finished":
            finished.append(event.get("success"))
        if event.get("reason") != "compiler-artifact":
            continue
        unit = event.get("target", {})
        _require(isinstance(unit, dict), "unit", "malformed Cargo target")
        source = unit.get("src_path")
        manifest = event.get("manifest_path")
        _require(isinstance(source, str) and isinstance(manifest, str),
                 "unit", "malformed Cargo source/manifest identity")
        if source not in expected and manifest not in manifests:
            continue
        _require(source in expected, "source", "proof build selected a historical or unexpected fixture source")
        row = expected[source]
        profile = event.get("profile", {}); features = event.get("features", [])
        _require(isinstance(profile, dict) and set(profile) == profile_keys, "unit", "malformed proof-checks profile")
        _require(source not in selected and manifest == row["manifest"]
                 and unit.get("kind") == ["lib"] and unit.get("crate_types") == ["lib"]
                 and unit.get("name") == row["package"].replace("-", "_")
                 and event.get("package_id") == f"path+{Path(manifest).parent.as_uri()}#{row['package']}@{row['version']}"
                 and profile.get("test") is False and profile.get("debug_assertions") is True
                 and profile.get("overflow_checks") is True
                 and type(profile.get("debuginfo")) is int and profile["debuginfo"] == 0
                 and profile.get("opt_level") == "0"
                 and isinstance(features, list) and all(isinstance(value, str) for value in features)
                 and len(features) == len(set(features)) and sorted(features) == sorted(row["features"])
                 and type(event.get("fresh")) is bool, "unit",
                 "current fixture/SDK normal Cargo unit identity is ambiguous or incomplete")
        names = event.get("filenames", [])
        _require(isinstance(names, list) and all(isinstance(value, str) for value in names),
                 "artifact", "malformed normal artifact filenames")
        files = [Path(value) for value in names]
        _require(bool(files) and len(files) == len(set(files)), "artifact", "normal artifacts absent or duplicated")
        artifact_hashes = {}
        for path in files:
            _require(path.is_absolute() and path.resolve().is_relative_to(target_root),
                     "artifact", "normal artifact lies outside the selected proof-checks target")
            digest, file_stat = _digest(path, "artifact")
            canonical = path.resolve(); identity = (file_stat.st_dev, file_stat.st_ino)
            _require(canonical not in destinations and identity not in physical_files,
                     "artifact_shared", "normal artifact is shared by multiple filenames or selected units")
            destinations.add(canonical); physical_files.add(identity)
            artifact_hashes[str(path)] = digest
        for field in ("source", "manifest"):
            actual, _ = _digest(row[field], "unit")
            _require(actual == row[field + "_sha256"], "unit", "compiled whole fixture/SDK input changed")
        selected[source] = {"source_sha256": row["source_sha256"], "package_id": event["package_id"],
                            "manifest_path": manifest, "target": unit, "profile": profile,
                            "features": features, "fresh": event["fresh"], "artifact_hashes": artifact_hashes}
    _require(set(selected) == set(expected) and len(finished) == 1 and finished[0] is True,
             "missing", "proof build omitted current fixture/SDK units or successful completion")
    return selected
