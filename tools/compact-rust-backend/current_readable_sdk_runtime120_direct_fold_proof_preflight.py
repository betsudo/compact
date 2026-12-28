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

"""Unarmed exact-head preflight for the complete runtime120 direct Fold proof.

This records the compiler, ZKIR, k=6/7/8 parameters and the original unfiltered
ten-case command. It signs nothing and creates no key, proof or transaction.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess

import check_upstream_ledger9_vector_casts as provenance
import current_extended_sources_direct_fold_proof_runtime120 as source_helper
import current_readable_sdk_runtime120_direct_fold_proof_derivation as derivation
import current_readable_sdk_runtime120_toolchain_preflight as sdk_preflight
import current_readable_sdk_runtime120_policy as policy
import current_readable_sdk_runtime120_candidate as candidate

ROOT = candidate.ROOT
SCHEMA = 'compact-runtime120-direct-fold-local-proof-preflight/v1'
STATUS = 'SOURCE_TOOLCHAIN_PROOF_PREFLIGHT_ONLY'
CASE = 'direct-fold'
OWNER = 'direct-fold-ten-case-family'
PROFILE = source_helper.PROFILE
PROOF_EPOCH = source_helper.PROOF_EPOCH
AUTHORITY_SCHEMA = 'compact-runtime120-direct-fold-local-proof-authority/v1'
GO_SCHEMA = 'compact-runtime120-direct-fold-local-proof-go/v1'
GRANT = 'ONE_DARWIN_ARM64_DIRECT_FOLD_PROOF_VERIFY_FUNDED_STRICT_REPLAY_ONLY'
BUILD_ADMISSION_COMMAND = 'verify-build-grant'
K_SHA256 = {
    6: 'cf2ad6be7d0fedf5bec2aaa35f6be4aca33053d74268fdf5aa54fcb2891ea6df',
    7: 'e82ae890c080188355f37feaffe91372584cd810615082d9143d4dec0453fd9d',
    8: '909b707551eaaea79828e883cde6fc46ab15986c3b1d791bed462c9e2805c933',
}
# Pinned midnight-ledger 054aaad9 data-provider table in Cargo.lock.
MIN_FREE_BYTES = 50 * 1024 ** 3
MAX_SECONDS = 10800
EXPECTED_GEOMETRY = {
    'counter-local-capture': {'k': 8, 'rows': 192},
    'counter-capture': {'k': 8, 'rows': 134},
    'single': {'k': 7, 'rows': 93},
    'empty-ordered': {'k': 6, 'rows': 46},
    'captured': {'k': 7, 'rows': 97},
    'multiple-inputs': {'k': 7, 'rows': 119},
    'effectful-reducer': {'k': 7, 'rows': 116},
    'witness-reducer': {'k': 7, 'rows': 93},
    'inline-effectful': {'k': 7, 'rows': 118},
    'inline-branch': {'k': 8, 'rows': 234},
}
EXPECTED_CALLS = {
    'counter-local-capture': [11], 'counter-capture': [6],
    'single': [12], 'empty-ordered': [9], 'captured': [123],
    'multiple-inputs': [24], 'effectful-reducer': [123],
    'witness-reducer': [123], 'inline-effectful': [123],
    'inline-branch': [123, 134],
}
EXCLUDED = ['PROOF_EXECUTION', 'SDK_PROOF_VERIFICATION', 'FUNDED_APPLICATION',
            'LITERAL_VECTOR_PROOF', 'VALUED_VECTOR_PROOF', 'MAP_PROOF',
            'PR831_PROOF', 'SOURCE430',
            'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
            'NATIVE_LINUX_INTEGRATION', 'READABLE16_COHORT_COMPLETE']


def need(value, message):
    if not value:
        raise ValueError(message)


def file_sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verified_ks(directory):
    """Bind all three official selected direct Fold SRS parameters."""
    directory = Path(directory)
    need(directory.is_absolute() and directory.resolve(strict=True) == directory
         and directory.is_dir(), 'absolute physical MIDNIGHT_PP directory required')
    selected = {}
    for k, sha256 in K_SHA256.items():
        path = directory / f'bls_midnight_2p{k}'
        need(path.is_file() and not path.is_symlink() and path.stat().st_size > 0
             and file_sha(path) == sha256,
             f'locked direct Fold k{k} parameter differs')
        selected[str(k)] = sdk_preflight.pin(path)
    return selected


def _source_paths():
    paths = {
        'proofChecker': derivation.DERIVED['path'],
        'proofGrantCore': 'tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py',
        'originalProofChecker': derivation.ORIGINAL['path'],
        'proofDerivation': 'tools/compact-rust-backend/current_readable_sdk_runtime120_direct_fold_proof_derivation.py',
        'proofHelper': 'tools/compact-rust-backend/current_extended_sources_direct_fold_proof_runtime120.py',
        'proofPreflight': 'tools/compact-rust-backend/current_readable_sdk_runtime120_direct_fold_proof_preflight.py',
        'proofBuildGate': 'tools/compact-rust-backend/current_readable_sdk_runtime120_direct_fold_proof_gate.py',
        'proofAuditor': 'tools/compact-rust-backend/audit_direct_fold_runtime120_proof.py',
        'claimPrimitives': 'tools/compact-rust-backend/current_readable_sdk_runtime120_execution_gate.py',
        'signatureVerifier': 'tools/compact-rust-backend/current_readable_raw_v3_selector.py',
        'goldenPolicyCode': 'tools/compact-rust-backend/current_readable_sdk_runtime120_policy.py',
        'rustBuild': 'tools/compact-rust-proof-smoke/build.rs',
        'rustSelection': 'tools/compact-rust-proof-smoke/src/current_extended.rs',
        'goldenSubject': policy.AUTHORITY,
        'goldenSignature': policy.SIGNATURE,
        'candidateManifest': candidate.MANIFEST,
        'lockfile': 'Cargo.lock',
    }
    return {name: candidate.physical._physical_file(path)[1]
            for name, path in paths.items()}


def _owner_pins():
    # Validate the signed golden policy in its unselected context. During the
    # admitted proof run, the ambient environment already selects the Fold SDK.
    policy._signed_context({})
    table = candidate.historical._readable_rows()
    signed = candidate._golden_entries(table)
    rows = [row for row in table['entries']
            if row['owner'] in source_helper.OWNERS]
    need(len(rows) == 10 and {row['owner'] for row in rows} == source_helper.OWNERS,
         'complete ten-case direct Fold proof owner required')
    selected = {}
    for case in source_helper.CASES:
        owner = f'direct-fold-{case}-source'
        matches = [row for row in rows if row['owner'] == owner]
        need(len(matches) == 1 and len(matches[0]['artifacts']) == 5,
             f'{case}: five signed original goldens required')
        row = matches[0]
        need(row['originalSource']['path']
             == f'examples/rust_backend/direct_fold/{case}.compact'
             and row['currentSource']['path'] == (
                 'tools/compact-rust-backend/tests/strict-field-successors/'
                 f'api-followup/examples/rust_backend/direct_fold/{case}.compact'),
             f'{case}: original/readable direct Fold source differs')
        golden = [(path, digest, size) for name, path, digest, size in signed
                  if name == owner]
        expected_paths = {
            'contract/lib.rs', 'contract/compact-rust-ir.json',
            'contract/compact-rust-origins.raw.json',
            'contract/rust-capabilities.json',
            'contract/checked-programs/program-0.json'}
        expected_bytes = sorted((pair['readable']['sha256'],
                                 pair['readable']['bytes'])
                                for pair in row['artifacts'])
        need(len(golden) == 5
             and {path for path, _, _ in golden} == expected_paths
             and sorted((digest, size) for _, digest, size in golden)
                 == expected_bytes,
             f'{case}: signed original Fold goldens required')
        pins = [row['originalSource'], row['currentSource'],
                *(pair['readable'] for pair in row['artifacts'])]
        for pin in pins:
            candidate.physical._physical(pin)
        selected[case] = {
            'owner': owner, 'originalSource': row['originalSource'],
            'readableSource': row['currentSource'],
            'originalGoldens': [pair['readable'] for pair in row['artifacts']]}
    return selected


def source_state():
    state = sdk_preflight.source_state(clean=True)
    need(state['root'] == str(ROOT), 'proof preflight source root differs')
    return state


def toolchain(compiler, recipe_path, zkir):
    """Inspect pinned local tools; no compiler, keygen or Cargo build."""
    need(all(Path(path).is_absolute() for path in (compiler, recipe_path, zkir)),
         'absolute compiler, recipe and ZKIR paths required')
    compiler = Path(compiler).resolve(strict=True)
    scheme = compiler.with_name('compactc-scheme').resolve(strict=True)
    zkir = Path(zkir).resolve(strict=True)
    state = source_state()
    recipe = provenance.compiler_recipe_identity(
        Path(recipe_path), state, compiler, scheme)
    version = subprocess.run([zkir, '--version'], cwd=ROOT,
                             capture_output=True, text=True, timeout=30, check=False)
    need(version.returncode == 0 and version.stdout.strip() == 'midnight-zkir 3.2.0'
         and not version.stderr, 'published ZKIR v3 3.2.0 required')
    tools = sdk_preflight.toolchain_snapshot()
    return {'compiler': sdk_preflight.pin(compiler),
            'scheme': sdk_preflight.pin(scheme), 'recipe': recipe,
            'zkir': sdk_preflight.pin(zkir), 'zkirVersion': version.stdout.strip(),
            'rust': {key: tools[key] for key in
                     ('cargo', 'rustc', 'cargoVersion', 'rustcVersion',
                      'rustSysroot', 'python', 'pythonVersion', 'nix',
                      'sha256sum')}}


def snapshot(compiler, recipe_path, zkir, parameter_dir, output, cargo_target):
    """Produce a reviewable proposal without signing, claiming or executing."""
    need(platform.system() + '/' + platform.machine() in ('Darwin/arm64', 'Linux/aarch64'),
         'runtime120 proof source preflight host differs')
    env = os.environ
    need(not any(key in env for key in (
        'MIDNIGHT_PROOF_SERVER', 'LD_LIBRARY_PATH', source_helper.PROOF_MARKER,
        'COMPACT_RUNTIME120_READABLE_PROOF_EPOCH',
        'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH',
        'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH'))
         and not any(key.startswith(prefix) for key in env for prefix in
                     ('RUNTIME120_DIRECT_FOLD_PROOF_', 'RUNTIME120_MAP_PROOF_',
                      'RUNTIME120_LITERAL_VECTOR_PROOF_',
                      'RUNTIME120_VALUED_VECTOR_PROOF_', 'RUNTIME120_LOCAL_',
                      'COMPACT_VECTOR_QUALIFICATION_')),
         'mixed proof selector or remote proof server refused')
    need(env.get('MIDNIGHT_PP') == str(parameter_dir),
         'MIDNIGHT_PP must equal the explicit verified parameter directory')
    output = sdk_preflight._absent_path(output, 'direct Fold proof output')
    cargo_target = sdk_preflight._absent_path(cargo_target, 'direct Fold proof Cargo target')
    sdk_preflight._separate_destinations(output, cargo_target)
    state = source_state()
    derived = derivation.inspect_unarmed(environment=env)
    need(derived['status'] == 'UNARMED_DIRECT_FOLD_PROOF_STATIC_DERIVATION_ONLY'
         and derived['runtimeInputPaths'] == 838
         and derived['originalGoldens'] == 108
         and derived['foldOriginalGoldens'] == 50
         and derived['selectedCases'] == 10
         and derived['expectedCommands'] == 64
         and derived['expectedCallProofs'] == 11,
         'signed original direct Fold proof source/goldens required')
    owners = _owner_pins()
    parameters = verified_ks(parameter_dir)
    tools = toolchain(compiler, recipe_path, zkir)
    need(source_state() == state, 'source changed during proof preflight')
    command = [tools['rust']['python']['path'], '-B',
               str(ROOT / derivation.DERIVED['path']), '--readable-sdk',
               '--readable-sdk-profile', PROFILE,
               '--compiler', tools['compiler']['path'],
               '--zkir', tools['zkir']['path'],
               '--target-dir', str(cargo_target), '--output', str(output)]
    return {'schema': SCHEMA, 'status': STATUS, 'case': CASE, 'owner': OWNER,
            'profile': PROFILE, 'proofEpoch': PROOF_EPOCH,
            'grantSchemaPlanned': AUTHORITY_SCHEMA,
            'goSchemaPlanned': GO_SCHEMA, 'grantPlanned': GRANT,
            'buildAdmissionCommandPlanned': BUILD_ADMISSION_COMMAND,
            'platform': platform.system() + '/' + platform.machine(),
            'source': state, 'bindings': _source_paths(),
            'foldOwnerPins': owners,
            'sourceCounts': {'runtimeInputPaths': 838, 'runtimeSources': 120,
                             'originalGoldens': 108,
                             'runtimeInputAggregateSHA256': source_helper.sources.INPUT_AGGREGATE_SHA256,
                             'goldenAggregateSHA256': candidate.GOLDEN_AGGREGATE},
            'tools': tools, 'parameters': {'directory': str(parameter_dir),
                                           'requestedK': [6, 7, 8],
                                           'locked': parameters},
            'plan': {'argv': command, 'output': str(output),
                     'cargoTarget': str(cargo_target), 'maxSeconds': MAX_SECONDS,
                     'minimumFreeBytes': MIN_FREE_BYTES,
                     'environment': {'MIDNIGHT_PP': str(parameter_dir),
                                     'RUSTUP_TOOLCHAIN': '1.99.0',
                                     'COMPACTC_SCHEME': tools['scheme']['path'],
                                     'CARGO_TARGET_DIR': str(cargo_target),
                                     'MIDNIGHT_PROOF_SERVER': 'ABSENT',
                                     'LD_LIBRARY_PATH': 'ABSENT'},
                     'expectedCases': list(source_helper.CASES),
                     'expectedCommands': 64, 'expectedCallProofs': 11,
                     'expectedCalls': EXPECTED_CALLS,
                     'expectedGeometry': EXPECTED_GEOMETRY},
            'notQualifiedFor': EXCLUDED,
            'proofGrantIssued': False, 'goIssued': False, 'runnerBuilt': False,
            'proofExecuted': False, 'fundedApplicationQualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--compiler-recipe', type=Path, required=True)
    parser.add_argument('--zkir', type=Path, required=True)
    parser.add_argument('--parameter-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cargo-target', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    receipt = sdk_preflight._absent_path(args.receipt, 'direct Fold proof preflight receipt')
    value = snapshot(args.compiler, args.compiler_recipe, args.zkir,
                     args.parameter_dir, args.output, args.cargo_target)
    sdk_preflight._separate_destinations(receipt, Path(value['plan']['output']),
                                          Path(value['plan']['cargoTarget']))
    need(source_state() == value['source'], 'source changed before proof preflight record')
    with receipt.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps({'status': value['status'], 'receipt': str(receipt)}, sort_keys=True))


if __name__ == '__main__':
    main()
