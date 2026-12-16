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


"""Keep the four original carrier compiler cases on their required genuine owner."""
import ast
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
METHODS = ('test_exact_typed_nested_map_source_emits_both_carriers', 'test_incompatible_conditional_dimension_is_not_coerced', 'test_reversed_conditional_carriers_emit_without_a_common_type_waiver', 'test_variable_uint_to_field_stays_an_explicit_conversion')


class StatefulCarrierCompilerOwnerTests(unittest.TestCase):
    def test_exact_four_cases_have_required_same_run_compiler_owner(self):
        path = ROOT / "tools/compact-rust-backend/compiler_check_stateful_aggregate_carrier_cast.py"
        source = path.read_text()
        tree = ast.parse(source)
        case = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                    and node.name == "StatefulAggregateCarrierCompilerTests")
        methods = tuple(sorted(node.name for node in case.body
                               if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")))
        self.assertEqual(methods, METHODS)
        expected = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == "EXPECTED_METHODS"
                                for target in node.targets))
        self.assertEqual(ast.literal_eval(expected), METHODS)
        self.assertIn('ORIGINAL_MODULE = "test_stateful_aggregate_carrier_cast"', source)
        self.assertIn('selected != EXPECTED_METHODS', source)
        self.assertIn('result.testsRun == len(EXPECTED_METHODS) and not result.skipped', source)
        self.assertIn('return 0 if result.wasSuccessful() and complete else 1', source)
        self.assertFalse((ROOT / "tools/compact-rust-backend/test_stateful_aggregate_carrier_cast.py").exists())
        self.assertFalse(path.name.startswith("test_"))
        fixture = ROOT / "tools/compact-rust-backend/tests/strict-field-successors/functional/vector_map_fixture/vector_map_composition.compact"
        self.assertEqual(hashlib.sha256(fixture.read_bytes()).hexdigest(),
                         "5825cb9237d12826208ea8ee6305eee5edb1471de64c7999394cfaa43e5b9b15")
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        owner = workflow.split("  fixture-freshness:\n", 1)[1].split("\n  compiler-tests:\n", 1)[0]
        step = owner.split("      - name: Check four stateful carrier compiler regressions with current same-run pair\n", 1)[1].split("      - name: ", 1)[0]
        self.assertLess(owner.index("Import current same-run compiler before payload overlay"),
                        owner.index("Check four stateful carrier compiler regressions"))
        self.assertLess(owner.index("Capture clean actual compiler Source69 and independent context"),
                        owner.index("Check four stateful carrier compiler regressions"))
        self.assertIn("needs: [compiler-linux, compiler-linux-b4]", owner)
        self.assertIn("COMPACT_STATEFUL_CARRIER_COMPILER_CHECKS: '1'", step)
        self.assertIn('COMPACTC="$CURRENT_COMPILER_PACKAGE/bin/compactc"', step)
        self.assertIn('COMPACTC_SCHEME="$CURRENT_COMPILER_PACKAGE/bin/compactc-scheme"', step)
        self.assertIn("python3 -X faulthandler -u tools/compact-rust-backend/compiler_check_stateful_aggregate_carrier_cast.py", step)
        self.assertNotIn("continue-on-error", owner)
        self.assertNotIn("if:", step)
        self.assertIn("${{ runner.temp }}/stateful-carrier.*.log", owner)


if __name__ == "__main__":
    unittest.main()
