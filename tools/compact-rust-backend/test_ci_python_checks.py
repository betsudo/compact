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
import json
from pathlib import Path
import unittest

import ci_python_checks as gate


class PublicGateTests(unittest.TestCase):
    def test_public_workflow_provisions_real_clippy_before_strict_accounting(self):
        workflow = (Path(__file__).resolve().parents[2] /
                    '.github/workflows/rust-backend-checks.yml').read_text()
        public = workflow.split('  public-python:\n', 1)[1].split('  required:\n', 1)[0]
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
        self.assertIn('timeout-minutes: 15', public)
        self.assertIn('--diagnostics', execution)
        self.assertIn('path: ${{ runner.temp }}/public-python.json', execution)
        self.assertIn('if-no-files-found: error', execution)
        self.assertNotIn('public-python-progress', execution)
        self.assertFalse(any('test_external_library_clippy' in name for name in gate.MANUAL_GRAPH_METHODS))

    def test_compiler_proof_jobs_fetch_pinned_source_before_broad_python_suite(self):
        workflow = (Path(__file__).resolve().parents[2] /
                    '.github/workflows/build-compiler.yml').read_text()
        suite = "python3 -m unittest discover -s tools/compact-rust-backend -p 'test_*.py'"
        fetch = ('git fetch --no-tags --depth=1 '
                 'https://github.com/LFDT-Minokawa/compact.git '
                 '672bd0f226f47a7d036c5c074ce71fbe1af1925e')
        object_check = ("git cat-file -e '672bd0f226f47a7d036c5c074ce71fbe1af1925e:"
                        "test-contracts/primitives/field/casts/to_boolean/compile.pass.test.ts'")
        self.assertEqual(workflow.count(suite), 8)
        self.assertEqual(workflow.count(fetch), 8)
        self.assertEqual(workflow.count(object_check), 8)
        for section in workflow.split(suite)[:-1]:
            run = section.rsplit('      - name: Resolve locked ledger proof fixtures\n', 1)[-1]
            self.assertIn(fetch, run)
            self.assertIn(object_check, run)
            self.assertLess(run.index(fetch), run.index(object_check))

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
