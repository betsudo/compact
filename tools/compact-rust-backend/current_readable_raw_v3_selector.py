#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


"""Candidate v3 RAW dispatch, held until a signed RAW-only authority exists.

The v2 helper is a historical, independently pinned PR831 input. Keep its
bytes and behavior unchanged. The reviewed 189-source view explicitly excludes
RAW_SELECTOR, so inspecting that view must never arm this selector or confer
SDK, Source430, Vector, native, or proof authority.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import tempfile

import current_readable_raw as v2
import current_readable_raw_runtime_view as view


MARKER = v2.MARKER
V3_RAW_EPOCH = "v3-signed-raw-only:" + view.MANIFEST["sha256"]
AUTHORITY = "tools/compact-rust-backend/tests/current-readable-raw-v3/output-authority.json"
SIGNATURE = AUTHORITY + ".asc"
KEY = {"path": ".github/keys/ledger9-vector-source-signing.asc",
       "bytes": 1704, "sha256": "b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62",
       "mode": "100644"}
KEYRING = {"path": ".github/keys/ledger9-vector-source-signing.gpg",
           "bytes": 1198, "sha256": "ebf4f56c2a0374e51f43da72fa76e9df4e9faf94b9b8afb89f8aadf9450011c0",
           "mode": "100644"}
SIGNER = "F8851C118C66BF98DB9B1B5DB75A9FB8C6327844"
GPGV_BINARIES = {
    "Darwin/arm64": {"path": "/opt/homebrew/Cellar/gnupg/2.5.24_1/bin/gpgv",
                     "bytes": 557232,
                     "sha256": "e4596cdf9543e1d6349c775913ef1d19a8c9f428b86e936fb4aca2187660e97c"},
    "Linux/aarch64": {"path": "/usr/bin/gpgv", "bytes": 527184,
                       "sha256": "26999f2766739b3df31c6c355856440bbd7377a5a19ebcf3f6cfe4cfb3c42f69"},
    "Linux/x86_64": {"path": "/nix/store/hafxwi09djh8aknfm7lkii9qdnslv4hn-gnupg-2.4.8/bin/gpgv",
                     "bytes": 643472,
                     "sha256": "8737081eaa407f1588a36263d1d01391951863648328d2f899135cc9fa79668c"},
}
EXCLUDED = ("READABLE_SDK", "VECTOR_PROOFS", "SOURCE430", "SDK_PROOF_VERIFICATION",
            "FUNDED_APPLICATION", "PUBLIC_ENTRYPOINT", "TWO_CONTRACT_FINALIZATION",
            "NATIVE_LINUX_INTEGRATION", "CARGO_FEATURE", "GENERATED_RUST_BINDINGS",
            "FORMATTED_LIBRARY")
SELECTED_OWNER_ROWS = 25
SELECTED_SOURCE_ROWS = 22
REVIEWED_RAW_LIBRARIES = 76  # Includes family SDK rows excluded from this selector.
_UNSET = object()
_FIRST = _UNSET


def _checked_view():
    result = view.validate(view.load_manifest())
    if (result["status"] != "UNARMED_DATA_REVIEWED"
            or result["counts"] != view.COUNTS
            or any(result[key] is not False for key in (
                "qualified", "rawSelectorArmed", "source430Issued",
                "proofExecuted", "nativeLinuxQualified"))
            or "RAW_SELECTOR" not in view.EXCLUDED):
        raise ValueError("v3 RAW candidate has unsupported authority")
    return result


def inspect_v3_candidate():
    """Authenticate the finite data projection without granting selection."""
    result = _checked_view()
    return {key: result[key] for key in (
        "status", "checkedHead", "captureHeads", "counts", "qualified",
        "rawSelectorArmed", "source430Issued", "proofExecuted",
        "nativeLinuxQualified")}


def _decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate v3 RAW authority JSON field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def _verify_signature(subject, signature, keyring):
    """Verify the exact detached Root signature with the pinned public key."""
    binary = GPGV_BINARIES.get(platform.system() + "/" + platform.machine())
    if binary is None:
        raise ValueError("v3 RAW authority has no pinned platform verifier")
    path = Path(binary["path"])
    before = path.lstat()
    def stamp(info):
        return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
                info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
            or before.st_mode & 0o022 or before.st_size != binary["bytes"]):
        raise ValueError("v3 RAW GPGV executable identity differs")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if stamp(os.fstat(fd)) != stamp(before):
            raise ValueError("v3 RAW GPGV executable rebound before read")
        body = os.read(fd, binary["bytes"] + 1)
        stable = stamp(os.fstat(fd)) == stamp(before) == stamp(path.lstat())
    finally:
        os.close(fd)
    if (len(body) != binary["bytes"] or not stable
            or hashlib.sha256(body).hexdigest() != binary["sha256"]):
        raise ValueError("v3 RAW GPGV executable body differs")
    with tempfile.TemporaryDirectory(prefix="compact-raw-v3-gpgv-") as temporary:
        home = Path(temporary)
        (home / "keyring.gpg").write_bytes(keyring)
        (home / "subject.json").write_bytes(subject)
        (home / "subject.json.asc").write_bytes(signature)
        env = {"PATH": str(path.parent),
               "HOME": str(home), "GNUPGHOME": str(home), "LANG": "C", "LC_ALL": "C"}
        verified = subprocess.run(
            [str(path), "--homedir", str(home), "--keyring", str(home / "keyring.gpg"),
             "--status-fd", "1", str(home / "subject.json.asc"), str(home / "subject.json")],
            env=env, capture_output=True, timeout=30, check=False)
        if stamp(path.lstat()) != stamp(before):
            raise ValueError("v3 RAW GPGV executable changed during verification")
        if (verified.returncode or len(verified.stdout) > 65536
                or not re.search(rb"\[GNUPG:\] VALIDSIG " + SIGNER.encode() + rb" ", verified.stdout)):
            raise ValueError("signed v3 RAW-only output authority required")


def _v3_table():
    try:
        subject, subject_pin = v2._physical_file(AUTHORITY)
        signature, signature_pin = v2._physical_file(SIGNATURE)
    except OSError as error:
        raise ValueError("signed v3 RAW-only output authority required") from error
    if (len(subject) > 65536 or not signature or len(signature) > 65536
            or subject_pin["mode"] != "100644" or signature_pin["mode"] != "100644"):
        raise ValueError("bounded ordinary v3 RAW authority required")
    projection = _checked_view()
    policy = _decode(subject)
    code_pin = v2._physical_file(Path(__file__).relative_to(v2.ROOT).as_posix())[1]
    if (type(policy) is not dict or set(policy) != {
            "schema", "repository", "grant", "basisView", "selectorCode", "key", "keyring",
            "gpgvBinaries",
            "signer", "captureHeads", "selectedOwnerRows", "selectedSourceRows",
            "reviewedRawLibraries", "originalRefusals",
            "notQualifiedFor"}
            or policy["schema"] != "compact-current-raw-v3-output-authority/v1"
            or policy["repository"] != "betsudo/compact"
            or policy["grant"] != "RAW_OUTPUT_EXPECTATIONS_ONLY"
            or policy["basisView"] != view.MANIFEST
            or policy["selectorCode"] != code_pin
            or policy["key"] != KEY or policy["keyring"] != KEYRING
            or policy["gpgvBinaries"] != GPGV_BINARIES or policy["signer"] != SIGNER
            or policy["captureHeads"] != projection["captureHeads"]
            or policy["selectedOwnerRows"] != SELECTED_OWNER_ROWS
            or policy["selectedSourceRows"] != SELECTED_SOURCE_ROWS
            or policy["reviewedRawLibraries"] != REVIEWED_RAW_LIBRARIES
            or len(projection["table"]["owners"]) != SELECTED_OWNER_ROWS
            or len(projection["table"]["sources"]) != SELECTED_SOURCE_ROWS
            or policy["originalRefusals"] != 2
            or policy["notQualifiedFor"] != list(EXCLUDED)):
        raise ValueError("exact finite v3 RAW-only authority subject required")
    v2._physical(KEY)
    _verify_signature(subject, signature, v2._physical(KEYRING))
    return projection["table"], (subject_pin, signature_pin, KEY, KEYRING, view.MANIFEST, code_pin)


def _v3_owner(table, owner, baseline):
    row = next((item for item in table["owners"] if item["id"] == owner), None)
    if row is None or hashlib.sha256(baseline).hexdigest() != row["baseline"]["sha256"]:
        raise ValueError("v3 RAW owner or original descriptor differs")
    source = next(item for item in table["sources"] if item["id"] == row["sourceID"])
    return row, source


def _marker():
    global _FIRST
    marker = os.environ.get(MARKER)
    if _FIRST is _UNSET:
        _FIRST = marker
    elif marker != _FIRST:
        raise ValueError("current RAW marker changed during execution")
    return marker


def selected():
    marker = _marker()
    if marker is None:
        return v2.selected()
    if marker == v2.TABLE_SHA256:
        return v2.selected()
    if marker == V3_RAW_EPOCH:
        _v3_table()
        return True
    raise ValueError("unknown current RAW immutable epoch")


def activate(enabled, environment, *, raw_v3=False):
    """Only an explicit v3 request with signed RAW authority may arm a child."""
    if not raw_v3:
        return v2.activate(enabled, environment)
    if not enabled:
        raise ValueError("v3 RAW authority requires explicit selection")
    inherited = environment.get(MARKER)
    if inherited is not None and inherited != V3_RAW_EPOCH:
        raise ValueError("inherited current RAW epoch differs")
    _v3_table()
    environment[MARKER] = V3_RAW_EPOCH


def _output_selection():
    """A signed v3 grant is limited to RAW output expectations."""
    marker = _marker()
    if marker == V3_RAW_EPOCH:
        return _v3_table()[0]
    selected()
    return None


def expected_artifacts(owner, baseline, artifacts):
    table = _output_selection()
    if table is not None:
        row, source = _v3_owner(table, owner, baseline)
        if artifacts.get("contract/lib.rs") != row["historicalLibrarySHA256"]:
            raise ValueError("original RAW library descriptor differs")
        return dict(artifacts, **{"contract/lib.rs": source["currentRaw"]["sha256"]})
    return v2.expected_artifacts(owner, baseline, artifacts)


def expected_library(owner, historical):
    table = _output_selection()
    if table is not None:
        row, source = _v3_owner(table, owner, historical)
        if hashlib.sha256(historical).hexdigest() != row["historicalLibrarySHA256"]:
            raise ValueError("original whole RAW library differs")
        return v2._physical(source["currentRaw"])
    return v2.expected_library(owner, historical)


def expected_formatted(owner, baseline, historical_pin):
    if _marker() == V3_RAW_EPOCH:
        raise ValueError("v3 RAW authority excludes formatted library")
    _output_selection()
    return v2.expected_formatted(owner, baseline, historical_pin)


def inputs():
    if _marker() == V3_RAW_EPOCH:
        return authority_inputs()
    selected()
    return v2.inputs()


def authority_inputs():
    if _marker() == V3_RAW_EPOCH:
        table, extra = _v3_table()
        pins = {pin["path"]: pin for pin in (*v2._authority_pins(table), *extra)}
        return sorted(v2.ROOT / path for path in pins)
    return v2.authority_inputs()


def inspect_authority():
    if _marker() == V3_RAW_EPOCH:
        table, extra = _v3_table()
        pins = {pin["path"]: pin for pin in (*v2._authority_pins(table), *extra)}
        return {"schema": "compact-current-raw-v3-output-inspection/v1",
                "grant": "RAW_OUTPUT_EXPECTATIONS_ONLY", "table": table,
                "inputs": [pins[path] for path in sorted(pins)]}
    return v2.inspect_authority()


def expected_sdk_member(path, relative, captured, compiler_version, *, projected=None):
    if _marker() == V3_RAW_EPOCH:
        raise ValueError("v3 RAW authority excludes readable SDK")
    selected()
    return v2.expected_sdk_member(path, relative, captured, compiler_version,
                                  projected=projected)


def expected_cargo_patch(captured):
    if _marker() == V3_RAW_EPOCH:
        raise ValueError("v3 RAW authority excludes Cargo patch")
    selected()
    return v2.expected_cargo_patch(captured)


def cargo_command(arguments, environment):
    if environment.get(MARKER) == V3_RAW_EPOCH:
        raise ValueError("v3 RAW authority excludes Cargo feature")
    return v2.cargo_command(arguments, environment)


def owner_command(arguments, environment):
    if environment.get(MARKER) == V3_RAW_EPOCH:
        raise ValueError("v3 RAW authority excludes proof owner command")
    return v2.owner_command(arguments, environment)


def emit_rust():
    if _marker() == V3_RAW_EPOCH:
        raise ValueError("v3 RAW authority excludes generated Rust bindings")
    selected()
    return v2.emit_rust()
