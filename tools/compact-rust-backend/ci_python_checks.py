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

"""Public Python/sidecar checks, with explicit genuine-artifact skip accounting."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import re
import subprocess
import time
import unittest

ROOT = Path(__file__).resolve().parent
# Parent methods, not skip events: one method contains two skipped subtests.
MANUAL_GRAPH_METHODS = frozenset(
    "test_guarded_point_inputs.RetainedGraphInputTests." + name for name in (
        "test_alias_retarget_cannot_hide_selected_graph_mutation",
        "test_context_cleanup_preserves_original_failure_and_global_selection",
        "test_context_cleanup_rejects_graph_or_source_mutation",
        "test_current_nested_source_is_authenticated",
        "test_explicit_cli_selection_keeps_its_original_unpinned_input_flow",
        "test_graph_content_and_deletion_are_live",
        "test_matching_bytes_outside_graph_root_do_not_authorize_escape",
        "test_original_authority_files_cannot_be_replaced",
        "test_positive_receipt_has_original_identities_and_retained_scope",
    )) | frozenset(
    "test_guarded_point_zkir.GuardedPointGraphTests." + name for name in (
        "test_active_operand_cannot_change",
        "test_fresh_nested_graph_and_all_four_guard_valuations",
        "test_inner_guard_alone_cannot_replace_full_nested_guard",
        "test_masked_point_cannot_replace_raw_transcript_value",
        "test_missing_fix_is_not_accepted_as_unchanged_graph",
        "test_original_public_input_guard_cannot_change",
        "test_per_coordinate_guards_must_agree",
        "test_scalar_is_not_part_of_point_normalization",
        "test_unknown_opcode_fails_closed",
        "test_zero_y_is_not_a_valid_inactive_identity",
    ))

# These two methods deliberately require externally supplied, source-bound
# artifacts. The native expectation method is runnable only on Linux/x86_64.
# Keep the public lane's exact skip roster tied to the selected host ABI.
ARTIFACT_METHODS = frozenset({
    'test_current_readable_sdk_runtime120_toolchain_preflight.LocalRuntime120PreflightTests.test_real_clean_head_receipt_when_supplied',
    'test_source430_pr841_render.Pr841PureRender.test_retained_actual_static_75_67',
})

# The two retained archive controls execute on a host that has their original
# artifacts. CI does not carry those private archives, so account for their
# explicit skips without weakening the assertions when the artifacts exist.
def retained_archive_skips(archive_checkout, static_root, assembled_root):
    skips = set()
    if not archive_checkout.is_dir():
        skips.add('test_source430_pr841_policy.Source430Pr841Policy.test_existing_archive_checkout_preserves_signed_pr831_bytes')
    archived_role = (assembled_root / 'tools/compact-rust-backend/tests/'
                     'current-emission-corpus-source430/evidence/archived239.zip')
    if (not (static_root / 'source430-static.tar.gz').is_file()
            or not archived_role.is_file()):
        skips.add('test_source430_pr841_reader.Pr841ReaderSource.test_real_eighty_four_megabyte_archive_streams_with_exact_pin')
    return frozenset(skips)


RETAINED_ARCHIVE_SKIPS = retained_archive_skips(
    Path('/Users/ysh/.codex/local-evidence/ledger9-shared-call-proof-binding-20261224/pr841-pr831-archive-control'),
    Path(os.environ.get('COMPACT_SOURCE430_STATIC_ARCHIVE_ROOT',
        '/Users/ysh/.codex/local-evidence/ledger9-exported-map-lookup-20261126/'
        'ledger9-source430-static-transport-offline-20261214-v1')),
    Path(os.environ.get('COMPACT_SOURCE430_ASSEMBLED_ROOT',
        '/Users/ysh/.codex/local-evidence/ledger9-exported-map-lookup-20261126/'
        'ledger9-source430-unarmed-assembly-offline-20261214-v1/assembled')),
)
NATIVE_X86_METHOD = 'test_current_vector_runtime120_x86_policy.NativeVectorExpectationTests.test_signed_x86_original_hashes_are_expectations_only'
EXPECTED_SKIPS = (MANUAL_GRAPH_METHODS | ARTIFACT_METHODS | RETAINED_ARCHIVE_SKIPS |
                  (frozenset() if (platform.system(), platform.machine()) == ('Linux', 'x86_64')
                   else frozenset({NATIVE_X86_METHOD})))


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def run_suite(suite, *, expected_skips=EXPECTED_SKIPS, stream=None, diagnostics=False):
    selected = list(cases(suite))
    ids = [test.id() for test in selected]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("public discovery is empty or has duplicate case IDs")
    if type(diagnostics) is not bool:
        raise ValueError("diagnostics must be Boolean")
    options = {}
    if diagnostics:
        began = time.monotonic()

        class DiagnosticResult(unittest.TextTestResult):
            def emit(self, event, test, **fields):
                # Separate lines survive a later timeout; they are diagnostics,
                # never a substitute for the complete strict accounting receipt.
                value = dict(event=event, test_id=test.id(), ordinal=self.testsRun,
                             elapsed_seconds=time.monotonic() - began, **fields)
                self.stream.write("\nPUBLIC_TEST " + json.dumps(value, sort_keys=True) + "\n")
                self.stream.flush()

            def startTest(self, test):
                super().startTest(test)
                self.started = time.monotonic()
                self.emit("START", test)

            def stopTest(self, test):
                self.emit("END", test, seconds=time.monotonic() - self.started)
                super().stopTest(test)

        options["resultclass"] = DiagnosticResult
    result = unittest.TextTestRunner(stream=stream, verbosity=1, **options).run(suite)
    skipped = {test.id().split(" (", 1)[0] for test, _ in result.skipped}
    accounting = result.testsRun == len(ids) and skipped == set(expected_skips)
    return {
        "format": "compact-public-python-checks/v1",
        "selected_methods": len(ids), "methods_run": result.testsRun,
        "fully_exercised_methods": result.testsRun - len(skipped),
        "skip_events": len(result.skipped), "skipped_parent_methods": sorted(skipped),
        "unexpected_skips": sorted(skipped - expected_skips),
        "missing_expected_skips": sorted(expected_skips - skipped),
        "failures": len(result.failures), "errors": len(result.errors),
        "successful": result.wasSuccessful() and accounting,
        "scope": "public unit controls; manual genuine-graph checks remain separate; no proofs",
    }


def discover():
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT), pattern="test_*.py", top_level_dir=str(ROOT))
    path = ROOT / "tests/performance/test_historical_shards.py"
    spec = importlib.util.spec_from_file_location("public_historical_shard_tests", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite.addTests(loader.loadTestsFromModule(module))
    return suite


CORPUS_MODULE = "test_current_emission_corpus_epoch_integration"
LANES = ("general", "corpus")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def partition_suite(suite, lane, *, expected_skips=EXPECTED_SKIPS):
    require(lane in ("all", *LANES), "unknown public lane")
    tests = list(cases(suite))
    ids = [test.id() for test in tests]
    require(bool(ids) and len(ids) == len(set(ids)), "empty or duplicate global discovery")
    require(set(expected_skips) <= set(ids), "missing global expected skip methods")
    partitions = {name: [test.id() for test in tests
                        if (test.__class__.__module__ == CORPUS_MODULE) == (name == "corpus")]
                  for name in LANES}
    require(all(partitions.values()), "empty canonical public partition")
    plan = dict(global_count=len(ids), full_ids_sha256=digest(ids),
                global_expected_skips_sha256=digest(sorted(expected_skips)),
                partitions={name: dict(count=len(selected), ids_sha256=digest(selected),
                    expected_skips=sorted(set(selected) & set(expected_skips)))
                    for name, selected in partitions.items()})
    if lane == "all":
        return suite, ids, plan
    selected = set(partitions[lane])
    def retain(item):
        if not isinstance(item, unittest.TestSuite):
            return item if item.id() in selected else None
        children = [kept for child in item if (kept := retain(child)) is not None]
        if not children:
            return None
        result = copy.copy(item)  # Keep nested suite type, class/module boundaries and order.
        result._tests = children
        result._removed_tests = 0
        return result
    return retain(suite), partitions[lane], plan


def check_summary(summary, *, expected_skips=EXPECTED_SKIPS):
    require(type(summary) is dict and set(summary) == {
        "lane", "source_sha", "plan", "selected_count", "selected_ids_sha256", "successful", "skip_events"},
        "incomplete lane summary")
    lane, plan = summary["lane"], summary["plan"]
    require(lane in LANES and type(summary["source_sha"]) is str and
            re.fullmatch("[0-9a-f]{40}", summary["source_sha"]), "lane/source identity")
    require(type(plan) is dict and set(plan) == {"global_count", "full_ids_sha256",
        "global_expected_skips_sha256", "partitions"}, "global discovery summary")
    require(type(plan["global_count"]) is int and plan["global_count"] > 0 and
            type(plan["full_ids_sha256"]) is str and re.fullmatch("[0-9a-f]{64}", plan["full_ids_sha256"])
            and plan["global_expected_skips_sha256"] == digest(sorted(expected_skips)), "global count/digests")
    require(type(plan["partitions"]) is dict and set(plan["partitions"]) == set(LANES), "missing partition")
    for name, part in plan["partitions"].items():
        skips = sorted(x for x in expected_skips if x.startswith(CORPUS_MODULE + ".") == (name == "corpus"))
        require(type(part) is dict and set(part) == {"count", "ids_sha256", "expected_skips"}
                and type(part["count"]) is int and part["count"] > 0
                and type(part["ids_sha256"]) is str and re.fullmatch("[0-9a-f]{64}", part["ids_sha256"])
                and part["expected_skips"] == skips, "canonical partition summary")
    require(sum(x["count"] for x in plan["partitions"].values()) == plan["global_count"], "partition count union")
    selected = plan["partitions"][lane]
    require(type(summary["selected_count"]) is int and summary["selected_count"] == selected["count"]
            and summary["selected_ids_sha256"] == selected["ids_sha256"] and summary["successful"] is True
            and type(summary["skip_events"]) is int and summary["skip_events"] >= len(selected["expected_skips"])
            and (summary["skip_events"] == 0) == (not selected["expected_skips"]), "incomplete/failed lane accounting")
    return summary


def lane_summary(receipt, *, expected_skips=EXPECTED_SKIPS):
    selection = receipt["selection"]
    require(type(selection) is dict and set(selection) == {"lane", "source_sha", "ids", "plan"}, "selection schema")
    ids = selection["ids"]
    require(type(ids) is list and ids and all(type(x) is str and x for x in ids)
            and len(ids) == len(set(ids)), "selected method IDs")
    part = selection["plan"]["partitions"][selection["lane"]]
    require(receipt["format"] == "compact-public-python-checks/lane-v1" and receipt["successful"] is True
            and all(type(receipt[k]) is int for k in ("selected_methods", "methods_run", "fully_exercised_methods", "failures", "errors"))
            and receipt["selected_methods"] == receipt["methods_run"] == len(ids)
            and receipt["fully_exercised_methods"] == len(ids) - len(part["expected_skips"])
            and receipt["skipped_parent_methods"] == part["expected_skips"]
            and receipt["unexpected_skips"] == receipt["missing_expected_skips"] == []
            and receipt["failures"] == receipt["errors"] == 0, "strict complete lane receipt required")
    return check_summary(dict(lane=selection["lane"], source_sha=selection["source_sha"], plan=selection["plan"],
        selected_count=len(ids), selected_ids_sha256=digest(ids), successful=True,
        skip_events=receipt["skip_events"]), expected_skips=expected_skips)


def verify_lane_summaries(results, source_sha, *, expected_skips=EXPECTED_SKIPS):
    require(set(results) == {"checks", "public-python", "public-corpus"}
            and all(item["result"] == "success" for item in results.values()), "missing/failed prerequisite")
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "duplicate summary key")
            value[key] = item
        return value
    summaries = []
    for job, lane in (("public-python", "general"), ("public-corpus", "corpus")):
        raw = results[job]["outputs"]["summary"]
        require(type(raw) is str and len(raw.encode()) <= 16384, "bounded summary required")
        summary = check_summary(json.loads(raw, object_pairs_hook=unique), expected_skips=expected_skips)
        require(summary["lane"] == lane and summary["source_sha"] == source_sha, "wrong lane/source")
        summaries.append(summary)
    require(summaries[0]["plan"] == summaries[1]["plan"], "discovery/partition/skip digests differ")
    require(sum(s["selected_count"] for s in summaries) == summaries[0]["plan"]["global_count"], "incomplete union")
    return summaries


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--lane", choices=("all", *LANES), default="all")
    parser.add_argument("--diagnostics", action="store_true",
                        help="flush outer method START/END timing lines to stderr; accounting is unchanged")
    args = parser.parse_args(argv)
    for name in ("COMPACT_GUARDED_POINT_ROOT", "COMPACT_CONFORMANCE_BASELINE_ROOT"):
        if name in os.environ:
            parser.error("public checks require " + name + " to be unset")
    suite, ids, plan = partition_suite(discover(), args.lane)
    skips = EXPECTED_SKIPS if args.lane == "all" else set(plan["partitions"][args.lane]["expected_skips"])
    if args.lane != "all":
        source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        require(not subprocess.check_output(["git", "--no-optional-locks", "status", "--porcelain"], cwd=ROOT), "dirty lane source")
        require(not os.environ.get("GITHUB_SHA") or source == os.environ["GITHUB_SHA"], "checkout source differs")
    receipt = run_suite(suite, expected_skips=skips, diagnostics=args.diagnostics)
    if args.lane != "all":
        require(source == subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
                and not subprocess.check_output(["git", "--no-optional-locks", "status", "--porcelain"], cwd=ROOT), "checkout changed")
        receipt.update(format="compact-public-python-checks/lane-v1",
                       selection=dict(lane=args.lane, source_sha=source, ids=ids, plan=plan))
        receipt["summary"] = lane_summary(receipt) if receipt["successful"] else None
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    if args.lane != "all" and receipt["successful"]:
        summary = receipt["summary"]
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as output:
                output.write("summary=" + json.dumps(summary, sort_keys=True, separators=(",", ":")) + "\n")
    print(json.dumps(receipt, indent=2))
    return 0 if receipt["successful"] else 1


if __name__ == "__main__":
    sys.exit(main())
