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

"""Two explicit native/default current pairs; historical packages remain separate."""
import hashlib
import json
import os
from pathlib import Path
import source_consumer_gate

ROOT = Path(__file__).resolve().parents[3]
PAIRS = {
    "call-arg": ("examples/rust_backend/call_arg_declared_type.compact",
                 "examples/rust_backend/call_arg_declared_type.ledger9.compact"),
    "witness-vector-action": ("examples/rust_backend/witness_vector_action.compact",
                              "examples/rust_backend/witness_vector_action.ledger9.compact"),
    "inline-type-scope": ("examples/rust_backend/inline_type_scope_oracle.compact",
                          "examples/rust_backend/inline_type_scope_oracle.ledger9.compact"),
    "ternary-cond": ("examples/rust_backend/ternary_cond_oracle.compact",
                     "examples/rust_backend/ternary_cond_oracle.ledger9.compact"),
}


_RAW_AUTHORITY = None


def _current_raw_authority():
    """Default closed historical graph does not import the current overlay."""
    global _RAW_AUTHORITY
    if _RAW_AUTHORITY is None:
        if "COMPACT_CURRENT_READABLE_RAW_EPOCH" not in os.environ:
            return None
        if os.environ["COMPACT_CURRENT_READABLE_RAW_EPOCH"].startswith("pr841-runtime120-v1:"):
            import current_readable_raw_proof_runtime120 as current_raw
        else:
            import current_readable_raw as current_raw
        _RAW_AUTHORITY = current_raw
    _RAW_AUTHORITY.selected()  # Refuse marker removal/mutation after selection.
    return _RAW_AUTHORITY


def _formatted_fixture(authority, original, owner, baseline, pin):
    if authority is None:
        return original
    if os.environ.get("COMPACT_CURRENT_READABLE_RAW_EPOCH", "").startswith("pr841-runtime120-v1:"):
        authority.selected()
        return original  # No formatted-library grant in the PR841 RAW policy.
    return authority.expected_formatted(owner, baseline, pin)


def registration(family):
    original, current = PAIRS[family]
    return source_consumer_gate.paired_current_registration(ROOT, original, current)


def check_artifacts(output, family, selected, *, run):
    original, current = PAIRS[family]
    if selected.source != ROOT / original or selected.compile_source != ROOT / current:
        raise ValueError("exact native pair source roles required")
    baseline = (ROOT / ("tools/compact-rust-backend/tests/" + family + "-current-typed-native-artifacts.json")).read_bytes()
    descriptor = json.loads(baseline)
    if (descriptor["schema"] != "compact-current-typed-native-pair-artifacts/v1"
            or descriptor["originalSourceSHA256"] != selected.source_sha256
            or descriptor["currentSourceSHA256"] != selected.compile_source_sha256):
        raise ValueError("current native pair source binding differs")
    expected_artifacts = descriptor["artifacts"]
    authority = _current_raw_authority()
    if authority is not None:
        expected_artifacts = authority.expected_artifacts(
            "typed:" + family, baseline, expected_artifacts)
    for path, expected in expected_artifacts.items():
        if hashlib.sha256((output / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"current native pair artifact differs: {path}")
    compiled = ROOT / descriptor["compiledLibrary"]["path"]
    expected = descriptor["compiledLibrary"]["sha256"]
    if hashlib.sha256(compiled.read_bytes()).hexdigest() != expected:
        raise ValueError("current native pair compiled fixture changed")
    formatted = output.with_name(output.name + "-current-formatted.rs")
    with formatted.open("xb") as stream:
        stream.write((output / "contract/lib.rs").read_bytes())
    run("rustfmt", "--edition", "2024", str(formatted))
    # The new grant selects raw bytes only. Formatting must still equal the
    # independently retained flat fixture; it is never selected by RAW policy.
    expected_formatted = _formatted_fixture(
        authority, compiled.read_bytes(), "typed:" + family, baseline,
        dict(descriptor["compiledLibrary"], mode="100644"))
    if formatted.read_bytes() != expected_formatted:
        raise ValueError("current native pair generated code differs from selected compiled fixture")
    source_consumer_gate.check_input_fingerprints([selected])
