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

"""Adversarial identity, isolated-consumer and false-success gate controls."""
import copy
import hashlib
import json
import os
import sys
import time
from pathlib import Path
import re
import subprocess
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import check_passport_current_profile as gate


class PassportControlTests(unittest.TestCase):
    def test_capture_retains_current_profile_and_all_original_behavior(self):
        expected = {"profile": "historical", "rows": [{"value": 42}], "vectors": {"root": "ab"}}
        actual = dict(copy.deepcopy(expected), profile="current")
        before = copy.deepcopy(actual)
        gate.compare_capture(actual, expected, "current")
        self.assertEqual(actual, before)
        for change in [dict(actual, profile="historical"), dict(actual, rows=[]),
                       dict(actual, vectors={"root": "cd"}), dict(actual, extra=True),
                       {"profile": "current", "rows": actual["rows"]}]:
            with self.subTest(capture=change), self.assertRaises(ValueError):
                gate.compare_capture(change, expected, "current")

    def test_runtime_018_reviewed_cohort_retains_all_202_historical_cases(self):
        current = gate.ORACLE / "ledger9-runtime0.18.0"
        historical = gate.ORACLE / "ledger9"
        total = 0
        for family in gate.FAMILIES:
            name = f"branch-{family}-capture.json"
            old = json.loads((historical / name).read_text())
            new = json.loads((current / name).read_text())
            upstream = json.loads((gate.ORACLE / f"upstream-{family}-capture.json").read_text())
            self.assertEqual(old.pop("profile"), "branch-ledger9-runtime0.17.0-onchain4.0.1")
            self.assertEqual(new.pop("profile"), "branch-ledger9-runtime0.18.0-onchain4.0.1")
            upstream.pop("profile")
            self.assertEqual(new, old, family)
            self.assertEqual(new, upstream, family)
            total += len(new.get("rows", []))
        self.assertEqual(total, 202)

    def test_current_reviewed_binding_rejects_capture_and_artifact_tampering(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / "reviewed"
            shutil.copytree(gate.ORACLE / "ledger9-runtime0.18.0", directory)
            generated = root / "generated"
            generated.mkdir()
            files = {name: root / name for name in
                     ("package.json", "source-manifest.json", "formatted.rs", "ledger8.json")}
            files.update({name: generated / name for name in ("index.js", "compact-rust-ir.json")})
            for name, path in files.items():
                path.write_text(name)
            binding_path = directory / "binding.json"
            binding = json.loads(binding_path.read_text())
            for key, name in (("runtime_package_sha256", "package.json"),
                              ("source_manifest_sha256", "source-manifest.json"),
                              ("generated_rust_sha256", "formatted.rs"),
                              ("generated_javascript_sha256", "index.js"),
                              ("generated_rust_ir_sha256", "compact-rust-ir.json"),
                              ("ledger8_generated_rust_record_sha256", "ledger8.json")):
                binding[key] = gate.digest(files[name])
            binding_path.write_text(json.dumps(binding))
            def validate():
                return gate.reviewed_capture_binding(directory, files["package.json"],
                    files["source-manifest.json"], generated, files["formatted.rs"],
                    files["ledger8.json"], "0.18.0")
            self.assertEqual(validate(), gate.digest(binding_path))
            for field in binding.keys() - {"captures"}:
                with self.subTest(binding_field=field):
                    changed = dict(binding, **{field: "unverified"})
                    binding_path.write_text(json.dumps(changed))
                    with self.assertRaisesRegex(ValueError, "source/artifact binding differs"):
                        validate()
            binding_path.write_text(json.dumps(dict(binding, compiler_sha256="unverified")))
            with self.assertRaisesRegex(ValueError, "source/artifact binding differs"):
                validate()
            binding_path.write_text(json.dumps(binding))
            capture = directory / "branch-ts-capture.json"
            capture.write_bytes(capture.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "capture binding differs"):
                validate()
            shutil.copyfile(gate.ORACLE / "ledger9-runtime0.18.0/branch-ts-capture.json", capture)
            files["index.js"].write_text("tampered")
            with self.assertRaisesRegex(ValueError, "source/artifact binding differs"):
                validate()

    def test_original_import_closure_rejects_missing_extra_or_changed_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "source"
            shutil.copytree(gate.SOURCE, source)
            with patch.object(gate, "SOURCE", source):
                pins = gate.original_source_files()
                original = source / pins[0]["path"]
                saved = original.read_bytes()
                original.write_bytes(saved + b"\n")
                with self.assertRaisesRegex(ValueError, "source differs"):
                    gate.original_source_files()
                original.unlink()
                with self.assertRaisesRegex(ValueError, "membership differs"):
                    gate.original_source_files()
                original.write_bytes(saved)
                (source / "unexpected.compact").write_text("export pure circuit unrelated(): Boolean { return true; }")
                with self.assertRaisesRegex(ValueError, "membership differs"):
                    gate.original_source_files()

    def test_lock_and_local_dependency_controls_reject_escape_and_identity_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "Cargo.toml"
            lock = root / "Cargo.lock"
            lock.write_text('version=4\n[[package]]\nname="remote"\nversion="1.0.0"\nsource="registry+qualified"\nchecksum="abc"\n')
            remote = {"name": "remote", "version": "1.0.0", "source": "registry+qualified"}
            local = {"name": "local", "version": "0.1.0", "source": None, "manifest_path": str(manifest)}
            metadata = {"packages": [local, remote]}
            qualified = {("remote", "1.0.0", "registry+qualified"): "abc"}
            gate.validate_dependencies(metadata, lock, {manifest.resolve()}, qualified)
            with self.assertRaisesRegex(ValueError, "required native onchain packages"):
                gate.validate_dependencies(metadata, lock, {manifest.resolve()}, qualified,
                                           [("midnight-onchain-runtime", "4.0.1", "registry+qualified")])
            for changed in [dict(local, manifest_path=str(root.parent / "Cargo.toml")),
                            dict(remote, version="2.0.0"), dict(remote, source="git+unapproved#other")]:
                with self.subTest(package=changed), self.assertRaises(ValueError):
                    gate.validate_dependencies({"packages": [changed]}, lock, {manifest.resolve()}, qualified)
            lock.write_text(lock.read_text().replace('checksum="abc"', 'checksum="other"'))
            with self.assertRaisesRegex(ValueError, "checksum differs"):
                gate.validate_dependencies(metadata, lock, {manifest.resolve()}, qualified)

    def test_passport_admission_stays_on_the_published_runtime_and_refuses_the_active_trial(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runtime = root / "runtime-rs"
            runtime.mkdir()
            manifest = runtime / "Cargo.toml"
            declared = (gate.ROOT / "runtime-rs/Cargo.toml").read_text()
            manifest.write_text(declared)
            shutil.copyfile(gate.ROOT / "runtime-rs/compatibility.json", runtime / "compatibility.json")
            lock = root / "Cargo.lock"
            lock.write_text((gate.ROOT / "Cargo.lock").read_text())
            with patch.object(gate, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "published Ledger 9 runtime cohort"):
                    gate.ledger9_identity()
            # Passport remains qualified only on its retained published cohort.
            # Reconstruct that cohort locally so the positive and refusal controls
            # stay live without silently migrating Passport with the DID runtime.
            compatibility = json.loads((runtime / "compatibility.json").read_text())
            compatibility["ledger_version"] = "ledger-9.1.0.1"
            compatibility["ledger_dependencies"]["midnight-ledger-v9"] = "=1.0.1"
            compatibility["ledger_git_sources"] = {}
            (runtime / "compatibility.json").write_text(json.dumps(compatibility))
            retained = declared.replace(
                'midnight-ledger-v9 = { version = "=1.0.2", git = "https://github.com/betsudo/midnight-ledger", rev = "1791bde2615462be3674a6f0e66d2346355a777e", optional = true }',
                'midnight-ledger-v9 = { version = "=1.0.1", optional = true }').replace(
                'midnight-ledger-v9 = { version = "=1.0.2", git = "https://github.com/betsudo/midnight-ledger", rev = "1791bde2615462be3674a6f0e66d2346355a777e" }',
                'midnight-ledger-v9 = "=1.0.1"')
            for name in gate.RUST_ONCHAIN_PACKAGES:
                retained = re.sub(
                    rf'^{name} = \{{ version = "=4\.0\.1", git = "[^"]+", rev = "[0-9a-f]{{40}}" \}}$',
                    f'{name} = {{ version = "=4.0.1" }}', retained, flags=re.M)
            manifest.write_text(retained)
            locked = 'version = 4\n'
            for name, version in (("midnight-ledger-v9", "1.0.1"),
                                  *((name, "4.0.1") for name in gate.RUST_ONCHAIN_PACKAGES)):
                locked += (f'\n[[package]]\nname = "{name}"\nversion = "{version}"\n'
                           'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
                           f'checksum = "{hashlib.sha256(name.encode()).hexdigest()}"\n')
            lock.write_text(locked)
            with patch.object(gate, "ROOT", root):
                identities = gate.ledger9_identity()
                self.assertEqual(identities["midnight-ledger-v9"]["version"], "1.0.1")
                onchain = identities["midnight-onchain-runtime"]
                self.assertEqual(onchain["version"], "4.0.1")
                for changed in (locked.replace('name = "midnight-ledger-v9"', 'name = "midnight-ledger"'),
                                locked.replace("registry+", "git+"),
                                locked.replace(onchain["checksum"], "bad")):
                    lock.write_text(changed)
                    with self.assertRaisesRegex(ValueError, "registry lock identity"):
                        gate.ledger9_identity()
                lock.write_text(locked)
                manifest.write_text(retained.replace("midnight-ledger-v9 =", "midnight-ledger ="))
                with self.assertRaisesRegex(ValueError, "published Ledger 9 runtime"):
                    gate.ledger9_identity()
                manifest.write_text(retained.replace("=4.0.1", "=4.0.0"))
                with self.assertRaisesRegex(ValueError, "native onchain pins"):
                    gate.ledger9_identity()

    def test_refusal_requires_one_exact_type_error_and_real_failure(self):
        def result(code="E0308", exit_code=101):
            row = {"reason": "compiler-message", "message": {"level": "error", "code": {"code": code}}}
            return SimpleNamespace(returncode=exit_code, stdout=json.dumps(row) + "\n")
        self.assertEqual(gate.typed_refusal(result()), ["E0308"])
        for process in [result(exit_code=0), result(code="E0432"),
                        SimpleNamespace(returncode=101, stdout=""),
                        SimpleNamespace(returncode=101, stdout=result().stdout * 2)]:
            with self.subTest(process=process), self.assertRaises(ValueError):
                gate.typed_refusal(process)

    def test_dirty_checkout_cannot_start_a_compiler_or_consumer(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "output"
            with patch.object(gate.subprocess, "check_output", side_effect=["head\n", " M runtime-rs/src/lib.rs\n"]), patch.object(gate, "bounded_command") as execute:
                with self.assertRaisesRegex(RuntimeError, "clean source checkout required"):
                    gate.main(["--compiler", str(root / "missing"), "--ts-runtime", str(root), "--output", str(output)])
                execute.assert_not_called()
            receipt = json.loads((output / "receipt.json").read_text())
            self.assertEqual(receipt["status"], "failed")
            self.assertTrue(receipt["source_dirty"])

    def test_existing_destination_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sentinel = root / "retained"
            sentinel.write_text("preserve this evidence")
            with self.assertRaisesRegex(ValueError, "destination must be absent"):
                gate.main(["--compiler", "missing", "--ts-runtime", "missing", "--output", str(root)])
            self.assertEqual(sentinel.read_text(), "preserve this evidence")

    def test_compiler_version_prefix_or_prose_is_not_selected_identity(self):
        version = re.search(r"make-version 'compiler (\d+) (\d+) (\d+)",
                            (gate.ROOT / "compiler/compiler-version.ss").read_text())
        selected = ".".join(version.groups())
        for reported in [selected + "0\n", "unselected " + selected + "\n"]:
            with self.subTest(reported=reported), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                compiler = root / "compiler"
                compiler.write_bytes(b"must not execute")
                (root / "package.json").write_bytes((gate.ROOT / "runtime/package.json").read_bytes())
                output = root / "result"
                process = SimpleNamespace(returncode=0, stdout=reported, stderr="")
                with patch.dict(gate.os.environ, {"COMPACTC_SCHEME": ""}), patch.object(
                        gate.subprocess, "check_output", side_effect=["head\n", ""]), patch.object(
                        gate, "bounded_command", return_value=process) as execute, patch.object(
                        gate.shutil, "which", return_value=str(compiler)):
                    with self.assertRaisesRegex(ValueError, "compiler version differs"):
                        gate.main(["--compiler", str(compiler), "--ts-runtime", str(root), "--output", str(output)])
                    execute.assert_called_once()
                    self.assertEqual(execute.call_args.args[0], [str(compiler.resolve()), "--version"])
                self.assertEqual(json.loads((output / "receipt.json").read_text())["status"], "failed")


    def test_cargo_target_defaults_outside_sdk_and_preserves_shared_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary).resolve() / "qualification"
            self.assertEqual(gate.cargo_target({}, output), output / "cargo-target")
            shared = output.parent / "shared-target"
            self.assertEqual(gate.cargo_target({"CARGO_TARGET_DIR": str(shared)}, output), shared)
            self.assertEqual(gate.cargo_target({"CARGO_TARGET_DIR": "target"}, output),
                             (gate.ROOT / "target").resolve())
            for path in [output, output / "passport-source", output / "consumer", output / "generated", output / "generated/contract/target", gate.ORACLE / "target"]:
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "outside qualification|source/oracle"):
                    gate.cargo_target({"CARGO_TARGET_DIR": str(path)}, output)

    def test_formatting_uses_copy_and_rejects_original_source_mutation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original = root / "lib.rs"
            copy = root / "formatted.rs"
            raw = "fn original(){true}\n"
            original.write_text(raw)
            def formatter(label, command):
                self.assertEqual(Path(command[-1]), copy)
                self.assertEqual(command[-3:-1], ["--config-path", gate.FORMAT_CONFIG])
                copy.write_text("fn original() { true }\n")
            self.assertEqual(gate.formatted_copy(original, copy, formatter), gate.digest(copy))
            self.assertEqual(original.read_text(), raw)
            def corrupting_formatter(label, command):
                formatter(label, command)
                original.write_text("changed original SDK\n")
            with self.assertRaisesRegex(ValueError, "changed the original"):
                gate.formatted_copy(original, copy, corrupting_formatter)

    @unittest.skipUnless(shutil.which("rustfmt"), "rustfmt required for the formatting control")
    def test_formatting_ignores_output_directory_configuration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, destination = root / "raw.rs", root / "formatted.rs"
            source.write_text("fn sample(){\nlet x=1;\n}\n")
            (root / "rustfmt.toml").write_text("hard_tabs = true\n")
            gate.formatted_copy(source, destination,
                                lambda _, cmd: subprocess.run(cmd, check=True, capture_output=True))
            self.assertEqual(destination.read_text(), "fn sample() {\n    let x = 1;\n}\n")

    def test_original_oracle_pin_authority_cannot_silently_lose_an_entry(self):
        with tempfile.TemporaryDirectory() as temporary:
            oracle = Path(temporary) / "oracle"
            shutil.copytree(gate.ORACLE, oracle)
            with patch.object(gate, "ORACLE", oracle):
                provenance = gate.original_oracle_provenance()
                self.assertEqual(len(provenance["oracle_files"]), 39)
                self.assertEqual(len(provenance["codec_sources"]), 2)
                provenance["oracle_files"].pop(next(iter(provenance["oracle_files"])))
                (oracle / "provenance.json").write_text(json.dumps(provenance))
                with self.assertRaisesRegex(ValueError, "provenance identity differs"):
                    gate.original_oracle_provenance()

    def test_short_or_missing_execution_accounting_cannot_pass(self):
        valid = "test result: ok. 18 passed; 0 failed; 0 ignored; 0 measured"
        self.assertEqual(gate.rust_test_count(valid, 18), 18)
        for text in ["", valid.replace("18 passed", "17 passed"),
                     valid.replace("0 ignored", "1 ignored"), valid.replace("0 failed", "1 failed")]:
            with self.subTest(stdout=text), self.assertRaises(ValueError):
                gate.rust_test_count(text, 18)
        rows = [{"family": family, "cases": 202 if i == 0 else 0}
                for i, family in enumerate(gate.FAMILIES)]
        self.assertEqual(gate.capture_case_count(rows), 202)
        for changed in [rows[:-1], [dict(row, cases=201) if i == 0 else row for i, row in enumerate(rows)],
                        [dict(row, family="unknown") if i == 0 else row for i, row in enumerate(rows)]]:
            with self.subTest(rows=changed), self.assertRaises(ValueError):
                gate.capture_case_count(changed)

    def test_timeout_retains_partial_diagnostics_and_cannot_be_a_refusal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            compiler = root / "compiler"
            compiler.write_bytes(b"must not execute")
            (root / "package.json").write_bytes((gate.ROOT / "runtime/package.json").read_bytes())
            output = root / "result"
            timeout = subprocess.TimeoutExpired([str(compiler), "--version"], gate.COMMAND_TIMEOUT_SECONDS,
                                                output=b"partial output\n", stderr=b"partial diagnostic\n")
            with patch.dict(gate.os.environ, {"COMPACTC_SCHEME": ""}), patch.object(
                    gate.subprocess, "check_output", side_effect=["head\n", ""]), patch.object(
                    gate, "bounded_command", side_effect=timeout), patch.object(
                    gate.shutil, "which", return_value=str(compiler)), patch.object(gate, "typed_refusal") as refusal:
                with self.assertRaisesRegex(RuntimeError, "timed out: compiler-version"):
                    gate.main(["--compiler", str(compiler), "--ts-runtime", str(root), "--output", str(output)])
                refusal.assert_not_called()
            receipt = json.loads((output / "receipt.json").read_text())
            self.assertEqual(receipt["status"], "failed")
            self.assertIsNone(receipt["commands"][0]["exit"])
            self.assertTrue(receipt["commands"][0]["timed_out"])
            self.assertEqual((output / "compiler-version.stdout").read_text(), "partial output\n")
            self.assertEqual((output / "compiler-version.stderr").read_text(), "partial diagnostic\n")

    def test_scheme_override_cannot_impersonate_original_package(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch.dict(gate.os.environ, {"COMPACTC_SCHEME": "unselected-compiler"}), patch.object(
                    gate.subprocess, "check_output", side_effect=["head\n", ""]), patch.object(
                    gate, "bounded_command") as execute:
                with self.assertRaisesRegex(ValueError, "no COMPACTC_SCHEME override"):
                    gate.main(["--compiler", "missing", "--ts-runtime", "missing", "--output", str(root / "output")])
                execute.assert_not_called()



    @unittest.skipUnless(os.name == "posix", "POSIX process-group timeout contract")
    def test_timeout_stops_real_owned_compiler_descendants(self):
        child = "import time;print('descendant ready',flush=True);time.sleep(10)"
        parent = "import subprocess,sys,time;subprocess.Popen([sys.executable,'-u','-c'," + repr(child) + "]);print('parent ready',flush=True);time.sleep(10)"
        started = time.monotonic()
        with patch.object(gate, "COMMAND_TIMEOUT_SECONDS", 0.3), patch.object(
                gate.os, "killpg", wraps=gate.os.killpg) as kill_group:
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                gate.bounded_command([sys.executable, "-u", "-c", parent], dict(os.environ))
        kill_group.assert_called_once()
        self.assertIn("parent ready", caught.exception.stdout)
        self.assertIn("descendant ready", caught.exception.stdout)
        self.assertLess(time.monotonic() - started, 3, "descendant pipe remained live after timeout")

    def test_refusal_rejects_an_unrelated_primary_type_error(self):
        intended = {"file_name": "/owned/wrong_bytes.rs", "is_primary": True,
                    "line_start": 21, "line_end": 21}
        def result(span):
            message = {"level": "error", "code": {"code": "E0308"}, "spans": [span]}
            return SimpleNamespace(returncode=101, stdout=json.dumps({"reason": "compiler-message", "message": message}))
        self.assertEqual(gate.typed_refusal(result(intended), Path("/owned/wrong_bytes.rs"), 21), ["E0308"])
        for span in [dict(intended, line_start=22, line_end=22), dict(intended, file_name="unrelated.rs"),
                     dict(intended, is_primary=False)]:
            with self.subTest(span=span), self.assertRaises(ValueError):
                gate.typed_refusal(result(span), Path("/owned/wrong_bytes.rs"), 21)


    def test_cargo_overrides_cannot_suppress_clippy_or_replace_rustc(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / "cargo-home"
            home.mkdir()
            environment = {"CARGO_HOME": str(home)}
            with patch.object(gate, "ROOT", root):
                clean = gate.cargo_configuration(environment)
                for name in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC", "RUSTC_WRAPPER",
                             "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_WARNINGS", "CARGO_TARGET_HOST_RUSTFLAGS"):
                    with self.subTest(name=name), self.assertRaisesRegex(ValueError, "overrides"):
                        gate.cargo_configuration(dict(environment, **{name: "unselected"}))
                config = home / "config.toml"
                for text in ('[build]\nrustflags=["--cap-lints","allow"]\n',
                             '[build]\nrustc="unselected"\n',
                             '[env]\nRUSTFLAGS={value="--cap-lints=allow",force=true}\n',
                             '[target.host]\nrunner="unselected"\n'):
                    config.write_text(text)
                    with self.subTest(config=text), self.assertRaisesRegex(ValueError, "configuration"):
                        gate.cargo_configuration(environment)
                config.write_text('[build]\njobs=2\n')
                self.assertNotEqual(gate.cargo_configuration(environment), clean)

    def test_matching_runtime_requires_exact_manifest_and_full_membership(self):
        expected = gate.bundled_runtime_files(gate.ROOT)
        with tempfile.TemporaryDirectory() as temporary:
            contract = Path(temporary)
            for relative in expected:
                destination = contract / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(gate.ROOT / relative, destination)
            gate.validate_runtime_bundle(contract, expected)
            manifest = contract / "runtime-rs/Cargo.toml"
            original = manifest.read_bytes()
            manifest.write_bytes(original + b'\n[profile.dev]\nopt-level=1\n')
            with self.assertRaisesRegex(ValueError, "membership or bytes"):
                gate.validate_runtime_bundle(contract, expected)
            manifest.write_bytes(original)
            extra = contract / "runtime-rs/build.rs"
            extra.write_text('fn main() {}\n')
            with self.assertRaisesRegex(ValueError, "membership or bytes"):
                gate.validate_runtime_bundle(contract, expected)
            extra.unlink()
            manifest.unlink()
            with self.assertRaisesRegex(ValueError, "membership or bytes"):
                gate.validate_runtime_bundle(contract, expected)

    @unittest.skipUnless(os.name == "posix", "POSIX detached-pipe timeout control")
    def test_timeout_drain_is_bounded_with_detached_owned_test_helper(self):
        with tempfile.TemporaryDirectory() as temporary:
            pidfile = Path(temporary) / "helper.pid"
            child = "import os,time;from pathlib import Path;Path(" + repr(str(pidfile)) + ").write_text(str(os.getpid()));print('detached ready',flush=True);time.sleep(30)"
            parent = "import subprocess,sys,time;subprocess.Popen([sys.executable,'-u','-c'," + repr(child) + "],start_new_session=True);time.sleep(30)"
            started = time.monotonic()
            try:
                with patch.object(gate, "COMMAND_TIMEOUT_SECONDS", 0.3), patch.object(gate, "TIMEOUT_DRAIN_SECONDS", 0.2):
                    with self.assertRaises(subprocess.TimeoutExpired) as caught:
                        gate.bounded_command([sys.executable, "-u", "-c", parent], dict(os.environ))
                output = caught.exception.stdout
                output = output.decode() if isinstance(output, bytes) else output
                self.assertIn("detached ready", output)
                self.assertLess(time.monotonic() - started, 3)
            finally:
                if pidfile.exists():
                    pid = int(pidfile.read_text())
                    try:
                        self.assertEqual(os.getpgid(pid), pid)
                        os.killpg(pid, gate.signal.SIGKILL)
                    except ProcessLookupError:
                        pass


class CurrentPassportRoleTests(unittest.TestCase):
    """Toy source/metadata/artifacts only; no frontend, Cargo or proof execution."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.fixture = self.root / "fixture"
        self.source = self.root / "source"
        self.oracle = self.fixture / "oracle"
        self.reviewed = self.oracle / "ledger9-runtime0.18.0"
        self.contract = self.root / "generated/contract"
        self.formatted = self.root / "formatted.rs"
        self.runtime_package = self.root / "runtime/package.json"
        self.target = self.root / "target"
        def put(path, value):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value if isinstance(value, str) else json.dumps(value))
        self.put = put
        put(self.fixture / "lib.rs", "historical Rust")
        put(self.fixture / "current_generated.rs", "current Rust")
        put(self.formatted, "current Rust")
        put(self.fixture / "generated-rust.json", {"historical": "unchanged ledger8 record"})
        put(self.source / "source-manifest.json", {"files": []})
        put(self.runtime_package, {"version": "0.18.0"})
        put(self.fixture / "Cargo.toml", '[package]\nname="compact-rust-vc-passport-adoption-fixture"\n[lib]\npath="current_generated.rs"\n[dependencies.midnight-compact-runtime]\npath="../runtime-rs"\n')
        put(self.root / "runtime-rs/Cargo.toml", '[package]\nname="midnight-compact-runtime"\nversion="0.2.0"\n')
        put(self.root / "runtime-rs/compatibility.json", {"runtime_abi": 50})
        put(self.root / "runtime-rs-macros/Cargo.toml", '[package]\nname="midnight-compact-runtime-macros"\nversion="0.2.0"\n')
        put(self.contract / "Cargo.toml", '[package]\nname="compact-contract-digital-passport-credential"\nversion="0.1.0"\n[lib]\npath="lib.rs"\n[dependencies.midnight-compact-runtime]\npath="runtime-rs"\n')
        put(self.contract / "lib.rs", "raw current Rust")
        put(self.contract / "index.js", "shared exact reviewed JavaScript")
        put(self.contract / "compact-rust-ir.json", {"circuits": []})
        put(self.contract.parent / "compiler/rust-compatibility.json", {"compatibility": {"runtime_abi": 50}})
        for directory, name in [("runtime-rs", "midnight-compact-runtime"), ("runtime-rs-macros", "midnight-compact-runtime-macros")]:
            put(self.contract / directory / "Cargo.toml", f'[package]\nname="{name}"\nversion="0.2.0"\n')
            put(self.contract / directory / "src/lib.rs", name + " source")
        captures = {}
        for family in gate.FAMILIES:
            name = f"branch-{family}-capture.json"
            put(self.reviewed / name, {"profile": "historical", "rows": []})
            captures[name] = gate.digest(self.reviewed / name)
        binding = {"format": "compact-passport-ledger9-capture-binding/v2", "compact_runtime": "0.18.0",
            "onchain_runtime": gate.ONCHAIN_VERSION, "runtime_package_sha256": gate.digest(self.runtime_package),
            "source_manifest_sha256": gate.digest(self.source / "source-manifest.json"),
            "generated_rust_sha256": gate.digest(self.fixture / "lib.rs"),
            "generated_javascript_sha256": gate.digest(self.contract / "index.js"),
            "generated_rust_ir_sha256": gate.digest(self.contract / "compact-rust-ir.json"),
            "ledger8_generated_rust_record_sha256": gate.digest(self.fixture / "generated-rust.json"), "captures": captures}
        put(self.reviewed / "binding.json", binding)
        for name, value in (("ROOT", self.root), ("FIXTURE", self.fixture), ("SOURCE", self.source), ("ORACLE", self.oracle),
                ("CURRENT_RUST_SHA256", gate.digest(self.fixture / "current_generated.rs")),
                ("HISTORICAL_RUST_SHA256", gate.digest(self.fixture / "lib.rs")),
                ("CURRENT_IR_SHA256", gate.digest(self.contract / "compact-rust-ir.json")),
                ("HISTORICAL_LEDGER8_RECORD_SHA256", gate.digest(self.fixture / "generated-rust.json")),
                ("HISTORICAL_LEDGER9_BINDING_SHA256", gate.digest(self.reviewed / "binding.json")),
                ("SOURCE_MANIFEST_SHA256", gate.digest(self.source / "source-manifest.json"))):
            mock = patch.object(gate, name, value)
            mock.start()
            self.addCleanup(mock.stop)

    def historical(self, rust=None):
        return gate.reviewed_capture_binding(self.reviewed, self.runtime_package,
            self.source / "source-manifest.json", self.contract,
            rust or self.fixture / "lib.rs", self.fixture / "generated-rust.json", "0.18.0")

    def metadata(self):
        packages = []; nodes = []
        for directory, name, kind in [(self.contract, "compact-contract-digital-passport-credential", ["lib"]),
                (self.contract / "runtime-rs", "midnight-compact-runtime", ["lib"]),
                (self.contract / "runtime-rs-macros", "midnight-compact-runtime-macros", ["proc-macro"])]:
            source = directory / ("lib.rs" if directory == self.contract else "src/lib.rs")
            identity = "path+" + directory.as_uri() + "#" + name
            packages.append({"id": identity, "name": name, "version": "0.1.0" if directory == self.contract else "0.2.0",
                "source": None, "manifest_path": str(directory / "Cargo.toml"),
                "targets": [{"src_path": str(source), "name": name.replace("-", "_"), "kind": kind, "crate_types": kind}]})
            nodes.append({"id": identity, "features": [], "deps": []})
        nodes[0]["deps"] = [{"name": "midnight_compact_runtime", "pkg": packages[1]["id"]}]
        nodes[1]["deps"] = [{"name": "midnight_compact_runtime_macros", "pkg": packages[2]["id"]}]
        return {"packages": packages, "resolve": {"nodes": nodes}}

    def events(self, expected):
        events = []
        for index, (source, unit) in enumerate(expected.items()):
            path = self.target / f"normal{index}.artifact"
            self.put(path, "non-executable toy normal artifact " + str(index))
            events.append({"reason": "compiler-artifact", "package_id": unit["package_id"],
                "manifest_path": unit["manifest_path"], "target": unit["target"],
                "profile": {"test": False, "opt_level": "0", "debug_assertions": True, "overflow_checks": True, "debuginfo": 0}, "features": unit["features"],
                "fresh": False, "filenames": [str(path)]})
        return [*events, {"reason": "build-finished", "success": True}]

    def test_current_and_historical_roles_bind_without_capture_retag(self):
        source = gate.current_profile_source_binding()
        self.assertNotEqual(source["current_formatted_source"], source["historical_formatted_source"])
        hashes = gate.current_profile_generated_binding(self.contract, self.formatted, source)
        self.assertIn(str(self.contract / "lib.rs"), hashes)
        self.assertEqual(self.historical(), gate.digest(self.reviewed / "binding.json"))
        with self.assertRaisesRegex(ValueError, "source/artifact binding differs"):
            self.historical(self.formatted)

    def test_alias_or_current_historical_record_and_binding_tamper_refuse(self):
        for path in (self.fixture / "current_generated.rs", self.fixture / "lib.rs",
                     self.fixture / "generated-rust.json", self.reviewed / "binding.json"):
            original = path.read_bytes()
            with self.subTest(path=path):
                path.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    gate.current_profile_source_binding()
                path.write_bytes(original)
        current = self.fixture / "current_generated.rs"
        current.unlink()
        current.hardlink_to(self.fixture / "lib.rs")
        with self.assertRaisesRegex(ValueError, "distinct files"):
            gate.current_profile_source_binding()

    def test_wrong_golden_cargo_selection_and_source_sdk_refuse(self):
        path = self.fixture / "Cargo.toml"
        original = path.read_text()
        for changed in (original.replace('path="current_generated.rs"', 'path="lib.rs"'),
                        original.replace('path="../runtime-rs"', 'path="../other-sdk"')):
            path.write_text(changed)
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "golden Cargo"):
                gate.current_profile_source_binding()
        path.write_text(original)

    def test_new_rust_ir_and_sdk_metadata_are_separately_required(self):
        binding = gate.current_profile_source_binding()
        for path in (self.formatted, self.contract / "compact-rust-ir.json",
                     self.contract.parent / "compiler/rust-compatibility.json"):
            original = path.read_bytes()
            with self.subTest(path=path):
                self.put(path, {"compatibility": {"runtime_abi": 49}} if path.name == "rust-compatibility.json" else "changed")
                with self.assertRaises(ValueError):
                    gate.current_profile_generated_binding(self.contract, self.formatted, binding)
                path.write_bytes(original)

    def test_historical_js_ir_runtime_source_and_record_drift_still_refuse(self):
        for path in (self.contract / "index.js", self.contract / "compact-rust-ir.json", self.runtime_package,
                     self.source / "source-manifest.json", self.fixture / "generated-rust.json"):
            original = path.read_bytes()
            with self.subTest(path=path):
                path.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "source/artifact binding differs"):
                    self.historical()
                path.write_bytes(original)

    def test_isolated_sdk_metadata_selects_raw_current_and_exact_runtime_macro(self):
        metadata = self.metadata()
        expected = gate.current_sdk_metadata_binding(self.contract, metadata)
        self.assertEqual(len(expected), 3)
        self.assertIn(str(self.contract / "lib.rs"), expected)
        for change in ("runtime-path", "macro-path", "raw-source", "macro-edge", "duplicate-id"):
            value = copy.deepcopy(metadata)
            if change == "runtime-path": value["packages"][1]["manifest_path"] = str(self.root / "runtime-rs/Cargo.toml")
            elif change == "macro-path": value["packages"][2]["manifest_path"] = str(self.root / "runtime-rs-macros/Cargo.toml")
            elif change == "raw-source": value["packages"][0]["targets"][0]["src_path"] = str(self.fixture / "lib.rs")
            elif change == "macro-edge": value["resolve"]["nodes"][1]["deps"][0]["pkg"] = "foreign-macro"
            else: value["packages"][2]["id"] = value["packages"][1]["id"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                gate.current_sdk_metadata_binding(self.contract, value)

    def test_actual_normal_sdk_unit_source_profile_features_and_artifacts_bind(self):
        expected = gate.current_sdk_metadata_binding(self.contract, self.metadata())
        events = self.events(expected)
        units = gate.current_sdk_normal_binding("\n".join(json.dumps(row) for row in events), expected, self.target)
        self.assertEqual(set(units), set(expected))
        self.assertTrue(all(unit["artifact_hashes"] for unit in units.values()))
        for change in ("old-source", "test-profile", "opt-level", "assertions", "overflow", "debug-bool", "features", "feature-shape", "missing", "shared", "success-int"):
            value = copy.deepcopy(events)
            if change == "old-source": value[0]["target"]["src_path"] = str(self.fixture / "lib.rs")
            elif change == "test-profile": value[0]["profile"]["test"] = True
            elif change == "opt-level": value[0]["profile"]["opt_level"] = "3"
            elif change == "assertions": value[0]["profile"]["debug_assertions"] = False
            elif change == "overflow": value[0]["profile"]["overflow_checks"] = False
            elif change == "debug-bool": value[0]["profile"]["debuginfo"] = False
            elif change == "features": value[0]["features"] = ["foreign-feature"]
            elif change == "feature-shape": value[0]["features"] = ""
            elif change == "missing": value.pop(0)
            elif change == "shared": value[1]["filenames"] = value[0]["filenames"]
            else: value[-1]["success"] = 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                gate.current_sdk_normal_binding("\n".join(json.dumps(row) for row in value), expected, self.target)

    def test_generated_manifest_cannot_select_historical_or_external_runtime(self):
        source = gate.current_profile_source_binding()
        path = self.contract / "Cargo.toml"
        original = path.read_text()
        for changed in (original.replace('path="lib.rs"', 'path="../../fixture/lib.rs"'),
                        original.replace('path="runtime-rs"', 'path="../../runtime-rs"')):
            path.write_text(changed)
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "generated package"):
                gate.current_profile_generated_binding(self.contract, self.formatted, source)
        path.write_text(original)

if __name__ == "__main__":
    unittest.main()

