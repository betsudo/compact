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

"""Unarmed readable16 SDK source candidate for the runtime120 cohort.

The hosted capture is reviewed evidence, not a selectable SDK profile. This
module checks that the captured 69+120 source and original golden inputs still
match the live tree. It never sets an epoch marker, supplies SDK inputs, or
admits a native owner, proof, Source430 result, or application transaction.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import current_extended_sources as historical
import current_readable_raw as physical
import current_readable_raw_runtime_view as view

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = 'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/manifest.json'
MANIFEST_BYTES = 2934
MANIFEST_SHA256 = '618644174a6a006eda1ff80e9875ed6d5e25610b6e9e669b013bcbc30665e0a3'
CAPTURE_COMMIT = '22030293fb7bddd004dd39d054857400e2f345ab'
CAPTURE_TREE = '59f9760e4b4d62769ee29a100b138c4e2a403335'
COUNTS = {'compilerSources': 69, 'runtimeSources': 120, 'contextSources': 189,
          'readableOwners': 16, 'originalGoldens': 108, 'generatedFiles': 286,
          'stdoutStderrLogs': 32}
EXCLUDED = ['READABLE_SDK_SELECTION', 'SDK_EXECUTION', 'VECTOR_PROOFS',
            'SOURCE430', 'SDK_PROOF_VERIFICATION', 'FUNDED_APPLICATION',
            'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
            'NATIVE_LINUX_INTEGRATION']
MIXED_MARKERS = ('COMPACT_CURRENT_READABLE_RAW_EPOCH',
                 'COMPACT_EXTENDED_API_SOURCE_EPOCH',
                 'COMPACT_EXTENDED_READABLE_SDK_EPOCH',
                 'COMPACT_EXTENDED_READABLE_SDK_PROFILE',
                 'COMPACT_VECTOR_FAMILY_SOURCE_EPOCH',
                 'COMPACT_VECTOR_QUALIFICATION_PROFILE')
GOLDEN_AGGREGATE = '1be6d0e850910a9e03e31f6de881c3e0273ca8fe7c551a4a05768717c9078d98'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate candidate JSON field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True).strip()


def load_manifest():
    pin = {'path': MANIFEST, 'bytes': MANIFEST_BYTES,
           'sha256': MANIFEST_SHA256, 'mode': '100644'}
    return decode(physical._physical(pin))


def _golden_entries(table):
    """Project the reviewed report's 108 whole-file identities from goldens."""
    result = []
    for row in table['entries']:
        for pair in row['artifacts']:
            pin = pair['readable']
            relative = Path(pin['path']).relative_to(row['root']).as_posix()
            generated = ('contract/lib.rs' if relative == 'lib.raw.rs' else
                         'contract/compact-rust-ir.json' if relative == 'source-ir.json'
                         else 'contract/' + relative)
            result.append([row['owner'], generated, pin['sha256'], pin['bytes']])
    result.sort()
    need(len(result) == 108 and len({(row[0], row[1]) for row in result}) == 108,
         'complete unique readable16 golden identities required')
    return result


def _retained_report(body, hosted, golden_entries, table):
    """Optionally recheck retained reviewed bytes; no external path is required."""
    need(type(body) is bytes and sha(body) == hosted['reportSHA256'],
         'retained hosted report bytes differ')
    report = decode(body)
    need(type(report) is dict and report.get('schema') == 'compact-runtime120-readable16-capture/v1'
         and report.get('status') == 'CAPTURE_ONLY_ALL_GOLDENS_EQUAL'
         and report.get('comparisonCount') == 108
         and report.get('compilerReceiptSHA256') == hosted['recipeSHA256']
         and all(report.get(key) is False for key in (
             'sdkQualified', 'proofExecuted', 'nativeLinuxQualified',
             'applicationQualified')),
         'retained capture status, receipt or exclusions differ')
    for name in ('before', 'after'):
        state = report.get(name)
        need(type(state) is dict and state.get('head') == CAPTURE_COMMIT
             and state.get('tree') == CAPTURE_TREE
             and state.get('compilerSHA256') == hosted['compilerSHA256']
             and state.get('schemeSHA256') == hosted['schemeSHA256']
             and state.get('successor', {}).get('runtimeSourceCount') == 120
             and state.get('successor', {}).get('contextSourceCount') == 189
             and state.get('successor', {}).get('qualified') is False,
             'retained capture source/compiler state differs')
    need(report['before'] == report['after'],
         'retained capture state changed during execution')
    rows = report.get('rows')
    source_rows = {row['owner']: row for row in table['entries']}
    need(type(rows) is list and len(rows) == 16
         and {row.get('owner') for row in rows} == set(source_rows),
         'retained capture owner roster differs')
    observed = []
    generated_count = 0
    for row in rows:
        need(row.get('source') == source_rows[row['owner']]['currentSource']
             and row.get('exit') == 0,
             'retained capture owner/source execution differs')
        files = row.get('outputFiles')
        comparisons = row.get('goldenComparisons')
        need(type(files) is dict and type(comparisons) is list
             and len(comparisons) == len(source_rows[row['owner']]['artifacts'])
             and len(files) > 0,
             'retained capture generated membership differs')
        generated_count += len(files)
        for comparison in comparisons:
            generated = comparison.get('generated')
            pin = files.get(generated) if type(generated) is str else None
            need(type(pin) is dict and comparison.get('wholeEqual') is True
                 and comparison.get('expectedSHA256') == comparison.get('actualSHA256')
                 == pin.get('sha256') and type(pin.get('bytes')) is int,
                 'retained whole golden comparison differs')
            observed.append([row['owner'], generated, pin['sha256'], pin['bytes']])
    observed.sort()
    need(generated_count == 286 and observed == golden_entries,
         'retained 108 golden or 286 generated identities differ')


def validate(value, *, environment=None, report_body=None):
    """Inspect source/capture bindings; never return a selected SDK or grant."""
    env = os.environ if environment is None else environment
    need(not any(key in env for key in MIXED_MARKERS),
         'mixed output/SDK selection markers refused')
    need(type(value) is dict and value == load_manifest(),
         'exact pinned runtime120 readable candidate required')
    need(set(value) == {'schema', 'status', 'repository', 'predecessorProfile',
                        'sourceView', 'readableTable', 'historicalHelper',
                        'captureTool', 'capturedSource', 'auditedHostedCapture',
                        'crossHostCapture', 'auditedGoldenAggregateSHA256',
                        'counts', 'notQualifiedFor',
                        'qualified', 'readableSdkSelected', 'proofExecuted',
                        'source430Issued'}
         and value['schema'] == 'compact-readable-sdk-runtime120-source-candidate/v1'
         and value['status'] == 'UNARMED_SOURCE_AND_CAPTURE_ONLY'
         and value['repository'] == 'betsudo/compact'
         and value['predecessorProfile'] == historical.PR831_PROFILE
         and value['sourceView'] == view.MANIFEST
         and value['auditedGoldenAggregateSHA256'] == GOLDEN_AGGREGATE
         and value['counts'] == COUNTS
         and value['notQualifiedFor'] == EXCLUDED
         and all(value[key] is False for key in (
             'qualified', 'readableSdkSelected', 'proofExecuted', 'source430Issued')),
         'candidate source, predecessor, counts or unarmed scope differs')
    capture = value['capturedSource']
    need(capture == {'commit': CAPTURE_COMMIT, 'tree': CAPTURE_TREE},
         'exact audited capture source required')
    hosted = value['auditedHostedCapture']
    need(type(hosted) is dict and set(hosted) == {
        'runId', 'runAttempt', 'jobId', 'artifactId', 'artifactBytes',
        'artifactSHA256', 'reviewIndexSHA256', 'reportSHA256',
        'recipeSHA256', 'compilerSHA256', 'schemeSHA256',
    } and hosted['runId'] == 52281653983
         and hosted['runAttempt'] == 1 and hosted['jobId'] == 161686239432
         and hosted['artifactId'] == 18043463632 and hosted['artifactBytes'] == 582655
         and hosted['artifactSHA256'] == '6448ccdb50a40846a7326cc14c056bbe695a165d99d1ddf75210bf313773f25a'
         and hosted['reviewIndexSHA256'] == '699f665947d535b658d272cfed50946b2046194732d6a4bdc5592ab3fe6da679'
         and hosted['reportSHA256'] == '07fe50bb108b1684fa0890a3a737f743d908b5ba0915bca3cf8011258afe208b'
         and hosted['recipeSHA256'] == 'd495661afe4d0a175e7252852c098e396d7e00f13aa9719aae3cd03f967757da'
         and hosted['compilerSHA256'] == '9c0aa550e661dd33b1f086c4252e52c0b78869d58f0a304ea683176fa49c2e49'
         and hosted['schemeSHA256'] == 'c1dc6d0d88434701917ac805de8ec8954cc501d41a8a4164f9531b982d8fed99',
         'audited native x86 capture identity differs')
    cross = value['crossHostCapture']
    need(cross == {'macReportSHA256': '432548dddfcffbd4ed97054de55b398b13718fca50b682d8ae102f3241f34cd9',
                   'emulatedLinuxReportSHA256': '47fef90fe768308673dc0f2d0b3397d9e86019074b85f48c79fe268aef2df7d9',
                   'byteEqualFiles': 238, 'rootBoundFiles': 48},
         'cross-host capture observation differs')
    need(Path(historical.__file__).resolve() == ROOT / value['historicalHelper']['path'],
         'historical readable helper module differs')
    for name in ('sourceView', 'readableTable', 'historicalHelper', 'captureTool'):
        pin = value[name]
        need(type(pin) is dict and set(pin) == {'path', 'bytes', 'sha256', 'mode'}
             and pin['mode'] == '100644' and type(pin['bytes']) is int
             and 0 < pin['bytes'] < 1024 * 1024
             and re.fullmatch('[0-9a-f]{64}', pin['sha256']) is not None,
             'ordinary bounded candidate input pin required: ' + name)
        physical._physical(pin)
    need(value['readableTable']['sha256'] == historical.READABLE_TABLE_SHA256
         and value['readableTable']['path'] == historical.READABLE_TABLE.relative_to(ROOT).as_posix()
         and value['captureTool']['sha256'] == '3af5fc8a05852b735f81ad36cf7a0042e4589d42ea6c839167436ae2e732bd75',
         'exact original readable cohort or capture tool required')

    projected = view.validate(view.load_manifest())
    need(projected['status'] == 'UNARMED_DATA_REVIEWED'
         and projected['counts']['compilerSources'] == 69
         and projected['counts']['runtimeSources'] == 120
         and projected['counts']['contextSources'] == 189
         and all(projected[key] is False for key in (
             'qualified', 'rawSelectorArmed', 'source430Issued', 'proofExecuted')),
         'exact unarmed current 69+120 source view required')
    table = historical._readable_rows()
    need(len(table['entries']) == 16 and len(historical.READABLE_OWNERS) == 16,
         'complete original readable16 table required')
    golden_count = 0
    captured_paths = {pin['path'] for pin in projected['table']['contextPins']}
    captured_paths.update(pin['path'] for pin in (
        value['sourceView'], value['readableTable'],
        value['historicalHelper'], value['captureTool']))
    for row in table['entries']:
        root, programs = historical._readable_goldens(ROOT / row['currentSource']['path'])
        need(root == ROOT / row['root'] and programs == root / 'checked-programs'
             and row['owner'] in historical.READABLE_OWNERS,
             'original readable owner/golden root differs')
        golden_count += len(row['artifacts'])
        captured_paths.add(row['currentSource']['path'])
        captured_paths.update(pair['readable']['path'] for pair in row['artifacts'])
    need(golden_count == COUNTS['originalGoldens'],
         'complete original readable golden count required')
    golden_entries = _golden_entries(table)
    need(sha(json.dumps(golden_entries, separators=(',', ':')).encode())
         == GOLDEN_AGGREGATE,
         'audited hosted golden identities differ from current original goldens')
    if report_body is not None:
        _retained_report(report_body, hosted, golden_entries, table)
    head = git('rev-parse', 'HEAD')
    need(git('rev-parse', CAPTURE_COMMIT + '^{tree}') == CAPTURE_TREE,
         'audited capture tree differs')
    ancestor = subprocess.run(['git', '-C', str(ROOT), 'merge-base', '--is-ancestor',
                               CAPTURE_COMMIT, head], check=False)
    need(ancestor.returncode == 0, 'audited capture must precede source candidate')
    unchanged = subprocess.run(['git', '-C', str(ROOT), 'diff', '--quiet',
                                CAPTURE_COMMIT, head, '--', *sorted(captured_paths)],
                               check=False)
    need(unchanged.returncode == 0,
         'captured compiler/runtime/readable source or golden inputs changed')
    try:
        historical.inputs(readable_sdk=True, readable_profile=historical.PR831_PROFILE)
    except ValueError as error:
        need(str(error) == 'physical current RAW pin identity differs',
             'historical PR831 readable refusal changed')
    else:
        raise ValueError('historical PR831 readable profile unexpectedly accepted live runtime120')
    return {'status': value['status'], 'sourceCommit': head,
            'capturedCommit': CAPTURE_COMMIT, 'capturedTree': CAPTURE_TREE,
            'compilerSources': 69, 'runtimeSources': 120,
            'readableOwners': 16, 'originalGoldens': golden_count,
            'generatedFilesObserved': 286, 'captureArtifactSHA256': hosted['artifactSHA256'],
            'retainedReportChecked': report_body is not None,
            'qualified': False, 'readableSdkSelected': False,
            'proofExecuted': False, 'source430Issued': False,
            'nativeLinuxQualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--retained-capture-report', type=Path,
                        help='optional reviewed hosted capture report to recheck')
    args = parser.parse_args()
    report_body = (args.retained_capture_report.read_bytes()
                   if args.retained_capture_report is not None else None)
    result = validate(load_manifest(), report_body=report_body)
    if args.report is not None:
        with args.report.open('x') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
