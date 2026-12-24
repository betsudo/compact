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

"""Finite current RAW-library expectation selection; historical defaults stay exact.

Table and body pins bind independently reviewed actual generation observations.
This selection grants no proof, native platform, or complete-owner qualification.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[2]
BASE_TABLE = ROOT / "tools/compact-rust-backend/tests/current-readable-raw-v1/manifest.json"
BASE_TABLE_SHA256 = "eafdcd207786236179f27a4f51e6778ed341ef16e8163e10d9b07d8f0665c222"
BASE_TABLE_BYTES = 453184
TABLE = ROOT / "tools/compact-rust-backend/tests/current-readable-raw-v2/manifest.json"
TABLE_SHA256 = "9786b595e1372e9606d3febfb044c1a5626785842ba212e201199ce49a42662b"
DATA_REVIEW_PIN = {
    "path": "tools/compact-rust-backend/tests/current-readable-raw-v2/data-review.json",
    "bytes": 1040, "mode": "100644",
    "sha256": "b19a3267e0acdf1221b06463e2657f5a7fc84f2d7a22f722d026e7c092fb4aa1",
}
CAPTURE_DATA_PIN = {
    "path": "tools/compact-rust-backend/tests/current-readable-raw-v2/capture-data.json",
    "bytes": 2188, "mode": "100644",
    "sha256": "a89cb6600e9d270cf2c47b3432c7f83b67ae1d8c930b3752d936711128d473f9",
}
OLD_SOURCE69 = "352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc"
CURRENT_SOURCE69 = "8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c"
MARKER = "COMPACT_CURRENT_READABLE_RAW_EPOCH"
_FIRST = object()
_UNSET = _FIRST


def _sha(body):
    return hashlib.sha256(body).hexdigest()


def _physical_file(relative):
    """Read one stable ordinary repository file and report its current pin."""
    relative = Path(relative)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError("invalid current RAW pin path")
    path = ROOT
    for part in relative.parts[:-1]:
        path /= part
        if not stat.S_ISDIR(path.lstat().st_mode):
            raise ValueError("physical current RAW pin ancestors required")
    path /= relative.name
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > 32 * 1024 * 1024:
        raise ValueError("physical current RAW pin identity differs")
    def stamp(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if stamp(os.fstat(fd)) != stamp(info):
            raise ValueError("current RAW pin rebound before read")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            body = stream.read(info.st_size + 1)
        if (len(body) != info.st_size
                or stamp(os.fstat(fd)) != stamp(info)
                or stamp(path.lstat()) != stamp(info)):
            raise ValueError("current RAW pinned bytes changed")
    finally:
        os.close(fd)
    return body, {"path": relative.as_posix(), "bytes": len(body),
                  "sha256": _sha(body),
                  "mode": "100755" if info.st_mode & 0o111 else "100644"}


def _physical(pin):
    """Authenticate expected bytes through the same stable physical reader."""
    body, actual = _physical_file(pin["path"])
    if any(actual[key] != pin[key] for key in actual):
        raise ValueError("physical current RAW pin identity differs")
    return body


def _base_pin():
    return {"path": BASE_TABLE.relative_to(ROOT).as_posix(), "bytes": BASE_TABLE_BYTES,
            "mode": "100644", "sha256": BASE_TABLE_SHA256}


def _compiler_epoch(data):
    runtime = {pin["path"] for pin in data["familySDK"]["sharedMetadata"]["runtimePins"]}
    contexts = {pin["path"]: pin for pin in data["contextPins"]}
    if (len(runtime) != 118 or len(contexts) != len(data["contextPins"])
            or len(contexts) != 187 or not runtime <= contexts.keys()):
        raise ValueError("exact 187 context and 118 runtime Source roles required")
    rows = sorted(({key: pin[key] for key in ("path", "bytes", "sha256")}
                   for path, pin in contexts.items() if path not in runtime),
                  key=lambda row: row["path"])
    if len(rows) != 69:
        raise ValueError("complete compiler69 bridge required")
    return _sha(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())


def _active_view():
    if TABLE_SHA256 is None:
        raise ValueError("current RAW capture authority is unsealed")
    wrapper = json.loads(_physical({"path": TABLE.relative_to(ROOT).as_posix(),
        "bytes": TABLE_BYTES, "sha256": TABLE_SHA256, "mode": "100644"}))
    if (set(wrapper) != {"schema", "sealState", "baseTable", "dataReview",
                         "compilerContextBridge", "scope"}
            or wrapper["schema"] != "current-readable-raw-byte-reuse/v2"
            or wrapper["sealState"] != "ACCEPTED_COMPLETE_ORDINARY_RAW_DATA_REUSE"
            or wrapper["baseTable"] != _base_pin()
            or wrapper["dataReview"] != DATA_REVIEW_PIN):
        raise ValueError("fixed RAW base/wrapper/Data reuse bridge required")
    data = json.loads(_physical(wrapper["baseTable"]))
    review = json.loads(_physical(wrapper["dataReview"]))
    if review["captureData"] != CAPTURE_DATA_PIN:
        raise ValueError("fixed physical capture Data premise required")
    capture = json.loads(_physical(review["captureData"]))
    bridge = wrapper["compilerContextBridge"]
    if (set(bridge) != {"previousSource69", "currentSource69", "replace"}
            or bridge["previousSource69"] != OLD_SOURCE69
            or bridge["currentSource69"] != CURRENT_SOURCE69
            or len(bridge["replace"]) != 1
            or review["schema"] != "accepted-ordinary-raw-byte-reuse-data/v1"
            or review["state"] != "ACCEPTED_COMPLETE_CONTEXT_DATA_ONLY"
            or review["oldSource69"] != OLD_SOURCE69
            or review["newSource69"] != CURRENT_SOURCE69
            or capture["schema"] != "complete-ordinary-raw-capture-data/v1"
            or capture["oldSource69"] != OLD_SOURCE69
            or capture["newSource69"] != CURRENT_SOURCE69
            or capture["originalDescriptorRows"] != 364
            or capture["allOriginalDescriptorOutcomesUnchanged"] is not True
            or data["captureContext"]["measuredSource69SHA256"] != OLD_SOURCE69
            or _compiler_epoch(data) != OLD_SOURCE69):
        raise ValueError("unknown or mixed compiler69 RAW reuse bridge")
    if (capture["payloads"] != {name: {"files": count, "wholeEqual": True}
            for name, count in (("RustLibraries", 76), ("IR", 76),
                                ("Programs", 91), ("ZKIR", 146))}
            or any(report[key] is not False for report in (review, capture)
                   for key in ("qualified", "source69Issued", "formatterReuseApproved",
                               "NixPackageRecipe", "SDKProofNativeX86Admission",
                               "publicEntryPointRealTwoContractHoldsReleased"))):
        raise ValueError("RAW byte reuse grants no broader qualification")
    replacement = bridge["replace"][0]
    if set(replacement) != {"previous", "current"}:
        raise ValueError("exact one RAW context replacement required")
    previous, current = replacement["previous"], replacement["current"]
    matches = [i for i, pin in enumerate(data["contextPins"]) if pin == previous]
    if (len(matches) != 1 or set(current) != {"path", "bytes", "sha256", "mode"}
            or previous["path"] != "compiler/rust-ir-passes.ss"
            or current["path"] != previous["path"]
            or previous["mode"] != current["mode"] or previous == current):
        raise ValueError("only the exact rust-ir-passes context may be replaced")
    # Previous pins are historical facts, never live physical requirements.
    # All captureContext, payload and owner fields keep their original identities.
    data["contextPins"][matches[0]] = current
    if _compiler_epoch(data) != CURRENT_SOURCE69:
        raise ValueError("active RAW compiler69 epoch differs")
    return data


def _table():
    data = _active_view()
    if (data["schema"] != "current-readable-raw-byte-authority/v1"
            or data["sealState"] != "ACCEPTED_ACTUAL_CAPTURE_DATA"
            or tuple(row["id"] for row in data["sources"]) != SOURCE_IDS
            or tuple(row["id"] for row in data["owners"]) != OWNER_IDS):
        raise ValueError("complete finite current RAW cohort required")
    for pin in data["contextPins"]:
        _physical(pin)
    source_ids = set(SOURCE_IDS)
    for row in data["sources"]:
        for pin in [row["sourcePin"], *row["originalPins"], *row["irPins"], *row["programPins"]]:
            _physical(pin)
        for key in ("currentRaw", "currentFormatted"):
            if row.get(key) is not None:
                _physical(row[key])
    for row in data["owners"]:
        if row["sourceID"] not in source_ids:
            raise ValueError("unknown current RAW source owner")
        for pin in [row["baseline"], *row["authorityPins"]]:
            _physical(pin)
    family = data["familySDK"]
    if (family["baseTableSHA256"] != "4ccb963a493e6761c6ec1d8dfe461f79d0ad746e0d148b4f88256f00aa7d17c3"
            or family["baseTable"]["sha256"] != family["baseTableSHA256"]
            or tuple(row["id"] for row in family["entries"]) != FAMILY_IDS
            or len(family["positiveDefinitions"]) != 2):
        raise ValueError("complete original positive family56 SDK authority required")
    _physical(family["baseTable"])
    for pin in family["positiveDefinitions"]:
        _physical(pin)
    for row in family["entries"]:
        for pin in [row["original"], row["current"], row["sourcePin"], row["currentRaw"],
                    *row["originalMemberPins"].values()]:
            _physical(pin)
        if row["current"] != row["sourcePin"]:
            raise ValueError("family current Source role differs")
        if row["originalMemberPins"]["contract/lib.rs"]["sha256"] != row["historicalLibrarySHA256"]:
            raise ValueError("family historical SDK library role differs")
    metadata = family["sharedMetadata"]
    body = _physical(metadata["current"])
    report = json.loads(body)
    runtime = {pin["path"]: pin["sha256"] for pin in metadata["runtimePins"]}
    if (len(runtime) != len(metadata["runtimePins"])
            or report["source_sha256"] != runtime
            or report["distribution"] != metadata["distribution"]
            or metadata["distribution"] != "shared-source"
            or report["compiler"]["compact"] != metadata["compilerVersion"]):
        raise ValueError("exact current shared runtime metadata context required")
    for pin in metadata["runtimePins"]:
        _physical(pin)
    bundled = metadata["bundled"]
    body = bundled["utf8"].encode()
    if (len(body) != bundled["bytes"] or _sha(body) != bundled["sha256"]
            or json.loads(body) != dict(report, distribution="bundled-source")):
        raise ValueError("exact whole bundled runtime metadata context required")
    cargo = family["cargoPatch"]
    if (set(cargo) != {"historical", "current"}
            or any(set(cargo[k]) != {"crates-io"} for k in cargo)
            or set(cargo["historical"]["crates-io"]) != set(cargo["current"]["crates-io"])
            or len(cargo["current"]["crates-io"]) != 17):
        raise ValueError("complete captured Cargo patch cohort required")
    return data


def selected():
    """Cache the exact marker, refusing absent/changed/mixed compiled selection."""
    global _FIRST
    marker = os.environ.get(MARKER)
    if _FIRST is _UNSET:
        _FIRST = marker
    elif marker != _FIRST:
        raise ValueError("current RAW marker changed during execution")
    if marker is None:
        return False
    if TABLE_SHA256 is None or marker != TABLE_SHA256:
        raise ValueError("unknown current RAW immutable epoch")
    _table()
    return True


def activate(enabled, environment):
    """Only the owning explicit CLI flag may arm a new current RAW subprocess."""
    if not enabled:
        if MARKER in environment:
            raise ValueError("explicit --current-readable-raw required")
        return
    _table()
    if MARKER in environment and environment[MARKER] != TABLE_SHA256:
        raise ValueError("inherited current RAW epoch differs")
    environment[MARKER] = TABLE_SHA256


def _owner(owner, baseline):
    data = _table()
    row = next((row for row in data["owners"] if row["id"] == owner), None)
    if row is None or _sha(baseline) != row["baseline"]["sha256"]:
        raise ValueError("current RAW owner or original descriptor differs")
    source = next(source for source in data["sources"] if source["id"] == row["sourceID"])
    return row, source


def expected_artifacts(owner, baseline, artifacts):
    """Return a fresh exact expected map, replacing only the declared library pin."""
    if not selected():
        return artifacts
    row, source = _owner(owner, baseline)
    if artifacts.get("contract/lib.rs") != row["historicalLibrarySHA256"]:
        raise ValueError("original RAW library descriptor differs")
    return dict(artifacts, **{"contract/lib.rs": source["currentRaw"]["sha256"]})


def expected_library(owner, historical):
    if not selected():
        return historical
    row, source = _owner(owner, historical)
    if _sha(historical) != row["historicalLibrarySHA256"]:
        raise ValueError("original whole RAW library differs")
    return _physical(source["currentRaw"])


def expected_formatted(owner, baseline, historical_pin):
    """Keep the old flat artifact authenticated even when selecting new formatted bytes."""
    old = _physical(historical_pin)
    if not selected():
        return old
    _, source = _owner(owner, baseline)
    if source["currentFormatted"] is None:
        raise ValueError("current formatted library authority absent")
    return _physical(source["currentFormatted"])




def inputs():
    """Complete finite selected physical input set for original pre/post snapshots."""
    if not selected():
        return []
    return authority_inputs()


def authority_inputs():
    """Validate physical active premises without arming the RAW marker.

    The wrapper's previous context row is a historical fact, not a live pin.
    Walk only the validated active view plus the explicit base/wrapper/Data files.
    """
    return sorted(ROOT / pin["path"] for pin in _authority_pins(_table()))


def _authority_pins(data):
    """Closed live physical census; previous bridge facts are never walked."""
    pins = {}
    def add(pin):
        expected = {key: pin[key] for key in ("path", "bytes", "sha256", "mode")}
        if expected["path"] in pins and pins[expected["path"]] != expected:
            raise ValueError("conflicting current RAW physical input roles")
        _physical(expected)
        pins[expected["path"]] = expected
    add(_base_pin())
    add({"path": TABLE.relative_to(ROOT).as_posix(), "bytes": TABLE_BYTES,
         "sha256": TABLE_SHA256, "mode": "100644"})
    add(DATA_REVIEW_PIN)
    add(CAPTURE_DATA_PIN)
    _, helper = _physical_file(Path(__file__).relative_to(ROOT).as_posix())
    add(helper)
    def collect(value):
        if isinstance(value, dict):
            if {"path", "bytes", "sha256", "mode"} <= value.keys():
                add(value)
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)
    collect(data)
    return [pins[path] for path in sorted(pins)]


def inspect_authority():
    """Inspect validated Source/Data premises without observing or arming RAW."""
    marker = os.environ.get(MARKER)
    if marker is not None and marker != TABLE_SHA256:
        raise ValueError("unknown current RAW inspection epoch")
    if _FIRST is not _UNSET and marker != _FIRST:
        raise ValueError("current RAW marker changed during inspection")
    data = _table()
    pins = _authority_pins(data)
    return {"schema": "compact-current-raw-authority-inspection/v1",
            "table": data, "inputs": pins}


def expected_sdk_member(path, relative, captured, compiler_version, *, projected=None):
    """Original whole member plus separate fixed current SDK domain; no normalization."""
    fallback = captured if projected is None else projected
    if not selected():
        return fallback
    family = _table()["familySDK"]
    path = Path(path)
    if not path.is_absolute() or not path.is_relative_to(ROOT):
        raise ValueError("exact original family Source path required")
    original = path.relative_to(ROOT).as_posix()
    matches = [row for row in family["entries"] if row["original"]["path"] == original]
    if len(matches) != 1:
        raise ValueError("Source outside exact current positive family56 SDK cohort")
    row = matches[0]
    baseline = row["originalMemberPins"].get(relative)
    if baseline is None or _physical(baseline) != captured:
        raise ValueError("original complete captured SDK member differs")
    if relative == "contract/lib.rs":
        return _physical(row["currentRaw"])
    if relative == "compiler/rust-compatibility.json":
        metadata = family["sharedMetadata"]
        if (baseline["sha256"] != metadata["historicalSHA256"]
                or compiler_version != metadata["compilerVersion"]):
            raise ValueError("original or current SDK metadata version context differs")
        return _physical(metadata["current"])
    return fallback

def expected_cargo_patch(captured):
    """Select the complete captured patch object; every other Cargo field stays original."""
    if not selected():
        return captured
    cargo = _table()["familySDK"]["cargoPatch"]
    if captured != cargo["historical"]:
        raise ValueError("original complete captured Cargo patch table differs")
    return json.loads(json.dumps(cargo["current"]))


def cargo_command(arguments, environment):
    """Expose the inert Cargo feature only on explicit proof-package commands."""
    args = list(map(str, arguments))
    marker = environment.get(MARKER)
    if marker is None:
        return args
    if TABLE_SHA256 is None or marker != TABLE_SHA256:
        raise ValueError("unknown current RAW Cargo epoch")
    _table()
    if not args or Path(args[0]).name != "cargo":
        return args
    verb = 2 if len(args) > 1 and args[1].startswith("+") else 1
    if len(args) <= verb or args[verb] not in {"build", "check", "clippy", "run"}:
        return args
    boundary = args.index("--") if "--" in args else len(args)
    options = args[verb + 1:boundary]
    packages = [options[i + 1] for i, item in enumerate(options[:-1])
                if item in {"-p", "--package"}]
    if packages != ["compact-rust-proof-smoke"]:
        return args
    return args[:boundary] + ["--features", "current-readable-raw"] + args[boundary:]


def owner_command(arguments, environment):
    """Explicitly pass the selection into either existing complete API child."""
    args = list(map(str, arguments))
    if environment.get(MARKER) is None:
        return args
    allowed = {"check_stateful_product_vector_widening.py",
               "check_direct_stateful_vector_literal_returns.py"}
    if len(args) > 1 and Path(args[1]).name in allowed:
        if "--current-readable-raw" not in args:
            args.append("--current-readable-raw")
    return cargo_command(args, environment)

def emit_rust():
    if not selected():
        raise ValueError("explicit current RAW build marker required")
    data = _table()
    # Literal byte arrays, never runtime file rendering or output-derived authority.
    print("const CURRENT_RAW_BINDINGS: &[RawBinding] = &[")
    for row in data["owners"]:
        source = next(s for s in data["sources"] if s["id"] == row["sourceID"])
        _physical(source["currentRaw"])
        print("RawBinding { owner: %s, baseline: %s, historical: %s, current: include_bytes!(%s) }," % (
            json.dumps(row["id"]), json.dumps(row["baseline"]["sha256"]),
            json.dumps(row["historicalLibrarySHA256"]), json.dumps(str(ROOT / source["currentRaw"]["path"]))))
    print("];")
    print("#[cfg(compact_vector_family_current)]")
    print("const CURRENT_RAW_SDK_BINDINGS: &[RawSdkBinding] = &[")
    for row in data["familySDK"]["entries"]:
        _physical(row["currentRaw"])
        print("RawSdkBinding { owner: %s, historical: %s, current: include_bytes!(%s) }," % (
            json.dumps(row["id"]), json.dumps(row["historicalLibrarySHA256"]),
            json.dumps(str(ROOT / row["currentRaw"]["path"]))))
    print("];")
    metadata = data["familySDK"]["sharedMetadata"]
    print("#[cfg(compact_vector_family_current)]")
    print("const CURRENT_RAW_SDK_METADATA_OLD: &str = %s;" % json.dumps(metadata["historicalSHA256"]))
    print("#[cfg(compact_vector_family_current)]")
    print("const CURRENT_RAW_SDK_METADATA: &[u8] = include_bytes!(%s);" %
          json.dumps(str(ROOT / metadata["current"]["path"])))


TABLE_BYTES = 1501
SOURCE_IDS = ('aggregate_literal_projection_widening-helper', 'current75-03', 'current75-52', 'current75-53', 'current75-55', 'current75-64', 'current75-72', 'current75-73', 'direct_stateful_vector_literal_returns-direct_branch_proofs', 'fold_vector_result_widening-helper', 'nested-inner_product_single', 'nested-nested_component_products', 'nested-witness_after', 'nested-witness_before', 'outer-checked_helper', 'outer-helper', 'outer-proof_candidate', 'stateful_local_vector_widening-proofs', 'stateful_product_vector_widening-proofs', 'stateful_vector_value_widening-proofs', 'struct_member_literal_widening-helper', 'vector_alias_source_widening-helper')
FAMILY_IDS = ('direct_stateful_vector_literal_returns/alias', 'direct_stateful_vector_literal_returns/alias_identity', 'direct_stateful_vector_literal_returns/checked', 'direct_stateful_vector_literal_returns/conditional_disclosed', 'direct_stateful_vector_literal_returns/direct_branch_proofs', 'direct_stateful_vector_literal_returns/direct_proofs', 'direct_stateful_vector_literal_returns/empty', 'direct_stateful_vector_literal_returns/guarded_after', 'direct_stateful_vector_literal_returns/guarded_before', 'direct_stateful_vector_literal_returns/helper_control', 'direct_stateful_vector_literal_returns/heterogeneous', 'direct_stateful_vector_literal_returns/ledger_read_literal', 'direct_stateful_vector_literal_returns/local', 'direct_stateful_vector_literal_returns/mixed_helper', 'direct_stateful_vector_literal_returns/mixed_parameter', 'direct_stateful_vector_literal_returns/nested', 'direct_stateful_vector_literal_returns/nonmutating', 'direct_stateful_vector_literal_returns/source_checked', 'direct_stateful_vector_literal_returns/state_condition', 'direct_stateful_vector_literal_returns/struct_explicit', 'direct_stateful_vector_literal_returns/struct_field', 'direct_stateful_vector_literal_returns/struct_identity', 'direct_stateful_vector_literal_returns/struct_unsigned', 'direct_stateful_vector_literal_returns/vector_explicit', 'direct_stateful_vector_literal_returns/vector_field', 'direct_stateful_vector_literal_returns/vector_identity', 'direct_stateful_vector_literal_returns/vector_thirteen', 'direct_stateful_vector_literal_returns/vector_unsigned', 'direct_stateful_vector_literal_returns/wide_struct', 'direct_stateful_vector_literal_returns/wide_vector', 'direct_stateful_vector_literal_returns/witness_literal', 'stateful_product_vector_widening/aliases', 'stateful_product_vector_widening/boolean_component', 'stateful_product_vector_widening/checked_helper', 'stateful_product_vector_widening/empty_product', 'stateful_product_vector_widening/field_product', 'stateful_product_vector_widening/helper', 'stateful_product_vector_widening/identity_control', 'stateful_product_vector_widening/local_field', 'stateful_product_vector_widening/local_product', 'stateful_product_vector_widening/local_scalar_control', 'stateful_product_vector_widening/multiple_local', 'stateful_product_vector_widening/nested_product', 'stateful_product_vector_widening/parameter', 'stateful_product_vector_widening/proofs', 'stateful_product_vector_widening/pure_control', 'stateful_product_vector_widening/read_only', 'stateful_product_vector_widening/scalar_result', 'stateful_product_vector_widening/stateful_helper', 'stateful_product_vector_widening/triple_product', 'stateful_product_vector_widening/unit_result', 'stateful_product_vector_widening/wide_local', 'stateful_product_vector_widening/witness_after', 'stateful_product_vector_widening/witness_before', 'stateful_product_vector_widening/witness_nested_after', 'stateful_product_vector_widening/witness_nested_before')
OWNER_IDS = ('family:direct_stateful_vector_literal_returns/direct_branch_proofs', 'family:stateful_product_vector_widening/proofs', 'nested:nested-component-products-family', 'nested:vector-component-products-inner-product-single', 'nested:vector-component-products-witness-after', 'nested:vector-component-products-witness-before', 'typed:call-arg', 'typed:coracle-concede', 'typed:coracle-guess', 'typed:coracle-start', 'typed:coracle-withdraw', 'typed:effectful-return', 'typed:field-observation', 'typed:inline-type-scope', 'typed:ternary-cond', 'typed:witness-vector-action', 'vector:aggregate_literal_projection_widening/helper', 'vector:fold_vector_result_widening/helper', 'vector:stateful_local_vector_widening/proofs', 'vector:stateful_vector_product_elements/checked_helper', 'vector:stateful_vector_product_elements/helper', 'vector:stateful_vector_product_elements/proof_candidate', 'vector:stateful_vector_value_widening/proofs', 'vector:struct_member_literal_widening/helper', 'vector:vector_alias_source_widening/helper')

def main(argv=None):
    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--emit-rust", action="store_true")
    selection.add_argument("--inspect-authority-json", action="store_true")
    args = parser.parse_args(argv)
    if args.emit_rust:
        emit_rust()
    else:
        print(json.dumps(inspect_authority(), sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
