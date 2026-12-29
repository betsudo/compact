#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Static refusal and route inventory for the unarmed PR841 workflow draft."""

import ast
import hashlib
import gzip
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/build-compiler.yml"
# Fixture body comes from merged ecf003dfd61493fc5f13950a0b5c96f2dab6569d.
OLD_SHA = "6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d"
RAW_CODE_MANIFEST = ROOT / "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv"
RAW_PYTHON_SHA = "be9a2a5eada8c89c1c399fdfb8397179e877c20d8db0739c802f726d4d0e69fd"


def local_raw_guard(script, executable, temporary):
    """Substitute only platform tools to exercise the Linux guard locally."""
    executable = Path(executable)
    script = script.replace(RAW_PYTHON_SHA, hashlib.sha256(executable.read_bytes()).hexdigest())
    script = script.replace("/usr/bin/python3.14", str(executable))
    if sys.platform == "darwin":
        script = script.replace("/usr/bin/sha256sum --check --strict",
                                "/usr/bin/shasum -a 256 -c")
        helper = Path(temporary) / "linux-stat"
        helper.write_text("#!/bin/sh\nexec /usr/bin/stat -f '%Lp:%l:%z' \"$3\"\n")
        helper.chmod(0o755)
        script = script.replace("/usr/bin/stat -c", str(helper) + " -c")
    return script


def step(workflow, job, name):
    body = workflow.split("  " + job + ":\n", 1)[1]
    body = re.split(r"(?m)^  [a-z][a-z0-9-]*:\n", body, maxsplit=1)[0]
    body = body.split("      - name: " + name + "\n", 1)[1]
    return re.split(r"(?m)^      - name: ", body, maxsplit=1)[0]


def readable_commands(workflow, job):
    body = workflow.split("  " + job + ":\n", 1)[1]
    body = re.split(r"(?m)^  [a-z][a-z0-9-]*:\n", body, maxsplit=1)[0]
    return [shlex.split(line.strip()) for line in body.splitlines()
            if "--readable-sdk-profile " in line]


class WorkflowDraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text()

    def test_historical_workflow_is_still_exact(self):
        fixture = ROOT / "tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz"
        body = gzip.decompress(fixture.read_bytes())
        self.assertEqual(hashlib.sha256(body).hexdigest(), OLD_SHA)
        self.assertNotEqual(WORKFLOW.read_bytes(), body)

    def test_unarmed_preflight_blocks_all_expensive_jobs(self):
        guard = step(self.workflow, "source-preflight",
                     "Require signed PR841 workflow successor before expensive builds")
        for path in (
            ".github/pr841-source430-fixture/delegation.json.asc",
            ".github/pr841-source430-fixture/expected-roles.json",
            ".github/vector-native-pr841-v1/delegation.json.asc",
            ".github/vector-native-pr841-v1/cohort-context.json",
            "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json",
            "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json.asc",
        ):
            self.assertIn("test -f " + path, guard)
            self.assertFalse((ROOT / path).exists())
        self.assertIn("test -f .github/scripts/source430_pr841_native_entry.py", guard)
        self.assertIn("test -f tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv", guard)
        self.assertIn("d2e887d967d2c747e3c2e70edd464340b870a117908027ab602ac5152ae45269", guard)
        self.assertEqual(self.workflow.count("0" * 64 + "  .github/scripts/source430_pr841_native_entry.py"), 2)
        native_entry = ROOT / '.github/scripts/native_vector_pr841_closed_entry.py'
        native_pin = hashlib.sha256(native_entry.read_bytes()).hexdigest()
        self.assertIn('test -f .github/scripts/native_vector_pr841_closed_entry.py', guard)
        self.assertEqual(self.workflow.count(native_pin + '  .github/scripts/native_vector_pr841_closed_entry.py'), 2)

    def test_source430_uses_native_hydrate_and_closed_consumer(self):
        hydrate = step(self.workflow, "fixture-freshness",
                       "Prepare current Rust and Program fixture inputs")
        consumer = step(self.workflow, "fixture-freshness",
                        "Check full75 current fixtures through delegated PR841 native consumer")
        entry = ".github/scripts/source430_pr841_native_entry.py"
        self.assertIn(entry + " hydrate --fixed-profile pr841-runtime120-v1", hydrate)
        self.assertIn("--policy .github/pr841-source430-fixture/delegation.json", hydrate)
        self.assertNotIn("--history-bridge", hydrate)
        self.assertIn(entry + " consume", consumer)
        for flag in (
            "--fixture-source current", "--current-emission-schema corpus-pr841-runtime120-v1",
            "--current-readable75", "--current-emission-admission-sha256",
            "--current-emission-reproduction-admission-sha256",
            "--current-emission-v2-map-sha256", "--current-emission-compiler-import-context",
            "--current-emission-source430-inputs-root", "--current-emission-caller-receipt-root",
            "--current-emission-caller-receipt-path caller-receipt.json",
            "--current-emission-caller-receipt-sha256", "--current-emission-consumer-evidence-root",
            "--rustfmt", "--retain-output",
        ):
            self.assertIn(flag, consumer)
        self.assertNotIn("python3 - <<", consumer)
        self.assertNotIn("--history-bridge", consumer)
        self.assertEqual(self.workflow.count("0" * 64 + "  " + entry), 2)

    def test_source430_fetch_copies_signed_pr841_role_not_old_role(self):
        fetch = step(self.workflow, "fixture-freshness",
                     "Fetch published Source430 byte inputs")
        required = "name='.github/pr841-source430-fixture/expected-roles.json'"

        def check_role(body):
            self.assertIn(required, body)
            self.assertIn("body==subprocess.check_output(['git','show','HEAD:'+name]", body)
            self.assertIn("tracked.startswith(b'100644 blob ')", body)
            self.assertIn("set(files)|{name}", body)
            self.assertNotIn("name='.github/pr831-cohort-fixture/expected-roles.json'", body)

        check_role(fetch)
        self.assertTrue((ROOT / '.github/pr831-cohort-fixture/expected-roles.json').is_file())
        with self.assertRaises(AssertionError):
            check_role(fetch.replace(required,
                "name='.github/pr831-cohort-fixture/expected-roles.json'"))

    def assert_readable_owner_roster(self, workflow):
        # Keep every original mode, source, argv and output while selecting its
        # independently admitted runtime120 owner. A profile count alone misses
        # a script substituted into another owner's slot.
        api = (
            ("constant_vector_projection", "vector-projection", None),
            ("constant_vector_projection", "constant-valued-vector",
             "examples/rust_backend/constant_valued_vector_indices.compact"),
            ("map_size_expression", "map-size-expression", None),
            ("direct_fold", "direct-fold", None),
            ("field_return_wrappers", "field-wrappers", None),
            ("tuple_return_wrappers", "tuple-wrappers", None),
            ("unit_mutation_initializers", "unit-initializers", None),
        )
        proofs = (
            ("constant_vector_projection", "vector-projection", "literal-vector", False),
            ("constant_valued_vector_indices", "constant-valued-vector", "valued-vector", True),
            ("map_size_expression", "map-size-expression", "", False),
            ("direct_fold", "direct-fold", "direct-fold", False),
            ("field_return_wrappers", "field-wrappers", "field", False),
            ("tuple_return_wrappers", "tuple-wrappers", "tuple", False),
            ("unit_mutation_initializers", "unit-initializers", "unit", False),
        )
        prefix = ["env", "-u", "LD_LIBRARY_PATH", "nix", "develop", ".#compiler",
                  "--command", "python3", "-X", "faulthandler", "-u"]
        expected_api = []
        for script, output, source in api:
            argv = prefix + [f"tools/compact-rust-backend/check_{script}_runtime120.py",
                             "--compiler", "$GITHUB_WORKSPACE/result/bin/compactc"]
            if source:
                argv += ["--source", source]
            destination = "$RUNNER_TEMP/compact-" + output
            argv += ["--output", destination, "--report", destination + ".json",
                     "--ts-runtime", "$TS_RUNTIME", "--readable-sdk",
                     "--readable-sdk-profile", "runtime120-readable16-v1"]
            expected_api.append(argv)
        expected_proofs = []
        for script, output, profile_name, valued in proofs:
            argv = prefix + [f"tools/compact-rust-backend/check_{script}_proof_runtime120.py"]
            if valued:
                argv += ["--constant-valued-indices"]
            argv += ["--compiler", "$GITHUB_WORKSPACE/result/bin/compactc"]
            if script in {"direct_fold", "field_return_wrappers",
                          "tuple_return_wrappers", "unit_mutation_initializers"}:
                argv += ["--zkir", "$ZKIR"]
            profile = "runtime120-readable16-" + (profile_name + "-" if profile_name else "") + "proof-v1"
            argv += ["--output", "$RUNNER_TEMP/compact-" + output + "-proof",
                     "--readable-sdk", "--readable-sdk-profile", profile]
            expected_proofs.append(argv)
        self.assertEqual(readable_commands(workflow, "generated-api"), expected_api)
        self.assertEqual(readable_commands(workflow, "build"), expected_proofs)
        self.assertEqual(sum("--readable-sdk-profile " in line for line in workflow.splitlines()), 14)
        self.assertNotIn("--readable-sdk-profile pr831-cohort-v1", workflow)

    def test_readable_owner_roster_has_seven_api_and_seven_proof_calls(self):
        self.assert_readable_owner_roster(self.workflow)

    def test_readable_owner_roster_refuses_substituted_script_or_arguments(self):
        changes = (
            self.workflow.replace("check_map_size_expression_runtime120.py",
                                  "check_direct_fold_runtime120.py", 1),
            self.workflow.replace("--source examples/rust_backend/constant_valued_vector_indices.compact",
                                  "--source examples/rust_backend/constant_vector_projection.compact", 1),
            self.workflow.replace("--constant-valued-indices", "", 1),
            self.workflow.replace("--readable-sdk-profile runtime120-readable16-field-proof-v1",
                                  "--readable-sdk-profile runtime120-readable16-tuple-proof-v1", 1),
        )
        for changed in changes:
            self.assertNotEqual(changed, self.workflow)
            with self.assertRaises(AssertionError):
                self.assert_readable_owner_roster(changed)

    def test_all_seven_shared_raw_routes_require_distinct_signed_selector(self):
        routes = (
            ("product-proofs", "Qualify complete nested-product APIs and selected proofs"),
            ("product-proofs", "Qualify nested component product APIs and four selected proofs"),
            ("product-proofs", "Qualify migrated Ledger 9 Vector proofs"),
            ("component-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("outer-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("native-scenarios", "Run assigned named native scenarios with proofs"),
            ("native-backend", "Check and test native Rust backend"),
        )
        for job, name in routes:
            with self.subTest(job=job, name=name):
                body = step(self.workflow, job, name)
                self.assertIn('test -z "${COMPACT_CURRENT_READABLE_RAW_EPOCH:-}"', body)
                self.assertIn('test -z "${COMPACT_VECTOR_QUALIFICATION_PROFILE:-}"', body)
                self.assertIn('raw_policy=tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json', body)
                self.assertIn('export COMPACT_CURRENT_READABLE_RAW_EPOCH="pr841-runtime120-v1:$raw_digest"', body)
                self.assertIn('export COMPACT_VECTOR_QUALIFICATION_PROFILE=pr841-runtime120-v1', body)
                self.assertLess(body.index('current_readable_raw_proof_runtime120.py --inspect-authority-json'),
                                body.index("--current-readable-raw"))
        self.assertEqual(len(re.findall(r"--current-readable-raw(?=\s|$)", self.workflow)), 7)
        self.assertEqual(self.workflow.count('current_readable_raw_proof_runtime120.py --inspect-authority-json > /dev/null'), 7)
        self.assertIn("raw_profile='--current-readable-raw-profile pr841-runtime120-v1'",
                      self.workflow)
        self.assertNotIn("PR841 native Vector pair remains held: $gate", self.workflow)
        self.assertIn("stateful_product_vector_widening|direct_stateful_vector_literal_returns", self.workflow)

    def test_preimport_raw_manifest_matches_complete_selector_code(self):
        selector = ROOT / "tools/compact-rust-backend/current_readable_raw_proof_runtime120.py"
        tree = ast.parse(selector.read_bytes())
        code = next(ast.literal_eval(node.value) for node in tree.body
                    if isinstance(node, ast.Assign) and any(
                        isinstance(target, ast.Name) and target.id == "CODE"
                        for target in node.targets))
        rows = [line.split("\t") for line in RAW_CODE_MANIFEST.read_text().splitlines()]
        self.assertEqual(len(rows), len(code))
        self.assertEqual([row[3] for row in rows], sorted(code))
        for mode, size, digest, name in rows:
            with self.subTest(name=name):
                path = ROOT / name
                state = path.lstat()
                self.assertTrue(stat.S_ISREG(state.st_mode))
                self.assertEqual(state.st_nlink, 1)
                self.assertEqual(mode, format(stat.S_IMODE(state.st_mode), "04o"))
                self.assertEqual(int(size), state.st_size)
                self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
        digest = hashlib.sha256(RAW_CODE_MANIFEST.read_bytes()).hexdigest()
        self.assertEqual(self.workflow.count("'" + digest + "' \"$code_manifest\""), 7)
        self.assertEqual(self.workflow.count(RAW_PYTHON_SHA), 8)
        self.assertEqual(self.workflow.count("done < \"$code_manifest\""), 7)

    def test_each_raw_step_stops_when_selector_refuses_before_owner(self):
        routes = (
            ("product-proofs", "Qualify complete nested-product APIs and selected proofs"),
            ("product-proofs", "Qualify nested component product APIs and four selected proofs"),
            ("product-proofs", "Qualify migrated Ledger 9 Vector proofs"),
            ("component-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("outer-vector-proof", "Qualify migrated Ledger 9 Vector proofs"),
            ("native-scenarios", "Run assigned named native scenarios with proofs"),
            ("native-backend", "Check and test native Rust backend"),
        )
        with tempfile.TemporaryDirectory(prefix="pr841-raw-workflow-") as directory:
            root = Path(directory)
            helper = root / "python3"
            log = root / "selector.log"
            helper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$SELECTOR_LOG"\nexit 71\n')
            helper.chmod(0o755)
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                       SELECTOR_LOG=str(log), RUNNER_TEMP=directory)
            env.pop("COMPACT_CURRENT_READABLE_RAW_EPOCH", None)
            env.pop("COMPACT_VECTOR_QUALIFICATION_PROFILE", None)
            for job, name in routes:
                with self.subTest(job=job, name=name):
                    body = step(self.workflow, job, name)
                    script = textwrap.dedent(body.split("        run: |\n", 1)[1])
                    script = local_raw_guard(script, helper, directory)
                    result = subprocess.run(["bash", "-c", script], cwd=ROOT,
                                            env=env, capture_output=True, text=True,
                                            timeout=20)
                    self.assertEqual(result.returncode, 71, result.stderr)
                    self.assertEqual(log.read_text().splitlines(), [
                        "-I -S -B tools/compact-rust-backend/"
                        "current_readable_raw_proof_runtime120.py --inspect-authority-json"])
                    log.unlink()

    def test_raw_guard_derives_exact_marker_and_refuses_inherited_epoch(self):
        body = step(self.workflow, "native-backend", "Check and test native Rust backend")
        script = textwrap.dedent(body.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory(prefix="pr841-raw-marker-") as directory:
            root = Path(directory)
            subject = root / "synthetic-subject.json"
            subject.write_bytes(b'{"synthetic":"marker-only"}\n')
            script = script.replace(
                "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json",
                str(subject))
            log = root / "selector.log"
            helper = root / "python3"
            helper.write_text('#!/bin/sh\nprintf "%s %s %s\\n" '
                              '"$COMPACT_CURRENT_READABLE_RAW_EPOCH" '
                              '"$COMPACT_VECTOR_QUALIFICATION_PROFILE" "$*" '
                              '>> "$SELECTOR_LOG"\nexit 71\n')
            helper.chmod(0o755)
            script = local_raw_guard(script, helper, directory)
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                       SELECTOR_LOG=str(log), RUNNER_TEMP=directory)
            env.pop("COMPACT_CURRENT_READABLE_RAW_EPOCH", None)
            env.pop("COMPACT_VECTOR_QUALIFICATION_PROFILE", None)
            result = subprocess.run(["bash", "-c", script], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 71, result.stderr)
            expected = "pr841-runtime120-v1:" + hashlib.sha256(subject.read_bytes()).hexdigest()
            self.assertEqual(log.read_text().splitlines(), [
                expected + " pr841-runtime120-v1 -I -S -B tools/compact-rust-backend/"
                "current_readable_raw_proof_runtime120.py --inspect-authority-json"])
            log.unlink()
            env["COMPACT_CURRENT_READABLE_RAW_EPOCH"] = "historical-v2"
            refused = subprocess.run(["bash", "-c", script], cwd=ROOT, env=env,
                                     capture_output=True, text=True, timeout=20)
            self.assertNotEqual(refused.returncode, 0)
            self.assertFalse(log.exists())

    def test_real_selector_refuses_missing_policy_before_proof_output(self):
        policy = ROOT / "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json"
        if policy.exists():
            self.skipTest("missing-policy route applies only before Root issuance")
        body = step(self.workflow, "product-proofs",
                    "Qualify complete nested-product APIs and selected proofs")
        script = textwrap.dedent(body.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory(prefix="pr841-raw-real-guard-") as directory:
            script = local_raw_guard(script, sys.executable, directory)
            env = dict(os.environ, RUNNER_TEMP=directory, COMPACTC="/missing/compactc")
            env.pop("COMPACT_CURRENT_READABLE_RAW_EPOCH", None)
            env.pop("COMPACT_VECTOR_QUALIFICATION_PROFILE", None)
            result = subprocess.run(["bash", "-c", script], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("distinct signed PR841 RAW proof-input policy required",
                          result.stderr)
            self.assertFalse((Path(directory) / "compact-vector-component-products-recipe").exists())
            self.assertFalse((Path(directory) / "compact-vector-component-products-proof").exists())

    def test_named_shards_and_wallet_select_explicit_signed_profile(self):
        named = step(self.workflow, "native-scenarios",
                     "Run assigned named native scenarios with proofs")
        wallet = step(self.workflow, "native-backend",
                      "Check and test native Rust backend")
        self.assertLess(named.index("--inspect-authority-json"), named.index("check_compactc_target.py"))
        self.assertIn('--proof --scenario-shard "$SHARD" --current-readable-raw '
                      '--current-readable-raw-profile pr841-runtime120-v1', named)
        self.assertLess(wallet.index("--inspect-authority-json"), wallet.index("check_native_ci.sh"))
        self.assertIn("--wallet-only --current-readable-raw "
                      "--current-readable-raw-profile=pr841-runtime120-v1", wallet)


if __name__ == "__main__":
    unittest.main()
