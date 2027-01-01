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

"""Prove that the public gate cannot turn failed/skipped/incomplete work green."""
import io
import copy
import ast
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest

import ci_python_checks as gate


class PublicGateTests(unittest.TestCase):
    def test_retained_archive_skip_roster_tracks_both_required_artifacts(self):
        policy = ('test_source430_pr841_policy.Source430Pr841Policy.'
                  'test_existing_archive_checkout_preserves_signed_pr831_bytes')
        reader = ('test_source430_pr841_reader.Pr841ReaderSource.'
                  'test_real_eighty_four_megabyte_archive_streams_with_exact_pin')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            checkout, static, assembled = (root / name for name in
                                           ('checkout', 'static', 'assembled'))
            self.assertEqual(gate.retained_archive_skips(checkout, static, assembled),
                             {policy, reader})
            checkout.mkdir()
            static.mkdir()
            (static / 'source430-static.tar.gz').touch()
            self.assertEqual(gate.retained_archive_skips(checkout, static, assembled),
                             {reader})
            installed = (assembled / 'tools/compact-rust-backend/tests/'
                         'current-emission-corpus-source430/evidence/archived239.zip')
            installed.parent.mkdir(parents=True)
            installed.touch()
            self.assertEqual(gate.retained_archive_skips(checkout, static, assembled),
                             set())

    def test_public_workflow_provisions_real_clippy_before_strict_accounting(self):
        workflow = (Path(__file__).resolve().parents[2] /
                    '.github/workflows/rust-backend-checks.yml').read_text()
        for job, lane in (("public-python", "general"), ("public-corpus", "corpus")):
            public = workflow.split('  ' + job + ':\n', 1)[1].split('\n  public-corpus:\n', 1)[0].split('\n  required:\n', 1)[0]
            before, execution = public.split('      - name: Run public unit and sidecar controls\n', 1)
            self.assertIn('git fetch --no-tags --depth=1 https://github.com/LFDT-Minokawa/compact.git '
                          '672bd0f226f47a7d036c5c074ce71fbe1af1925e', before)
            setup = before.split('      - name: Install pinned Rust for real Python Clippy regression\n', 1)[1]
            self.assertIn('uses: dtolnay/rust-toolchain@631a55b12751854ce901bb631d5902ceb48146f7', setup)
            self.assertIn('toolchain: 1.99.0', setup)
            self.assertIn('components: clippy', setup)
            self.assertNotIn('if:', setup)
            self.assertNotIn('continue-on-error', public)
            self.assertIn('ci_python_checks.py', execution)
            self.assertIn('timeout-minutes: ' + ('60' if lane == 'general' else '15'), public)
            self.assertIn('--diagnostics', execution)
            self.assertIn('env -u LD_LIBRARY_PATH PYTHONPATH=.github/scripts:tools/compact-rust-backend', execution)
            self.assertIn('path: ${{ runner.temp }}/public-python.json', execution)
            self.assertIn('if-no-files-found: error', execution)
            self.assertNotIn('public-python-progress', execution)
            self.assertFalse(any('test_external_library_clippy' in name for name in gate.MANUAL_GRAPH_METHODS))

            self.assertIn('--lane ' + lane, execution)
            self.assertIn('summary: ${{ steps.public.outputs.summary }}', public)
            self.assertIn('attempt-${{ github.run_attempt }}', execution)
            if lane == 'general':
                self.assertIn('fetch-depth: 0', before)
                self.assertIn('22030293fb7bddd004dd39d054857400e2f345ab', before)
                self.assertIn('nixpkgs.legacyPackages.x86_64-linux.gnupg', before)
                self.assertIn('8737081eaa407f1588a36263d1d01391951863648328d2f899135cc9fa79668c', before)
        self.assertIn('needs: [checks, public-python, public-corpus]', workflow)
        self.assertIn("verify_lane_summaries(json.loads(os.environ['RESULTS']), source)", workflow)
        script = Path(__file__).resolve().parents[2] / '.github/scripts/test_native_current75_observation.py'
        node = next(n for n in ast.parse(script.read_text()).body
                    if isinstance(n, ast.FunctionDef) and n.name == 'previous_public_owner_lanes')
        namespace = dict(hashlib=hashlib)
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<exact workflow inverse>', 'exec'), namespace)
        inverse = namespace['previous_public_owner_lanes']
        self.assertEqual(hashlib.sha256(inverse(workflow).encode()).hexdigest(), 'f71f1029b20b7f792a93cec6ecf131e0e8a9f0d4541f5cfb657b408adcac4300')
        with self.assertRaises(ValueError): inverse(workflow.replace('--lane corpus', '--lane all', 1))

    def test_compiler_proof_jobs_require_one_complete_python_gate(self):
        workflow = (Path(__file__).resolve().parents[2] /
                    '.github/workflows/build-compiler.yml').read_text()
        suite = "python3 -m unittest discover -s tools/compact-rust-backend -p 'test_*.py'"
        fetch = ('git fetch --no-tags --depth=1 '
                 'https://github.com/LFDT-Minokawa/compact.git '
                 '672bd0f226f47a7d036c5c074ce71fbe1af1925e')
        object_check = ("git cat-file -e '672bd0f226f47a7d036c5c074ce71fbe1af1925e:"
                        "test-contracts/primitives/field/casts/to_boolean/compile.pass.test.ts'")
        self.assertNotIn(suite, workflow)
        controls = workflow.split('  python-controls:\n', 1)[1].split('\n  fixture-freshness:\n', 1)[0]
        self.assertIn('needs: [license-check, source-preflight]', controls)
        self.assertIn('timeout-minutes: 60', controls)
        self.assertIn('fetch-depth: 0', controls)
        self.assertIn('components: clippy, rustfmt', controls)
        self.assertIn(fetch, controls)
        self.assertIn('22030293fb7bddd004dd39d054857400e2f345ab', controls)
        self.assertIn('nixpkgs.legacyPackages.x86_64-linux.gnupg', controls)
        self.assertLess(controls.index('Realize exact RAW GPGV'),
                        controls.index('Run all public Python controls once'))
        self.assertIn('env -u LD_LIBRARY_PATH PYTHONPATH=.github/scripts:tools/compact-rust-backend', controls)
        self.assertIn('ci_python_checks.py', controls)
        self.assertIn('--lane all --diagnostics --receipt', controls)
        self.assertIn('public-python-all.json', controls)
        self.assertNotIn('continue-on-error', controls)
        proof_jobs = ('constructor-vector', 'generated-api', 'build', 'product-proofs',
                      'component-vector-proof', 'outer-vector-proof', 'native-scenarios',
                      'native-backend')
        for name in proof_jobs:
            with self.subTest(job=name):
                tail = workflow.split('  ' + name + ':\n', 1)[1]
                next_job = re.search(r'(?m)^  [a-z][a-z0-9-]*:\n', tail)
                section = tail[:next_job.start() if next_job else len(tail)]
                self.assertIn('python-controls', section.split('    needs:', 1)[1].split('\n', 1)[0])
                self.assertIn("needs.python-controls.result == 'success'", section)
                run = section.split('      - name: Resolve locked ledger proof fixtures\n', 1)[1]
                self.assertIn(fetch, run)
                self.assertIn(object_check, run)
                self.assertLess(run.index(fetch), run.index(object_check))
                self.assertNotIn(suite, section)
                if name in ('product-proofs', 'component-vector-proof', 'outer-vector-proof',
                            'native-scenarios', 'native-backend'):
                    self.assertLess(section.index('Realize exact RAW GPGV from locked Nix input'),
                                    section.index('raw-inspect'))
                    self.assertIn('nixpkgs.legacyPackages.x86_64-linux.gnupg', section)
                    self.assertIn('8737081eaa407f1588a36263d1d01391951863648328d2f899135cc9fa79668c',
                                  section)
        complete = workflow.split('  complete:\n', 1)[1]
        self.assertIn('python-controls', complete.split('    needs:', 1)[1].split('\n', 1)[0])
        self.assertIn('PYTHON_RESULT: ${{ needs.python-controls.result }}', complete)
        self.assertIn('test "$PYTHON_RESULT" = success', complete)

    def execute(self, action, expected_skips=frozenset(), *, stream=None, **options):
        class Probe(unittest.TestCase):
            def runTest(self):
                action(self)
        return gate.run_suite(unittest.TestSuite([Probe()]),
                              expected_skips=expected_skips,
                              stream=io.StringIO() if stream is None else stream, **options)

    def test_success_runs_the_body(self):
        called = []
        default_output = io.StringIO()
        receipt = self.execute(lambda _: called.append("executed"), stream=default_output)
        self.assertEqual(called, ["executed"])
        self.assertTrue(receipt["successful"])
        self.assertEqual(receipt["fully_exercised_methods"], 1)
        self.assertNotIn("PUBLIC_TEST ", default_output.getvalue())
        class FlushedOutput(io.StringIO):
            def __init__(self):
                super().__init__()
                self.flushed = []
            def flush(self):
                self.flushed.append(self.getvalue())
                super().flush()
        observed_output, nested_output = FlushedOutput(), io.StringIO()
        def observed_action(_):
            called.append("observed")
            starts = [line for line in observed_output.getvalue().splitlines()
                      if line.startswith("PUBLIC_TEST ")]
            self.assertEqual(len(starts), 1)
            self.assertEqual(json.loads(starts[0][len("PUBLIC_TEST "):])["event"], "START")
            self.assertTrue(any(frame.endswith(starts[0] + "\n")
                                for frame in observed_output.flushed))
            nested = self.execute(lambda _: called.append("nested"), stream=nested_output)
            self.assertTrue(nested["successful"])
        observed = self.execute(observed_action, diagnostics=True, stream=observed_output)
        self.assertEqual(called, ["executed", "observed", "nested"])
        self.assertEqual(observed, receipt)
        self.assertNotIn("PUBLIC_TEST ", nested_output.getvalue())
        events = [json.loads(line[len("PUBLIC_TEST "):])
                  for line in observed_output.getvalue().splitlines() if line.startswith("PUBLIC_TEST ")]
        self.assertEqual([row["event"] for row in events], ["START", "END"])
        self.assertEqual(events[0]["test_id"], events[1]["test_id"])
        self.assertEqual([row["ordinal"] for row in events], [1, 1])
        self.assertGreaterEqual(events[1]["seconds"], 0)
        self.assertNotIn("successful", events[1])

    def test_failure_and_exception_fail_the_gate(self):
        def error(_):
            raise RuntimeError("actual body error")
        for action in (lambda case: case.fail("actual assertion"), error):
            with self.subTest(action=action):
                receipt = self.execute(action)
                self.assertFalse(receipt["successful"])
                self.assertEqual(receipt["failures"] + receipt["errors"], 1)
                self.assertEqual(self.execute(action, diagnostics=True), receipt)

    def test_unknown_skip_cannot_pass(self):
        receipt = self.execute(lambda case: case.skipTest("unexpected"))
        self.assertFalse(receipt["successful"])
        self.assertEqual(len(receipt["unexpected_skips"]), 1)
        self.assertEqual(receipt["fully_exercised_methods"], 0)
        observed = self.execute(lambda case: case.skipTest("unexpected"), diagnostics=True)
        self.assertEqual(observed, receipt)

    def test_missing_expected_skip_requires_a_policy_review(self):
        receipt = self.execute(lambda _: None, frozenset({"previously.manual.case"}))
        self.assertFalse(receipt["successful"])
        self.assertEqual(receipt["missing_expected_skips"], ["previously.manual.case"])

    def test_empty_and_duplicate_selection_refuse(self):
        class Probe(unittest.TestCase):
            def runTest(self):
                pass
        for suite in (unittest.TestSuite(), unittest.TestSuite([Probe(), Probe()])):
            with self.subTest(suite=suite), self.assertRaisesRegex(ValueError, "empty or.*duplicate"):
                gate.run_suite(suite, stream=io.StringIO())

    def test_subtest_skips_count_events_and_parent_separately(self):
        class Probe(unittest.TestCase):
            def runTest(self):
                for n in (1, 2):
                    with self.subTest(n=n):
                        self.skipTest("same parent, two events")
        case = Probe()
        receipt = gate.run_suite(unittest.TestSuite([case]),
                                 expected_skips=frozenset({case.id()}), stream=io.StringIO())
        self.assertTrue(receipt["successful"])
        self.assertEqual(receipt["skip_events"], 2)
        self.assertEqual(len(receipt["skipped_parent_methods"]), 1)
        self.assertEqual(receipt["fully_exercised_methods"], 0)
        observed_case = Probe()
        observed = gate.run_suite(unittest.TestSuite([observed_case]),
                                 expected_skips=frozenset({observed_case.id()}),
                                 stream=io.StringIO(), diagnostics=True)
        self.assertEqual(observed, receipt)

    def test_early_termination_cannot_qualify_unrun_cases(self):
        class Stopper(unittest.TestCase):
            def runTest(self):
                pass

            def run(self, result=None):
                result = super().run(result)
                result.stop()
                return result

        class Unrun(unittest.TestCase):
            def runTest(self):
                self.fail("must remain unrun after explicit stop")

        receipt = gate.run_suite(unittest.TestSuite([Stopper(), Unrun()]),
                                 expected_skips=frozenset(), stream=io.StringIO())
        self.assertEqual(receipt["selected_methods"], 2)
        self.assertEqual(receipt["methods_run"], 1)
        self.assertEqual(receipt["failures"], 0)
        self.assertFalse(receipt["successful"])
        observed_output = io.StringIO()
        observed = gate.run_suite(unittest.TestSuite([Stopper(), Unrun()]),
                                 expected_skips=frozenset(), stream=observed_output,
                                 diagnostics=True)
        self.assertEqual(observed, receipt)
        events = [json.loads(line[len("PUBLIC_TEST "):])
                  for line in observed_output.getvalue().splitlines() if line.startswith("PUBLIC_TEST ")]
        self.assertEqual([row["event"] for row in events], ["START", "END"])
        self.assertTrue(all("Stopper" in row["test_id"] for row in events))
        self.assertFalse(observed["successful"])

    def lane_fixture(self):
        trace = []
        class General(unittest.TestCase):
            @classmethod
            def setUpClass(cls): trace.append("setup")
            @classmethod
            def tearDownClass(cls): trace.append("teardown")
            def test_a(self): trace.append("body")
            def test_skip(self): self.skipTest("original manual control")
        class Corpus(unittest.TestCase):
            def test_dense(self): trace.append("corpus")
        Corpus.__module__ = gate.CORPUS_MODULE
        skipped = General("test_skip").id()
        suite = unittest.TestSuite([unittest.TestSuite([General("test_a"), General("test_skip")]),
                                   unittest.TestSuite([Corpus("test_dense")])])
        return suite, frozenset({skipped}), trace

    def toy_lane_summaries(self):
        summaries = {}
        for lane in gate.LANES:
            suite, skips, _ = self.lane_fixture()
            suite, ids, plan = gate.partition_suite(suite, lane, expected_skips=skips)
            receipt = gate.run_suite(suite, expected_skips=set(ids) & skips, stream=io.StringIO())
            receipt.update(format="compact-public-python-checks/lane-v1",
                selection=dict(lane=lane, ids=ids, plan=plan, source_sha="a" * 40))
            summaries[lane] = gate.lane_summary(receipt, expected_skips=skips)
        return {"checks": dict(result="success", outputs={}),
                **{job: dict(result="success", outputs=dict(summary=json.dumps(summaries[lane])))
                   for job, lane in (("public-python", "general"), ("public-corpus", "corpus"))}}, skips

    def test_lane_partition_retains_nested_order_fixtures_and_strict_skip_law(self):
        suite, skips, trace = self.lane_fixture()
        selected, ids, plan = gate.partition_suite(suite, "general", expected_skips=skips)
        self.assertIsInstance(list(selected)[0], unittest.TestSuite)
        self.assertEqual([x.id() for x in gate.cases(selected)], ids)
        self.assertTrue(gate.run_suite(selected, expected_skips=skips, stream=io.StringIO())["successful"])
        self.assertEqual(trace, ["setup", "body", "teardown"])
        self.assertEqual(plan["global_count"], 3)
        whole, whole_ids, _ = gate.partition_suite(suite, "all", expected_skips=skips)
        self.assertIs(whole, suite)
        self.assertEqual(len(whole_ids), 3)
        for lane in ("", None, "unknown"):
            with self.subTest(lane=lane), self.assertRaises(ValueError):
                gate.partition_suite(suite, lane, expected_skips=skips)
        for bad, expected in ((unittest.TestSuite(), skips),
                (unittest.TestSuite([*gate.cases(suite), *gate.cases(suite)]), skips),
                (suite, skips | {"missing.original.skip"}),
                (unittest.TestSuite(list(suite)[:1]), skips)):
            with self.assertRaises(ValueError): gate.partition_suite(bad, "corpus", expected_skips=expected)

    def test_complete_lane_summaries_refuse_omission_corruption_and_cross_source(self):
        results, skips = self.toy_lane_summaries()
        self.assertEqual(len(gate.verify_lane_summaries(results, "a" * 40, expected_skips=skips)), 2)
        variants = []
        missing = copy.deepcopy(results); del missing["public-corpus"]; variants.append(missing)
        failed = copy.deepcopy(results); failed["checks"]["result"] = "skipped"; variants.append(failed)
        for field, value in (("lane", "general"), ("source_sha", "b" * 40),
                ("selected_count", 2), ("selected_ids_sha256", "0" * 64), ("successful", False),
                ("skip_events", 1), ("extra", True)):
            changed = copy.deepcopy(results); summary = json.loads(changed["public-corpus"]["outputs"]["summary"])
            summary[field] = value; changed["public-corpus"]["outputs"]["summary"] = json.dumps(summary); variants.append(changed)
        changed = copy.deepcopy(results); summary = json.loads(changed["public-corpus"]["outputs"]["summary"])
        summary["plan"]["full_ids_sha256"] = "0" * 64
        changed["public-corpus"]["outputs"]["summary"] = json.dumps(summary); variants.append(changed)
        duplicate = copy.deepcopy(results); raw = duplicate["public-corpus"]["outputs"]["summary"]
        duplicate["public-corpus"]["outputs"]["summary"] = '{"lane":"corpus",' + raw[1:]; variants.append(duplicate)
        omitted = copy.deepcopy(results); omitted["public-corpus"]["outputs"] = {}; variants.append(omitted)
        for bad in variants:
            with self.subTest(bad=bad), self.assertRaises((ValueError, KeyError)):
                gate.verify_lane_summaries(bad, "a" * 40, expected_skips=skips)

    def test_actual_discovery_partitions_every_original_id_without_running_methods(self):
        suite = gate.discover()
        ids = [case.id() for case in gate.cases(suite)]
        parts = [gate.partition_suite(suite, lane) for lane in gate.LANES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(parts[0][1]) | set(parts[1][1]), set(ids))
        self.assertFalse(set(parts[0][1]) & set(parts[1][1]))
        self.assertEqual(len(parts[1][1]), 8)
        self.assertTrue(all(x.startswith(gate.CORPUS_MODULE + ".") for x in parts[1][1]))
        self.assertEqual(parts[0][1], [x for x in ids if not x.startswith(gate.CORPUS_MODULE + ".")])
        self.assertEqual(parts[0][2], parts[1][2])
        self.assertEqual(set(parts[0][2]["partitions"]["general"]["expected_skips"]), gate.EXPECTED_SKIPS)
        self.assertEqual(parts[1][2]["partitions"]["corpus"]["expected_skips"], [])
