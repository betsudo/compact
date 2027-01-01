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

"""Independently recheck one unarmed local runtime120 toolchain receipt."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import subprocess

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
CASES = {
    'constant-vector-projection': {
        'schema': SCHEMA, 'owner': 'constant-vector-projection-source',
        'source': None, 'goldens': 7, 'derivation': derivation},
    'constant-valued-vector-indices': {
        'schema': 'compact-runtime120-valued-indices-local-toolchain-preflight/v1',
        'owner': 'constant-valued-vector-indices-source',
        'source': 'examples/rust_backend/constant_valued_vector_indices.compact',
        'goldens': 7, 'derivation': derivation},
    'map-size-expression': {
        'schema': 'compact-runtime120-map-size-local-toolchain-preflight/v1',
        'owner': 'map-size-expression-source',
        'source': None, 'goldens': 10, 'derivation': map_derivation},
    'field-return-wrappers': {
        'schema': 'compact-runtime120-field-return-local-toolchain-preflight/v1',
        'owner': 'field-return-wrappers-source',
        'source': None, 'goldens': 7, 'derivation': field_derivation},
    'tuple-return-wrappers': {
        'schema': 'compact-runtime120-tuple-return-local-toolchain-preflight/v1',
        'owner': 'tuple-return-wrappers-source',
        'source': None, 'goldens': 10, 'derivation': tuple_derivation},
    'unit-mutation-initializers': {
        'schema': 'compact-runtime120-unit-initializers-local-toolchain-preflight/v1',
        'owner': 'unit-mutation-initializers-source',
        'source': None, 'goldens': 17, 'derivation': unit_derivation},
    'direct-fold': {
        'schema': 'compact-runtime120-direct-fold-local-toolchain-preflight/v1',
        'owners': [owner for owner in candidate.historical.READABLE_OWNERS
                   if owner.startswith('direct-fold-')],
        'source': None, 'goldens': 50, 'derivation': fold_derivation},
}
BINDINGS = {
    'actor': 'tools/compact-rust-backend/current_readable_sdk_runtime120_actor.py',
    'inputHelper': 'tools/compact-rust-backend/current_extended_sources_runtime120.py',
    'candidateManifest': candidate.MANIFEST,
    'signedPolicySubject': policy.AUTHORITY,
    'signedPolicySignature': policy.SIGNATURE,
    'producer': 'tools/compact-rust-backend/current_readable_sdk_runtime120_toolchain_preflight.py',
}


def _binding_paths(case):
    need(case in CASES, 'one explicit readable SDK case required')
    selected = CASES[case]['derivation']
    paths = dict(BINDINGS)
    paths.update(derivedChecker=selected.DERIVED['path'],
                 derivationVerifier=('tools/compact-rust-backend/'
                                     + selected.__name__ + '.py'),
                 originalChecker=selected.ORIGINAL['path'])
    return paths


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_receipt(path):
    path = Path(path)
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and 0 < info.st_size < 1_000_000,
         'ordinary bounded preflight receipt required')
    def unique(pairs):
        value = {}
        for key, item in pairs:
            need(key not in value, 'duplicate preflight receipt field')
            value[key] = item
        return value
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def _source():
    def git(*arguments):
        return subprocess.check_output(['git', '-C', str(ROOT), *arguments],
                                       text=True).strip()
    need(not git('status', '--porcelain'),
         'clean committed preflight verification source required')
    return {'head': git('rev-parse', 'HEAD'),
            'tree': git('rev-parse', 'HEAD^{tree}'), 'root': str(ROOT)}


def _file(pin, name):
    need(type(pin) is dict and set(pin) == {'path', 'bytes', 'sha256'}
         and type(pin['path']) is str and type(pin['bytes']) is int
         and pin['bytes'] > 0,
         'complete ' + name + ' physical pin required')
    path = Path(pin['path'])
    need(path.is_absolute() and path.resolve(strict=True) == path,
         'absolute nonalias ' + name + ' required')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_size == pin['bytes']
         and sha(path) == pin['sha256'],
         'physical ' + name + ' identity differs')
    return path


def _command(*arguments, environment=None):
    result = subprocess.run(list(map(str, arguments)), cwd=ROOT,
                            env=environment, capture_output=True, text=True,
                            timeout=30, check=False)
    need(result.returncode == 0 and result.stdout.strip()
         and len(result.stdout) < 4096 and len(result.stderr) < 4096,
         'tool identity command failed')
    return result.stdout.strip()


def _new_destination(name):
    path = Path(name)
    need(path.is_absolute() and not path.exists() and not path.is_symlink()
         and path.resolve(strict=False) == path and path.parent.is_dir()
         and not path.is_relative_to(ROOT),
         'preflight planned destination must remain new outside checkout')
    return path


def _separate_destinations(*paths):
    need(all(not left.is_relative_to(right)
             for index, left in enumerate(paths)
             for other_index, right in enumerate(paths)
             if index != other_index),
         'preflight planned destinations overlap')


def verify(value):
    need(type(value) is dict and set(value) == {
        'schema', 'status', 'case', 'profile', 'executionProfilePlanned',
        'platform', 'source', 'compiler', 'runtime', 'tools', 'bindings',
        'sourceCounts', 'lockfile', 'plan', 'producerClosure',
        'qualified', 'sdkExecutionGranted', 'sdkExecuted', 'goIssued',
        'receiptAccepted', 'source430Issued', 'proofExecuted',
    } and value['case'] in CASES
         and value['schema'] == CASES[value['case']]['schema']
         and value['status'] == 'SOURCE_TOOLCHAIN_PREFLIGHT_ONLY'
         and value['profile'] == actor.PROFILE
         and value['executionProfilePlanned'] == 'runtime120-readable16-v1'
         and value['platform'] == platform.system() + '/' + platform.machine()
         and value['platform'] in ('Darwin/arm64', 'Linux/aarch64')
         and all(value[key] is False for key in (
             'qualified', 'sdkExecutionGranted', 'sdkExecuted', 'goIssued',
             'receiptAccepted', 'source430Issued', 'proofExecuted')),
         'one unarmed same-platform default projection preflight required')
    before = _source()
    need(value['source'] == before, 'preflight source head/tree/root differs')
    env = os.environ
    need(not any(key in env for key in (*inputs120.MIXED_MARKERS,
                                        'COMPACT_VECTOR_TS_REFERENCE',
                                        'COMPACT_VECTOR_NUMERIC_TS_REFERENCE'))
         and not any(key.startswith('COMPACT_VECTOR_QUALIFICATION_') for key in env)
         and 'LD_LIBRARY_PATH' not in env,
         'mixed inherited selector or library path refused')
    compiler = value['compiler']
    need(type(compiler) is dict and set(compiler) == {'binary', 'scheme', 'recipe'},
         'complete compiler toolchain receipt required')
    binary = _file(compiler['binary'], 'compiler')
    scheme = _file(compiler['scheme'], 'Scheme compiler')
    need(scheme == binary.with_name('compactc-scheme'),
         'Scheme compiler must be sibling of compactc')
    recipe = compiler['recipe']
    need(type(recipe) is dict and recipe == provenance.compiler_recipe_identity(
        Path(recipe['path']), before, binary, scheme),
        'exact-head offline compiler recipe differs')
    tools = value['tools']
    need(type(tools) is dict and set(tools) == {
        'rustup', 'cargo', 'rustc', 'cargoVersion', 'rustcVersion',
        'rustSysroot', 'node', 'nodeVersion', 'nix', 'sha256sum', 'python', 'pythonVersion',
    }, 'complete Rust/Node/Nix/Python toolchain required')
    for name in ('rustup', 'cargo', 'rustc', 'node', 'nix', 'sha256sum', 'python'):
        _file(tools[name], name)
    need(subprocess.check_output(
        [tools['sha256sum']['path'], '-b', '-z', '--', '/dev/null'], timeout=30)
         == b'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 */dev/null\x00',
         'sha256sum binary protocol differs')
    selected = dict(env, RUSTUP_TOOLCHAIN='1.99.0')
    need(_command(tools['rustup']['path'], 'which', 'cargo', environment=selected)
             == tools['cargo']['path']
         and _command(tools['rustup']['path'], 'which', 'rustc', environment=selected)
             == tools['rustc']['path']
         and _command(tools['cargo']['path'], '--version', environment=selected)
             == tools['cargoVersion']
         and _command(tools['rustc']['path'], '--version', environment=selected)
             == tools['rustcVersion']
         and _command(tools['rustc']['path'], '--print', 'sysroot', environment=selected)
             == tools['rustSysroot']
         and _command(tools['node']['path'], '--version', environment=selected)
             == tools['nodeVersion']
         and tools['cargoVersion'].startswith('cargo 1.99.0 ')
         and tools['rustcVersion'].startswith('rustc 1.99.0 ')
         and tools['nodeVersion'].startswith('v24.')
         and tools['pythonVersion'] == platform.python_version(),
         'actual Rust, Node or Python toolchain differs')
    runtime = value['runtime']
    need(type(runtime) is dict and set(runtime) == {'identity', 'recipe'},
         'complete TypeScript runtime receipt required')
    runtime_path = Path(runtime['identity']['path'])
    need(runtime_path.is_absolute()
         and provenance.runtime_identity(runtime_path) == runtime['identity']
         and json.loads((runtime_path / 'package.json').read_bytes())['version'] == '0.18.0'
         and provenance.runtime_recipe_identity(
             runtime_path, Path(tools['nix']['path'])) == runtime['recipe'],
         'exact-head Runtime 0.18 package or Nix recipe differs')
    need(value['bindings'] == {
        name: candidate.physical._physical_file(path)[1]
        for name, path in _binding_paths(value['case']).items()},
        'source actor, derived checker or signed policy pin differs')
    selected = CASES[value['case']]
    route = actor.inspect_unarmed(actor.PROFILE, value['case'],
                                  environment=env)
    derived = selected['derivation'].inspect_unarmed(environment=env)
    owners = selected['owners'] if 'owners' in selected else [selected['owner']]
    need(route['owners'] == owners
         and (value['case'] != 'direct-fold' or len(owners) == 10)
         and route['originalGoldens'] == selected['goldens']
         and derived['runtimeInputPaths'] == 838
         and derived['originalGoldens'] == 108
         and value['sourceCounts'] == {
             'runtimeInputPaths': 838, 'compilerSources': 69,
             'runtimeSources': 120, 'originalGoldens': 108,
             'runtimeInputAggregateSHA256': inputs120.INPUT_AGGREGATE_SHA256,
             'goldenAggregateSHA256': candidate.GOLDEN_AGGREGATE},
         'signed 838-input/108-golden default projection context differs')
    need(value['lockfile'] == candidate.physical._physical_file('Cargo.lock')[1],
         'repository Cargo lockfile differs')
    plan = value['plan']
    need(type(plan) is dict and set(plan) == {
        'argv', 'output', 'report', 'cargoTarget', 'environment'},
        'fixed one-case command plan required')
    output = _new_destination(plan['output'])
    report = _new_destination(plan['report'])
    target = _new_destination(plan['cargoTarget'])
    _separate_destinations(output, report, target)
    need(report == output.with_name(output.name + '.report.json')
         and target != output and not target.is_relative_to(output)
         and plan['environment'] == {
             'RUSTUP_TOOLCHAIN': '1.99.0',
             'COMPACTC_SCHEME': str(scheme),
             'CARGO_TARGET_DIR': str(target),
             'LD_LIBRARY_PATH': 'ABSENT'}
         and plan['argv'] == [
             tools['python']['path'], '-B',
             str(ROOT / selected['derivation'].DERIVED['path']),
             '--readable-sdk', '--readable-sdk-profile', 'runtime120-readable16-v1',
             '--compiler', str(binary), '--output', str(output),
             '--report', str(report), '--ts-runtime', str(runtime_path)]
             + (['--source', str(ROOT / selected['source'])]
                if selected['source'] is not None else []),
         'fixed default projection command or environment differs')
    need(value['producerClosure'] == {
        'status': 'LOCAL_NIX_RECIPE_ONLY',
        'hostedSameRunAuthenticated': False,
        'compilerRecipeSHA256': recipe['sha256']},
        'local preflight cannot claim a hosted producer closure')
    need(_source() == before, 'source changed during independent preflight review')
    return {'status': 'INDEPENDENT_UNARMED_PREFLIGHT_MATCH',
            'head': before['head'], 'case': value['case'],
            'sdkExecuted': False, 'goIssued': False, 'qualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    result = verify(load_receipt(args.receipt))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
