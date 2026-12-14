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
"""Cheap consistency/refusal controls for the explicit private Scope76 context.

Synthetic UNIT source files exercise the real generated guard, not compiler/API
fixtures. No tool/owner execution or real Root admission is created here.
"""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parent
DATA=BASE/"tests/vector-family-current/legacy-harness/derivation.json"

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canon(value):return sha(json.dumps(value,sort_keys=True,separators=(",",":")).encode())
def require(value,message):
    if not value:raise ValueError(message)

def guard():
    data=json.loads(DATA.read_bytes());functions=[]
    for spec in data["specs"][1:]:
        text=next(row["new"]for row in spec["edits"]if "def separated_sources("in row["new"])
        tree=ast.parse("def unit_parent():\n    "+text)
        functions.append(next(node for node in ast.walk(tree)if isinstance(node,ast.FunctionDef)and node.name=="separated_sources"))
    assert ast.dump(functions[0])==ast.dump(functions[1])
    namespace={"Path":Path,"json":json,"hashlib":hashlib,"os":os,"require":require}
    exec(compile(ast.Module(body=[functions[0]],type_ignores=[]),str(DATA),"exec"),namespace)
    return namespace["separated_sources"]

def materialized_guards(root):
    data=json.loads(DATA.read_bytes())
    generator=DATA.with_name("prepare_legacy_harness.py")
    tree=ast.parse(generator.read_bytes())
    derive=next(node for node in tree.body if isinstance(node,ast.FunctionDef)and node.name=="derive")
    space={"sha":sha};exec(compile(ast.Module(body=[derive],type_ignores=[]),str(generator),"exec"),space)
    main=next(node for node in tree.body if isinstance(node,ast.FunctionDef)and node.name=="main")
    loop=next(node for node in main.body if isinstance(node,ast.For)and isinstance(node.target,ast.Name)and node.target.id=="spec")
    start=next(i for i,node in enumerate(loop.body)if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id=="text"for t in node.targets))
    materialization=compile(ast.Module(body=loop.body[start:start+4],type_ignores=[]),str(generator),"exec")
    functions=[]
    for spec in data["specs"][1:]:
        source=(BASE.parents[1]/spec["source"]).read_text()
        for edit in reversed(data["currentRoutingInverse"][spec["source"]]["edits"]):
            assert source[edit["start"]:edit["end"]]==edit["old"]
            source=source[:edit["start"]]+edit["new"]+source[edit["end"]:]
        namespace={"template":space["derive"](source.encode(),spec),"root":root,"spec":spec,"ast":ast}
        exec(materialization,namespace)
        assert "@@"not in namespace["text"]
        function=next(node for node in ast.walk(ast.parse(namespace["text"]))if isinstance(node,ast.FunctionDef)and node.name=="separated_sources")
        scope={"Path":Path,"json":json,"hashlib":hashlib,"os":os,"require":require}
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(generator),"exec"),scope)
        functions.append(scope["separated_sources"])
    return functions

class SeparatedSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=tempfile.TemporaryDirectory(prefix="compact-scope76-unit-")
        cls.base=Path(cls.directory.name).resolve();cls.fn=staticmethod(guard())
        cls.root=cls.base/"current";cls.harness=cls.base/"harness";cls.stage=cls.base/"staged";cls.output=cls.base/"output";cls.owner=cls.base/"owner.py"
        cls.owner.write_text("# UNIT owner identity only\n")
        cls.old_root=Path("/unit/historical-source");cls.old_bridge=Path("/unit/historical-harness/bridge")
        cls.neutral="".join('#[path="@@BIN_SUPPORT@@/unit_'+str(i)+'.rs"] mod unit_'+str(i)+';\n'for i in range(6))
        cls.original={};cls.consumer={};cls.mapping={}
        def add(old,relative,body,current,current_body=None,kind="exact-Git4992-blob-plus-accepted-physical-source-before"):
            physical=cls.stage/relative;physical.parent.mkdir(parents=True,exist_ok=True);physical.write_bytes(body);physical.chmod(0o644)
            current.parent.mkdir(parents=True,exist_ok=True);current.write_bytes(body if current_body is None else current_body)
            cls.original[str(old)]=sha(body);cls.consumer[str(current)]=sha(current.read_bytes())
            cls.mapping[str(old)]={"physicalStaging":str(physical),"bytes":len(body),"sha256":sha(body),"mode":0o644,"authority":{"kind":kind}}
        for i in range(1835):
            rel="inputs/"+str(i).zfill(4)+".rs";add(cls.old_root/rel,"source/"+rel,b"UNIT source body\n",cls.root/rel)
        add(cls.old_root/".github/scheme-ci/current.json","source/.github/scheme-ci/current.json",b"UNIT old recipe\n",cls.root/".github/scheme-ci/current.json",b"UNIT current recipe\n")
        old_modules=str(cls.old_root/"tools/compact-rust-backend/src/bin_support");new_modules=str(cls.root/"tools/compact-rust-backend/src/bin_support")
        add(cls.old_bridge/"main.rs","bridge/main.rs",cls.neutral.replace("@@BIN_SUPPORT@@",old_modules).encode(),cls.harness/"bridge/main.rs",cls.neutral.replace("@@BIN_SUPPORT@@",new_modules).encode(),"authenticated-build-bundle-exact-member")
        add(cls.old_bridge/"scope.json","bridge/scope.json",b"UNIT fixed scope body\n",cls.harness/"bridge/scope.json",kind="authenticated-build-bundle-exact-member")
        cls.rule={"contextSchema":"fresh-scheme-private-scope76-runtime-context/v2","sourceRows":1838,"retainedToolPlatform":{"system":"Linux","machine":"aarch64"},"retainedRecipeJSONSHA256":sha(b"UNIT old recipe\n"),"consumerRecipeJSONSHA256":sha(b"UNIT current recipe\n"),"retainedBridgeSHA256":cls.original[str(cls.old_bridge/"main.rs")],"bridgeTemplateSHA256":sha(cls.neutral.encode())}
        cls.binding={"separatedContext":cls.rule,"toolBuild":{"sourceRowsSHA256":canon(cls.original)},"toolSource":{"source69":"4"*64}}
    @classmethod
    def tearDownClass(cls):cls.directory.cleanup()
    def inputs(self,mapping=None,rows=None):
        context={"schema":self.rule["contextSchema"],"retained_source_rows":copy.deepcopy(self.original if rows is None else rows),"retained_source_staging_root":str(self.stage),"owner_plan_sha256":"5"*64}
        path=self.base/"staging-map.json";path.write_text(json.dumps(self.mapping if mapping is None else mapping)+"\n");path.chmod(0o644)
        context["retained_source_staging"]={"path":str(path),"bytes":path.stat().st_size,"sha256":sha(path.read_bytes()),"mode":0o644}
        measured={"head":"1"*40,"tree":"2"*40,"root":str(self.root),"harnessRoot":str(self.harness),"platform":{"system":"Linux","machine":"aarch64"},"source69SHA256":"4"*64,"sourceRowsSHA256":canon(self.consumer),"sourceRecipeJSONSHA256":self.consumer[str(self.root/".github/scheme-ci/current.json")],"bridgeSourceSHA256":self.consumer[str(self.harness/"bridge/main.rs")],"ownerSourceSHA256":sha(self.owner.read_bytes()),"ownerPlanSHA256":"5"*64,"actorSourcePeerSHA256":"6"*64}
        context["consumer_context"]=measured
        admission={"retainedSourceStagingSHA256":context["retained_source_staging"]["sha256"],"consumerContextSHA256":canon(measured)}
        return context,admission
    def run_guard(self,context,admission,**overrides):
        with patch.object(platform,"system",return_value="Linux"),patch.object(platform,"machine",return_value=overrides.get("machine","aarch64")):
            return self.fn(context,self.binding,self.consumer,self.root,self.harness,self.output,"1"*40,"2"*40,self.owner,admission,"6"*64)
    def test_complete_real_production_guard_over1838_unit_rows(self):
        ctx,admission=self.inputs();rows,held=self.run_guard(ctx,admission)
        self.assertEqual(rows,self.original);self.assertEqual(len(rows),1838);self.assertGreaterEqual(len(held),3678)
    def test_swapped_fresh_rows_or_missing_retained_row_refuse(self):
        for rows in [self.consumer,{k:v for i,(k,v)in enumerate(self.original.items())if i}]:
            ctx,admission=self.inputs(rows=rows)
            with self.assertRaisesRegex(ValueError,"original f126"):
                self.run_guard(ctx,admission)
    def test_map_requires_complete_unique_confined_paths(self):
        for kind in ["missing","escape","duplicate"]:
            mapping=copy.deepcopy(self.mapping);names=list(mapping)
            if kind=="missing":mapping.pop(names[0])
            elif kind=="escape":mapping[names[0]]["physicalStaging"]=str(self.owner)
            else:mapping[names[1]]["physicalStaging"]=mapping[names[0]]["physicalStaging"]
            ctx,admission=self.inputs(mapping)
            with self.subTest(kind=kind),self.assertRaises(ValueError):self.run_guard(ctx,admission)
    def test_pinned_staged_bytes_and_modes_cannot_drift(self):
        path=Path(next(iter(self.mapping.values()))["physicalStaging"]);before=path.read_bytes()
        for kind in ["body","mode"]:
            ctx,admission=self.inputs()
            if kind=="body":path.write_bytes(before+b"changed")
            else:path.chmod(0o640)
            try:
                with self.subTest(kind=kind),self.assertRaisesRegex(ValueError,"body/mode"):
                    self.run_guard(ctx,admission)
            finally:path.write_bytes(before);path.chmod(0o644)
    def test_staged_alias_or_extra_namespace_refuses(self):
        path=Path(next(iter(self.mapping.values()))["physicalStaging"]);before=path.read_bytes();outside=self.base/"outside";outside.write_bytes(before)
        path.unlink();path.symlink_to(outside)
        try:
            ctx,admission=self.inputs()
            with self.assertRaisesRegex(ValueError,"canonical physical"):self.run_guard(ctx,admission)
        finally:path.unlink();path.write_bytes(before);path.chmod(0o644)
        extra=self.stage/"extra.rs";extra.write_text("extra")
        try:
            ctx,admission=self.inputs()
            with self.assertRaisesRegex(ValueError,"namespace differs"):self.run_guard(ctx,admission)
        finally:extra.unlink()
    def test_wrong_platform_or_missing_external_admission_refuses(self):
        ctx,admission=self.inputs()
        with self.assertRaisesRegex(ValueError,"Linux ARM"):self.run_guard(ctx,admission,machine="x86_64")
        for key in ["retainedSourceStagingSHA256","consumerContextSHA256"]:
            broken=dict(admission);broken[key]="0"*64
            with self.subTest(key=key),self.assertRaises(ValueError):self.run_guard(ctx,broken)
    def test_actual_consumer_rows_and_owner_source_cannot_be_substituted(self):
        ctx,admission=self.inputs();ctx["consumer_context"]["head"]="7"*40
        with self.assertRaisesRegex(ValueError,"actual owner context"):self.run_guard(ctx,admission)
        path=self.root/"inputs/0000.rs";before=path.read_bytes();path.write_bytes(before+b"changed")
        try:
            ctx,admission=self.inputs()
            with self.assertRaisesRegex(ValueError,"consumer source row changed"):self.run_guard(ctx,admission)
        finally:path.write_bytes(before)

    def test_v1_strict_rows_guard_remains_default_refusal(self):
        data=json.loads(DATA.read_bytes())
        text=next(row["new"]for row in data["specs"][1]["edits"]if "def separated_sources("in row["new"])
        tree=ast.parse("def unit_parent():\n    "+text)
        branch=next(node for node in ast.walk(tree)if isinstance(node,ast.If)and isinstance(node.test,ast.Name)and node.test.id=="separated"and any(isinstance(n,ast.Assign)and any(isinstance(t,ast.Tuple)for t in n.targets)for n in node.body))
        scope={"legacy_tools":{"source_rows":self.consumer},"expected_source_rows":self.consumer,"build_pins":{"sourceRowsSHA256":"f126bd8758b3724ac864dc8ce462a29742823fe9dc70b569923aeee94e1449ad"},"require":require,"hashlib":hashlib,"json":json}
        with self.assertRaisesRegex(ValueError,"accepted fresh toolbuild"):
            exec(compile(ast.Module(body=branch.orelse,type_ignores=[]),str(DATA),"exec"),scope)
    def test_real_production_elf_platform_check(self):
        data=json.loads(DATA.read_bytes());text=next(row["new"]for row in data["specs"][1]["edits"]if "def separated_sources("in row["new"])
        tree=ast.parse("def unit_parent():\n    "+text)
        branch=next(node for node in ast.walk(tree)if isinstance(node,ast.If)and isinstance(node.test,ast.Name)and node.test.id=="separated"and any(isinstance(n,ast.For)and isinstance(n.target,ast.Name)and n.target.id=="program"for n in node.body))
        path=self.base/"UNIT-ELF-header-only";header=bytearray(20);header[:6]=b"\x7fELF\x02\x01";header[18:20]=b"\xb7\x00";path.write_bytes(header)
        scope={"separated":True,"compiler":path,"native_emitter":path,"require":require}
        exec(compile(ast.Module(body=[branch],type_ignores=[]),str(DATA),"exec"),scope)
        header[18:20]=b"\x3e\x00";path.write_bytes(header)
        with self.assertRaisesRegex(ValueError,"AArch64"):
            exec(compile(ast.Module(body=[branch],type_ignores=[]),str(DATA),"exec"),scope)

    def test_late_current_membership_refuses_at_real_final_guard(self):
        data=json.loads(DATA.read_bytes())
        block=next(row["new"]for row in data["specs"][1]["edits"]if row["new"].startswith("        if separated:"))
        code=compile(ast.Module(body=ast.parse("def unit_parent():\n"+block).body[0].body,type_ignores=[]),str(DATA),"exec")
        root=self.base/"final-current";harness=self.base/"final-harness"
        oldrows={};mapping={};consumer={}
        ordinary=[k for k in self.original if k.startswith(str(self.old_root/"inputs")+"/")]
        for number,original in enumerate(ordinary):
            relative=["tools/compact-rust-backend/Cargo.toml","tools/compact-rust-backend/Cargo.lock","Cargo.lock"][number]if number<3 else "tools/compact-rust-backend/src/inputs/"+str(number)+".rs"
            key=str(self.old_root/relative);oldrows[key]=self.original[original];mapping[key]=copy.deepcopy(self.mapping[original])
            path=root/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b"UNIT source body\n");consumer[str(path)]=sha(path.read_bytes())
        for original in self.original:
            if original in ordinary:continue
            oldrows[original]=self.original[original];mapping[original]=copy.deepcopy(self.mapping[original])
            if original.startswith(str(self.old_bridge)+"/"):
                path=harness/"bridge"/Path(original).name
                body=(self.harness/"bridge"/Path(original).name).read_bytes().replace(str(self.root).encode(),str(root).encode())
            else:path=root/".github/scheme-ci/current.json";body=b"UNIT current recipe\n"
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(body);consumer[str(path)]=sha(body)
        context,admission=self.inputs(mapping,oldrows)
        binding=copy.deepcopy(self.binding);binding["toolBuild"]["sourceRowsSHA256"]=canon(oldrows)
        context["consumer_context"].update(root=str(root),harnessRoot=str(harness),sourceRowsSHA256=canon(consumer),sourceRecipeJSONSHA256=consumer[str(root/".github/scheme-ci/current.json")],bridgeSourceSHA256=consumer[str(harness/"bridge/main.rs")])
        admission["consumerContextSHA256"]=canon(context["consumer_context"])
        scope={"separated":True,"ROOT":root,"bridge_source":harness/"bridge","source69":[],"digest":lambda p:sha(p.read_bytes()),"legacy_tools":context,"owner_binding":binding,"harness_root":harness,"output":self.output,"head":"1"*40,"tree":"2"*40,"Path":Path,"__file__":str(self.owner),"admission":admission,"peer_pin":{"sha256":"6"*64},"separated_sources":self.fn}
        with patch.object(platform,"system",return_value="Linux"),patch.object(platform,"machine",return_value="aarch64"):
            exec(code,scope)  # Actual production final enumeration + guard passes its full initial domain.
            (root/"tools/compact-rust-backend/src/late-ignored.rs").write_text("// late ignored source member\n")
            with self.assertRaisesRegex(ValueError,"complete actual consumer source-row namespace"):
                exec(code,scope)  # A cached1838 rows would miss this actual1839th member.

    def test_actual_materialized_owner_guards_accept_and_refuse_marker_drift(self):
        functions=materialized_guards(self.root)
        self.assertEqual(len(functions),2)
        path=self.harness/"bridge/main.rs";before=path.read_bytes();old_sha=self.consumer[str(path)]
        for fn in functions:
            with self.subTest(owner=fn.__code__.co_filename),patch.object(platform,"system",return_value="Linux"),patch.object(platform,"machine",return_value="aarch64"):
                ctx,admission=self.inputs()
                fn(ctx,self.binding,self.consumer,self.root,self.harness,self.output,"1"*40,"2"*40,self.owner,admission,"6"*64)
                path.write_bytes(before+b"// changed actual materialized bridge\n");self.consumer[str(path)]=sha(path.read_bytes())
                try:
                    ctx,admission=self.inputs()
                    with self.assertRaisesRegex(ValueError,"compile-time module Root substitutions"):
                        fn(ctx,self.binding,self.consumer,self.root,self.harness,self.output,"1"*40,"2"*40,self.owner,admission,"6"*64)
                finally:path.write_bytes(before);self.consumer[str(path)]=old_sha

if __name__=="__main__":unittest.main()
