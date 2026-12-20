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

"""Qualify selected maintained DID primitive reducers using exact local artifacts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import did_proof_gate as did
import did_reducer_proof as reducer
import local_parity_gate as common
import resolve_ledger_test_static as ledger_static
import reviewed_rust_capture as reviewed
import reducer_capture_source as capture_inputs

ROOT = common.ROOT
REGISTRY = ROOT / 'tools/compact-rust-backend/did_primitive_reducers.json'
CURRENT_CAPTURE_SCRIPT = ROOT / 'tools/compact-rust-backend/did_primitive_reducer_capture_runtime018.mjs'
FROZEN_LEDGER9_SOURCE = ROOT / 'tools/compact-rust-backend/reviewed-ledger9-reducer-source-05912594'
# The retained 0.17.0 captures were made at the published Rust AST base. Later
# Ledger 9 work changes these live runtime files; their reviewed capture must
# remain bound to the source bytes that actually produced it.
FROZEN_LEDGER9_RUNTIME = {
    'runtime/src/built-ins.ts':
        (FROZEN_LEDGER9_SOURCE / 'built-ins.ts',
         '89f0f6a65c7e62f85bbd88044e872d9d3555f6ebeb45dba460e1601c025f2a4b'),
    'runtime/src/compact-types.ts':
        (FROZEN_LEDGER9_SOURCE / 'compact-types.ts',
         '07328c4c793ef7c81171d9835c8535543959bfef1c1f67c730ed8fe65e7576f4'),
}
# The 0.18.0 capture was made before the grouped query-arm lowering refreshed
# these generated consumers. Keep their exact reviewed bytes for historical
# capture tests; validate_current_capture still checks live source and refuses
# to reuse the old capture for a changed compiler/runtime artifact.
FROZEN_RUNTIME018_GENERATED = {
    'tests-rust-backend/did-point-guard-reducer/lib.rs': (
        ROOT / 'tools/compact-rust-backend/reviewed-ledger9-runtime018-generated/did-point-guard-reducer-lib.rs',
        '218bfefe8d815ed7e561cdd1ab9b19b7e52bb93fe113be23b00957b91a1be937'),
    'tests-rust-backend/did-point-map-reducer/lib.rs': (
        ROOT / 'tools/compact-rust-backend/reviewed-ledger9-runtime018-generated/did-point-map-reducer-lib.rs',
        '1b5c1c0fecb896e42396a3b6448242adc96b12e509c8d7fc3760b1d3ca61b1c6'),
}
# Retained runtime0.18 capture provenance belongs to its recorded source epoch,
# not to the evolving current runtime. This domain is historical validation only;
# validate_current_capture below must continue to require live source identity.
FROZEN_RUNTIME018_SOURCE_COMMIT = '7685037c40127e8b9df42503a0c3504fba4379ff'
FROZEN_RUNTIME018_SOURCE_HASH = '1708969060e889380a8b19f5254e7a83d1edf1474474bd79c7b89b50cf3f0a27'
FROZEN_RUNTIME018_SOURCE_MANIFEST = ROOT / 'tools/compact-rust-backend/reviewed-ledger9-runtime018-source-7685037/source-manifest.json'
FROZEN_RUNTIME018_SOURCE_MANIFEST_SHA256 = 'd1056639f54c103874781929cdaceed62a88fa0e60cd2fd25753cb087542ecd7'
FROZEN_RUNTIME018_CAPTURE_SOURCE = {
    'runtime/src/built-ins.ts': (
        ROOT / 'tools/compact-rust-backend/reviewed-ledger9-runtime018-source-7685037/built-ins.ts',
        '889dc85176da18a351eb41fbe7f7e0fee28368627c39cc41e19d9d6c2febb808'),
    'runtime/src/compact-types.ts': (
        ROOT / 'tools/compact-rust-backend/reviewed-ledger9-runtime018-source-7685037/compact-types.ts',
        'e5573644425dfd8783bea2736971cc4eaf8eb3f455398f0b822aadfd00dd4fb3'),
}
GEOMETRY = {
    "point-digest": {"point_write_only": (7, 77), "pure_projection_only": (7, 95),
                     "scalar_control": (6, 49), "update": (7, 97)},
    "point-guard": {"check": (8, 128)},
    "alias-set": {"insert_control": (6, 38), "member_control": (7, 62),
                  "mutate": (8, 134), "remove_control": (6, 36)},
    "alias-digest": {"run": (7, 90)},
    "alias-guard": {"local_control": (6, 51), "run": (6, 51), "transitive_control": (6, 51)},
    "service-map": {"remove_service": (7, 60), "set_service": (8, 165)},
    "point-map": {"remove": (7, 60), "upsert": (8, 173)},
    "nested-map": {"remove": (7, 60), "upsert": (8, 154)},
    "enum-map": {"drop": (7, 60), "put": (8, 152)},
}


def require(condition, message):
    if not condition:
        raise common.GateError(message)


def read_json(path):
    value = json.loads(path.read_text())
    require(isinstance(value, dict), f'expected object: {path}')
    return value


def hashes(paths):
    return {str(p): common.sha256(p) for p in sorted(set(paths)) if p.is_file()}


def stable_file_set_hash(root, paths):
    """Hash logical paths and file bytes, independent of Nix store prefixes."""
    files = sorted(set(paths), key=lambda path: path.relative_to(root).as_posix())
    require(files and all(path.is_file() for path in files), 'reducer runtime closure file missing')
    digest = hashlib.sha256()
    for path in files:
        name = path.relative_to(root).as_posix().encode()
        digest.update(name + b'\0' + bytes.fromhex(common.sha256(path)) + b'\n')
    return digest.hexdigest()


def runtime_source_files():
    runtime = ROOT / 'runtime'
    return [*runtime.glob('*.json'), *runtime.glob('*.ss'),
            *(path for path in (runtime / 'src').rglob('*') if path.is_file()),
            ROOT / 'flake.nix', ROOT / 'flake.lock']


def runtime_source_hash():
    return stable_file_set_hash(ROOT, runtime_source_files())


def runtime_closure_hash(runtime):
    """Hash compiled Runtime plus every installed production dependency, including nested versions."""
    files = [runtime / 'package.json', runtime / 'package-lock.json',
             *(path for path in (runtime / 'dist').rglob('*') if path.is_file())]
    require(any(path.parent == runtime / 'dist' for path in files), 'reducer Runtime dist is empty')
    visited = set()
    queue = [(runtime, read_json(runtime / 'package.json'))]
    while queue:
        package, manifest = queue.pop()
        dependencies = {**manifest.get('dependencies', {}), **manifest.get('optionalDependencies', {})}
        for name in sorted(dependencies):
            candidate = None
            for ancestor in (package, *package.parents):
                if ancestor == runtime.parent:
                    break
                option = ancestor / 'node_modules' / name
                if (option / 'package.json').is_file():
                    candidate = option
                    break
            require(candidate is not None, f'reducer Runtime dependency missing: {name}')
            logical = candidate.relative_to(runtime).as_posix()
            if logical in visited:
                continue
            visited.add(logical)
            child = read_json(candidate / 'package.json')
            require(child.get('name') == name, f'reducer Runtime dependency identity differs: {name}')
            package_files = [path for path in candidate.rglob('*')
                             if path.is_file() and 'node_modules' not in path.relative_to(candidate).parts]
            require(package_files, f'reducer Runtime dependency has no files: {name}')
            files.extend(package_files)
            queue.append((candidate, child))
    return stable_file_set_hash(runtime, files)


def current_runtime_identity(runtime):
    return {'runtime_source_sha256': runtime_source_hash(),
            'runtime_closure_sha256': runtime_closure_hash(runtime)}


def reviewed_rows():
    value = read_json(REGISTRY)
    require(value.get('format') == 'compact-did-primitive-reducers/v1', 'unknown registry')
    rows = value['reducers']
    require(len(rows) == len({r['kind'] for r in rows}), 'duplicate reviewed reducer')
    for row in rows:
        require(row['proof_cases'] and len(row['proof_cases']) == len({c['case'] for c in row['proof_cases']}),
                'empty or duplicate proof cases')
        operations = {c['operation'] for c in row['operations']}
        require(operations and len(operations) == len(row['operations']), 'empty or duplicate operations')
        require(all(c['operation'] in operations for c in row['proof_cases']), 'unreviewed proof operation')
        for name in ('source', 'fixture'):
            path = Path(row[name])
            require(not path.is_absolute() and '..' not in path.parts, 'invalid registry path')
    return rows


def validate_summary(value, row, *, require_v3=False):
    version = 'v2' if require_v3 else 'v1'
    require(value.get('format') == f'compact-did-primitive-reducer-proof/{version}'
            and value.get('kind') == row['kind'], 'wrong reducer identity')
    require(value.get('status') == 'passed' and value.get('strictness') == 'default',
            'reducer failed default strictness')
    require(value.get('constructor_data_deployed') is True
            and value.get('constructor_execution_proved') is False, 'constructor boundary changed')
    calls = value.get('calls', [])
    require([{'case': c.get('case'), 'operation': c.get('operation')} for c in calls]
            == row['proof_cases'], 'missing, extra, duplicate or reordered proof case/operation')
    for call in calls:
        for flag in ('changed_binding_rejected', 'applied', 'recorded_state_matches', 'replay_unchanged'):
            require(call.get(flag) is True, f'missing {flag}')
        require(call.get('replay_refusal') == 'IntentAlreadyExists', 'wrong replay refusal')
        for count in ('proof_bytes', 'state_bytes'):
            require(type(call.get(count)) is int and call[count] > 0, f'missing {count}')
        if require_v3:
            reducer.validate_call(call)


def current_runtime_package():
    result = subprocess.run(['nix', 'eval', '--offline', '--raw', '.#runtime.package.outPath'],
                            cwd=ROOT, capture_output=True, text=True, check=False, timeout=60)
    require(result.returncode == 0, 'exact-source Nix Runtime path unavailable')
    runtime = (Path(result.stdout.strip()) / 'lib/node_modules/@midnight-ntwrk/compact-runtime').resolve(strict=True)
    source = read_json(ROOT / 'runtime/package.json')
    built = read_json(runtime / 'package.json')
    require(source.get('name') == built.get('name') == '@midnight-ntwrk/compact-runtime'
            and source.get('version') == built.get('version') == '0.18.0'
            and source.get('dependencies') == built.get('dependencies')
            and built['dependencies'].get('@midnightntwrk/onchain-runtime-v4') == '4.0.1',
            'current reducer Nix Runtime package differs from source')
    require((runtime / 'dist/built-ins.js').is_file(), 'current reducer Runtime builtins absent')
    return runtime


def validate_historical_capture(fixture):
    oracle = ROOT / fixture / "oracle"
    binding_path = oracle / "ledger9-binding.json"
    binding = reviewed.read_json(binding_path)
    retained = oracle / "ledger9-cases.json"
    historical = oracle / "cases.json"
    old_binding = oracle / "reviewed-rust-binding.json"
    require(binding.get("format") == "compact-ledger9-reducer-capture-binding/v1"
            and binding.get("compact_runtime") == "0.17.0"
            and binding.get("onchain_runtime") == "4.0.1", "Ledger 9 reducer capture binding differs")
    require(common.sha256(old_binding) == binding["ledger8_binding_sha256"]
            == reviewed.REVIEWED_BINDINGS[str(fixture)], "historical reducer binding changed")
    old_captures = reviewed.read_json(old_binding)["captures"]
    old_sha = [row["sha256"] for row in old_captures if row["file"] == historical.name]
    require(old_sha == [binding["ledger8_capture_sha256"]]
            and common.sha256(historical) == old_sha[0], "historical reducer capture changed")
    require(common.sha256(retained) == binding["ledger9_capture_sha256"],
            "historical reducer capture differs from exact reviewed Ledger 9 bytes")
    capture = reviewed.read_json(retained)
    require(capture["runtimeVersion"] == binding["compact_runtime"]
            and capture["runtimeJavaScriptSha256"] == binding["runtime_builtins_sha256"]
            and capture["generatedJavaScriptSha256"] == binding["generated_javascript_sha256"],
            "Ledger 9 reducer runtime or generated JavaScript identity changed")
    for row in capture["provenance"]:
        relative = reviewed.relative(row["path"])
        frozen = FROZEN_LEDGER9_RUNTIME.get(str(relative))
        if frozen is not None:
            source, expected_sha = frozen
            require(row["sha256"] == expected_sha,
                    f"reviewed reducer runtime identity changed: {relative}")
        else:
            source = ROOT / relative
        require(common.sha256(source) == row["sha256"], f"reducer capture source changed: {source}")
    return hashes([binding_path, retained, historical, old_binding,
                   *(source for source, _ in FROZEN_LEDGER9_RUNTIME.values())])


def validate_retained_runtime018_capture_sources():
    """Check historical source custody; never substitute it for live capture input."""
    manifest_path = FROZEN_RUNTIME018_SOURCE_MANIFEST
    require(common.sha256(manifest_path) == FROZEN_RUNTIME018_SOURCE_MANIFEST_SHA256,
            'historical runtime0.18 source manifest changed')
    manifest = read_json(manifest_path)
    require(manifest.get('format') == 'compact-reviewed-runtime018-capture-source/v1'
            and manifest.get('source_commit') == FROZEN_RUNTIME018_SOURCE_COMMIT
            and manifest.get('runtime_source_sha256') == FROZEN_RUNTIME018_SOURCE_HASH,
            'historical runtime0.18 source epoch differs')
    rows = manifest['source_files']
    names = [row['path'] for row in rows]
    require(len(rows) == 25 and names == sorted(set(names)),
            'historical runtime0.18 source roster differs')
    epoch = hashlib.sha256()
    for row in rows:
        epoch.update(row['path'].encode() + b'\0'
                     + bytes.fromhex(row['sha256']) + b'\n')
    require(epoch.hexdigest() == FROZEN_RUNTIME018_SOURCE_HASH,
            'historical runtime0.18 source epoch differs')
    require(manifest['physical_source_files'] == sorted(FROZEN_RUNTIME018_CAPTURE_SOURCE),
            'historical runtime0.18 physical source domain differs')
    pins = {row['path']: row for row in rows}
    for relative, (source, expected) in FROZEN_RUNTIME018_CAPTURE_SOURCE.items():
        require(pins[relative]['sha256'] == expected
                and source.stat().st_size == pins[relative]['bytes']
                and common.sha256(source) == expected,
                f'historical runtime0.18 capture source changed: {relative}')
    return hashes([manifest_path,
                   *(source for source, _ in FROZEN_RUNTIME018_CAPTURE_SOURCE.values())])


def validate_current_capture_record(binding, fields, capture, old_capture):
    require(binding == fields, 'current reducer source/runtime/artifact binding differs')
    require(capture.get('format') == 'compact-did-primitive-reducer-capture/v1' and
            capture.get('kind') == binding['kind'] and
            capture.get('runtimeVersion') == binding['compact_runtime'] and
            capture.get('runtimeJavaScriptSha256') == binding['runtime_builtins_sha256'] and
            capture.get('generatedJavaScriptSha256') == binding['generated_javascript_sha256'] and
            capture.get('captureSha256') == binding['capture_script_sha256'] and
            capture.get('cases') == old_capture.get('cases'),
            'current reducer capture differs from retained behavior or source')


def validate_current_capture(path, fixture, runtime, source, generated_js, kind, identity=None):
    historical_hashes = validate_historical_capture(fixture)
    oracle = ROOT / fixture / 'oracle'
    binding_path = oracle / 'ledger9-runtime0.18-binding.json'
    retained = oracle / 'ledger9-runtime0.18-cases.json'
    binding = read_json(binding_path)
    capture = read_json(path)
    old_capture = read_json(oracle / 'ledger9-cases.json')
    if identity is None:
        identity = current_runtime_identity(runtime)
    fields = {
        'format': 'compact-ledger9-reducer-capture-binding/v2',
        'kind': kind,
        'source_sha256': common.sha256(source),
        'historical_ledger9_binding_sha256': common.sha256(oracle / 'ledger9-binding.json'),
        'compact_runtime': '0.18.0',
        'onchain_runtime': '4.0.1',
        'runtime_package_sha256': common.sha256(runtime / 'package.json'),
        'runtime_builtins_sha256': common.sha256(runtime / 'dist/built-ins.js'),
        **identity,
        'generated_javascript_sha256': common.sha256(generated_js),
        'capture_script_sha256': common.sha256(CURRENT_CAPTURE_SCRIPT),
        'capture_sha256': common.sha256(retained),
    }
    require(path.read_bytes() == retained.read_bytes(),
            'fresh reducer capture differs from exact current reviewed bytes')
    validate_current_capture_record(binding, fields, capture, old_capture)
    for row in capture['provenance']:
        relative = reviewed.relative(row['path'])
        require(common.sha256(ROOT / relative) == row['sha256'],
                f'current reducer provenance source changed: {relative}')
    return {**historical_hashes, **hashes([binding_path, retained, source, generated_js,
            CURRENT_CAPTURE_SCRIPT, ROOT / 'runtime/package.json', runtime / 'package.json',
            runtime / 'dist/built-ins.js'])}


def source_inventory(rows):
    files = [REGISTRY, Path(__file__), Path(common.__file__), Path(ledger_static.__file__),
             Path(did.__file__), Path(reducer.__file__),
             Path(reviewed.__file__), Path(__file__).with_name('test_reviewed_rust_capture.py'),
             Path(capture_inputs.__file__), Path(__file__).with_name('test_reducer_capture_source.py'),
             ROOT/reviewed.SUPPORT,
             ROOT/'Cargo.toml', ROOT/'Cargo.lock', ROOT/'flake.nix', ROOT/'flake.lock',
             ROOT/'tools/compact-rust-proof-smoke/Cargo.toml',
             ROOT/'tools/compact-rust-backend/did_primitive_reducer_capture.mjs',
             CURRENT_CAPTURE_SCRIPT, *runtime_source_files(),
             ROOT/'tools/compact-rust-backend/did_primitive_reducer_cases.mjs',
             ROOT/'tools/compact-rust-backend/test_did_primitive_reducer_gate.py',
             ROOT/'tools/compact-rust-backend/check_fixture_outputs.py']
    files.extend(source for source, _ in FROZEN_LEDGER9_RUNTIME.values())
    for row in rows:
        files.append(ROOT/row['source'])
        files.append(ROOT/row['fixture']/'oracle/reviewed-rust-binding.json')
        files.extend((ROOT/row['fixture']).rglob('*'))
    for folder in ('runtime-rs', 'runtime-rs-macros', 'testkit-rs', 'tools/compact-rust-proof-smoke/src'):
        files.extend(p for p in (ROOT/folder).rglob('*') if p.suffix in ('.rs','.toml','.json'))
    files.extend(Path(reducer.__file__).with_name(name) for name in
                 ("test_did_reducer_proof.py", "current_fixture_test_support.py"))
    files.extend([Path(reducer.normal_units.__file__),
                  Path(reducer.normal_units.__file__).with_name("test_normal_unit_identity.py")])
    return hashes(files)


def run_gate(directory, compiler, scheme, target, selected, environment=None):
    rows = reviewed_rows()
    if selected:
        require(set(selected) <= {r['kind'] for r in rows}, 'unknown requested reducer')
        require(len(selected) == len(set(selected)), 'duplicate requested reducer')
        rows = [r for r in rows if r['kind'] in selected]
    require(rows, 'no reviewed reducers selected')
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    receipt = {'format':'compact-did-primitive-reducer-gate/v1', 'status':'failed',
               'commands':[], 'expected_reducers':[r['kind'] for r in rows], 'reducers':[]}
    env = dict(os.environ if environment is None else environment)
    try:
        for key in ('MIDNIGHT_PP','MIDNIGHT_LEDGER_TEST_STATIC_DIR'):
            require(bool(env.get(key)) and Path(env[key]).is_absolute() and Path(env[key]).is_dir(),
                    f'{key} must select an absolute existing directory')
        require("MIDNIGHT_PROOF_SERVER" not in env, "DID reducer gate requires local proving")
        zkir = shutil.which('zkir-v3', path=env.get('PATH'))
        require(zkir is not None, 'zkir-v3 missing')
        dust_files=[]
        for name,digest in ledger_static.FIXTURE_HASHES.items():
            path=Path(env['MIDNIGHT_LEDGER_TEST_STATIC_DIR'])/'dust'/name
            require(path.is_file() and common.sha256(path)==digest, f'Dust fixture mismatch: {name}')
            declaration=path.with_name(path.name+'.sha256')
            require(declaration.read_text().split()[0]==digest, f'Dust declaration mismatch: {name}')
            dust_files += [path,declaration]
        receipt['dust_fixture_hashes']=hashes(dust_files)
        receipt['source_hashes']=source_inventory(rows)
        receipt['normal_unit_identity_module']={'path':str(Path(reducer.normal_units.__file__).resolve()),
            'sha256':common.sha256(Path(reducer.normal_units.__file__))}
        receipt['git_head']=common.git_head()
        runtime = current_runtime_package()
        runtime_identity = current_runtime_identity(runtime)
        receipt['typescript_runtime'] = {'path': str(runtime),
            'package_sha256': common.sha256(runtime / 'package.json'),
            'builtins_sha256': common.sha256(runtime / 'dist/built-ins.js'),
            **runtime_identity}
        (directory/'bin').mkdir()
        components=receipt['components']={}
        for name,path in (('compactc',compiler),('compactc-scheme',scheme),('zkir',Path(zkir))):
            components[name]=common.stable_copy(path,directory/'bin'/name)
        env.update({'COMPACTC_SCHEME':components['compactc-scheme']['snapshot'],
                    'COMPACT_RUST_RUNTIME_DIR':str(ROOT),'CARGO_TARGET_DIR':str(target.resolve()),
                    'CARGO_INCREMENTAL':'0','RUSTUP_TOOLCHAIN':'1.99.0','PYTHONDONTWRITEBYTECODE':'1'})
        zkir = components["zkir"]["snapshot"]
        receipt["key_generation"] = {"mode": "direct-native-v3", "actual_zkir": zkir,
                                     "scope": "Fresh native keys and proofs."}
        def execute(argv,label,stdout_path=None):
            common.run([str(a) for a in argv],label,directory,receipt,env=env,stdout_path=stdout_path)
        receipt['current_fixture_bindings'] = {row['kind']: reducer.current_fixture_binding(
            ROOT, row['fixture'], row['source'], row['package']) for row in rows}
        packages=[arg for row in rows for arg in ('-p',row['package'])]
        execute(['cargo','+1.99.0','test','--locked','--offline',*packages], 'test-reducer-behavior')
        cargo_json = directory / 'proof-runner-cargo.jsonl'
        execute(['cargo','+1.99.0','build','--profile','proof-checks','--locked','--offline',
                 '-p','compact-rust-proof-smoke','--message-format=json'],'build-proof-runner',cargo_json)
        receipt['current_fixture_compiled_units'] = reducer.compiled_fixture_binding(
            cargo_json, list(receipt['current_fixture_bindings'].values()), target)
        receipt['current_fixture_artifact_hashes'] = {
            name: digest for unit in receipt['current_fixture_compiled_units'].values()
            for name, digest in unit['artifact_hashes'].items()}
        receipt['current_fixture_artifact_hashes'].update(hashes([cargo_json]))
        receipt['current_fixture_generated_hashes'] = {}
        components['proof-runner']=common.stable_copy(
            target.resolve()/'proof-checks/compact-rust-proof-smoke',directory/'bin/compact-rust-proof-smoke')
        runner=components['proof-runner']['snapshot']
        reducer.require_zkir_version(execute, zkir, directory / "zkir-version.txt")
        selected_k = {GEOMETRY[row["kind"]][operation["operation"]][0]
                      for row in rows for operation in row["operations"]}
        receipt["parameter_hashes"] = reducer.prepare_parameters(
            execute, receipt, runner, directory / "proof-material.json", Path(env["MIDNIGHT_PP"]), selected_k)
        receipt['source_inputs'] = []
        for row in rows:
            kind=row['kind']; output=directory/kind
            source = ROOT / row["source"]
            expected_path, expected_sha = capture_inputs.SOURCES[kind]
            require(row["source"] == expected_path and common.sha256(source) == expected_sha
                    == receipt["source_hashes"][str(source)], f"{kind}: capture source closure changed")
            receipt["source_inputs"].append({"kind": kind, "path": str(source), "sha256": expected_sha})
            execute([components['compactc']['snapshot'],'--target','ts','--target','rust',
                     '--feature-zkir-v3','--skip-zk','--rust-runtime-root',ROOT,source,output], f'{kind}-compile')
            execute(['rustfmt','--edition','2024',output/'contract/lib.rs'],f'{kind}-format')
            require((output/'contract/lib.rs').read_bytes()==(ROOT/row['fixture']/'current_generated.rs').read_bytes(),
                    f'{kind}: generated fixture stale')
            receipt['current_fixture_generated_hashes'].update(reducer.current_output_binding(
                ROOT, output, receipt['current_fixture_bindings'][kind]))
            report=read_json(output/'contract/rust-capabilities.json')
            common.validate_report(report,ROOT/row['source'])
            cap=common.proof_cross_tab(report,read_json(output/'compiler/contract-info.json'),ROOT/row['source'])
            for operation in row['operations']:
                selected_cap=[c for c in cap if c['name']==operation['operation']]
                require(len(selected_cap)==1 and all(selected_cap[0].get(k) is True for k in ('proof','recorded','observed_call')),
                        f'{kind}: selected operation is not proof/recording applicable')
            capture=directory/f'{kind}-capture.json'
            execute(['node',CURRENT_CAPTURE_SCRIPT,kind,
                     output/'contract/index.js',runtime],f'{kind}-capture',capture)
            binding_hashes = validate_current_capture(capture, row['fixture'], runtime, source,
                                                     output/'contract/index.js', kind, runtime_identity)
            generated = reducer.generated_hashes(output)
            generated.update(hashes([output / "contract/index.js"]))
            model = reducer.model(execute, receipt, zkir, output, GEOMETRY[kind])
            artifacts=[]
            for selection in row['operations']:
                operation=selection['operation']
                reducer.keygen(execute, receipt, zkir, output, operation, model[operation],
                               f'{kind}-{operation}-keygen')
                artifacts.extend(output/f'{folder}/{operation}.{ext}' for folder,ext in [('keys','prover'),('keys','verifier'),('zkir','zkir'),('zkir','bzkir')])
            before=hashes(reducer.checked_file(path) for path in artifacts)
            execute([runner,'--did-primitive-reducer',kind,output],f'{kind}-prove')
            summary=read_json(output/'proof-result.json')
            validate_summary(summary, row, require_v3=True)
            results=[output/'proof-result.json', reducer.checked_file(output/'reducer-deployment.bin'),
                     reducer.checked_file(output/'reducer-ledger-after-deploy.bin')]
            for call in summary['calls']:
                results.extend(reducer.proof_artifacts(output, call["case"], call, call["state_bytes"]))
            require(hashes(artifacts)==before,f'{kind}: proof material changed')
            receipt['reducers'].append({'kind':kind,'summary':summary,'capabilities':report,
                                        'artifact_hashes':before,'result_hashes':hashes(results+[capture]),
                                        'generated_hashes':generated,'binding_hashes':binding_hashes,
                                        'geometry':model})
        require([r['kind'] for r in receipt['reducers']]==receipt['expected_reducers'],'incomplete reducer results')
        for result in receipt['reducers']:
            for field in ('artifact_hashes','result_hashes','generated_hashes','binding_hashes'):
                did.unchanged(result[field])
        did.unchanged(receipt["parameter_hashes"])
        did.unchanged(receipt["dust_fixture_hashes"])
        require(current_runtime_identity(runtime) == runtime_identity,
                'current reducer Runtime source or dependency closure changed')
        for binding in receipt['current_fixture_bindings'].values():
            did.unchanged(binding['source_hashes'])
        did.unchanged(receipt['current_fixture_artifact_hashes'])
        did.unchanged(receipt['current_fixture_generated_hashes'])
        require(source_inventory(rows)==receipt['source_hashes'] and common.git_head()==receipt['git_head'],
                'source or HEAD changed during gate')
        require(all(common.sha256(Path(r['snapshot']))==r['sha256'] for r in components.values()),'tool changed')
        receipt['status']='passed'
    except (common.GateError,OSError,ValueError,KeyError,IndexError,TypeError,
            subprocess.SubprocessError) as error:
        receipt['error']=str(error)
    finally:
        (directory/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ('compiler','scheme','target','output'):
        parser.add_argument('--'+flag,type=Path,required=True)
    parser.add_argument('--only',action='append',default=[])
    args=parser.parse_args()
    receipt=run_gate(args.output,args.compiler,args.scheme,args.target,args.only)
    print(json.dumps({'status':receipt['status'],'error':receipt.get('error')}))
    return 0 if receipt['status']=='passed' else 1


if __name__=='__main__':
    sys.exit(main())
