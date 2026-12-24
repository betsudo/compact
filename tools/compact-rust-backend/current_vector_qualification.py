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
"""Finite vector producer/native-legacy observations and closed proof admission.

``record`` writes observations, never qualification. ``issue`` requires genuine
native same-run materials, both original owners and the required workflow DAG. No
signature, service outcome, native execution or audit fact is inferred from JSON.
The two consumers call this module; the Rust default/no-epoch paths use no Python.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "tools/compact-rust-backend/tests/vector-family-current/"
TABLE = PREFIX + "sources.json"
RUNTIME_PREFIX = "target/current-vector-qualification/"
SCHEMAS = {"producer": "finite-current-vector-producer-record/v1",
           "native-legacy": "finite-current-vector-native-legacy-record/v1"}
SCOPES = {"producer": "CURRENT_VECTOR_COMPILER_MATERIAL",
          "native-legacy": "ORIGINAL_VECTOR_25_31_OWNER_BINDING"}
MATERIALS = {"closureManifest", "closureArchive", "importReceipt", "sourceCapture",
             "sourceReproduction", "historicalSource69", "recipe"}
CONTEXT_KEYS = {"repository", "source_sha", "system", "run_id", "run_attempt",
                "producer_attempt", "artifact_id"}
# This exact future job is not present today. Eligibility checks the actual
# workflow and authenticated same-run job snapshot; a caller cannot rename it.
NATIVE_REQUIRED_JOB = "current-vector-native-legacy"
NATIVE_JOB_NAME = "Current original Vector owners"
OLD_REQUIRED_JOBS = {"license-check", "source-preflight", "workspace-rust", "compiler-linux",
    "compiler-linux-b4", "fixture-freshness", "compiler-tests", "compiler-tests-b4", "package-outputs",
    "generated-api", "product-proofs", "component-vector-proof", "outer-vector-proof", "native-scenarios",
    "native-backend", "e2e-tests", "build", "constructor-vector", "did-primitive-reducers"}
VIEW_SCHEMA = "finite-current-vector-activation-view/v1"
SLOTS = {"freshProducerDescriptor", "freshSource69Epoch", "nativeLegacyWorkflowBinding"}
BOUND = "BOUND_FRESH_PRODUCER_CAPTURES_RUST_AND_NATIVE_LEGACY_BINDINGS"
HISTORICAL69 = "b29c879565d9a9df4531767737de8880551afe80d0797d7c07da599f0878cad1"
# Fixed archived Scope76 tool-build provenance, separate from fresh activation
# and from HISTORICAL69, which authenticates the d9a sorted Source-v2 rows.
PRIVATE_TOOL_SOURCE69 = "430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8"
MAX_METADATA = 4 * 1024**2
MAX_ARCHIVE = 128 * 1024**2
VALIDATOR_CODE = [".github/scripts/compiler_closure.py", *["tools/compact-rust-backend/" + name + ".py"
    for name in ("current_vector_qualification", "current_vector_family_sources", "current_strict_sources",
                 "current_vector_refusals", "current_emission_derived_gate", "current_emission_gate",
                 "current_artifact_gate", "fixture_inventory", "source_consumer_gate", "normal_unit_identity",
                 "check_stateful_product_vector_widening", "check_direct_stateful_vector_literal_returns")]]


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(rows):
        value = {}
        for key, item in rows:
            require(key not in value, "duplicate qualification JSON field")
            value[key] = item
        return value
    value = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(value, dict), "qualification JSON object required")
    return value


def context(value):
    require(isinstance(value, dict) and set(value) == CONTEXT_KEYS
            and all(type(v) is str for v in value.values()), "independent seven-field context required")
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value["repository"])
            and re.fullmatch("[0-9a-f]{40}", value["source_sha"])
            and value["system"] == "x86_64-linux"
            and all(re.fullmatch("[1-9][0-9]*", value[k]) for k in
                    ("run_id", "run_attempt", "producer_attempt", "artifact_id"))
            and int(value["producer_attempt"]) <= int(value["run_attempt"]), "invalid native same-run context")
    return value


class Evidence:
    """Finite physical input custody; archives stream and never enter metadata."""
    def __init__(self, root):
        self.root = Path(root)
        require(self.root.is_absolute() and self.root.resolve(strict=True) == self.root,
                "canonical qualification root required")
        self.states, self.pins, self.dependencies = {}, {}, set()
        self._pr831_cohort_budget = None
        self.deadline = time.monotonic() + 120

    def read(self, pin, *, archive=False):
        require(time.monotonic() < self.deadline, "qualification 120-second budget exceeded")
        require(isinstance(pin, dict) and set(pin) == {"path", "bytes", "sha256", "mode"},
                "complete qualification body/mode pin required")
        name = pin["path"]
        require(isinstance(name, str) and name and Path(name).as_posix() == name
                and not Path(name).is_absolute() and all(p not in (".", "..") for p in name.split("/")),
                "confined canonical qualification path required")
        require(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= (MAX_ARCHIVE if archive else MAX_METADATA)
                and isinstance(pin["sha256"], str) and re.fullmatch("[0-9a-f]{64}", pin["sha256"])
                and pin["mode"] in ("100644", "100444", "100755", "100555"), "bounded qualification pin required")
        path = self.root
        for part in Path(name).parts[:-1]:
            path /= part
            require(stat.S_ISDIR(path.lstat().st_mode), "physical qualification ancestors required")
        path = self.root / name
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and stat.S_IMODE(before.st_mode) == int(pin["mode"], 8) & 0o777,
                "ordinary single-link exact-mode qualification input required")
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        chunks, sha, count = [], hashlib.sha256(), 0
        try:
            require(stamp(os.fstat(fd)) == stamp(before), "qualification input rebound")
            while raw := os.read(fd, 1024**2):
                count += len(raw)
                require(count <= pin["bytes"], "qualification body exceeds pin")
                sha.update(raw)
                if not archive:
                    chunks.append(raw)
            require(stamp(os.fstat(fd)) == stamp(before) == stamp(path.lstat()),
                    "qualification input changed during read")
        finally:
            os.close(fd)
        require(count == pin["bytes"] and sha.hexdigest() == pin["sha256"], "qualification body differs")
        require(name not in self.pins or self.pins[name] == pin, "conflicting qualification role pin")
        prospective = set(self.pins) | {name}
        if self._pr831_cohort_budget is None:
            require(len(prospective) <= 128, "qualification pin-count limit")
        else:
            # The authenticated cohort partition adds only its exact premises;
            # retain the original 87 non-cohort activation/material identities.
            require(len(self._pr831_cohort_budget) in (51, 55)
                    and len(prospective) <= len(self._pr831_cohort_budget) + 87
                    and len(prospective - self._pr831_cohort_budget.keys()) <= 128,
                    "qualification pin-count limit")
        self.pins[name], self.states[name] = pin, stamp(before)
        return b"".join(chunks)

    def obj(self, pin):
        return decode(self.read(pin))

    def final(self):
        states = dict(self.states)
        for name, pin in list(self.pins.items()):
            self.read(pin, archive=pin["bytes"] > MAX_METADATA)
        require(self.states == states, "qualification evidence changed after use")
        require(time.monotonic() < self.deadline, "qualification 120-second budget exceeded")


def record_shape(value, role, expected_context, *, qualified=False):
    extra = {"materials"} if role == "producer" else {"producer", "owners", "workflow"}
    require(set(value) == {"schema", "qualified", "scope", "context", "source69SHA256"} | extra
            and value["schema"] == SCHEMAS[role] and value["scope"] == SCOPES[role],
            "exact vector " + role + " record contract required")
    require(value["qualified"] is qualified, "record qualification state differs from requested use")
    require(context(value["context"]) == context(expected_context), "independent record/run context differs")
    require(isinstance(value["source69SHA256"], str)
            and re.fullmatch("[0-9a-f]{64}", value["source69SHA256"])
            and value["source69SHA256"] != "f70b2ce4652196a824c1e552147b02a7e99ba84631dd85d5a38323c5b00c3c7c",
            "fresh compiler-only source69 epoch required")
    if role == "producer":
        require(isinstance(value["materials"], dict) and set(value["materials"]) == MATERIALS,
                "exact seven producer material roles required")
    else:
        require(isinstance(value["owners"], dict) and set(value["owners"]) == {"product", "literal"}
                and isinstance(value["workflow"], dict) and set(value["workflow"]) == {"source", "run", "jobs", "inputs"},
                "both original owners and explicit workflow evidence roles required")


def _module(root, name, relative):
    spec = importlib.util.spec_from_file_location(name, root / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def historical_rows(value):
    """Fixed actual d9a Git blobs, not a baseline selected by reproduction JSON."""
    import current_emission_derived_gate as gate
    require(isinstance(value, dict) and set(value) == {"commit", "rows"} and value["commit"] == gate.RUST,
            "fixed historical d9a source authority required")
    rows = value["rows"]
    require(isinstance(rows, list) and len(rows) == 69
            and all(isinstance(p, dict) and set(p) == {"path", "bytes", "sha256"} for p in rows)
            and {p["path"] for p in rows} == gate.safe.COMPILER_PATHS,
            "complete exact historical69 row contract required")
    rows = sorted(rows, key=lambda p:p["path"])
    require(digest(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()) == HISTORICAL69,
            "historical69 differs from actual fixed d9a Git authority")
    return rows


def producer_material(evidence, value, expected_context, *, qualified=False):
    """Reuse actual material contracts. Their success is still NOT qualification."""
    record_shape(value, "producer", expected_context, qualified=qualified)
    roles = value["materials"]
    require(all(pin is not None for pin in roles.values()), "all seven genuine producer material roles required")
    objects = {key: evidence.obj(pin) for key, pin in roles.items() if key != "closureArchive"}
    evidence.read(roles["closureArchive"], archive=True)
    import current_emission_derived_gate as gate
    import current_vector_family_sources as family
    closure = _module(evidence.root, "vector_compiler_closure", ".github/scripts/compiler_closure.py")
    receipt, manifest = objects["importReceipt"], objects["closureManifest"]
    require(receipt.get("schema") == "compact-compiler-import-forwarder/v1"
            and receipt.get("context") == expected_context, "actual same-run import receipt required")
    closure.validate_receipt(manifest, receipt["producer"], evidence.root / roles["closureArchive"]["path"])
    require(manifest["output"] == receipt["nix"]["output"]
            and manifest["derivation"] == receipt["nix"]["derivation"]
            and manifest["closure"] == receipt["nix"]["closure"]
            and manifest["archive_sha256"] == receipt["nix"]["archiveSHA256"], "closure/import package roles differ")
    source = objects["sourceCapture"]
    require(source.get("schema") == gate.NIX_SOURCE_CAPTURE
            and source.get("context") == expected_context, "actual independent Source-v2 context required")
    require(digest(json.dumps(source["compilerSource"], sort_keys=True, separators=(",", ":")).encode())
            == value["source69SHA256"], "producer source69 epoch differs")
    require(roles["sourceCapture"]["path"] == gate.NIX_SOURCE
            and roles["importReceipt"]["path"] == gate.NIX_IMPORT, "fixed native material/capture roles required")
    historical = objects["historicalSource69"]
    require(set(historical) == {"commit", "rows"} and historical["commit"] == gate.RUST
            and isinstance(historical.get("rows"), list), "genuine archived source69 manifest required")
    historical = historical_rows(historical)
    repro = objects["sourceReproduction"]
    def capture(pin, keep=True):
        full = dict(pin, mode="100444" if pin["path"] in (gate.NIX_SOURCE, gate.NIX_IMPORT) else "100644")
        if pin["path"] in ("compiler/compactc.ss", "compiler/export-keywords.ss", "compiler/fixup-compact.ss",
                           "compiler/format-compact.ss", "compiler/go", "compiler/update-test.ss",
                           "srcMaps/test-vlq.ss", "srcMaps/test.sh"):
            full["mode"] = "100755"
        if pin["path"] == gate.NIX_FORWARDER:
            full["mode"] = "100555"
        return evidence.read(full, archive=not keep)
    gate.native_source_epoch_reproduction(evidence.root, repro, expected_context,
        str(evidence.root / gate.NIX_FORWARDER), capture, lambda pin: decode(capture(pin)), historical)
    require(objects["recipe"].get("store") == receipt["nix"]["output"], "recipe/import compiler package differs")
    # The original recipe validator also checks every live tool/source/raw body.
    require(family.ROOT == evidence.root, "recipe validator must use actual checkout")
    recipe_path = evidence.root / roles["recipe"]["path"]
    recipe_states = family._recipe(recipe_path, expected_context["source_sha"], source["sourceTree"])
    evidence.dependencies.update(recipe_states)
    return receipt, source, lambda: require(family._recipe(recipe_path, expected_context["source_sha"],
        source["sourceTree"]) == recipe_states, "recipe/tool/source/raw evidence changed after use")


def owner_laws(root, role):
    """Project only literal original laws from the independent tracked owners."""
    folder = "stateful_product_vector_widening" if role == "product" else "direct_stateful_vector_literal_returns"
    source = root / "tools/compact-rust-backend" / ("check_" + folder + ".py")
    tree = ast.parse(source.read_bytes())
    def loop(names):
        found = [n for n in ast.walk(tree) if isinstance(n, ast.For) and isinstance(n.target, ast.Tuple)
                 and [getattr(x, "id", None) for x in n.target.elts] == names and isinstance(n.iter, ast.List)]
        require(len(found) == 1, "exact original owner literal control loop required")
        return ast.literal_eval(found[0].iter)
    failures = dict(loop(["name", "code"]))
    mutants = {name:test for name, old, new, test in loop(["name", "old", "new", "test"])}
    maps = [ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Subscript)
            and isinstance(n.value, ast.Dict) and any(isinstance(k, ast.Constant)
            and k.value == "wrong_dimension" for k in n.value.keys)]
    require(len(maps) == 1, "exact original malformed-IR law required")
    fixture = root / "tools/compact-rust-backend/tests" / folder
    refusals = json.loads((fixture / "frontend-refusals.json").read_bytes()) if role == "product" else dict(loop(["name", "message"]))
    specs = json.loads((fixture / "sources.json").read_bytes())
    return folder, fixture, specs, failures, mutants, refusals, maps[0]


def owner_commands(value, role, root):
    folder, fixture, specs, failures, mutants, refusals, ir = owner_laws(root, role)
    for key, names in (("compile_fail", failures), ("source_mutations", mutants),
                       ("source_refusals", refusals), ("malformed_ir_refusals", ir)):
        require(set(value[key]) == set(names), "exact original " + key + " control names required")
    names = {s["source"] for s in specs}
    require(set(value["sources"]) == names, "exact original positive names required")
    rows = {r["label"]:r for r in value["commands"]}
    first = sorted(names)[0]
    compiler, scheme, emitter = [rows[prefix + first]["command"][0]
                                for prefix in ("generate-", "independent-", "actual-stdin-emitter-")]
    require(all(Path(tool).is_absolute() and tool in value["tools"] for tool in (compiler, scheme, emitter))
            and Path(scheme).name == "compactc-scheme", "three executed compiler/Scheme/emitter roles must have live tool pins")
    output = Path(value["typescript"]["path"]).parent
    manifest = str(output / "consumer/Cargo.toml")
    cargo = ["cargo", "test", "--locked", "--offline", "--manifest-path", manifest, "--lib"]
    expected = {"resolve":["cargo", "metadata", "--offline", "--manifest-path", manifest, "--format-version", "1"],
                "consumer":cargo, "consumer-clippy":["cargo", "clippy", "--locked", "--offline", "--manifest-path", manifest,
                    "--lib", "--tests", "--", "-D", "warnings"],
                "changed-expected-result":cargo + [("parameter" if role == "product" else "vector_unsigned"), "--", "--exact"]}
    for name in names:
        source = "examples/rust_backend/" + folder + "/" + name + ".compact"
        flags = ["--rust-functional-ledger9","--rust-require-recording"] if next(s for s in specs if s["source"]==name)["stateful"] else []
        expected["generate-" + name] = [compiler,"--target","rust","--target","ts","--skip-zk","--rust-runtime-root",str(root),
            *flags,source,str(output/"generated"/name)]
        expected["independent-" + name] = [scheme,"--emit-rust-ir","--skip-ts","--skip-zk",source,str(output/"independent"/name)]
        expected["actual-stdin-emitter-" + name] = [emitter]
        strict = str(output/"strict-sdk-roots"/name/"Cargo.toml")
        expected[name+"-root-resolve"] = ["cargo","metadata","--offline","--manifest-path",strict,"--format-version","1"]
        expected[name+"-root-clippy"] = ["cargo","clippy","--locked","--offline","--manifest-path",strict,"--all-targets","--all-features","--","-D","warnings"]
    for name in failures:
        expected[name] = ["cargo","check","--locked","--offline","--manifest-path",manifest,"--bin",name,"--message-format=json"]
        if role == "product":
            expected[name+"-correct-twin"] = expected[name][:-3]+["--bin",name+"_twin"]
    for name in refusals:
        source = fixture / "negative" / (name+".compact") if role == "product" else fixture/(name+".compact")
        expected["refused-"+name] = [compiler,"--target","rust","--skip-zk","--rust-runtime-root",str(root),str(source),str(output/("refused-"+name))]
    for name, test in mutants.items():
        mutant=output/(name+"-producer-mutant"); target=str(mutant/"consumer/Cargo.toml")
        expected[name+"-mutant-generate"]=[compiler,"--target","rust","--skip-zk","--rust-runtime-root",str(root),
            "--rust-functional-ledger9","--rust-require-recording",str(mutant/(name+".compact")),str(mutant/"generated")]
        expected[name+"-mutant-resolve"]=["cargo","metadata","--offline","--manifest-path",target,"--format-version","1"]
        expected[name+"-producer-consumer"]=["cargo","test","--locked","--offline","--manifest-path",target,"--lib",test,"--","--exact"]
        require(value["source_mutations"][name]["consumer_test"] == test, "exact original mutation consumer required")
    for name in ir:
        expected[name+"-ir"]=["cargo","run","--locked","--offline","--quiet","-p","compact-rust-backend","--bin","compact-rust-backend"]
    ts=rows["typescript"]["command"]
    require(len(ts)==10 and ts[:4]==["node",str(fixture/"capture.mjs"),"--generated",str(output/"generated")]
            and ts[4]=="--runtime" and Path(ts[5]).is_absolute()
            and ts[6:]==["--version","0.18.0","--output",str(output/"typescript.json")], "exact original TypeScript argv required")
    expected["typescript"] = ts
    require(set(rows)==set(expected), "original command role domain changed")
    for label, argv in expected.items():
        require(rows[label]["command"]==argv, "original command argv/role/operand changed: " + label)
    return refusals, ir


def owner_observations(value, role, expected_context, *, root=ROOT):
    """Preserve actual original-owner protocol; no job/platform fact is inferred."""
    counts = {"product": (25, 32, 1, 124), "literal": (31, 50, 0, 200)}[role]
    require(value.get("status") == "legacy_ast_passed" and value.get("head") == expected_context["source_sha"],
            "whole original " + role + " owner result/context required; API-only is insufficient")
    require(re.fullmatch("[0-9a-f]{40}", value.get("tree", ""))
            and len(value.get("sources", [])) == counts[0]
            and (value.get("rust_tests"), value.get("pure_routes"), value.get("stateful_routes")) == counts[1:],
            "complete original owner source/case/route domain required")
    require(all(isinstance(value.get(key), (dict, list)) and value[key] for key in
                ("commands", "inputs", "tools", "rust_tools", "typescript", "strict_sdk_roots",
                 "compile_fail", "source_refusals", "source_mutations", "malformed_ir_refusals", "generated_hashes")),
            "all unchanged original owner controls and generated evidence required")
    limits = {"product": (10, 7, 4, 9), "literal": (6, 7, 2, 7)}[role]
    require(tuple(len(value[k]) for k in ("compile_fail", "source_refusals", "source_mutations", "malformed_ir_refusals"))
            == limits, "complete original refusal/misuse/mutation domain required")
    names = set(value["sources"])
    require(set(value["strict_sdk_roots"]) == set(value["generated_hashes"]) == names
            and value["typescript"].get("cases") == counts[1], "whole original generated/TypeScript cohort required")
    expected = {"typescript": 0, "resolve": 0, "consumer": 0, "consumer-clippy": 0,
                "changed-expected-result": 101}
    for name in names:
        expected.update({prefix + name: 0 for prefix in ("generate-", "independent-", "actual-stdin-emitter-")})
        expected.update({name + suffix: 0 for suffix in ("-root-resolve", "-root-clippy")})
    for name in value["compile_fail"]:
        expected[name] = 101
        if role == "product":
            expected[name + "-correct-twin"] = 0
    expected.update({"refused-" + n: 255 for n in value["source_refusals"]})
    expected.update({n + "-ir": 1 for n in value["malformed_ir_refusals"]})
    for name in value["source_mutations"]:
        expected.update({name + "-mutant-generate": 0, name + "-mutant-resolve": 0,
                         name + "-producer-consumer": 101})
    commands = value["commands"]
    require(len(commands) == len(expected) and {r.get("label") for r in commands} == set(expected)
            and all(r.get("exit") == expected[r["label"]] and not r.get("timeout")
                    and isinstance(r.get("command"), list) and r["command"] for r in commands),
            "whole exact original commands and expected refusal outcomes required")
    owner_commands(value, role, root)
    # Whole job Source is separately pinned and admitted; JSON alone cannot prove
    # unchanged assertion execution, native hardware or GitHub authentication.


def owner_raw_laws(output, value, role, root, raw):
    """The unchanged intended-refusal laws, applied to held actual raw streams."""
    refusals, ir = owner_commands(value, role, root)
    for name, law in refusals.items():
        out, err = [raw(output/("refused-"+name+"."+stream)).decode() for stream in ("stdout","stderr")]
        if role == "product":
            require(value["source_refusals"][name] == law and out == law["stdout"] and err == law["stderr"],
                    "original whole product diagnostic/stdout law changed")
        else:
            require(value["source_refusals"][name] == law and law.casefold() in err.casefold(), "original literal diagnostic purpose changed")
    for name, tokens in ir.items():
        err=raw(output/(name+"-ir.stderr")).decode()
        require(err == value["malformed_ir_refusals"][name] and all(token in err for token in tokens), "intended backend IR refusal changed")
    for label in ["changed-expected-result", *[name+"-producer-consumer" for name in value["source_mutations"]]]:
        out=raw(output/(label+".stdout")).decode()
        require("test result: FAILED. 0 passed; 1 failed;" in out and "assertion `left == right` failed" in out,
                "intended changed-result/mutant assertion did not fail")


def owner_live(root, receipt_pin, value, role):
    """Re-read original sources, consumed inputs/tools and retained owner outputs."""
    import current_vector_family_sources as family
    folder = "stateful_product_vector_widening" if role == "product" else "direct_stateful_vector_literal_returns"
    specs = json.loads((root / "tools/compact-rust-backend/tests" / folder / "sources.json").read_bytes())
    require({s["source"] for s in specs} == set(value["sources"]), "exact original source roster required")
    states = {}; total = 0
    def held(path, sha):
        nonlocal total
        path = Path(path)
        size = path.lstat().st_size
        total += size
        require(size <= MAX_ARCHIVE and total <= 512 * 1024**2, "native owner input/body byte budget exceeded")
        state, raw = family._physical(path)
        require(state[0] == sha, "native owner live body differs: " + str(path))
        require(str(path) not in states or states[str(path)] == state, "native owner input rebound during use")
        states[str(path)] = state
    def raw(path):
        state, body = family._physical(path, body=True)
        require(str(path) not in states or states[str(path)] == state, "native raw stream changed during use")
        states[str(path)] = state
        return body
    require(len(value["inputs"]) <= 4096 and len(value["tools"]) <= 4096, "finite native owner input/tool roster required")
    for name, sha in value["inputs"].items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "confined native owner source input required")
        held(root / name, sha)
    for name, sha in value["tools"].items():
        require(Path(name).is_absolute(), "canonical native tool path required")
        held(name, sha)
    output = (root / receipt_pin["path"]).parent
    for spec in specs:
        name = spec["source"]
        held(root / "examples/rust_backend" / folder / (name + ".compact"), value["sources"][name]["source_sha256"])
        generated = output / "generated" / name
        expected = value["generated_hashes"][name]
        actual = set()
        for path in generated.rglob("*"):
            require(not path.is_symlink() and (path.is_dir() or path.is_file()), "physical native SDK namespace required")
            if path.is_file():
                relative = path.relative_to(generated).as_posix();actual.add(relative)
                require(relative in expected, "extra native generated SDK member")
                held(path, expected[relative])
        require(actual == set(expected), "complete native generated SDK membership required")
        strict = output / "strict-sdk-roots" / name
        for relative, sha in value["strict_sdk_roots"][name]["unchanged_emitted_files"].items():
            require(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "confined strict SDK member required")
            held(strict / relative, sha)
        held(strict / "Cargo.lock", value["strict_sdk_roots"][name]["lock_sha256"])
    ts = output / "typescript.json"
    require(value["typescript"]["path"] == str(ts), "original TypeScript result path required")
    held(ts, value["typescript"]["sha256"])
    reference = json.loads(raw(ts))
    require(reference.get("status") == "passed" and len(reference.get("rows", [])) == value["rust_tests"]
            and all("nativeError" not in row for row in reference["rows"]), "whole TypeScript oracle required")
    stream = output / "consumer.stdout"
    held(stream, digest(stream.read_bytes()))
    text = raw(stream).decode()
    require(f'test result: ok. {value["rust_tests"]} passed; 0 failed; 0 ignored;' in text, "all original Rust cases must execute")
    owner_raw_laws(output, value, role, root, raw)
    for row in value["commands"]:
        for stream in ("stdout", "stderr"):
            path=output/(row["label"]+"."+stream);held(path,digest(path.read_bytes()))
    def final():
        for path, state in states.items():
            require(family._physical(path)[0] == state, "native owner body changed after use")
    final.paths = set(states)
    return final


def workflow_run_identity(run, expected_context, workflow_path, *, root):
    """Admit only events actually declared by the compiler workflow.

    For pull requests the execution head is the checked-out merge commit, as in
    the compiler producer; a PR branch head cannot substitute for that commit.
    The caller still authenticates this service response independently.
    """
    require(str(run.get("id")) == expected_context["run_id"]
            and str(run.get("run_attempt")) == expected_context["run_attempt"]
            and run.get("path") == workflow_path
            and run.get("event") in ("pull_request", "schedule", "workflow_dispatch")
            and run.get("status") in ("in_progress", "completed")
            and (run["status"] != "completed" or run.get("conclusion") == "success"),
            "actual native workflow run/source/attempt/outcome differs")
    service_head = run.get("head_sha")
    if run["event"] == "pull_request":
        # GitHub's run/jobs API reports the PR branch head, whereas github.sha
        # and this workflow's compiler checkout use the test merge commit.
        prs = run.get("pull_requests")
        require(isinstance(prs, list) and len(prs) == 1, "one service PR source binding required")
        head, base = (prs[0].get(role, {}).get("sha") for role in ("head", "base"))
        require(all(isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value)
                    for value in (head, base)) and service_head == head,
                "service PR head/base binding differs")
        commit = subprocess.run(["git", "cat-file", "commit", expected_context["source_sha"]],
            cwd=root, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15).stdout
        # Read the object headers: revision traversal hides parents at a shallow
        # checkout boundary, including the default actions/checkout depth.
        parents = [line[7:].decode() for line in commit.split(b"\n\n", 1)[0].splitlines()
                   if line.startswith(b"parent ")]
        require(parents == [base, head], "actual execution merge parents differ from service PR base/head")
    else:
        require(service_head == expected_context["source_sha"], "actual execution head differs from service run")
    return service_head


def native_workflow(evidence, workflow, expected_context, owners, source69, recipe_pin, *, admission=None,fixed_profile="d2"):
    """Finite required-job/DAG and same-run snapshot contract, under Root input trust.

    The invocation's context/hash authenticates these service captures externally;
    receipt JSON alone is never claimed to authenticate GitHub or a Root signer.
    """
    require(all(pin is not None for pin in workflow.values()),
            "actual required native workflow source/run/jobs/inputs evidence missing")
    require(workflow["source"]["path"] == ".github/workflows/build-compiler.yml", "fixed native workflow path required")
    text = evidence.read(workflow["source"]).decode()
    committed = subprocess.run(["git", "show", expected_context["source_sha"] + ":" + workflow["source"]["path"]],
        cwd=evidence.root, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15).stdout
    require(committed == text.encode(), "native workflow is not the admitted execution-head Git body")
    def block(key):
        match = re.search(r"(?m)^  " + re.escape(key) + r":\n(.*?)(?=^  [A-Za-z0-9_-]+:|\Z)", text, re.S)
        require(match is not None, "required native workflow job missing: " + key)
        return match[1]
    job = block(NATIVE_REQUIRED_JOB)
    require("    name: " + NATIVE_JOB_NAME + "\n" in job
            and "    runs-on: ubuntu-latest\n" in job
            and "continue-on-error:" not in job
            and "check_stateful_product_vector_widening" in job
            and "check_direct_stateful_vector_literal_returns" in job,
            "fixed native required-job identity/runner/issuer contract differs")
    require("current_vector_qualification.py issue" in block("component-vector-proof"),
            "proof job must issue and consume the native prerequisite records")
    match = re.search(r"(?m)^    needs: \[([^\]\n]+)\]$", job)
    require(match is not None and {"license-check", "source-preflight", "compiler-linux", "fixture-freshness"}
            <= {part.strip() for part in match[1].split(",")} and re.search(r"(?m)^    if:", job) is None,
            "native job must require successful original producer/preflight/fixture inputs")
    for key in ("component-vector-proof", "complete"):
        match = re.search(r"(?m)^    needs: \[([^\]\n]+)\]$", block(key))
        require(match is not None, "explicit required dependency list required")
        needs = {part.strip() for part in match[1].split(",")}
        require(NATIVE_REQUIRED_JOB in needs and (key != "complete" or OLD_REQUIRED_JOBS <= needs),
                "native legacy must be required before proofs and final completion without dropping old jobs")
    require(admission is not None, "externally authenticated run/jobs/input pins required")
    fixed_profile=fixed_profile_value(fixed_profile)
    (pr831_admission_shape if fixed_profile==PR831_PROFILE else admission_shape)(admission)
    require(admission["context"] == expected_context
            and admission["workflow"] == {k:workflow[k] for k in ("run", "jobs", "inputs")},
            "native workflow evidence differs from external Root invocation pins")
    run, jobs, inputs = (evidence.obj(workflow[k]) for k in ("run", "jobs", "inputs"))
    service_head = workflow_run_identity(run, expected_context, workflow["source"]["path"], root=evidence.root)
    rows = jobs.get("jobs")
    require(isinstance(rows, list) and jobs.get("total_count") == len(rows) and 0 < len(rows) <= 128,
            "whole finite same-attempt job snapshot required")
    found = [row for row in rows if row.get("name") == NATIVE_JOB_NAME]
    require(len(found) == 1, "exact one native original-owner job required")
    row = found[0]
    require(row.get("status") == "completed" and row.get("conclusion") == "success"
            and str(row.get("run_id")) == expected_context["run_id"]
            and str(row.get("run_attempt")) == expected_context["run_attempt"]
            and row.get("head_sha") == service_head
            and row.get("runner_id", 0) > 0 and "ubuntu-latest" in row.get("labels", []),
            "actual native original-owner job was not successful on the admitted runner")
    require(set(inputs) == ({"profile","cohortContext","cohortAuthority"}if fixed_profile==PR831_PROFILE else set())|{"schema", "context", "source69SHA256", "recipe", "owners", "workflowSHA256", "jobID"}
            and inputs["schema"] == ("finite-pr831-vector-native-job-inputs/v1"if fixed_profile==PR831_PROFILE else"finite-current-vector-native-job-inputs/v1")
            and inputs["context"] == expected_context and inputs["source69SHA256"] == source69
            and inputs["recipe"] == recipe_pin and inputs["owners"] == owners
            and inputs["workflowSHA256"] == workflow["source"]["sha256"]
            and str(inputs["jobID"]) == str(row.get("id")), "actual native job input/owner/package roles differ")
    if fixed_profile==PR831_PROFILE:
        cohort = cohort_authority(evidence,inputs,admission["cohortContext"])
        require(source69==cohort['currentCompilerSource69'],"successor native source69 differs")


def check_records(evidence, producer, legacy, expected_context, *, qualified=False, admission=None,fixed_profile="d2"):
    record_shape(producer, "producer", expected_context, qualified=qualified)
    record_shape(legacy, "native-legacy", expected_context, qualified=qualified)
    require(legacy["source69SHA256"] == producer["source69SHA256"], "producer/legacy source roles differ")
    require(legacy["producer"] is not None and evidence.obj(legacy["producer"]) == producer,
            "native legacy must bind this exact producer record")
    owner_values = {}
    for role, pin in legacy["owners"].items():
        require(pin is not None, "both genuine original owner receipts required")
        owner_values[role] = evidence.obj(pin)
        owner_observations(owner_values[role], role, expected_context, root=evidence.root)
    native_workflow(evidence, legacy["workflow"], expected_context, legacy["owners"],
                    producer["source69SHA256"], producer["materials"]["recipe"], admission=admission,fixed_profile=fixed_profile)
    material, source, recipe_final = producer_material(evidence, producer, expected_context, qualified=qualified)
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "native Linux x86_64 consumer required")
    owner_finals = [owner_live(evidence.root, legacy["owners"][role], value, role)
                    for role, value in owner_values.items()]
    for owner in owner_values.values():
        require(owner["tree"] == source["sourceTree"], "native owner/producer actual execution trees differ")
        tools = owner["tools"]
        require(all(row["command"][0] == material["nix"]["output"] + "/bin/compactc-scheme"
                    for row in owner["commands"] if row["label"].startswith("independent-")),
                "independent original generation must execute the admitted package Scheme sibling")
        for tool in (p for p in material["packageFiles"] if p["path"].endswith(("/bin/compactc", "/bin/compactc-scheme"))):
            require(tools.get(tool["path"]) == tool["sha256"], "native owners must consume exact fresh compiler/Scheme package")
    recipe_final()
    for final in owner_finals:
        evidence.dependencies.update(final.paths)
        final()
    evidence.final()
    return producer, legacy


def validate_activation(data, *, root=ROOT, admission,fixed_profile="d2"):
    fixed_profile=fixed_profile_value(fixed_profile)
    (pr831_admission_shape if fixed_profile==PR831_PROFILE else admission_shape)(admission)
    expected_context = admission["context"]
    evidence = Evidence(root)
    activation = data["activation"]
    producer = evidence.obj(activation["freshProducerDescriptor"])
    legacy = evidence.obj(activation["nativeLegacyWorkflowBinding"])
    record_shape(producer, "producer", expected_context, qualified=True)
    record_shape(legacy, "native-legacy", expected_context, qualified=True)
    require(producer.get("source69SHA256") == activation["freshSource69Epoch"], "activation/producer source69 differs")
    private = evidence.obj(activation["privateLegacyOwnerBinding"])
    require(private.get("schema") == "finite-fresh-scheme-private-scope76-owner-binding/v1"
            and private.get("status") == "BOUND_ACCEPTED_TOOL_DATA_AND_CLEANUP"
            and private["toolSource"]["source69"] == PRIVATE_TOOL_SOURCE69
            and private["toolSource"]["source69Issued"] is False,
            "historical private tool component must retain its separate unissued source role")
    for name in VALIDATOR_CODE:
        path = Path(root) / name
        raw = path.read_bytes()
        evidence.read(dict(path=name, bytes=len(raw), sha256=digest(raw), mode="100644"))
    check_records(evidence, producer, legacy, expected_context, qualified=True, admission=admission,fixed_profile=fixed_profile)
    if fixed_profile==PR831_PROFILE:
        cohort,_=cohort_inputs(evidence,admission["cohortContext"])
        require(activation["freshSource69Epoch"]==cohort["currentCompilerSource69"] and activation["currentRefusalTable"]==cohort["currentRefusalTable"],"activation cohort/source/refusal differs")
        evidence.final()
    return {Path(root) / name for name in evidence.pins} | {Path(p) for p in evidence.dependencies}


def effective_selection(base, *, root=ROOT, environment=None, qualify=True):
    """Only a separately pinned runtime view may overlay the immutable base.

    This breaks owner inputs -> helper -> base -> records -> owner receipt cycles:
    records and view are JSON outside both original owners' captured input glob.
    Neither view nor records supply their own external invocation authority.
    """
    import current_vector_family_sources as family
    environment = os.environ if environment is None else environment
    view_name = environment.get("COMPACT_VECTOR_QUALIFICATION_VIEW")
    view_sha = environment.get("COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256")
    if view_name is None and view_sha is None:
        return base, family.TABLE_SHA256, []
    require(view_name is not None and view_sha is not None, "explicit pinned activation view required")
    evidence = Evidence(root)
    def external(name, sha):
        path = Path(name)
        require(path.is_absolute() and path.is_relative_to(root), "activation invocation file outside actual checkout")
        state = path.lstat()
        return evidence.obj(dict(path=path.relative_to(root).as_posix(), bytes=state.st_size, sha256=sha,
            mode="100" + format(stat.S_IMODE(state.st_mode), "03o")))
    admission_name = environment.get("COMPACT_VECTOR_QUALIFICATION_CONTEXT")
    admission_sha = environment.get("COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256")
    require(admission_name is not None and admission_sha is not None, "independent pinned native qualification context required")
    admission = admission_shape(external(admission_name, admission_sha))
    view = external(view_name, view_sha)
    table = Path(root) / TABLE
    raw = evidence.read(dict(path=TABLE, bytes=table.lstat().st_size, sha256=family.TABLE_SHA256, mode="100644"))
    require(digest(raw) == family.TABLE_SHA256 and decode(raw) == base, "immutable exact base table required")
    require(set(view) == {"schema", "baseTableSHA256", "slots", "invocationAdmissionSHA256"}
            and view["schema"] == VIEW_SCHEMA and view["baseTableSHA256"] == family.TABLE_SHA256
            and view["invocationAdmissionSHA256"] == admission_sha
            and isinstance(view["slots"], dict) and set(view["slots"]) == SLOTS
            and all(base["activation"][name] is None for name in SLOTS),
            "exact three-slot runtime view and independent parent admission required")
    effective = json.loads(raw)
    effective["armState"] = BOUND
    effective["activation"].update(view["slots"])
    epoch = digest(json.dumps(effective, sort_keys=True, separators=(",", ":")).encode())
    paths = validate_activation(effective, root=root, admission=admission) if qualify else set()
    evidence.final()
    return effective, epoch, sorted(paths | {Path(root) / name for name in evidence.pins})


PR831_PROFILE='pr831-cohort-v1'
PR831_VIEW_SCHEMA='finite-pr831-vector-activation-view/v1'
PR831_SOURCE69='352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc'
PR831_REFUSAL=dict(path=PREFIX+'refusals/refusals-current-v2.json',bytes=41303,sha256='efcd8edaffd69998e34316aca9f4a1784b26bbb4ad849f2cf4fd648dc3a83066',mode='100644')
PR831_RAW=dict(path='tools/compact-rust-backend/tests/current-readable-raw-v1/manifest.json',bytes=453184,sha256='eafdcd207786236179f27a4f51e6778ed341ef16e8163e10d9b07d8f0665c222',mode='100644')
PR831_BASE=dict(path=TABLE,bytes=544468,sha256='4ccb963a493e6761c6ec1d8dfe461f79d0ad746e0d148b4f88256f00aa7d17c3',mode='100644')
PR831_DATA={'captureData':(1130,'f973bfe590e777aaaac58d31192f0f6d80f9be637a8b3cb4a460b323ab4f5ea9'),'independentDataReview':(12646,'be763253574e853ebfa03c1dd0fb35196a07ebe04b5f386e7d1216130c7ed1fd'),'formatterData':(959,'af2fd25508b6e6170b9ae59df79b3f8f142dd85bd8444857089fae58901d2d4d'),'formatterReview':(10313,'9b9ce1294fda081ea301c43152a56e29d7ab2d9ec28d8d2f1c34fc47fe2a1794')}
PR831_SCOPE='Exact current cohort input roles only; no native/proof/platform/service qualification'

# The fixture lineage stays PR831. Compiler-context v2 has separate factual Data;
# none of the original v1 capture, formatting or Source69 roles are reissued.
CURRENT_COHORT_SCHEMA = 'fixed-pr831-cohort-context/v2'
CURRENT_FIXTURE_PROFILE = dict(profile=PR831_PROFILE, roles=146, SHA256='e64ad6cf73df9e55ca061c5ac27867838b4564d626457d3134618259c272b347')
CURRENT_SOURCE69 = '8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c'
CURRENT_RAW = dict(path='tools/compact-rust-backend/tests/current-readable-raw-v2/manifest.json',
    bytes=1501, sha256='9786b595e1372e9606d3febfb044c1a5626785842ba212e201199ce49a42662b', mode='100644')
# Sealed from the fresh fourteen-refusal/five-format execution and independent Data review.
CURRENT_REFUSAL = {'path': 'tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v3.json', 'bytes': 1354, 'sha256': 'f0ee8b1f1dca6ac6704ebfd3d0d8daeea8d61e85ede00008e05c98a6e4684559', 'mode': '100644'}
CURRENT_DATA = {
    'captureData': (2188, 'a89cb6600e9d270cf2c47b3432c7f83b67ae1d8c930b3752d936711128d473f9'),
    'independentDataReview': (1040, 'b19a3267e0acdf1221b06463e2657f5a7fc84f2d7a22f722d026e7c092fb4aa1'),
    'formatterData': (3493, '6f94f260554115d5ae4b5ff346bfa1ef33923bca0d7a56573ba660b072b29427'),
    'formatterReview': (993, '55d05e88d5994c10c8db3678ff0f7b6065fa78f37fdd70c09c7fac2777ca4126'),
}
CURRENT_EXTRA = {
    'source69BridgeBase': PR831_RAW,
    'refusalBridgeBase': PR831_REFUSAL,
    'refusalBridgeData': {'path': 'tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v3.data.json', 'bytes': 19701, 'sha256': '27535bac1797e58f527e805d7d7437347a16abb16bd99507777c04885eabd569', 'mode': '100644'},
    'refusalBridgeReview': {'path': 'tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v3.review.json', 'bytes': 1067, 'sha256': '92c925718ea628dfae7e3adde6c1ad7ddfb09eb280cfb2dec14e3d17e4cc1acc', 'mode': '100644'},
}

def cohort_is_current(value):
    return type(value) is dict and value.get('schema') == CURRENT_COHORT_SCHEMA

def cohort_extra_fields(value):
    return tuple(CURRENT_EXTRA) if cohort_is_current(value) else ()

def fixed_profile_value(value):
    require(type(value)is str and value in ('d2',PR831_PROFILE),'explicit fixed d2/pr831 profile required');return value

def cohort_shape(v):
    current = cohort_is_current(v)
    fields={'schema','state','profile','baseTable','currentCompilerSource69','predecessorCompilerSource69','currentRefusalTable','currentReadableRaw','fixtureProfile','captureData','independentDataReview','formatterData','formatterReview','allCurrentAfterimageCodeClosure','scope'}
    if current:
        fields.update(CURRENT_EXTRA)
        require(CURRENT_REFUSAL is not None and all(pin is not None for pin in CURRENT_DATA.values())
                and all(pin is not None for pin in CURRENT_EXTRA.values()), 'current compiler cohort UNBOUND')
    require(type(v)is dict and set(v)==fields and v['schema']==(CURRENT_COHORT_SCHEMA if current else 'fixed-pr831-cohort-context/v1') and v['state']=='BOUND_EXACT_CURRENT_COHORT_INPUTS' and v['profile']==PR831_PROFILE,'UNBOUND or different fixed cohort context')
    refusal, raw, source69, previous = (CURRENT_REFUSAL, CURRENT_RAW, CURRENT_SOURCE69, PR831_SOURCE69) if current else (PR831_REFUSAL, PR831_RAW, PR831_SOURCE69, 'd2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f')
    require(v['baseTable']==PR831_BASE and v['currentRefusalTable']==refusal and v['currentReadableRaw']==raw and v['currentCompilerSource69']==source69 and v['predecessorCompilerSource69']==previous and v['fixtureProfile']==PR831_PROFILE and v['scope']==PR831_SCOPE,'mixed cohort/base/refusal/source context')
    data = CURRENT_DATA if current else PR831_DATA
    for name in (*data, 'allCurrentAfterimageCodeClosure', *cohort_extra_fields(v)):
        p=v[name];require(type(p)is dict and set(p)=={'path','bytes','sha256','mode'} and p['mode']=='100644' and type(p['path'])is str and not Path(p['path']).is_absolute() and '..'not in Path(p['path']).parts and type(p['bytes'])is int and 0<p['bytes']<=MAX_METADATA and type(p['sha256'])is str and re.fullmatch('[0-9a-f]{64}',p['sha256']),'UNBOUND/malformed cohort dependency: '+name)
        if name in data:require((p['bytes'],p['sha256'])==data[name],'different accepted Data: '+name)
        if name in cohort_extra_fields(v):require(p==CURRENT_EXTRA[name],'different current compiler bridge premise: '+name)
    return v

def pr831_admission_shape(v):
    require(type(v)is dict and set(v)=={'context','workflow','cohortContext'},'explicit successor invocation/service/cohort roles required');admission_shape({k:v[k]for k in ('context','workflow')})
    require(type(v['cohortContext'])is dict and set(v['cohortContext'])=={'path','bytes','sha256','mode'},'externally admitted cohort pin required');return v

def cohort_inputs(e,pin):
    v=cohort_shape(e.obj(pin))
    for name in ('baseTable','currentRefusalTable','currentReadableRaw',*PR831_DATA,*cohort_extra_fields(v)):e.read(v[name])
    c=e.obj(v['allCurrentAfterimageCodeClosure'])
    require(type(c)is dict and set(c)=={'schema','profile','code','bootstrap','fixtureCode','fixtureBootstrap','workflow','fixtureProfile'} and c['schema']=='fixed-pr831-afterimage-code-closure/v1' and c['profile']==PR831_PROFILE and c['fixtureProfile']==(CURRENT_FIXTURE_PROFILE if cohort_is_current(v) else dict(profile=PR831_PROFILE,roles=142,SHA256='485948bdbc7af2da75adc92c81a7e68c9ab1b03c064f54124c8506474869caaf')),'UNBOUND/different composed Code/fixture closure')
    entry=e.read(c['bootstrap']);nodes=ast.parse(entry).body
    pins=next(ast.literal_eval(n.value)for n in nodes if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='PINS'for t in n.targets))
    require(c['bootstrap']['path']=='.github/scripts/native_vector_entry.py' and c['workflow']['path']=='.github/workflows/build-compiler.yml' and type(c['code'])is dict and set(c['code'])==set(pins),'exact final closed entry roster required')
    for name,p in c['code'].items():
        require({k:p[k]for k in ('path','bytes','sha256')}==pins[name] and p['mode']=='100644','final entry/Code pins differ');e.read(p)
    fixture_entry=e.read(c['fixtureBootstrap']);fixture_nodes=ast.parse(fixture_entry).body
    fixture_pins=next(ast.literal_eval(n.value)for n in fixture_nodes if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='PINS'for t in n.targets))
    require(c['fixtureBootstrap']['path']=='.github/scripts/source430_native_entry.py' and type(c['fixtureCode'])is dict and set(c['fixtureCode'])==set(fixture_pins),'exact final fixture Code roster required')
    for name,p in c['fixtureCode'].items():
        require({k:p[k]for k in ('path','bytes','sha256')}==fixture_pins[name] and p['mode']=='100644','final fixture entry/Code differs');e.read(p)
    e.read(c['workflow'])
    import current_vector_refusals as r
    require(r.ROOT==e.root and r.TABLE==v['currentRefusalTable']['path'] and r.TABLE_SHA256==v['currentRefusalTable']['sha256'],'exact live refusal owner required');e.dependencies.update(r.inputs())
    marker=os.environ.get('COMPACT_CURRENT_READABLE_RAW_EPOCH');require(marker is None or marker==v['currentReadableRaw']['sha256'],'current RAW/context mismatch')
    return v,c

def cohort_authority(e,inputs,pin):
    # Provenance is joined to externally authenticated COMPLETED service pins.
    # The closed native caller actually executes GPGV; this is not a new signature verifier.
    require(inputs.get('profile')==PR831_PROFILE and inputs.get('cohortContext')==pin,'signed-input cohort differs from external invocation')
    key_pin=dict(path='.github/keys/ledger9-vector-source-signing.asc',bytes=1704,sha256='b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62',mode='100644')
    e.read(key_pin)
    v,c=cohort_inputs(e,pin);a=inputs.get('cohortAuthority');require(type(a)is dict and set(a)=={'subject','signature','verification'},'signed caller provenance required')
    s=e.obj(a['subject']);e.read(a['signature']);verified=a['verification']
    require(a['subject']['path']=='.github/vector-native-pr831-v1/delegation.json' and a['signature']['path']==a['subject']['path']+'.asc' and s.get('schema')=='root-delegated-native-vector-pr831-policy/v1' and s.get('profile')==PR831_PROFILE,'fixed sibling native policy required')
    require(type(verified)is dict and set(verified)=={'policySHA256','signatureSHA256','statusSHA256','verificationMethod','fingerprint','keySHA256'} and verified['policySHA256']==a['subject']['sha256'] and verified['signatureSHA256']==a['signature']['sha256'] and verified['verificationMethod']=='GPGV_EXACT_PINNED_PUBLIC_KEYRING' and verified['fingerprint']=='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844' and verified['keySHA256']=='b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62' and re.fullmatch('[0-9a-f]{64}',verified['statusSHA256']),'native GPGV provenance differs')
    plain=lambda p:{k:p[k]for k in ('path','bytes','sha256')}
    require(s.get('inputs',{}).get('cohortContext')==plain(pin) and s.get('bootstrap')==plain(c['bootstrap']) and s.get('workflow')==plain(c['workflow']) and s.get('caller')==plain(c['code']['.github/scripts/authorize_native_vector.py']) and s.get('code')=={n:plain(p)for n,p in c['code'].items()if n!='.github/scripts/authorize_native_vector.py'},'signed cohort/Code/bootstrap/workflow differ')
    # All cohort/key/subject/Code checks above must succeed before this finite
    # resource allowance exists. Never select it from a profile string alone.
    budget_pins=[key_pin,pin,*[v[name]for name in ('baseTable','currentRefusalTable','currentReadableRaw',*PR831_DATA,'allCurrentAfterimageCodeClosure',*cohort_extra_fields(v))],c['bootstrap'],*c['code'].values(),c['fixtureBootstrap'],*c['fixtureCode'].values(),a['subject'],a['signature']]
    partition={}
    for body_pin in budget_pins:
        name=body_pin['path']
        require(name not in partition or partition[name]==body_pin,'conflicting fixed cohort budget pin')
        partition[name]=dict(body_pin)
    require(len(partition)==51+len(cohort_extra_fields(v)) and all(e.pins.get(name)==p for name,p in partition.items()),f'complete already-authenticated fixed{51+len(cohort_extra_fields(v))} cohort budget required')
    require(e._pr831_cohort_budget is None or e._pr831_cohort_budget==partition,'fixed cohort budget rebound')
    e._pr831_cohort_budget=partition
    return v

def pr831_view_shape(v,sha,source69=PR831_SOURCE69):
    require(type(v)is dict and set(v)=={'schema','profile','baseTableSHA256','cohortContext','invocationAdmissionSHA256','slots'} and v['schema']==PR831_VIEW_SCHEMA and v['profile']==PR831_PROFILE and v['baseTableSHA256']==PR831_BASE['sha256'] and v['invocationAdmissionSHA256']==sha and type(v['slots'])is dict and set(v['slots'])==SLOTS and v['slots']['freshSource69Epoch']==source69,'exact successor view/epoch/invocation required');return v

def pr831_effective_data(base,view,cohort,sha):
    """Pure projection AFTER authentication; never authority by itself."""
    cohort_shape(cohort);pr831_view_shape(view,sha,cohort['currentCompilerSource69']);require(all(base['activation'][n]is None for n in SLOTS),'immutable unbound base required')
    v=json.loads(json.dumps(base));v['armState']=BOUND;v['activation'].update(view['slots']);v['activation']['currentRefusalTable']=cohort['currentRefusalTable']
    return v,digest(json.dumps(v,sort_keys=True,separators=(',',':')).encode())

def selected_effective_selection(base,*,root=ROOT,environment=None,qualify=True,fixed_profile=None):
    env=os.environ if environment is None else environment;marker=env.get('COMPACT_VECTOR_QUALIFICATION_PROFILE')
    if fixed_profile is None and marker is None:return effective_selection(base,root=root,environment=env,qualify=qualify)
    require(fixed_profile in (None,PR831_PROFILE) and marker==PR831_PROFILE,'explicit matching successor profile required')
    for name in ('VIEW','VIEW_SHA256','CONTEXT','CONTEXT_SHA256'):require(env.get('COMPACT_VECTOR_QUALIFICATION_'+name)is not None,'partial inherited successor selection')
    e=Evidence(root)
    def external(name,sha):
        p=Path(name);require(p.is_absolute()and p.is_relative_to(root),'invocation outside actual checkout');s=p.lstat();return e.obj(dict(path=p.relative_to(root).as_posix(),bytes=s.st_size,sha256=sha,mode='100'+format(stat.S_IMODE(s.st_mode),'03o')))
    sha=env['COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256'];admission=pr831_admission_shape(external(env['COMPACT_VECTOR_QUALIFICATION_CONTEXT'],sha))
    cohort,c=cohort_inputs(e,admission['cohortContext'])
    require(env.get('COMPACT_CURRENT_READABLE_RAW_EPOCH')in (None,cohort['currentReadableRaw']['sha256']),'mixed current RAW/profile environment')
    view=pr831_view_shape(external(env['COMPACT_VECTOR_QUALIFICATION_VIEW'],env['COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256']),sha,cohort['currentCompilerSource69'])
    require(view['cohortContext']==admission['cohortContext'],'view cannot choose its own authority');raw=e.read(PR831_BASE);require(decode(raw)==base,'actual immutable4ccb body required')
    e.read(base['activation']['currentRefusalTable'])  # Historical donor remains an additive dependency.
    inp=e.obj(admission['workflow']['inputs']);cohort_authority(e,inp,admission['cohortContext'])
    native_workflow(e,dict(source=c['workflow'],**admission['workflow']),admission['context'],inp['owners'],cohort['currentCompilerSource69'],inp['recipe'],admission=admission,fixed_profile=PR831_PROFILE)
    v,epoch=pr831_effective_data(base,view,cohort,sha);paths=validate_activation(v,root=root,admission=admission,fixed_profile=PR831_PROFILE)if qualify else set();e.final()
    return v,epoch,sorted(paths|{Path(root)/n for n in e.pins}|{Path(p)for p in e.dependencies})


def admission_shape(value):
    require(isinstance(value, dict) and set(value) == {"context", "workflow"},
            "explicit Root invocation context and service-pin map required")
    context(value["context"])
    require(isinstance(value["workflow"], dict) and set(value["workflow"]) == {"run", "jobs", "inputs"}
            and all(isinstance(p, dict) and set(p) == {"path", "bytes", "sha256", "mode"}
                    for p in value["workflow"].values()), "complete independent service-pin map required")
    return value


def invocation_context(environment=None, *, root=ROOT):
    environment = os.environ if environment is None else environment
    name = environment.get("COMPACT_VECTOR_QUALIFICATION_CONTEXT")
    sha = environment.get("COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256")
    require(name is not None and sha is not None, "independent pinned native qualification context required")
    path = Path(name)
    require(path.is_absolute() and path.is_relative_to(root), "qualification context must be under actual checkout")
    state = path.lstat()
    evidence = Evidence(root)
    value = evidence.obj(dict(path=path.relative_to(root).as_posix(), bytes=state.st_size, sha256=sha,
        mode="100" + format(stat.S_IMODE(state.st_mode), "03o")))
    (pr831_admission_shape if environment.get("COMPACT_VECTOR_QUALIFICATION_PROFILE")==PR831_PROFILE else admission_shape)(value)
    require(environment.get("COMPACT_VECTOR_QUALIFICATION_PROFILE")in (None,PR831_PROFILE),"unknown qualification profile")
    evidence.final()
    return value


def write_observation(request, role, output, *, root=ROOT, expected_context):
    """Exclusive concrete writer; missing finite roles remain explicit nulls."""
    require(not ({"schema", "qualified", "scope"} & set(request)), "writer owns schema/scope/qualification fields")
    value = dict(request, schema=SCHEMAS[role], qualified=False, scope=SCOPES[role])
    record_shape(value, role, expected_context)
    evidence = Evidence(root)
    pins = list(value["materials"].items()) if role == "producer" else [
        ("producer", value["producer"]), *value["owners"].items(), *value["workflow"].items()]
    for key, pin in pins:
        if pin is not None:
            evidence.read(pin, archive=key == "closureArchive")
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    require(len(raw) <= MAX_METADATA, "bounded qualification observation record required")
    output = Path(output)
    require(output.is_absolute() and output.parent.resolve(strict=True) == output.parent,
            "physical observation output parent required")
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(raw); stream.flush(); os.fchmod(fd, 0o444); os.fsync(fd)
    finally:
        os.close(fd)
    evidence.final()
    return value


def issue_pair(request, output, *, root=ROOT, expected_context, admission=None, admission_sha256=None,fixed_profile="d2"):
    """Issue two directly consumable records only after complete eligibility.

    Output is an absent directory under the fixed ignored runtime prefix. The qualified producer
    is serialized first, so the qualified legacy record pins its actual body;
    neither record hashes its own body, whole consumer head or selection table.
    Partial files remain failure evidence and are never reported as issuance.
    """
    fixed_profile=fixed_profile_value(fixed_profile)
    if fixed_profile==PR831_PROFILE:pr831_admission_shape(admission)
    require(set(request) == {"producer", "nativeLegacy"}, "exact producer/native-legacy issuance input roles required")
    evidence = Evidence(root)
    producer, legacy = (evidence.obj(request[k]) for k in ("producer", "nativeLegacy"))
    check_records(evidence, producer, legacy, expected_context, admission=admission,fixed_profile=fixed_profile)
    require(output is not None, "exclusive issued record directory required")
    output = Path(output)
    require(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
            and output.is_relative_to(Path(root) / RUNTIME_PREFIX), "fixed ignored runtime issuance directory required")
    os.mkdir(output, 0o700)
    producer = dict(producer, qualified=True)
    producer_path = output / "producer.json"
    write_packet(producer, producer_path)
    raw = producer_path.read_bytes()
    pin = dict(path=producer_path.relative_to(root).as_posix(), bytes=len(raw), sha256=digest(raw), mode="100444")
    legacy = dict(legacy, qualified=True, producer=pin)
    write_packet(legacy, output / "native-legacy.json")
    # Revalidate both final records against the same actual materials/outcomes.
    check_records(Evidence(root), producer, legacy, expected_context, qualified=True, admission=admission,fixed_profile=fixed_profile)
    require(isinstance(admission_sha256, str) and re.fullmatch("[0-9a-f]{64}", admission_sha256),
            "independent parent invocation admission SHA required")
    import current_vector_family_sources as family
    base = family._rows()
    require(all(base["activation"][name] is None for name in SLOTS), "immutable unbound base required")
    legacy_path = output / "native-legacy.json"; raw = legacy_path.read_bytes()
    legacy_pin = dict(path=legacy_path.relative_to(root).as_posix(), bytes=len(raw), sha256=digest(raw), mode="100444")
    view = dict(schema=VIEW_SCHEMA, baseTableSHA256=family.TABLE_SHA256,
        invocationAdmissionSHA256=admission_sha256, slots=dict(freshProducerDescriptor=pin,
        freshSource69Epoch=producer["source69SHA256"], nativeLegacyWorkflowBinding=legacy_pin))
    if fixed_profile==PR831_PROFILE:
        cohort, _ = cohort_inputs(evidence,admission["cohortContext"])
        require(producer["source69SHA256"]==cohort['currentCompilerSource69'],"successor issued source epoch differs")
        view.update(schema=PR831_VIEW_SCHEMA,profile=PR831_PROFILE,cohortContext=admission["cohortContext"])
        pr831_view_shape(view,admission_sha256,cohort['currentCompilerSource69'])
    write_packet(view, output / "activation-view.json")
    evidence.final()
    return producer, legacy, view


def write_packet(value, output):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    require(len(raw) <= MAX_METADATA, "bounded qualification packet required")
    output = Path(output)
    require(output.is_absolute() and output.parent.resolve(strict=True) == output.parent,
            "physical packet output parent required")
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(raw); stream.flush(); os.fchmod(fd, 0o444); os.fsync(fd)
    finally:
        os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("record", "issue", "check"))
    parser.add_argument("--fixed-profile",choices=("d2",PR831_PROFILE),default="d2")
    parser.add_argument("--role", choices=tuple(SCHEMAS))
    parser.add_argument("--request", type=Path)
    parser.add_argument("--request-sha256")
    parser.add_argument("--context", type=Path)
    parser.add_argument("--context-sha256")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--table-sha256")
    parser.add_argument("--view", type=Path)
    parser.add_argument("--view-sha256")
    args = parser.parse_args(argv)
    require(os.environ.get("COMPACT_VECTOR_QUALIFICATION_PROFILE")in ((None,PR831_PROFILE)if args.fixed_profile==PR831_PROFILE else(None,)),"inherited profile requires explicit matching CLI opt-in")
    require(args.context is not None and args.context_sha256 is not None, "independent pinned invocation context required")
    e = Evidence(ROOT)
    def external(path, sha):
        require(path.is_absolute() and path.is_relative_to(ROOT), "invocation metadata must be under actual checkout")
        s = path.lstat()
        return e.obj(dict(path=path.relative_to(ROOT).as_posix(), bytes=s.st_size, sha256=sha,
                          mode="100" + format(stat.S_IMODE(s.st_mode), "03o")))
    invocation = external(args.context, args.context_sha256)
    expected = context(invocation) if args.mode == "record" else (pr831_admission_shape if args.fixed_profile==PR831_PROFILE else admission_shape)(invocation)["context"]
    if args.mode == "check":
        import current_vector_family_sources as family
        base = external(ROOT / TABLE, args.table_sha256)
        require(base == family._rows(), "verified immutable base table required")
        require(args.view is not None and args.view_sha256 is not None, "explicit pinned activation view required")
        environment = dict(COMPACT_VECTOR_QUALIFICATION_CONTEXT=str(args.context),
            COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256=args.context_sha256,
            COMPACT_VECTOR_QUALIFICATION_VIEW=str(args.view), COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256=args.view_sha256)
        if args.fixed_profile==PR831_PROFILE:environment["COMPACT_VECTOR_QUALIFICATION_PROFILE"]=PR831_PROFILE
        data, epoch, paths = selected_effective_selection(base, environment=environment,fixed_profile=PR831_PROFILE if args.fixed_profile==PR831_PROFILE else None)
        e.final()
        print(json.dumps(dict(data=data, epoch=epoch, dependencies=[str(p) for p in paths])))
        return
    else:
        require(args.request is not None and args.request_sha256 is not None, "pinned request required")
        request = external(args.request, args.request_sha256)
        if args.mode == "record":
            require(args.role is not None and args.output is not None, "fixed record role and exclusive output required")
            write_observation(request, args.role, args.output, expected_context=expected)
        else:
            issue_pair(request, args.output, expected_context=expected, admission=invocation, admission_sha256=args.context_sha256,fixed_profile=args.fixed_profile)
    e.final()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
