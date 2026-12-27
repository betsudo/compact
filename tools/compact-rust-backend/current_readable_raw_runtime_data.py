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

"""Checked v3 runtime metadata and old output pins; no selector or proof grant.

The Darwin capture is Data, not an accepted output authority. This module does
not select RAW, readable SDK, Vector, Source430, or any native proof lane.
"""

import hashlib
import json
from pathlib import Path
import stat

import current_readable_raw as previous
import current_readable_raw_runtime_successor as source

ROOT = Path(__file__).resolve().parents[2]
DATA = 'tools/compact-rust-backend/tests/current-readable-raw-v3/runtime-data.json'
DATA_BYTES = 2856
DATA_SHA256 = '3df02e1240cbab49998903d8097380622ade0009f060501e3e771ae9f11fb411'
VECTOR = {'path': 'tools/compact-rust-backend/tests/vector-family-current/sources.json',
          'bytes': 544468, 'sha256': '4ccb963a493e6761c6ec1d8dfe461f79d0ad746e0d148b4f88256f00aa7d17c3',
          'mode': '100644'}
METADATA = {
    'shared-source': {'path': 'tools/compact-rust-backend/tests/current-readable-raw-v3/rust-compatibility-shared-source.json',
                      'bytes': 17810, 'sha256': '991434ee82a90d258f0ebdc5d19f52368fbbaad8065205c462f566a97abf2a7c',
                      'mode': '100644'},
    'bundled-source': {'path': 'tools/compact-rust-backend/tests/current-readable-raw-v3/rust-compatibility-bundled-source.json',
                       'bytes': 17811, 'sha256': '597d7e1602005e638434e9db636b8b5177318a05860139a1a463aec95a5a30d9',
                       'mode': '100644'},
}
REVIEW = {
    'schema': 'local-raw76-full-readback/v1',
    'status': 'PASS_UNQUALIFIED_DARWIN_ARM64',
    'compilerRecipeSHA256': 'c52b865ec291e6a7990c46b2491275f06cc8c109ec00f352f3ddcbdcccb81f33',
    'originalSpecSHA256': '12ab7deaef93afb6e5a0db9db9a5ca969a6bc37186af79be28a941a7dbbee4b1',
    'originalCommandsSHA256': 'feb1c6fb4be977a83b9ed1da48dd0d40673bc8c2e1919bc1def37bb9f0243d24',
    'captureRunnerSHA256': 'c9286f230ef8ede4e1e84021ee6d9442d1faa9493d0a565a331261d377853546',
    'readbackSHA256': 'ce379dda87396051e3cc6c503a4a7a9c1437922af2ab2bdd17d526a5d258811a',
    'receiptSHA256': {
        'mac-raw76-0to9-33b-v1': 'be106a7d0518a721cd41c7571783fbdc041593ad4a2cf32ffaed7bc054bcd4e2',
        'mac-raw76-10to75-33b-v1': 'f9c1a075fd6568a4dc6a33a1949f72431f782a800f34a390468c99baf97d7d3c',
        'mac-raw76-refusals-33b-v1': '43c0c8b966cd3e5a6c8f3fa15822a119badf7d47248b8bdbdbf133d1931ecc66',
    },
    'counts': {'cases': 76, 'metadata120': 76, 'rawLibrariesEqual': 76,
               'vectorCases': 56, 'vectorIREqual': 56, 'vectorMembers': 565,
               'vectorMembersEqual': 404, 'vectorProgramsEqual': 59,
               'vectorRustGoldenEqual': 7},
    'changedVectorMembers': {'compiler/contract-info.json': 56,
                             'compiler/rust-compatibility.json': 56, 'contract/lib.rs': 49},
    'originalRefusalsExact': 2,
    'source430Issued': False, 'sdkQualified': False,
    'proofExecuted': False, 'nativeLinuxQualified': False,
}
CAPTURE_HEAD = '33b52483063838ef872ce051a8734c46ab2bc2e6'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate runtime Data JSON field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def pin_read(pin):
    return previous._physical(pin)


def load_data():
    pin = {'path': DATA, 'bytes': DATA_BYTES, 'sha256': DATA_SHA256, 'mode': '100644'}
    raw = pin_read(pin)
    need(type(raw) is bytes and len(raw) == DATA_BYTES and sha(raw) == DATA_SHA256,
         'runtime Data manifest bytes differ')
    return decode(raw)


def validate(value, *, read_pin=None, validate_source=None):
    """Authenticate finite Data against the immutable v2 and 120-source facts."""
    read_pin = read_pin or pin_read
    validate_source = validate_source or source.validate
    def checked(pin):
        raw = read_pin(pin)
        need(type(raw) is bytes and len(raw) == pin['bytes']
             and sha(raw) == pin['sha256'],
             'runtime Data pin bytes differ: ' + pin['path'])
        return raw
    need(type(value) is dict and set(value) == {
        'schema', 'status', 'sourceCommit', 'predecessor', 'runtimeSourceCandidate',
        'metadata', 'darwinArm64Review', 'qualified', 'rawSelectorArmed',
        'source430Issued', 'proofExecuted', 'nativeLinuxQualified'},
        'exact runtime Data shape required')
    old_pin = {'path': previous.TABLE.relative_to(ROOT).as_posix(),
               'bytes': previous.TABLE_BYTES, 'sha256': previous.TABLE_SHA256,
               'mode': '100644'}
    candidate_pin = {'path': source.MANIFEST, 'bytes': source.MANIFEST_BYTES,
                     'sha256': source.MANIFEST_SHA256, 'mode': '100644'}
    need(value['schema'] == 'compact-current-readable-raw-runtime-data/v1'
         and value['status'] == 'DATA_ONLY_UNQUALIFIED'
         and value['sourceCommit'] == CAPTURE_HEAD
         and value['predecessor'] == old_pin
         and value['runtimeSourceCandidate'] == candidate_pin
         and value['metadata'] == METADATA
         and value['darwinArm64Review'] == REVIEW
         and all(value[key] is False for key in (
             'qualified', 'rawSelectorArmed', 'source430Issued',
             'proofExecuted', 'nativeLinuxQualified')),
         'runtime Data identity or unqualified scope differs')
    checked(old_pin)
    candidate = decode(checked(candidate_pin))
    result = validate_source(candidate)
    need(result['status'] == 'SOURCE_ONLY_UNQUALIFIED'
         and result['compilerSource69'] == previous.CURRENT_SOURCE69
         and result['runtimeSourceCount'] == 120
         and result['contextSourceCount'] == 189
         and result['qualified'] is False and result['rawOutputsReused'] is False,
         'checked 69+120 source candidate required')
    historical = previous._active_view()  # v2 Data only; _table() would refuse live runtime.
    family = historical['familySDK']
    old_runtime = {p['path']: p['sha256'] for p in family['sharedMetadata']['runtimePins']}
    new_runtime = {p['path']: p['sha256'] for p in candidate['runtimePins']}
    need(len(old_runtime) == 118 and len(new_runtime) == 120
         and set(new_runtime) == set(old_runtime) | set(source.ADDED)
         and {name for name in old_runtime if old_runtime[name] != new_runtime[name]}
             == set(source.CHANGED),
         'exact 118-to-120 runtime source delta required')
    prior = decode(checked(family['sharedMetadata']['current']))
    need(prior['source_sha256'] == old_runtime
         and prior['distribution'] == 'shared-source'
         and prior['compiler']['compact'] == '0.31.227',
         'fixed v2 shared metadata required')
    for distribution, pin in METADATA.items():
        actual = decode(checked(pin))
        projected = dict(prior, distribution=distribution,
                         source_sha256=new_runtime)
        need(actual == projected,
             'only exact runtime source/distribution metadata delta allowed: ' + distribution)

    sources = {row['sourcePin']['path']: row for row in historical['sources']}
    entries = {row['current']['path']: row for row in family['entries']}
    need(len(sources) == 22 and len(entries) == 56
         and len(set(sources) | set(entries)) == 76
         and len(set(sources) & set(entries)) == 2,
         'complete 76 RAW source roles required')
    libraries = {}
    for name, row in sources.items():
        checked(row['sourcePin'])
        checked(row['currentRaw'])
        libraries[name] = row['currentRaw']['sha256']
    for name, row in entries.items():
        checked(row['current'])
        checked(row['currentRaw'])
        if name in libraries:
            need(libraries[name] == row['currentRaw']['sha256'],
                 'overlapping RAW library role differs')
        libraries[name] = row['currentRaw']['sha256']
    vector = decode(checked(VECTOR))
    groups = {(row['family'], row['name']): row for row in vector['goldens']}
    vector_sources = {(row['family'], row['name']): row.get('current', row.get('source'))
                      for row in [*vector['entries'], *vector['retained']]}
    need(len(vector['entries']) == 52 and len(vector['retained']) == 4
         and len(groups) == len(vector['goldens']) == len(vector_sources) == 56
         and set(groups) == set(vector_sources),
         'complete Vector source/golden identities required')
    programs = 0
    for row in entries.values():
        family_name, case_name = row['id'].split('/', 1)
        golden = groups[(family_name, case_name)]
        need(vector_sources[(family_name, case_name)] == row['current'],
             'RAW and Vector current source pins differ')
        checked(golden['currentIR'])
        directory = ROOT / golden['currentProgramDirectory']
        need(directory.is_relative_to(ROOT), 'confined Vector Program directory required')
        if golden['currentProgramDirectoryState'] == 'absent':
            need(not directory.exists(), 'absent Vector Program directory acquired entries')
        else:
            need(golden['currentProgramDirectoryState'] == 'present'
                 and stat.S_ISDIR(directory.lstat().st_mode)
                 and {p.name for p in directory.iterdir()}
                     == {Path(pin['path']).name for pin in golden['currentPrograms']},
                 'complete Vector Program directory membership required')
        for pin in golden['currentPrograms']:
            need((ROOT / pin['path']).parent == directory,
                 'Vector Program pin directory differs')
            checked(pin)
            programs += 1
    need(programs == 59, 'all 59 Vector Program pins required')
    return {'status': 'DATA_ONLY_UNQUALIFIED', 'sourceCommit': CAPTURE_HEAD,
            'checkedHead': result['sourceCommit'], 'compilerSource69': previous.CURRENT_SOURCE69,
            'runtimeSourceCount': 120, 'rawLibraryPins': len(libraries),
            'vectorIRPins': len(groups), 'vectorProgramPins': programs,
            'darwinArm64ReceiptCount': 3, 'qualified': False,
            'rawSelectorArmed': False, 'source430Issued': False,
            'proofExecuted': False, 'nativeLinuxQualified': False}


if __name__ == '__main__':
    print(json.dumps(validate(load_data()), sort_keys=True))
