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
"""One fixed Fold diagnostic donor, independent of positive family rosters."""
import hashlib
import json
from pathlib import Path
import current_strict_sources as strict_guards
from current_strict_sources import ROOT, _checked, _file_stat

TABLE = ROOT / "tools/compact-rust-backend/tests/vector-family-current/diagnostic-donors.json"
TABLE_SHA256 = "ffd79cda105cd5e64d86a0da8e2cc8369e5b7af549f7c3cd7a7bcca4b62892f1"

def _row():
    _file_stat(TABLE)
    body = TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != TABLE_SHA256:
        raise ValueError("fixed diagnostic donor table changed")
    data = json.loads(body)
    if data["schema"] != "finite-fold-vector-diagnostic-donor/v1" or len(data["entries"]) != 1:
        raise ValueError("exact one finite Fold diagnostic required")
    row = data["entries"][0]
    if row["original"]["path"] != "examples/rust_backend/fold_vector_result_widening/helper.compact" or row["current"]["path"] != "tools/compact-rust-backend/tests/vector-family-current/diagnostics/fold_vector_result_widening/helper.compact":
        raise ValueError("diagnostic outside the fixed separate donor")
    original, current = _checked(row["original"]), _checked(row["current"])
    text = original.read_text()
    for edit in row["exactCasts"]:
        if text.count(edit["old"]) != 1:
            raise ValueError("exact diagnostic cast premise changed")
        text = text.replace(edit["old"], edit["new"])
    if text != current.read_text() or original.name != current.name:
        raise ValueError("whole diagnostic source inverse or basename changed")
    mutant = text
    for edit in row["mutation"]["exactReplacements"]:
        if mutant.count(edit["old"]) != edit["count"]:
            raise ValueError("exact original donor topology mutation changed")
        mutant = mutant.replace(edit["old"], edit["new"])
    if hashlib.sha256(mutant.encode()).hexdigest() != row["mutation"]["currentMutantSHA256"]:
        raise ValueError("whole typed diagnostic mutant changed")
    return row, original, current

def source(path):
    """Capture-only source selection carries no model qualification."""
    row, original, current = _row()
    supplied = Path(path).absolute()
    if supplied != original or supplied.resolve(strict=True) != supplied:
        raise ValueError("source outside the exact Fold diagnostic donor")
    return current

def inputs():
    """Whole proof wrappers must fail before output while donor is unbound."""
    row, original, current = _row()
    pin = row["freshModelObservation"]
    if pin is None:
        raise ValueError("Fold diagnostic model observation UNBOUND; no proof-owner output")
    observation = _checked(pin)
    model = json.loads(observation.read_bytes())
    if model["schema"] != "fold-length16-diagnostic-model-observation/v1" or model["sourceSHA256"] != row["current"]["sha256"] or model["mutantSHA256"] != row["mutation"]["currentMutantSHA256"] or model["profileFlags"] != row["profileFlags"]:
        raise ValueError("fresh diagnostic source/profile/model binding differs")
    if model["circuit"] != "run_field" or type(model["k"]) is not int or model["k"] <= 8 or type(model["rows"]) is not int or model["rows"] <= 0 or model["keysCreated"] is not False or model["proofsCreated"] is not False:
        raise ValueError("genuine diagnostic over-cap-before-key model required")
    # Model values and complete generated input pins are supplied only by actual
    # current compiler/ZKIR observation. No portable geometry is invented here.
    artifacts = model["generatedInputs"]
    if not isinstance(artifacts, list) or not artifacts or len({p["path"] for p in artifacts}) != len(artifacts):
        raise ValueError("complete unique diagnostic generated input pins required")
    return [TABLE, Path(__file__), Path(strict_guards.__file__), original, current,
            observation, *[_checked(p) for p in artifacts]]
