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
"""Finite proof admission controls. No fake qualified/native-positive fixture."""
import ast
import copy
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import current_vector_qualification as q
import current_vector_family_sources as family


CONTEXT = dict(repository="betsudo/compact", source_sha="1" * 40, system="x86_64-linux",
               run_id="1", run_attempt="1", producer_attempt="1", artifact_id="1")
EPOCH = "430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8"
PR831_WORKFLOW = gzip.decompress((q.ROOT /
    'tools/compact-rust-backend/tests/pr841-workflow-draft/pr831-build-compiler.yml.gz').read_bytes())


def pin(root, path):
    body = path.read_bytes()
    return dict(path=path.relative_to(root).as_posix(), bytes=len(body), sha256=q.digest(body),
                mode="100" + format(path.stat().st_mode & 0o777, "03o"))


def request(role):
    value = dict(context=dict(CONTEXT), source69SHA256=EPOCH)
    if role == "producer":
        value["materials"] = dict.fromkeys(q.MATERIALS)
    else:
        value.update(producer=None, owners=dict.fromkeys(("product", "literal")),
                     workflow=dict.fromkeys(("source", "run", "jobs", "inputs")))
    return value


class QualificationTests(unittest.TestCase):
    def test_producer_capture_preserves_all_source69_git_modes(self):
        import current_emission_derived_gate as gate
        producer = next(node for node in ast.parse(Path(q.__file__).read_bytes()).body
                        if isinstance(node, ast.FunctionDef) and node.name == "producer_material")
        capture = next(node for node in producer.body
                       if isinstance(node, ast.FunctionDef) and node.name == "capture")
        paths = sorted(gate.safe.COMPILER_PATHS)
        modes = {}
        for row in subprocess.run(["git", "ls-tree", "HEAD", "--", *paths], cwd=q.ROOT,
                                  check=True, stdout=subprocess.PIPE).stdout.decode().splitlines():
            metadata, name = row.split("\t", 1)
            modes[name] = metadata.split()[0]
        self.assertEqual(set(modes), set(paths))
        self.assertEqual({name for name, mode in modes.items() if mode == "100755"},
                         {"compiler/compactc.ss", "compiler/export-keywords.ss", "compiler/fixup-compact.ss",
                          "compiler/format-compact.ss", "compiler/go", "compiler/update-test.ss",
                          "srcMaps/test-vlq.ss", "srcMaps/test.sh"})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name in paths:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((q.ROOT / name).read_bytes())
                target.chmod(int(modes[name], 8) & 0o777)
            evidence = q.Evidence(root)
            namespace = dict(evidence=evidence, gate=gate, decode=q.decode)
            exec(compile(ast.Module(body=[capture], type_ignores=[]), str(q.__file__), "exec"), namespace)
            def source_pin(name):
                return {key: value for key, value in pin(root, root / name).items() if key != "mode"}
            pins = {name: source_pin(name) for name in paths}
            for name in paths:
                self.assertEqual(namespace["capture"](pins[name], keep=False), b"")
            self.assertEqual(set(evidence.pins), set(paths))
            self.assertEqual({name: row["mode"] for name, row in evidence.pins.items()}, modes)
            evidence.final()
            wrong_modes = [(name, 0o644) for name, mode in modes.items() if mode == "100755"]
            wrong_modes.append(("compiler/analysis-passes.ss", 0o755))
            for name, wrong_mode in wrong_modes:
                with self.subTest(path=name, wrong_mode=wrong_mode):
                    (root / name).chmod(wrong_mode)
                    namespace["evidence"] = q.Evidence(root)
                    with self.assertRaisesRegex(ValueError, "ordinary single-link exact-mode"):
                        namespace["capture"](pins[name], keep=False)
                    (root / name).chmod(int(modes[name], 8) & 0o777)

    def test_native_service_run_events_keep_exact_execution_head(self):
        path = ".github/workflows/build-compiler.yml"
        original = dict(id=CONTEXT["run_id"], run_attempt=CONTEXT["run_attempt"],
                        head_sha=CONTEXT["source_sha"], path=path,
                        event="workflow_dispatch", status="in_progress")
        for event in ("schedule", "workflow_dispatch"):
            run = dict(original, event=event)
            q.workflow_run_identity(run, CONTEXT, path, root=q.ROOT)
            q.workflow_run_identity(dict(run, status="completed", conclusion="success"), CONTEXT, path, root=q.ROOT)
        for update in (dict(event="push"), dict(event="pull_request_target"),
                       dict(head_sha="0" * 40), dict(run_attempt="0"),
                       dict(path="another-workflow.yml"), dict(status="queued"),
                       dict(status="completed", conclusion="failure"),
                       dict(status="completed", conclusion="skipped")):
            with self.assertRaises(ValueError):
                q.workflow_run_identity(dict(original, **update), CONTEXT, path, root=q.ROOT)
        head, base = "1" * 40, "2" * 40
        run = dict(original, event="pull_request", head_sha=head,
                   pull_requests=[dict(head=dict(sha=head), base=dict(sha=base))])
        def commit(parents):
            return ("tree " + "0" * 40 + "\n" + "".join("parent " + p + "\n" for p in parents)
                    + "\nUnit message\nparent " + head + "\n").encode()
        with patch.object(q.subprocess, "run", return_value=type("Parents", (), {"stdout":commit([base, head])})()):
            self.assertEqual(q.workflow_run_identity(run, CONTEXT, path, root=q.ROOT), head)
            for update in (dict(head_sha=base), dict(pull_requests=[]),
                           dict(pull_requests=run["pull_requests"] * 2)):
                with self.assertRaises(ValueError):
                    q.workflow_run_identity(dict(run, **update), CONTEXT, path, root=q.ROOT)
        for parents in ([head], [head, base], [base, "3" * 40], [base, head, "3" * 40]):
            with patch.object(q.subprocess, "run", return_value=type("Parents", (), {"stdout":commit(parents)})()), \
                 self.assertRaisesRegex(ValueError, "execution merge parents"):
                q.workflow_run_identity(run, CONTEXT, path, root=q.ROOT)

    def test_native_service_pr_binding_reads_real_shallow_commit_headers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = dict(q.os.environ, GIT_AUTHOR_NAME="Unit", GIT_AUTHOR_EMAIL="unit@example.invalid",
                               GIT_COMMITTER_NAME="Unit", GIT_COMMITTER_EMAIL="unit@example.invalid")
            def git(*args, body=b""):
                return subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=root,
                    env=environment, input=body, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
            git("init", "-q")
            tree = git("mktree").decode().strip()
            base = git("commit-tree", tree, body=b"Unit base\n").decode().strip()
            head = git("commit-tree", tree, "-p", base, body=b"Unit head\n").decode().strip()
            merge = git("commit-tree", tree, "-p", base, "-p", head, body=b"Unit merge\n").decode().strip()
            git("update-ref", "refs/heads/unit", merge)
            (root/".git/shallow").write_text(merge + "\n")
            self.assertEqual(git("show", "-s", "--format=%P", merge).strip(), b"")
            context = dict(CONTEXT, source_sha=merge)
            path = ".github/workflows/build-compiler.yml"
            run = dict(id=context["run_id"], run_attempt=context["run_attempt"], head_sha=head,
                       path=path, event="pull_request", status="in_progress",
                       pull_requests=[dict(head=dict(sha=head), base=dict(sha=base))])
            self.assertEqual(q.workflow_run_identity(run, context, path, root=root), head)

    def test_real_private_arm_binding_is_never_a_qualification_record(self):
        value = json.loads((q.ROOT / q.PREFIX / "legacy-harness/fresh-owner-binding.json").read_bytes())
        self.assertEqual(value["toolSource"]["source69"], EPOCH)
        self.assertEqual(value["separatedContext"]["retainedToolPlatform"]["machine"], "aarch64")
        for role in q.SCHEMAS:
            with self.assertRaisesRegex(ValueError, "record contract"):
                q.record_shape(value, role, CONTEXT)

    def _metadata_activation_with_real_private_binding(self):
        # Incomplete shape-only records must always refuse native qualification.
        # The real archived binding and protected current refusal epoch exercise
        # their production metadata boundary before the missing owner evidence.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        data = family._rows()
        private = root / data["activation"]["privateLegacyOwnerBinding"]["path"]
        private.parent.mkdir(parents=True)
        private.write_bytes((q.ROOT / private.relative_to(root)).read_bytes())
        private.chmod(0o644)
        refusal = json.loads((q.ROOT / data["activation"]["currentRefusalTable"]["path"]).read_bytes())
        fresh = refusal["qualification"]["source69SHA256"]
        self.assertNotEqual(fresh, EPOCH)
        for name in q.VALIDATOR_CODE:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((q.ROOT / name).read_bytes())
            path.chmod(0o644)
        producer = root / "producer.json"
        pv = dict(request("producer"), schema=q.SCHEMAS["producer"], qualified=True,
                  scope=q.SCOPES["producer"], source69SHA256=fresh)
        producer.write_text(json.dumps(pv)); producer.chmod(0o644)
        legacy = root / "native-legacy.json"
        lv = dict(request("native-legacy"), schema=q.SCHEMAS["native-legacy"], qualified=True,
                  scope=q.SCOPES["native-legacy"], source69SHA256=fresh, producer=pin(root, producer))
        legacy.write_text(json.dumps(lv)); legacy.chmod(0o644)
        data["activation"].update(freshProducerDescriptor=pin(root, producer),
            freshSource69Epoch=fresh, nativeLegacyWorkflowBinding=pin(root, legacy))
        service = root / "unqualified-service.json"
        service.write_text("{}"); service.chmod(0o644)
        admission = dict(context=CONTEXT, workflow=dict.fromkeys(("run", "jobs", "inputs"), pin(root, service)))
        return root, data, admission, producer, legacy, private, fresh

    def test_real_private_tool_epoch_and_current_activation_reach_native_data_refusal(self):
        root, data, admission, _, _, private, fresh = self._metadata_activation_with_real_private_binding()
        raw = private.read_bytes()
        self.assertEqual(len(raw), 7043)
        self.assertEqual(q.digest(raw), "daf70347612b4e8b860912baa5ac2cc3fa4fabac17fbfbabbe061ad09acbad12")
        self.assertEqual(json.loads(raw)["toolSource"]["source69"], EPOCH)
        self.assertIs(json.loads(raw)["toolSource"]["source69Issued"], False)
        self.assertEqual(data["activation"]["freshSource69Epoch"], fresh)
        with self.assertRaisesRegex(ValueError, "both genuine original owner receipts required"):
            q.validate_activation(data, root=root, admission=admission)

    def test_private_tool_retag_and_issuance_refuse_at_production_boundary(self):
        for change in ("current-epoch", "wrong-epoch", "issued", "schema", "status"):
            with self.subTest(change=change):
                root, data, admission, _, _, private, fresh = self._metadata_activation_with_real_private_binding()
                value = json.loads(private.read_bytes())
                if change == "current-epoch": value["toolSource"]["source69"] = fresh
                elif change == "wrong-epoch": value["toolSource"]["source69"] = "0" * 64
                elif change == "issued": value["toolSource"]["source69Issued"] = True
                elif change == "schema": value["schema"] = "another-binding"
                else: value["status"] = "qualified"
                private.write_text(json.dumps(value))
                # Direct-validator negative control: even a matching declared
                # body pin cannot turn a retagged archive into a historical role.
                data["activation"]["privateLegacyOwnerBinding"] = pin(root, private)
                with self.assertRaisesRegex(ValueError, "historical private tool component"):
                    q.validate_activation(data, root=root, admission=admission)

    def test_fixed_private_whole_body_and_pin_still_refuse_drift(self):
        for change in ("body", "pin"):
            with self.subTest(change=change):
                root, data, admission, _, _, private, _ = self._metadata_activation_with_real_private_binding()
                if change == "body": private.write_bytes(private.read_bytes() + b"\n")
                else: data["activation"]["privateLegacyOwnerBinding"]["sha256"] = "0" * 64
                with self.assertRaisesRegex(ValueError, "qualification body"):
                    q.validate_activation(data, root=root, admission=admission)

    def test_fresh_activation_and_legacy_epoch_guards_remain_independent(self):
        for change in ("activation", "legacy", "producer-context", "unqualified"):
            with self.subTest(change=change):
                root, data, admission, producer, legacy, _, _ = self._metadata_activation_with_real_private_binding()
                if change == "activation":
                    data["activation"]["freshSource69Epoch"] = "0" * 64
                    message = "activation/producer source69 differs"
                elif change == "legacy":
                    value = json.loads(legacy.read_bytes()); value["source69SHA256"] = "0" * 64
                    legacy.write_text(json.dumps(value))
                    data["activation"]["nativeLegacyWorkflowBinding"] = pin(root, legacy)
                    message = "producer/legacy source roles differ"
                else:
                    value = json.loads(producer.read_bytes())
                    if change == "producer-context":
                        value["context"]["source_sha"] = "0" * 40
                        message = "independent record/run context differs"
                    else:
                        value["qualified"] = False
                        message = "record qualification state"
                    producer.write_text(json.dumps(value))
                    data["activation"]["freshProducerDescriptor"] = pin(root, producer)
                with self.assertRaisesRegex(ValueError, message):
                    q.validate_activation(data, root=root, admission=admission)

    def test_concrete_observation_writer_is_unqualified_exclusive_and_live(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            body = root / "actual-binding.json"
            body.write_bytes((q.ROOT / q.PREFIX / "legacy-harness/fresh-owner-binding.json").read_bytes())
            value = request("producer"); value["materials"]["recipe"] = pin(root, body)
            output = root / "observed.json"
            observed = q.write_observation(value, "producer", output, root=root, expected_context=CONTEXT)
            self.assertIs(observed["qualified"], False)
            with self.assertRaisesRegex(ValueError, "qualification state"):
                q.record_shape(observed, "producer", CONTEXT, qualified=True)
            self.assertEqual(output.stat().st_mode & 0o777, 0o444)
            self.assertEqual(json.loads(output.read_bytes()), observed)
            with self.assertRaises(FileExistsError):
                q.write_observation(value, "producer", output, root=root, expected_context=CONTEXT)
            body.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "body differs"):
                q.write_observation(value, "producer", root/"refused.json", root=root, expected_context=CONTEXT)
            self.assertFalse((root/"refused.json").exists())

    def test_record_contracts_reject_wrong_roles_epoch_and_run(self):
        for role in q.SCHEMAS:
            value = dict(request(role), schema=q.SCHEMAS[role], qualified=False, scope=q.SCOPES[role])
            q.record_shape(value, role, CONTEXT)  # Shape only, never eligibility.
            mutations = [lambda d:d.update(schema="other"), lambda d:d.update(qualified=True),
                         lambda d:d.update(source69SHA256="f70b2ce4652196a824c1e552147b02a7e99ba84631dd85d5a38323c5b00c3c7c"),
                         lambda d:d["context"].update(run_id="2"), lambda d:d.update(extra=True)]
            for mutate in mutations:
                bad = copy.deepcopy(value); mutate(bad)
                with self.assertRaises(ValueError):
                    q.record_shape(bad, role, CONTEXT)

    def test_live_pin_alias_mode_body_and_final_barriers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve(); path = root/"raw.json"; path.write_bytes(b"{}")
            evidence = q.Evidence(root); original = pin(root,path); evidence.obj(original)
            path.write_bytes(b"[]")
            with self.assertRaisesRegex(ValueError, "body differs"):
                evidence.final()
            path.write_bytes(b"{}"); path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "exact-mode"):
                q.Evidence(root).read(original)
            path.chmod(0o644); alias = root/"alias"; alias.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "ordinary"):
                q.Evidence(root).read(dict(original,path="alias"))
            with self.assertRaisesRegex(ValueError, "canonical"):
                q.Evidence(root).read(dict(original,path="../raw.json"))
            with self.assertRaisesRegex(ValueError, "duplicate"):
                q.decode(b'{"schema":1,"schema":2}')

    def test_actual_workflow_requires_native_legacy_and_external_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve(); path=root/".github/workflows/build-compiler.yml"
            path.parent.mkdir(parents=True); path.write_bytes(PR831_WORKFLOW)
            rolepin = pin(root,path)
            with patch.object(q.subprocess,"run",return_value=type("GitBody",(),{"stdout":path.read_bytes()})()), \
                 self.assertRaisesRegex(ValueError, "externally authenticated run/jobs/input pins required"):
                q.native_workflow(q.Evidence(root),dict.fromkeys(("source","run","jobs","inputs"),rolepin),
                                  CONTEXT, {}, EPOCH, rolepin)

    def test_native_step_always_is_allowed_but_job_conditional_refuses(self):
        workflow=PR831_WORKFLOW
        self.assertIn(b'        if: always()',workflow.split(b'  current-vector-native-legacy:\n',1)[1].split(b'  component-vector-proof:\n',1)[0])
        conditional=workflow.replace(b'  current-vector-native-legacy:\n',b'  current-vector-native-legacy:\n    if: ${{ success() }}\n',1)
        with tempfile.TemporaryDirectory()as directory:
            root=Path(directory).resolve();path=root/'.github/workflows/build-compiler.yml';path.parent.mkdir(parents=True);path.write_bytes(conditional);rolepin=pin(root,path)
            with patch.object(q.subprocess,'run',return_value=type('GitBody',(),dict(stdout=conditional))()),self.assertRaisesRegex(ValueError,'native job must require'):
                q.native_workflow(q.Evidence(root),dict.fromkeys(('source','run','jobs','inputs'),rolepin),CONTEXT,{},EPOCH,rolepin)

    def test_pr841_successor_workflow_cannot_inherit_old_pr831_issuer(self):
        workflow=(q.ROOT/'.github/workflows/build-compiler.yml').read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();path=root/'.github/workflows/build-compiler.yml'
            path.parent.mkdir(parents=True);path.write_bytes(workflow);rolepin=pin(root,path)
            with patch.object(q.subprocess,'run',return_value=type('GitBody',(),dict(stdout=workflow))()),self.assertRaisesRegex(ValueError,'proof job must issue'):
                q.native_workflow(q.Evidence(root),dict.fromkeys(('source','run','jobs','inputs'),rolepin),CONTEXT,{},EPOCH,rolepin)

    def test_issuer_missing_native_data_refuses_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve(); producer=root/"producer.json"; legacy=root/"legacy.json"
            pv=dict(request("producer"),schema=q.SCHEMAS["producer"],qualified=False,scope=q.SCOPES["producer"])
            producer.write_text(json.dumps(pv))
            lv=dict(request("native-legacy"),schema=q.SCHEMAS["native-legacy"],qualified=False,scope=q.SCOPES["native-legacy"])
            lv["producer"]=pin(root,producer);legacy.write_text(json.dumps(lv))
            output=root/"issued"
            with self.assertRaisesRegex(ValueError,"both genuine original"):
                q.issue_pair(dict(producer=pin(root,producer),nativeLegacy=pin(root,legacy)),output,
                             root=root,expected_context=CONTEXT)
            self.assertFalse(output.exists())

    def test_external_admission_and_dirty_workflow_are_refusals(self):
        for value in ({}, {"context":CONTEXT,"workflow":{}},
                      {"context":dict(CONTEXT,run_attempt="0"),"workflow":{}}):
            with self.assertRaises(ValueError):
                q.admission_shape(value)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve(); path=root/".github/workflows/build-compiler.yml"
            path.parent.mkdir(parents=True);path.write_bytes(b"dirty workflow\n")
            rolepin=pin(root,path)
            with patch.object(q.subprocess,"run",return_value=type("GitBody",(),{"stdout":b"committed workflow\n"})()), \
                 self.assertRaisesRegex(ValueError,"execution-head Git body"):
                q.native_workflow(q.Evidence(root),dict.fromkeys(("source","run","jobs","inputs"),rolepin),
                                  CONTEXT,{},EPOCH,rolepin)

    def test_no_self_authentication_and_default_nulls_stay_closed(self):
        self.assertEqual([family._rows()["activation"][k] for k in
            ("freshProducerDescriptor","freshSource69Epoch","nativeLegacyWorkflowBinding")],[None]*3)
        with self.assertRaisesRegex(ValueError,"unbound"):
            family._armed()
        with self.assertRaisesRegex(ValueError,"pinned native qualification context"):
            q.invocation_context(environment={})
        process=subprocess.run([sys.executable,"-B",str(Path(q.__file__)),"issue"],capture_output=True,text=True)
        self.assertEqual(process.returncode,2)
        self.assertIn("pinned invocation context",process.stderr)
        self.assertEqual(process.stdout,"")

    def test_runtime_view_has_no_input_hash_cycle_and_refuses_unqualified(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve(); base=family._rows()
            table=root/q.TABLE;table.parent.mkdir(parents=True);table.write_bytes(family.TABLE.read_bytes())
            original_base=table.read_bytes();original_helper=Path(family.__file__).read_bytes()
            body=root/"service.json";body.write_bytes(b"{}")
            admission=dict(context=CONTEXT,workflow=dict.fromkeys(("run","jobs","inputs"),pin(root,body)))
            authority=root/"invocation.json";authority.write_text(json.dumps(admission))
            producer=root/"producer.json"
            q.write_observation(request("producer"),"producer",producer,root=root,expected_context=CONTEXT)
            lv=request("native-legacy");lv["producer"]=pin(root,producer)
            legacy=root/"native-legacy.json";q.write_observation(lv,"native-legacy",legacy,root=root,expected_context=CONTEXT)
            view=dict(schema=q.VIEW_SCHEMA,baseTableSHA256=family.TABLE_SHA256,
                invocationAdmissionSHA256=q.digest(authority.read_bytes()),slots=dict(freshProducerDescriptor=pin(root,producer),
                freshSource69Epoch=EPOCH,nativeLegacyWorkflowBinding=pin(root,legacy)))
            path=root/"activation-view.json";path.write_text(json.dumps(view))
            env=dict(COMPACT_VECTOR_QUALIFICATION_VIEW=str(path),COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256=q.digest(path.read_bytes()),
                COMPACT_VECTOR_QUALIFICATION_CONTEXT=str(authority),COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256=q.digest(authority.read_bytes()))
            data,epoch,dependencies=q.effective_selection(base,root=root,environment=env,qualify=False)
            self.assertEqual(data["armState"],q.BOUND)
            expected=copy.deepcopy(base);expected["armState"]=q.BOUND;expected["activation"].update(view["slots"])
            self.assertEqual(data,expected);self.assertEqual(epoch,q.digest(json.dumps(expected,sort_keys=True,separators=(",",":")).encode()))
            self.assertIn(path,dependencies);self.assertIn(authority,dependencies)
            self.assertEqual(table.read_bytes(),original_base);self.assertEqual(Path(family.__file__).read_bytes(),original_helper)
            self.assertEqual([base["activation"][name] for name in q.SLOTS],[None]*3)
            with self.assertRaisesRegex(ValueError,"qualification state"):
                q.effective_selection(base,root=root,environment=env)
            view["invocationAdmissionSHA256"]="0"*64;path.write_text(json.dumps(view));env["COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256"]=q.digest(path.read_bytes())
            with self.assertRaisesRegex(ValueError,"independent parent"):
                q.effective_selection(base,root=root,environment=env,qualify=False)
            self.assertNotIn("activation-view.json",(q.ROOT/"tools/compact-rust-backend/check_stateful_product_vector_widening.py").read_text())

    def test_fixed_historical_authority_and_independent_control_domains(self):
        rows=[dict(path=name,bytes=0,sha256="0"*64) for name in sorted(__import__("current_artifact_gate").COMPILER_PATHS)]
        with self.assertRaisesRegex(ValueError,"fixed d9a Git authority"):
            q.historical_rows(dict(commit=__import__("current_emission_derived_gate").RUST,rows=rows))
        for role,expected in (("product",(10,4,7,9)),("literal",(6,2,7,7))):
            _,_,_,failures,mutants,refusals,ir=q.owner_laws(q.ROOT,role)
            self.assertEqual(tuple(map(len,(failures,mutants,refusals,ir))),expected)
            invalid=dict(compile_fail={"not_an_original_control":[]},source_mutations=mutants,
                         source_refusals=refusals,malformed_ir_refusals=ir)
            with self.assertRaisesRegex(ValueError,"exact original compile_fail"):
                q.owner_commands(invalid,role,q.ROOT)

    def test_rust_profile_command_executes_actual_validator_boundary(self):
        import os
        # Compile only the actual std-only constructor and complete child call.
        # No context is fabricated: successful forwarding must still refuse the
        # absent UNISSUED input, never claim native admission or SDK success.
        build = Path(__file__).absolute().parents[2] / "tools/compact-rust-proof-smoke/build.rs"
        text = build.read_text()
        start = text.index("    fn vector_qualification_command(")
        end = text.index('    assert!(', start)
        production = text[start:end]
        split = production.index('    let profile = ')
        helper, call = production[:split], production[split:]
        prefix = r'''use std::path::PathBuf;
fn main() {
 let root=PathBuf::from(std::env::args_os().nth(1).unwrap());
 let validator=root.join("tools/compact-rust-backend/current_vector_qualification.py");
 let context=root.join("target/UNISSUED-vector-profile-boundary.json");
 let view=root.join("target/UNISSUED-vector-view.json");
 let context_sha="0".repeat(64); let view_sha="0".repeat(64); let base_epoch="0".repeat(64);
'''
        preview = r'''let preview=vector_qualification_command(&validator,std::env::var_os("COMPACT_VECTOR_QUALIFICATION_PROFILE").as_deref());
 println!("ACTUAL_ARGV={:?}",preview.get_args().collect::<Vec<_>>());
'''
        suffix = r'''println!("CHILD_STATUS={}",result.status);
 print!("{}",String::from_utf8_lossy(&result.stderr));
 assert!(!result.status.success(),"unissued context must never grant admission");
}
'''
        self.assertFalse((q.ROOT/"target/UNISSUED-vector-profile-boundary.json").exists())
        with tempfile.TemporaryDirectory(prefix="vector-profile-command-") as directory:
            root=Path(directory);src=root/"boundary.rs";binary=root/"boundary"
            src.write_text(prefix+helper+preview+call+suffix)
            built=subprocess.run(["rustc","--edition=2021",str(src),"-o",str(binary)],capture_output=True,text=True,timeout=30)
            self.assertEqual(built.returncode,0,built.stderr)
            clean=dict(os.environ);clean.pop("COMPACT_VECTOR_QUALIFICATION_PROFILE",None)
            for value in (None,"pr831-cohort-v1","","unknown"):
                with self.subTest(profile=value):
                    env=dict(clean)
                    if value is not None:env["COMPACT_VECTOR_QUALIFICATION_PROFILE"]=value
                    result=subprocess.run([str(binary),str(q.ROOT)],env=env,capture_output=True,text=True,timeout=20)
                    self.assertIn("cargo::rerun-if-env-changed=COMPACT_VECTOR_QUALIFICATION_PROFILE",result.stdout)
                    if value in (None,"pr831-cohort-v1"):
                        self.assertEqual(result.returncode,0,result.stderr)
                        self.assertIn("CHILD_STATUS=",result.stdout)
                        self.assertIn("UNISSUED-vector-profile-boundary.json",result.stdout)
                        self.assertNotIn("inherited profile requires",result.stdout)
                        argv=next(x for x in result.stdout.splitlines()if x.startswith("ACTUAL_ARGV="))
                        self.assertEqual('--fixed-profile' in argv,value is not None)
                    else:
                        self.assertNotEqual(result.returncode,0)
                        self.assertNotIn("CHILD_STATUS=",result.stdout)
            if os.name=="posix":
                env={os.fsencode(k):os.fsencode(v)for k,v in clean.items()};env[b"COMPACT_VECTOR_QUALIFICATION_PROFILE"]=b"\xff"
                result=subprocess.run([str(binary),str(q.ROOT)],env=env,capture_output=True,timeout=20)
                self.assertNotEqual(result.returncode,0);self.assertNotIn(b"CHILD_STATUS=",result.stdout)
            # The real CLI still refuses inherited-only and mixed authority.
            for marker,cli in (("pr831-cohort-v1",[]),("unknown",["--fixed-profile","pr831-cohort-v1"]),("pr831-cohort-v1",["--fixed-profile","d2"])):
                result=subprocess.run([sys.executable,"-E","-s","-B",str(Path(q.__file__)),"check",*cli],env=dict(clean,COMPACT_VECTOR_QUALIFICATION_PROFILE=marker),capture_output=True,text=True,timeout=20)
                self.assertNotEqual(result.returncode,0);self.assertIn("inherited profile requires explicit matching CLI opt-in",result.stderr)

    def test_rust_refusal_path_assertion_matches_real_profile_tables(self):
        import os
        build = Path(__file__).absolute().parents[2] / "tools/compact-rust-proof-smoke/build.rs"
        text = build.read_text()
        bridge = text[text.index("mod vector_refusal_bridge {"):]
        start = bridge.index("    pub(super) fn table_path(")
        end = bridge.index("    pub(super) fn read(", start)
        # Compile the production pure selector, retaining its exact body. Only
        # module visibility changes for this standalone std-only test program.
        helper = bridge[start:end].replace("pub(super) fn table_path", "fn table_path", 1)
        constants = "\n".join(next(line for line in bridge.splitlines()
            if line.startswith("    const " + name + ":")) for name in ("PREFIX", "OLD_SOURCE", "CURRENT_SOURCE"))
        base_body = family.TABLE.read_bytes()
        self.assertEqual(q.digest(base_body), family.TABLE_SHA256)
        historical = json.loads(base_body)["activation"]["currentRefusalTable"]
        current = dict(q.PR831_REFUSAL)
        successor = dict(q.CURRENT_REFUSAL)
        for pin in (historical, current, successor):
            path = q.ROOT / pin["path"]
            body = path.read_bytes()
            self.assertEqual((len(body), q.digest(body)), (pin["bytes"], pin["sha256"]))
            self.assertEqual("100" + format(path.stat().st_mode & 0o777, "03o"), pin["mode"])
        prefix = r'''use std::{ffi::OsStr, path::PathBuf};
'''
        main = r'''
fn main() {
 let root=PathBuf::from(std::env::args_os().nth(1).unwrap());
 let refusal_path=root.join(std::env::args_os().nth(2).unwrap());
 let source=std::env::args().nth(3).unwrap();
 let profile=std::env::var_os("COMPACT_VECTOR_QUALIFICATION_PROFILE");
 assert_eq!(refusal_path,root.join(table_path(profile.as_deref(),&source)));
'''
        suffix = r''' println!("PATH_ASSERTION_ONLY_NO_QUALIFICATION");
}
'''
        source = prefix + constants + "\n" + helper + main + suffix
        with tempfile.TemporaryDirectory(prefix="vector-refusal-path-") as directory:
            directory = Path(directory)
            rust = directory / "boundary.rs"
            binary = directory / "boundary"
            rust.write_text(source)
            built = subprocess.run(["rustc", "--edition=2021", str(rust), "-o", str(binary)],
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(built.returncode, 0, built.stderr)
            clean = dict(os.environ)
            clean.pop("COMPACT_VECTOR_QUALIFICATION_PROFILE", None)
            # Original six profile/path cases remain, with their actual source
            # domain now passed explicitly to the production bridge selector.
            cases = [(None, historical, EPOCH, True), ("pr831-cohort-v1", current, q.PR831_SOURCE69, True),
                     (None, current, q.PR831_SOURCE69, False), ("pr831-cohort-v1", historical, q.PR831_SOURCE69, False),
                     ("", current, q.PR831_SOURCE69, False), ("unknown", current, q.PR831_SOURCE69, False),
                     ("pr831-cohort-v1", successor, q.CURRENT_SOURCE69, True),
                     ("pr831-cohort-v1", current, q.CURRENT_SOURCE69, False),
                     ("pr831-cohort-v1", successor, q.PR831_SOURCE69, False),
                     (None, successor, q.CURRENT_SOURCE69, False),
                     ("pr831-cohort-v1", successor, "0" * 64, False)]
            for profile, pin, epoch, accepted in cases:
                with self.subTest(profile=profile, path=pin["path"], source=epoch):
                    env = dict(clean)
                    if profile is not None:
                        env["COMPACT_VECTOR_QUALIFICATION_PROFILE"] = profile
                    result = subprocess.run([str(binary), str(q.ROOT), pin["path"], epoch], env=env,
                                            capture_output=True, text=True, timeout=20)
                    self.assertEqual(result.returncode == 0, accepted, result.stderr)
                    self.assertEqual("PATH_ASSERTION_ONLY_NO_QUALIFICATION" in result.stdout, accepted)
            if os.name == "posix":
                env = {os.fsencode(k): os.fsencode(v) for k, v in clean.items()}
                env[b"COMPACT_VECTOR_QUALIFICATION_PROFILE"] = b"\xff"
                result = subprocess.run([str(binary), str(q.ROOT), current["path"], q.PR831_SOURCE69], env=env,
                                        capture_output=True, timeout=20)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn(b"PATH_ASSERTION_ONLY_NO_QUALIFICATION", result.stdout)

    def test_rust_default_and_no_epoch_paths_precede_shared_validator(self):
        text=(q.ROOT/"tools/compact-rust-proof-smoke/build.rs").read_text()
        before,feature=text.split('#[cfg(feature = "vector-family-current-api")]\nfn configure_vector_family_epoch()',1)
        default=before.rsplit('#[cfg(not(feature = "vector-family-current-api"))]',1)[1]
        self.assertNotIn("Command::",default);self.assertNotIn("python",default)
        self.assertLess(feature.index("return;"),feature.index('Command::new("python3")'))
        self.assertIn("current_vector_qualification.py",feature)
        self.assertIn("independent pinned native qualification context",feature)



class Pr831SelectionContracts(unittest.TestCase):
    """UNIT-only shapes/projection. No fake signed/native-positive fixture."""
    def cohort(self):
        pin=lambda name,n,h:dict(path='UNIT/'+name,bytes=n,sha256=h,mode='100644')
        v=dict(schema='fixed-pr831-cohort-context/v1',state='BOUND_EXACT_CURRENT_COHORT_INPUTS',profile=q.PR831_PROFILE,baseTable=dict(q.PR831_BASE),currentCompilerSource69=q.PR831_SOURCE69,predecessorCompilerSource69='d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f',currentRefusalTable=dict(q.PR831_REFUSAL),currentReadableRaw=dict(q.PR831_RAW),fixtureProfile=q.PR831_PROFILE,allCurrentAfterimageCodeClosure=pin('UNAUTHENTICATED-code.json',1,'0'*64),scope=q.PR831_SCOPE)
        for name,(n,h)in q.PR831_DATA.items():v[name]=pin(name,n,h)
        return v
    def view(self):
        p=dict(path='UNIT/unqualified.json',bytes=1,sha256='0'*64,mode='100444')
        return dict(schema=q.PR831_VIEW_SCHEMA,profile=q.PR831_PROFILE,baseTableSHA256=q.PR831_BASE['sha256'],cohortContext=p,invocationAdmissionSHA256='a'*64,slots=dict(freshProducerDescriptor=p,freshSource69Epoch=q.PR831_SOURCE69,nativeLegacyWorkflowBinding=p))
    def test_exact_shape_and_only_refusal_overlay_is_hashed_without_mutating_base(self):
        c=self.cohort();self.assertIs(q.cohort_shape(c),c)
        base=family._rows();original=copy.deepcopy(base);view=self.view();v,epoch=q.pr831_effective_data(base,view,c,'a'*64)
        self.assertEqual(base,original);self.assertEqual(set(view['slots']),q.SLOTS)
        allowed=set(q.SLOTS)|{'currentRefusalTable'}
        for name,value in base['activation'].items():
            if name not in allowed:self.assertEqual(v['activation'][name],value)
        self.assertEqual(v['activation']['currentRefusalTable'],q.PR831_REFUSAL)
        self.assertEqual(epoch,q.digest(json.dumps(v,sort_keys=True,separators=(',',':')).encode()))
        self.assertNotEqual(epoch,family.TABLE_SHA256)
    def test_missing_extra_old_mixed_and_unbound_context_refuse(self):
        for mutation in ('missing','extra','old-source','old-refusal','old-marker','unbound','missing-code'):
            c=self.cohort()
            if mutation=='missing':c.pop('formatterReview')
            elif mutation=='extra':c['RootGO']=True
            elif mutation=='old-source':c['currentCompilerSource69']=c['predecessorCompilerSource69']
            elif mutation=='old-refusal':c['currentRefusalTable']['sha256']='0'*64
            elif mutation=='old-marker':c['currentReadableRaw']['sha256']='0'*64
            elif mutation=='unbound':c['state']='UNBOUND'
            else:c['allCurrentAfterimageCodeClosure']=None
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):q.cohort_shape(c)
    def current_cohort(self):
        c = self.cohort()
        c.update(schema=q.CURRENT_COHORT_SCHEMA,
                 currentCompilerSource69=q.CURRENT_SOURCE69,
                 predecessorCompilerSource69=q.PR831_SOURCE69,
                 currentReadableRaw=copy.deepcopy(q.CURRENT_RAW),
                 currentRefusalTable=copy.deepcopy(q.CURRENT_REFUSAL))
        for name, value in q.CURRENT_DATA.items():
            self.assertIsNotNone(value, 'actual reviewed current Data must be sealed')
            n, h = value
            c[name] = dict(path='UNIT/current/' + name, bytes=n, sha256=h, mode='100644')
        c.update(copy.deepcopy(q.CURRENT_EXTRA))
        return c

    def test_current_cohort_retains_old_base_and_requires_each_fresh_premise(self):
        c = self.current_cohort()
        self.assertIs(q.cohort_shape(c), c)
        self.assertEqual(c['baseTable'], q.PR831_BASE)
        self.assertEqual(c['source69BridgeBase'], q.PR831_RAW)
        self.assertEqual(c['refusalBridgeBase'], q.PR831_REFUSAL)
        self.assertEqual(len(q.cohort_extra_fields(c)), 4)
        for name in (*q.CURRENT_EXTRA, *q.CURRENT_DATA):
            for mutation in ('missing', 'hash'):
                bad = copy.deepcopy(c)
                if mutation == 'missing':
                    bad.pop(name)
                else:
                    bad[name]['sha256'] = '0' * 64
                with self.subTest(role=name, mutation=mutation), self.assertRaises(ValueError):
                    q.cohort_shape(bad)
        for name, value in [('schema', 'fixed-pr831-cohort-context/v1'),
                            ('currentCompilerSource69', q.PR831_SOURCE69),
                            ('predecessorCompilerSource69', q.CURRENT_SOURCE69),
                            ('currentReadableRaw', q.PR831_RAW),
                            ('currentRefusalTable', q.PR831_REFUSAL)]:
            bad = copy.deepcopy(c)
            bad[name] = copy.deepcopy(value)
            with self.subTest(mixed=name), self.assertRaises(ValueError):
                q.cohort_shape(bad)

    def test_current_projection_needs_current_source_view_and_never_mutates_base(self):
        c, v = self.current_cohort(), self.view()
        base = family._rows()
        before = copy.deepcopy(base)
        with self.assertRaises(ValueError):
            q.pr831_effective_data(base, v, c, 'a' * 64)
        v['slots']['freshSource69Epoch'] = q.CURRENT_SOURCE69
        effective, epoch = q.pr831_effective_data(base, v, c, 'a' * 64)
        self.assertEqual(base, before)
        self.assertEqual(effective['activation']['currentRefusalTable'], q.CURRENT_REFUSAL)
        self.assertEqual(effective['activation']['freshSource69Epoch'], q.CURRENT_SOURCE69)
        self.assertEqual(epoch, q.digest(json.dumps(effective, sort_keys=True, separators=(',', ':')).encode()))

    def test_view_exact_three_slots_profile_epoch_and_external_invocation_refusals(self):
        for mutation in ('missing','extra-slot','old-profile','old-source','invocation','extra-field'):
            v=self.view()
            if mutation=='missing':v['slots'].pop('nativeLegacyWorkflowBinding')
            elif mutation=='extra-slot':v['slots']['currentRefusalTable']=q.PR831_REFUSAL
            elif mutation=='old-profile':v['profile']='d2'
            elif mutation=='old-source':v['slots']['freshSource69Epoch']='d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f'
            elif mutation=='invocation':v['invocationAdmissionSHA256']='b'*64
            else:v['qualified']=True
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):q.pr831_view_shape(v,'a'*64)
    def test_context_role_never_replaces_old_admission_contract(self):
        old=dict(context=CONTEXT,workflow={n:dict(path='UNIT/'+n,bytes=1,sha256='0'*64,mode='100444')for n in ('run','jobs','inputs')})
        self.assertIs(q.admission_shape(old),old)
        new=dict(old,cohortContext=self.view()['cohortContext']);self.assertIs(q.pr831_admission_shape(new),new)
        with self.assertRaises(ValueError):q.admission_shape(new)
        with self.assertRaises(ValueError):q.pr831_admission_shape(old)
        with self.assertRaises(ValueError):q.pr831_admission_shape(dict(new,profile=q.PR831_PROFILE))
    def test_profile_marker_partial_unknown_and_argument_mismatch_cannot_select(self):
        base=family._rows()
        for env,arg in [({'COMPACT_VECTOR_QUALIFICATION_PROFILE':'unknown'},None),({'COMPACT_VECTOR_QUALIFICATION_PROFILE':q.PR831_PROFILE},None),({'COMPACT_VECTOR_QUALIFICATION_PROFILE':q.PR831_PROFILE},'d2'),({},q.PR831_PROFILE)]:
            with self.subTest(environment=env,argument=arg),self.assertRaises(ValueError):q.selected_effective_selection(base,environment=env,fixed_profile=arg,qualify=False)
    def test_unsigned_shape_is_not_native_or_service_authority(self):
        with tempfile.TemporaryDirectory()as directory:
            root=Path(directory).resolve();e=q.Evidence(root)
            with self.assertRaises(ValueError):q.cohort_authority(e,dict(profile=q.PR831_PROFILE,cohortContext=None),self.view()['cohortContext'])


class Pr831EvidenceBudgetTests(unittest.TestCase):
    """Resource-only real-file controls; not a signed/native-positive fixture."""
    def ordinary(self, root, name):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("UNIT resource body " + name).encode())
        path.chmod(0o644)
        return pin(root, path)

    def partition_fixture(self, root):
        # Independent finite roster law: Code27 union Code21 is37 (11 shared),
        # plus14 fixed key/context/data/entry/subject/signature identities =51.
        rows = [self.ordinary(root, "UNIT/cohort/" + str(i)) for i in range(51)]
        e = q.Evidence(root)
        for p in rows:
            e.read(p)
        names = ('baseTable', 'currentRefusalTable', 'currentReadableRaw',
                 *q.PR831_DATA, 'allCurrentAfterimageCodeClosure')
        v = dict(zip(names, rows[2:10]))
        c = dict(bootstrap=rows[10], code={str(i): p for i, p in enumerate(rows[11:38])},
                 fixtureBootstrap=rows[38],
                 fixtureCode={str(i): p for i, p in enumerate(rows[11:22] + rows[39:49])})
        a = dict(subject=rows[49], signature=rows[50])
        return e, dict(e=e, key_pin=rows[0], pin=rows[1], v=v, c=c, a=a)

    def install_validated_postlude(self, namespace):
        # Execute the actual production POST-authentication budget block only.
        # No signature/native success is invented by this counter-only fixture.
        node = next(n for n in ast.parse(Path(q.__file__).read_bytes()).body
                    if isinstance(n, ast.FunctionDef) and n.name == 'cohort_authority')
        start = next(i for i, n in enumerate(node.body) if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == 'budget_pins' for t in n.targets))
        namespace.update(require=q.require, PR831_DATA=q.PR831_DATA,
                         cohort_extra_fields=q.cohort_extra_fields)
        exec(compile(ast.Module(body=node.body[start:-1], type_ignores=[]), str(q.__file__), 'exec'), namespace)

    def test_current_compiler_partition_requires_all_four_additive_bridge_inputs(self):
        # Actual POST-authentication counter law only: these UNIT files invent
        # no signed cohort, native job or Source69 issuance.
        def fixture(root):
            e, namespace = self.partition_fixture(root)
            namespace['v']['schema'] = q.CURRENT_COHORT_SCHEMA
            for name in q.CURRENT_EXTRA:
                body = self.ordinary(root, 'UNIT/current-compiler/' + name)
                e.read(body)
                namespace['v'][name] = body
            return e, namespace
        with tempfile.TemporaryDirectory() as directory:
            e, namespace = fixture(Path(directory).resolve())
            self.install_validated_postlude(namespace)
            self.assertEqual(len(e._pr831_cohort_budget), 55)
            self.assertEqual(len(namespace['partition']), 55)
            extra = [self.ordinary(e.root, 'UNIT/current-material/' + str(i)) for i in range(88)]
            for body in extra[:87]:
                e.read(body)
            self.assertEqual(len(e.pins), 142)
            e.final()
            with self.assertRaisesRegex(ValueError, 'pin-count limit'):
                e.read(extra[87])
        for name in q.CURRENT_EXTRA:
            with self.subTest(missing=name), tempfile.TemporaryDirectory() as directory:
                e, namespace = fixture(Path(directory).resolve())
                e.pins.pop(namespace['v'][name]['path'])
                with self.assertRaisesRegex(ValueError, 'fixed55'):
                    self.install_validated_postlude(namespace)
                self.assertIsNone(e._pr831_cohort_budget)

    def test_default128_and_profile_marker_alone_cannot_expand(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            rows = [self.ordinary(root, 'UNIT/default/' + str(i)) for i in range(129)]
            with patch.dict(q.os.environ, COMPACT_VECTOR_QUALIFICATION_PROFILE=q.PR831_PROFILE):
                e = q.Evidence(root)
                for p in rows[:128]: e.read(p)
                self.assertIsNone(e._pr831_cohort_budget)
                with self.assertRaisesRegex(ValueError, 'pin-count limit'): e.read(rows[128])
                e.final()
            with self.assertRaises(TypeError): q.Evidence(root, fixed_profile=q.PR831_PROFILE)
            with self.assertRaises(TypeError): q.Evidence(root, max_pins=138)
            for profile in ('d2', q.PR831_PROFILE, 'unknown'):
                e = q.Evidence(root)
                with self.assertRaises(ValueError):
                    q.cohort_authority(e, dict(profile=profile, cohortContext=None), rows[0])
                self.assertIsNone(e._pr831_cohort_budget)

    def test_validated_postlude_real51_plus86_issue_and_private1_activation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve(); e, namespace = self.partition_fixture(root)
            self.install_validated_postlude(namespace)
            self.assertEqual(len(e._pr831_cohort_budget), 51)
            extra = [self.ordinary(root, 'UNIT/material/' + str(i)) for i in range(88)]
            for p in extra[:86]: e.read(p)
            self.assertEqual(len(e.pins), 137)
            e.final()
            self.install_validated_postlude(namespace)  # Same authenticated set is idempotent.
            e.read(extra[86])  # Historical private binding adds one activation dependency.
            self.assertEqual(len(e.pins), 138)
            self.assertEqual(len(set(e.pins) - e._pr831_cohort_budget.keys()), 87)
            e.final()
            with self.assertRaisesRegex(ValueError, 'pin-count limit'): e.read(extra[87])
            self.assertEqual(len(e.pins), 138)
            e.final()

    def test_partition_unread_missing_extra_mixed_conflict_and_regrant_refuse(self):
        for change in ('missing', 'extra', 'unread', 'mixed', 'conflict', 'regrant'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve(); e, namespace = self.partition_fixture(root)
                if change == 'missing': namespace['c']['code'].pop('26')
                elif change == 'extra': namespace['c']['code']['extra'] = self.ordinary(root, 'UNIT/extra')
                elif change == 'unread': e.pins.pop(namespace['key_pin']['path'])
                elif change == 'mixed': namespace['a']['subject'] = self.ordinary(root, 'UNIT/mixed-subject')
                elif change == 'conflict': namespace['c']['fixtureCode']['0'] = dict(namespace['c']['code']['0'], sha256='0' * 64)
                else:
                    self.install_validated_postlude(namespace)
                    e._pr831_cohort_budget = dict(e._pr831_cohort_budget, unexpected=namespace['key_pin'])
                with self.assertRaisesRegex(ValueError, 'fixed51|conflicting fixed|budget rebound'):
                    self.install_validated_postlude(namespace)
                if change != 'regrant': self.assertIsNone(e._pr831_cohort_budget)

    def test_current_budget_preserves_byte_deadline_alias_conflict_and_final_guards(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve(); e, namespace = self.partition_fixture(root)
            self.install_validated_postlude(namespace)
            row = self.ordinary(root, 'UNIT/ordinary')
            for archive, size in ((False, 4 * 1024**2 + 1), (True, 128 * 1024**2 + 1)):
                with self.assertRaisesRegex(ValueError, 'bounded qualification pin'):
                    e.read(dict(row, bytes=size), archive=archive)
            with self.assertRaisesRegex(ValueError, 'canonical qualification path'):
                e.read(dict(row, path='../escaped'))
            alias = root / 'UNIT/alias'; alias.symlink_to(root / row['path'])
            with self.assertRaisesRegex(ValueError, 'ordinary single-link'):
                e.read(dict(row, path='UNIT/alias'))
            e.read(row)
            path = root / row['path']; path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, 'exact-mode'): e.final()
            path.chmod(0o644); path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'conflicting qualification role pin'):
                e.read(pin(root, path))
            with self.assertRaisesRegex(ValueError, 'body differs'): e.final()
            e.deadline = q.time.monotonic() - 1
            with self.assertRaisesRegex(ValueError, '120-second budget'): e.read(row)

    def test_only_existing_authenticated_cohort_authority_installs_budget(self):
        tree = ast.parse(Path(q.__file__).read_bytes())
        assignments = [(owner.name, n.lineno) for owner in tree.body
                       if isinstance(owner, ast.FunctionDef) for n in ast.walk(owner)
                       if isinstance(n, ast.Assign) and any(isinstance(t, ast.Attribute)
                       and t.attr == '_pr831_cohort_budget' for t in n.targets)]
        self.assertEqual([name for name, _ in assignments], ['cohort_authority'])
        authority = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'cohort_authority')
        require_lines = {n.args[1].value: n.lineno for n in ast.walk(authority)
                         if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'require'
                         and len(n.args) == 2 and isinstance(n.args[1], ast.Constant)}
        for message in ('signed-input cohort differs from external invocation', 'native GPGV provenance differs',
                        'signed cohort/Code/bootstrap/workflow differ'):
            self.assertLess(require_lines[message], assignments[0][1])
        calls = {n.name: {c.func.id for c in ast.walk(n) if isinstance(c, ast.Call)
                         and isinstance(c.func, ast.Name)} for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertIn('cohort_inputs', calls['cohort_authority'])
        self.assertIn('cohort_authority', calls['native_workflow'])
        self.assertIn('check_records', calls['issue_pair'])
        self.assertIn('check_records', calls['validate_activation'])
        self.assertIn('native_workflow', calls['check_records'])
        self.assertIn('cohort_authority', calls['selected_effective_selection'])
        self.assertIn('validate_activation', calls['selected_effective_selection'])

if __name__ == "__main__":
    unittest.main()
