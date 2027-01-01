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
import importlib.util
import json
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parent
DATA=BASE/"tests/vector-family-current/legacy-harness/derivation.json"
OWNER_INVERSE=(BASE.parents[1]/".github/scripts/test-fixtures/native-vector-legacy/"
               "post-pr839-v3-vector-owner-inverse-v1.json")
OWNER_INVERSE_SHA256="4ccbd0dcf3d232ca1e8e0efb4592e8a1b045a8f2270d1f88db285d1f3c3c6cf2"
OWNER_V3_SOURCES={
    "tools/compact-rust-backend/check_stateful_product_vector_widening.py":
        "tools/compact-rust-backend/check_stateful_product_vector_widening_sdk_v3.py",
    "tools/compact-rust-backend/check_direct_stateful_vector_literal_returns.py":
        "tools/compact-rust-backend/check_direct_stateful_vector_literal_returns_sdk_v3.py",
}
OWNER_SOURCES=set(OWNER_V3_SOURCES)


def native_materializer():
    path=BASE.parents[1]/".github/scripts/native_vector_legacy.py"
    spec=importlib.util.spec_from_file_location("scope76_current_materializer_unit",path)
    driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(driver)
    return driver

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canon(value):return sha(json.dumps(value,sort_keys=True,separators=(",",":")).encode())
def require(value,message):
    if not value:raise ValueError(message)

def historical_owner_body(source,actual=None):
    """Reconstruct only frozen unit inputs; live owner authority stays unchanged."""
    fixture=OWNER_INVERSE.read_bytes()
    require(sha(fixture)==OWNER_INVERSE_SHA256,"sealed v3 owner test inverse differs")
    inverse=json.loads(fixture)
    require(inverse["schema"]=="test-only-post-pr839-v3-vector-owner-inverse/v1"
            and inverse["baseCommit"]=="4ac997b99088aace9b6588b1a406d561f98e8400"
            and set(inverse["sources"])==OWNER_SOURCES and source in OWNER_SOURCES,
            "v3 owner test inverse scope differs")
    row=inverse["sources"][source]
    if actual is None:actual=(BASE.parents[1]/OWNER_V3_SOURCES[source]).read_bytes()
    require(len(actual)==row["currentBytes"] and sha(actual)==row["currentSHA256"],
            "live v3 owner differs before historical test inverse")
    text=actual.decode()
    for edit in row["predecessorReconstruction"]:
        require(edit["current"] and text.count(edit["current"])==1,
                "unique v3 owner test inverse edit required")
        text=text.replace(edit["current"],edit["previous"],1)
    previous=text.encode()
    require(len(previous)==row["previousBytes"] and sha(previous)==row["previousSHA256"],
            "historical v3 owner test inverse result differs")
    require(previous==(BASE.parents[1]/source).read_bytes(),
            "restored historical owner differs from v3 inverse")
    return previous

def historical_scope76_root(root):
    """Stage the exact frozen inputs for the original five-body unit check."""
    data=json.loads(DATA.read_bytes())
    paths={"tools/compact-rust-backend/tests/vector-family-current/legacy-harness/derivation.json",
           "tools/compact-rust-backend/tests/vector-family-current/legacy-harness/prepare_legacy_harness.py"}
    paths.update(spec["source"] for spec in data["specs"])
    for row in data["scope"]["entries"]:
        if row["kind"] not in ("original","frontend-refusal"):continue
        paths.add(row["path"])
        if row["kind"]=="original":
            paths.add("tools/compact-rust-backend/tests/"+row["family"]+
                      "/goldens/"+row["name"]+"/source-ir.json")
        elif "historicalLicense" in row:
            license=row["historicalLicense"]
            paths.update(license[key] for key in ("rawPath","manifestPath","helperPath"))
    for source in paths:
        body=(BASE.parents[1]/source).read_bytes()
        if source in OWNER_SOURCES:body=historical_owner_body(source)
        target=root/source;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(body);target.chmod(0o644)
    return root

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

def materialized_guards(root,return_texts=False):
    data=json.loads(DATA.read_bytes())
    generator=DATA.with_name("prepare_legacy_harness.py")
    tree=ast.parse(generator.read_bytes())
    derive=next(node for node in tree.body if isinstance(node,ast.FunctionDef)and node.name=="derive")
    space={"sha":sha};exec(compile(ast.Module(body=[derive],type_ignores=[]),str(generator),"exec"),space)
    main=next(node for node in tree.body if isinstance(node,ast.FunctionDef)and node.name=="main")
    loop=next(node for node in main.body if isinstance(node,ast.For)and isinstance(node.target,ast.Name)and node.target.id=="spec")
    start=next(i for i,node in enumerate(loop.body)if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id=="text"for t in node.targets))
    materialization=compile(ast.Module(body=loop.body[start:start+4],type_ignores=[]),str(generator),"exec")
    functions=[];texts=[]
    for spec in data["specs"][1:]:
        actual=(BASE.parents[1]/OWNER_V3_SOURCES[spec["source"]]).read_bytes()
        source=native_materializer().current_owner_before_raw(
            historical_owner_body(spec["source"],actual),spec["source"]).decode()
        assert sha(source.encode())==data["currentRoutingInverse"][spec["source"]]["currentSHA256"]
        for edit in reversed(data["currentRoutingInverse"][spec["source"]]["edits"]):
            assert source[edit["start"]:edit["end"]]==edit["old"]
            source=source[:edit["start"]]+edit["new"]+source[edit["end"]:]
        assert sha(source.encode())==data["currentRoutingInverse"][spec["source"]]["canonicalSHA256"]
        namespace={"template":space["derive"](source.encode(),spec),"root":root,"spec":spec,"ast":ast}
        exec(materialization,namespace)
        assert "@@"not in namespace["text"]
        texts.append(namespace["text"])
        function=next(node for node in ast.walk(ast.parse(namespace["text"]))if isinstance(node,ast.FunctionDef)and node.name=="separated_sources")
        scope={"Path":Path,"json":json,"hashlib":hashlib,"os":os,"require":require}
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(generator),"exec"),scope)
        functions.append(scope["separated_sources"])
    return texts if return_texts else functions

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
        scope={"fresh_binding":None,"separated":True,"ROOT":root,"bridge_source":harness/"bridge","source69":[],"digest":lambda p:sha(p.read_bytes()),"legacy_tools":context,"owner_binding":binding,"harness_root":harness,"output":self.output,"head":"1"*40,"tree":"2"*40,"Path":Path,"__file__":str(self.owner),"admission":admission,"peer_pin":{"sha256":"6"*64},"separated_sources":self.fn}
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


class CurrentSourceV3Tests(unittest.TestCase):
    """UNIT-only actual materialized guard: mock external platform/recipe/GO trust,
    never execute a compiler/tool or claim genuine native/runtime qualification.
    """
    def setUp(self):
        import scope76_current_context as current
        import current_vector_family_sources as family
        self.current=current;self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve();self.root=self.base/"source";self.harness=self.base/"harness"
        self.root.mkdir();self.harness.mkdir();self.output=self.base/"outputs"/"product"
        def write(path,body,mode=0o644):
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(body);path.chmod(mode);return path
        self.write=write
        self.patches=[patch.object(current,"actual_platform",return_value=dict(system="Linux",machine="aarch64")),
                      patch.object(current,"identity",return_value=("1"*40,"2"*40)),patch.object(family,"ROOT",self.root),
                      patch.object(family,"_recipe",return_value={})]
        for p in self.patches:p.start();self.addCleanup(p.stop)
        roster=[]
        for n in range(69):
            name="compiler/unit"+str(n)+".ss";write(self.root/name,b"UNIT frontend source\n");roster.append(dict(path=name))
        write(self.root/".github/scheme-ci/current.json",json.dumps(dict(source69=roster)).encode())
        for name in ("Cargo.lock","tools/compact-rust-backend/Cargo.lock","tools/compact-rust-backend/Cargo.toml","tools/compact-rust-backend/src/main.rs","runtime-rs/lib.rs","runtime-rs-macros/lib.rs"):
            write(self.root/name,b"UNIT current source\n")
        write(self.root/current.PREFIX/"derivation.json",DATA.read_bytes())
        write(self.root/current.PREFIX/"prepare_legacy_harness.py",DATA.with_name("prepare_legacy_harness.py").read_bytes())
        write(self.harness/"bridge/main.rs",b"// UNIT bridge\n")
        data=json.loads(DATA.read_bytes());write(self.harness/"bridge/scope.json",data["materializedScopeBytes"].encode())
        for role,text in zip(("product","literal"),materialized_guards(self.root,True)):
            write(self.harness/"owners"/(role+".py"),text.encode())
        write(self.harness/"build/Cargo.toml",b"# UNIT Cargo recipe\n");write(self.harness/"build/Cargo.lock",b"# UNIT lock\n")
        files={str(p.relative_to(self.harness)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}for p in self.harness.rglob("*")if p.is_file()}
        generated=dict(sourceHead="1"*40,sourceTree="2"*40,sourceRoot=str(self.root),harnessRoot=str(self.harness),derivationSHA256=sha(DATA.read_bytes()),files=files)
        write(self.harness/"derivation-receipt.json",json.dumps(generated).encode())
        self.scheme=write(self.base/"package/bin/compactc-scheme",b"UNIT public Scheme\n",0o755)
        compiler=write(self.base/"package/bin/compactc",b"UNIT public compiler\n",0o755)
        recipe=dict(status="passed",head="1"*40,tree="2"*40,compactc=dict(path=str(compiler),sha256=sha(compiler.read_bytes())),**{"compactc-scheme":dict(path=str(self.scheme),sha256=sha(self.scheme.read_bytes()))})
        self.recipe=write(self.base/"public-recipe.json",json.dumps(recipe).encode())
        metadata={};artifacts={};commands=[]
        for role,key,label,manifest,src,target in (("bridge","bridge","build-bridge",self.harness/"build/Cargo.toml",self.harness/"bridge/main.rs","compact-vector-legacy-ast-sdk-qualifier"),
              ("stdinEmitter","backend","build-stdin",self.root/"tools/compact-rust-backend/Cargo.toml",self.root/"tools/compact-rust-backend/src/main.rs","compact-rust-backend")):
            header=bytearray(20);header[:6]=b"\x7fELF\x02\x01";header[18:20]=b"\xb7\x00"
            artifacts[role]=write(self.base/"tools"/target,header,0o755)
            item=dict(id=key,manifest_path=str(manifest),targets=[dict(name=target,src_path=str(src))])
            metadata[key]=write(self.base/(key+"-metadata.json"),json.dumps(dict(packages=[item])).encode())
            event=dict(reason="compiler-artifact",package_id=key,target=item["targets"][0],executable=str(artifacts[role]))
            stdout=write(self.base/(label+".stdout"),(json.dumps(event)+"\n").encode());stderr=write(self.base/(label+".stderr"),b"")
            commands.append(dict(label=label,command=["cargo","build","--locked","--offline","--message-format=json","--manifest-path",str(manifest)],cwd=self.root,exit=0,stdout=stdout,stderr=stderr))
        self.receipt=self.base/"build-receipt.json"
        current.build_receipt(self.root,self.harness,"1"*40,"2"*40,self.recipe,self.scheme,commands,metadata,artifacts,self.receipt)
        self.peer=write(self.base/"peer.json",json.dumps(dict(verdict=current.ACTOR_VERDICT,inputPlanSHA256="5"*64)).encode())
        self.admission=write(self.base/"go.json",json.dumps(dict(rootGO=True,sourceHead="1"*40,sourceTree="2"*40,planSHA256="5"*64,actorSourceAcceptedSHA256=sha(self.peer.read_bytes()))).encode())
        self.runtime=self.base/"runtime";self.runtime.mkdir()
        self.context=current.fresh_context(self.root,self.harness,self.output,"1"*40,"2"*40,self.receipt,self.recipe,self.scheme,self.runtime,self.admission,self.peer,"5"*64,public_recipe=self.recipe)
    def bind(self,role="product"):
        return self.current.OwnerBinding(self.context,self.root,self.harness,self.output,"1"*40,"2"*40,self.harness/"owners"/(role+".py"),self.recipe,self.runtime)
    def test_v3_current_recipe_without95_and_actual_materialized_both_guards(self):
        import types
        for role in ("product","literal"):
            owner=self.harness/"owners"/(role+".py");tree=ast.parse(owner.read_bytes());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=="main")
            start=next(i for i,n in enumerate(main.body)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=="legacy_tools"for t in n.targets))
            context_path=self.write(self.base/"context.json",json.dumps(self.context).encode())
            scope=dict(Path=Path,json=json,ROOT=self.root,output=self.output,head="1"*40,tree="2"*40,__file__=str(owner),compiler=self.scheme,scheme=self.scheme,
                       args=types.SimpleNamespace(legacy_tools=context_path,original_compiler_receipt=self.recipe,ts_runtime=self.runtime))
            exec(compile(ast.Module(body=main.body[start:start+3],type_ignores=[]),str(owner),"exec"),scope)
            self.assertEqual(scope["compiler"],Path(json.loads(self.receipt.read_bytes())["artifacts"]["bridge"]["path"]))
            scope["fresh_binding"].final();self.assertFalse(self.output.exists());self.assertIs(self.context["nativeQualification"],False)
            self.assertEqual(self.context["original_recipe"],self.context["public_recipe"])
    def test_v3_source_namespace_and_role_drift_refuse_before_output(self):
        binding=self.bind();late=self.write(self.root/"tools/compact-rust-backend/src/late.rs",b"// late\n")
        with self.assertRaisesRegex(ValueError,"namespace/body/mode"):binding.final()
        late.unlink();bad=copy.deepcopy(self.context);bad["platform"]["machine"]="x86_64"
        with self.assertRaisesRegex(ValueError,"same-source owner context"):
            self.current.OwnerBinding(bad,self.root,self.harness,self.output,"1"*40,"2"*40,self.harness/"owners/product.py",self.recipe,self.runtime)
    def test_v3_actual_elf_and_external_actor_admission_refuse_drift(self):
        value=json.loads(self.receipt.read_bytes());path=Path(value["artifacts"]["bridge"]["path"]);path.write_bytes(b"not the pinned ELF")
        with self.assertRaisesRegex(ValueError,"pin/body/mode"):self.bind()
        self.assertFalse(self.output.exists())


class CargoMetadataBudgetTests(unittest.TestCase):
    def test_only_cargo_roles_admit_full_large_metadata(self):
        import scope76_current_context as current
        with tempfile.TemporaryDirectory() as name:
            path=Path(name).resolve()/"metadata.json"
            value=dict(packages=[dict(id="UNIT metadata only",manifest_path="/unit/Cargo.toml")],padding="x"*current.JSON_LIMIT)
            path.write_text(json.dumps(value));pin=current.Snapshot().file(path)
            with patch.object(current.os,"open",side_effect=AssertionError("ordinary metadata must refuse before open/allocation")):
                with self.assertRaisesRegex(ValueError,"current-tool metadata"):
                    current.Snapshot().obj(pin)
            for role in ("bridge","backend"):
                hold=current.Snapshot();actual=hold.cargo_metadata(pin,role=role)
                self.assertEqual(actual,value);self.assertEqual(len(actual["padding"]),current.JSON_LIMIT);hold.final()
            with self.assertRaisesRegex(ValueError,"only two actual"):
                current.Snapshot().cargo_metadata(pin,role="publicRecipe")
    def test_cargo_oversize_refuses_before_read_or_allocation(self):
        import scope76_current_context as current
        with tempfile.TemporaryDirectory() as name:
            path=Path(name).resolve()/"metadata.json"
            with path.open("wb") as stream:stream.truncate(current.CARGO_METADATA_LIMIT+1)
            pin=dict(path=str(path),bytes=path.stat().st_size,sha256="0"*64,mode=0o644)
            with patch.object(current.os,"open",side_effect=AssertionError("oversized metadata must refuse before open/allocation")):
                with self.assertRaisesRegex(ValueError,"Cargo metadata"):
                    current.Snapshot().cargo_metadata(pin,role="backend")
            path.write_bytes(b"{}")
            with patch.object(current.os,"read",return_value=b"{}x"),self.assertRaisesRegex(ValueError,"grew during read"):
                current.Snapshot().obj(path)


class CurrentOwnerPreinverseTests(unittest.TestCase):
    """Real Source bytes and frozen kernel; no compiler or native admission."""
    def test_exact_two_current_to_prior_to_frozen_templates(self):
        current=native_materializer()
        import scope76_current_context as frozen
        hold=frozen.Snapshot()
        data,derive,pin=current._frozen_legacy_kernel(BASE.parents[1],hold)
        self.assertEqual(pin["sha256"],"7cbd29f7fae2067d45665ca84b81071f76cceac43738c1b13e5d8e01b5254128")
        self.assertEqual(set(current.CURRENT_OWNER_PREINVERSE),{s["source"]for s in data["specs"][1:]})
        for spec in data["specs"][1:]:
            actual=historical_owner_body(spec["source"])
            prior=current.current_owner_before_raw(actual,spec["source"])
            inverse=data["currentRoutingInverse"][spec["source"]]
            self.assertEqual(sha(actual),current.CURRENT_OWNER_PREINVERSE[spec["source"]]["currentSHA256"])
            self.assertEqual(sha(prior),inverse["currentSHA256"])
            text=prior.decode()
            for edit in reversed(inverse["edits"]):
                self.assertEqual(text[edit["start"]:edit["end"]],edit["old"])
                text=text[:edit["start"]]+edit["new"]+text[edit["end"]:]
            self.assertEqual(sha(text.encode()),spec["wholeSourceSHA256"])
            self.assertEqual(sha(derive(text.encode(),spec).encode()),spec["templateSHA256"])
        hold.final()

    def test_old_body_or_mutated_current_body_cannot_use_new_transition(self):
        current=native_materializer()
        for source in current.CURRENT_OWNER_PREINVERSE:
            live=(BASE.parents[1]/OWNER_V3_SOURCES[source]).read_bytes()
            actual=historical_owner_body(source,live)
            prior=current.current_owner_before_raw(actual,source)
            for body in (live,prior,actual+b"\n",actual.replace(current.CURRENT_OWNER_OPTIN,b"",1),
                         actual.replace(current.CURRENT_OWNER_OPTIN,current.CURRENT_OWNER_OPTIN*2,1)):
                with self.subTest(source=source,sha256=sha(body)),self.assertRaisesRegex(ValueError,"whole current-v3 owner"):
                    current.current_owner_before_raw(body,source)

    def test_other_owner_cannot_enter_finite_transition(self):
        current=native_materializer()
        source=next(iter(current.CURRENT_OWNER_PREINVERSE))
        with self.assertRaisesRegex(ValueError,"exact two-owner"):
            current.current_owner_before_raw((BASE.parents[1]/source).read_bytes(),"tools/compact-rust-backend/unlisted.py")

    def test_changed_frozen_kernel_or_data_refuses_before_loading(self):
        import scope76_current_context as frozen
        current=native_materializer()
        for changed in ("prepare_legacy_harness.py","derivation.json"):
            with self.subTest(changed=changed),tempfile.TemporaryDirectory() as directory:
                root=Path(directory).resolve()
                for name in ("prepare_legacy_harness.py","derivation.json"):
                    path=root/current.PREFIX/name;path.parent.mkdir(parents=True,exist_ok=True)
                    path.write_bytes((DATA.parent/name).read_bytes()+(b" "if name==changed else b""));path.chmod(0o644)
                with self.assertRaisesRegex(ValueError,"pin/body/mode"):
                    current._frozen_legacy_kernel(root,frozen.Snapshot())

    def test_aliased_frozen_kernel_refuses_before_loading(self):
        import scope76_current_context as frozen
        current=native_materializer()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();path=root/current.PREFIX/"prepare_legacy_harness.py"
            path.parent.mkdir(parents=True);path.symlink_to(DATA.with_name("prepare_legacy_harness.py"))
            with self.assertRaisesRegex(ValueError,"canonical current-tool"):
                current._frozen_legacy_kernel(root,frozen.Snapshot())

    def test_frozen_current_context_body_and_alias_refuse_before_loading(self):
        driver=native_materializer()
        name="tools/compact-rust-backend/scope76_current_context.py"
        for kind in ("body","alias"):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as directory:
                root=Path(directory).resolve();path=root/name;path.parent.mkdir(parents=True)
                if kind=="body":
                    body=(BASE.parents[1]/name).read_bytes()
                    path.write_bytes(body[:-1]+bytes([body[-1]^1]));path.chmod(0o644)
                else:path.symlink_to(BASE.parents[1]/name)
                with self.assertRaises(ValueError):driver._frozen_current_context(root)

    def test_all_five_bodies_equal_original_frozen_materialization(self):
        import scope76_current_context as frozen
        driver=native_materializer()
        with tempfile.TemporaryDirectory() as directory:
            root=historical_scope76_root(Path(directory).resolve()/"source")
            output=Path(directory).resolve()/"harness"
            hold=frozen.Snapshot()
            actual,receipts,data_pin=driver._prepare_current_bodies(root,output,hold)
            self.assertFalse(output.exists())  # Read-only seam never bypasses actual CLI identity/output guards.
            data,derive,_=driver._frozen_legacy_kernel(root,hold)
            generator=DATA.with_name("prepare_legacy_harness.py")
            tree=ast.parse(generator.read_bytes())
            main=next(node for node in tree.body if isinstance(node,ast.FunctionDef)and node.name=="main")
            loop=next(node for node in main.body if isinstance(node,ast.For)and isinstance(node.target,ast.Name)and node.target.id=="spec")
            start=next(i for i,node in enumerate(loop.body)if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id=="text"for t in node.targets))
            materialization=compile(ast.Module(body=loop.body[start:start+4],type_ignores=[]),str(generator),"exec")
            expected={}
            for spec,row in zip(data["specs"],receipts):
                source=(root/spec["source"]).read_bytes();original=source
                inverse=data["currentRoutingInverse"].get(spec["source"])
                if inverse is not None:
                    text=driver.current_owner_before_raw(source,spec["source"]).decode()
                    for edit in reversed(inverse["edits"]):
                        self.assertEqual(text[edit["start"]:edit["end"]],edit["old"])
                        text=text[:edit["start"]]+edit["new"]+text[edit["end"]:]
                    original=text.encode()
                    self.assertEqual(row["currentOwnerPreinverse"]["currentSHA256"],sha(source))
                else:self.assertIsNone(row["currentOwnerPreinverse"])
                self.assertEqual(row["actualOwnerSHA256"],sha(source))
                self.assertEqual(row["wholeSHA256"],spec["wholeSourceSHA256"])
                namespace=dict(template=derive(original,spec),root=root,spec=spec,ast=ast)
                exec(materialization,namespace)
                expected[spec["output"]]=namespace["text"].encode()
            scope=data["materializedScopeBytes"].encode()
            start=next(i for i,node in enumerate(main.body)if isinstance(node,ast.Assign)
                       and any(isinstance(t,ast.Subscript)and isinstance(t.value,ast.Name)and t.value.id=="prepared"
                               and isinstance(t.slice,ast.Constant)and t.slice.value=="bridge/scope.json"for t in node.targets))
            namespace=dict(prepared=expected,scope=scope,data=data,root=root,output=output)
            exec(compile(ast.Module(body=main.body[start:start+4],type_ignores=[]),str(generator),"exec"),namespace)
            self.assertEqual(set(actual),{"bridge/main.rs","owners/product.py","owners/literal.py","bridge/scope.json","build/Cargo.toml"})
            self.assertEqual(actual,expected)  # Exact whole bodies, not hashes alone or reconstructed guesses.
            hold.final()


if __name__=="__main__":unittest.main()
