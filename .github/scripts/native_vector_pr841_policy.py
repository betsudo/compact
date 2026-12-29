#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Unarmed source contract for a separately signed PR841 native Vector cohort.

This module only checks checked-in input identities. The PR831 Root delegation
and entry remain immutable. A later closed native caller must authenticate its
own Root signature, current workflow, same-run service and owner receipts before
it can issue any native prerequisite. Nothing here delegates that action.
"""

import hashlib
import json
import os
from pathlib import Path
import stat

PROFILE = "pr841-runtime120-v1"
SCHEMA = "unarmed-pr841-runtime120-native-cohort/v1"
SOURCE69 = "8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c"
RUNTIME120 = "1b08e84a9ae17d4886f4879c77d2b8512d18428e614a331a116f87c2afb2e549"
COHORT = ".github/vector-native-pr841-v1/cohort-context.UNARMED.json"
SOURCE430 = {
    "subjectPath": ".github/pr841-source430-fixture/delegation.json",
    "signaturePath": ".github/pr841-source430-fixture/delegation.json.asc",
    "expectedRolesPath": ".github/pr841-source430-fixture/expected-roles.json",
    "schema": "root-delegated-pr841-runtime120-source430-hydration-policy/v1",
    "scope": "BYTE_INPUT_CONSISTENCY_ONLY",
    "state": "ABSENT_UNISSUED",
}
EXPECTATIONS = {
    "raw": ("compact-current-raw-v3-output-authority/v1", "RAW_OUTPUT_EXPECTATIONS_ONLY"),
    "sdk": ("compact-readable-sdk-runtime120-output-authority/v1", "READABLE16_ORIGINAL_GOLDEN_EXPECTATIONS_ONLY"),
    "vectorX86": ("compact-vector-runtime120-native-x86-expectations/v1", "VECTOR56_NATIVE_X86_ORIGINAL_OUTPUT_EXPECTATIONS_ONLY"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "duplicate PR841 native JSON field")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def physical(root, name):
    """Read an ordinary, unaliased repository file through no-follow paths."""
    require(type(name) is str and name and not name.startswith("/")
            and all(part not in ("", ".", "..") for part in name.split("/")),
            "relative PR841 native input path required")
    root = Path(root).absolute()
    require(root.resolve(strict=True) == root, "physical PR841 checkout required")
    current = root
    for part in name.split("/")[:-1]:
        current /= part
        state = current.lstat()
        require(stat.S_ISDIR(state.st_mode) and not stat.S_ISLNK(state.st_mode),
                "physical PR841 input parent required")
    path = current / name.split("/")[-1]
    state = path.lstat()
    require(stat.S_ISREG(state.st_mode) and state.st_nlink == 1
            and 0 < state.st_size <= 4 * 1024**2,
            "bounded ordinary PR841 input required")
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                       s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        require(stamp(os.fstat(fd)) == stamp(state), "PR841 input rebound")
        raw = bytearray()
        while chunk := os.read(fd, min(65536, state.st_size + 1 - len(raw))):
            raw.extend(chunk)
        require(len(raw) == state.st_size
                and stamp(os.fstat(fd)) == stamp(path.lstat()) == stamp(state),
                "PR841 input changed during read")
    finally:
        os.close(fd)
    return bytes(raw), {"path": name, "bytes": len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "mode": "100" + format(stat.S_IMODE(state.st_mode), "03o")}


def check_role(root, expected):
    require(type(expected) is dict and set(expected) == {"path", "bytes", "sha256", "mode"},
            "exact PR841 role pin required")
    raw, actual = physical(root, expected["path"])
    require(actual == expected, "PR841 role bytes or mode differ: " + expected["path"])
    return raw


def inspect(root, cohort=None):
    """Check all 69+120 source and signed-expectation *file* pins, without GO."""
    root = Path(root).absolute()
    if cohort is None:
        cohort = decode(physical(root, COHORT)[0])
    require(type(cohort) is dict and set(cohort) == {
        "schema", "profile", "state", "qualified", "nativeLinuxQualified",
        "source69SHA256", "runtime120SHA256", "sourceCandidate", "sourceView",
        "expectations", "source430Future", "historicalPR831", "tsRuntime",
        "vectorTable", "originalOwnerSources", "counts", "notQualifiedFor",
    }, "exact unarmed PR841 cohort fields required")
    require(cohort["schema"] == SCHEMA and cohort["profile"] == PROFILE
            and cohort["state"] == "UNARMED_SOURCE_ONLY"
            and cohort["qualified"] is False and cohort["nativeLinuxQualified"] is False
            and cohort["source69SHA256"] == SOURCE69
            and cohort["runtime120SHA256"] == RUNTIME120
            and cohort["counts"] == {"compilerSources": 69, "runtimeSources": 120,
                                      "contextSources": 189, "originalVectorCases": 56,
                                      "originalOwnerFamilies": 2}
            and cohort["source430Future"] == SOURCE430
            and cohort["notQualifiedFor"] == ["SOURCE430_ISSUANCE", "NATIVE_X86",
                "SDK_EXECUTION", "VECTOR_PROOFS", "FUNDED_APPLICATION",
                "PUBLIC_ENTRYPOINT", "TWO_CONTRACT_FINALIZATION", "MERGE"],
            "PR841 source cohort is armed, mixed or outside scope")
    candidate = decode(check_role(root, cohort["sourceCandidate"]))
    view = decode(check_role(root, cohort["sourceView"]))
    require(candidate.get("schema") == "compact-current-readable-raw-runtime-source-candidate/v1"
            and candidate.get("status") == "SOURCE_ONLY_UNQUALIFIED"
            and candidate.get("compilerSource69") == SOURCE69
            and candidate.get("runtimeSourceCount") == 120
            and candidate.get("contextSourceCount") == 189
            and view.get("schema") == "compact-current-readable-raw-runtime-projected-view/v1"
            and view.get("status") == "UNARMED_DATA_REVIEWED"
            and view.get("projectedCounts", {}).get("runtimeSources") == 120
            and all(view.get(key) is False for key in
                    ("qualified", "rawSelectorArmed", "source430Issued", "proofExecuted")),
            "unarmed 69+120 candidate/view required")
    rows = candidate.get("runtimePins")
    require(type(rows) is list and len(rows) == 120
            and len({row.get("path") for row in rows if type(row) is dict}) == 120
            and hashlib.sha256(canonical(rows)).hexdigest() == RUNTIME120,
            "complete exact 120 runtime source roster required")
    for row in rows:
        check_role(root, row)
    source69 = decode(physical(root, ".github/scheme-ci/current.json")[0])["source69"]
    require(type(source69) is list and len(source69) == 69
            and len({row.get("path") for row in source69 if type(row) is dict}) == 69,
            "complete compiler69 source roster required")
    source_rows = []
    for row in source69:
        _, pin = physical(root, row["path"])
        require(row["mode"] == int(pin["mode"][-3:], 8),
                "compiler69 source mode differs")
        source_rows.append({key: pin[key] for key in ("path", "bytes", "sha256")})
    require(hashlib.sha256(canonical(sorted(source_rows, key=lambda row: row["path"]))).hexdigest() == SOURCE69,
            "actual compiler69 source epoch differs")
    ts_runtime = decode(check_role(root, cohort["tsRuntime"]))
    require(ts_runtime.get("version") == "0.18.0"
            and type(ts_runtime.get("rows")) is list
            and len(ts_runtime["rows"]) == 437,
            "distinct signed TS437 runtime input required for original owners")
    vector_table = decode(check_role(root, cohort["vectorTable"]))
    require(cohort["vectorTable"]["path"] ==
            "tools/compact-rust-backend/tests/vector-family-current/sources.json"
            and type(vector_table.get("entries")) is list
            and type(vector_table.get("retained")) is list
            and len(vector_table["entries"]) + len(vector_table["retained"]) == 56,
            "original 56-case Vector source table required")
    owner_sources = cohort["originalOwnerSources"]
    require(type(owner_sources) is dict and set(owner_sources) == {"product", "literal"}
            and {name: row.get("originalCases") for name, row in owner_sources.items()}
            == {"product": 25, "literal": 31},
            "both exact original owner case families required")
    for name, script in (("product", "check_stateful_product_vector_widening.py"),
                         ("literal", "check_direct_stateful_vector_literal_returns.py")):
        role = owner_sources[name]
        require(type(role) is dict and set(role) == {"source", "originalCases"}
                and role["source"]["path"] == "tools/compact-rust-backend/" + script,
                "original Vector owner source role differs")
        check_role(root, role["source"])
    expectations = cohort["expectations"]
    require(type(expectations) is dict and set(expectations) == set(EXPECTATIONS),
            "three separate expectation roles required")
    for name, (schema, grant) in EXPECTATIONS.items():
        role = expectations[name]
        require(type(role) is dict and set(role) == {"subject", "signature"}
                and role["signature"]["path"] == role["subject"]["path"] + ".asc",
                "detached PR841 expectation role required")
        subject = decode(check_role(root, role["subject"]))
        check_role(root, role["signature"])
        require(subject.get("schema") == schema and subject.get("grant") == grant
                and subject.get("repository") == "betsudo/compact"
                and subject.get("sourceView", subject.get("basisView")) == cohort["sourceView"]
                and subject.get("qualified", False) is False,
                "signed expectation scope or source view differs: " + name)
    legacy = cohort["historicalPR831"]
    require(type(legacy) is dict and set(legacy) == {"subject", "signature", "entry"},
            "historical PR831 preservation pins required")
    for pin in legacy.values():
        check_role(root, pin)
    require(legacy["subject"]["path"] == ".github/vector-native-pr831-v1/delegation.json"
            and legacy["entry"]["path"] == ".github/scripts/native_vector_entry.py",
            "historical policy/entry paths changed")
    for name in (SOURCE430["subjectPath"], SOURCE430["signaturePath"],
                 SOURCE430["expectedRolesPath"]):
        require(not (root / name).exists(), "Source430 successor must remain unissued in this source slice")
    return {"schema": SCHEMA, "profile": PROFILE, "status": "UNARMED_SOURCE_ONLY",
            "compilerSource69": SOURCE69, "runtime120SHA256": RUNTIME120,
            "runtimeSourcesChecked": 120, "tsRuntimeFilesPinned": 437,
            "originalOwnerCasesPinned": {"product": 25, "literal": 31},
            "expectationSubjectsPinned": sorted(EXPECTATIONS),
            "source430Issued": False, "nativeLinuxQualified": False,
            "sdkExecuted": False, "proofExecuted": False, "qualified": False}


def require_native_authority(*_args, **_kwargs):
    raise ValueError("PR841 native policy is unarmed: Root signed subject and workflow are absent")
