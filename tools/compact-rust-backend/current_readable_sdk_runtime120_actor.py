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

"""Unarmed explicit preflight for the runtime120 readable16 owner route.

The six retained checkers accept only the historical PR831 profile. Their
current direct route refuses the changed runtime pins. This preflight records
seven fixed intended invocations without importing or executing a checker.
A separately signed SDK-execution grant and an explicit checker adapter are
required before any owner or generated output may be run or credited.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path

import current_extended_sources as historical
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_policy as policy

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = 'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/actor-manifest.json'
MANIFEST_BYTES = 4825
MANIFEST_SHA256 = 'd41707fbc1f2d62b78f74182b33a49e44cce51edccad09259185ad0111e004ed'
PROFILE = 'runtime120-readable16-unarmed-v1'
COUNTS = {'checkers': 6, 'invocations': 7, 'owners': 16,
          'originalGoldens': 108, 'compilerSources': 69, 'runtimeSources': 120}
EXCLUDED = ['SDK_EXECUTION', 'READABLE_SDK_SELECTION',
            'COMPLETE_SDK_OUTPUT_COMPARISON', 'VECTOR_PROOFS', 'SOURCE430',
            'SDK_PROOF_VERIFICATION', 'FUNDED_APPLICATION',
            'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
            'NATIVE_LINUX_INTEGRATION']
CHECKERS = {
    'constant-vector-projection': 'check_constant_vector_projection.py',
    'direct-fold': 'check_direct_fold.py',
    'field-return-wrappers': 'check_field_return_wrappers.py',
    'map-size-expression': 'check_map_size_expression.py',
    'tuple-return-wrappers': 'check_tuple_return_wrappers.py',
    'unit-mutation-initializers': 'check_unit_mutation_initializers.py',
}
IMPORTS = {
    ('source', 'extended_source'), ('inputs', 'extended_inputs'),
    ('goldens', 'extended_goldens'),
    ('current_environment', 'extended_environment'),
    ('readable_sdk_profile', 'extended_readable_profile'),
}
MIXED_PREFIXES = ('COMPACT_VECTOR_QUALIFICATION_',
                  'COMPACT_RUNTIME120_READABLE_SDK_')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load_manifest():
    pin = {'path': MANIFEST, 'bytes': MANIFEST_BYTES,
           'sha256': MANIFEST_SHA256, 'mode': '100644'}
    return candidate.decode(candidate.physical._physical(pin))


def _expected_invocations(table):
    rows = {row['owner']: row for row in table['entries']}
    fold = [owner for owner in historical.READABLE_OWNERS
            if owner.startswith('direct-fold-')]
    need(len(fold) == 10, 'ten original direct-fold sources required')
    specifications = [
        ('constant-vector-projection', 'constant-vector-projection',
         ['constant-vector-projection-source']),
        ('constant-valued-vector-indices', 'constant-vector-projection',
         ['constant-valued-vector-indices-source']),
        ('direct-fold', 'direct-fold', fold),
        ('field-return-wrappers', 'field-return-wrappers',
         ['field-return-wrappers-source']),
        ('map-size-expression', 'map-size-expression',
         ['map-size-expression-source']),
        ('tuple-return-wrappers', 'tuple-return-wrappers',
         ['tuple-return-wrappers-source']),
        ('unit-mutation-initializers', 'unit-mutation-initializers',
         ['unit-mutation-initializers-source']),
    ]
    need(set(rows) == set(historical.READABLE_OWNERS),
         'exact original readable16 owner roster required')
    result = []
    for case, checker, owners in specifications:
        need(all(owner in rows for owner in owners),
             'fixed runtime120 actor owner outside original cohort')
        result.append({'case': case, 'checker': checker, 'owners': owners,
                       'sourceArgument': rows[owners[0]]['originalSource']['path']
                       if case == 'constant-valued-vector-indices' else None})
    need(len(result) == 7
         and sorted(owner for row in result for owner in row['owners'])
             == sorted(historical.READABLE_OWNERS),
         'seven complete non-overlapping readable owner invocations required')
    return result


def _checker_shape(pin):
    need(type(pin) is dict and pin['mode'] == '100644'
         and 0 < pin['bytes'] < 1024 * 1024,
         'bounded ordinary retained checker code required')
    body = candidate.physical._physical(pin)
    tree = ast.parse(body, filename=pin['path'])
    imports = {(alias.name, alias.asname)
               for node in ast.walk(tree)
               if isinstance(node, ast.ImportFrom)
               and node.module == 'current_extended_sources'
               for alias in node.names}
    need(imports == IMPORTS, 'retained checker extended-source import shape differs')
    arguments = [node for node in ast.walk(tree)
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)
                 and node.func.attr == 'add_argument' and node.args
                 and isinstance(node.args[0], ast.Constant)
                 and node.args[0].value == '--readable-sdk-profile']
    need(len(arguments) == 1
         and any(keyword.arg == 'choices'
                 and ast.literal_eval(keyword.value) == ('pr831-cohort-v1',)
                 for keyword in arguments[0].keywords),
         'retained checker must still accept only historical PR831 profile')
    calls = {node.func.id for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    need({'extended_readable_profile', 'extended_environment',
          'extended_inputs', 'extended_goldens'} <= calls,
         'retained checker source/golden route shape differs')


def inspect_unarmed(profile, case, *, environment=None,
                    receipt_body=None, execution_grant=None):
    """Authenticate a source-only route; refuse any execution or receipt input."""
    need(profile == PROFILE, 'unknown explicit runtime120 readable actor profile')
    need(case in {
        'constant-vector-projection', 'constant-valued-vector-indices',
        'direct-fold', 'field-return-wrappers', 'map-size-expression',
        'tuple-return-wrappers', 'unit-mutation-initializers',
    }, 'case outside fixed runtime120 readable actor roster')
    need(receipt_body is None and execution_grant is None,
         'runtime120 actor has no signed SDK-execution grant or receipt admission')
    env = os.environ if environment is None else environment
    need(not any(key.startswith(prefix) for prefix in MIXED_PREFIXES for key in env),
         'mixed runtime120 readable actor environment refused')
    manifest = load_manifest()
    need(type(manifest) is dict and set(manifest) == {
        'schema', 'status', 'profile', 'signedPolicySubject',
        'signedPolicySignature', 'candidateManifest', 'checkers',
        'invocations', 'counts', 'notQualifiedFor', 'qualified',
        'sdkExecutionGranted', 'receiptAccepted', 'source430Issued',
        'proofExecuted',
    } and manifest['schema'] == 'compact-runtime120-readable16-unarmed-actor/v1'
         and manifest['status'] == 'UNARMED_SOURCE_PREFLIGHT_ONLY'
         and manifest['profile'] == PROFILE
         and manifest['candidateManifest']
             == candidate.physical._physical_file(candidate.MANIFEST)[1]
         and manifest['counts'] == COUNTS
         and manifest['notQualifiedFor'] == EXCLUDED
         and all(manifest[key] is False for key in (
             'qualified', 'sdkExecutionGranted', 'receiptAccepted',
             'source430Issued', 'proofExecuted')),
         'exact unarmed runtime120 readable actor manifest required')
    subject_pin, signature_pin, subject = policy._signed_context(env)
    need(manifest['signedPolicySubject'] == subject_pin
         and manifest['signedPolicySignature'] == signature_pin
         and subject['grant'] == policy.GRANT
         and subject['counts']['compilerSources'] == 69
         and subject['counts']['runtimeSources'] == 120
         and subject['counts']['originalGoldens'] == 108,
         'signed 69+120 readable golden-expectation policy differs')
    need(type(manifest['checkers']) is dict
         and set(manifest['checkers']) == set(CHECKERS),
         'six exact retained non-proof checkers required')
    for name, filename in CHECKERS.items():
        pin = manifest['checkers'][name]
        need(pin['path'] == 'tools/compact-rust-backend/' + filename,
             'retained non-proof checker path differs')
        _checker_shape(pin)
    table = historical._readable_rows()
    invocations = _expected_invocations(table)
    need(manifest['invocations'] == invocations,
         'seven exact original readable owner invocations required')
    selected = next((row for row in invocations if row['case'] == case), None)
    need(selected is not None, 'case outside fixed runtime120 readable actor roster')
    goldens = candidate._golden_entries(table)
    digest = hashlib.sha256(json.dumps(goldens, separators=(',', ':')).encode()).hexdigest()
    need(len(goldens) == 108
         and digest == subject['auditedGoldenAggregateSHA256'],
         'signed 108 whole golden expectations differ')
    selected_goldens = [row for row in goldens if row[0] in selected['owners']]
    need(selected_goldens, 'selected runtime120 invocation has no signed goldens')
    return {'status': 'UNARMED_SOURCE_PREFLIGHT_ONLY', 'profile': PROFILE,
            'case': case, 'checker': selected['checker'],
            'owners': selected['owners'], 'originalGoldens': len(selected_goldens),
            'readableOwners': 16, 'invocations': 7,
            'compilerSources': 69, 'runtimeSources': 120,
            'qualified': False, 'sdkExecutionGranted': False,
            'receiptAccepted': False, 'source430Issued': False,
            'proofExecuted': False}


def execute(*args, **kwargs):
    """No implicit path from source preflight to retained checker execution."""
    raise ValueError('separate signed runtime120 SDK-execution grant required')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True)
    parser.add_argument('--case', required=True)
    parser.add_argument('--receipt')
    parser.add_argument('--execution-grant')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    result = inspect_unarmed(args.profile, args.case,
                             receipt_body=args.receipt,
                             execution_grant=args.execution_grant)
    if args.execute:
        execute()
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
