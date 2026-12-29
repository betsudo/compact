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

"""Proof-profile selection must preserve workload and failure propagation."""
import os
import io
import json
import gzip
import hashlib
from contextlib import contextmanager, nullcontext, redirect_stdout
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
import tomllib
from unittest.mock import patch

import check_compactc_target as cli
import check_constructor_equality_proof_preflight as equality
import check_constructor_vector_proof_preflight as vector
import proof_commands
from consumer_cargo import with_pinned_patches

ROOT = Path(__file__).resolve().parents[2]


class ProofCommands(unittest.TestCase):
    def sealed_pr831_workflow(self):
        body = gzip.decompress((ROOT / 'tools/compact-rust-backend/tests/'
            'pr841-workflow-draft/pr831-build-compiler.yml.gz').read_bytes())
        self.assertEqual(hashlib.sha256(body).hexdigest(),
                         '6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d')
        return body.decode()

    @contextmanager
    def archived_raw_context(self, raw):
        # The sealed RAW cohort predates this runtime source. Mock only its
        # two stale context bodies to exercise downstream fanout;
        # all other pins still use the production physical reader.
        archived = {pin['path']: pin for pin in raw._active_view()['contextPins']
                    if raw._physical_file(pin['path'])[1] != pin}
        self.assertEqual(set(archived), {
            'runtime-rs/src/recording.rs', 'runtime-rs/src/transaction.rs',
        })
        physical = raw._physical

        def historical_only(pin):
            if pin['path'] in archived:
                self.assertEqual(pin, archived[pin['path']])
                return b''  # These context bytes are never interpreted here.
            return physical(pin)

        with patch.object(raw, '_physical', side_effect=historical_only):
            yield

    def test_current_raw_live_checkout_refuses_archived_context(self):
        import current_readable_raw as raw
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            raw.activate(True, {})

    def test_isolated_consumer_copies_versioned_root_patch_table(self):
        manifest = '[package]\nname = "isolation-control"\nversion = "0.1.0"\n'
        expected = tomllib.loads((ROOT / "Cargo.toml").read_text())["patch"]
        rendered = with_pinned_patches(manifest, ROOT)
        self.assertEqual(tomllib.loads(rendered)["patch"], expected)
        self.assertEqual(tomllib.loads(rendered)["package"], tomllib.loads(manifest)["package"])
        with self.assertRaisesRegex(ValueError, "already has Cargo patches"):
            with_pinned_patches(rendered, ROOT)

    def test_constructor_proof_consumers_inherit_single_sdk_patch_table(self):
        expected = tomllib.loads((ROOT / "Cargo.toml").read_text())["patch"]
        for owner in (vector, equality):
            with self.subTest(owner=owner.__name__):
                manifest = tomllib.loads(owner.consumer_manifest("compact-contract-control"))
                self.assertEqual(manifest["patch"], expected)
                self.assertEqual(manifest["dependencies"]["contract"]["package"],
                                 "compact-contract-control")

    def test_native_scenario_inventory_and_shard_partition(self):
        # Freeze the complete pre-shard default invocation list, including
        # which focused modes historically received --proof.
        selectors = (
            "--qualified-coin-cell", "--native-zswap-intents", "--kernel-shielded-effects",
            "--shielded-receive", "--shielded-merge", "--shielded-send", "--stateful-struct",
            "--field-observation", "--composite-zswap", "--micro-dao-token",
            "--micro-dao-reveal", "--transient-receive-send", "--canonical-output-order",
            "--terminal-lexical-return", "--micro-dao-advance", "--micro-dao-set-topic",
            "--micro-dao-buy-in", "--micro-dao-cash-out", "--micro-dao-vote-commit",
            "--coracle-guess", "--coracle-concede", "--coracle-start",
            "--coracle-withdraw", "--wide-add", "--stateful-assert",
            "--witness-composition",
        )
        without_proof = {"--stateful-struct", "--wide-add", "--stateful-assert",
                         "--witness-composition"}
        self.assertEqual(cli.NATIVE_SCENARIOS,
                         tuple((selector, selector not in without_proof) for selector in selectors))
        checked_in = json.loads((ROOT / "tools/compact-rust-backend/native_scenario_shards.json").read_text())
        self.assertEqual(checked_in["shard_count"], 3)
        self.assertEqual([row["selector"] for row in checked_in["scenarios"]], list(selectors))
        self.assertEqual({row["shard"] for row in checked_in["scenarios"]}, {0, 1, 2})
        self.assertEqual(sum(len(cli.select_native_scenario_shard(i)) for i in range(3)),
                         len(selectors))
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        self.assertIn("shard: [0, 1, 2]", workflow)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "tools/compact-rust-backend/native_scenario_shards.json"
            manifest.parent.mkdir(parents=True)
            inventory = {
                "format": "compact-native-scenario-shards/v1", "shard_count": 3,
                "scenarios": [{"selector": selector, "shard": i % 3}
                              for i, selector in enumerate(selectors)],
            }
            manifest.write_text(json.dumps(inventory))
            with patch.object(cli, "ROOT", root):
                shards = [cli.select_native_scenario_shard(i) for i in range(3)]
                self.assertEqual(sum(map(len, shards)), len(selectors))
                self.assertEqual({selector for shard in shards for selector, _ in shard},
                                 set(selectors))
                inventory["scenarios"].pop()
                manifest.write_text(json.dumps(inventory))
                with self.assertRaisesRegex(ValueError, "inventory differs"):
                    cli.select_native_scenario_shard(0)

    def test_native_shard_and_core_dispatch_do_not_repeat_cases(self):
        for shard in range(3):
            with patch.object(cli.sys, "argv", ["check_compactc_target.py", "--scenario-shard", str(shard)]), \
                 patch.object(cli, "run") as run, \
                 patch.object(cli.native_targets, "check") as native:
                cli.main()
                self.assertEqual([call.args[2] for call in run.call_args_list],
                                 [selector for selector, _ in cli.select_native_scenario_shard(shard)])
                native.assert_not_called()
            with patch.object(cli.sys, "argv", ["check_compactc_target.py", "--proof", "--scenario-shard", str(shard)]), \
                 patch.object(cli, "run") as run, \
                 patch.object(cli, "check_complete_ir_binding"), \
                 patch.object(cli.native_targets, "check") as native:
                cli.main()
                calls = run.call_args_list[1:]  # The first call is the shared source-binding preflight.
                self.assertEqual([(call.args[2], "--proof" in call.args)
                                  for call in calls], list(cli.select_native_scenario_shard(shard)))
                native.assert_not_called()
        with patch.object(cli.sys, "argv", ["check_compactc_target.py", "--core-only"]), \
             patch.object(cli, "run") as run, \
             patch.object(cli.native_targets, "check") as native:
            cli.main()
            run.assert_not_called()
            native.assert_called_once()

    def test_current_raw_self_fanout_preserves_all_modes_and_default_argv(self):
        import current_readable_raw as raw
        class StopAfterFanout(Exception):
            pass
        for current in (False, True):
            for proof in (False, True):
                for shard in (None, 0, 1, 2):
                    with self.subTest(current=current, proof=proof, shard=shard), \
                         (self.archived_raw_context(raw) if current else nullcontext()), \
                         patch.dict(os.environ), patch.object(raw, "_FIRST", raw._UNSET), \
                         patch.object(cli, "run") as run, \
                         patch.object(cli, "check_complete_ir_binding"), \
                         patch.object(cli.native_targets, "check", side_effect=StopAfterFanout) as native:
                        os.environ.pop(raw.MARKER, None)
                        argv = [str(Path(cli.__file__).resolve())]
                        if proof:
                            argv.append("--proof")
                        if shard is not None:
                            argv += ["--scenario-shard", str(shard)]
                        if current:
                            argv.append("--current-readable-raw")
                        with patch.object(cli.sys, "argv", argv):
                            if shard is None:
                                with self.assertRaises(StopAfterFanout):
                                    cli.main()
                                native.assert_called_once()
                            else:
                                cli.main()
                                native.assert_not_called()
                        calls = run.call_args_list
                        if proof:
                            self.assertEqual(calls[0].args[1:4], ("--target", "rust", "--skip-zk"))
                            self.assertNotIn("--current-readable-raw", calls[0].args)
                            calls = calls[1:]
                        scenarios = cli.NATIVE_SCENARIOS if shard is None else cli.select_native_scenario_shard(shard)
                        expected = [(sys.executable, str(Path(cli.__file__).resolve()), selector,
                                     *(("--proof",) if proof and supports_proof else ()),
                                     *(("--current-readable-raw",) if current else ()))
                                    for selector, supports_proof in scenarios]
                        self.assertEqual([call.args for call in calls], expected)

    def test_real_parent_child_current_marker_refuses_stale_cohort_before_compiler(self):
        import current_readable_raw as raw
        class ChildParserStopped(Exception):
            pass
        children = []
        def guarded_run(*arguments, **kwargs):
            if len(arguments) > 1 and Path(arguments[1]).resolve() == Path(cli.__file__).resolve():
                # Preserve the actual parent argv. The changed live source
                # refuses the archived cohort before parser or compiler work.
                command = list(arguments) + ["--core-only", "--scenario-shard", "0"]
                result = subprocess.run(command, cwd=ROOT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                                        capture_output=True, text=True, timeout=30)
                children.append((command, result))
                raise ChildParserStopped
            self.assertEqual(arguments[0], "compiler-must-not-run")
            self.assertEqual(arguments[1:4], ("--target", "rust", "--skip-zk"))
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ), \
             self.archived_raw_context(raw), \
             patch.object(raw, "_FIRST", raw._UNSET), patch.object(cli, "run", side_effect=guarded_run), \
             patch.object(cli, "check_complete_ir_binding"), \
             patch.object(cli.native_targets, "check", side_effect=AssertionError("native compiler ran")):
            os.environ.pop(raw.MARKER, None)
            target = Path(temporary) / "never-created-target"
            os.environ.update(COMPACTC="compiler-must-not-run", CARGO_TARGET_DIR=str(target))
            with patch.object(cli.sys, "argv", [str(Path(cli.__file__).resolve()), "--proof",
                                                 "--scenario-shard", "2", "--current-readable-raw"]), \
                 self.assertRaises(ChildParserStopped):
                cli.main()
            self.assertEqual(len(children), 1)
            command, result = children[0]
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(command[2:-3], ["--shielded-merge", "--proof", "--current-readable-raw"])
            self.assertIn("physical current RAW pin identity differs", result.stderr)
            self.assertNotIn("explicit --current-readable-raw required", result.stderr)
            # The same parser conflict still refuses independently when no
            # archived marker or RAW selection is involved.
            parser_only = subprocess.run([sys.executable, str(Path(cli.__file__).resolve()),
                                          "--core-only", "--scenario-shard", "0"], cwd=ROOT,
                                         env={k:v for k,v in os.environ.items() if k != raw.MARKER},
                                         capture_output=True, text=True, timeout=30)
            self.assertEqual(parser_only.returncode, 2, parser_only.stderr)
            self.assertIn("--core-only and --scenario-shard are mutually exclusive", parser_only.stderr)
            # The same inherited epoch without explicit child intent must still refuse.
            missing_flag = [sys.executable, str(Path(cli.__file__).resolve()), "--shielded-merge", "--proof",
                            "--core-only", "--scenario-shard", "0"]
            refused = subprocess.run(missing_flag, cwd=ROOT,
                                     env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                                     capture_output=True, text=True, timeout=30)
            self.assertEqual(refused.returncode, 1, refused.stderr)
            self.assertIn("explicit --current-readable-raw required", refused.stderr)
            self.assertFalse(target.exists())

    def test_repository_proof_profile_preserves_checked_workspace_code(self):
        manifest = tomllib.loads((ROOT / "Cargo.toml").read_text())
        profile = manifest["profile"]["proof-checks"]
        self.assertEqual(profile["inherits"], "dev")
        self.assertIs(profile["debug-assertions"], True)
        self.assertIs(profile["overflow-checks"], True)
        # Dependency optimization must not become a workspace-wide release build
        # or acquire package-specific overrides that disable the inherited checks.
        self.assertNotIn("opt-level", profile)
        self.assertEqual(profile["package"], {"*": {"opt-level": 3}})

    def test_workflow_preparation_uses_the_same_checked_proof_profile(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        preparation = [shlex.split(line.strip()) for line in workflow.splitlines()
                       if line.lstrip().startswith("cargo run ")
                       and "--prepare-proof-material" in line]
        self.assertEqual(len(preparation), 7, "each independent proof owner prepares verified material")
        for command in preparation:
            boundary = command.index("--")
            options = command[:boundary]
            self.assertEqual(options[options.index("--profile") + 1], "proof-checks")
            self.assertEqual(options[options.index("-p") + 1], "compact-rust-proof-smoke")
            self.assertIn("--locked", options)
            self.assertIn("--offline", options)
            self.assertNotIn("--release", options)
            self.assertNotIn("-r", options)
            self.assertEqual(options.count("--profile"), 1)
            self.assertEqual(command[boundary + 1], "--prepare-proof-material")

    def test_constructor_boundaries_use_complete_required_proof_gate(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        owner = workflow.split("  build:\n", 1)[1].split("  product-proofs:\n", 1)[0]
        start = owner.index("      - name: Qualify constructor operand boundaries and thirty proof cases\n")
        end = owner.index("      - name: Retain constructor operand boundary proof diagnostics\n", start)
        step = owner[start:end]
        gate = "tools/compact-rust-backend/check_constructor_equality_boundaries_proof.py"
        self.assertEqual(workflow.count(gate), 1)
        self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC"', step)
        self.assertIn('--compiler-receipt "$RUNNER_TEMP/compact-constructor-boundaries-recipe/receipt.json"', step)
        self.assertIn('--ts-runtime "$TS_RUNTIME" --zkir "$ZKIR"', step)
        self.assertIn('CARGO_TARGET_DIR="$RUNNER_TEMP/compact-constructor-equality-target"', step)
        self.assertIn('env -u LD_LIBRARY_PATH nix develop .#compiler --command python3 -X faulthandler -u ' + gate, step)
        self.assertNotIn("--preflight-only", step)
        self.assertNotIn("continue-on-error", step)
        self.assertLess(owner.index("--prepare-proof-material"), start)
        self.assertLess(owner.index("id: constructor_equality_proof"), start)
        retain = owner[end:owner.index("      - name: Qualify isolated witnessed functional SDK\n", end)]
        self.assertIn("if: always() && (steps.constructor_boundaries_proof.outcome == 'success' || steps.constructor_boundaries_proof.outcome == 'failure')", retain)
        for path in ("compact-constructor-boundaries-recipe/", "compact-constructor-boundaries-proof/",
                     "!${{ runner.temp }}/compact-constructor-boundaries-proof/**/cargo-target/**"):
            self.assertIn(path, retain)
        complete = workflow.split("  complete:\n", 1)[1]
        self.assertIn("needs.build.result", complete)
        self.assertIn('test "$NATIVE_RESULT" = success', complete)

    def test_constructor_tuple_guards_use_complete_required_proof_gate(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        owner = workflow.split("  build:\n", 1)[1].split("  product-proofs:\n", 1)[0]
        start = owner.index("      - name: Qualify implicit tuple equality guards and 105 proof cases\n")
        end = owner.index("      - name: Retain implicit tuple equality guard proof diagnostics\n", start)
        step = owner[start:end]
        gate = "tools/compact-rust-backend/check_constructor_tuple_equality_proof.py"
        self.assertEqual(workflow.count(gate), 1)
        self.assertIn('record_compiler_recipe.py --compiler "$COMPACTC"', step)
        self.assertIn('--compiler-receipt "$RUNNER_TEMP/compact-constructor-tuple-guards-recipe/receipt.json"', step)
        self.assertIn('--ts-runtime "$TS_RUNTIME" --zkir "$ZKIR"', step)
        self.assertIn('CARGO_TARGET_DIR="$RUNNER_TEMP/compact-constructor-equality-target"', step)
        self.assertIn('env -u LD_LIBRARY_PATH nix develop .#compiler --command python3 -X faulthandler -u ' + gate, step)
        self.assertNotIn("--preflight-only", step)
        self.assertNotIn("continue-on-error", step)
        self.assertLess(owner.index("--prepare-proof-material"), start)
        self.assertLess(owner.index("id: constructor_boundaries_proof"), start)
        retain = owner[end:owner.index("      - name: Qualify isolated witnessed functional SDK\n", end)]
        self.assertIn("if: always() && (steps.constructor_tuple_guards_proof.outcome == 'success' || steps.constructor_tuple_guards_proof.outcome == 'failure')", retain)
        for path in ("compact-constructor-tuple-guards-recipe/", "compact-constructor-tuple-guards-proof/",
                     "!${{ runner.temp }}/compact-constructor-tuple-guards-proof/**/cargo-target/**"):
            self.assertIn(path, retain)
        complete = workflow.split("  complete:\n", 1)[1]
        self.assertIn("needs.build.result", complete)
        self.assertIn('test "$NATIVE_RESULT" = success', complete)

    def test_capability_preflight_has_required_owner_and_retains_later_live_gate(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        native = (ROOT / "tools/compact-rust-backend/check_native_ci.sh").read_text()
        command = ("env -u LD_LIBRARY_PATH nix develop .#compiler --command env "
                   "COMPACTC=compactc python3 -X faulthandler -u "
                   "tools/compact-rust-backend/check_rejections.py")
        self.assertEqual(workflow.count(command), 2)
        api_job = workflow.split('  generated-api:\n', 1)[1].split('  build:\n', 1)[0]
        self.assertLess(api_job.index("- name: Import authenticated same-run compiler closure"),
                        api_job.index(command))
        compiler_tests = workflow.split('  compiler-tests:\n', 1)[1].split('  build:\n', 1)[0]
        self.assertIn('- name: Run compiler tests', compiler_tests)
        self.assertIn('needs: compiler-linux', compiler_tests)
        complete = workflow.split('  complete:\n', 1)[1]
        self.assertIn('test "$GENERATED_API_RESULT" = success', complete)
        constructor = workflow.split('  constructor-vector:\n', 1)[1].split('  source-preflight:\n', 1)[0]
        self.assertEqual(constructor.count(command), 1)
        self.assertLess(constructor.index('- name: Import authenticated same-run compiler closure'), constructor.index(command))
        self.assertLess(constructor.index(command), constructor.index('--prepare-proof-material'))
        live = command.replace("COMPACTC=compactc", 'COMPACTC="${COMPACTC:-compactc}"')
        self.assertEqual(native.count(live), 1)
        self.assertLess(native.index("--consumer --proof"), native.index(live))

    def test_workspace_clippy_has_required_parallel_owner_and_remains_local(self):
        workflow = self.sealed_pr831_workflow()
        proof_job = workflow.split('  build:\n', 1)[1].split('  native-backend:\n', 1)[0]
        workspace_job = workflow.split('  workspace-rust:\n', 1)[1].split('  generated-api:\n', 1)[0]
        native_job = workflow.split('  native-backend:\n', 1)[1].split('  e2e-tests:\n', 1)[0]
        toolchain = workspace_job.index("      - name: Setup Rust toolchain\n")
        early = workspace_job.index("      - name: Check workspace Clippy\n")
        prepare = proof_job.index("      - name: Prepare verified built-in proof material\n")
        native_prepare = native_job.index("      - name: Prepare verified built-in proof material\n")
        final = native_job.index("      - name: Check and test native Rust backend\n")
        self.assertLess(toolchain, early)
        self.assertIn('test "$GENERATED_API_RESULT" = success', workflow)
        self.assertIn('test "$WORKSPACE_RUST_RESULT" = success', workflow)
        self.assertIn('test "$NATIVE_RESULT" = success', workflow)
        self.assertLess(native_prepare, final)
        expected = "cargo clippy --workspace --exclude compact --all-targets --all-features --locked -- -D warnings"
        commands = [line.strip().removeprefix("run: ") for line in workflow.splitlines()
                    if line.lstrip().startswith(("cargo clippy --workspace ",
                                                  "run: cargo clippy --workspace "))]
        self.assertEqual(commands, [expected, expected])
        constructor = workflow.split('  constructor-vector:\n', 1)[1].split('  source-preflight:\n', 1)[0]
        self.assertEqual(constructor.count(expected), 1)
        self.assertLess(constructor.index('- name: Check workspace Clippy before proof qualification'), constructor.index('--prepare-proof-material'))
        early_step = workspace_job[early:]
        self.assertEqual(early_step.count(expected), 1)
        self.assertNotIn("continue-on-error", early_step)
        self.assertNotIn("MIDNIGHT_PP", early_step)
        final_step = native_job[final:]
        invocation = "run: bash tools/compact-rust-backend/check_native_ci.sh"
        self.assertEqual(final_step.count(invocation), 1)
        self.assertEqual(workflow.count(invocation), 1)
        self.assertNotIn("continue-on-error", final_step)
        complete = workflow.split('  complete:\n', 1)[1]
        required_owners = complete.split('    needs: [', 1)[1].split(']', 1)[0]
        required_owners = {owner.strip() for owner in required_owners.split(',')}
        for owner in ('workspace-rust', 'compiler-linux', 'compiler-linux-b4', 'fixture-freshness'):
            self.assertIn(owner, required_owners)
        native = (ROOT / "tools/compact-rust-backend/check_native_ci.sh").read_text()
        self.assertIn("set -e -o pipefail", native)
        self.assertEqual(native.count(expected), 1)
        self.assertIn('native_mode=(--core-only)', native)
        self.assertIn('check_compactc_target.py --consumer --proof "${native_mode[@]}"', native)
        self.assertIn("--proof --scenario-shard \"$SHARD\"", workflow)
        self.assertIn("fail-fast: false", workflow)
        self.assertIn("cargo test --workspace --exclude compact --locked", native)

    def test_wallet_only_ci_mode_preserves_handoff_and_full_local_gate(self):
        workflow = self.sealed_pr831_workflow()
        workspace = workflow.split("  workspace-rust:\n", 1)[1].split("  generated-api:\n", 1)[0]
        native = workflow.split("  native-backend:\n", 1)[1].split("  e2e-tests:\n", 1)[0]
        self.assertIn("run: cargo test --workspace --exclude compact --locked", workspace)
        self.assertIn("run: bash tools/compact-rust-backend/check_native_ci.sh --wallet-only --current-readable-raw", native)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            mock = '#!/bin/sh\nprintf "%s %s\\n" "${0##*/}" "$*" >> "$TEST_LOG"\n'
            for name in ("df", "du", "cargo", "nix", "python3"):
                path = bin_dir / name
                path.write_text(mock)
                path.chmod(0o755)
            env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ["PATH"],
                       GITHUB_WORKSPACE=str(ROOT), CARGO_TARGET_DIR=str(root / "target"),
                       RUNNER_TEMP=str(root), COMPACTC="/mock/compactc")
            script = ROOT / "tools/compact-rust-backend/check_native_ci.sh"
            modes = ((["--wallet-only"], False, False), ([], True, False),
                     (["--current-readable-raw"], True, True),
                     (["--wallet-only", "--current-readable-raw"], False, True),
                     (["--current-readable-raw", "--wallet-only"], False, True))
            for index, (arguments, full, current) in enumerate(modes):
                log = root / (str(index) + ".log")
                env["TEST_LOG"] = str(log)
                subprocess.run(["bash", str(script), *arguments], cwd=ROOT,
                               env=env, check=True, capture_output=True, text=True)
                calls = log.read_text()
                self.assertIn("check_compactc_target.py --consumer --proof", calls)
                self.assertEqual("--core-only" in calls, not full)
                self.assertEqual("--current-readable-raw" in calls, current)
                self.assertEqual(calls.count("--current-readable-raw"), int(current))
                self.assertIn("check_wallet_handoff.mjs", calls)
                self.assertIn("check_oracle_acceptance.py", calls)
                self.assertEqual("check_rejections.py" in calls, full)
                self.assertEqual("cargo test --workspace --exclude compact --locked" in calls, full)
                self.assertEqual("cargo clippy --workspace --exclude compact" in calls, full)
            for arguments in (["--unknown"], ["--wallet-only", "--wallet-only"],
                              ["--current-readable-raw", "--current-readable-raw"],
                              ["--wallet-only", "--current-readable-raw", "--unexpected"]):
                log = root / "refused.log"
                env["TEST_LOG"] = str(log)
                result = subprocess.run(["bash", str(script), *arguments], cwd=ROOT,
                                        env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("usage:", result.stderr)
                self.assertFalse(log.exists())  # Refuse before any qualification tool.

    def test_current_raw_workflow_flags_match_supported_original_owners(self):
        workflow = self.sealed_pr831_workflow()
        for name in ("vector_component_products", "nested_component_products"):
            command = next(line for line in workflow.splitlines()
                           if "tools/compact-rust-backend/check_" + name + "_proof.py --compiler-receipt" in line)
            self.assertEqual(command.count("--current-readable-raw"), 1)
        for name in ("component_product_vector", "outer_vector_product"):
            command = next(line for line in workflow.splitlines()
                           if "tools/compact-rust-backend/check_" + name + "_proof.py --compiler-receipt" in line)
            self.assertNotIn("--current-readable-raw", command)
        named = next(line for line in workflow.splitlines() if '--proof --scenario-shard "$SHARD"' in line)
        self.assertEqual(named.count("--current-readable-raw"), 1)

    def test_passport_failure_receipts_do_not_wait_for_runtime_package_success(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text().split("  generated-api:\n", 1)[1].split("  build:\n", 1)[0]
        gate = workflow.index("      - name: Check standalone original Passport pure consumers\n")
        retain = workflow.index("      - name: Retain failed Passport qualification diagnostics\n")
        self.assertLess(gate, retain)
        self.assertLess(retain, workflow.index("      - name: Rehearse Rust runtime packages\n"))
        self.assertNotIn("--prepare-proof-material", workflow)
        qualification = workflow[gate:retain]
        failure_upload = workflow[retain:workflow.index('      - name: Rehearse Rust runtime packages\n', retain)]
        self.assertIn("id: passport_current", qualification)
        self.assertNotIn("continue-on-error", qualification)
        self.assertIn("if: failure() && steps.passport_current.outcome == 'failure'", failure_upload)
        self.assertNotIn("runtime-packages", failure_upload)
        self.assertIn("compact-passport-current/", failure_upload)
        self.assertIn("!${{ runner.temp }}/compact-passport-current/cargo-target/**", failure_upload)
        self.assertIn("if-no-files-found: ignore", failure_upload)
        self.assertIn("passport-current-failure-${{ github.sha }}-attempt-${{ github.run_attempt }}", failure_upload)
        # Success still retains the original required package artifact/proof path.
        self.assertIn("if: always() && steps.runtime-packages.outcome == 'success'", workflow)
        self.assertIn("compact-passport-current/formatted-generated-lib.rs", workflow)

    def test_did_zero_proof_keeps_default_valid_and_uses_authenticated_compiler(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        valid = workflow.index("      - name: Qualify selected original DID functional proof\n")
        zero = workflow.index("      - name: Qualify original DID zero timestamp proof\n")
        retain = workflow.index("      - name: Retain failed DID zero timestamp proof diagnostics\n")
        native_job = workflow.split('  build:\n', 1)[1].split('  e2e-tests:\n', 1)[0]
        self.assertLess(native_job.index("- name: Import authenticated same-run compiler closure"),
                        native_job.index("- name: Qualify original DID zero timestamp proof"))
        self.assertLess(workflow.index("- name: Prepare verified built-in proof material"), valid)
        self.assertLess(valid, zero)
        self.assertLess(zero, retain)
        valid_step = workflow[valid:zero]
        self.assertIn('--output "$RUNNER_TEMP/compact-did-functional-proof"', valid_step)
        self.assertNotIn("--case", valid_step)  # Historical valid default is retained.
        zero_step = workflow[zero:retain]
        self.assertIn("id: did_zero_timestamp_proof", zero_step)
        self.assertNotIn("continue-on-error", zero_step)
        self.assertNotIn("if:", zero_step)
        command = shlex.split(zero_step.split("run: |\n", 1)[1].strip())
        self.assertEqual(command[:7], ["env", "-u", "LD_LIBRARY_PATH", "nix", "develop", ".#compiler", "--command"])
        self.assertIn("tools/compact-rust-backend/check_did_functional_lifecycle_proof.py", command)
        self.assertEqual(command[command.index("--compiler") + 1], "$COMPACTC")
        self.assertEqual(command[command.index("--case") + 1], "did/timestamp-zero")
        self.assertEqual(command[command.index("--output") + 1], "$RUNNER_TEMP/compact-did-zero-timestamp-proof")

    def test_full_did_reducer_linux_gate_is_explicit_and_fail_closed(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        dispatch = workflow.split("  workflow_dispatch:\n", 1)[1].split("  pull_request:\n", 1)[0]
        self.assertIn("run_did_primitive_reducers:", dispatch)
        self.assertIn("default: false", dispatch.split("run_did_primitive_reducers:", 1)[1])
        job = workflow.split("  did-primitive-reducers:\n", 1)[1].split("  product-proofs:\n", 1)[0]
        self.assertIn("needs: [compiler-linux, build]", job)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.run_did_primitive_reducers", job)
        self.assertIn("ref: ${{ github.sha }}", job)
        self.assertIn("--source-sha \"$SOURCE_SHA\" --system x86_64-linux", job)
        self.assertIn("from check_release_packages import compatibility_record", job)
        self.assertIn("resolve_ledger_test_static.py", job)
        self.assertIn("nix build --no-link .#runtime.package", job)
        self.assertIn("did_primitive_reducer_gate.py", job)
        self.assertNotIn("--only", job)
        self.assertIn("--target \"$CARGO_TARGET_DIR\"", job)
        self.assertIn("len(receipt['reducers']) == len(receipt['expected_reducers']) == 9", job)
        self.assertIn("== 21", job)
        self.assertIn("compact-did-primitive-reducer-proof/", job)
        complete = workflow.split("  complete:\n", 1)[1]
        required_owners = [owner.strip() for owner in complete.split("    needs: [", 1)[1].split("]", 1)[0].split(",")]
        self.assertIn("did-primitive-reducers", required_owners)
        self.assertIn('test "$DID_REDUCERS_RESULT" = success', complete)
        self.assertIn('test "$DID_REDUCERS_RESULT" = skipped', complete)

    def test_did_zero_proof_retains_failure_without_waiting_for_packages(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        start = workflow.index("      - name: Retain failed DID zero timestamp proof diagnostics\n")
        end = workflow.index("      - name: Qualify selected Unit mutation initializer proofs\n", start)
        failure = workflow[start:end]
        self.assertIn("if: failure() && steps.did_zero_timestamp_proof.outcome == 'failure'", failure)
        self.assertNotIn("runtime-packages", failure)
        self.assertIn("did-zero-timestamp-proof-failure-${{ github.sha }}-attempt-${{ github.run_attempt }}", failure)
        self.assertIn("if-no-files-found: ignore", failure)
        success = workflow[workflow.index("      - name: Retain Rust proof qualification diagnostics\n"):]
        for suffix in ["receipt.json", "logs/", "*.stdout", "*.stderr", "*material*.json", "generated/"]:
            path = "${{ runner.temp }}/compact-did-zero-timestamp-proof/" + suffix
            self.assertIn(path, failure)
            self.assertIn(path, success)
        self.assertIn("if: always()", success)
        self.assertIn("if: always() && steps.runtime-packages.outcome == 'success'", workflow)
        self.assertIn("compact-did-functional-proof/generated/", success)

    def test_did_zero_proof_shell_forwards_case_and_propagates_failure(self):
        workflow = (ROOT / ".github/workflows/build-compiler.yml").read_text()
        step = workflow.split("      - name: Qualify original DID zero timestamp proof\n", 1)[1]
        script = step.split("      - name:", 1)[0].split("run: |\n", 1)[1]
        with tempfile.TemporaryDirectory(prefix="did proof boundary ") as directory:
            root = Path(directory)
            nix = root / "nix"
            nix.write_text('#!/bin/sh\ntest -z "${LD_LIBRARY_PATH+x}" || exit 48\n'
                           'printf "%s\\0" "$@" > "$TRACE"\nexit 47\n')
            nix.chmod(0o755)
            trace = root / "trace"
            compiler = root / "compiler with spaces/bin/compactc"
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                       TRACE=str(trace), COMPACTC=str(compiler), RUNNER_TEMP=str(root),
                       LD_LIBRARY_PATH="must be removed")
            result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script],
                                    cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 47, result.stderr)
            argv = trace.read_text().rstrip("\0").split("\0")
            self.assertEqual(argv[argv.index("--case") + 1], "did/timestamp-zero")
            self.assertEqual(argv[argv.index("--compiler") + 1], str(compiler))
            self.assertEqual(argv[argv.index("--output") + 1], str(root / "compact-did-zero-timestamp-proof"))

    def test_native_script_stops_after_a_failed_proof_command(self):
        # Exercise the actual shell boundary without generating or caching proofs.
        with tempfile.TemporaryDirectory(prefix="native failure ") as temporary:
            root = Path(temporary)
            trace = root / "commands"
            for name in ("df", "du", "cargo", "nix"):
                tool = root / name
                status = 47 if name == "nix" else 0
                tool.write_text('#!/bin/sh\nprintf "%s\\0" "' + name + '" "$@" >> "$TRACE"\n'
                                + 'printf "\\n" >> "$TRACE"\n'
                                + f"exit {status}\n")
                tool.chmod(0o755)
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                       TRACE=str(trace), GITHUB_WORKSPACE=str(root),
                       CARGO_TARGET_DIR=str(root), RUNNER_TEMP=str(root))
            env.pop("COMPACTC", None)
            result = subprocess.run(["bash", ROOT / "tools/compact-rust-backend/check_native_ci.sh"],
                                    cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 47, result.stderr)
            commands = [line.rstrip("\0").split("\0") for line in trace.read_text().splitlines()]
            self.assertEqual(len(commands), 4, commands)
            self.assertEqual(commands[2], ["cargo", "fmt", "--all", "--", "--check"])
            self.assertEqual(commands[3][:5], ["nix", "develop", ".#compiler", "--command", "env"])
            self.assertIn("COMPACTC=compactc", commands[3])
            self.assertIn("COMPACT_RUST_WALLET_HANDOFF=" + str(root / "compact-counter-wallet-handoff.bin"),
                          commands[3])
            self.assertIn("COMPACT_RUST_DEPLOY_HANDOFF=" + str(root / "compact-counter-deploy-handoff.bin"),
                          commands[3])
            self.assertEqual(commands[3][-3:], ["tools/compact-rust-backend/check_compactc_target.py",
                                               "--consumer", "--proof"])

    def test_existing_run_options_and_all_executable_arguments_survive(self):
        for prefix in (["cargo", "run"], ["cargo", "+1.99.0", "run"]):
            for package in ("-p", "--package"):
                original = [*prefix, "--quiet", "--locked", "--offline", package,
                            "compact-rust-proof-smoke", "--", "--coracle-start",
                            "/private/output with spaces", "--profile", "consumer-argument"]
                boundary = original.index("--")
                self.assertEqual(proof_commands.command(original, {}),
                    original[:boundary] + ["--profile", "proof-checks"] + original[boundary:])

    def test_nonproof_work_and_package_like_executable_arguments_are_untouched(self):
        for original in (
            ["cargo", "test", "-p", "compact-rust-proof-smoke"],
            ["cargo", "check", "--manifest-path", "consumer/Cargo.toml"],
            ["cargo", "run", "-p", "compact-rust-backend", "--", "-p", "compact-rust-proof-smoke"],
            ["zkir", "compile", "current.zkir", "current.prover", "current.verifier"],
        ):
            self.assertEqual(proof_commands.command(original,
                {"COMPACT_RUST_PROOF_PROFILE": "invalid"}), original)

    def test_dev_baseline_and_preparation_without_executable_separator(self):
        original = ["cargo", "run", "-p", "compact-rust-proof-smoke"]
        self.assertEqual(proof_commands.command(original, {"COMPACT_RUST_PROOF_PROFILE": "dev"}),
                         original + ["--profile", "dev"])
        preparation = original + ["--", "--prepare-proof-material", "--verify-only"]
        self.assertEqual(proof_commands.command(preparation, {}),
                         original + ["--profile", "proof-checks", *preparation[len(original):]])

    def test_unknown_or_conflicting_profiles_refuse_instead_of_dropping_checks(self):
        original = ["cargo", "run", "-p", "compact-rust-proof-smoke"]
        for profile in ("", "release", "unknown"):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                proof_commands.command(original, {"COMPACT_RUST_PROOF_PROFILE": profile})
        for option in (["--release"], ["-r"], ["--profile", "dev"], ["--profile=proof-checks"]):
            with self.subTest(option=option), self.assertRaises(ValueError):
                proof_commands.command(original + option, {})

    def test_runner_retains_cwd_environment_and_original_subprocess_failure(self):
        original = ("cargo", "run", "-p", "compact-rust-proof-smoke", "--", "--coracle-start", "output")
        environment = {"COMPACT_RUST_PROOF_PROFILE": "dev", "UNRELATED_VARIABLE": "retained"}
        failure = subprocess.CalledProcessError(23, original)
        with patch.object(cli.subprocess, "run", side_effect=failure) as run:
            with self.assertRaises(subprocess.CalledProcessError) as raised:
                cli.run(*original, cwd=Path("fixture"), env=environment)
        self.assertIs(raised.exception, failure)
        run.assert_called_once_with(proof_commands.command(original, environment),
                                    cwd=Path("fixture"), env=environment, check=True)

    def test_runner_uses_process_environment_when_no_override_is_passed(self):
        original = ("cargo", "run", "-p", "compact-rust-proof-smoke", "--", "--effect-plan-jubjub", "output")
        with patch.dict(os.environ, {"COMPACT_RUST_PROOF_PROFILE": "dev"}), \
                patch.object(cli.subprocess, "run") as run:
            cli.run(*original)
        self.assertEqual(run.call_args.args[0][-5:],
                         ["--profile", "dev", "--", "--effect-plan-jubjub", "output"])
        self.assertIsNone(run.call_args.kwargs["env"])

    def test_scenario_timing_reports_failure_without_hiding_it(self):
        command = (sys.executable, str(ROOT / "tools/compact-rust-backend/check_compactc_target.py"),
                   "--coracle-start", "--proof")
        failure = subprocess.CalledProcessError(23, command)
        output = io.StringIO()
        with patch.dict(os.environ, {"COMPACT_CI_TIMINGS": "1"}), \
                patch.object(cli.subprocess, "run", side_effect=failure), \
                redirect_stdout(output):
            with self.assertRaises(subprocess.CalledProcessError) as raised:
                cli.run(*command)
        self.assertIs(raised.exception, failure)
        self.assertIn("CI scenario start: --coracle-start", output.getvalue())
        self.assertIn("CI scenario failed: --coracle-start; elapsed=", output.getvalue())


if __name__ == "__main__":
    unittest.main()
