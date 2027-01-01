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

"""Independently audit one completed runtime120 Map proof checker's retained data.

This is read-only. It rehashes the physical checker inputs and outputs; it does
not admit the separate signed proof grant or execute a verifier implementation.
The standalone verifier is a separate invocation of the same Rust runner.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import tomllib


ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / 'tools/compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/sources.json'
TABLE_SHA256 = '58a875e7345bcf995ce42365523e3c7c9c7dcda85765849e60421142edd07a99'
CHECKER = ROOT / 'tools/compact-rust-backend/check_map_size_expression_proof_runtime120.py'
CHECKER_SHA256 = '559df19a25f7591e4d606f071257cb58d63a6d862ed66389b07775eb98e28a29'
AUTHORITY = ROOT / 'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json'
AUTHORITY_SHA256 = 'cea3c87cc9f04ca0b7771560fcd9876f9f964cfad925970a19f55ed4e33f7e3d'
SIGNATURE = Path(str(AUTHORITY) + '.asc')
SIGNATURE_SHA256 = '054dd939bf65c2c4f32a3408cc11f0ea3ef194b352db46f232bfd86781c4c9cb'
LABELS = ['cargo-metadata', 'build-runner', 'generate', 'format-generated',
          'zkir-version', 'model-put', 'verify-proof-material', 'keygen',
          'prove-verify-apply', 'verify-standalone']
SUFFIXES = ('.proof', '.preimage', '.inputs', '-transaction.proof',
            '-transaction.bin', '-state.bin', '-ledger-after.bin',
            '-ledger-replay.bin')
HEX = re.compile(r'[0-9a-f]{64}\Z')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    path = Path(path)
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and not path.is_symlink(),
         f'ordinary physical file required: {path}')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    def stamp(value):
        return (value.st_dev, value.st_ino, value.st_mode,
                value.st_nlink, value.st_size, value.st_mtime_ns,
                value.st_ctime_ns)
    need(stamp(path.lstat()) == stamp(info),
         f'file changed while audited: {path}')
    return digest.hexdigest()


def read_json(path, *, maximum=4_000_000):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink()
         and 0 < before.st_size <= maximum,
         f'bounded ordinary JSON required: {path}')

    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, f'duplicate JSON field: {key}')
            result[key] = value
        return result

    body = path.read_bytes()
    after = path.lstat()
    need(len(body) == before.st_size
         and (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
             == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
         f'JSON changed while audited: {path}')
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
             and HEX.fullmatch(digest) is not None,
             'invalid physical hash inventory entry')
        path = Path(name)
        need(path.is_absolute(), 'absolute physical hash path required')
        if parent is not None:
            confined(path, parent)
        need(sha(path) == digest, f'physical hash differs: {name}')
    return len(value)


def original_goldens(generated):
    need(sha(TABLE) == TABLE_SHA256, 'original readable16 table differs')
    table = read_json(TABLE)
    owners = [row for row in table['entries']
              if row.get('owner') == 'map-size-expression-source']
    need(len(owners) == 1, 'exact original Map size owner required')
    row = owners[0]
    need(len(row['artifacts']) == 10, 'all ten original Map goldens required')
    compared = {}
    for pair in row['artifacts']:
        pin = pair['readable']
        expected = confined(ROOT / pin['path'], ROOT)
        need(pin['mode'] == '100644' and expected.stat().st_size == pin['bytes']
             and sha(expected) == pin['sha256'],
             'original readable golden pin differs')
        relative = expected.relative_to(ROOT / row['root']).as_posix()
        selected = ('contract/lib.rs' if relative == 'lib.raw.rs' else
                    'contract/compact-rust-ir.json' if relative == 'source-ir.json'
                    else 'contract/' + relative)
        actual = confined(generated / selected, generated)
        need(sha(actual) == pin['sha256'] and actual.read_bytes() == expected.read_bytes(),
             f'whole original golden differs: {selected}')
        need(selected not in compared, 'duplicate original golden member')
        compared[selected] = pin['sha256']
    need(len(compared) == 10 and
         len([name for name in compared if name.startswith('contract/checked-programs/')]) == 8,
         'complete original Map checked-program set required')
    return compared


def audit(output, expected_head, parameter_cache):
    output = Path(output).absolute()
    parameter_cache = Path(parameter_cache).absolute()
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
    need(sha(CHECKER) == CHECKER_SHA256, 'exact derived proof checker differs')
    need(sha(AUTHORITY) == AUTHORITY_SHA256
         and sha(SIGNATURE) == SIGNATURE_SHA256,
         'signed original golden expectation pair differs')
    policy = read_json(AUTHORITY)
    need(policy['grant'] == 'READABLE16_ORIGINAL_GOLDEN_EXPECTATIONS_ONLY'
         and policy['counts']['originalGoldens'] == 108
         and policy['counts']['runtimeSources'] == 120
         and policy['auditedGoldenAggregateSHA256']
             == '1be6d0e850910a9e03e31f6de881c3e0273ca8fe7c551a4a05768717c9078d98',
         'original golden policy scope differs')
    receipt_path = confined(output / 'receipt.json', output)
    receipt = read_json(receipt_path)
    need(receipt['format'] == 'compact-map-size-expression-proof-gate/v2'
         and receipt['status'] == 'passed'
         and receipt['source_head'] == expected_head
         and receipt['source_dirty'] is False
         and receipt['constructor_execution_proved'] is False
         and receipt['full_integration_acceptance'] == 'OPEN',
         'Map proof checker scope or source differs')
    commands = receipt['commands']
    need(type(commands) is list and [row.get('label') for row in commands] == LABELS
         and all(type(row.get('exit_code')) is int and row['exit_code'] == 0
                 for row in commands),
         'complete ten successful original checker commands required')
    for row in commands:
        log = confined(row['log'], output)
        need(sha(log) == row['log_sha256'], 'checker command log changed')
        if 'stdout' in row:
            stdout = row['stdout']
            need(sha(confined(stdout['path'], output)) == stdout['sha256'],
                 'checker command stdout changed')
    generated = confined(output / 'generated', output)
    source_hashes = receipt['source_hashes']
    need(str(CHECKER) in source_hashes
         and source_hashes[str(CHECKER)] == CHECKER_SHA256,
         'derived Map checker absent from frozen source closure')
    table = read_json(TABLE)
    owner = [row for row in table['entries']
             if row.get('owner') == 'map-size-expression-source']
    need(len(owner) == 1 and str(ROOT / owner[0]['currentSource']['path']) in source_hashes,
         'readable original Map source absent from frozen source closure')
    source_count = inventory(source_hashes, parent=ROOT, minimum=800)
    golden_members = original_goldens(generated)
    observed = receipt['generated']
    need(type(observed) is dict and type(observed.get('assets')) is dict
         and len(observed['assets']) >= 23
         and set(golden_members) <= set(observed['assets']),
         'complete generated asset inventory required')
    for relative, digest in observed['assets'].items():
        need(type(relative) is str and not Path(relative).is_absolute()
             and '..' not in Path(relative).parts
             and HEX.fullmatch(digest) is not None,
             'unsafe or invalid generated asset')
        need(sha(confined(generated / relative, generated)) == digest,
             'generated declared asset differs')
    manifest = generated / 'compiler/contract-manifest.json'
    need(sha(manifest) == observed['manifest_sha256'],
         'generated compiler manifest differs')
    generated_expected = [generated / name for name in observed['assets']]
    generated_expected += [manifest, output / 'formatted-lib.rs']
    need(sha(output / 'formatted-lib.rs') == receipt['formatted_rust_sha256'],
         'formatted Rust differs')
    inventory(receipt['generated_hashes'], parent=output,
              expected=[str(path) for path in generated_expected])
    for label in ('changed_ir_refusal', 'changed_program_refusal'):
        row = receipt[label]
        need(type(row) is dict and type(row.get('exit_code')) is int
             and row['exit_code'] != 0 and row.get('before_keys_or_state') is True,
             f'{label} lost before-key refusal')
    need(receipt['keygen'] == {'mode': 'fresh direct native v3',
                               'circuit': 'put', 'k': 7, 'rows': 119},
         'Map k7/119 fresh keygen recipe differs')
    material = read_json(output / 'proof-material.json')
    need(material['mode'] == 'verify-only'
         and material['verification'] == 'all files checked against locked upstream SHA256 tables'
         and Path(material['cache_directory']).resolve(strict=True) == parameter_cache,
         'verified official parameter cache differs')
    material_paths = [confined(parameter_cache / row['name'], parameter_cache)
                      for row in material['assets'] + material['parameters']]
    material_paths += [generated / f'keys/put.{suffix}'
                       for suffix in ('prover', 'verifier')]
    material_paths += [generated / f'zkir/put.{suffix}'
                       for suffix in ('zkir', 'bzkir')]
    need(any(row['k'] == 7 for row in material['parameters']),
         'k7 proof parameter absent')
    inventory(receipt['material_hashes'],
              expected=[str(path) for path in material_paths])
    components = receipt['components']
    need(set(components) == {'compactc', 'compactc-scheme', 'zkir', 'runner'},
         'complete four component snapshots required')
    for name, component in components.items():
        snapshot = confined(component['snapshot'], output)
        source = Path(component['source'])
        need(source.is_absolute() and component['size'] == snapshot.stat().st_size
             and sha(snapshot) == sha(source) == component['sha256'],
             f'{name} physical source or snapshot changed')
    zkir_version = output / 'zkir-version.stdout'
    need(zkir_version.read_text().strip() == 'midnight-zkir 3.2.0',
         'published ZKIR v3 version differs')
    model = (output / 'logs/005-model-put.log').read_text()
    need('(k=7, rows=119)' in model, 'Map source model geometry differs')
    need(commands[7]['argv'][0] == components['zkir']['snapshot']
         and commands[8]['argv'] == [components['runner']['snapshot'],
                                     '--map-size-expression', str(generated)]
         and commands[9]['argv'] == [components['runner']['snapshot'],
                                     '--map-size-expression-verify', str(generated)],
         'keygen, prove/apply or separate verifier command differs')
    separate = output / 'verify-standalone.stdout'
    need(separate.read_text().splitlines() == [
        f'Map size {index}: separate v3 verification passed; corrupt proof refused'
        for index in range(2)],
        'separate same-runner verification or corruption refusal differs')
    result = read_json(generated / 'map-size-proof-result.json')
    need(result == receipt['proof_result']
         and result['format'] == 'compact-map-size-expression-proof/v2'
         and result['status'] == 'passed'
         and result['constructor_execution_proved'] is False
         and result['nested_adt_proved'] is False
         and [row['key'] for row in result['calls']] == [1, 2],
         'two original Map put proof results differ')
    results = [generated / 'map-size-proof-result.json']
    proof_hashes = set()
    for index, row in enumerate(result['calls']):
        need(row['before'] == 1 and row['after'] == row['key']
             and row['positive_fee_dust_spends'] == 1
             and row['transaction_proof_version'] == 3
             and row['transaction_proof_distinct'] is True
             and row['changed_result_same_geometry'] is True
             and row['changed_binding_rejected'] is True
             and row['changed_result_rejected'] is True
             and row['strict_application'] == 'default'
             and row['replay_refusal'] == 'IntentAlreadyExists'
             and row['replay_unchanged'] is True,
             f'Map put {index} proof/application/refusal result differs')
        base = generated / f'map-size-{index}'
        paths = [Path(str(base) + suffix) for suffix in SUFFIXES]
        proof, _, _, transaction, _, _, after, replay = paths
        need(type(row['proof_bytes']) is int and proof.stat().st_size == row['proof_bytes'] > 0
             and type(row['transaction_proof_bytes']) is int
             and transaction.stat().st_size == row['transaction_proof_bytes'] > 0,
             f'Map put {index} proof sizes differ')
        proof_hashes.update([sha(proof), sha(transaction)])
        need(after.read_bytes() == replay.read_bytes(),
             f'Map put {index} replay ledger changed')
        results.extend(paths)
    need(len(proof_hashes) == 4, 'four distinct retained Map proof bodies required')
    inventory(receipt['result_hashes'], parent=output,
              expected=[str(path) for path in results])
    need(type(receipt['ledger_static']) is dict
         and Path(receipt['ledger_static']['static_directory']).is_absolute(),
         'resolved Ledger/Dust static directory required')
    packages = [row for row in tomllib.loads((ROOT / 'Cargo.lock').read_text())['package']
                if row['name'] == 'midnight-ledger-v9']
    need(len(packages) == 1
         and receipt['ledger_static']['package'] == packages[0]['name']
         and receipt['ledger_static']['version'] == packages[0]['version']
         and receipt['ledger_static']['source'] == packages[0]['source'],
         'Ledger/Dust static source differs from exact Cargo lock')
    static = Path(receipt['ledger_static']['static_directory'])
    inventory(receipt['dust_fixture_hashes'], parent=static, minimum=7)
    return {'status': 'CHECKER_OUTPUT_DATA_AUDITED_ONLY',
            'sourceHead': expected_head, 'sourceInputsRehashed': source_count,
            'originalGoldenFilesWholeEqual': len(golden_members),
            'generatedAssetsRehashed': len(observed['assets']),
            'distinctRetainedProofBodies': len(proof_hashes),
            'fundedStrictApplicationReported': 2,
            'replayRefusalsReported': 2,
            'separateSameRunnerVerifierInvocations': 1,
            'independentVerifierImplementation': False,
            'signedGrantAudited': False,
            'overallProofQualificationGranted': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--parameter-cache', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.output, args.expected_head, args.parameter_cache),
                     sort_keys=True))
