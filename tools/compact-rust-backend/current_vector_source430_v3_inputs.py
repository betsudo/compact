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

"""Join current Vector 120 source bytes to sealed Source430 predecessor bytes.

This is an unarmed source-input descriptor. It accepts no owner receipts and
cannot issue Source430, proof, native or application authority. The historical
PR831 entry, delegation and workflow remain a separate sealed domain.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import current_readable_raw_v3_selector as raw
import current_readable_raw_runtime_successor as source
import current_vector_native_120_profile as native


ROOT = Path(__file__).resolve().parents[2]
PREDECESSOR = {
    ".github/pr831-cohort-fixture/delegation.json": (37108, "bab5c0e3dfd72648749b611143ab34f362fde3c6943470358723d43f0b96324c"),
    ".github/pr831-cohort-fixture/delegation.json.asc": (870, "08c6594b67b8a92df0abee6f5caa21d3a18f3158756acaaf6de0720cd398c77a"),
    ".github/workflows/build-compiler.yml": (196370, "6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d"),
    ".github/scripts/source430_native_entry.py": (15432, "b0aa598cb43e85c486498c524a273489613e61bdb9d3605af96e4fabf04c90cc"),
    "tools/compact-rust-backend/source430_hydration.py": (48704, "819444746116c3a82ee0d5ceb8906bed0eac1e3074bc1b6e94fad3a9daa372d4"),
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def _git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def _identity():
    need(not _git("status", "--porcelain", "--untracked-files=normal"),
         "unarmed input join requires a clean source tree")
    head = _git("rev-parse", "HEAD").decode().strip()
    tree = _git("rev-parse", "HEAD^{tree}").decode().strip()
    need(len(head) == len(tree) == 40, "exact source head and tree required")
    return head, tree


def _predecessor(head):
    """Pin immutable predecessor bytes, without claiming its Root grant."""
    result = {}
    for name, (size, digest) in PREDECESSOR.items():
        body, physical = raw.v2._physical_file(name)
        expected = {"path": name, "bytes": size, "sha256": digest, "mode": "100644"}
        need(physical == expected and hashlib.sha256(body).hexdigest() == digest,
             "sealed PR831 predecessor bytes differ: " + name)
        need(_git("show", head + ":" + name) == body
             and source.committed_mode(ROOT, head, name) == "100644",
             "sealed PR831 predecessor commit differs: " + name)
        result[name] = expected
    return result


def inspect_unarmed(*, owner_receipts=(), source430_requested=False,
                    proof_requested=False, native_requested=False):
    """Authenticate source inputs while refusing any proposed admission."""
    need(type(owner_receipts) is tuple and not owner_receipts
         and source430_requested is False and proof_requested is False
         and native_requested is False,
         "owner receipts and Source430/proof/native requests require a new delegation")
    head, tree = _identity()
    descriptor = native.inspect_unarmed()
    need(descriptor["profile"] == native.PROFILE
         and descriptor["state"] == "UNARMED_SOURCE_DESCRIPTOR"
         and descriptor["source69SHA256"] == native.SOURCE69
         and descriptor["runtimeSources"] == 120
         and all(descriptor[key] is False for key in (
             "qualified", "nativeLinuxQualified", "proofExecuted", "source430Issued")),
         "current Vector native descriptor must remain unarmed")
    owners = descriptor["owners"]
    need(set(owners) == {"literal", "product"}
         and (owners["literal"]["sources"], owners["literal"]["cases"]) == (31, 50)
         and (owners["product"]["sources"], owners["product"]["cases"]) == (25, 32),
         "complete original Vector owner rosters required")
    table, authority = raw._v3_table()
    need(len(table["sources"]) == 22 and len(table["owners"]) == 25
         and authority[0]["path"] == raw.AUTHORITY
         and authority[1]["path"] == raw.SIGNATURE,
         "signed RAW-only authority or selected roster differs")
    need(descriptor["sdkSubject"]["path"] == native.sdk.AUTHORITY
         and descriptor["sdkSignature"]["path"] == native.sdk.SIGNATURE,
         "signed SDK expectation identity differs")
    predecessor = _predecessor(head)
    need(_identity() == (head, tree), "unarmed source inputs changed during inspection")
    return {
        "schema": "compact-vector-source430-v3-unarmed-inputs/v1",
        "status": "UNARMED_BYTE_INPUT_CANDIDATE", "head": head, "tree": tree,
        "scope": "SOURCE_BYTES_ONLY_NO_ADMISSION",
        "compilerSource69SHA256": descriptor["source69SHA256"],
        "compilerSources": 69, "runtimeSources": 120, "contextSources": 189,
        "addedRuntimePaths": list(source.ADDED),
        "changedRuntimePaths": list(source.CHANGED),
        "rawAuthority": {"subject": authority[0], "signature": authority[1],
                         "grant": "RAW_OUTPUT_EXPECTATIONS_ONLY"},
        "sdkAuthority": {"subject": descriptor["sdkSubject"],
                         "signature": descriptor["sdkSignature"],
                         "grant": "VECTOR_READABLE_SDK_EXPECTATIONS_ONLY"},
        "originalOwners": owners, "predecessorBytesOnly": predecessor,
        "acceptedOwnerReceipts": 0, "qualified": False,
        "source430Issued": False, "proofExecuted": False,
        "nativeLinuxQualified": False, "fundedApplicationQualified": False,
        "publicEntryPointQualified": False, "twoContractQualified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = inspect_unarmed()
    if args.report is not None:
        output = args.report.absolute()
        need(not output.exists() and not output.is_relative_to(ROOT)
             and output.parent.resolve(strict=True) == output.parent,
             "fresh external unarmed report path required")
        with output.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
