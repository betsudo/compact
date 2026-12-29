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
import shutil
import tomllib
from pathlib import Path
import current_strict_sources as strict_guards
import current_vector_refusals
from current_strict_sources import ROOT, _file_stat, _checked

TABLE = ROOT / "tools/compact-rust-backend/tests/vector-family-current/sources.json"
TABLE_SHA256 = "4ccb963a493e6761c6ec1d8dfe461f79d0ad746e0d148b4f88256f00aa7d17c3"

# The default legacy/native closed import domain never loads the additive helper.
_RAW_COMPANION = None


def _readable_raw_authority():
    global _RAW_COMPANION
    if _RAW_COMPANION is None and "COMPACT_CURRENT_READABLE_RAW_EPOCH" in os.environ:
        if os.environ["COMPACT_CURRENT_READABLE_RAW_EPOCH"].startswith("pr841-runtime120-v1:"):
            import current_readable_raw_proof_runtime120 as current_raw
        else:
            import current_readable_raw as current_raw
        _RAW_COMPANION = current_raw
    if _RAW_COMPANION is not None:
        _RAW_COMPANION.selected()  # A selected marker cannot disappear or change later.
    return _RAW_COMPANION

# The immutable 430 capture retains compiler 0.31.225. Current metadata must
# name the exact current compiler source; all remaining captured bytes stay fixed.
_CURRENT_METADATA_VERSION = "0.31.227"
_CURRENT_METADATA_SOURCE = {
    "path": "compiler/compiler-version.ss", "bytes": 1083,
    "sha256": "8878ec30c09ec093398149cea63c3e12650842e8ed6cf4c46f9ddb0c7f1ef7bc",
    "mode": "100644",
}


def _metadata_compiler_version():
    _checked(_CURRENT_METADATA_SOURCE)
    return _CURRENT_METADATA_VERSION


def _metadata_expected_body(relative, captured, version):
    fields = {
        "compiler/contract-info.json": b'"compiler-version": "0.31.225"',
        "compiler/rust-compatibility.json": b'"compact": "0.31.225"',
    }
    if relative not in fields:
        return captured
    old = fields[relative]
    if version != _metadata_compiler_version() or captured.count(old) != 1:
        raise ValueError("exact captured/current compiler metadata source required")
    return captured.replace(old, old.replace(b"0.31.225", version.encode()), 1)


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


def _active(environment=None):
    environment = os.environ if environment is None else environment
    if environment.get("COMPACT_VECTOR_QUALIFICATION_PROFILE") == "pr841-runtime120-v1":
        import current_vector_pr841_qualification as qualification
    else:
        import current_vector_qualification as qualification
    data, selected_epoch, dependencies = qualification.selected_effective_selection(
        _rows(), root=ROOT, environment=environment)
    if data["armState"] != "BOUND_FRESH_PRODUCER_CAPTURES_RUST_AND_NATIVE_LEGACY_BINDINGS":
        raise ValueError("current vector-family captures and Rust/proof bindings are unbound")
    activation = data["activation"]
    for key in ["freshProducerDescriptor", "nativeLegacyWorkflowBinding", "currentRefusalTable", "diagnosticDonorTable", "privateLegacyOwnerBinding", "legacyDerivation", "legacyGenerator", "legacyCurrentContextAdapter"]:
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
    return data, selected_epoch, dependencies


def _armed():
    return _active()[0]


def goldens(path):
    _armed()
    return _goldens(path)


def _goldens(path):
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
    return _origin_count(path)


def _origin_count(path):
    value = _group(path)["currentOriginCount"]
    if type(value) is not int or value < 0:
        raise ValueError("genuinely observed current local-conversion census required")
    return value


def inputs():
    data, _, dependencies = _active()  # Proof/default remains closed until all roles bind.
    paths = [*_reference_inputs(data), *dependencies]
    paths.extend(_checked(data["activation"][key]) for key in
                 ["freshProducerDescriptor", "nativeLegacyWorkflowBinding"])
    return list(dict.fromkeys(paths))


def _reference_inputs(data):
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
        ir, directory = _goldens(ROOT / original["path"])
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
    paths.extend(_checked(data["activation"][key]) for key in
                 ["currentRefusalTable", "diagnosticDonorTable", "privateLegacyOwnerBinding", "legacyDerivation", "legacyGenerator", "legacyCurrentContextAdapter"])
    companion = _readable_raw_authority()
    if companion is not None:
        paths.extend(companion.inputs())  # Original initial/final Source snapshots include all new pins.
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
    if environment.get("COMPACT_VECTOR_QUALIFICATION_PROFILE") == "pr841-runtime120-v1":
        import current_vector_pr841_qualification as qualification
    else:
        import current_vector_qualification as qualification
    _, selected, _ = qualification.selected_effective_selection(
        _rows(), root=ROOT, environment=environment, qualify=False)
    key = "COMPACT_VECTOR_FAMILY_SOURCE_EPOCH"
    if key in environment and environment[key] != selected:
        raise ValueError("inherited vector-family epoch differs from the fixed current selection")
    data, selected, _ = _active(environment)
    _reference_inputs(data)  # Complete physical/absence guards before selecting an epoch.
    return selected


def artifacts(path):
    _armed()
    return _checked(_group(path)["currentArtifacts"])


def validate_sdk(path, generated):
    """Bind every captured SDK member and complete immutable contract namespace."""
    _armed()
    return _validate_sdk(path, generated, compiler_version=_metadata_compiler_version())


def _validate_sdk(path, generated, *, compiler_version=None):
    if compiler_version is not None and compiler_version != _metadata_compiler_version():
        raise ValueError("current compiler metadata version differs from fixed source")
    group = _group(path)
    _goldens(path)
    generated = Path(generated)
    if not generated.is_absolute() or generated.resolve(strict=True) != generated or not stat.S_ISDIR(generated.lstat().st_mode):
        raise ValueError("canonical physical generated SDK root required")
    companion = _readable_raw_authority()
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
        captured = _checked(row["pin"]).read_bytes()
        expected_body = (captured if compiler_version is None else
                         _metadata_expected_body(relative, captured, compiler_version))
        if companion is not None and relative in {"contract/lib.rs", "compiler/rust-compatibility.json"}:
            expected_body = companion.expected_sdk_member(
                path, relative, captured, compiler_version, projected=expected_body)
        if not stat.S_ISREG(actual.lstat().st_mode) or actual.read_bytes() != expected_body:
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
    if companion is not None:
        captured_cargo["patch"] = companion.expected_cargo_patch(captured_cargo["patch"])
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


# This view admits only the two complete-source/API/refusal owners. It neither
# selects a proof epoch nor supplies a producer/native-legacy descriptor.
_RECIPE_NAMES = ("flake.nix", "flake.lock", "Cargo.lock",
                 "tools/compact-rust-backend/Cargo.lock", "compiler/compiler-version.ss")
_RECIPE_ARGUMENTS = ["build", "--offline", "--no-link", "--print-out-paths",
                     "--max-jobs", "0", "--builders", "", "--option", "substitute", "false", ".#compactc"]


def _physical(path, *, body=False):
    path = Path(path).absolute()
    if path.resolve(strict=True) != path:
        raise ValueError("canonical physical recipe input required")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("regular recipe input required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        state = lambda value: (value.st_dev, value.st_ino, value.st_mode,
                               value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        if state(opened) != state(before) or (body and before.st_size > 1024 * 1024):
            raise ValueError("recipe input rebound or oversized metadata")
        sha, chunks = hashlib.sha256(), []
        while chunk := os.read(fd, 1024 * 1024):
            sha.update(chunk)
            if body:
                chunks.append(chunk)
        if state(os.fstat(fd)) != state(before) or state(path.lstat()) != state(before):
            raise ValueError("recipe input changed during read")
    finally:
        os.close(fd)
    return (sha.hexdigest(), state(before)), b"".join(chunks)


def _recipe(receipt_path, head, tree):
    """Check the existing recorder's complete same-head evidence, without rerunning Nix.

    This is receipt consistency, not a signature/authentication or native claim.
    The recorder must first perform its real no-build/no-download realization.
    """
    states = {}

    def read(path, metadata=False):
        path = Path(path).absolute()
        value, raw = _physical(path, body=metadata)
        states[str(path)] = value
        return raw if metadata else value[0]

    receipt_path = Path(receipt_path).absolute()
    receipt = json.loads(read(receipt_path, True))
    if (receipt.get("format") != "compact-original-existing-compiler-recipe/v1"
            or receipt.get("status") != "passed" or receipt.get("head") != head or receipt.get("tree") != tree):
        raise ValueError("passed original recipe for the exact clean owner HEAD/tree required")
    git, nix = (Path(shutil.which(name) or "").resolve(strict=True) for name in ("git", "nix"))
    compiler = Path(receipt["compactc"]["path"])
    scheme = Path(receipt["compactc-scheme"]["path"])
    package = compiler.parent.parent
    if (compiler != package / "bin/compactc" or scheme != package / "bin/compactc-scheme"
            or receipt.get("store") != str(package) or not compiler.is_absolute()
            or not os.access(compiler, os.X_OK) or not os.access(scheme, os.X_OK)):
        raise ValueError("one real compiler package and Scheme sibling required")
    recorder = ROOT / "tools/compact-rust-backend/record_compiler_recipe.py"
    expected = [git, nix, compiler, scheme, recorder, *(ROOT / name for name in _RECIPE_NAMES)]
    pins = receipt["inputs_before_use"]
    if set(pins) != {str(p) for p in expected}:
        raise ValueError("exact original recorder tool/source input domain required")
    for path in expected:
        if read(path) != pins[str(path)]:
            raise ValueError("original recipe input changed: " + str(path))
    for key in ("compactc", "compactc-scheme"):
        if receipt[key]["sha256"] != pins[receipt[key]["path"]]:
            raise ValueError("compiler body disagrees with original recipe")
    command = [str(nix), *_RECIPE_ARGUMENTS]
    commands = receipt["commands"]
    if receipt.get("command") != command or len(commands) != 2:
        raise ValueError("exact offline no-build original realization required")
    raw_outputs = []
    for row, label, argv in zip(commands, ("existing-recipe", "compiler-version"),
                                (command, [str(compiler), "--version"])):
        if row.get("label") != label or row.get("command") != argv or row.get("exit") != 0:
            raise ValueError("complete successful original recorder commands required")
        outputs = []
        for stream in ("stdout", "stderr"):
            path = receipt_path.parent / (label + "." + stream)
            if row[stream] != str(path):
                raise ValueError("raw recorder output outside its exact receipt directory")
            raw = read(path, True)
            if hashlib.sha256(raw).hexdigest() != row[stream + "_sha256"]:
                raise ValueError("raw original recipe output changed")
            outputs.append(raw)
        raw_outputs.append(outputs[0].decode().strip())
    if raw_outputs[0] != str(package) or raw_outputs[1] != receipt.get("version") or not raw_outputs[1] or "\n" in raw_outputs[1]:
        raise ValueError("recorded package/version output differs from supplied compiler")
    return states


class _ApiSources:
    def __init__(self, receipt, head, tree):
        self._receipt, self._head, self._tree = receipt, head, tree
        self._states = _recipe(receipt, head, tree)

    def _unchanged(self):
        if _recipe(self._receipt, self._head, self._tree) != self._states:
            raise ValueError("original compiler recipe evidence changed during API qualification")

    def inputs(self):
        self._unchanged()
        return _reference_inputs(_rows())

    def recipe_inputs(self):
        self._unchanged()
        return {path: value[0] for path, value in self._states.items()}

    def goldens(self, path):
        return _goldens(path)

    def origin_count(self, path):
        return _origin_count(path)

    def validate_sdk(self, path, generated):
        self._unchanged()
        state, raw = _physical(self._receipt, body=True)
        if state != self._states[str(Path(self._receipt).absolute())]:
            raise ValueError("original compiler recipe changed before SDK metadata use")
        version = json.loads(raw)["version"]
        if version != _metadata_compiler_version():
            raise ValueError("recorded compiler version differs from fixed current metadata source")
        return _validate_sdk(path, generated, compiler_version=version)


def api_binding(compiler_receipt, *, head, tree, environment=None):
    environment = os.environ if environment is None else environment
    if "COMPACT_VECTOR_FAMILY_SOURCE_EPOCH" in environment:
        epoch(environment)  # Existing proof callers must still pass the original armed gate.
    view = _ApiSources(compiler_receipt, head, tree)
    view.inputs()  # Complete 56-source/SDK/Program/diagnostic physical guards before output.
    return view
