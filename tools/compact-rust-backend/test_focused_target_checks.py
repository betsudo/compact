# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# 	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Focused scenario dispatch and fake-compiler acceptance boundaries."""

from contextlib import ExitStack, redirect_stdout
import hashlib
import inspect
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import check_compactc_target as cli
from target_checks import application_checks, generated_contract, intent_checks, recording_checks, scalar_checks


OWNERS = (application_checks, intent_checks, recording_checks, scalar_checks)
CHECKS = [(module, name, function) for module in OWNERS
          for name, function in vars(module).items()
          if name.startswith("check_") and callable(function)]


class FocusedTargetChecks(unittest.TestCase):
    def arguments(self, function, base, runner):
        values = {"root": Path("repository"), "proof_requested": False, "run": runner,
                  "capture": runner, "python_executable": "python-under-test",
                  "check_coracle_source": runner}
        return {name: values[name] if name in values else Path("sources") / f"{name}.compact"
                for name in inspect.signature(function).parameters
                if name not in ("compiler", "base")}

    def test_all_22_functions_propagate_first_runner_failure_without_more_work(self):
        self.assertEqual(len(CHECKS), 22)
        for module, name, function in CHECKS:
            for proof in (False, True):
                with self.subTest(module=module.__name__, check=name, proof=proof):
                    events = []
                    failure = subprocess.CalledProcessError(19, ["fake-runner"])

                    def run(*args, **kwargs):
                        events.append((args, kwargs))
                        raise failure

                    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
                        arguments = self.arguments(function, Path(tmp), run)
                        if "proof_requested" in arguments:
                            arguments["proof_requested"] = proof
                        if module is recording_checks and name == "check_field_observation":
                            from types import SimpleNamespace
                            registration = SimpleNamespace(compile_source=arguments["root"] /
                                "examples/rust_backend/field_observation_oracle.ledger9.compact")
                            stack.enter_context(patch.object(recording_checks.source_consumer_gate,
                                "paired_current_registration", return_value=registration))
                        if module is recording_checks and name == "check_effectful_return":
                            from types import SimpleNamespace
                            registration = SimpleNamespace(
                                source=arguments["effectful_return_source"],
                                compile_source=Path(tmp) / "effectful_return_source.ledger9.compact")
                            stack.enter_context(patch.object(recording_checks.source_consumer_gate,
                                "paired_current_registration", return_value=registration))
                        with self.assertRaises(subprocess.CalledProcessError) as error:
                            function("compiler-under-test", Path(tmp), **arguments)
                    self.assertIs(error.exception, failure)
                    self.assertEqual(len(events), 1)

    def test_cli_preserves_first_matching_flag_and_returns_before_default_checks(self):
        ordered = ["stateful_assert", "wide_add", "transient_receive_send",
                   "canonical_output_order", "terminal_lexical_return", "composite_zswap",
                   "field_observation", "stateful_struct", "kernel_shielded_effects",
                   "native_zswap_intents", "effectful_return", "qualified_coin_cell",
                   "counter_less_than", "literal_bytes_field", "coracle_start",
                   "coracle_concede", "coracle_withdraw", "coracle_guess", "coracle_root_let",
                   "adt_set_qualified", "test_center_bboard", "field_to_bytes32"]
        for first, second in zip(ordered, ordered[1:]):
            with self.subTest(first=first, second=second), ExitStack() as stack:
                selected = []
                for module, name, _ in CHECKS:
                    stack.enter_context(patch.object(module, name,
                        side_effect=lambda *a, _name=name, **k: selected.append((_name, a, k))))
                stack.enter_context(patch.object(cli, "run", side_effect=AssertionError("default gate ran")))
                stack.enter_context(patch.dict(os.environ, {"COMPACTC": "compiler-under-test",
                                                           "CARGO_TARGET_DIR": "existing-target"}))
                stack.enter_context(patch.object(sys, "argv", ["check", "--proof", "--consumer",
                                                               "--" + first.replace("_", "-"),
                                                               "--" + second.replace("_", "-")]))
                cli.main()
                self.assertEqual([name for name, _, _ in selected], ["check_" + first])
                self.assertEqual(selected[0][1][0], "compiler-under-test")
                self.assertEqual(os.environ["CARGO_TARGET_DIR"], "existing-target")
                if "proof_requested" in selected[0][2]:
                    self.assertTrue(selected[0][2]["proof_requested"])

    def compiler(self, events, names, *, ir=None, info=None, recorded=True):
        def run(*args):
            events.append(args)
            if args[0] != "compiler-under-test":
                return
            output = Path(args[-1])
            (output / "contract").mkdir(parents=True, exist_ok=True)
            (output / "compiler").mkdir(exist_ok=True)
            report = {"circuits": [{"name": name, "proof_required": True,
                                     "recorded": recorded, "observed_call": True} for name in names]}
            (output / "contract/rust-capabilities.json").write_text(json.dumps(report))
            if ir is not None:
                (output / "contract/compact-rust-ir.json").write_text(json.dumps(ir))
            if info is not None:
                (output / "compiler/contract-info.json").write_text(json.dumps(info))
        return run

    def test_field_observation_optional_proof_flags_and_capability_refusal(self):
        names = ["direct", "snapshot", "via_field_helper", "via_snapshot_helper",
                 "pair", "selected", "optional"]
        for proof in (False, True):
            for recorded in (False, True):
                with self.subTest(proof=proof, recorded=recorded), tempfile.TemporaryDirectory() as tmp:
                    base = Path(tmp)
                    events = []
                    root = base / "repo"
                    output = base / "field-observation"
                    compile_fixture = self.compiler(events, names, recorded=recorded)
                    artifacts = ("contract/compact-rust-ir.json", "contract/lib.rs",
                                 *(f"zkir/{name}.zkir" for name in names))
                    pins = root / "tools/compact-rust-backend/tests/field-observation-current-typed-ledger9-artifacts.json"
                    pins.parent.mkdir(parents=True)
                    pins.write_text(json.dumps({
                        path: hashlib.sha256(path.encode()).hexdigest() for path in artifacts
                    }))
                    def run(*args):
                        compile_fixture(*args)
                        if args[0] == "compiler-under-test":
                            for path in artifacts:
                                artifact = output / path
                                artifact.parent.mkdir(parents=True, exist_ok=True)
                                artifact.write_text(path)
                    def invoke():
                        from types import SimpleNamespace
                        registration = SimpleNamespace(compile_source=root / "examples/rust_backend/field_observation_oracle.ledger9.compact")
                        with patch.object(recording_checks.source_consumer_gate, "paired_current_registration", return_value=registration), \
                             patch.object(recording_checks.source_consumer_gate, "check_input_fingerprints", return_value=[]):
                            recording_checks.check_field_observation("compiler-under-test", base,
                                root=root, proof_requested=proof, run=run)
                    with redirect_stdout(io.StringIO()):
                        if recorded:
                            invoke()
                        else:
                            with self.assertRaises(AssertionError):
                                invoke()
                    self.assertEqual(events[0], ("compiler-under-test", "--target", "rust",
                        "--rust-require-recording", "--skip-zk",
                        str(root / "examples/rust_backend/field_observation_oracle.ledger9.compact"),
                        str(output)))
                    self.assertEqual(len(events), 4 if proof and recorded else 1)
                    if proof and recorded:
                        self.assertEqual(events[1], ("zkir-v3", "compile-many",
                            str(output / "zkir"), str(output / "keys")))
                        self.assertEqual([event[-2] for event in events[2:]],
                            ["--field-observation", "--field-observation-verify"])
                        expected = json.loads(pins.read_text())
                        expected["zkir/direct.zkir"] = "0" * 64
                        pins.write_text(json.dumps(expected))
                        events.clear()
                        with self.assertRaisesRegex(ValueError, "zkir/direct[.]zkir"):
                            invoke()
                        self.assertEqual(len(events), 1)

    def test_intent_check_keeps_native_check_before_explicit_key_generation(self):
        for proof in (False, True):
            with self.subTest(proof=proof), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                output = base / "transient-receive-send"
                events = []
                run = self.compiler(events, ["receive_then_send"],
                                    info={"circuits": [{"name": "receive_then_send", "proof": True}]})
                def check_consumer(generated, consumer, *, workspace, run):
                    self.assertEqual(generated, output)
                    self.assertEqual(workspace, Path("repo"))
                    run("cargo", "+1.99.0", "check", "--locked", "--offline", "--manifest-path",
                        str(consumer / "Cargo.toml"))
                with patch.object(intent_checks.consumer_cargo, "check_generated_crate", side_effect=check_consumer), redirect_stdout(io.StringIO()):
                    intent_checks.check_transient_receive_send("compiler-under-test", base,
                        root=Path("repo"), proof_requested=proof, run=run)
                expected = [("compiler-under-test", "--target", "rust", "--rust-require-recording",
                             "--skip-zk", "repo/examples/rust_backend/transient_receive_send_oracle.compact",
                             str(output)),
                            ("cargo", "+1.99.0", "check", "--locked", "--offline", "--manifest-path",
                             str(base / "transient-receive-send-consumer/Cargo.toml"))]
                if proof:
                    expected += [("zkir-v3", "compile", str(output / "zkir/receive_then_send.zkir"),
                                  str(output / "keys/receive_then_send.prover"),
                                  str(output / "keys/receive_then_send.verifier")),
                                 ("cargo", "run", "--quiet", "-p", "compact-rust-proof-smoke",
                                  "--", "--transient-receive-send", str(output))]
                self.assertEqual(events, expected)

    def test_generated_contract_rejects_external_lock_drift_before_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            root.mkdir()
            (root / "Cargo.lock").write_text('''version = 4
[[package]]
name = "ecdsa"
version = "0.17.0"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "root-checksum"
''')
            output = base / "generated"
            (output / "contract").mkdir(parents=True)
            (output / "contract/Cargo.toml").write_text('[package]\nname="generated"\nversion="0.1.0"\n')
            events = []
            def run(*args):
                events.append(args)
                (output / "contract/Cargo.lock").write_text('''version = 4
[[package]]
name = "ecdsa"
version = "0.17.0"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "changed-checksum"
''')
            with self.assertRaisesRegex(ValueError, "outside the exact root lock"):
                generated_contract.check_generated_contract(output, root=root, run=run)
            self.assertEqual([event[2] for event in events], ["metadata"])

    def test_witness_consumer_seeds_root_lock_before_locked_offline_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            root.mkdir()
            root_lock = root / "Cargo.lock"
            root_lock.write_text('''version = 4
[[package]]
name = "ecdsa"
version = "0.17.0"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "root-checksum"
''')
            manifest = base / "field-consumer/Cargo.toml"
            manifest.parent.mkdir()
            manifest.write_text('[package]\nname="field-consumer"\nversion="0.1.0"\n')
            events = []

            def run(*args):
                events.append(args)
                self.assertEqual(manifest.with_name("Cargo.lock").read_bytes(),
                                 root_lock.read_bytes())

            generated_contract.check_locked_generated_manifest(
                manifest, root=root, run=run, cargo_command="test")
            self.assertEqual([event[2] for event in events], ["metadata", "test"])
            self.assertIn("--locked", events[1])
            self.assertIn("--offline", events[1])

    def test_canonical_intent_isolated_check_precedes_both_proof_steps(self):
        for proof in (False, True):
            with self.subTest(proof=proof), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                output = base / "canonical-output-order"
                events = []
                run = self.compiler(events, ["distribute", "read_coin"],
                    info={"circuits": [{"name": name, "proof": True}
                                        for name in ("distribute", "read_coin")]})
                def check_consumer(generated, consumer, *, workspace, run):
                    events.append(("isolated-consumer", generated, consumer, workspace))
                with patch.object(intent_checks.consumer_cargo, "check_generated_crate", side_effect=check_consumer), redirect_stdout(io.StringIO()):
                    intent_checks.check_canonical_output_order("compiler-under-test", base,
                        root=Path("repo"), proof_requested=proof, run=run)
                expected = [("compiler-under-test", "--target", "rust", "--rust-require-recording",
                    "--skip-zk", "repo/examples/rust_backend/canonical_output_order_oracle.compact", str(output)),
                    ("isolated-consumer", output, base / "canonical-output-order-consumer", Path("repo"))]
                if proof:
                    expected.extend([
                        ("zkir-v3", "compile", str(output / "zkir/distribute.zkir"),
                         str(output / "keys/distribute.prover"), str(output / "keys/distribute.verifier")),
                        ("cargo", "run", "--quiet", "-p", "compact-rust-proof-smoke", "--",
                         "--canonical-output-order", str(output))])
                self.assertEqual(events, expected)

    def test_coracle_source_boundary_precedes_proof_generation(self):
        checks = {
            "start": application_checks.check_coracle_start,
            "concede": application_checks.check_coracle_concede,
            "withdraw": application_checks.check_coracle_withdraw,
            "guess": application_checks.check_coracle_guess,
        }
        for circuit, check in checks.items():
            for proof in (False, True):
                with self.subTest(circuit=circuit, proof=proof), tempfile.TemporaryDirectory() as tmp:
                    base = Path(tmp)
                    output = base / "coracle"
                    events = []
                    def source(compiler, output_base):
                        events.append(("source", compiler, output_base))
                        output.mkdir()
                    with redirect_stdout(io.StringIO()):
                        check("compiler-under-test", base,
                              proof_requested=proof, run=lambda *a: events.append(a),
                              check_coracle_source=source)
                    expected = [("source", "compiler-under-test", base)]
                    if proof:
                        expected.extend([
                            ("zkir-v3", "compile", str(output / f"zkir/{circuit}.zkir"),
                             str(output / f"keys/{circuit}.prover"), str(output / f"keys/{circuit}.verifier")),
                            ("cargo", "run", "--quiet", "-p", "compact-rust-proof-smoke",
                             "--", f"--coracle-{circuit}", str(output)),
                        ])
                    self.assertEqual(events, expected)

    def test_captured_compiler_call_preserves_options_and_failure_diagnostics(self):
        for returncode in (0, 7):
            with self.subTest(returncode=returncode), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                root = base / "repo"
                compatibility = root / "runtime-rs/compatibility.json"
                compatibility.parent.mkdir(parents=True)
                compatibility.write_text(json.dumps({"runtime_abi": 61}))
                captured = []
                def run(*args):
                    output = Path(args[-1]) / "contract"
                    output.mkdir(parents=True)
                    (output / "lib.rs").write_text(
                        "runtime::add_wide_unsigned runtime::narrow_wide_uint "
                        "assert!(runtime::RUST_RUNTIME_ABI == 61);")
                    (output / "rust-capabilities.json").write_text(json.dumps({"circuits": [{
                        "recorded": True, "observed_call": True, "proof_required": False,
                        "recording_status": "not_applicable"}]}))
                def capture(command, **options):
                    captured.append((command, options))
                    if returncode == 0:
                        output = Path(command[-1]) / "contract"
                        output.mkdir(parents=True)
                        (output / "lib.rs").write_text("fixture")
                    return subprocess.CompletedProcess(command, returncode, stderr="compiler diagnostic")
                with redirect_stdout(io.StringIO()):
                    if returncode:
                        with self.assertRaisesRegex(AssertionError, "compiler diagnostic"):
                            scalar_checks.check_wide_add("compiler-under-test", base,
                                root=root, run=run, capture=capture)
                    else:
                        scalar_checks.check_wide_add("compiler-under-test", base,
                            root=root, run=run, capture=capture)
                self.assertEqual(captured, [(
                    ["compiler-under-test", "--target", "rust", "--skip-zk",
                     str(root / "test-center/test-contracts/micro-dao.compact"), str(base / "original-dao")],
                    {"cwd": root, "capture_output": True, "text": True})])

    def test_scalar_counter_ir_must_contain_both_read_and_comparison(self):
        for comparison, matching in ((False, True), (True, False), (True, True)):
            with self.subTest(comparison=comparison, matching=matching), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                root = base / "repo"
                retained = root / "tools/compact-rust-backend/tests/counter-less-than-schema15-ir.json"
                retained.parent.mkdir(parents=True)
                retained.write_text(json.dumps({
                    "schema_version": 15, "kind": "counter_read",
                    "child": {"kind": "counter_less_than"},
                }))
                events = []
                ir = {"schema_version": 20, "kind": "counter_read"}
                if comparison:
                    ir["child"] = {"kind": "counter_less_than"}
                if not matching:
                    ir["changed"] = True
                run = self.compiler(events, ["compare", "nested", "short_circuit", "checked"], ir=ir)
                def invoke():
                    scalar_checks.check_counter_less_than("compiler-under-test", base,
                        root=root, proof_requested=True, run=run)
                with redirect_stdout(io.StringIO()):
                    if not comparison:
                        with self.assertRaises(AssertionError):
                            invoke()
                    elif not matching:
                        with self.assertRaisesRegex(ValueError, "source IR differs"):
                            invoke()
                    else:
                        invoke()
                output = base / "counter-less-than"
                self.assertIn("--skip-zk", events[0])
                if comparison and matching:
                    self.assertEqual(events[1:], [
                        ("zkir-v3", "compile", str(output / "zkir/compare.zkir"),
                         str(output / "keys/compare.prover"), str(output / "keys/compare.verifier")),
                        ("cargo", "run", "--quiet", "-p", "compact-rust-proof-smoke", "--",
                         "--counter-less-than", str(output)),
                        ("cargo", "run", "--quiet", "-p", "compact-rust-proof-smoke", "--",
                         "--counter-less-than-verify", str(output)),
                    ])
                else:
                    self.assertEqual(len(events), 1)
                    self.assertFalse((output / "keys").exists())


if __name__ == "__main__":
    unittest.main()
