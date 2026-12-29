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

"""Unarmed exact-head preflight for the runtime120 Unit proof owner.

This records the intended compiler, ZKIR, k=7 parameters and original four-call
command. It does not select the proof profile, sign a grant, build a runner, or
create keys, proofs or a funded transaction. The proof checker remains held.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess

import check_upstream_ledger9_vector_casts as provenance
import current_extended_sources_unit_proof_runtime120 as source_helper
import current_readable_sdk_runtime120_unit_proof_derivation as derivation
import current_readable_sdk_runtime120_toolchain_preflight as sdk_preflight
import current_readable_sdk_runtime120_policy as policy
import current_readable_sdk_runtime120_candidate as candidate

ROOT = candidate.ROOT
SCHEMA = 'compact-runtime120-unit-mutation-initializers-local-proof-preflight/v1'
STATUS = 'SOURCE_TOOLCHAIN_PROOF_PREFLIGHT_ONLY'
CASE = 'unit-mutation-initializers'
OWNER = 'unit-mutation-initializers-source'
PROFILE = source_helper.PROFILE
PROOF_EPOCH = source_helper.PROOF_EPOCH
AUTHORITY_SCHEMA = 'compact-runtime120-unit-mutation-initializers-local-proof-authority/v1'
GO_SCHEMA = 'compact-runtime120-unit-mutation-initializers-local-proof-go/v1'
GRANT = 'ONE_DARWIN_ARM64_UNIT_MUTATION_INITIALIZERS_PROOF_VERIFY_FUNDED_STRICT_REPLAY_ONLY'
BUILD_ADMISSION_COMMAND = 'verify-build-grant'
K7_NAME = 'bls_midnight_2p7'
# From the pinned midnight-base-crypto data-provider table in Cargo.lock's
# midnight-ledger 054aaad9 revision; the runner verifies all assets as well.
K7_SHA256 = 'e82ae890c080188355f37feaffe91372584cd810615082d9143d4dec0453fd9d'
MIN_FREE_BYTES = 50 * 1024 ** 3
MAX_SECONDS = 10800
GEOMETRY = {
    'conditional': (7, 61), 'nested': (7, 87), 'observed': (7, 65),
    'sequential': (7, 105), 'shadowed': (7, 85),
    'statement_field': (7, 61), 'statement_observed': (7, 82),
    'statement_shadowed': (8, 124), 'statement_unit': (7, 60),
    'trailing_conditional': (7, 77), 'trailing_unconditional': (7, 75),
    'unit_result': (7, 60), 'unused': (7, 62),
}
EXCLUDED = ['PROOF_EXECUTION', 'SDK_PROOF_VERIFICATION', 'FUNDED_APPLICATION',
            'MAP_PROOF', 'LITERAL_VECTOR_PROOF', 'VALUED_VECTOR_PROOF',
            'DIRECT_FOLD_PROOF', 'FIELD_PROOF', 'TUPLE_PROOF', 'SOURCE430',
            'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
            'NATIVE_LINUX_INTEGRATION', 'READABLE16_COHORT_COMPLETE']


def need(value, message):
    if not value:
        raise ValueError(message)


def file_sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verified_k7(directory):
    """Bind the exact parameter required by the Unit k7 circuits."""
    directory = Path(directory)
    need(directory.is_absolute() and directory.resolve(strict=True) == directory
         and directory.is_dir(), 'absolute physical MIDNIGHT_PP directory required')
    path = directory / K7_NAME
    need(path.is_file() and not path.is_symlink() and path.stat().st_size > 0
         and file_sha(path) == K7_SHA256, 'locked Unit k7 parameter differs')
    return sdk_preflight.pin(path)


def _source_paths():
    paths = {
        'proofChecker': derivation.DERIVED['path'],
        'originalProofChecker': derivation.ORIGINAL['path'],
        'proofDerivation': 'tools/compact-rust-backend/current_readable_sdk_runtime120_unit_proof_derivation.py',
        'proofHelper': 'tools/compact-rust-backend/current_extended_sources_unit_proof_runtime120.py',
        'proofPreflight': 'tools/compact-rust-backend/current_readable_sdk_runtime120_unit_proof_preflight.py',
        'proofBuildGate': 'tools/compact-rust-backend/current_readable_sdk_runtime120_unit_proof_gate.py',
        'proofAuditor': 'tools/compact-rust-backend/audit_unit_mutation_initializers_runtime120_proof.py',
        'claimPrimitives': 'tools/compact-rust-backend/current_readable_sdk_runtime120_execution_gate.py',
        'signatureVerifier': 'tools/compact-rust-backend/current_readable_raw_v3_selector.py',
        'goldenPolicyCode': 'tools/compact-rust-backend/current_readable_sdk_runtime120_policy.py',
        'rustBuild': 'tools/compact-rust-proof-smoke/build.rs',
        'rustSelection': 'tools/compact-rust-proof-smoke/src/current_extended.rs',
        'goldenSubject': policy.AUTHORITY,
        'goldenSignature': policy.SIGNATURE,
        'candidateManifest': candidate.MANIFEST,
        'source': 'examples/rust_backend/unit_mutation_initializers.compact',
        'proofProducer': 'tools/compact-rust-proof-smoke/src/unit_mutation_initializers.rs',
        'wrapperMaterial': 'tools/compact-rust-backend/wrapper_v3_proof.py',
        'lockfile': 'Cargo.lock',
    }
    return {name: candidate.physical._physical_file(path)[1]
            for name, path in paths.items()}


def _owner_pins():
    signed = policy.expected_goldens(OWNER, environment={})
    rows = [row for row in candidate.historical._readable_rows()['entries']
            if row['owner'] == OWNER]
    need(len(rows) == 1 and len(rows[0]['artifacts']) == 17
         and rows[0]['originalSource']['path'] == 'examples/rust_backend/unit_mutation_initializers.compact'
         and rows[0]['currentSource']['path'] == ('tools/compact-rust-backend/tests/strict-field-successors/'
                                                   'api-followup/examples/rust_backend/unit_mutation_initializers.compact'),
         'one complete original Unit proof owner required')
    row = rows[0]
    pins = [row['originalSource'], row['currentSource'],
            *(pair['readable'] for pair in row['artifacts'])]
    for pin in pins:
        candidate.physical._physical(pin)
    need(signed['status'] == 'SIGNED_ORIGINAL_GOLDEN_EXPECTATIONS'
         and signed['owner'] == OWNER
         and sorted((item['generatedPath'], item['sha256'], item['bytes'])
                    for item in signed['goldens']) ==
             sorted((path, digest, size) for name, path, digest, size
                    in candidate._golden_entries(candidate.historical._readable_rows())
                    if name == OWNER),
         'seventeen signed original Unit whole-file goldens required')
    return {'originalSource': row['originalSource'],
            'readableSource': row['currentSource'],
            'originalGoldens': [pair['readable'] for pair in row['artifacts']]}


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
        'COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH',
        'COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH',
        'COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH',
        'COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH',
        'COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH'))
         and not any(key.startswith(prefix) for key in env for prefix in
                     ('RUNTIME120_UNIT_PROOF_', 'RUNTIME120_TUPLE_PROOF_',
                      'RUNTIME120_FIELD_PROOF_', 'RUNTIME120_MAP_PROOF_',
                      'RUNTIME120_FIELD_PROOF_',
                      'RUNTIME120_DIRECT_FOLD_PROOF_',
                      'RUNTIME120_LITERAL_VECTOR_PROOF_',
                      'RUNTIME120_VALUED_VECTOR_PROOF_', 'RUNTIME120_LOCAL_',
                      'COMPACT_VECTOR_QUALIFICATION_')),
         'mixed proof selector or remote proof server refused')
    need(env.get('MIDNIGHT_PP') == str(parameter_dir),
         'MIDNIGHT_PP must equal the explicit verified parameter directory')
    output = sdk_preflight._absent_path(output, 'Unit proof output')
    cargo_target = sdk_preflight._absent_path(cargo_target, 'Unit proof Cargo target')
    sdk_preflight._separate_destinations(output, cargo_target)
    state = source_state()
    derived = derivation.inspect_unarmed(environment=env)
    expected = policy.expected_goldens(OWNER)
    need(derived['status'] == 'UNARMED_UNIT_PROOF_STATIC_DERIVATION_ONLY'
         and derived['runtimeInputPaths'] == 838
         and derived['originalGoldens'] == 108
         and derived['unitOriginalGoldens'] == 17
         and derived['unitSourceOrdinal'] == 69
         and derived['importRewrites'] == 3
         and derived['argparseChoiceRewrites'] == 1
         and derived['timeoutRewrites'] == 2
         and derived['changedIRTimeoutSeconds'] == 180
         and derived['changedProgramTimeoutSeconds'] == 180
         and expected['status'] == 'SIGNED_ORIGINAL_GOLDEN_EXPECTATIONS'
         and len(expected['goldens']) == 17,
         'signed original Unit proof source/goldens required')
    parameters = verified_k7(parameter_dir)
    tools = toolchain(compiler, recipe_path, zkir)
    need(source_state() == state, 'source changed during proof preflight')
    command = [tools['rust']['python']['path'], '-B',
               str(ROOT / derivation.DERIVED['path']), '--readable-sdk',
               '--readable-sdk-profile', PROFILE,
               '--compiler', tools['compiler']['path'],
               '--zkir', tools['zkir']['path'],
               '--target-dir', str(cargo_target), '--output', str(output)]
    audit_command = [tools['rust']['python']['path'], '-B', '-X',
                     'pycache_prefix=/dev/null',
                     str(ROOT / 'tools/compact-rust-backend/audit_unit_mutation_initializers_runtime120_proof.py'),
                     '--output', str(output), '--expected-head', state['head'],
                     '--parameter-cache', str(parameter_dir),
                     '--expected-target-dir', str(cargo_target)]
    return {'schema': SCHEMA, 'status': STATUS, 'case': CASE, 'owner': OWNER,
            'profile': PROFILE, 'proofEpoch': PROOF_EPOCH,
            'grantSchemaPlanned': AUTHORITY_SCHEMA,
            'goSchemaPlanned': GO_SCHEMA, 'grantPlanned': GRANT,
            'buildAdmissionCommandPlanned': BUILD_ADMISSION_COMMAND,
            'platform': platform.system() + '/' + platform.machine(),
            'source': state, 'bindings': _source_paths(),
            'unitOwnerPins': _owner_pins(),
            'sourceCounts': {'runtimeInputPaths': 838, 'runtimeSources': 120,
                             'originalGoldens': 108,
                             'runtimeInputAggregateSHA256': source_helper.sources.INPUT_AGGREGATE_SHA256,
                             'goldenAggregateSHA256': candidate.GOLDEN_AGGREGATE},
            'tools': tools, 'parameters': {'directory': str(parameter_dir),
                                           'k': 7, 'lockedK7': parameters},
            'plan': {'argv': command, 'auditArgv': audit_command, 'output': str(output),
                     'cargoTarget': str(cargo_target), 'maxSeconds': MAX_SECONDS,
                     'minimumFreeBytes': MIN_FREE_BYTES,
                     'environment': {'MIDNIGHT_PP': str(parameter_dir),
                                     'RUSTUP_TOOLCHAIN': '1.99.0',
                                     'COMPACTC_SCHEME': tools['scheme']['path'],
                                     'CARGO_TARGET_DIR': str(cargo_target),
                                     'MIDNIGHT_PROOF_SERVER': 'ABSENT',
                                     'LD_LIBRARY_PATH': 'ABSENT'},
                     'expectedCommands': 23, 'expectedCallProofs': 4,
                     'expectedKeygens': 2,
                     'expectedCalls': [
                         {'circuit': 'conditional', 'key': 5, 'before': 1, 'after': 1},
                         {'circuit': 'conditional', 'key': 6, 'before': 1, 'after': 2},
                         {'circuit': 'statement_field', 'key': 5, 'before': 1, 'after': 1},
                         {'circuit': 'statement_field', 'key': 6, 'before': 1, 'after': 2}],
                     'expectedGeometry': {
                         'allModels': {name: list(shape) for name, shape in
                                       GEOMETRY.items()}}},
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
    receipt = sdk_preflight._absent_path(args.receipt, 'Unit proof preflight receipt')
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
