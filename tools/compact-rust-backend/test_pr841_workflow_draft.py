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

"""Static refusal and route inventory for the PR841 workflow draft."""

import ast
import hashlib
import gzip
import json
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

import pr841_runtime120_ci_entry as ci_gate


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/build-compiler.yml"
# Fixture body comes from merged ecf003dfd61493fc5f13950a0b5c96f2dab6569d.
OLD_SHA = "6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d"
RAW_CODE_MANIFEST = ROOT / "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv"
RAW_PYTHON_SHA = "be9a2a5eada8c89c1c399fdfb8397179e877c20d8db0739c802f726d4d0e69fd"
RAW_ENTRY = ROOT / ".github/scripts/native_vector_pr841_closed_entry.py"
RAW_LAUNCH = re.compile(
    r"/usr/bin/python3\.14 -I -S -B -c '"
    r"((?:(?!\n          ' \"\$PWD/).)*?)"
    r"\n          ' \"\$PWD/\.github/scripts/native_vector_pr841_closed_entry\.py\"",
    re.S,
)


def retained_source(workflow):
    snippets = RAW_LAUNCH.findall(workflow)
    assert len(snippets) == 7
    return textwrap.dedent(snippets[0]) + "\n"


def first_proof_owner_local_graph(override=None):
    """Follow conditional siblings, namespace children and the direct loader."""
    source = ROOT / "tools/compact-rust-backend"
    modules = {path.stem: path for path in source.glob("*.py")}
    package = {path.stem: path for path in (source / "target_checks").glob("*.py")}
    pending = ["check_vector_component_products_proof",
               "check_vector_component_products"]
    found = set()
    namespace = False
    while pending:
        name = pending.pop()
        if name in found:
            continue
        found.add(name)
        body = override if name == "check_vector_component_products_proof" \
            and override is not None else modules[name].read_bytes()
        for node in ast.walk(ast.parse(body)):
            if isinstance(node, ast.Import):
                names = [item.name.split(".", 1)[0] for item in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".", 1)[0]]
            else:
                continue
            namespace |= "target_checks" in names
            pending.extend(item for item in names if item in modules and item not in found)
    result = {str(modules[name].relative_to(ROOT)) for name in found}
    if namespace:
        result.update(str(path.relative_to(ROOT)) for path in package.values())
    if "current_vector_qualification" in found:
        result.add(".github/scripts/compiler_closure.py")
    return result


def mock_interpreter(path):
    path.write_text("#!" + sys.executable + "\nimport json, os, sys\n"
                    "with open(os.environ['SELECTOR_LOG'], 'a') as log:\n"
                    "    log.write(json.dumps({'args': sys.argv[1:], 'epoch': "
                    "os.environ.get('COMPACT_CURRENT_READABLE_RAW_EPOCH'), "
                    "'profile': os.environ.get('COMPACT_VECTOR_QUALIFICATION_PROFILE')}) + '\\n')\n"
                    "sys.exit(71)\n")
    path.chmod(0o755)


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
            if "pr841_runtime120_ci_entry.py run " in line]


class WorkflowDraftTests(unittest.TestCase):
    def test_first_original_owner_retains_historical_raw_subject_and_manifest(self):
        workflow = (ROOT / '.github/workflows/pr841-first-original-owner.yml').read_text()
        historical = '5e8709a872eaaebcd6d2819ae6b730f36dda35a267500e383e969e6bb39ff0fe'
        current = hashlib.sha256((ROOT / 'tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json').read_bytes()).hexdigest()
        self.assertIn(historical, workflow)
        self.assertNotEqual(current, historical)
        manifest = ROOT / 'tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv'
        self.assertIn(hashlib.sha256(manifest.read_bytes()).hexdigest(), workflow)

    def test_generated_api_realizes_signed_gpgv_before_sdk_actor(self):
        workflow = WORKFLOW.read_text()
        self.assertEqual(
            step(workflow, "generated-api", "Realize exact RAW GPGV from locked Nix input").strip(),
            step(workflow, "python-controls", "Realize exact RAW GPGV from locked Nix input").strip(),
        )
        job = workflow.split("  generated-api:\n", 1)[1]
        self.assertLess(
            job.index("      - name: Realize exact RAW GPGV from locked Nix input"),
            job.index("pr841_runtime120_ci_entry.py run --kind sdk"),
        )

    def test_rust_proof_realizes_signed_gpgv_before_proof_actor(self):
        workflow = WORKFLOW.read_text()
        name = "Realize exact RAW GPGV from locked Nix input"
        self.assertEqual(step(workflow, "build", name).strip(),
                         step(workflow, "generated-api", name).strip())
        job = workflow.split("  build:\n", 1)[1]
        self.assertLess(job.index("      - name: Setup Nix with cache"),
                        job.index("      - name: " + name))
        self.assertLess(job.index("      - name: " + name),
                        job.index("pr841_runtime120_ci_entry.py run --kind proof"))

    def test_runtime120_jobs_retain_history_and_component_source_identity(self):
        workflow = WORKFLOW.read_text()
        jobs = dict(re.findall(r"(?ms)^  ([a-z][a-z0-9-]+):\n(.*?)(?=^  [a-z][a-z0-9-]+:|\Z)", workflow))
        for name in ("generated-api", "build"):
            checkout = jobs[name].split("- name: Checkout compactc repository", 1)[1]
            checkout = checkout.split("- name: Setup Nix with cache", 1)[0]
            self.assertIn("fetch-depth: 0", checkout)
        component = jobs["component-vector-proof"]
        step = component.split("- name: Qualify migrated Ledger 9 Vector proofs", 1)[1]
        step = step.split("- name:", 1)[0]
        self.assertIn("SOURCE_SHA: ${{ github.sha }}", step)

    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text()

    def test_historical_workflow_is_still_exact(self):
        fixture = ROOT / "tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz"
        body = gzip.decompress(fixture.read_bytes())
        self.assertEqual(hashlib.sha256(body).hexdigest(), OLD_SHA)
        self.assertNotEqual(WORKFLOW.read_bytes(), body)

    def test_signed_authority_preflight_requires_all_six_roles(self):
        guard = step(self.workflow, "source-preflight",
                     "Require signed PR841 workflow successor before expensive builds")
        source430_roles = (
            ".github/pr841-source430-fixture/delegation.json",
            ".github/pr841-source430-fixture/delegation.json.asc",
            ".github/pr841-source430-fixture/expected-roles.json",
        )
        native_roles = (
            ".github/vector-native-pr841-v1/delegation.json",
            ".github/vector-native-pr841-v1/delegation.json.asc",
            ".github/vector-native-pr841-v1/cohort-context.json",
        )
        signed_raw_roles = (
            "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json",
            "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json.asc",
        )
        for path in (*source430_roles, *native_roles, *signed_raw_roles):
            self.assertIn("test -f " + path, guard)
        for path in (*source430_roles, *native_roles, *signed_raw_roles):
            self.assertTrue((ROOT / path).is_file())
        self.assertIn("test -f .github/scripts/source430_pr841_native_entry.py", guard)
        self.assertIn("test -f tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv", guard)
        self.assertIn(hashlib.sha256(RAW_CODE_MANIFEST.read_bytes()).hexdigest(), guard)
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
        digest = hashlib.sha256((ROOT / entry).read_bytes()).hexdigest()
        self.assertIn("' \"$PWD/" + entry + "\" '" + digest
                      + "' hydrate --fixed-profile pr841-runtime120-v1", hydrate)
        self.assertIn("--policy .github/pr841-source430-fixture/delegation.json", hydrate)
        self.assertNotIn("--history-bridge", hydrate)
        self.assertIn("' \"$PWD/" + entry + "\" '" + digest + "' consume", consumer)
        self.assertNotIn("-I -S -B " + entry + " ", hydrate + consumer)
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

    def test_source430_hydrates_after_stage_and_b4_checkout_is_parked(self):
        job = self.workflow.split('  fixture-freshness:\n', 1)[1].split('  compiler-tests:\n', 1)[0]
        labels = (
            'Import current same-run compiler before payload overlay',
            'Checkout literal B4 for independent import evaluation',
            'Import B4 same-run compiler before payload overlay',
            'Capture clean actual compiler Source69 and independent context',
            'Check B4 original76 fixtures without fallback',
            'Park verified B4 checkout outside the current issuer root',
            'Import reviewed public current75 data from trusted checkout',
            'Bind fresh Linux staging identity with unchanged historical audit',
            'Prepare current Rust and Program fixture inputs',
            'Check full75 current fixtures through delegated PR841 native consumer',
            'Retain fixture lane diagnostics',
            'Return B4 checkout for action post cleanup',
        )
        positions = [job.index('      - name: ' + name + '\n') for name in labels]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(job.count('      - name: Checkout literal B4 for independent import evaluation\n'), 1)
        self.assertEqual(job.count('      - name: Prepare current Rust and Program fixture inputs\n'), 1)

    def assert_source430_entry_guards(self, workflow, digest):
        entry = ".github/scripts/source430_pr841_native_entry.py"
        guard = ("printf '%s\\n' '" + digest + "  " + entry
                 + "' | /usr/bin/sha256sum --check --strict")
        pins = re.findall(r"(?m)^\s*printf '%s\\n' '([0-9a-f]{64})  "
                          + re.escape(entry)
                          + r"' \| /usr/bin/sha256sum --check --strict$", workflow)
        self.assertEqual(pins, [digest, digest])
        for name in ("Prepare current Rust and Program fixture inputs",
                     "Check full75 current fixtures through delegated PR841 native consumer"):
            self.assertEqual(step(workflow, "fixture-freshness", name).count(guard), 1)

    def test_source430_entry_guards_match_physical_and_committed_bytes(self):
        entry = ".github/scripts/source430_pr841_native_entry.py"
        physical = (ROOT / entry).read_bytes()
        committed = subprocess.check_output(["git", "-C", str(ROOT), "show", "HEAD:" + entry])
        mode = subprocess.check_output(["git", "-C", str(ROOT), "ls-tree", "HEAD", "--", entry])
        self.assertTrue(mode.startswith(b"100644 blob "))
        self.assertEqual(physical, committed)
        digest = hashlib.sha256(committed).hexdigest()
        self.assertNotEqual(digest, "0" * 64)
        self.assert_source430_entry_guards(self.workflow, digest)
        guard = digest + "  " + entry
        zero = "0" * 64 + "  " + entry
        self.assertEqual(self.workflow.count(guard), 2)
        changed_first = self.workflow.replace(guard, zero, 1)
        changed_second = changed_first.replace(guard, zero, 1).replace(zero, guard, 1)
        for changed in (changed_first, changed_second):
            with self.assertRaises(AssertionError):
                self.assert_source430_entry_guards(changed, digest)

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
        # The signed CI entry owns the original script/profile/source mapping.
        # The workflow must retain every distinct case and exact material path.
        api = (
            ("constant-vector-projection", "vector-projection", "check_constant_vector_projection_runtime120.py", None),
            ("constant-valued-vector-indices", "constant-valued-vector", "check_constant_vector_projection_runtime120.py",
             "examples/rust_backend/constant_valued_vector_indices.compact"),
            ("map-size-expression", "map-size-expression", "check_map_size_expression_runtime120.py", None),
            ("direct-fold", "direct-fold", "check_direct_fold_runtime120.py", None),
            ("field-return-wrappers", "field-wrappers", "check_field_return_wrappers_runtime120.py", None),
            ("tuple-return-wrappers", "tuple-wrappers", "check_tuple_return_wrappers_runtime120.py", None),
            ("unit-mutation-initializers", "unit-initializers", "check_unit_mutation_initializers_runtime120.py", None),
        )
        proofs = (
            ("literal-vector-projection", "vector-projection", "check_constant_vector_projection_proof_runtime120.py", "literal-vector", None),
            ("constant-valued-vector-indices", "constant-valued-vector", "check_constant_valued_vector_indices_proof_runtime120.py", "valued-vector", "constant-valued-indices"),
            ("map-size-expression", "map-size-expression", "check_map_size_expression_proof_runtime120.py", "", None),
            ("direct-fold", "direct-fold", "check_direct_fold_proof_runtime120.py", "direct-fold", None),
            ("field-return-wrappers", "field-wrappers", "check_field_return_wrappers_proof_runtime120.py", "field", None),
            ("tuple-return-wrappers", "tuple-wrappers", "check_tuple_return_wrappers_proof_runtime120.py", "tuple", None),
            ("unit-mutation-initializers", "unit-initializers", "check_unit_mutation_initializers_proof_runtime120.py", "unit", None),
        )
        prefix = ["env", "-u", "LD_LIBRARY_PATH", "nix", "develop", ".#compiler",
                  "--command", "python3", "-I", "-S", "-B",
                  "tools/compact-rust-backend/pr841_runtime120_ci_entry.py", "run"]
        expected_api = []
        for case, output, script, source in api:
            self.assertEqual(ci_gate.SDK[case],
                             (script, "runtime120-readable16-v1", source))
            expected_api.append(prefix + [
                "--kind", "sdk", "--case", case, "--compiler", "$COMPACTC",
                "--compiler-receipt", "$RUNNER_TEMP/pr841-runtime120-sdk/compiler-recipe/receipt.json",
                "--output", "$RUNNER_TEMP/pr841-runtime120-sdk/compact-" + output,
                "--target-dir", "$RUNNER_TEMP/pr841-runtime120-sdk/cargo-target",
                "--ts-runtime", "$TS_RUNTIME"])
        expected_proofs = []
        for case, output, script, profile_name, extra in proofs:
            profile = "runtime120-readable16-" + (profile_name + "-" if profile_name else "") + "proof-v1"
            self.assertEqual(ci_gate.PROOF[case], (script, profile, extra))
            expected_proofs.append(prefix + [
                "--kind", "proof", "--case", case, "--compiler", "$COMPACTC",
                "--compiler-receipt", "$RUNNER_TEMP/pr841-runtime120-proof/compiler-recipe/receipt.json",
                "--output", "$RUNNER_TEMP/pr841-runtime120-proof/compact-" + output + "-proof",
                "--target-dir", "$RUNNER_TEMP/pr841-runtime120-proof/cargo-target",
                "--zkir", "$ZKIR"])
        self.assertEqual(readable_commands(workflow, "generated-api"), expected_api)
        self.assertEqual(readable_commands(workflow, "build"), expected_proofs)
        self.assertEqual(len(readable_commands(workflow, "generated-api"))
                         + len(readable_commands(workflow, "build")), 14)
        self.assertNotIn("--readable-sdk-profile pr831-cohort-v1", workflow)

    def test_readable_owner_roster_has_seven_api_and_seven_proof_calls(self):
        self.assert_readable_owner_roster(self.workflow)

    def test_readable_owner_roster_refuses_substituted_script_or_arguments(self):
        changes = (
            self.workflow.replace("--kind sdk --case map-size-expression",
                                  "--kind sdk --case direct-fold", 1),
            self.workflow.replace("--kind sdk --case constant-valued-vector-indices",
                                  "--kind sdk --case constant-vector-projection", 1),
            self.workflow.replace("--kind proof --case field-return-wrappers",
                                  "--kind proof --case tuple-return-wrappers", 1),
            self.workflow.replace("pr841-runtime120-proof/cargo-target\" --zkir \"$ZKIR\"",
                                  "pr841-runtime120-proof/cargo-target\" --zkir \"$OTHER_ZKIR\"", 1),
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
                self.assertLess(body.index('raw-inspect > /dev/null'),
                                body.index("--current-readable-raw"))
        self.assertEqual(len(re.findall(r"--current-readable-raw(?=\s|$)", self.workflow)), 7)
        self.assertEqual(self.workflow.count('raw-inspect > /dev/null'), 7)
        self.assertNotIn('current_readable_raw_proof_runtime120.py --inspect-authority-json > /dev/null', self.workflow)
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
        self.assertNotIn(".github/workflows/build-compiler.yml", [row[3] for row in rows],
                         "workflow hashes the manifest; the manifest must not hash workflow")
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
        # Eight guards and the retained first-owner launcher argument carry
        # the same exact manifest digest; the latter is checked at use.
        self.assertEqual(self.workflow.count("'" + digest + "'"), 9)
        self.assertEqual(self.workflow.count("'" + digest + "' \"$code_manifest\""), 7)
        self.assertEqual(self.workflow.count(RAW_PYTHON_SHA), 8)
        self.assertEqual(self.workflow.count("done < \"$code_manifest\""), 7)
        source = retained_source(self.workflow)
        snippets = RAW_LAUNCH.findall(self.workflow)
        self.assertEqual(len(snippets), 7)
        self.assertTrue(all(textwrap.dedent(item) + "\n" == source for item in snippets))
        self.assertEqual(self.workflow.count("'" + hashlib.sha256(RAW_ENTRY.read_bytes()).hexdigest()
                                             + "' raw-inspect > /dev/null"), 7)

    def test_first_proof_owner_recursive_code_graph_and_unknown_import(self):
        selector = ROOT / "tools/compact-rust-backend/current_readable_raw_proof_runtime120.py"
        tree = ast.parse(selector.read_bytes())
        code = set(next(ast.literal_eval(node.value) for node in tree.body
                        if isinstance(node, ast.Assign) and any(
                            isinstance(target, ast.Name) and target.id == "CODE"
                            for target in node.targets)))
        graph = first_proof_owner_local_graph()
        self.assertEqual(len(graph), 52)
        self.assertTrue(graph <= code, sorted(graph - code))
        self.assertIn("tools/compact-rust-backend/tests/vector_component_products/capture.mjs",
                      code)
        owner = ROOT / "tools/compact-rust-backend/check_vector_component_products_proof.py"
        injected = owner.read_bytes() + b"\nimport check_fixture_outputs\n"
        unknown = first_proof_owner_local_graph(injected) - code
        self.assertIn("tools/compact-rust-backend/check_fixture_outputs.py", unknown)

    def test_retained_entry_refuses_changed_bytes_symlink_and_post_read_rebind(self):
        source = retained_source(self.workflow)
        with tempfile.TemporaryDirectory(prefix="pr841-raw-retained-") as directory:
            root = Path(directory)
            entry = root / "entry.py"
            entry.write_text('print("retained approved")\n')
            entry.chmod(0o644)
            digest = hashlib.sha256(entry.read_bytes()).hexdigest()

            def launch():
                return subprocess.run([sys.executable, '-I', '-S', '-B', '-c', source,
                                       str(entry), digest, 'raw-inspect'],
                                      capture_output=True, text=True, timeout=15)

            accepted = launch()
            self.assertEqual(accepted.returncode, 0, accepted.stderr)
            self.assertEqual(accepted.stdout.strip(), 'retained approved')
            entry.write_text('print("unreviewed code executed")\n')
            changed = launch()
            self.assertNotEqual(changed.returncode, 0)
            self.assertNotIn('unreviewed code executed', changed.stdout)
            self.assertIn('exact retained RAW entry bytes required', changed.stderr)

            entry.unlink()
            entry.symlink_to(root / 'other.py')
            linked = launch()
            self.assertNotEqual(linked.returncode, 0)
            self.assertNotIn('unreviewed code executed', linked.stdout)
            entry.unlink()

            entry.write_text('import os\nos.utime(__file__, None)\n')
            entry.chmod(0o644)
            digest = hashlib.sha256(entry.read_bytes()).hexdigest()
            rebound = launch()
            self.assertNotEqual(rebound.returncode, 0)
            self.assertIn('retained RAW entry rebound', rebound.stderr)

            entry.write_text('import os\nos.rename(__file__, __file__ + ".moved")\n')
            entry.chmod(0o644)
            digest = hashlib.sha256(entry.read_bytes()).hexdigest()
            renamed = launch()
            self.assertNotEqual(renamed.returncode, 0)
            self.assertFalse(entry.exists())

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
            mock_interpreter(helper)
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
                    calls = [json.loads(line) for line in log.read_text().splitlines()]
                    self.assertEqual(len(calls), 1)
                    self.assertEqual(calls[0]['args'][:4], ['-I', '-S', '-B', '-c'])
                    self.assertEqual(calls[0]['args'][4], retained_source(self.workflow))
                    self.assertEqual(calls[0]['args'][-3:],
                                     [str(RAW_ENTRY), hashlib.sha256(RAW_ENTRY.read_bytes()).hexdigest(), 'raw-inspect'])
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
            mock_interpreter(helper)
            script = local_raw_guard(script, helper, directory)
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                       SELECTOR_LOG=str(log), RUNNER_TEMP=directory)
            env.pop("COMPACT_CURRENT_READABLE_RAW_EPOCH", None)
            env.pop("COMPACT_VECTOR_QUALIFICATION_PROFILE", None)
            result = subprocess.run(["bash", "-c", script], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 71, result.stderr)
            expected = "pr841-runtime120-v1:" + hashlib.sha256(subject.read_bytes()).hexdigest()
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]['epoch'], expected)
            self.assertEqual(calls[0]['profile'], 'pr841-runtime120-v1')
            self.assertEqual(calls[0]['args'][-1], 'raw-inspect')
            log.unlink()
            env["COMPACT_CURRENT_READABLE_RAW_EPOCH"] = "historical-v2"
            refused = subprocess.run(["bash", "-c", script], cwd=ROOT, env=env,
                                     capture_output=True, text=True, timeout=20)
            self.assertNotEqual(refused.returncode, 0)
            self.assertFalse(log.exists())

    def test_real_selector_refuses_missing_policy_before_proof_output(self):
        policy = ROOT / "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json"
        self.assertTrue(policy.is_file())
        body = step(self.workflow, "product-proofs",
                    "Qualify complete nested-product APIs and selected proofs")
        script = textwrap.dedent(body.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory(prefix="pr841-raw-real-guard-") as directory:
            absent = str(Path(directory) / 'absent-policy.json')
            self.assertFalse(Path(absent).exists())
            self.assertIn(str(policy.relative_to(ROOT)), script)
            script = script.replace(str(policy.relative_to(ROOT)), absent)
            self.assertIn('raw_policy=' + absent, script)
            script = local_raw_guard(script, sys.executable, directory)
            env = dict(os.environ, RUNNER_TEMP=directory, COMPACTC="/missing/compactc")
            env.pop("COMPACT_CURRENT_READABLE_RAW_EPOCH", None)
            env.pop("COMPACT_VECTOR_QUALIFICATION_PROFILE", None)
            result = subprocess.run(["bash", "-c", script], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue('native Linuxx86 entry only' in result.stderr or
                            'non-root native Linuxx86 runner required' in result.stderr or
                            'explicit PR841 RAW build marker required' in result.stderr or
                            'Root-admitted non-job-writable stdlib domain required' in result.stderr,
                            result.stderr)
            self.assertFalse((Path(directory) / "compact-vector-component-products-recipe").exists())
            self.assertFalse((Path(directory) / "compact-vector-component-products-proof").exists())

    def test_named_shards_and_wallet_select_explicit_signed_profile(self):
        named = step(self.workflow, "native-scenarios",
                     "Run assigned named native scenarios with proofs")
        wallet = step(self.workflow, "native-backend",
                      "Check and test native Rust backend")
        self.assertLess(named.index("raw-inspect"), named.index("check_compactc_target.py"))
        self.assertIn('--proof --scenario-shard "$SHARD" --current-readable-raw '
                      '--current-readable-raw-profile pr841-runtime120-v1', named)
        self.assertLess(wallet.index("raw-inspect"), wallet.index("check_native_ci.sh"))
        self.assertIn("--wallet-only --current-readable-raw "
                      "--current-readable-raw-profile=pr841-runtime120-v1", wallet)


if __name__ == "__main__":
    unittest.main()
