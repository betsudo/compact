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

"""Record one local source/toolchain candidate; never run the SDK checker.

The receipt describes a possible default projection invocation only. It is
neither a signed execution grant nor a proof or application qualification.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys

import check_upstream_ledger9_vector_casts as provenance
import current_extended_sources_runtime120 as inputs120
import current_readable_sdk_runtime120_actor as actor
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_policy as policy
import current_readable_sdk_runtime120_projection_derivation as derivation
import current_readable_sdk_runtime120_map_derivation as map_derivation
import current_readable_sdk_runtime120_field_derivation as field_derivation
import current_readable_sdk_runtime120_tuple_derivation as tuple_derivation
import current_readable_sdk_runtime120_unit_derivation as unit_derivation
import current_readable_sdk_runtime120_direct_fold_derivation as fold_derivation

ROOT = candidate.ROOT
SCHEMA = 'compact-runtime120-default-projection-local-toolchain-preflight/v2'
INDICES_SCHEMA = 'compact-runtime120-valued-indices-local-toolchain-preflight/v1'
MAP_SCHEMA = 'compact-runtime120-map-size-local-toolchain-preflight/v1'
FIELD_SCHEMA = 'compact-runtime120-field-return-local-toolchain-preflight/v1'
TUPLE_SCHEMA = 'compact-runtime120-tuple-return-local-toolchain-preflight/v1'
UNIT_SCHEMA = 'compact-runtime120-unit-initializers-local-toolchain-preflight/v1'
FOLD_SCHEMA = 'compact-runtime120-direct-fold-local-toolchain-preflight/v1'
STATUS = 'SOURCE_TOOLCHAIN_PREFLIGHT_ONLY'
CASE = 'constant-vector-projection'
INDICES_CASE = 'constant-valued-vector-indices'
MAP_CASE = 'map-size-expression'
FIELD_CASE = 'field-return-wrappers'
TUPLE_CASE = 'tuple-return-wrappers'
UNIT_CASE = 'unit-mutation-initializers'
FOLD_CASE = 'direct-fold'
FOLD_OWNERS = [owner for owner in candidate.historical.READABLE_OWNERS
               if owner.startswith('direct-fold-')]
CASES = {
    CASE: {'schema': SCHEMA, 'owner': 'constant-vector-projection-source',
           'source': None, 'goldens': 7, 'derivation': derivation},
    INDICES_CASE: {
        'schema': INDICES_SCHEMA,
        'owner': 'constant-valued-vector-indices-source',
        'source': 'examples/rust_backend/constant_valued_vector_indices.compact',
        'goldens': 7, 'derivation': derivation},
    MAP_CASE: {'schema': MAP_SCHEMA, 'owner': 'map-size-expression-source',
               'source': None, 'goldens': 10, 'derivation': map_derivation},
    FIELD_CASE: {'schema': FIELD_SCHEMA, 'owner': 'field-return-wrappers-source',
                 'source': None, 'goldens': 7, 'derivation': field_derivation},
    TUPLE_CASE: {'schema': TUPLE_SCHEMA, 'owner': 'tuple-return-wrappers-source',
                 'source': None, 'goldens': 10, 'derivation': tuple_derivation},
    UNIT_CASE: {'schema': UNIT_SCHEMA, 'owner': 'unit-mutation-initializers-source',
                'source': None, 'goldens': 17, 'derivation': unit_derivation},
    FOLD_CASE: {'schema': FOLD_SCHEMA, 'owners': FOLD_OWNERS,
                'source': None, 'goldens': 50, 'derivation': fold_derivation},
}
PROFILE = actor.PROFILE
EXECUTION_PROFILE = 'runtime120-readable16-v1'
PLATFORMS = ('Darwin/arm64', 'Linux/aarch64')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pin(path):
    physical = Path(path).resolve(strict=True)
    info = physical.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_size > 0,
         'regular physical tool required: ' + str(physical))
    return {'path': str(physical), 'bytes': info.st_size,
            'sha256': sha(physical)}


def source_state(*, clean):
    def git(*arguments):
        return subprocess.check_output(['git', '-C', str(ROOT), *arguments],
                                       text=True).strip()
    if clean:
        need(not git('status', '--porcelain'), 'clean committed preflight source required')
    return {'head': git('rev-parse', 'HEAD'),
            'tree': git('rev-parse', 'HEAD^{tree}'), 'root': str(ROOT)}


def _command(*arguments, environment=None):
    result = subprocess.run(list(map(str, arguments)), cwd=ROOT,
                            env=environment, capture_output=True, text=True,
                            timeout=30, check=False)
    need(result.returncode == 0 and result.stdout.strip()
         and len(result.stdout) < 4096 and len(result.stderr) < 4096,
         'tool identity command failed: ' + str(arguments[0]))
    return result.stdout.strip()


def toolchain_snapshot():
    """Inspect tools only; no Cargo fetch, Nix build, compiler, or SDK execution."""
    need(platform.system() + '/' + platform.machine() in PLATFORMS,
         'local runtime120 preflight platform differs')
    selected = dict(os.environ, RUSTUP_TOOLCHAIN='1.99.0')
    rustup_path = shutil.which('rustup')
    node_path = shutil.which('node')
    nix_path = shutil.which('nix')
    hash_path = shutil.which('sha256sum')
    need(all((rustup_path, node_path, nix_path, hash_path)),
         'rustup, Node, Nix and sha256sum required for local toolchain receipt')
    rustup = pin(rustup_path)
    cargo = pin(_command(rustup['path'], 'which', 'cargo', environment=selected))
    rustc = pin(_command(rustup['path'], 'which', 'rustc', environment=selected))
    node, nix, hash_tool = pin(node_path), pin(nix_path), pin(hash_path)
    need(subprocess.check_output(
        [hash_tool['path'], '-b', '-z', '--', '/dev/null'], timeout=30)
         == b'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 */dev/null\x00',
         'sha256sum binary protocol differs')
    python = pin(sys.executable)
    cargo_version = _command(cargo['path'], '--version', environment=selected)
    rustc_version = _command(rustc['path'], '--version', environment=selected)
    node_version = _command(node['path'], '--version', environment=selected)
    sysroot = _command(rustc['path'], '--print', 'sysroot', environment=selected)
    need(cargo_version.startswith('cargo 1.99.0 ')
         and rustc_version.startswith('rustc 1.99.0 ')
         and node_version.startswith('v24.')
         and Path(sysroot).resolve(strict=True).is_dir()
         and cargo['path'].startswith(sysroot + '/')
         and rustc['path'].startswith(sysroot + '/'),
         'Rust 1.99 or Node 24 physical toolchain differs')
    return {'rustup': rustup, 'cargo': cargo, 'rustc': rustc,
            'cargoVersion': cargo_version, 'rustcVersion': rustc_version,
            'rustSysroot': sysroot, 'node': node, 'nodeVersion': node_version,
            'nix': nix, 'sha256sum': hash_tool, 'python': python,
            'pythonVersion': platform.python_version()}


def _absent_path(path, role):
    path = Path(path)
    need(path.is_absolute() and not path.exists() and not path.is_symlink()
         and path.resolve(strict=False) == path and path.parent.is_dir()
         and not path.is_relative_to(ROOT),
         'new absolute outside-checkout ' + role + ' required')
    return path


def _separate_destinations(*paths):
    need(all(not left.is_relative_to(right)
             for index, left in enumerate(paths)
             for other_index, right in enumerate(paths)
             if index != other_index),
         'planned output, report, Cargo target and receipt must be separate')


def _binding_paths(case=CASE):
    need(case in CASES, 'one explicit readable SDK case required')
    selected_derivation = CASES[case]['derivation']
    paths = {
        'actor': 'tools/compact-rust-backend/current_readable_sdk_runtime120_actor.py',
        'inputHelper': 'tools/compact-rust-backend/current_extended_sources_runtime120.py',
        'derivedChecker': selected_derivation.DERIVED['path'],
        'derivationVerifier': ('tools/compact-rust-backend/'
                               + selected_derivation.__name__ + '.py'),
        'originalChecker': selected_derivation.ORIGINAL['path'],
        'candidateManifest': candidate.MANIFEST,
        'signedPolicySubject': policy.AUTHORITY,
        'signedPolicySignature': policy.SIGNATURE,
        'producer': 'tools/compact-rust-backend/current_readable_sdk_runtime120_toolchain_preflight.py',
    }
    return {name: candidate.physical._physical_file(path)[1]
            for name, path in paths.items()}


def _runtime_snapshot(runtime, nix):
    runtime = Path(runtime).resolve(strict=True)
    need((runtime / 'package.json').is_file()
         and json.loads((runtime / 'package.json').read_bytes())['version'] == '0.18.0',
         'Runtime 0.18 package required')
    return runtime, {'identity': provenance.runtime_identity(runtime),
                     'recipe': provenance.runtime_recipe_identity(runtime, nix)}


def snapshot(compiler, recipe_path, runtime, output, cargo_target, *, case=CASE):
    """Build a reviewable in-memory preflight candidate without running SDK."""
    need(case in CASES, 'one explicit readable SDK case required')
    selected = CASES[case]
    output = _absent_path(output, 'checker output')
    cargo_target = _absent_path(cargo_target, 'Cargo target')
    report = _absent_path(output.with_name(output.name + '.report.json'),
                          'checker report')
    _separate_destinations(output, report, cargo_target)
    env = os.environ
    need(not any(key in env for key in (*inputs120.MIXED_MARKERS,
                                        'COMPACT_VECTOR_TS_REFERENCE',
                                        'COMPACT_VECTOR_NUMERIC_TS_REFERENCE'))
         and not any(key.startswith('COMPACT_VECTOR_QUALIFICATION_') for key in env)
         and 'LD_LIBRARY_PATH' not in env,
         'mixed inherited selector or library path refused')
    source = source_state(clean=True)
    need(Path(compiler).is_absolute() and Path(recipe_path).is_absolute()
         and Path(runtime).is_absolute(),
         'absolute compiler, recipe and TS runtime required')
    compiler = Path(compiler).resolve(strict=True)
    scheme = compiler.with_name('compactc-scheme').resolve(strict=True)
    recipe = provenance.compiler_recipe_identity(
        Path(recipe_path), source, compiler, scheme)
    tools = toolchain_snapshot()
    runtime, runtime_snapshot = _runtime_snapshot(runtime, Path(tools['nix']['path']))
    route = actor.inspect_unarmed(PROFILE, case, environment=env)
    derived = selected['derivation'].inspect_unarmed(environment=env)
    owners = selected['owners'] if 'owners' in selected else [selected['owner']]
    need(route['status'] == 'UNARMED_SOURCE_PREFLIGHT_ONLY'
         and route['owners'] == owners
         and (case != FOLD_CASE or len(owners) == 10)
         and route['originalGoldens'] == selected['goldens']
         and derived['status'] == 'UNARMED_STATIC_CHECKER_DERIVATION_ONLY'
         and derived['runtimeInputPaths'] == 838
         and derived['originalGoldens'] == 108,
         'one unarmed readable SDK source route required')
    command = [tools['python']['path'], '-B',
               str(ROOT / selected['derivation'].DERIVED['path']),
               '--readable-sdk', '--readable-sdk-profile', EXECUTION_PROFILE,
               '--compiler', str(compiler), '--output', str(output),
               '--report', str(report), '--ts-runtime', str(runtime)]
    if selected['source'] is not None:
        command.extend(('--source', str(ROOT / selected['source'])))
    return {
        'schema': selected['schema'], 'status': STATUS, 'case': case,
        'profile': PROFILE, 'executionProfilePlanned': EXECUTION_PROFILE,
        'platform': platform.system() + '/' + platform.machine(),
        'source': source,
        'compiler': {'binary': pin(compiler), 'scheme': pin(scheme),
                     'recipe': recipe},
        'runtime': runtime_snapshot,
        'tools': tools,
        'bindings': _binding_paths(case),
        'sourceCounts': {'runtimeInputPaths': 838, 'compilerSources': 69,
                         'runtimeSources': 120, 'originalGoldens': 108,
                         'runtimeInputAggregateSHA256': inputs120.INPUT_AGGREGATE_SHA256,
                         'goldenAggregateSHA256': candidate.GOLDEN_AGGREGATE},
        'lockfile': candidate.physical._physical_file('Cargo.lock')[1],
        'plan': {'argv': command, 'output': str(output), 'report': str(report),
                 'cargoTarget': str(cargo_target),
                 'environment': {'RUSTUP_TOOLCHAIN': '1.99.0',
                                 'COMPACTC_SCHEME': str(scheme),
                                 'CARGO_TARGET_DIR': str(cargo_target),
                                 'LD_LIBRARY_PATH': 'ABSENT'}},
        'producerClosure': {'status': 'LOCAL_NIX_RECIPE_ONLY',
                            'hostedSameRunAuthenticated': False,
                            'compilerRecipeSHA256': recipe['sha256']},
        'qualified': False, 'sdkExecutionGranted': False, 'sdkExecuted': False,
        'goIssued': False, 'receiptAccepted': False,
        'source430Issued': False, 'proofExecuted': False,
    }


def record(compiler, recipe_path, runtime, output, cargo_target, receipt_path,
           *, case=CASE):
    receipt_path = _absent_path(receipt_path, 'preflight receipt')
    need(receipt_path.parent.is_dir() and receipt_path.parent != ROOT,
         'existing outside-checkout receipt parent required')
    value = snapshot(compiler, recipe_path, runtime, output, cargo_target,
                     case=case)
    plan = value['plan']
    _separate_destinations(receipt_path, *(Path(plan[key]) for key in
                                           ('output', 'report', 'cargoTarget')))
    need(source_state(clean=True) == value['source'],
         'source changed during toolchain preflight')
    with receipt_path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--compiler-recipe', type=Path, required=True)
    parser.add_argument('--ts-runtime', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cargo-target', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--case', choices=tuple(CASES), default=CASE)
    args = parser.parse_args()
    result = record(args.compiler, args.compiler_recipe, args.ts_runtime,
                    args.output, args.cargo_target, args.receipt, case=args.case)
    print(json.dumps({'status': result['status'],
                      'head': result['source']['head'],
                      'receipt': str(args.receipt)}, sort_keys=True))


if __name__ == '__main__':
    main()
