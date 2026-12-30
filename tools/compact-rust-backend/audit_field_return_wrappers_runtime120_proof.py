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

"""Read-only audit of the retained Field return wrappers proof checker output.

This checks physical source, generated and proof artifacts against the original
checker receipt. It does not audit a signed grant or run an independent verifier
implementation. The standalone verifier is a separate call to the same runner.
Default mode requires the original built runner; explicit post-cleanup mode is
weaker data-only custody after that runner has been removed.
"""
import sys

if __name__ == '__main__' and sys.pycache_prefix != '/dev/null':
    raise SystemExit('Field wrapper proof auditor requires pycache_prefix=/dev/null')

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import tomllib
import current_readable_sdk_runtime120_field_proof_derivation as derivation

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/sources.json'
TABLE_SHA256 = '58a875e7345bcf995ce42365523e3c7c9c7dcda85765849e60421142edd07a99'
CHECKER = ROOT / 'tools/compact-rust-backend/check_field_return_wrappers_proof.py'
CHECKER_SHA256 = 'b7bdde4c0f0329b0cc489809d67b7f4547fcb4ea3b9f3a9c69a8f0e463b23101'
DERIVED = ROOT / 'tools/compact-rust-backend/check_field_return_wrappers_proof_runtime120.py'
DERIVED_SHA256 = '055a5e501ebb2aa37fe16f4543ffc71dbf2ea1044a56a79337b6e4d9aa40829d'
DERIVATION = ROOT / 'tools/compact-rust-backend/current_readable_sdk_runtime120_field_proof_derivation.py'
DERIVATION_SHA256 = '82bbd855b660457493d5a1b360349cef05d080131fa67f56ed9577f988428946'
HELPER = ROOT / 'tools/compact-rust-backend/wrapper_v3_proof.py'
HELPER_SHA256 = '9d881d4c5c4d1f220ea6a7cc62fee3fc5ddf23bc21758d9e8bd63e9f56c3f3ca'
AUTHORITY = ROOT / 'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json'
AUTHORITY_SHA256 = 'cea3c87cc9f04ca0b7771560fcd9876f9f964cfad925970a19f55ed4e33f7e3d'
SIGNATURE_SHA256 = '054dd939bf65c2c4f32a3408cc11f0ea3ef194b352db46f232bfd86781c4c9cb'
GEOMETRY = {'checked': (9, 77), 'explicit': (7, 61), 'inferred': (7, 61),
            'nested': (7, 98), 'ordered': (7, 65)}
LABELS = ['cargo-metadata', 'build-runner', 'generate', 'format-generated',
          'zkir-version', *(f'model-{name}' for name in GEOMETRY),
          'verify-builtins-and-selected-parameters', 'keygen-inferred',
          'prove-verify-apply', 'independent-standalone-verification']
SUFFIXES = ('.proof', '.preimage', '.inputs', '-transaction.proof',
            '-transaction.bin', '-state.bin', '-ledger-after.bin',
            '-ledger-replay.bin')
HEX = re.compile(r'[0-9a-f]{64}\Z')
K7_SHA256 = 'e82ae890c080188355f37feaffe91372584cd810615082d9143d4dec0453fd9d'
RUST_ONLY_ASSETS = frozenset({
    'compiler/contract-info.json', 'compiler/rust-compatibility.json',
    'contract/Cargo.toml', 'contract/lib.rs', 'contract/compact-rust-ir.json',
    'contract/compact-rust-origins.raw.json', 'contract/rust-capabilities.json',
    *(f'contract/checked-programs/program-{i}.json' for i in range(5)),
    *(f'zkir/{name}.zkir' for name in GEOMETRY),
})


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


def material_member(cache, name, *, parameter=False):
    need(type(name) is str and name and '\\' not in name
         and all(part not in ('', '.', '..') for part in name.split('/'))
         and not Path(name).is_absolute()
         and (not parameter or '/' not in name),
         'unsafe official proof material member')
    return confined(cache / name, cache)


def material_rows(material, cache, receipt_hashes):
    need(type(material.get('assets')) is list
         and type(material.get('parameters')) is list,
         'official proof material rows required')
    expected = []
    for category in ('assets', 'parameters'):
        for row in material[category]:
            need(type(row) is dict, 'official proof material row required')
            path = material_member(cache, row.get('name'),
                                   parameter=category == 'parameters')
            digest = sha(path)
            need(type(row.get('bytes')) is int and row['bytes'] == path.stat().st_size
                 and row['bytes'] > 0
                 and type(receipt_hashes) is dict
                 and receipt_hashes.get(str(path)) == digest,
                 'proof material size or receipt hash differs')
            if category == 'assets':
                need(type(row.get('sha256')) is str
                     and HEX.fullmatch(row['sha256']) is not None
                     and row['sha256'] == digest,
                     'official proof material asset digest differs')
            expected.append(path)
    need(len(expected) == len(set(expected)),
         'duplicate official proof material member')
    return expected


def inventory(value, *, parent=None, minimum=1, expected=None):
    need(type(value) is dict and len(value) >= minimum,
         'nonempty physical hash inventory required')
    if expected is not None:
        need(set(value) == {str(path) for path in expected},
             'physical hash inventory membership differs')
    for name, digest in value.items():
        need(type(name) is str and type(digest) is str
             and HEX.fullmatch(digest) is not None and Path(name).is_absolute(),
             'invalid absolute physical hash inventory entry')
        path = Path(name)
        if parent is not None:
            confined(path, parent)
        need(sha(path) == digest, f'physical hash differs: {name}')
    return len(value)


def owner_row():
    need(sha(TABLE) == TABLE_SHA256, 'original readable16 owner table differs')
    rows = [row for row in read_json(TABLE)['entries']
            if row.get('owner') == 'field-return-wrappers-source']
    need(len(rows) == 1, 'one original Field wrapper owner required')
    row = rows[0]
    need(row['originalSource']['path'] == 'examples/rust_backend/field_return_wrappers.compact'
         and row['currentSource']['path'] ==
             'tools/compact-rust-backend/tests/strict-field-successors/api-followup/examples/rust_backend/field_return_wrappers.compact'
         and len(row['artifacts']) == 7,
         'original Field wrapper source/golden roster differs')
    for kind in ('originalSource', 'currentSource'):
        pin = row[kind]
        path = confined(ROOT / pin['path'], ROOT)
        need(pin['mode'] == '100644' and path.stat().st_size == pin['bytes']
             and sha(path) == pin['sha256'],
             f'physical Field wrapper {kind} differs')
    return row


def checker_closure(source_hashes, root, owner):
    """Require the actual derived child, its validator, helper and owner inputs."""
    required = {
        'tools/compact-rust-backend/check_field_return_wrappers_proof_runtime120.py': DERIVED_SHA256,
        'tools/compact-rust-backend/current_readable_sdk_runtime120_field_proof_derivation.py': DERIVATION_SHA256,
        'tools/compact-rust-backend/wrapper_v3_proof.py': HELPER_SHA256,
        owner['originalSource']['path']: owner['originalSource']['sha256'],
        owner['currentSource']['path']: owner['currentSource']['sha256'],
    }
    need(type(source_hashes) is dict
         and all(source_hashes.get(str(root / path)) == digest
                 for path, digest in required.items()),
         'Field wrapper source closure omits derived checker/derivation/helper/owner')


def original_goldens(generated, row):
    compared = {}
    for pair in row['artifacts']:
        pin = pair['readable']
        expected = confined(ROOT / pin['path'], ROOT)
        need(pin['mode'] == '100644' and expected.stat().st_size == pin['bytes']
             and sha(expected) == pin['sha256'], 'Field wrapper golden pin differs')
        relative = expected.relative_to(ROOT / row['root']).as_posix()
        selected = ('contract/lib.rs' if relative == 'lib.raw.rs' else
                    'contract/compact-rust-ir.json' if relative == 'source-ir.json'
                    else 'contract/' + relative)
        actual = confined(generated / selected, generated)
        need(sha(actual) == pin['sha256']
             and actual.read_bytes() == expected.read_bytes(),
             f'whole Field wrapper golden differs: {selected}')
        need(selected not in compared, 'duplicate Field wrapper golden')
        compared[selected] = pin['sha256']
    need(set(compared) == {'contract/lib.rs', 'contract/compact-rust-ir.json',
                           *(f'contract/checked-programs/program-{i}.json' for i in range(5))},
         'all seven original Field wrapper goldens required')
    return compared


def manifest_assets(manifest):
    found = {}
    def visit(prefix, entries):
        need(type(entries) is dict and entries.get('type') == 'directory',
             'generated manifest directory differs')
        for name, entry in entries.items():
            if name == 'type':
                continue
            need(type(name) is str and name not in ('', '.', '..')
                 and '/' not in name and '\\' not in name and type(entry) is dict,
                 'unsafe generated manifest member')
            relative = f'{prefix}/{name}'
            if entry.get('type') == 'directory':
                visit(relative, entry)
            else:
                need(entry.get('type') == 'file'
                     and type(entry.get('size')) is int and entry['size'] > 0
                     and type(entry.get('hash')) is str
                     and HEX.fullmatch(entry['hash']) is not None,
                     'generated manifest leaf differs')
                found[relative] = (entry['hash'], entry['size'])
    for directory in ('compiler', 'contract', 'zkir'):
        visit(directory, manifest[directory])
    return found


def validate_summary(result):
    need(type(result) is dict
         and result.get('format') == 'compact-field-return-wrappers-proof/v2'
         and result.get('status') == 'passed'
         and result.get('scope') ==
             'two fresh selected Field-wrapped Set insert functional-derived call proofs and funded default-strict local transactions'
         and result.get('constructor_execution_proved') is False
         and result.get('unselected_branch_proved') is False,
         'Field wrapper proof result scope differs')
    calls = result.get('calls')
    need(type(calls) is list and len(calls) == 2
         and all(type(row) is dict for row in calls)
         and [row.get('key') for row in calls] == [5, 6],
         'replacement and new insertion call proofs required')
    for index, row in enumerate(calls):
        need(type(row.get('key')) is int
             and type(row.get('before')) is int and row['before'] == 1
             and type(row.get('after')) is int and row['after'] == index + 1
             and type(row.get('proof_bytes')) is int and row['proof_bytes'] > 0
             and type(row.get('transaction_proof_bytes')) is int
             and row['transaction_proof_bytes'] > 0
             and type(row.get('transaction_proof_version')) is int
             and row['transaction_proof_version'] == 3
             and type(row.get('positive_fee_dust_spends')) is int
             and row['positive_fee_dust_spends'] == 1
             and row.get('changed_result_same_geometry') is True
             and row.get('changed_binding_rejected') is True
             and row.get('changed_result_rejected') is True
             and row.get('strict_application') == 'default'
             and row.get('replay_refusal') == 'IntentAlreadyExists'
             and row.get('replay_unchanged') is True,
             f'Field wrapper call {index} proof/application/refusal differs')


def component_snapshots(components, output, expected_target_dir, *, post_cleanup_data_only=False):
    need(type(components) is dict
         and set(components) == {'compactc', 'compactc-scheme', 'zkir', 'runner'},
         'four physical component snapshots required')
    expected_target_dir = Path(expected_target_dir)
    need(expected_target_dir.is_absolute()
         and not expected_target_dir.is_relative_to(output)
         and expected_target_dir.resolve(strict=not post_cleanup_data_only)
             == expected_target_dir,
         'independently supplied physical Cargo target required')
    for name, component in components.items():
        snapshot = confined(component['snapshot'], output)
        source = Path(component['source'])
        need(source.is_absolute() and type(component['size']) is int
             and component['size'] == snapshot.stat().st_size
             and sha(snapshot) == component['sha256'],
             f'{name}: physical snapshot changed')
        need(source != snapshot and not source.is_relative_to(output),
             f'{name}: component source aliases retained output')
        if name == 'runner':
            need(snapshot == output / 'bin/proof-runner'
                 and source == expected_target_dir / 'proof-checks/compact-rust-proof-smoke',
                 'Cargo proof-checks runner source path differs')
        if name == 'runner' and post_cleanup_data_only:
            need(not source.exists() and not source.is_symlink(),
                 'post-cleanup mode requires absent Cargo runner source')
        else:
            need(source.resolve(strict=True) == source
                 and (source.stat().st_dev, source.stat().st_ino)
                     != (snapshot.stat().st_dev, snapshot.stat().st_ino)
                 and sha(source) == component['sha256'],
                 f'{name}: physical source changed')


def result_artifacts(generated, result):
    results = [generated / 'field-wrappers-proof-result.json']
    proof_hashes = set()
    for index, row in enumerate(result['calls']):
        base = generated / f'field-wrappers-{index}'
        paths = [Path(str(base) + suffix) for suffix in SUFFIXES]
        proof, _, _, transaction, tx, _, after, replay = paths
        need(all(path.stat().st_size > 0 and sha(path) for path in paths)
             and proof.stat().st_size == row['proof_bytes']
             and transaction.stat().st_size == row['transaction_proof_bytes']
             and (type(row.get('transaction_bytes')) is not int
                  or tx.stat().st_size == row['transaction_bytes'])
             and sha(after) == sha(replay),
             f'Field wrapper call {index} retained proofs/application/replay differ')
        proof_hashes.update((sha(proof), sha(transaction)))
        results.extend(paths)
    need(len(proof_hashes) == 4, 'two distinct fresh standalone and transaction proofs required')
    need({str(path) for path in generated.glob('field-wrappers-*') if path.is_file()}
         == {str(path) for path in results},
         'unaccounted Field wrapper result file')
    return results, len(proof_hashes)


def audit(output, expected_head, parameter_cache, expected_target_dir, *, post_cleanup_data_only=False):
    need(sys.pycache_prefix == '/dev/null',
         'isolated Python bytecode required for Field wrapper proof audit')
    output, parameter_cache = Path(output).absolute(), Path(parameter_cache).absolute()
    need(output.is_dir() and output.resolve(strict=True) == output,
         'physical proof output directory required')
    need(parameter_cache.is_dir() and parameter_cache.resolve(strict=True) == parameter_cache,
         'physical parameter cache required')
    need(re.fullmatch('[0-9a-f]{40}', expected_head) is not None,
         'exact expected source head required')
    need(subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
         == expected_head
         and not subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT),
         'audit checkout must be clean at exact proof source head')
    need(sha(CHECKER) == CHECKER_SHA256 and sha(DERIVED) == DERIVED_SHA256
         and sha(DERIVATION) == DERIVATION_SHA256
         and sha(HELPER) == HELPER_SHA256,
         'Field wrapper original/derived checker, derivation or helper differs')
    derived = derivation.inspect_unarmed(environment={})
    need(derived['status'] == 'UNARMED_FIELD_PROOF_STATIC_DERIVATION_ONLY'
         and derived['originalCheckerSHA256'] == CHECKER_SHA256
         and derived['derivedCheckerSHA256'] == DERIVED_SHA256
         and derived['sdkExecuted'] is False
         and derived['proofExecuted'] is False,
         'original-to-runtime120 Field proof checker derivation differs')
    need(sha(AUTHORITY) == AUTHORITY_SHA256
         and sha(Path(str(AUTHORITY) + '.asc')) == SIGNATURE_SHA256,
         'original golden expectation policy bytes differ')
    policy = read_json(AUTHORITY)
    need(policy['grant'] == 'READABLE16_ORIGINAL_GOLDEN_EXPECTATIONS_ONLY'
         and policy['counts']['originalGoldens'] == 108
         and policy['counts']['runtimeSources'] == 120,
         'original golden expectation policy scope differs')
    owner = owner_row()
    receipt = read_json(confined(output / 'receipt.json', output))
    need(receipt['format'] == 'compact-field-return-wrappers-proof-gate/v2'
         and receipt['status'] == 'passed'
         and receipt['source_head'] == expected_head
         and receipt['source_dirty'] is False
         and receipt['scope'] ==
             'two source-bound functional-derived call proofs and default-strict funded local transactions'
         and receipt['constructor_execution_proved'] is False
         and receipt['full_integration_acceptance'] == 'OPEN',
         'Field wrapper checker receipt scope differs')
    commands = receipt['commands']
    need(type(commands) is list and [row.get('label') for row in commands] == LABELS
         and all(type(row.get('exit_code')) is int and row['exit_code'] == 0
                 for row in commands),
         'all fourteen successful original checker commands required')
    for row in commands:
        need(sha(confined(row['log'], output)) == row['log_sha256'],
             'checker command log changed')
        if 'stdout' in row:
            item = row['stdout']
            need(sha(confined(item['path'], output)) == item['sha256'],
                 'checker command stdout changed')
    components = receipt['components']
    component_snapshots(components, output, expected_target_dir,
                        post_cleanup_data_only=post_cleanup_data_only)
    need(commands[0]['argv'] == ['cargo', 'metadata', '--locked', '--offline',
                                '--format-version', '1']
         and commands[1]['argv'] == ['cargo', 'build', '--profile', 'proof-checks',
                                     '--locked', '--offline', '-p',
                                     'compact-rust-proof-smoke', '--features',
                                     'extended-readable-api'],
         'original Field wrapper runner setup differs')
    source_hashes = receipt['source_hashes']
    checker_closure(source_hashes, ROOT, owner)
    source_count = inventory(source_hashes, parent=ROOT, minimum=100)
    generated = confined(output / 'generated', output)
    need(commands[2]['argv'] == [components['compactc']['snapshot'], '--target',
                                'rust', '--rust-functional-ledger9',
                                '--rust-runtime-root', str(ROOT), '--skip-zk',
                                owner['currentSource']['path'], str(generated)]
         and commands[3]['argv'] == ['rustfmt', '--edition', '2024',
                                     str(output / 'formatted-lib.rs')],
         'Field wrapper generation/format command differs')
    golden = original_goldens(generated, owner)
    snapshot = receipt['generated']
    need(type(snapshot) is dict and type(snapshot.get('assets')) is dict
         and set(snapshot['assets']) == RUST_ONLY_ASSETS
         and set(golden) <= set(snapshot['assets']),
         'complete Field wrapper generated asset inventory required')
    for relative, digest in snapshot['assets'].items():
        need(type(relative) is str and not Path(relative).is_absolute()
             and '..' not in Path(relative).parts
             and HEX.fullmatch(digest) is not None
             and sha(confined(generated / relative, generated)) == digest,
             f'Field wrapper generated asset differs: {relative}')
    manifest = generated / 'compiler/contract-manifest.json'
    need(sha(manifest) == snapshot['manifest_sha256'],
         'Field wrapper generated manifest differs')
    manifest_rows = manifest_assets(read_json(manifest))
    need(set(manifest_rows) == set(snapshot['assets'])
         and all(manifest_rows[name] ==
                 (snapshot['assets'][name],
                  (generated / name).stat().st_size)
                 for name in manifest_rows),
         'Field wrapper generated manifest assets differ')
    formatted = output / 'formatted-lib.rs'
    need(sha(formatted) == receipt['formatted_rust_sha256'],
         'formatted Field wrapper Rust differs')
    generated_expected = [generated / relative for relative in snapshot['assets']]
    generated_expected += [manifest, formatted]
    generated_count = inventory(receipt['generated_hashes'], parent=output,
                                expected=generated_expected)
    negative = confined(output / 'changed-ir', output)
    refusal = receipt['changed_ir_refusal']
    stderr = confined(output / 'changed-ir.stderr', output)
    changed_ir = confined(negative / 'contract/compact-rust-ir.json', output)
    changed_body = read_json(changed_ir)
    original_body = read_json(generated / 'contract/compact-rust-ir.json')
    need(type(changed_body) is dict and type(original_body) is dict,
         'changed IR object differs')
    original_body['contractName'] = 'changed-field-wrappers-proof-source'
    need(type(refusal['exit_code']) is int and refusal['exit_code'] != 0
         and refusal['before_keys_or_state'] is True
         and 'Proof artifact IR differs from the generated source fixture'
             in stderr.read_text() and sha(stderr)
         and changed_body == original_body
         and sha(changed_ir) != sha(generated / 'contract/compact-rust-ir.json')
         and not (negative / 'keys').exists()
         and not list(negative.glob('field-wrappers-*')),
         'changed full IR did not refuse before keys/state')
    need(commands[4]['argv'] == [components['zkir']['snapshot'], '--version']
         and (output / 'zkir-version.stdout').read_text().strip() ==
             'midnight-zkir 3.2.0',
         'published direct ZKIR version differs')
    models = receipt['models']
    need(type(models) is dict and set(models) == set(GEOMETRY),
         'five wrapper ZKIR models required')
    for ordinal, (name, (k, rows)) in enumerate(GEOMETRY.items(), 5):
        row = commands[ordinal]
        need(row['argv'] == [components['zkir']['snapshot'], 'mock-compile',
                              str(generated / f'zkir/{name}.zkir')]
             and models[name] == {'k': k, 'rows': rows,
                                  'selected': name == 'inferred'}
             and f'(k={k}, rows={rows})' in Path(row['log']).read_text(),
             f'{name}: wrapper model differs')
    need(commands[10]['argv'] == [components['runner']['snapshot'],
                                 '--prepare-proof-material', '--verify-only',
                                 '--parameter-k', '7']
         and commands[11]['argv'] == [components['zkir']['snapshot'], 'compile',
                                     str(generated / 'zkir/inferred.zkir'),
                                     str(generated / 'keys/inferred.prover'),
                                     str(generated / 'keys/inferred.verifier')]
         and receipt['keygen'] == [{'mode': 'fresh direct native',
                                    'circuit': 'inferred', 'k': 7, 'rows': 61}]
         and '(k=7, rows=61)' in Path(commands[11]['log']).read_text(),
         'fresh inferred k7/61 keygen differs')
    material = read_json(output / 'proof-material.json')
    need(material['format'] == 'compact-proof-material/v1'
         and material['mode'] == 'verify-only'
         and material['verification'] ==
             'all files checked against locked upstream SHA256 tables'
         and material['requested_parameter_k'] == [7]
         and Path(material['cache_directory']).resolve(strict=True) == parameter_cache
         and [row for row in material['parameters'] if row.get('k') == 7]
             == [{'bytes': 24964, 'k': 7, 'name': 'bls_midnight_2p7'}]
         and sha(parameter_cache / 'bls_midnight_2p7') == K7_SHA256,
         'official inferred k7 proof material differs')
    material_expected = material_rows(material, parameter_cache,
                                      receipt['material_hashes'])
    material_expected += [generated / f'keys/inferred.{ext}'
                          for ext in ('prover', 'verifier')]
    material_expected += [generated / f'zkir/inferred.{ext}'
                          for ext in ('zkir', 'bzkir')]
    inventory(receipt['material_hashes'], expected=material_expected)
    need(commands[12]['argv'] == [components['runner']['snapshot'],
                                 '--field-return-wrappers', str(generated)]
         and commands[13]['argv'] == [components['runner']['snapshot'],
                                     '--field-return-wrappers-verify', str(generated)],
         'Field wrapper prove/apply/separate verification commands differ')
    result_path = generated / 'field-wrappers-proof-result.json'
    result = read_json(result_path)
    need(result == receipt['proof_result'],
         'Field wrapper result differs from checker receipt')
    validate_summary(result)
    verify_log = Path(commands[13]['log']).read_text().splitlines()
    need(verify_log == [f'inferred/{index}: standalone v3 proof verified and corruption refused'
                        for index in range(2)],
         'separate same-runner verification/corruption refusal differs')
    results, distinct_proofs = result_artifacts(generated, result)
    inventory(receipt['result_hashes'], parent=output, expected=results)
    ledger = receipt['ledger_static']
    packages = [row for row in tomllib.loads((ROOT / 'Cargo.lock').read_text())['package']
                if row['name'] == 'midnight-ledger-v9']
    need(len(packages) == 1 and type(ledger) is dict
         and ledger['package'] == packages[0]['name']
         and ledger['version'] == packages[0]['version']
         and ledger['source'] == packages[0]['source'],
         'Ledger/Dust static source differs from Cargo lock')
    inventory(receipt['dust_fixture_hashes'],
              parent=Path(ledger['static_directory']), minimum=7)
    return {'status': ('CHECKER_OUTPUT_DATA_AUDITED_POST_CLEANUP_ONLY'
                       if post_cleanup_data_only else 'CHECKER_OUTPUT_DATA_AUDITED_ONLY'),
            'sourceHead': expected_head, 'expectedCargoTarget': str(expected_target_dir),
            'sourceInputsRehashed': source_count,
            'originalGoldenFilesWholeEqual': len(golden),
            'generatedAssetsRehashed': len(snapshot['assets']),
            'generatedFilesWithManifestAndFormattingRehashed': generated_count,
            'recordedCommands': len(commands),
            'freshCallProofsReported': 2,
            'distinctRetainedProofBodies': distinct_proofs,
            'fundedStrictApplicationsReported': 2,
            'replayRefusalsReported': 2,
            'separateSameRunnerVerifierInvocations': 1,
            'independentVerifierImplementation': False,
            'signedGrantAudited': False,
            'physicalRunnerSourceRehashed': not post_cleanup_data_only,
            'overallProofQualificationGranted': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--parameter-cache', type=Path, required=True)
    parser.add_argument('--expected-target-dir', type=Path, required=True,
                        help='Exact Cargo target from the independently verified signed preflight')
    parser.add_argument('--post-cleanup-data-only', action='store_true',
                        help='Weaker retained data-only custody after runner target cleanup')
    args = parser.parse_args()
    print(json.dumps(audit(args.output, args.expected_head, args.parameter_cache,
                          args.expected_target_dir,
                          post_cleanup_data_only=args.post_cleanup_data_only), sort_keys=True))
