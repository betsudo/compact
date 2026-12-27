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
"""Focused API-only recipe/reference controls; never runs a compiler or Nix."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import current_vector_family_sources as family


_PRE_PR839_FIXTURE = (Path(__file__).resolve().parents[2] /
    ".github/scripts/test-fixtures/native-vector-legacy/pre-pr839-compiler-source-inverse-v1.json")
_PRE_PR839_SHA256 = "309ddcc116feab0d39ed4d1a3eda72a4e8b4f7a32ed9883a096964570c9c65a8"


def pre_pr839_source(relative):
    """Test-only whole-body inverse for a sealed predecessor Source69 role."""
    fixture = _PRE_PR839_FIXTURE.read_bytes()
    if sha(fixture) != _PRE_PR839_SHA256:
        raise ValueError("sealed test predecessor fixture differs")
    projection = json.loads(fixture)["sources"][relative]
    current = (family.ROOT / relative).read_bytes()
    if len(current) != projection["currentBytes"] or sha(current) != projection["currentSHA256"]:
        raise ValueError("live test source differs before inverse")
    text = current.decode()
    for edit in projection["predecessorReconstruction"]:
        if not edit["current"] or text.count(edit["current"]) != 1:
            raise ValueError("unique test predecessor edit required")
        text = text.replace(edit["current"], edit["previous"], 1)
    previous = text.encode()
    if len(previous) != projection["previousBytes"] or sha(previous) != projection["previousSHA256"]:
        raise ValueError("whole test predecessor differs")
    return previous


def historical_refusal_file(relative, source_file):
    """Project only sealed Source69 inputs for one historical unit control."""
    path, body = source_file(relative)
    projections = json.loads(_PRE_PR839_FIXTURE.read_bytes())["sources"]
    if relative in projections:
        body = pre_pr839_source(relative)
    elif relative == ".github/scheme-ci/current.json":
        recipe = json.loads(body)
        for row in recipe["source69"]:
            if row["path"] in projections:
                pin = projections[row["path"]]
                row["bytes"], row["sha256"] = pin["previousBytes"], pin["previousSHA256"]
        body = json.dumps(recipe).encode()
    return path, body


def sha(body):
    return hashlib.sha256(body).hexdigest()


class RecipeFixture:
    def __init__(self, base):
        self.root, self.output = base / "root", base / "recorded"
        self.root.mkdir(); self.output.mkdir()
        self.git, self.nix = base / "git", base / "nix"
        self.compiler = base / "package/bin/compactc"
        self.scheme = self.compiler.with_name("compactc-scheme")
        self.compiler.parent.mkdir(parents=True)
        self.recorder = self.root / "tools/compact-rust-backend/record_compiler_recipe.py"
        paths = [self.git, self.nix, self.compiler, self.scheme, self.recorder,
                 *(self.root / name for name in family._RECIPE_NAMES)]
        for number, path in enumerate(paths):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("fixture-" + str(number)).encode())
            path.chmod(0o755)
        self.head, self.tree = "1" * 40, "2" * 40
        command = [str(self.nix), *family._RECIPE_ARGUMENTS]
        self.receipt = dict(format="compact-original-existing-compiler-recipe/v1", status="passed",
                            head=self.head, tree=self.tree, store=str(self.compiler.parent.parent),
                            command=command, version="fixture-version", commands=[],
                            compactc=dict(path=str(self.compiler), sha256=sha(self.compiler.read_bytes())),
                            **{"compactc-scheme":dict(path=str(self.scheme),sha256=sha(self.scheme.read_bytes()))},
                            inputs_before_use={str(p):sha(p.read_bytes()) for p in paths})
        for label, argv, output in [("existing-recipe",command,str(self.compiler.parent.parent)),
                                     ("compiler-version",[str(self.compiler),"--version"],"fixture-version")]:
            row = dict(label=label,command=argv,exit=0)
            for stream, raw in [("stdout",(output+"\n").encode()),("stderr",b"")]:
                path=self.output/(label+"."+stream);path.write_bytes(raw)
                row[stream],row[stream+"_sha256"]=str(path),sha(raw)
            self.receipt["commands"].append(row)
        self.path=self.output/"receipt.json"
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.receipt)+"\n")

    def which(self, name):
        return str({"git":self.git,"nix":self.nix}[name])

    def check(self):
        with patch.object(family,"ROOT",self.root),patch.object(family.shutil,"which",self.which):
            return family._recipe(self.path,self.head,self.tree)


class ApiSourcesTests(unittest.TestCase):
    def test_existing_recipe_raw_command_and_current_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            f=RecipeFixture(Path(directory).resolve())
            states=f.check()
            self.assertEqual(len(states),15)  # 10 exact inputs, receipt and four raw command streams.
            self.assertEqual(states[str(f.compiler)][0],f.receipt["compactc"]["sha256"])
            (f.output/"existing-recipe.stdout").write_text("another-package\n")
            with self.assertRaisesRegex(ValueError,"raw original recipe"):
                f.check()

    def test_receipt_must_be_original_complete_same_head_realization(self):
        changes=[lambda d:d.update(status="incomplete"),lambda d:d.update(format="other"),
                 lambda d:d.update(head="3"*40),lambda d:d.update(tree="4"*40),
                 lambda d:d.update(store="/another-package"),lambda d:d["command"].remove("--offline"),
                 lambda d:d["commands"].pop(),lambda d:d["commands"][0].update(exit=1),
                 lambda d:d["commands"][1].update(command=["fake","--version"]),
                 lambda d:d["inputs_before_use"].pop(next(iter(d["inputs_before_use"]))),
                 lambda d:d["inputs_before_use"].update({"/extra":"0"*64}),
                 lambda d:d["compactc"].update(sha256="0"*64),lambda d:d.update(version="different")]
        for change in changes:
            with self.subTest(change=change),tempfile.TemporaryDirectory() as directory:
                f=RecipeFixture(Path(directory).resolve());change(f.receipt);f.save()
                with self.assertRaises((ValueError,KeyError)):
                    f.check()

    def test_current_recipe_tool_source_compiler_and_raw_roles_all_held(self):
        with tempfile.TemporaryDirectory() as directory:
            f=RecipeFixture(Path(directory).resolve())
            for name in f.receipt["inputs_before_use"]:
                path=Path(name);old=path.read_bytes();path.write_bytes(old+b"changed")
                with self.subTest(path=name),self.assertRaisesRegex(ValueError,"recipe input changed"):
                    f.check()
                path.write_bytes(old)
            f.receipt["commands"][0]["stdout"]=str(f.output/"wrong.stdout");f.save()
            with self.assertRaisesRegex(ValueError,"exact receipt directory"):
                f.check()

    def test_physical_receipt_and_output_cannot_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            f=RecipeFixture(Path(directory).resolve());real=f.path.with_name("other.json")
            f.path.rename(real);f.path.symlink_to(real)
            with self.assertRaisesRegex(ValueError,"canonical physical"):
                f.check()
            f.path.unlink();real.rename(f.path)
            path=f.output/"existing-recipe.stdout";real=path.with_name("other.stdout")
            path.rename(real);path.symlink_to(real)
            with self.assertRaisesRegex(ValueError,"canonical physical"):
                f.check()

    def test_api_receipt_guard_repeats_and_rejects_proof_epoch(self):
        with tempfile.TemporaryDirectory() as directory:
            f=RecipeFixture(Path(directory).resolve())
            with patch.object(family,"ROOT",f.root),patch.object(family.shutil,"which",f.which), \
                    patch.object(family,"_reference_inputs",return_value=[]),patch.object(family,"_rows",return_value={}):
                view=family.api_binding(f.path,head=f.head,tree=f.tree,environment={})
                self.assertIn(str(f.path),view.recipe_inputs())
                inherited={"COMPACT_VECTOR_FAMILY_SOURCE_EPOCH":family.TABLE_SHA256}
                with patch.object(family,"epoch",side_effect=ValueError("proof epoch still unbound")) as gate:
                    with self.assertRaisesRegex(ValueError,"proof epoch still unbound"):
                        family.api_binding(f.path,head=f.head,tree=f.tree,environment=inherited)
                    gate.assert_called_once_with(inherited)
                f.receipt["status"]="failed";f.save()
                with self.assertRaisesRegex(ValueError,"exact clean owner"):
                    view.inputs()

    def test_complete_real_reference_cohort_and_default_proof_refusals(self):
        data=family._rows()
        self.assertEqual([data["activation"][name] for name in
                          ("freshProducerDescriptor","freshSource69Epoch","nativeLegacyWorkflowBinding")],[None]*3)
        with self.assertRaisesRegex(ValueError,"fresh diagnostic frontend source context differs"):
            family._reference_inputs(data)
        live_file=family.current_vector_refusals._file
        with patch.object(family.current_vector_refusals,"_file",
                          side_effect=lambda relative:historical_refusal_file(relative,live_file)):
            paths=family._reference_inputs(data)
            self.assertEqual(len(data["entries"])+len(data["retained"]),56)
            self.assertEqual(sum(len(g["currentSdkFiles"])+len(g["currentRootBoundFiles"]) for g in data["goldens"]),733)
            self.assertEqual(sum(len(g["currentPrograms"]) for g in data["goldens"]),59)
            self.assertTrue(all(path.is_file() for path in paths))
            for operation in (family.inputs,family.epoch,lambda:family.goldens(family.ROOT),
                              lambda:family.artifacts(family.ROOT),lambda:family.validate_sdk(family.ROOT,family.ROOT)):
                with self.subTest(operation=operation),self.assertRaisesRegex(ValueError,"unbound"):
                    operation()

    def test_program_membership_and_absence_refusals(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();ir=root/"ir.json";ir.write_text("{}")
            group=dict(currentIR={},currentPrograms=[],currentProgramDirectory="programs",currentProgramDirectoryState="absent")
            with patch.object(family,"ROOT",root),patch.object(family,"_group",return_value=group), \
                    patch.object(family,"_checked",return_value=ir):
                self.assertEqual(family._goldens(root/"source.compact"),(ir,root/"programs"))
                (root/"programs").mkdir()
                with self.assertRaisesRegex(ValueError,"acquired an entry"):
                    family._goldens(root/"source.compact")
                group["currentProgramDirectoryState"]="present"
                (root/"programs/extra.json").write_text("{}")
                with self.assertRaisesRegex(ValueError,"membership changed"):
                    family._goldens(root/"source.compact")


class SdkMetadataTests(unittest.TestCase):
    """Real current metadata, complete SDK and strict source/recipe refusals."""
    def sdk(self, directory, *, current=True):
        import shutil
        import tomllib
        source = family.ROOT / "examples/rust_backend/stateful_product_vector_widening/aliases.compact"
        group = family._group(source)
        captured = family.ROOT / group["currentSdkFiles"][0]["pin"]["path"]
        target = Path(directory).resolve() / "sdk"
        shutil.copytree(captured.parent.parent, target)
        if current:
            fixture = Path(__file__).resolve().parent / "tests/vector-family-current/sdk-metadata-227"
            pins = {'contract-info.json': '71f58e63bda4312c289c5caafa5d139bac09e8d30a51fa6bc25f748433b29897', 'rust-compatibility.json': 'e38c26cd8b0fd0453153f202d70a6ba1d7fad25ed4a49b5f397a00565bf044a6', 'contract-manifest.json': 'ceeea9f947a1ad2d230f10c61a1fd98a6960461804d8965689ea511fbc1be37c'}
            for name, expected in pins.items():
                body = (fixture / name).read_bytes()
                self.assertEqual(sha(body), expected)
                (target / "compiler" / name).write_bytes(body)
        cargo = target / "contract/Cargo.toml"
        text = cargo.read_text()
        old = tomllib.loads(text)["dependencies"]["midnight-compact-runtime"]["path"]
        self.assertEqual(text.count(old), 1)
        cargo.write_text(text.replace(old, str(family.ROOT / "runtime-rs")))
        path = target / "contract/index.js.map"
        value = json.loads(path.read_bytes()); value["sourceRoot"] = str(family.ROOT) + "/"
        path.write_text(json.dumps(value, indent=2) + "\n")
        manifest = target / "compiler/contract-manifest.json"
        value = json.loads(manifest.read_bytes())
        for name in ("Cargo.toml", "index.js.map"):
            body = (target / "contract" / name).read_bytes()
            value["contract"][name].update(hash=sha(body), size=len(body))
        manifest.write_text(json.dumps(value, indent=2) + "\n")
        return source, target

    def test_genuine_current_metadata_whole_sdk_and_historical_capture(self):
        from check_compactc_target import check_manifest
        original = family._rows()
        with tempfile.TemporaryDirectory() as directory:
            source, sdk = self.sdk(directory, current=False)
            family._validate_sdk(source, sdk)
            check_manifest(sdk)
        with tempfile.TemporaryDirectory() as directory:
            source, sdk = self.sdk(directory)
            with self.assertRaisesRegex(ValueError, "complete captured SDK member differs"):
                family._validate_sdk(source, sdk)
            family._validate_sdk(source, sdk, compiler_version=family._metadata_compiler_version())
            check_manifest(sdk)
        self.assertEqual(family._rows(), original)
        self.assertEqual(sha(family._checked(family._group(source)["currentSdkFiles"][0]["pin"]).read_bytes()),
                         "0cf43aa660cfa565635d415cf34e7a2bf55a263b0667da10e977221404e4f6a1")

    def test_prior_metadata_fixture_stays_immutable_and_is_not_current_authority(self):
        fixture = Path(__file__).resolve().parent / "tests/vector-family-current/sdk-metadata-226"
        prior = {'contract-info.json': '14df8d17266555258666ac196fba60657b9d0bef33a1ec634e2f5e4683bd8089', 'rust-compatibility.json': 'c21df42d3faa9dbaa8f4fb992f9cf8c898952696b249870ecb6b3c18a7e68152', 'contract-manifest.json': '98be44889e9a0bcef2a01495c95a4e9aecaa91a64c52afcc4bad58de0379e2dd'}
        for name, expected in prior.items():
            self.assertEqual(sha((fixture / name).read_bytes()), expected)
        with tempfile.TemporaryDirectory() as directory:
            source, sdk = self.sdk(directory)
            for name in prior:
                (sdk / "compiler" / name).write_bytes((fixture / name).read_bytes())
            with self.assertRaisesRegex(ValueError, "complete captured SDK member differs"):
                family._validate_sdk(source, sdk, compiler_version="0.31.227")

    def test_current_metadata_preserves_semantics_abi_and_exact_body_refusals(self):
        import re
        changes = [("contract-info.json", b'"proof": true', b'"proof": false'),
                   ("contract-info.json", b'"maxval": 255', b'"maxval": 254'),
                   ("contract-info.json", b'"maxval": 4294967295', b'"maxval": 4294967294'),
                   ("contract-info.json", b'"name": "seen"', b'"name": "renamed"'),
                   ("contract-info.json", b'"runtime-version": "0.18.0"', b'"runtime-version": "0.18.1"'),
                   ("contract-info.json", b'"compiler-version": "0.31.227"', b'"compiler-version": "0.31.225"'),
                   ("rust-compatibility.json", b'"compact": "0.31.227"', b'"compact": "0.31.228"')]
        for name, old, new in changes:
            with self.subTest(name=name, old=old), tempfile.TemporaryDirectory() as directory:
                source, sdk = self.sdk(directory); path = sdk / "compiler" / name
                body = path.read_bytes(); self.assertEqual(body.count(old), 1); path.write_bytes(body.replace(old, new, 1))
                with self.assertRaisesRegex(ValueError, "complete captured SDK member differs"):
                    family._validate_sdk(source, sdk, compiler_version="0.31.227")
        for action in ("abi-fingerprint", "body-bytes", "wrong-version"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as directory:
                source, sdk = self.sdk(directory)
                path = sdk / "compiler/rust-compatibility.json"; body = path.read_bytes()
                if action == "abi-fingerprint":
                    fingerprint = re.search(rb'[0-9a-f]{64}', body).group()
                    path.write_bytes(body.replace(fingerprint, b"0" * 64, 1))
                elif action == "body-bytes":
                    path.write_bytes(body + b"\n")
                with self.assertRaisesRegex(ValueError, "metadata version|complete captured SDK member differs"):
                    family._validate_sdk(source, sdk, compiler_version="0.31.228" if action == "wrong-version" else "0.31.227")

    def test_current_whole_sdk_namespace_physical_program_root_and_manifest_refusals(self):
        from check_compactc_target import check_manifest
        for action in ("missing", "symlink", "extra", "program", "source-root", "runtime-root", "manifest"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as directory:
                source, sdk = self.sdk(directory)
                path = sdk / "contract/lib.rs"
                if action == "missing": path.unlink()
                elif action == "symlink":
                    real = sdk / "real.rs"; path.rename(real); path.symlink_to(real)
                elif action == "extra": (sdk / "contract/extra.rs").write_text("// extra\n")
                elif action == "program": (sdk / "contract/checked-programs/program-0.json").write_text("{}\n")
                elif action == "source-root":
                    path = sdk / "contract/index.js.map"; value = json.loads(path.read_bytes()); value["sourceRoot"] = "/wrong/"; path.write_text(json.dumps(value))
                elif action == "runtime-root":
                    path = sdk / "contract/Cargo.toml"; path.write_text(path.read_text().replace(str(family.ROOT / "runtime-rs"), "/wrong/runtime-rs"))
                else:
                    path = sdk / "compiler/contract-manifest.json"; value = json.loads(path.read_bytes()); value["compiler"]["contract-info.json"]["hash"] = "0" * 64; path.write_text(json.dumps(value))
                if action == "manifest":
                    with self.assertRaises(AssertionError): check_manifest(sdk)
                else:
                    with self.assertRaises((ValueError, FileNotFoundError)):
                        family._validate_sdk(source, sdk, compiler_version="0.31.227")

    def test_api_receipt_current_source_and_armed_route_stay_required(self):
        version_source = family._checked(family._CURRENT_METADATA_SOURCE).read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            f = RecipeFixture(Path(directory).resolve())
            source = f.root / "compiler/compiler-version.ss"; source.write_bytes(version_source); source.chmod(0o644)
            f.receipt["inputs_before_use"][str(source)] = sha(version_source)
            def version(value):
                f.receipt["version"] = value
                path = f.output / "compiler-version.stdout"; path.write_text(value + "\n")
                f.receipt["commands"][1]["stdout_sha256"] = sha(path.read_bytes()); f.save()
            version("0.31.227")
            with patch.object(family, "ROOT", f.root), patch.object(family.strict_guards, "ROOT", f.root), \
                    patch.object(family.shutil, "which", f.which):
                view = family._ApiSources(f.path, f.head, f.tree)
                with patch.object(family, "_validate_sdk", return_value="checked") as check:
                    self.assertEqual(view.validate_sdk("source", "generated"), "checked")
                    check.assert_called_once_with("source", "generated", compiler_version="0.31.227")
                version("0.31.225"); view = family._ApiSources(f.path, f.head, f.tree)
                with self.assertRaisesRegex(ValueError, "recorded compiler version differs"):
                    view.validate_sdk("source", "generated")
                version("0.31.227"); source.write_bytes(version_source + b"changed")
                f.receipt["inputs_before_use"][str(source)] = sha(source.read_bytes()); f.save()
                view = family._ApiSources(f.path, f.head, f.tree)
                with self.assertRaises(ValueError): view.validate_sdk("source", "generated")
        with patch.object(family, "_armed", side_effect=ValueError("original admission still required")):
            with self.assertRaisesRegex(ValueError, "original admission still required"):
                family.validate_sdk("source", "generated")
        with patch.object(family, "_armed", return_value={}), patch.object(family, "_validate_sdk", return_value="checked") as check:
            self.assertEqual(family.validate_sdk("source", "generated"), "checked")
            check.assert_called_once_with("source", "generated", compiler_version="0.31.227")


if __name__ == "__main__":
    unittest.main()
