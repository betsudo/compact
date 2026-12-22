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

"""Two explicit current consumers; no producer, resolver, updater or executor.

Root owns Software admission, whole execution closure and fresh bounded commands.
Empty sidecar entries are UNREGISTERED, never a successful current qualification.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import os
import re
import stat
import tomllib

import fixture_inventory as inventory
import source_consumer_gate as custody
import normal_unit_identity as normal

SCHEMA = 'compact-first-two-current-artifacts/v1'
FAMILIES = {
    name: dict(original=f'examples/rust_backend/effect_plan_{name}.compact',
               directory='tools/compact-rust-backend/current-consumers/'+name.replace('_','-'),
               package='compact-rust-current-'+name.replace('_','-')+'-fixture',
               support='tests-rust-backend/effect-plan-'+name.replace('_','-')+'-source/support.rs')
    for name in ('owned_calls','owned_values')
}
ENTRY_KEYS = {'family','currentSourceSHA256','compilerCommit','compilerSourceRoster',
              'producerResult','producerManifest','producerPlan','producerSource','producerAdmission','compilerArtifacts','producerPhase','outputPrefix',
              'formatResult','assets','programs','consumerInputs','sdkInputs'}
PIN_KEYS = {'path','bytes','sha256'}
EPOCH_PIN_KEYS = frozenset(('compilerSourceRoster','compilerArtifacts','producerPlan',
                            'producerSource','producerAdmission','producerResult','producerManifest'))
# original291/readability-v1; exact reviewed ownership/consumer revision.
# Historical original291/delivery-v1 remains evidence, never a fallback.
# See doc/rust/qualification/original291-readability-v1.md.
ORIGINAL_FIELDS_SHA256 = '58358d42081dcbd96bc52eda0c0c344a85cf3aa7564b149cdffb9e19102b5991'
COMPILER_PATHS = frozenset(('compiler/analysis-passes.ss', 'compiler/circuit-passes.ss', 'compiler/compact-reference-proto.mdx', 'compiler/compactc.ss', 'compiler/compiler-version.ss', 'compiler/config-params.ss', 'compiler/contract-entry-point.ss', 'compiler/export-keywords.ss', 'compiler/fake-src.ss', 'compiler/field.ss', 'compiler/fixup-compact.ss', 'compiler/fixup-test.ss', 'compiler/fixup.ss', 'compiler/format-compact.ss', 'compiler/formatter-test.ss', 'compiler/formatter.ss', 'compiler/frontend-passes.ss', 'compiler/go', 'compiler/json.ss', 'compiler/langs.ss', 'compiler/language-version.ss', 'compiler/ledger-version.ss', 'compiler/ledger.ss', 'compiler/lexer.ss', 'compiler/lparser-to-lsrc.ss', 'compiler/lparser.ss', 'compiler/manifest-passes.ss', 'compiler/midnight-ledger.ss', 'compiler/midnight-natives.ss', 'compiler/nanopass-extension.ss', 'compiler/natives.ss', 'compiler/parser.ss', 'compiler/pass-helpers.ss', 'compiler/passes.ss', 'compiler/program-common.ss', 'compiler/runtime-version.ss', 'compiler/rust-ir-passes.ss', 'compiler/rust-origin-budgets.ss', 'compiler/rust-source-origins.ss', 'compiler/rust-vector-indices.ss', 'compiler/save-contract-info-passes.ss', 'compiler/snippet-helpers.ss', 'compiler/sourcemaps.ss', 'compiler/standard-library-aliases.ss', 'compiler/standard-library.compact', 'compiler/test-rust-vector-indices.ss', 'compiler/test.ss', 'compiler/typescript-passes.ss', 'compiler/update-test.ss', 'compiler/utils.ss', 'compiler/version.ss', 'compiler/vm.ss', 'compiler/zkir-passes.ss', 'compiler/zkir-v3-passes.ss', 'flake.nix', 'runtime/extract-version.ss', 'runtime/package.json', 'srcMaps/test-vlq.ss', 'srcMaps/test.sh', 'srcMaps/vlq.ss', 'test-center/package.json', 'third_party/compiler/command-line-parsing.ss', 'third_party/compiler/datatype-aux.chezscheme.sls', 'third_party/compiler/datatype.ss', 'third_party/compiler/ez-grammar.ss', 'third_party/compiler/html.ss', 'third_party/compiler/markdown.ss', 'third_party/compiler/state-case.ss', 'third_party/compiler/streams.ss'))


def require(value, message):
    if not value:
        raise ValueError(message)


def ordinary(root, relative):
    root = Path(root)
    require(root.is_absolute(), 'absolute Software root required')
    for part in reversed((root, *root.parents)):
        require(stat.S_ISDIR(part.lstat().st_mode), 'Software root ancestor alias')
    path = Path(relative)
    require(isinstance(relative, str) and relative and not path.is_absolute()
            and not set(path.parts) & {'.','..'}, 'unsafe Software path')
    current = root
    for index, part in enumerate(path.parts):
        current /= part
        value = current.lstat()
        require(stat.S_ISDIR(value.st_mode) if index < len(path.parts)-1 else
                stat.S_ISREG(value.st_mode) and value.st_nlink == 1,
                'Software input alias, link or special file')
    return current


def read(root, relative):
    path = ordinary(root, relative)
    parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in Path(relative).parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent); parent = child
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        a = os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= 64*1024**2,
                'unbounded or linked Software input')
        with os.fdopen(os.dup(fd),'rb') as stream:
            data = stream.read()
        b = os.fstat(fd)
        require((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) ==
                (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns), 'Software input changed during read')
        return data
    finally:
        os.close(fd)


def pin(root, row):
    require(isinstance(row, dict) and set(row) == PIN_KEYS and type(row['bytes']) is int
            and row['bytes'] >= 0 and isinstance(row['sha256'],str)
            and re.fullmatch('[0-9a-f]{64}',row['sha256']), 'incomplete Software pin')
    data = read(root,row['path'])
    require(len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'],
            'Software pin changed: '+row['path'])
    return data


@dataclass(frozen=True)
class CompilerEpochExpectation:
    """Explicit Root authority, separate from sidecar/result metadata; no default epoch.

    Root must verify admission authenticity and all Software pins before supplying
    this value. JSON consistency is not signature or execution qualification.
    """
    compiler_commit: str
    source_commit: str
    source_root: Path
    source_root_identity: tuple
    pin_bytes: bytes

    @property
    def pins(self):
        return json.loads(self.pin_bytes)


def check_epoch_root(root, expectation):
    import current_artifact_composite_gate as composite
    if isinstance(expectation,composite.CompositeEpochExpectation):
        return composite.check_epoch_root(root,expectation)
    require(isinstance(expectation,CompilerEpochExpectation), 'explicit Root compiler expectation required')
    require(isinstance(expectation.compiler_commit,str)
            and re.fullmatch('[0-9a-f]{40}',expectation.compiler_commit)
            and isinstance(expectation.source_commit,str)
            and re.fullmatch('[0-9a-f]{40}',expectation.source_commit), 'invalid admitted compiler/Source epoch')
    require(isinstance(expectation.source_root,Path) and root.is_absolute()
            and root == Path(os.path.normpath(str(root))) == expectation.source_root,
            'admitted Source root differs')
    value=root.lstat()
    require(type(expectation.source_root_identity) is tuple
            and len(expectation.source_root_identity) == 4
            and all(type(v) is int for v in expectation.source_root_identity)
            and stat.S_ISDIR(value.st_mode)
            and (value.st_dev,value.st_ino,value.st_uid,value.st_mode) == expectation.source_root_identity,
            'admitted Source root identity changed')
    require(type(expectation.pin_bytes) is bytes, 'immutable admitted compiler pins required')
    pins=expectation.pins
    require(isinstance(pins,dict) and set(pins) == EPOCH_PIN_KEYS, 'incomplete admitted compiler pins')
    for row in pins.values():
        require(isinstance(row,dict) and set(row) == PIN_KEYS and type(row['bytes']) is int
                and row['bytes'] >= 0 and isinstance(row['path'],str)
                and isinstance(row['sha256'],str) and re.fullmatch('[0-9a-f]{64}',row['sha256']),
                'incomplete admitted compiler pin')


def sdk_walk_error(error):
    raise error


@dataclass(frozen=True)
class CurrentBinding:
    root: Path
    registration: object
    entry_bytes: bytes
    pin_bytes: bytes
    root_identity: tuple
    compiler_epoch_expectation: CompilerEpochExpectation

    @property
    def entry(self):
        return json.loads(self.entry_bytes)

    @property
    def pins(self):
        return tuple(json.loads(self.pin_bytes))


def unchanged(binding):
    check_epoch_root(binding.root,binding.compiler_epoch_expectation)
    value = binding.root.lstat()
    require((value.st_dev,value.st_ino,value.st_uid,value.st_mode) == binding.root_identity,
            'current Software root changed')
    custody.check_input_fingerprints([binding.registration])
    for row in binding.pins:
        pin(binding.root,row)
    import current_artifact_composite_gate as composite
    if isinstance(binding.compiler_epoch_expectation,composite.CompositeEpochExpectation):
        composite.check_namespace(binding)


def validate_entry(root, entry, registration, *, compiler_epoch_expectation):
    root = Path(root)
    import current_artifact_composite_gate as composite
    if isinstance(compiler_epoch_expectation,composite.CompositeEpochExpectation):
        return composite.validate_entry(root,entry,registration,compiler_epoch_expectation)
    check_epoch_root(root,compiler_epoch_expectation)
    require(isinstance(entry,dict) and set(entry) == ENTRY_KEYS, 'partial or unknown current binding')
    require(entry['family'] in FAMILIES, 'unknown current family')
    family = FAMILIES[entry['family']]
    require(registration.source == root/family['original'] and registration.current_source is not None,
            'current binding needs its exact paired original')
    require(registration.current_source_sha256 == entry['currentSourceSHA256']
            and registration.current_source == root/str(Path(family['original']).with_suffix('.ledger9.compact')),
            'current Source identity differs')
    custody.check_input_fingerprints([registration])
    require(entry['compilerCommit'] == compiler_epoch_expectation.compiler_commit, 'unreviewed current compiler')
    require(all(entry[key] == row for key,row in compiler_epoch_expectation.pins.items()),
            'current metadata differs from admitted compiler pins')
    pins = []
    def data(row):
        value = pin(root,row); pins.append(row); return value
    def obj(row):
        value = json.loads(data(row)); require(isinstance(value,dict), 'metadata object required'); return value
    local = family['directory']+'/current/'
    for key, name in [('compilerSourceRoster','compiler-source69.json'),('producerResult','producer-result.json'),
                      ('producerManifest','producer-software.json'),('formatResult','format-result.json'),
                      ('producerPlan','producer-plan.json'),('producerSource','producer-source.py'),
                      ('producerAdmission','producer-admission.json'),('compilerArtifacts','compiler-code-artifacts.json')]:
        require(isinstance(entry[key],dict) and entry[key].get('path') == local+'epoch/'+name, 'wrong metadata role')
    roster = obj(entry['compilerSourceRoster'])
    require(roster.get('buildCommit') == compiler_epoch_expectation.compiler_commit and len(roster.get('rows',[])) == 69,
            'compiler69 identity differs')
    require({r['path'] for r in roster['rows']} == COMPILER_PATHS, 'compiler Source roster differs')
    for row in roster['rows']:
        data(row)
    producer_plan = obj(entry['producerPlan']);producer_source = data(entry['producerSource'])
    admission = obj(entry['producerAdmission']);compiler_artifacts = obj(entry['compilerArtifacts'])
    require(admission.get('planSHA256') == entry['producerPlan']['sha256']
            and admission.get('driverSHA256') == hashlib.sha256(producer_source).hexdigest()
            and admission.get('compilerCommit') == compiler_epoch_expectation.compiler_commit, 'producer plan/actor/admission differs')
    require(producer_plan.get('compilerSourceCommit') == compiler_artifacts.get('sourceCommit') == compiler_epoch_expectation.compiler_commit
            and len(compiler_artifacts.get('artifacts',[])) == 65, 'compiler artifact epoch differs')
    for key in ('compilerArtifacts','compilerSource69'):
        declared = producer_plan.get(key,{})
        captured = entry['compilerArtifacts' if key == 'compilerArtifacts' else 'compilerSourceRoster']
        require((declared.get('bytes'),declared.get('sha256')) == (captured['bytes'],captured['sha256']), 'producer compiler inputs differ')
    images = [r for r in compiler_artifacts['artifacts'] if r.get('path') == 'cargo-target/debug/compactc']
    require(len(images) == 1, 'missing or duplicate compiler image')
    produced, manifest = obj(entry['producerResult']), obj(entry['producerManifest'])
    require(produced.get('compilerSourceCommit') == manifest.get('compilerSourceCommit') == compiler_epoch_expectation.compiler_commit,
            'producer compiler epoch differs')
    require(produced.get('currentSourceCommit') == manifest.get('currentSourceCommit')
            and isinstance(produced.get('currentSourceCommit'),str)
            and re.fullmatch('[0-9a-f]{40}',produced['currentSourceCommit']), 'producer Source epoch differs')
    require(admission.get('sourceCommit') == producer_plan.get('currentSourceCommit')
            == produced['currentSourceCommit'] == compiler_epoch_expectation.source_commit, 'admitted Source epoch differs')
    original = family['original']; current = registration.current_source.relative_to(root).as_posix()
    selected = [r for r in produced.get('selectedInputs',[]) if r.get('originalSource') == original]
    require(len(selected) == 1 and selected[0].get('originalSHA256') == registration.source_sha256
            and selected[0].get('currentSource') == current
            and selected[0].get('currentSHA256') == entry['currentSourceSHA256']
            and selected[0].get('frontendFlags') == list(registration.frontend_flags), 'producer selected wrong Source')
    phases = [r for r in produced.get('phases',[]) if r.get('name') == entry['producerPhase']]
    require(len(phases) == 1, 'missing or duplicate producer phase')
    phase = phases[0]; argv = phase.get('argv',[])
    require(phase.get('cwd') == produced.get('producerCwd') == producer_plan.get('currentRoot')
            == admission.get('currentRoot') == str(compiler_epoch_expectation.source_root),
            'producer cwd/admitted Source root differs')
    require(phase.get('exit') == 0 and phase.get('semantic') == 'PASS_COMPILE_ONLY'
            and phase.get('limitError') is None and phase.get('postcheckError') is None
            and phase.get('survivingGroupPids') == [] and len(argv) >= 2
            and argv[0] == str(Path(producer_plan['compilerRoot'])/'cargo-target/debug/compactc')
            and argv[-2] == current and argv[1:5] == ['--target','rust','--skip-zk','--feature-zkir-v3']
            and argv[5:-2] == list(registration.frontend_flags),
            'failed producer or nonportable current argv')
    prefix = entry['outputPrefix']
    require(isinstance(prefix,str) and prefix.startswith('outputs/') and len(Path(prefix).parts) == 2
            and not set(Path(prefix).parts)&{'.','..'}, 'invalid producer output role')
    require(isinstance(argv[-1],str) and Path(argv[-1]).is_absolute() and argv[-1].endswith('/'+prefix), 'producer output role differs')
    require(isinstance(manifest.get('rows'),list), 'missing producer Software inventory')
    raw = {r['path']:r for r in manifest['rows']}
    require(len(raw) == len(manifest['rows']), 'duplicate producer asset')
    return _validate_payload(root,entry,registration,compiler_epoch_expectation,pins,raw,prefix)


def _validate_payload(root,entry,registration,compiler_epoch_expectation,pins,raw,prefix):
    # Shared exact asset/consumer/SDK predicates; no producer receipt translation.
    family = FAMILIES[entry['family']]
    original = family['original']
    current = registration.current_source.relative_to(root).as_posix()
    def data(row):
        value = pin(root,row); pins.append(row); return value
    def obj(row):
        value = json.loads(data(row)); require(isinstance(value,dict), 'metadata object required'); return value
    require(set(entry['assets']) == {'ir','rawRust','rust','runtimeCompatibility'}, 'partial asset roles')
    roles = {'ir':'contract/compact-rust-ir.json','rawRust':'contract/lib.rs',
             'runtimeCompatibility':'compiler/rust-compatibility.json'}
    local = family['directory']+'/current/'
    local_roles = {'ir':'compact-rust-ir.json','rawRust':'raw/lib.rs','runtimeCompatibility':'rust-compatibility.json'}
    for role, suffix in roles.items():
        row = entry['assets'][role]
        require(set(row) == PIN_KEYS|{'producerPath'} and row['producerPath'] == prefix+'/'+suffix
                and row['path'] == local+local_roles[role], 'wrong current asset role')
        require(raw.get(row['producerPath']) == {**{k:row[k] for k in ('bytes','sha256')},'path':row['producerPath']},
                'asset not in genuine producer inventory')
        data({k:row[k] for k in PIN_KEYS})
    ir = entry['assets']['ir']
    require(ir['path'] == local+'compact-rust-ir.json' and ir['sha256'] != registration.retained_ir_sha256,
            'historical IR cannot qualify current Source')
    json.loads(pin(root,{k:ir[k] for k in PIN_KEYS}))  # Whole hash matters; no origin-label rewrite.
    rust = entry['assets']['rust']; require(rust['path'] == local+'current_generated.rs', 'wrong current Rust include')
    data(rust)
    formatted = obj(entry['formatResult'])
    rows = [r for r in formatted.get('rows',[]) if r.get('originalSource') == original]
    require(len(rows) == 1, 'missing or duplicate formatted Rust evidence')
    row = rows[0]; status = row.get('format',{})
    require(row.get('currentSource') == current and row.get('rawSHA256') == entry['assets']['rawRust']['sha256']
            and row.get('formattedSHA256') == rust['sha256'] and status.get('exit') == 0
            and status.get('limitError') is None and status.get('postcheckError') is None
            and status.get('survivingGroupPids') == [], 'formatted Rust is not coupled to raw producer')
    programs = entry['programs']; require(isinstance(programs,list), 'program roster required')
    program_prefix = prefix+'/contract/checked-programs/'
    expected = {p:r for p,r in raw.items() if p.startswith(program_prefix)}
    require(len({r['producerPath'] for r in programs}) == len(programs)
            and {r['producerPath'] for r in programs} == set(expected), 'partial or extra checked programs')
    for row in programs:
        require(set(row) == PIN_KEYS|{'producerPath'}
                and row['path'] == local+'checked-programs/'+row['producerPath'][len(program_prefix):]
                and '/' not in row['producerPath'][len(program_prefix):], 'wrong program role')
        require({**{k:row[k] for k in ('bytes','sha256')},'path':row['producerPath']} == expected[row['producerPath']], 'program differs')
        data({k:row[k] for k in PIN_KEYS})
    consumer = entry['consumerInputs']; sdk = entry['sdkInputs']
    require(isinstance(consumer,list) and isinstance(sdk,list), 'input closures required')
    required = {family['directory']+'/'+n for n in ('Cargo.toml','Cargo.lock','current_fixture.rs')}|{family['support']}
    required.add(family['directory']+'/tests/'+('calls.rs' if entry['family']=='owned_calls' else 'owned_values.rs'))
    require(len(consumer) == len(required) and {r['path'] for r in consumer} == required, 'current consumer closure differs')
    require({'runtime-rs/Cargo.toml','runtime-rs/src/lib.rs','runtime-rs/compatibility.json'} <= {r['path'] for r in sdk}
            and len({r['path'] for r in sdk}) == len(sdk), 'SDK Source closure incomplete or duplicated')
    require(all(r['path'] in ('runtime-rs/Cargo.toml','runtime-rs/compatibility.json')
                or (r['path'].startswith('runtime-rs/src/') and r['path'].endswith('.rs')) for r in sdk), 'unexpected SDK input role')
    actual_sdk = {'runtime-rs/Cargo.toml','runtime-rs/compatibility.json'}
    for directory, children, files in os.walk(root/'runtime-rs/src',followlinks=False,onerror=sdk_walk_error):
        for name in children:
            require(stat.S_ISDIR((Path(directory)/name).lstat().st_mode), 'SDK Source directory alias')
        for name in files:
            if name.endswith('.rs'):
                relative=(Path(directory)/name).relative_to(root).as_posix()
                ordinary(root,relative);actual_sdk.add(relative)
    require({r['path'] for r in sdk} == actual_sdk, 'SDK production Source closure changed')
    for row in consumer + sdk: data(row)
    specification = tomllib.loads(read(root,family['directory']+'/Cargo.toml').decode())
    require(specification['package']['name'] == family['package'] and specification['package']['version'] == '0.1.0'
            and specification['lib']['path'] == 'current_fixture.rs' and 'build' not in specification['package']
            and not (root/family['directory']/'build.rs').exists(), 'historical build script or wrong Cargo owner')
    dependency = specification['dependencies']['midnight-compact-runtime']
    require(dependency.get('path') == '../../../../runtime-rs'
            and specification['features']['ledger-transaction'] == ['midnight-compact-runtime/ledger-transaction'], 'different Source SDK')
    actual_compatibility = json.loads(read(root,'runtime-rs/compatibility.json'))
    require(json.loads(pin(root,{k:entry['assets']['runtimeCompatibility'][k] for k in PIN_KEYS})).get('compatibility') == actual_compatibility, 'current compatibility differs')
    value = root.lstat();binding = CurrentBinding(root,registration,json.dumps(entry,sort_keys=True).encode(),json.dumps(pins,sort_keys=True).encode(),
                            (value.st_dev,value.st_ino,value.st_uid,value.st_mode),compiler_epoch_expectation)
    unchanged(binding)
    return binding


def load_bindings(root, sidecar, *, compiler_epoch_expectations):
    root = Path(root)
    value = json.loads(read(root,sidecar))
    import current_artifact_composite_gate as composite
    if isinstance(value,dict) and value.get('schema') == composite.SCHEMA:
        return composite.load_bindings(root,sidecar,value,compiler_epoch_expectations)
    require(set(value) == {'schema','entries'} and value['schema'] == SCHEMA and isinstance(value['entries'],list), 'unknown sidecar')
    require(all(isinstance(e,dict) for e in value['entries']), 'invalid current entry')
    require(len({e.get('family') for e in value['entries']}) == len(value['entries'])
            and all(e.get('family') in FAMILIES for e in value['entries']), 'unknown/duplicate current identity')
    require(value['entries'], 'UNREGISTERED current artifacts; no consumer can qualify')
    require(isinstance(compiler_epoch_expectations,dict)
            and set(compiler_epoch_expectations) == {e['family'] for e in value['entries']},
            'explicit Root compiler expectations required for every current family')
    original = json.loads(read(root,'tools/compact-rust-backend/fixture_registry.json'))
    require(len(original.get('sources',[])) == 291, 'original291 identity count changed')
    for row in original['sources']:
        row.pop('current_source',None);row.pop('current_source_sha256',None)
    require(hashlib.sha256(json.dumps(original,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            == ORIGINAL_FIELDS_SHA256, 'original291 registry fields changed')
    registrations = {r.source.relative_to(root).as_posix():r for r in inventory.source_registry(root)}
    bindings = []
    for entry in value['entries']:
        binding = validate_entry(root,entry,registrations[FAMILIES[entry['family']]['original']],
                                 compiler_epoch_expectation=compiler_epoch_expectations[entry['family']])
        extra=[]
        for path in (sidecar,'tools/compact-rust-backend/fixture_registry.json'):
            b=read(root,path);extra.append({'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
        binding=CurrentBinding(root,binding.registration,binding.entry_bytes,
                               json.dumps(binding.pins+tuple(extra),sort_keys=True).encode(),binding.root_identity,
                               binding.compiler_epoch_expectation)
        unchanged(binding);bindings.append(binding)
    return tuple(bindings)


def bind_compiled(binding, metadata_path, messages_path, target, command_result):
    require(command_result.get('exit') == 0 and command_result.get('limitError') is None
            and command_result.get('postcheckError') is None and command_result.get('survivingGroupPids') == [],
            'failed Cargo command cannot qualify current artifact')
    unchanged(binding);root=binding.root;entry=binding.entry;family=FAMILIES[entry['family']]
    target=Path(target); require(target.is_absolute() and stat.S_ISDIR(target.lstat().st_mode), 'owned Software target required')
    crate=family['package'].replace('-','_')
    published=target/'proof-checks'/('lib'+crate+'.rlib')
    published_dep=published.with_suffix('.d')
    root_roles=set()
    def captured(path):
        path=Path(path);require(path.is_relative_to(target), 'Cargo evidence outside owned target')
        require(path in (Path(metadata_path),Path(messages_path)) or path in root_roles or
                (path.is_relative_to(target/'proof-checks/deps') and path.suffix in ('.rlib','.rmeta','.d')),
                'unexpected captured Software role')
        return read(target,path.relative_to(target).as_posix())
    meta_bytes=captured(metadata_path);message_bytes=captured(messages_path)
    metadata=json.loads(meta_bytes)
    names=(family['package'],'midnight-compact-runtime')
    require(all(sum(p.get('name') == name for p in metadata.get('packages',[])) == 1 for name in names),
            'duplicate or missing selected Cargo role')
    packages={p['name']:p for p in metadata['packages']}
    selected_nodes=[n for n in metadata.get('resolve',{}).get('nodes',[]) if n.get('id') == packages[family['package']]['id']]
    require(len(selected_nodes) == 1 and packages['midnight-compact-runtime']['id'] in selected_nodes[0].get('dependencies',[]),
            'current Cargo unit does not depend on selected Source SDK')
    require(family['package'] in packages and 'midnight-compact-runtime' in packages, 'Cargo metadata missing selected roles')
    manifests=[(family['package'],root/family['directory']/'Cargo.toml'),('midnight-compact-runtime',root/'runtime-rs/Cargo.toml')]
    expected=[]
    for name,manifest in manifests:
        pkg=packages[name];require(pkg['manifest_path'] == str(manifest), 'Cargo metadata chose different source owner')
        require(pkg['version'] == tomllib.loads(read(root,manifest.relative_to(root).as_posix()).decode())['package']['version'], 'Cargo package version differs')
        source=root/family['directory']/'current_fixture.rs' if name==family['package'] else root/'runtime-rs/src/lib.rs'
        expected.append({'source':str(source),'source_sha256':hashlib.sha256(read(root,source.relative_to(root).as_posix())).hexdigest(),
                         'manifest':str(manifest),'manifest_sha256':hashlib.sha256(read(root,manifest.relative_to(root).as_posix())).hexdigest(),
                         'package':name,'version':pkg['version'],
                         'features':['ledger-transaction']})
    for line in message_bytes.decode().splitlines():
        event=json.loads(line)
        if event.get('reason') == 'compiler-artifact' and event.get('manifest_path') in {str(x[1]) for x in manifests}:
            for path in event.get('filenames',[]):
                require(Path(path).suffix in ('.rlib','.rmeta'), 'unexpected normal artifact role')
                path=Path(path)
                if path.parent==target/'proof-checks':
                    require(path==published and event.get('manifest_path')==str(manifests[0][1])
                            and event.get('package_id')==packages[family['package']]['id']
                            and event.get('target',{}).get('src_path')==str(root/family['directory']/'current_fixture.rs')
                            and event['target'].get('name')==crate and event['target'].get('kind')==['lib']
                            and event['target'].get('crate_types')==['lib'], 'unowned root normal artifact')
                    root_roles.add(published)
                captured(path)  # Metadata/alias checks before shared helper body reads.
    units=normal.bind_selected_normal_units(messages_path,expected,target)
    source=str(root/family['directory']/'current_fixture.rs');unit=units[source];proofs=[];published_proofs=[]
    depfile_base=Path(unit['manifest_path']).parent
    if str(published) in unit['artifact_hashes']:
        peers=[Path(path).with_suffix('.rlib') for path in unit['artifact_hashes']
               if Path(path).parent==target/'proof-checks/deps' and
               re.fullmatch('lib'+re.escape(crate)+r'-[0-9a-f]+\.rmeta',Path(path).name)]
        require(len(peers)==1, 'published rlib lacks unique same-unit metadata peer')
        peer=peers[0];peer_hash=hashlib.sha256(captured(peer)).hexdigest()
        require(peer_hash==unit['artifact_hashes'][str(published)]
                ==hashlib.sha256(captured(published)).hexdigest(), 'published/deps rlib bytes differ')
        root_roles.add(published_dep)
        published_proofs.append(dict(artifact=str(published),peer=str(peer),sha256=peer_hash))
    for artifact in unit['artifact_hashes']:
        artifact=Path(artifact)
        if artifact.suffix not in ('.rlib','.rmeta') or not artifact.name.startswith('lib'):continue
        depfile=published_dep if artifact==published else artifact.with_name(artifact.name[3:]).with_suffix('.d');captured(depfile)
        # Reuse the Make-rule algorithm without resolve() on reflected inputs.
        text=captured(depfile).decode().replace('\\\n','').splitlines()[0]
        _, separator, words=text.partition(': ');require(separator, 'invalid current depfile')
        tokens=[];word='';escaped=False
        for char in words:
            if escaped:word+=char;escaped=False
            elif char=='\\':escaped=True
            elif char.isspace():
                if word:tokens.append(word);word=''
            else:word+=char
        require(not escaped, 'unterminated depfile escape')
        if word:tokens.append(word)
        inputs={Path(os.path.normpath(str(depfile_base/token))) for token in tokens}
        require(all(p.is_relative_to(root) or p.is_relative_to(target) for p in inputs), 'depfile input outside Software roots')
        required={root/family['directory']/'current_fixture.rs',root/family['directory']/'current/current_generated.rs',
                  root/family['directory']/'current/compact-rust-ir.json',root/family['support']}
        required.update(root/r['path'] for r in entry['programs'])
        require(required <= inputs, 'compiled unit omits current Rust/IR/reference inputs')
        proofs.append({'artifact':str(artifact),'depfile':str(depfile),'depfileSHA256':hashlib.sha256(captured(depfile)).hexdigest()})
    require(proofs, 'no compiled current include dependency')
    require(captured(metadata_path)==meta_bytes and captured(messages_path)==message_bytes, 'Cargo evidence changed')
    for unit in units.values():
        for path, digest in unit['artifact_hashes'].items():
            require(hashlib.sha256(captured(path)).hexdigest() == digest, 'compiled artifact changed')
    for record in published_proofs:
        require(hashlib.sha256(captured(record['artifact'])).hexdigest()
                ==hashlib.sha256(captured(record['peer'])).hexdigest()==record['sha256'], 'published artifact changed')
    unchanged(binding)
    return {'family':entry['family'],'units':units,'includeDependencies':proofs,'publishedArtifacts':published_proofs,
            'metadataSHA256':hashlib.sha256(meta_bytes).hexdigest(),'messagesSHA256':hashlib.sha256(message_bytes).hexdigest(),
            'scope':'Current Source/artifact/normal-unit custody only; no runtime or proof qualification'}
