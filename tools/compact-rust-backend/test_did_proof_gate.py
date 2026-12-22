#!/usr/bin/env python3

# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import did_proof_gate as gate


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) if not isinstance(value, str) else value)


def summary(scenario):
    spec = gate.SCENARIOS[scenario]
    return {"format": "compact-did-proof-result/v2", "scenario": scenario,
            "selector": spec["selector"], "installed_operations": spec["installed_operations"],
            "v3_operations": [name for name in spec["installed_operations"] if name in spec["operations"]],
            "strictness": "default", "deployment_applied": True,
            "constructor_execution_proved": False, "final_state_file": f"did-{scenario}-final-state.bin",
            "calls": [{"case": case, "operation": operation, "proof_bytes": 123,
                       "transaction_proof_bytes": 234, "transaction_proof_version": 3,
                       "funded_dust_spends": 1, "changed_binding_rejected": True, "applied": True,
                       "replay_refusal": "IntentAlreadyExists", "replay_unchanged": True}
                      for case, operation in zip(spec["cases"], spec["operations"])]}


def put_artifacts(output, scenario, calls):
    for suffix in ("deployment.bin", "ledger-after-deploy.bin"):
        (output / f"did-{scenario}-{suffix}").write_bytes(b"deployment")
    for call in calls:
        stem = f"did-{scenario}-{call['case']}"
        (output / f"{stem}.proof").write_bytes(b"a" * call["proof_bytes"])
        (output / f"{stem}-transaction-bound.proof").write_bytes(b"b" * call["transaction_proof_bytes"])
        for suffix in (".inputs", "-transaction.bin", "-ledger-after.bin", "-ledger-replay.bin"):
            (output / f"{stem}{suffix}").write_bytes(b"data")


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / "target"
        self.patch = patch.object(gate, "ROOT", self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        for name in ("compiler", "scheme", "tools/zkir-v3"):
            path = self.root / name
            put(path, "#!/bin/sh\nexit 0\n")
            path.chmod(0o755)
        for name in ("pp", "static"):
            (self.root / name).mkdir()
        self.env = {"MIDNIGHT_PP": str(self.root / "pp"),
                    "MIDNIGHT_LEDGER_TEST_STATIC_DIR": str(self.root / "static"),
                    "PATH": str(self.root / "tools")}
        put(self.root / gate.SOURCE, "source")
        put(self.root / gate.SOURCE_ROOT / "source-manifest.json", {
            "format": "compact-did-adoption-sources/v1", "files": [{
                "path": "packages/contract/src/did.compact",
                "sha256": gate.common.sha256(self.root / gate.SOURCE)}]})
        put(self.root / gate.FIXTURE, "fixture")
        put(self.root / gate.HISTORICAL_FIXTURE, "historical fixture")
        for constant, value in (
                ("CURRENT_GENERATED_SHA256", gate.common.sha256(self.root / gate.FIXTURE)),
                ("HISTORICAL_GENERATED_SHA256", gate.common.sha256(self.root / gate.HISTORICAL_FIXTURE)),
                ("CURRENT_IR_SHA256", "08c85bd37cdd0ffce8c39ecd7c7f0ff94e6f45af2aa986673b0c9f1a8a2fffea")):
            authority = patch.object(gate, constant, value)
            authority.start()
            self.addCleanup(authority.stop)
        put(self.root / gate.FIXTURE.parent / "Cargo.toml",
            '[package]\nname="compact-rust-did-adoption-fixture"\nversion="0.1.0"\n'
            '[lib]\npath="current_generated.rs"\n'
            '[dependencies]\nmidnight-compact-runtime={path="../../runtime-rs"}\n')
        put(self.root / "tools/compact-rust-proof-smoke/Cargo.toml",
            '[dependencies]\n'
            'compact-rust-did-adoption-fixture={path="../../tests-rust-backend/did-adoption",features=["ledger-transaction"]}\n'
            'midnight-compact-runtime={path="../../runtime-rs"}\n')
        put(self.root / "runtime-rs/Cargo.toml", '[package]\nname="midnight-compact-runtime"\nversion="0.2.0"\n')
        put(self.root / "runtime-rs/src/lib.rs", "runtime")
        put(self.root / "runtime-rs/compatibility.json", {"runtime_abi": 50})
        fixture = self.root / "static/dust/spend.bzkir"
        put(fixture, "test fixture")
        digest = gate.common.sha256(fixture)
        put(fixture.with_name("spend.bzkir.sha256"), digest)
        put(fixture.with_name("spend.prover.sha256"), gate.ledger_static.PROVER_HASH)
        self.fixture_patch = patch.object(gate.ledger_static, "FIXTURE_HASHES", {"spend.bzkir": digest})
        self.fixture_patch.start()
        self.addCleanup(self.fixture_patch.stop)
        self.calls = []
        self.failure = None
        self.mutation = lambda label, output: None

    def normal_events(self):
        events = []
        for name, source, manifest, version, features in (
                ("compact-rust-did-adoption-fixture", self.root / gate.FIXTURE,
                 self.root / gate.FIXTURE.parent / "Cargo.toml", "0.1.0", gate.NORMAL_FIXTURE_FEATURES),
                ("midnight-compact-runtime", self.root / "runtime-rs/src/lib.rs",
                 self.root / "runtime-rs/Cargo.toml", "0.2.0", gate.NORMAL_SDK_FEATURES)):
            source = source.resolve(); manifest = manifest.resolve()
            artifact = self.target / "proof-checks/deps" / ("lib" + name.replace("-", "_") + "-reviewed.rlib")
            put(artifact, name.replace("-", "_"))
            events.append({"reason": "compiler-artifact", "package_id": f"path+{manifest.parent.as_uri()}#{name}@{version}",
                           "manifest_path": str(manifest),
                           "target": {"kind": ["lib"], "crate_types": ["lib"], "name": name.replace("-", "_"), "src_path": str(source)},
                           "profile": {"opt_level": "0", "debuginfo": 0, "debug_assertions": True, "overflow_checks": True, "test": False},
                           "features": list(features), "fresh": False, "filenames": [str(artifact)]})
        return [*events, {"reason": "build-finished", "success": True}]

    def command(self, argv, label, directory, receipt, *, env, stdout_path):
        self.calls.append(label)
        log = directory / "logs" / (label + ".log")
        put(log, "ok")
        receipt["commands"].append({"argv": argv, "label": label, "log": str(log),
                                    "exit_code": 1 if label == self.failure else 0})
        if label == self.failure:
            raise gate.common.GateError("controlled failure: " + label)
        output = directory / "did"
        if label == "zkir-version":
            put(stdout_path, gate.ZKIR_VERSION)
        elif label == "model-did":
            put(log, "\n".join(f'circuit "{op}" (k={k}, rows=1)' for op, k in gate.EXPECTED_K.items()))
        elif label == "compile-did":
            put(output / "contract/lib.rs", "fixture")
            rows = [{"name": name, "proof_required": True, "recorded": name in gate.EXPORTS,
                     "observed_call": name in gate.EXPORTS,
                     "recording_status": "available" if name in gate.EXPORTS else "unavailable"}
                    for name in sorted(gate.EXPORTS)]
            for row in rows:
                if not row["recorded"]:
                    row["recording_unavailable"] = {"code": "unsupported_action", "ir_node": "StateAction::Let", "path": "actions[0]", "detail": "bounded gap"}
                    row["observed_call_unavailable"] = {"code": "recording_unavailable", "ir_node": "StateAction::Let", "path": "actions[0]", "detail": "bounded gap"}
            put(output / "contract/rust-capabilities.json", {"schema_version": 3, "circuits": rows})
            put(output / "compiler/contract-info.json", {"circuits": [
                {"name": name, "proof": True} for name in sorted(gate.EXPORTS)]})
            put(output / "compiler/rust-compatibility.json", {"compatibility": {"runtime_abi": 50}})
            put(output / "contract/compact-rust-ir.json", "ir")
            put(output / "compiler/contract-manifest.json", "manifest")
            for op in gate.EXPORTS:
                put(output / f"zkir/{op}.zkir", op)
        elif label == "build-proof-runner":
            binary = self.target / "proof-checks/compact-rust-proof-smoke"
            put(binary, "#!/bin/sh\nexit 0\n")
            binary.chmod(0o755)
            cargo_units = self.normal_events()
            put(stdout_path, "\n".join(json.dumps(unit) for unit in cargo_units) + "\n")
        elif label == "prepare-proof-material":
            put(self.root / "pp/builtin-key", "public key")
            for k in (11, 12):
                put(self.root / f"pp/bls_midnight_2p{k}", "public SRS")
            put(stdout_path, {"format": "compact-proof-material/v1", "mode": "prepare",
                              "cache_directory": str(self.root / "pp"),
                              "asset_count": 1, "assets": [{"name": "builtin-key"}],
                              "parameter_count": 2, "parameters": [
                                  {"name": f"bls_midnight_2p{k}", "k": k} for k in (11, 12)]})
        elif label.startswith("keygen-"):
            op = label.removeprefix("keygen-")
            for ext in ("prover", "verifier"):
                put(output / f"keys/{op}.{ext}", ext)
            put(output / f"zkir/{op}.bzkir", "binary IR")
            put(self.root / "pp/bls_midnight_2p11", "public SRS")
            put(log, f"Compiling circuit (k={gate.EXPECTED_K[op]}, rows=1)")
        elif label.startswith("prove-"):
            scenario = label.removeprefix("prove-")
            put(output / f"did-{scenario}-result.json", summary(scenario))
            put(output / f"did-{scenario}-final-state.bin", "public state")
            put_artifacts(output, scenario, summary(scenario)["calls"])
        self.mutation(label, output)

    def run_gate(self):
        return gate.run_gate(self.root / "run", self.root / "compiler", self.root / "scheme",
                             self.target, self.env, command=self.command)

    def test_current_source_mismatch_refuses_before_commands(self):
        put(self.root / gate.FIXTURE, "changed current source")
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("current DID whole generated source differs", result["error"])
        self.assertEqual(self.calls, [])

    def test_historical_source_mismatch_refuses_before_commands(self):
        put(self.root / gate.HISTORICAL_FIXTURE, "changed historical source")
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("historical DID generated preimage changed", result["error"])
        self.assertEqual(self.calls, [])

    def test_current_cargo_library_must_not_select_historical_source(self):
        manifest = self.root / gate.FIXTURE.parent / "Cargo.toml"
        original = manifest.read_text()
        self.assertIn('path="current_generated.rs"', original)
        put(manifest, original.replace('path="current_generated.rs"', 'path="lib.rs"', 1))
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("DID Cargo library must select the exact current fixture", result["error"])
        self.assertEqual(self.calls, [])

    def test_proof_dependency_must_select_current_did_package(self):
        manifest = self.root / "tools/compact-rust-proof-smoke/Cargo.toml"
        original = manifest.read_text()
        self.assertIn('path="../../tests-rust-backend/did-adoption"', original)
        put(manifest, original.replace('path="../../tests-rust-backend/did-adoption"',
                                       'path="../../tests-rust-backend/wrong-did"', 1))
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("proof runner must consume the current DID package", result["error"])
        self.assertEqual(self.calls, [])

    def test_proof_dependency_requires_ledger_transaction(self):
        manifest = self.root / "tools/compact-rust-proof-smoke/Cargo.toml"
        original = manifest.read_text()
        self.assertIn('features=["ledger-transaction"]', original)
        put(manifest, original.replace('features=["ledger-transaction"]', 'features=[]', 1))
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("proof runner must consume the current DID package", result["error"])
        self.assertEqual(self.calls, [])

    def test_did_package_must_use_the_proof_source_sdk(self):
        manifest = self.root / gate.FIXTURE.parent / "Cargo.toml"
        original = manifest.read_text()
        self.assertIn('midnight-compact-runtime={path="../../runtime-rs"}', original)
        put(manifest, original.replace('midnight-compact-runtime={path="../../runtime-rs"}',
                                       'midnight-compact-runtime={path="../../different-sdk"}', 1))
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("DID and proof runner must consume the same source SDK", result["error"])
        self.assertEqual(self.calls, [])

    def test_proof_runner_must_use_the_did_source_sdk(self):
        manifest = self.root / "tools/compact-rust-proof-smoke/Cargo.toml"
        original = manifest.read_text()
        self.assertIn('midnight-compact-runtime={path="../../runtime-rs"}', original)
        put(manifest, original.replace('midnight-compact-runtime={path="../../runtime-rs"}',
                                       'midnight-compact-runtime={path="../../different-sdk"}', 1))
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("DID and proof runner must consume the same source SDK", result["error"])
        self.assertEqual(self.calls, [])

    def test_wrong_whole_ir_refuses_before_model_or_build(self):
        def mutate(label, output):
            if label == "compile-did":
                put(output / "contract/compact-rust-ir.json", "different nonempty whole IR")
        self.mutation = mutate
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("current DID whole IR differs", result["error"])
        self.assertNotIn("model-did", self.calls)
        self.assertNotIn("build-proof-runner", self.calls)
        self.assertEqual(self.calls[-1], "format-did")

    def test_compiled_did_and_sdk_units_refuse_invalid_custody(self):
        sources = (self.root / gate.FIXTURE, self.root / "runtime-rs/src/lib.rs")
        names = ("compact_rust_did_adoption_fixture", "midnight_compact_runtime")
        faults = ("missing-unit", "duplicate-unit", "test-profile", "missing-feature",
                  "wrong-kind", "empty-artifacts", "missing-artifact", "wrong-source")
        for selected_index, role in enumerate(("DID", "SDK")):
            for fault in faults:
                with self.subTest(role=role, fault=fault):
                    events = self.normal_events()
                    selected = events[selected_index]
                    expected = "ambiguous or incomplete"
                    if fault == "missing-unit":
                        events.pop(selected_index)
                        expected = "omitted the current DID or source SDK normal unit"
                    elif fault == "duplicate-unit":
                        events.append(dict(selected))
                    elif fault == "test-profile":
                        selected["profile"]["test"] = True
                    elif fault == "missing-feature":
                        selected["features"] = []
                    elif fault == "wrong-kind":
                        selected["target"]["kind"] = ["test"]
                    elif fault == "empty-artifacts":
                        selected["filenames"] = []
                        expected = "normal artifacts missing"
                    elif fault == "missing-artifact":
                        Path(selected["filenames"][0]).unlink()
                        expected = "normal artifacts missing"
                    elif fault == "wrong-source":
                        selected["target"]["src_path"] = str(
                            self.root / gate.HISTORICAL_FIXTURE if selected_index == 0
                            else self.root / "different-sdk/src/lib.rs")
                        expected = "omitted the current DID or source SDK normal unit"
                    cargo_json = self.root / f"cargo-{role}-{fault}.jsonl"
                    put(cargo_json, "\n".join(json.dumps(event) for event in events) + "\n")
                    with self.assertRaisesRegex(gate.common.GateError, expected):
                        gate.compiled_family_binding(cargo_json, gate.current_family_binding(), self.target)
        self.assertEqual(self.calls, [])

    def test_changed_compiled_did_artifact_refuses_at_final_guard(self):
        artifact = self.target / "proof-checks/deps/libcompact_rust_did_adoption_fixture-reviewed.rlib"
        def mutate(label, output):
            if label == "prove-digest":
                put(artifact, "changed compiled DID after build")
        self.mutation = mutate
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("frozen input changed", result["error"])
        self.assertIn(str(artifact), result["error"])
        self.assertEqual(set(result["scenarios"]), set(gate.SCENARIOS))
        self.assertEqual(self.calls[-1], "prove-digest")

    def test_changed_compiled_sdk_artifact_refuses_at_final_guard(self):
        artifact = self.target / "proof-checks/deps/libmidnight_compact_runtime-reviewed.rlib"
        def mutate(label, output):
            if label == "prove-digest":
                put(artifact, "changed compiled SDK after build")
        self.mutation = mutate
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("frozen input changed", result["error"])
        self.assertIn(str(artifact), result["error"])
        self.assertEqual(set(result["scenarios"]), set(gate.SCENARIOS))
        self.assertEqual(self.calls[-1], "prove-digest")

    def test_six_scenarios_and_eleven_keys_are_mandatory(self):
        result = self.run_gate()
        self.assertEqual(result["status"], "passed", result.get("error"))
        self.assertEqual(set(result["scenarios"]), {"points", "aliases", "services", "schnorr-methods", "jwk-methods", "digest"})
        self.assertEqual(len(result["keygen"]), 11)
        self.assertEqual(sum(len(row["calls"]) for row in result["scenarios"].values()), 16)
        self.assertEqual(self.calls[-3:], ["prove-schnorr-methods", "prove-jwk-methods", "prove-digest"])

    def test_non_v3_tool_refuses_before_compiler(self):
        def mutate(label, output):
            if label == "zkir-version":
                put(output.parent / "zkir-version.txt", "midnight-zkir 2")
        self.mutation = mutate
        result = self.run_gate()
        self.assertIn("expected published ZKIR v3", result["error"])
        self.assertEqual(self.calls, ["zkir-version"])

    def test_replay_artifact_must_match_applied_bytes(self):
        def mutate(label, output):
            if label == "prove-points":
                put(output / "did-points-rotate-ledger-replay.bin", "changed replay")
        self.mutation = mutate
        self.assertIn("replay bytes differ", self.run_gate()["error"])

    def test_missing_generated_ir_cannot_pass_with_a_matching_library(self):
        def mutate(label, output):
            if label == "compile-did":
                (output / "contract/compact-rust-ir.json").unlink()
        self.mutation = mutate
        result = self.run_gate()
        self.assertIn("missing or invalid DID compiler artifact", result["error"])
        self.assertNotIn("build-proof-runner", self.calls)

    def test_missing_prerequisite_refuses_before_commands_and_retains_failure(self):
        self.env.pop("MIDNIGHT_PP")
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertIn("MIDNIGHT_PP", result["error"])
        self.assertEqual(self.calls, [])
        self.assertEqual(gate.read_json(self.root / "run/receipt.json"), result)

    def test_alias_failure_is_not_masked_by_successful_point_run(self):
        self.failure = "prove-aliases"
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(set(result["scenarios"]), {"points"})
        self.assertEqual(result["commands"][-1]["exit_code"], 1)

    def test_service_failure_is_not_masked_by_prior_successful_lifecycles(self):
        self.failure = "prove-services"
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(set(result["scenarios"]), {"points", "aliases"})
        self.assertEqual(result["commands"][-1]["exit_code"], 1)

    def test_schnorr_method_failure_is_not_masked_by_prior_lifecycles(self):
        self.failure = "prove-schnorr-methods"
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(set(result["scenarios"]), {"points", "aliases", "services"})
        self.assertEqual(result["commands"][-1]["exit_code"], 1)

    def test_existing_output_directory_is_never_reused(self):
        put(self.root / "run/sentinel", "keep")
        with self.assertRaises(FileExistsError):
            self.run_gate()
        self.assertEqual((self.root / "run/sentinel").read_text(), "keep")
        self.assertEqual(self.calls, [])

    def test_generated_fixture_mismatch_refuses_before_build(self):
        self.mutation = lambda label, output: put(output / "contract/lib.rs", "changed") if label == "compile-did" else None
        result = self.run_gate()
        self.assertIn("fresh DID fixture differs", result["error"])
        self.assertNotIn("build-proof-runner", self.calls)

    def test_changed_frozen_source_is_rejected(self):
        self.mutation = lambda label, output: put(self.root / gate.SOURCE, "changed") if label == "prove-aliases" else None
        self.assertIn("frozen input changed", self.run_gate()["error"])

    def test_missing_key_material_refuses_before_proof(self):
        self.mutation = lambda label, output: (output / "keys/deactivate.prover").unlink() if label == "keygen-setAlsoKnownAs" else None
        self.assertIn("missing generated proof material", self.run_gate()["error"])
        self.assertNotIn("prove-points", self.calls)

    def test_missing_success_summary_is_a_failed_gate(self):
        self.mutation = lambda label, output: (output / "did-services-result.json").unlink() if label == "prove-services" else None
        self.assertEqual(self.run_gate()["status"], "failed")

    def test_nonzero_keygen_retains_failure_before_any_proof(self):
        self.failure = "keygen-deactivate"
        result = self.run_gate()
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("prove-points", self.calls)
        self.assertEqual(result["commands"][-1]["exit_code"], 1)

    def test_changed_key_after_successful_calls_is_rejected(self):
        self.mutation = lambda label, output: put(output / "keys/deactivate.verifier", "changed") if label == "prove-aliases" else None
        self.assertIn("frozen input changed", self.run_gate()["error"])

    def test_preexisting_scenario_success_cannot_short_circuit_execution(self):
        self.mutation = lambda label, output: put(output / "did-points-result.json", summary("points")) if label == "keygen-setAlsoKnownAs" else None
        self.assertIn("stale DID scenario result", self.run_gate()["error"])
        self.assertNotIn("prove-points", self.calls)

    def test_capability_inventory_cannot_hide_an_unsupported_export(self):
        def mutate(label, output):
            if label == "compile-did":
                path = output / "contract/rust-capabilities.json"
                report = gate.read_json(path)
                report["circuits"] = [r for r in report["circuits"] if r["name"] != "setService"]
                put(path, report)
        self.mutation = mutate
        self.assertIn("twelve-export", self.run_gate()["error"])
        self.assertNotIn("build-proof-runner", self.calls)

    def test_relation_recording_does_not_expand_this_gates_proof_scope(self):
        result = self.run_gate()
        self.assertEqual(result["status"], "passed", result.get("error"))
        self.assertEqual(len(gate.EXPORTS), 12)
        self.assertEqual(len(gate.KEYS), 11)
        self.assertIn("setVerificationMethodRelation", gate.EXPORTS)
        self.assertNotIn("keygen-setVerificationMethodRelation", self.calls)
        self.assertTrue(all("setVerificationMethodRelation" not in scenario["operations"]
                            for scenario in gate.SCENARIOS.values()))

    def test_lost_relation_recording_refuses_before_build(self):
        def mutate(label, output):
            if label == "compile-did":
                path = output / "contract/rust-capabilities.json"
                report = gate.read_json(path)
                row = next(r for r in report["circuits"]
                           if r["name"] == "setVerificationMethodRelation")
                row.update(recorded=False, observed_call=False, recording_status="unavailable")
                row["recording_unavailable"] = {"code": "unsupported_action",
                    "ir_node": "StateAction::CircuitCall", "path": "actions[0]", "detail": "regression"}
                row["observed_call_unavailable"] = {"code": "recording_unavailable",
                    "ir_node": "StateAction::CircuitCall", "path": "actions[0]", "detail": "regression"}
                put(path, report)
        self.mutation = mutate
        self.assertIn("reviewed twelve-export scope", self.run_gate()["error"])
        self.assertNotIn("build-proof-runner", self.calls)

    def test_new_source_file_during_run_refuses_changed_inventory(self):
        self.mutation = lambda label, output: put(self.root / "runtime-rs/src/new.rs", "new input") if label == "prove-aliases" else None
        self.assertIn("source inventory additions", self.run_gate()["error"])

    def test_commit_change_during_run_refuses_acceptance(self):
        with patch.object(gate.common, "git_head", side_effect=["before", "after"]):
            self.assertIn("git HEAD changed", self.run_gate()["error"])

    def test_upstream_dust_fixture_mismatch_refuses_before_commands(self):
        put(self.root / "static/dust/spend.bzkir", "changed fixture")
        self.assertIn("upstream Dust fixture mismatch", self.run_gate()["error"])
        self.assertEqual(self.calls, [])

    def test_summary_cannot_redirect_final_state_outside_run(self):
        value = summary("points")
        value["final_state_file"] = "../other.bin"
        with self.assertRaises(gate.common.GateError):
            gate.validate_summary(value, "points")

    def test_summary_cannot_omit_or_reorder_checked_calls(self):
        for field in ("calls", "installed_operations"):
            with self.subTest(field=field):
                value = summary("points")
                value[field] = value[field][:-1]
                with self.assertRaises(gate.common.GateError):
                    gate.validate_summary(value, "points")
        value = summary("aliases")
        value["calls"][0]["proof_bytes"] = 0
        with self.assertRaises(gate.common.GateError):
            gate.validate_summary(value, "aliases")
        value = summary("services")
        value["calls"][1]["operation"] = "removeService"
        with self.assertRaises(gate.common.GateError):
            gate.validate_summary(value, "services")


    def test_shared_normal_identity_module_is_bound_in_receipt(self):
        result = self.run_gate()
        self.assertEqual(result["status"], "passed")
        path = Path(gate.normal_units.__file__).resolve()
        self.assertEqual(result["normal_unit_identity_module"],
                         {"path": str(path), "sha256": gate.common.sha256(path)})
        self.assertIn(str(path), {str(Path(name).resolve()) for name in result["source_hashes"]})

    def test_shared_policy_terminal_profile_and_artifact_ownership_refuse(self):
        binding = gate.current_family_binding()
        baseline = self.normal_events()
        cases = [baseline[:-1], baseline + [baseline[-1]]]
        for value in (False, 1, "true", None):
            events = copy.deepcopy(baseline)
            events[-1]["success"] = value
            cases.append(events)
        for value in ("3", 0, None):
            events = copy.deepcopy(baseline)
            events[0]["profile"]["opt_level"] = value
            cases.append(events)
        events = copy.deepcopy(baseline)
        events[1]["filenames"] = list(events[0]["filenames"])
        cases.append(events)
        cargo = self.root / "shared-normal-refusals.jsonl"
        for index, events in enumerate(cases):
            put(cargo, "\n".join(json.dumps(event) for event in events) + "\n")
            with self.subTest(case=index), self.assertRaises(gate.common.GateError):
                gate.compiled_family_binding(cargo, binding, self.target)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
