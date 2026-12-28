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

"""Unarmed 56-case native x86 capture and original-output expectation data.

The native ZIP was audited externally. Its exact hashes and finite capture
counts are pinned here; no artifact path or prior-run service state is trusted
at runtime. This module cannot select an SDK profile or execute a compiler.
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess

import current_readable_raw as physical
import current_readable_raw_runtime_data as runtime_data
import current_readable_raw_runtime_view as view
import current_vector_family_sources as vector
import current_vector_output_data as stable

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = {
    'repository': 'betsudo/compact',
    'head': 'e9406c31af6c8596f1a72c7dcdfd08f388b396f7',
    'tree': '4c724ad7e97e69917197da298c3e5e4d0fca60b1',
    'runId': 52292314981, 'runAttempt': 1, 'jobId': 161722778769,
    'artifactId': 18049451869, 'artifactBytes': 1930546,
    'artifactSHA256': 'ae12de3eb206c6d4f2689c2c54f7d8d21949f3cfabc2cd2d2f37b205220fff9a',
    'reportSHA256': '812c2908e500d7d30f3b2c10d4fca252e6c022ee5e53dd05bc0fd0ded687fb4c',
    'recipeSHA256': '0515cf55305fe8d4a3dda99b4c7538be496427e0f6e70d20a97cc8d85ab410bd',
    'auditResultSHA256': 'b9b1e19d86cb2844ef1a900469bf52108828cedf7e04566c9efae914801e25ac',
    'auditCodeSHA256': '59de7ff43b33c52acee2d14c4c33205dfac68435cf1cc779ec9ea82c6f27a0b1',
    'compilerSHA256': '9c0aa550e661dd33b1f086c4252e52c0b78869d58f0a304ea683176fa49c2e49',
    'schemeSHA256': 'c6c4f9216ba9781855c94bd95efddc884eb2f3bd61d66c6e2d2bd49230bf4239',
    'producerArtifactId': 18049123081,
    'producerServiceSHA256': '4960e56f229d1549d78129fd333f1a95c7e14a663f816bca0a385a9fd7edd8ec',
    'producerNARIndependentlyAudited': False,
}
COUNTS = {'compilerSources': 69, 'runtimeSources': 120, 'contextSources': 189,
          'cases': 56, 'stableMembers': 565, 'rootBoundMembers': 168,
          'outputFiles': 733}
STABLE_AGGREGATE = '1ef155395f607a29e547824f00cd9437fee26d958514ba575910d216bfa9e5b6'
ROOT_ROLE_AGGREGATE = 'c1d5ec484dbfa1d5d811dfcb06f68fbe4a4f39ffe3b7bc30654aa68c2edf67d4'
CAPTURED_ROOT_AGGREGATE = 'f470a574b36546bb305fe2c79af22eb362a2a7c98c99b286f03ffedc7f7cdeea'
CAPTURED_OUTPUT_AGGREGATE = 'e398e95c268be2ed97d88ba8462ae26b6edc3a2b1cfcd71aa116c74ebdc4297c'
ROOT_BOUND = ('compiler/contract-manifest.json', 'contract/Cargo.toml',
              'contract/index.js.map')
MIXED_MARKERS = (
    'COMPACT_CURRENT_READABLE_RAW_EPOCH',
    'COMPACT_VECTOR_FAMILY_SOURCE_EPOCH',
    'COMPACT_VECTOR_QUALIFICATION_PROFILE',
    'COMPACT_EXTENDED_API_SOURCE_EPOCH',
    'COMPACT_EXTENDED_READABLE_SDK_EPOCH',
    'COMPACT_EXTENDED_READABLE_SDK_PROFILE',
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate native Vector capture JSON field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def _captured_commit():
    """Bind the hosted source as an ancestor, without freezing later checkers."""
    def git(*args):
        return subprocess.check_output(['git', '-C', str(ROOT), *args])
    head = git('rev-parse', 'HEAD').decode().strip()
    ancestor = subprocess.run(
        ['git', '-C', str(ROOT), 'merge-base', '--is-ancestor',
         CAPTURE['head'], head], capture_output=True)
    need(ancestor.returncode == 0
         and git('rev-parse', CAPTURE['head'] + '^{tree}').decode().strip() == CAPTURE['tree'],
         'audited native Vector capture is not the exact ancestor/tree')
    table_path = vector.TABLE.relative_to(ROOT).as_posix()
    for path in (view.MANIFEST['path'], table_path,
                 'tools/compact-rust-backend/capture_vector56_runtime120.py'):
        _, pin = physical._physical_file(path)
        need(sha(git('show', CAPTURE['head'] + ':' + path)) == pin['sha256'],
             'audited native Vector source/blob differs: ' + path)
    return head


def _source_view(environment=None):
    env = os.environ if environment is None else environment
    need(not any(key in env for key in MIXED_MARKERS),
         'mixed native Vector output selector refused')
    need(ROOT == vector.ROOT == stable.ROOT,
         'native Vector source/comparator roots differ')
    _captured_commit()
    state = view.validate(view.load_manifest())
    need(state['status'] == 'UNARMED_DATA_REVIEWED'
         and state['counts']['contextSources'] == 189
         and state['counts']['runtimeSources'] == 120
         and all(state[key] is False for key in (
             'qualified', 'source430Issued', 'proofExecuted',
             'nativeLinuxQualified')),
         'exact unarmed 69+120 source view required')
    table = state['table']['familySDK']
    need(len(table['entries']) == 56
         and len(table['sharedMetadata']['runtimePins']) == 120,
         'complete current Vector source view required')
    return state, table


def _expected(environment=None):
    """Recompute original stable bytes and three root roles for every case."""
    _, source_view = _source_view(environment)
    table = vector._rows()
    source_rows = {row['family'] + '/' + row['name']: row
                   for row in [*table['entries'], *table['retained']]}
    goldens = {row['family'] + '/' + row['name']: row
               for row in table['goldens']}
    need(len(source_rows) == len(goldens) == 56
         and set(source_rows) == set(goldens),
         'exact 56 original Vector cases required')
    raw_rows = {row['id']: row for row in source_view['entries']}
    need(set(raw_rows) == set(source_rows),
         '56 source/Data view identity differs')
    stable_rows, root_roles, per_case = [], [], {}
    for case in sorted(source_rows):
        source = source_rows[case].get('current', source_rows[case].get('source'))
        need(source == raw_rows[case]['current'],
             'current Vector source pin differs: ' + case)
        original = source_rows[case].get('original', source_rows[case].get('source'))
        physical._physical(original)
        physical._physical(source)
        golden = goldens[case]
        old = {row['relative']: row['pin'] for row in golden['currentSdkFiles']}
        roots = {row['relative']: row['pin'] for row in golden['currentRootBoundFiles']}
        need(len(old) == len(golden['currentSdkFiles'])
             and set(roots) == set(ROOT_BOUND)
             and not set(old) & set(roots),
             'complete Vector stable/root domain required: ' + case)
        expected = {name: physical._physical(pin) for name, pin in old.items()}
        need(sha(expected['contract/lib.rs'])
             == golden['currentGeneratedRust']['sha256'],
             'retained Vector Rust golden differs: ' + case)
        expected['contract/lib.rs'] = physical._physical(raw_rows[case]['currentRaw'])
        info = expected['compiler/contract-info.json']
        need(info.count(stable._METADATA_VERSION_OLD) == 1,
             'single historical Vector metadata version required: ' + case)
        expected['compiler/contract-info.json'] = info.replace(
            stable._METADATA_VERSION_OLD, stable._METADATA_VERSION_NEW, 1)
        expected['compiler/rust-compatibility.json'] = physical._physical(
            runtime_data.METADATA['shared-source'])
        need(sha(expected['contract/compact-rust-ir.json'])
             == golden['currentIR']['sha256'],
             'retained Vector IR golden differs: ' + case)
        for pin in golden['currentPrograms']:
            name = 'contract/checked-programs/' + Path(pin['path']).name
            need(name in expected and sha(expected[name]) == pin['sha256'],
                 'retained Vector Program golden differs: ' + case)
        case_members = []
        for name, body in sorted(expected.items()):
            row = [case, name, len(body), sha(body)]
            stable_rows.append(row)
            case_members.append({'path': name, 'bytes': len(body), 'sha256': row[3]})
        for name in sorted(roots):
            physical._physical(roots[name])
            root_roles.append([case, name])
        per_case[case] = case_members
    need(len(stable_rows) == COUNTS['stableMembers']
         and len(root_roles) == COUNTS['rootBoundMembers']
         and sha(canonical(stable_rows)) == STABLE_AGGREGATE
         and sha(canonical(root_roles)) == ROOT_ROLE_AGGREGATE,
         'complete native Vector expected output census required')
    return stable_rows, root_roles, per_case


def inspect_unarmed(environment=None):
    stable_rows, root_roles, _ = _expected(environment)
    return {'status': 'UNARMED_NATIVE_X86_CAPTURE_EXPECTATION_DATA',
            'sourceView': view.MANIFEST, 'vectorTable': vector.TABLE.relative_to(ROOT).as_posix(),
            'capture': CAPTURE, 'counts': COUNTS,
            'stableAggregateSHA256': sha(canonical(stable_rows)),
            'rootRoleAggregateSHA256': sha(canonical(root_roles)),
            'qualified': False, 'sdkExecuted': False,
            'proofExecuted': False, 'source430Issued': False,
            'nativeLinuxQualified': False}


def inspect_retained_report(body, environment=None):
    """Optional external report audit. Report bytes are never selected inputs."""
    need(type(body) is bytes and sha(body) == CAPTURE['reportSHA256'],
         'exact audited native Vector report bytes required')
    report = decode(body)
    need(report['schema'] == 'compact-runtime120-vector56-capture/v1'
         and report['status'] == 'CAPTURE_ONLY_VECTOR56_EQUAL'
         and report['mode'] == 'full-56'
         and report['platform'] == 'Linux/x86_64'
         and report['compilerReceiptSHA256'] == CAPTURE['recipeSHA256']
         and report['stableMembersMatched'] == 565
         and report['rootBoundMembersMatched'] == 168
         and all(report[key] is False for key in (
             'sdkQualified', 'proofExecuted', 'nativeLinuxQualified',
             'applicationQualified')),
         'native Vector report scope or counts differ')
    before = report['before']
    need(before == report['after']
         and before['head'] == CAPTURE['head']
         and before['tree'] == CAPTURE['tree']
         and before['compilerSHA256'] == CAPTURE['compilerSHA256']
         and before['schemeSHA256'] == CAPTURE['schemeSHA256']
         and before['successor']['contextSourceCount'] == 189
         and before['successor']['runtimeSourceCount'] == 120,
         'native Vector before/after source or compiler differs')
    stable_rows, roles, _ = _expected(environment)
    observed, roots, output = [], [], []
    cases = set()
    for row in report['rows']:
        case = row['case']
        need(case not in cases and row['exit'] == 0,
             'duplicate or failed native Vector case')
        cases.add(case)
        files = row['outputFiles']
        stable_members = row['stableComparison']['members']
        root_members = row['rootProjection']
        need(set(files) == set(stable_members) | set(root_members)
             and len(root_members) == 3,
             'native Vector output namespace differs: ' + case)
        for name, item in stable_members.items():
            pin = files[name]
            need(item['wholeEqual'] is True
                 and item['actualSHA256'] == item['expectedSHA256'] == pin['sha256'],
                 'native Vector stable capture differs: ' + case + '/' + name)
            observed.append([case, name, pin['bytes'], pin['sha256']])
        for name, item in root_members.items():
            pin = files[name]
            need(item['wholeEqual'] is True
                 and item['actualSHA256'] == item['expectedSHA256'] == pin['sha256'],
                 'native Vector root capture differs: ' + case + '/' + name)
            roots.append([case, name, pin['bytes'], pin['sha256']])
        output.extend([case, name, pin['bytes'], pin['sha256']]
                      for name, pin in files.items())
    observed.sort()
    roots.sort()
    output.sort()
    need(len(cases) == 56 and observed == stable_rows
         and [row[:2] for row in roots] == roles
         and len(output) == COUNTS['outputFiles']
         and sha(canonical(roots)) == CAPTURED_ROOT_AGGREGATE
         and sha(canonical(output)) == CAPTURED_OUTPUT_AGGREGATE,
         'native Vector full original expectation aggregate differs')
    return {'status': 'AUDITED_CAPTURE_EXPECTATIONS_MATCH_UNARMED',
            'stableAggregateSHA256': sha(canonical(observed)),
            'capturedRootAggregateSHA256': sha(canonical(roots)),
            'capturedOutputAggregateSHA256': sha(canonical(output)),
            'counts': COUNTS, 'qualified': False, 'sdkExecuted': False,
            'proofExecuted': False, 'source430Issued': False,
            'nativeLinuxQualified': False}
