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
"""Finite vector-family Source successors. Unarmed until genuine captures bind."""
import hashlib
import json
import os
import stat
import tomllib
from pathlib import Path
import current_strict_sources as strict_guards
import current_vector_refusals
from current_strict_sources import ROOT, _file_stat, _checked

TABLE = ROOT / "tools/compact-rust-backend/tests/vector-family-current/sources.json"
TABLE_SHA256 = "98e5f5ccea21b8ce7fbaab043120bc43ab0bb39ff091d96f772917f9c1a9f411"


def _rows():
    _file_stat(TABLE)
    body = TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != TABLE_SHA256:
        raise ValueError("vector-family selection table changed")
    data = json.loads(body)
    if data["schema"] != "finite-current-vector-family-sources/v2" or len(data["entries"]) != 52 or len(data["retained"]) != 4:
        raise ValueError("complete vector-family source cohort required")
    paths = [r["original"]["path"] for r in data["entries"]] + [r["source"]["path"] for r in data["retained"]]
    if len(set(paths)) != 56 or len(data["mutations"]) != 6 or len(data["goldens"]) != 56:
        raise ValueError("complete unique vector-family controls required")
    groups = [(g["family"], g["name"]) for g in data["goldens"]]
    declarations = [(r["family"], r["name"]) for r in data["entries"] + data["retained"]]
    if len(set(groups)) != 56 or set(groups) != set(declarations):
        raise ValueError("exact unique vector-family golden/source bijection required")
    return data


def _selection(path):
    relative = Path(path).absolute().relative_to(ROOT).as_posix()
    data = _rows()
    row = next((r for r in data["entries"] if r["original"]["path"] == relative), None)
    if row is not None:
        original, current = _checked(row["original"]), _checked(row["current"])
        if original.name != current.name:
            raise ValueError("canonical source basename changed")
        return row, current
    row = next((r for r in data["retained"] if r["source"]["path"] == relative), None)
    if row is None:
        raise ValueError("source outside the fixed 52+4 vector-family cohort: " + relative)
    return row, _checked(row["source"])


def source(path):
    return _selection(path)[1]


def _group(path):
    row, _ = _selection(path)
    return next(g for g in _rows()["goldens"] if (g["family"], g["name"]) == (row["family"], row["name"]))


def _armed():
    data = _rows()
    if data["armState"] != "BOUND_FRESH_PRODUCER_CAPTURES_RUST_AND_NATIVE_LEGACY_BINDINGS":
        raise ValueError("current vector-family captures and Rust/proof bindings are unbound")
    activation = data["activation"]
    for key in ["freshProducerDescriptor", "nativeLegacyWorkflowBinding", "currentRefusalTable", "diagnosticDonorTable", "privateLegacyOwnerBinding", "legacyDerivation", "legacyGenerator"]:
        _checked(activation[key])
    epoch = activation["freshSource69Epoch"]
    if not isinstance(epoch, str) or len(epoch) != 64 or any(c not in "0123456789abcdef" for c in epoch):
        raise ValueError("fresh changed Scheme producer source epoch required")
    if epoch == "f70b2ce4652196a824c1e552147b02a7e99ba84631dd85d5a38323c5b00c3c7c":
        raise ValueError("historical95 capture cannot arm changed producer cohort")
    refusal_pin = activation["currentRefusalTable"]
    if _checked(refusal_pin) != ROOT / current_vector_refusals.TABLE:
        raise ValueError("exact fixed14 refusal table domain required")
    refusal = json.loads(_checked(refusal_pin).read_bytes())
    if refusal["qualification"]["source69SHA256"] != epoch:
        raise ValueError("current family/refusal compiler source epochs differ")
    current_vector_refusals.inputs()  # Also enforces all14 fresh purpose/diagnostic contracts.
    # No inherited environment flag or generic path fallback can arm this packet.
    return data


def goldens(path):
    _armed()
    group = _group(path)
    ir = _checked(group["currentIR"])
    programs = [_checked(pin) for pin in group["currentPrograms"]]
    directory = ROOT / group["currentProgramDirectory"]
    relative = directory.relative_to(ROOT)
    if not relative.parts or any(part in {".", ".."} for part in relative.parts):
        raise ValueError("canonical current Program directory required")
    parent = ROOT
    for part in relative.parts[:-1]:
        parent = parent / part
        if not stat.S_ISDIR(parent.lstat().st_mode):
            raise ValueError("physical current Program ancestors required")
    state = group["currentProgramDirectoryState"]
    if state == "absent":
        if programs:
            raise ValueError("absent Program directory cannot declare members")
        try:
            directory.lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError("captured absent Program directory acquired an entry")
    elif state == "present":
        if not stat.S_ISDIR(directory.lstat().st_mode):
            raise ValueError("physical current Program directory required")
        if {p.name for p in directory.iterdir()} != {p.name for p in programs}:
            raise ValueError("complete current Program membership changed")
        if any(p.parent != directory for p in programs):
            raise ValueError("Program pin outside exact captured directory")
    else:
        raise ValueError("genuinely captured Program presence state required")
    return ir, directory


def origin_count(path):
    _armed()
    value = _group(path)["currentOriginCount"]
    if type(value) is not int or value < 0:
        raise ValueError("genuinely observed current local-conversion census required")
    return value


def inputs():
    data = _armed()  # Called before output creation in both whole owners.
    paths = [TABLE, Path(__file__), Path(strict_guards.__file__), *current_vector_refusals.inputs()]
    for row in data["entries"]:
        paths.extend((_checked(row["original"]), _checked(row["current"])))
    paths.extend(_checked(r["source"]) for r in data["retained"])
    paths.extend(_checked(r["currentMutant"]) for r in data["mutations"])
    for group in data["goldens"]:
        paths.extend((_checked(group["originalIR"]), *[_checked(p) for p in group["originalPrograms"]]))
        original = next((r["original"] for r in data["entries"] if (r["family"], r["name"]) == (group["family"], group["name"])), None)
        if original is None:
            original = next(r["source"] for r in data["retained"] if (r["family"], r["name"]) == (group["family"], group["name"]))
        ir, directory = goldens(ROOT / original["path"])
        paths.extend((ir, *sorted(directory.glob("*.json")), _checked(group["currentGeneratedRust"])))
        sdk = group["currentSdkFiles"]
        if not isinstance(sdk, list) or not sdk:
            raise ValueError("complete genuinely captured SDK source pins required")
        names = [row["relative"] for row in sdk]
        if len(set(names)) != len(names) or any(Path(n).is_absolute() or ".." in Path(n).parts or Path(n).as_posix() != n for n in names):
            raise ValueError("unique canonical captured SDK members required")
        paths.extend(_checked(row["pin"]) for row in sdk)
        roots = group["currentRootBoundFiles"]
        if not isinstance(roots, list) or {r["relative"] for r in roots} != {"contract/Cargo.toml", "contract/index.js.map", "compiler/contract-manifest.json"} or len(roots) != 3:
            raise ValueError("exact captured root-context member domain required")
        if set(names) & {r["relative"] for r in roots}:
            raise ValueError("overlapping stable/root-bound SDK member domains")
        paths.extend(_checked(row["pin"]) for row in roots)
        if group["currentArtifacts"] is not None:
            paths.append(_checked(group["currentArtifacts"]))
    paths.extend(_checked(_armed()["activation"][key]) for key in
                 ["freshProducerDescriptor", "nativeLegacyWorkflowBinding", "currentRefusalTable", "diagnosticDonorTable", "privateLegacyOwnerBinding", "legacyDerivation", "legacyGenerator"])
    return list(dict.fromkeys(paths))


def current_mutant(path, old, new):
    row, current = _selection(path)
    mutation = next((m for m in _rows()["mutations"] if (m["family"], m["name"], m["originalOld"], m["originalNew"]) == (row["family"], row["name"], old, new)), None)
    if mutation is None:
        raise ValueError("source mutation outside exact original recipes")
    original = _checked(row["original"]).read_text()
    if original.count(old) != 1 or hashlib.sha256(original.replace(old, new).encode()).hexdigest() != mutation["originalMutantSHA256"]:
        raise ValueError("original producer mutation changed")
    selected = _checked(mutation["currentMutant"])
    text = current.read_text()
    if text.count(mutation["currentOld"]) != 1 or text.replace(mutation["currentOld"], mutation["currentNew"]) != selected.read_text():
        raise ValueError("typed producer mutation does not commute with the retained recipe")
    return selected


def original_current_refusals(directory):
    return [dict(row, source=_checked(row["source"])) for row in _rows()["originalCurrentRefusals"] if (ROOT / row["source"]["path"]).parent == directory]


def epoch(environment=None):
    environment = os.environ if environment is None else environment
    key = "COMPACT_VECTOR_FAMILY_SOURCE_EPOCH"
    if key in environment and environment[key] != TABLE_SHA256:
        raise ValueError("inherited vector-family epoch differs from the fixed current selection")
    inputs()  # All physical data/absence guards before selecting an epoch.
    return TABLE_SHA256


def artifacts(path):
    _armed()
    return _checked(_group(path)["currentArtifacts"])


def validate_sdk(path, generated):
    """Bind every captured SDK member and complete immutable contract namespace."""
    _armed()
    group = _group(path)
    goldens(path)
    generated = Path(generated)
    if not generated.is_absolute() or generated.resolve(strict=True) != generated or not stat.S_ISDIR(generated.lstat().st_mode):
        raise ValueError("canonical physical generated SDK root required")
    expected = {}
    for row in group["currentSdkFiles"]:
        relative = row["relative"]
        if relative in expected or Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ValueError("invalid captured SDK namespace")
        actual = Path(generated) / relative
        parent = Path(generated)
        for part in Path(relative).parts[:-1]:
            parent /= part
            if not stat.S_ISDIR(parent.lstat().st_mode):
                raise ValueError("physical generated SDK ancestors required")
        if not stat.S_ISREG(actual.lstat().st_mode) or actual.read_bytes() != _checked(row["pin"]).read_bytes():
            raise ValueError("complete captured SDK member differs: " + relative)
        expected[relative] = actual
    contract = Path(generated) / "contract"
    if not stat.S_ISDIR(contract.lstat().st_mode):
        raise ValueError("physical SDK contract root required")
    actual_names = set()
    for path in contract.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISREG(mode):
            actual_names.add(path.relative_to(generated).as_posix())
        elif not stat.S_ISDIR(mode):
            raise ValueError("aliased or special SDK member")
    root_rows = {r["relative"]: r for r in group["currentRootBoundFiles"]}
    for relative in root_rows:
        path = Path(generated) / relative
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError("physical root-context SDK member required")
    captured_cargo = tomllib.loads(_checked(root_rows["contract/Cargo.toml"]["pin"]).read_text())
    actual_cargo = tomllib.loads((Path(generated) / "contract/Cargo.toml").read_text())
    actual_runtime = actual_cargo["dependencies"]["midnight-compact-runtime"].pop("path")
    captured_cargo["dependencies"]["midnight-compact-runtime"].pop("path")
    if actual_runtime != str(ROOT / "runtime-rs") or actual_cargo != captured_cargo:
        raise ValueError("current runtime-root Cargo dependency or complete manifest structure changed")
    captured_map = json.loads(_checked(root_rows["contract/index.js.map"]["pin"]).read_bytes())
    actual_map = json.loads((Path(generated) / "contract/index.js.map").read_bytes())
    actual_root = actual_map.pop("sourceRoot")
    captured_map.pop("sourceRoot")
    if actual_root != str(ROOT) + "/" or actual_map != captured_map:
        raise ValueError("actual source-map root or complete map fields differ")
    # The existing original owner manifest checker authenticates this actual invocation's
    # entire manifest/asset bytes. No root-context artifact is rewritten or claimed golden-byte equal.
    if actual_names != ({n for n in expected if n.startswith("contract/")} | {n for n in root_rows if n.startswith("contract/")}):
        raise ValueError("complete captured SDK contract namespace differs")
    program = contract / "checked-programs"
    if group["currentProgramDirectoryState"] == "absent":
        try:
            program.lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError("genuinely absent generated Program directory changed")
    elif not stat.S_ISDIR(program.lstat().st_mode):
        raise ValueError("physical generated Program directory required")
