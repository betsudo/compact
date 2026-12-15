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
"""Same-source fresh Scope76 transport, not runtime/native/proof qualification.

The reviewed driver supplies actual Cargo outcomes. Root authenticates the actor
peer/admission externally; this module checks their joins, not signatures. Old
v1/v2 retained ARM contexts use their unchanged guard, never this adapter.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "tools/compact-rust-backend/tests/vector-family-current/legacy-harness/"
SCHEMA = "fresh-scheme-private-scope76-runtime-context/v3"
BUILD_SCHEMA = "actual-same-source-scope76-tools-build/v1"
ACTOR_VERDICT = "ACCEPT_FRESH_SAME_SOURCE_SCOPE76_ACTOR_SOURCE_ONLY"
JSON_LIMIT = 4 * 1024**2
CARGO_METADATA_LIMIT = 8 * 1024**2


def require(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Snapshot:
    def __init__(self):
        self.states = {}

    def file(self, path, expected=None, *, body=False, _cargo_metadata=False):
        path = Path(path)
        require(path.is_absolute() and path.resolve(strict=True) == path, "canonical current-tool file required")
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_size <= 64 * 1024**2,
                "bounded ordinary current-tool file required")
        require(not body or before.st_size <= (CARGO_METADATA_LIMIT if _cargo_metadata else JSON_LIMIT),
                "bounded Cargo metadata required" if _cargo_metadata else "bounded current-tool metadata required")
        stamp = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        sha, chunks, count = hashlib.sha256(), [], 0
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            require(stamp(os.fstat(fd)) == stamp(before), "current-tool file rebound")
            while raw := os.read(fd, 1024**2):
                count += len(raw)
                require(count <= before.st_size, "current-tool file grew during read")
                sha.update(raw)
                if body:
                    chunks.append(raw)
            require(stamp(os.fstat(fd)) == stamp(before) == stamp(path.lstat()), "current-tool file changed during read")
        finally:
            os.close(fd)
        value = dict(path=str(path), bytes=before.st_size, sha256=sha.hexdigest(), mode=stat.S_IMODE(before.st_mode))
        require(expected is None or value == expected, "current-tool pin/body/mode differs")
        require(str(path) not in self.states or self.states[str(path)] == stamp(before), "current-tool input changed after use")
        self.states[str(path)] = stamp(before)
        return (value, b"".join(chunks)) if body else value

    def obj(self, value):
        path = value["path"] if isinstance(value, dict) else value
        pin, raw = self.file(path, value if isinstance(value, dict) else None, body=True)
        result = json.loads(raw)
        require(isinstance(result, dict), "current-tool metadata object required")
        return result

    def cargo_metadata(self, pin, *, role):
        require(role in ("bridge", "backend"), "only two actual Cargo metadata roles admit8MiB")
        require(isinstance(pin, dict) and set(pin)=={"path","bytes","sha256","mode"}, "whole Cargo metadata role pin required")
        _, raw = self.file(pin["path"], pin, body=True, _cargo_metadata=True)
        result = json.loads(raw)
        require(isinstance(result, dict), "Cargo metadata object required")
        return result

    def final(self):
        for name, state in self.states.items():
            s = Path(name).lstat()
            require(state == (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),
                    "current-tool input changed after validation")


def fresh_source_rows(root, harness):
    root, harness = Path(root), Path(harness)
    hold = Snapshot()
    recipe = hold.obj(root / ".github/scheme-ci/current.json")
    rows = recipe["source69"]
    require(len(rows) == 69 and len({row["path"] for row in rows}) == 69, "exact current69 roster required")
    paths = {p for directory in (root/"tools/compact-rust-backend/src",root/"runtime-rs",root/"runtime-rs-macros",harness/"bridge")
             for p in directory.rglob("*") if p.is_file()}
    paths.update(root/name for name in ("tools/compact-rust-backend/Cargo.toml","tools/compact-rust-backend/Cargo.lock",
                 "Cargo.lock",".github/scheme-ci/current.json"))
    for row in rows:
        name=Path(row["path"])
        require(not name.is_absolute() and ".." not in name.parts, "confined current69 path required")
        paths.add(root/name)
    result = {str(path):{k:v for k,v in hold.file(path).items() if k != "path"} for path in sorted(paths)}
    require(len(result) <= 4096, "finite current-tool source roster required")
    hold.final()
    return result


def source69(root, rows):
    value=json.loads((Path(root)/".github/scheme-ci/current.json").read_bytes())["source69"]
    measured=[dict(path=row["path"],bytes=rows[str(Path(root)/row["path"])]["bytes"],
                   sha256=rows[str(Path(root)/row["path"])]["sha256"]) for row in value]
    return canonical(measured)


def identity(root):
    def git(*args):
        return subprocess.check_output(["git","--no-optional-locks","-c","core.preloadIndex=false","-C",str(root),*args],text=True).strip()
    require(not git("status","--porcelain"),"current-tool context requires actual clean source")
    return git("rev-parse","HEAD"),git("rev-parse","HEAD^{tree}")


def actual_platform():
    value=dict(system=platform.system(),machine=platform.machine())
    require(value["system"] == "Linux" and value["machine"] in ("aarch64","x86_64"), "fresh tools require actual Linux ARM64 or X64 host")
    return value


def _build_inputs(root, harness, receipt, hold):
    require(receipt["schema"] == BUILD_SCHEMA and receipt["status"] == "BUILT_NOT_RUNTIME_QUALIFIED"
            and receipt["platform"] == actual_platform()
            and identity(root)==(receipt["sourceHead"],receipt["sourceTree"]), "fresh current tool build/host/head/tree role required")
    rows=fresh_source_rows(root,harness)
    require(receipt["sourceRows"] == rows and receipt["source69SHA256"] == source69(root,rows), "actual same-source rows/69 differ from build")
    for name,pin in receipt["sourceRows"].items():
        hold.file(name,dict(path=name,**pin))
    expected={"derivation":root/PREFIX/"derivation.json","generator":root/PREFIX/"prepare_legacy_harness.py",
              "harnessReceipt":harness/"derivation-receipt.json"}
    for role,path in expected.items():
        require(receipt[role]["path"] == str(path), "fresh derivation/generator role differs")
        hold.file(path,receipt[role])
    derivation=hold.obj(receipt["derivation"])
    scope=hold.file(harness/"bridge/scope.json",body=True)[1]
    require(hashlib.sha256(scope).hexdigest()==derivation["scopeSHA256"]
            and scope==derivation["materializedScopeBytes"].encode(), "exact unchanged Scope76 body required")
    generated=hold.obj(receipt["harnessReceipt"])
    require(generated["sourceHead"] == receipt["sourceHead"] and generated["sourceTree"] == receipt["sourceTree"]
            and generated["sourceRoot"] == str(root) and generated["harnessRoot"] == str(harness)
            and generated["derivationSHA256"] == receipt["derivation"]["sha256"], "actual same-head generated harness required")
    for name,row in generated["files"].items():
        pin=hold.file(harness/name)
        require(pin["sha256"] == row["sha256"] and pin["bytes"] == row["bytes"], "materialized harness body differs")
    recipe_paths={"manifest":harness/"build/Cargo.toml","lock":harness/"build/Cargo.lock",
                  "rootLock":root/"Cargo.lock","backendLock":root/"tools/compact-rust-backend/Cargo.lock"}
    require(set(receipt["buildRecipe"]) == set(recipe_paths), "exact fresh build/lock recipe roles required")
    for role,path in recipe_paths.items():
        require(receipt["buildRecipe"][role]["path"] == str(path), "fresh build recipe path differs")
        hold.file(path,receipt["buildRecipe"][role])
    import current_vector_family_sources as family
    require(family.ROOT == root, "public recipe must authenticate actual current source root")
    recipe=hold.obj(receipt["publicRecipe"])
    states=family._recipe(Path(receipt["publicRecipe"]["path"]),receipt["sourceHead"],receipt["sourceTree"])
    require(receipt["scheme"]["path"] == recipe["compactc-scheme"]["path"]
            and receipt["scheme"]["sha256"] == recipe["compactc-scheme"]["sha256"], "same-head public Scheme role required")
    hold.file(receipt["scheme"]["path"],receipt["scheme"])
    for name in states:
        hold.file(name)
    commands={row["label"]:row for row in receipt["commands"]}
    require(len(commands) == len(receipt["commands"]) and {"build-bridge","build-stdin"} <= set(commands)
            and all(row["exit"] == 0 for row in commands.values()), "actual successful fresh build commands required")
    require(set(receipt["metadata"]) == {"bridge","backend"} and set(receipt["artifacts"]) == {"bridge","stdinEmitter"}, "exact two fresh artifact/metadata roles required")
    for role,label,manifest,src,target,meta_role in (("bridge","build-bridge",harness/"build/Cargo.toml",harness/"bridge/main.rs","compact-vector-legacy-ast-sdk-qualifier","bridge"),
            ("stdinEmitter","build-stdin",root/"tools/compact-rust-backend/Cargo.toml",root/"tools/compact-rust-backend/src/main.rs","compact-rust-backend","backend")):
        row=commands[label];argv=row["command"]
        require(Path(row["cwd"]).resolve(strict=True)==Path(row["cwd"])
                and all(flag in argv for flag in ("--locked","--offline","--message-format=json"))
                and argv[argv.index("--manifest-path")+1] == str(manifest), "exact locked/offline fresh build recipe required")
        metadata=hold.cargo_metadata(receipt["metadata"][meta_role],role=meta_role);packages=[p for p in metadata["packages"] if p["manifest_path"] == str(manifest)]
        require(len(packages)==1 and any(t["name"] == target and t["src_path"] == str(src) for t in packages[0]["targets"]), "actual Cargo metadata source role differs")
        for stream in ("stdout","stderr"):hold.file(row[stream]["path"],row[stream])
        raw=hold.file(row["stdout"]["path"],row["stdout"],body=True)[1]
        events=[json.loads(line) for line in raw.splitlines() if line.strip()]
        pin=receipt["artifacts"][role];hold.file(pin["path"],pin)
        require(any(e.get("reason")=="compiler-artifact" and e.get("package_id")==packages[0]["id"]
                    and e.get("target",{}).get("src_path")==str(src) and e.get("target",{}).get("name")==target
                    and e.get("executable")==pin["path"] for e in events), "fresh ELF must be the actual Cargo artifact for this source")
        with Path(pin["path"]).open("rb") as stream:header=stream.read(20)
        machine=183 if receipt["platform"]["machine"]=="aarch64" else 62
        require(pin["mode"] & 0o111 and len(header)==20 and header[:6]==b"\x7fELF\x02\x01"
                and int.from_bytes(header[18:20],"little")==machine, "fresh ELF machine must match actual host; no ARM/X64 relabel")
    return rows,recipe


def build_receipt(root,harness,head,tree,public_recipe,scheme,commands,metadata,artifacts,output):
    root,harness=Path(root),Path(harness);hold=Snapshot();rows=fresh_source_rows(root,harness)
    pins=lambda values:{name:hold.file(path) for name,path in values.items()}
    result=dict(schema=BUILD_SCHEMA,status="BUILT_NOT_RUNTIME_QUALIFIED",sourceHead=head,sourceTree=tree,
        platform=actual_platform(),source69SHA256=source69(root,rows),sourceRows=rows,
        derivation=hold.file(root/PREFIX/"derivation.json"),generator=hold.file(root/PREFIX/"prepare_legacy_harness.py"),
        harnessReceipt=hold.file(harness/"derivation-receipt.json"),publicRecipe=hold.file(public_recipe),scheme=hold.file(scheme),
        buildRecipe=pins(dict(manifest=harness/"build/Cargo.toml",lock=harness/"build/Cargo.lock",rootLock=root/"Cargo.lock",backendLock=root/"tools/compact-rust-backend/Cargo.lock")),
        metadata=pins(metadata),artifacts=pins(artifacts),commands=[dict(row,stdout=hold.file(row["stdout"]),stderr=hold.file(row["stderr"]),cwd=str(row["cwd"])) for row in commands])
    _build_inputs(root,harness,result,hold);hold.final()
    path=Path(output);require(not path.exists() and path.parent.resolve(strict=True)==path.parent,"exclusive build receipt output required")
    with path.open("x") as stream:stream.write(json.dumps(result,indent=2)+"\n")
    hold.final();return result


def fresh_context(root,harness,output,head,tree,build_receipt,original_receipt,scheme,ts_runtime,admission,actor_peer,plan_sha256,*,public_recipe):
    root,harness,output=Path(root),Path(harness),Path(output);hold=Snapshot()
    receipt=hold.obj(build_receipt);_build_inputs(root,harness,receipt,hold)
    require(receipt["sourceHead"]==head and receipt["sourceTree"]==tree and receipt["publicRecipe"]==hold.file(public_recipe)
            and receipt["publicRecipe"]==hold.file(original_receipt)
            and receipt["scheme"]==hold.file(scheme),"fresh context must use one current build/head/public recipe")
    result=dict(schema=SCHEMA,status="built_not_runtime_qualified",owner_head=head,owner_tree=tree,source69_sha256=receipt["source69SHA256"],
        source69_issued=False,harness_root=str(harness),output_root=str(output),platform=receipt["platform"],source_rows=receipt["sourceRows"],
        build_receipt=hold.file(build_receipt),public_recipe=hold.file(public_recipe),original_recipe=hold.file(original_receipt),
        scheme=hold.file(scheme),ts_runtime=str(Path(ts_runtime)),owner_plan_sha256=plan_sha256,
        owner_execution_admission=hold.file(admission),owner_actor_source_peer=hold.file(actor_peer),nativeQualification=False)
    hold.final();return result


class OwnerBinding:
    def __init__(self,context,root,harness,output,head,tree,owner_source,original_receipt,ts_runtime):
        self.context=context;self.root=Path(root);self.harness=Path(harness);self.output=Path(output);self.hold=Snapshot()
        self.head,self.tree=head,tree;self.owner_source=Path(owner_source)
        require(all(p.is_absolute() and p.resolve(strict=True)==p for p in (self.root,self.harness))
                and not self.harness.is_relative_to(self.root/"tools")
                and not self.output.is_relative_to(self.harness),"canonical distinct current source/harness/owner output required")
        require(context["schema"]==SCHEMA and context["status"]=="built_not_runtime_qualified" and context["nativeQualification"] is False
                and context["owner_head"]==head and context["owner_tree"]==tree and context["platform"]==actual_platform()
                and context["harness_root"]==str(harness) and context["output_root"]==str(output)
                and context["ts_runtime"]==str(Path(ts_runtime)),"explicit same-source owner context required")
        require(context["original_recipe"]==context["public_recipe"]==self.hold.file(original_receipt),
                "v3 original compiler receipt is the same current public recipe; no retained95 dependency")
        self.receipt=self.hold.obj(context["build_receipt"])
        rows,recipe=_build_inputs(self.root,self.harness,self.receipt,self.hold)
        require(rows==context["source_rows"] and self.receipt["source69SHA256"]==context["source69_sha256"]
                and self.receipt["sourceHead"]==head and self.receipt["sourceTree"]==tree
                and self.receipt["publicRecipe"]==context["public_recipe"] and self.receipt["scheme"]==context["scheme"],"current build/owner rows/head/tree/package roles differ")
        admission=self.hold.obj(context["owner_execution_admission"]);peer=self.hold.obj(context["owner_actor_source_peer"])
        require(admission["rootGO"] is True and admission["sourceHead"]==head and admission["sourceTree"]==tree
                and admission["planSHA256"]==peer["inputPlanSHA256"]==context["owner_plan_sha256"]
                and admission["actorSourceAcceptedSHA256"]==context["owner_actor_source_peer"]["sha256"]
                and peer["verdict"]==ACTOR_VERDICT,"independent same-source actor Source/Root admission required")
        generated=self.hold.obj(self.receipt["harnessReceipt"])
        relative=self.owner_source.relative_to(self.harness).as_posix()
        require(relative in ("owners/product.py","owners/literal.py") and relative in generated["files"], "exact materialized original owner source required")
        owner=self.hold.file(self.owner_source)
        require(owner["sha256"]==generated["files"][relative]["sha256"], "materialized owner source changed")
        self.compiler=Path(self.receipt["artifacts"]["bridge"]["path"]);self.emitter=Path(self.receipt["artifacts"]["stdinEmitter"]["path"])
        self.scheme=Path(context["scheme"]["path"]);self.public_compiler=Path(recipe["compactc"]["path"])
        self.build_receipt=Path(context["build_receipt"]["path"]);self.recipe_path=Path(context["public_recipe"]["path"])
        self.final()

    @property
    def inputs(self):return [Path(name) for name in self.hold.states]

    def final(self):
        require(identity(self.root)==(self.head,self.tree) and fresh_source_rows(self.root,self.harness)==self.context["source_rows"],
                "fresh Source identity/namespace/body/mode changed after use")
        self.hold.final()
