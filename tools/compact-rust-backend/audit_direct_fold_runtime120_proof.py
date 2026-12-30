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

"""Read-only audit of the complete runtime120 original direct Fold proof owner.

This rehashes physical checker inputs and retained outputs. It neither admits a
signed one-use grant nor runs a second verifier implementation. Default mode
requires the original built runner; explicit post-cleanup mode only checks its
retained snapshot and is weaker.
"""

import sys

# Check before importing a shadowable module from this directory.
if __name__ == '__main__' and sys.pycache_prefix != '/dev/null':
    raise SystemExit('direct Fold proof auditor requires pycache_prefix=/dev/null')

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import tomllib

import current_extended_sources_runtime120 as sources


ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/sources.json'
TABLE_SHA256 = '58a875e7345bcf995ce42365523e3c7c9c7dcda85765849e60421142edd07a99'
ORIGINAL = ROOT / 'tools/compact-rust-backend/check_direct_fold_proof.py'
ORIGINAL_SHA256 = '0e8995d5c07299a8532c8a3b72c8c30f64580045d850077465ca44832d9b4773'
CHECKER = ROOT / 'tools/compact-rust-backend/check_direct_fold_proof_runtime120.py'
AUTHORITY = ROOT / 'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json'
AUTHORITY_SHA256 = 'cea3c87cc9f04ca0b7771560fcd9876f9f964cfad925970a19f55ed4e33f7e3d'
SIGNATURE_SHA256 = '054dd939bf65c2c4f32a3408cc11f0ea3ef194b352db46f232bfd86781c4c9cb'
CASES = ('counter-local-capture', 'counter-capture', 'single', 'empty-ordered',
         'captured', 'multiple-inputs', 'effectful-reducer', 'witness-reducer',
         'inline-effectful', 'inline-branch')
GEOMETRY = {
    'counter-local-capture': (8, 192), 'counter-capture': (8, 134),
    'single': (7, 93), 'empty-ordered': (6, 46), 'captured': (7, 97),
    'multiple-inputs': (7, 119), 'effectful-reducer': (7, 116),
    'witness-reducer': (7, 93), 'inline-effectful': (7, 118),
    'inline-branch': (8, 234),
}
EXPECTED = {
    'counter-local-capture': [11], 'counter-capture': [6], 'single': [12],
    'empty-ordered': [9], 'captured': [123], 'multiple-inputs': [24],
    'effectful-reducer': [123], 'witness-reducer': [123],
    'inline-effectful': [123], 'inline-branch': [123, 134],
}
PARAMETER_SHA256 = {
    6: 'cf2ad6be7d0fedf5bec2aaa35f6be4aca33053d74268fdf5aa54fcb2891ea6df',
    7: 'e82ae890c080188355f37feaffe91372584cd810615082d9143d4dec0453fd9d',
    8: '909b707551eaaea79828e883cde6fc46ab15986c3b1d791bed462c9e2805c933',
}
SUFFIXES = ('.proof', '.preimage', '.inputs', '-transaction.proof',
            '-transaction.bin', '-state.bin', '-ledger-after.bin',
            '-ledger-replay.bin')
RUST_ONLY_ASSETS = frozenset({
    'compiler/contract-info.json', 'compiler/rust-compatibility.json',
    'contract/Cargo.toml', 'contract/checked-programs/program-0.json',
    'contract/compact-rust-ir.json', 'contract/compact-rust-origins.raw.json',
    'contract/lib.rs', 'contract/rust-capabilities.json', 'zkir/run.zkir',
})
HEX = re.compile(r'[0-9a-f]{64}\Z')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink(),
         f'ordinary physical file required: {path}')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    after = path.lstat()
    stamp = lambda row: (row.st_dev, row.st_ino, row.st_mode, row.st_nlink,
                         row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    need(stamp(before) == stamp(after), f'file changed while audited: {path}')
    return digest.hexdigest()


def read_json(path, *, maximum=4_000_000):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink()
         and 0 < before.st_size <= maximum,
         f'bounded ordinary JSON required: {path}')
    body = path.read_bytes()
    after = path.lstat()
    need(len(body) == before.st_size
         and (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
             == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
         f'JSON changed while audited: {path}')

    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, f'duplicate JSON field: {key}')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def confined(path, parent):
    path, parent = Path(path), Path(parent)
    need(path.is_absolute() and path.is_relative_to(parent)
         and path.resolve(strict=True) == path,
         f'physical path outside expected root: {path}')
    return path


def inventory(value, *, parent=None, minimum=1, expected=None):
    need(type(value) is dict and len(value) >= minimum,
         'nonempty physical hash inventory required')
    if expected is not None:
        need(set(value) == set(expected), 'physical hash inventory membership differs')
    for name, digest in value.items():
        need(type(name) is str and type(digest) is str
             and HEX.fullmatch(digest) is not None and Path(name).is_absolute(),
             'invalid absolute physical hash inventory entry')
        path = Path(name)
        if parent is not None:
            confined(path, parent)
        need(sha(path) == digest, f'physical hash differs: {name}')
    return len(value)


def expected_labels():
    labels = ['cargo-metadata', 'build-runner']
    for case in CASES:
        labels.extend((f'generate-{case}', f'format-{case}'))
    labels.append('zkir-version')
    labels.extend(f'model-{case}' for case in CASES)
    labels.append('verify-builtins-and-selected-parameters')
    for case in CASES:
        labels.extend((f'keygen-{case}', f'prove-verify-apply-{case}',
                       f'independent-standalone-verification-{case}'))
    need(len(labels) == 64, 'original full Fold command schedule differs')
    return labels


def owner_rows():
    need(sha(TABLE) == TABLE_SHA256, 'original readable16 table differs')
    table = read_json(TABLE)
    rows = {row.get('owner'): row for row in table['entries']
            if row.get('owner') in {f'direct-fold-{case}-source' for case in CASES}}
    need(len(rows) == 10, 'all ten original direct Fold owners required')
    for case in CASES:
        row = rows[f'direct-fold-{case}-source']
        need(len(row['artifacts']) == 5, f'{case}: five original goldens required')
        for kind, prefix in (
                ('originalSource', 'examples/rust_backend/direct_fold/'),
                ('currentSource', 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/examples/rust_backend/direct_fold/')):
            pin = row[kind]
            need(pin['path'] == prefix + case + '.compact'
                 and pin['mode'] == '100644', f'{case}: source identity differs')
            path = confined(ROOT / pin['path'], ROOT)
            need(path.stat().st_size == pin['bytes']
                 and sha(path) == pin['sha256'], f'{case}: physical source differs')
    return {case: rows[f'direct-fold-{case}-source'] for case in CASES}


def original_goldens(generated, rows):
    compared = {}
    for case in CASES:
        row = rows[case]
        destination = generated / case
        members = {}
        for pair in row['artifacts']:
            pin = pair['readable']
            expected = confined(ROOT / pin['path'], ROOT)
            need(pin['mode'] == '100644' and expected.stat().st_size == pin['bytes']
                 and sha(expected) == pin['sha256'],
                 f'{case}: signed golden pin differs')
            relative = expected.relative_to(ROOT / row['root']).as_posix()
            selected = ('contract/lib.rs' if relative == 'lib.raw.rs' else
                        'contract/compact-rust-ir.json' if relative == 'source-ir.json'
                        else 'contract/' + relative)
            actual = confined(destination / selected, generated)
            need(sha(actual) == pin['sha256']
                 and actual.read_bytes() == expected.read_bytes(),
                 f'{case}: whole original golden differs: {selected}')
            need(selected not in members, f'{case}: duplicate golden member')
            members[selected] = pin['sha256']
        need(set(members) == {
            'contract/lib.rs', 'contract/compact-rust-ir.json',
            'contract/compact-rust-origins.raw.json',
            'contract/rust-capabilities.json',
            'contract/checked-programs/program-0.json',
        }, f'{case}: incomplete original Fold golden set')
        compared[case] = members
    return compared


def validate_summary(result, case):
    need(type(result) is dict
         and result.get('format') == 'compact-direct-fold-proof/v2'
         and result.get('status') == 'passed'
         and result.get('case') == case
         and result.get('scope') ==
             'selected Field-returning source-bound functional-derived call proofs and funded default-strict local transactions'
         and result.get('constructor_execution_proved') is False
         and result.get('unselected_sources_proved') is False,
         f'{case}: original Fold proof scope differs')
    calls = result.get('calls')
    need(type(calls) is list and [row.get('expected') for row in calls] == EXPECTED[case],
         f'{case}: original proof call results differ')
    for index, row in enumerate(calls):
        need(type(row) is dict and row.get('variant') == index
             and type(row.get('proof_bytes')) is int and row['proof_bytes'] > 0
             and type(row.get('transaction_proof_bytes')) is int
             and row['transaction_proof_bytes'] > 0
             and row.get('transaction_proof_version') == 3
             and row.get('positive_fee_dust_spends') == 1
             and row.get('private_state') ==
                 (9 if case in {'witness-reducer', 'empty-ordered'} else 7)
             and row.get('witness_calls') ==
                 (2 if case in {'witness-reducer', 'empty-ordered'} else 0)
             and row.get('changed_result_same_geometry') is True
             and row.get('changed_binding_rejected') is True
             and row.get('changed_result_rejected') is True
             and row.get('strict_application') == 'default'
             and row.get('replay_refusal') == 'IntentAlreadyExists'
             and row.get('replay_unchanged') is True,
             f'{case}/{index}: proof, funded application or refusal differs')


def component_snapshots(components, output, *, post_cleanup_data_only=False):
    need(type(components) is dict
         and set(components) == {'compactc', 'compactc-scheme', 'zkir', 'runner'},
         'four physical component snapshots required')
    for name, component in components.items():
        snapshot = confined(component['snapshot'], output)
        source = Path(component['source'])
        need(source.is_absolute() and component['size'] == snapshot.stat().st_size
             and sha(snapshot) == component['sha256'],
             f'{name}: physical snapshot changed')
        if name == 'runner' and post_cleanup_data_only:
            need(not source.exists() and not source.is_symlink(),
                 'post-cleanup mode requires absent Cargo runner source')
        else:
            need(sha(source) == component['sha256'],
                 f'{name}: physical source changed')


def require_parameter_coverage(material):
    """Requested Fold geometry must be present among all verified SDK parameters."""
    parameters = material.get('parameters')
    need(type(parameters) is list
         and material.get('requested_parameter_k') == [6, 7, 8]
         and {6, 7, 8}.issubset(
             {row.get('k') for row in parameters if type(row) is dict}),
         'requested Fold k6/k7/k8 parameter coverage differs')
    for k in (6, 7, 8):
        need(sum(row.get('k') == k and row.get('name') == f'bls_midnight_2p{k}'
                 for row in parameters if type(row) is dict) == 1,
             f'official Fold k{k} parameter entry differs')


def require_rust_only_assets(snapshot, golden_members, case):
    need(type(snapshot) is dict and type(snapshot.get('assets')) is dict
         and set(snapshot['assets']) == RUST_ONLY_ASSETS
         and set(golden_members) <= set(snapshot['assets']),
         f'{case}: complete Rust-only generated assets required')


def audit(output, expected_head, parameter_cache, *, post_cleanup_data_only=False):
    need(sys.pycache_prefix == '/dev/null',
         'isolated Python bytecode required for direct Fold proof audit')
    output, parameter_cache = Path(output).absolute(), Path(parameter_cache).absolute()
    need(output.is_dir() and output.resolve(strict=True) == output,
         'physical proof output directory required')
    need(parameter_cache.is_dir() and parameter_cache.resolve(strict=True) == parameter_cache,
         'physical parameter cache required')
    need(re.fullmatch('[0-9a-f]{40}', expected_head) is not None,
         'exact expected source head required')
    actual_head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT)
    need(actual_head == expected_head and not dirty,
         'audit checkout must be clean at exact proof source head')
    need(sha(ORIGINAL) == ORIGINAL_SHA256, 'unchanged original Fold proof checker required')
    need(sha(AUTHORITY) == AUTHORITY_SHA256
         and sha(Path(str(AUTHORITY) + '.asc')) == SIGNATURE_SHA256,
         'signed original golden expectation pair differs')
    policy = read_json(AUTHORITY)
    need(policy['grant'] == 'READABLE16_ORIGINAL_GOLDEN_EXPECTATIONS_ONLY'
         and policy['counts']['originalGoldens'] == 108
         and policy['counts']['runtimeSources'] == 120
         and policy['auditedGoldenAggregateSHA256'] ==
             '1be6d0e850910a9e03e31f6de881c3e0273ca8fe7c551a4a05768717c9078d98',
         'original golden policy scope differs')
    context = sources.inspect_unarmed(environment={})
    need(context['status'] == 'UNARMED_SOURCE_INPUTS_ONLY'
         and context['runtimeInputPaths'] == 838
         and context['runtimeInputAggregateSHA256'] ==
             '0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0'
         and context['runtimeSources'] == 120
         and context['originalGoldens'] == 108,
         'signed runtime120 source/golden cohort differs')
    rows = owner_rows()
    receipt = read_json(confined(output / 'receipt.json', output))
    need(receipt['format'] == 'compact-direct-fold-proof-gate/v2'
         and receipt['status'] == 'passed'
         and receipt['source_head'] == expected_head
         and receipt['source_dirty_paths'] == []
         and receipt['selected_cases'] == list(CASES)
         and receipt['complete_selected_family'] is True
         and receipt['scope'] ==
             '11 selected source-bound functional-derived Field call proofs and default-strict funded local transactions'
         and receipt['constructor_execution_proved'] is False
         and receipt['full_integration_acceptance'] == 'OPEN',
         'complete original Fold proof checker scope differs')
    commands = receipt['commands']
    need(type(commands) is list
         and [row.get('label') for row in commands] == expected_labels()
         and all(type(row.get('exit_code')) is int and row['exit_code'] == 0
                 for row in commands),
         'all 64 successful original checker commands required')
    for row in commands:
        log = confined(row['log'], output)
        need(sha(log) == row['log_sha256'], 'checker command log changed')
        if 'stdout' in row:
            item = row['stdout']
            need(sha(confined(item['path'], output)) == item['sha256'],
                 'checker command stdout changed')
    components = receipt['components']
    component_snapshots(components, output, post_cleanup_data_only=post_cleanup_data_only)
    need(commands[0]['argv'] == ['cargo', 'metadata', '--locked', '--offline',
                                '--format-version', '1']
         and commands[1]['argv'] == ['cargo', 'build', '--profile', 'proof-checks',
                                     '--locked', '--offline', '-p',
                                     'compact-rust-proof-smoke', '--features',
                                     'extended-readable-api'],
         'Fold runner setup command differs')
    source_hashes = receipt['source_hashes']
    need(str(CHECKER) in source_hashes and sha(CHECKER) == source_hashes[str(CHECKER)],
         'physical runtime120 Fold checker absent from source closure')
    source_expected = [str(ROOT / rows[case][kind]['path'])
                       for case in CASES for kind in ('originalSource', 'currentSource')]
    need(set(source_expected) <= set(source_hashes),
         'ten original/current Fold sources absent from source closure')
    source_count = inventory(source_hashes, parent=ROOT, minimum=800)
    generated = confined(output / 'generated', output)
    golden_members = original_goldens(generated, rows)
    need(set(receipt['generated']) == set(CASES)
         and set(receipt['changed_ir_refusals']) == set(CASES),
         'all ten Fold generation/refusal owners required')
    generated_expected = []
    for ordinal, case in enumerate(CASES):
        destination = confined(generated / case, generated)
        source = rows[case]['currentSource']['path']
        generate, format_row = commands[2 + 2 * ordinal:4 + 2 * ordinal]
        need(generate['argv'] == [components['compactc']['snapshot'], '--target',
                                  'rust', '--rust-functional-ledger9',
                                  '--rust-require-recording', '--rust-runtime-root',
                                  str(ROOT), '--skip-zk', source, str(destination)]
             and format_row['argv'] == ['rustfmt', '--edition', '2024',
                                         str(output / f'formatted-{case}.rs')],
             f'{case}: original generation/format command differs')
        snapshot = receipt['generated'][case]
        require_rust_only_assets(snapshot, golden_members[case], case)
        for relative, digest in snapshot['assets'].items():
            need(type(relative) is str and not Path(relative).is_absolute()
                 and '..' not in Path(relative).parts
                 and HEX.fullmatch(digest) is not None
                 and sha(confined(destination / relative, generated)) == digest,
                 f'{case}: declared generated asset differs')
        manifest = destination / 'compiler/contract-manifest.json'
        need(sha(manifest) == snapshot['manifest_sha256'],
             f'{case}: compiler manifest differs')
        formatted = output / f'formatted-{case}.rs'
        sha(formatted)
        generated_expected.extend(destination / name for name in snapshot['assets'])
        generated_expected.extend((manifest, formatted))
        negative = output / f'changed-ir-{case}'
        refusal = receipt['changed_ir_refusals'][case]
        stderr = confined(output / f'changed-ir-{case}.stderr', output)
        need(type(refusal['exit_code']) is int and refusal['exit_code'] != 0
             and refusal['before_keys_or_state'] is True
             and 'Proof artifact IR differs from the generated source fixture'
                 in stderr.read_text()
             and not (negative / 'keys').exists()
             and not list(negative.glob('fold-*'))
             and sha(confined(negative / 'contract/compact-rust-ir.json', output))
                 != sha(destination / 'contract/compact-rust-ir.json'),
             f'{case}: changed full IR did not refuse before keys/state')
    generated_count = inventory(receipt['generated_hashes'], parent=output,
                                expected=[str(path) for path in generated_expected])
    need(commands[22]['argv'] == [components['zkir']['snapshot'], '--version']
         and (output / 'zkir-version.stdout').read_text().strip() ==
             'midnight-zkir 3.2.0',
         'published direct ZKIR version differs')
    need(set(receipt['models']) == set(CASES)
         and set(receipt['keygen']) == set(CASES),
         'all ten Fold model/keygen rows required')
    for ordinal, case in enumerate(CASES):
        destination = generated / case
        model_row = commands[23 + ordinal]
        keygen_row = commands[34 + 3 * ordinal]
        need(model_row['argv'] ==
             [components['zkir']['snapshot'], 'mock-compile',
              str(destination / 'zkir/run.zkir')]
             and keygen_row['argv'] ==
             [components['zkir']['snapshot'], 'compile',
              str(destination / 'zkir/run.zkir'),
              str(destination / 'keys/run.prover'),
              str(destination / 'keys/run.verifier')]
             and receipt['models'][case] ==
                 {'k': GEOMETRY[case][0], 'rows': GEOMETRY[case][1]}
             and receipt['keygen'][case] ==
                 {'mode': 'fresh direct native', 'circuit': 'run',
                  'k': GEOMETRY[case][0], 'rows': GEOMETRY[case][1]}
             and f'(k={GEOMETRY[case][0]}, rows={GEOMETRY[case][1]})'
                 in Path(model_row['log']).read_text()
             and f'(k={GEOMETRY[case][0]}, rows={GEOMETRY[case][1]})'
                 in Path(keygen_row['log']).read_text(),
             f'{case}: original v3 geometry or keygen differs')
    material_cmd = commands[33]['argv']
    need(material_cmd ==
         [components['runner']['snapshot'], '--prepare-proof-material',
          '--verify-only', '--parameter-k', '6', '--parameter-k', '7',
          '--parameter-k', '8'],
         'full k6/k7/k8 proof material command required')
    material = read_json(output / 'proof-material.json')
    need(material['format'] == 'compact-proof-material/v1'
         and material['mode'] == 'verify-only'
         and material['verification'] ==
             'all files checked against locked upstream SHA256 tables'
         and Path(material['cache_directory']).resolve(strict=True) == parameter_cache,
         'official full Fold parameter verification differs')
    require_parameter_coverage(material)
    for k, digest in PARAMETER_SHA256.items():
        need(sha(parameter_cache / f'bls_midnight_2p{k}') == digest
             and any(row.get('k') == k and row.get('name') ==
                     f'bls_midnight_2p{k}' for row in material['parameters']),
             f'official Fold k{k} parameter differs')
    material_expected = [parameter_cache / row['name']
                         for row in material['assets'] + material['parameters']]
    for case in CASES:
        destination = generated / case
        material_expected += [destination / f'keys/run.{suffix}'
                              for suffix in ('prover', 'verifier')]
        material_expected += [destination / f'zkir/run.{suffix}'
                              for suffix in ('zkir', 'bzkir')]
    inventory(receipt['material_hashes'],
              expected=[str(path) for path in material_expected])
    need(set(receipt['proof_results']) == set(CASES),
         'all ten original Fold proof summaries required')
    result_expected = []
    proof_hashes = set()
    total_calls = 0
    for ordinal, case in enumerate(CASES):
        destination = generated / case
        prove_row, verify_row = commands[35 + 3 * ordinal:37 + 3 * ordinal]
        need(prove_row['argv'] == [components['runner']['snapshot'],
                                  '--direct-fold', case, str(destination)]
             and verify_row['argv'] == [components['runner']['snapshot'],
                                       '--direct-fold-verify', case, str(destination)],
             f'{case}: original prove/verify command differs')
        summary_path = destination / 'fold-proof-result.json'
        summary = read_json(summary_path)
        need(summary == receipt['proof_results'][case],
             f'{case}: retained proof summary differs from receipt')
        validate_summary(summary, case)
        result_expected.append(summary_path)
        lines = Path(verify_row['log']).read_text().splitlines()
        need(lines == [f'{case}/{index}: standalone v3 proof verified and corruption refused'
                       for index in range(len(summary['calls']))],
             f'{case}: separate same-runner verification/corruption refusal differs')
        for index, row in enumerate(summary['calls']):
            base = destination / f'fold-{index}'
            paths = [Path(str(base) + suffix) for suffix in SUFFIXES]
            proof, _, _, transaction, _, _, after, replay = paths
            need(proof.stat().st_size == row['proof_bytes']
                 and transaction.stat().st_size == row['transaction_proof_bytes']
                 and sha(proof) != sha(transaction)
                 and after.read_bytes() and after.read_bytes() == replay.read_bytes(),
                 f'{case}/{index}: distinct proofs or unchanged replay bytes differ')
            proof_hashes.update((sha(proof), sha(transaction)))
            result_expected.extend(paths)
            total_calls += 1
        need({str(path) for path in destination.glob('fold-*') if path.is_file()}
             == {str(path) for path in result_expected if path.is_relative_to(destination)},
             f'{case}: unaccounted Fold result file')
    need(total_calls == 11 and len(proof_hashes) == 22,
         '11 fresh calls and 22 distinct proof bodies required')
    inventory(receipt['result_hashes'], parent=output,
              expected=[str(path) for path in result_expected])
    ledger = receipt['ledger_static']
    packages = [row for row in tomllib.loads((ROOT / 'Cargo.lock').read_text())['package']
                if row['name'] == 'midnight-ledger-v9']
    need(len(packages) == 1 and type(ledger) is dict
         and ledger['package'] == packages[0]['name']
         and ledger['version'] == packages[0]['version']
         and ledger['source'] == packages[0]['source'],
         'Ledger/Dust static source differs from exact Cargo lock')
    static = Path(ledger['static_directory'])
    inventory(receipt['dust_fixture_hashes'], parent=static, minimum=7)
    return {
        'status': ('CHECKER_OUTPUT_DATA_AUDITED_POST_CLEANUP_ONLY'
                   if post_cleanup_data_only else 'CHECKER_OUTPUT_DATA_AUDITED_ONLY'),
        'sourceHead': expected_head,
        'sourceInputsRehashed': source_count,
        'originalCasesComplete': 10,
        'originalGoldenFilesWholeEqual': sum(map(len, golden_members.values())),
        'recordedCommands': len(commands),
        'generatedAssetsRehashed':
            sum(len(receipt['generated'][case]['assets']) for case in CASES),
        'generatedFilesWithManifestsAndFormattingRehashed': generated_count,
        'freshCallProofsReported': total_calls,
        'distinctRetainedProofBodies': len(proof_hashes),
        'fundedStrictApplicationsReported': total_calls,
        'replayRefusalsReported': total_calls,
        'separateSameRunnerVerifierInvocations': 10,
        'independentVerifierImplementation': False,
        'signedGrantAudited': False,
        'physicalRunnerSourceRehashed': not post_cleanup_data_only,
        'overallProofQualificationGranted': False,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--parameter-cache', type=Path, required=True)
    parser.add_argument('--post-cleanup-data-only', action='store_true',
                        help='Weaker retained data-only custody after runner target cleanup')
    args = parser.parse_args()
    print(json.dumps(audit(args.output, args.expected_head, args.parameter_cache,
                          post_cleanup_data_only=args.post_cleanup_data_only),
                     sort_keys=True))
