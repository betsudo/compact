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

"""Run one original Vector case for signed stable-member Data only.

This separate CLI does not import a Vector proof owner, select a RAW/SDK epoch,
or prepare proof material. It retains the original no-proof compiler command
and exact-head existing Nix recipe, then invokes the signed stable-member
comparator on fresh generated output. Root-bound files remain observations.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat

import check_current_raw_v3_outputs as runner
import current_readable_raw as historical
import current_vector_family_sources as vector
import current_vector_output_authority as authority

ROOT = Path(__file__).resolve().parents[2]
SCOPE = 'VECTOR_STABLE_MEMBER_EXPECTATIONS_DATA_ONLY'
CASES = frozenset({
    ('direct_stateful_vector_literal_returns', 'empty'),
    ('stateful_product_vector_widening', 'read_only'),
})
OPTIONS = ('--target', 'rust', '--target', 'ts', '--skip-zk',
           '--feature-zkir-v3', '--rust-runtime-root', str(ROOT),
           '--rust-functional-ledger9', '--rust-require-recording')
FORBIDDEN_PARENT = frozenset({
    'COMPACT_CURRENT_READABLE_RAW_EPOCH',
    'COMPACT_VECTOR_FAMILY_SOURCE_EPOCH',
    'COMPACT_VECTOR_QUALIFICATION_PROFILE',
    'COMPACT_EXTENDED_READABLE_SDK_EPOCH',
})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def original_case(family, name):
    require((family, name) in CASES, 'case outside bounded original Vector Data roster')
    table = vector._rows()
    sources = [row for row in [*table['entries'], *table['retained']]
               if (row['family'], row['name']) == (family, name)]
    require(len(sources) == 1, 'one exact original Vector source required')
    row = sources[0]
    current = row.get('current', row.get('source'))
    original = row.get('original', current)
    require(current is not None and original is not None,
            'pinned current and original Vector sources required')
    historical._physical(original)
    historical._physical(current)
    return original, current


def command(compiler, current, generated):
    source = ROOT / current['path']
    require(source.is_file() and not source.is_symlink()
            and source.resolve(strict=True) == source,
            'canonical original Vector compiler source required')
    return [str(compiler), *OPTIONS, current['path'], str(generated)]


def inventory(generated):
    """Record bounded complete output bytes without following aliases."""
    runner._output_budget(generated)
    result = {}
    for path in sorted(generated.rglob('*')):
        mode = path.lstat().st_mode
        require(stat.S_ISDIR(mode) or stat.S_ISREG(mode),
                'special generated Vector member refused')
        if stat.S_ISREG(mode):
            body = path.read_bytes()
            require(len(body) == path.lstat().st_size,
                    'generated Vector member changed during inventory')
            result[path.relative_to(generated).as_posix()] = {
                'bytes': len(body), 'sha256': sha(body)}
    return result


def run(family, name, compiler_receipt, output):
    require(not (FORBIDDEN_PARENT & set(os.environ)),
            'inherited Compact selector/profile is forbidden')
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink()
            and output.parent.resolve(strict=True) == output.parent
            and not output.is_relative_to(ROOT),
            'fresh external Vector Data output directory required')
    head, tree = runner.source_identity()
    compiler, recipe = runner.bound_compiler(compiler_receipt, head, tree)
    original, current = original_case(family, name)
    signed_before = authority._signed_context()  # No compiler launch under missing/wrong signature.
    require(shutil.disk_usage(ROOT).free >= runner.MIN_FREE,
            'Data free space fell below Vector observation floor')
    generated = output / 'generated'
    argv = command(compiler, current, generated)
    child_env = {key: value for key, value in os.environ.items()
                 if not key.startswith('COMPACT_')}
    try:
        output.mkdir(mode=0o700)
        require(runner.invoke_compiler(argv, child_env, output) == 0,
                'original Vector no-proof compiler command failed')
        require(not (generated / 'keys').exists(),
                'no-proof Vector command produced keys')
        before = inventory(generated)
        compared = authority.compare_signed(family, name, generated)
        require(authority._signed_context() == signed_before,
                'signed Vector authority changed during compiler execution')
        require(inventory(generated) == before,
                'generated Vector output changed after signed comparison')
        historical._physical(original)
        historical._physical(current)
        require(runner.source_identity() == (head, tree),
                'Vector source changed during output generation')
        signed = {
            authority.AUTHORITY: signed_before[0],
            authority.SIGNATURE: signed_before[1],
        }
        for path in (authority.verifier.KEY['path'],
                     authority.verifier.KEYRING['path'], authority.CODE):
            signed[path] = historical._physical_file(path)[1]
        require(authority._signed_context() == signed_before,
                'signed Vector authority changed during receipt binding')
        logs = {name: {'bytes': (output / name).stat().st_size,
                       'sha256': sha((output / name).read_bytes())}
                for name in ('compiler.stdout', 'compiler.stderr')}
        report = {
            'schema': 'compact-vector-stable-member-data-run/v1',
            'status': 'PASS_STABLE_MEMBERS_DATA_ONLY', 'scope': SCOPE,
            'case': family + '/' + name, 'head': head, 'tree': tree,
            'originalSource': original, 'currentSource': current,
            'compilerRecipe': recipe, 'command': argv,
            'signedAuthorityPins': signed, 'compilerLogs': logs,
            'generatedInventory': before, 'comparison': compared,
            'qualified': False, 'sdkQualified': False,
            'source430Issued': False, 'proofExecuted': False,
            'nativeLinuxQualified': False,
        }
        (output / 'receipt.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
        return report
    except BaseException as error:
        if output.is_dir():
            (output / 'refusal.json').write_text(json.dumps({
                'schema': 'compact-vector-stable-member-data-refusal/v1',
                'status': 'REFUSED_STABLE_MEMBERS_DATA_ONLY',
                'case': family + '/' + name,
                'errorType': type(error).__name__, 'error': str(error),
                'qualified': False,
            }, indent=2, sort_keys=True) + '\n')
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--family', required=True)
    parser.add_argument('--case', required=True)
    parser.add_argument('--compiler-receipt', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    report = run(args.family, args.case, args.compiler_receipt, args.output)
    print(json.dumps({'status': report['status'], 'case': report['case'],
                      'receipt': str(args.output / 'receipt.json')}, sort_keys=True))


if __name__ == '__main__':
    main()
