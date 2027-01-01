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

"""Unarmed 69+120 RAW context projection from reviewed local Data.

The v1/v2 tables stay historical. This module supplies no epoch marker, RAW
selector, readable SDK expectation, Source430 issuance, or proof admission.
The Docker capture used a source-mount override, not an exact current Nix
package; its comparison hashes are provenance, not runtime-verifiable proof.
"""

import copy
import hashlib
import json

import current_readable_raw as previous
import current_readable_raw_runtime_data as data
import current_readable_raw_runtime_successor as source

MANIFEST = {
    'path': 'tools/compact-rust-backend/tests/current-readable-raw-v3/runtime-view.json',
    'bytes': 2667,
    'sha256': 'f867eccf1db577bd753670267a8f2586f0ccf8ef71d3bcfef014ac06ca4dcbfa',
    'mode': '100644',
}
PREDECESSOR = {
    'path': 'tools/compact-rust-backend/tests/current-readable-raw-v2/manifest.json',
    'bytes': previous.TABLE_BYTES, 'sha256': previous.TABLE_SHA256, 'mode': '100644',
}
DATA = {
    'path': data.DATA, 'bytes': data.DATA_BYTES,
    'sha256': data.DATA_SHA256, 'mode': '100644',
}
CANDIDATE = {
    'path': source.MANIFEST, 'bytes': source.MANIFEST_BYTES,
    'sha256': source.MANIFEST_SHA256, 'mode': '100644',
}
COUNTS = {'compilerSources': 69, 'runtimeSources': 120, 'contextSources': 189,
          'rawLibraries': 76, 'vectorIR': 56, 'vectorPrograms': 59}
EXCLUDED = [
    'RAW_SELECTOR', 'READABLE_SDK', 'VECTOR_PROOFS', 'SOURCE430',
    'SDK_PROOF_VERIFICATION', 'FUNDED_APPLICATION', 'PUBLIC_ENTRYPOINT',
    'TWO_CONTRACT_FINALIZATION', 'NATIVE_LINUX_INTEGRATION',
]
MAC_HEAD = '33b52483063838ef872ce051a8734c46ab2bc2e6'
DOCKER_HEAD = '89975ea34534e2c004c67c68c1edbce54bb489d3'
MAC_REVIEW_SHA256 = 'ce379dda87396051e3cc6c503a4a7a9c1437922af2ab2bdd17d526a5d258811a'
DOCKER_COMPARISON_SHA256 = 'e4d7d7b2c45e9caa6f70e0624fc8619c530f2c010a9de75bf142191d6ebec30f'
DOCKER_DIFFERENCES = {
    'compiler/contract-manifest.json': 76,
    'contract/Cargo.toml': 69,
    'contract/compact-rust-origins.raw.json': 7,
    'contract/index.js.map': 69,
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate runtime view JSON field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def checked(pin):
    raw = previous._physical(pin)
    need(type(raw) is bytes and len(raw) == pin['bytes']
         and sha(raw) == pin['sha256'], 'runtime view pin bytes differ')
    return raw


def load_manifest():
    return decode(checked(MANIFEST))


def validate(value):
    """Return a data view only; never call previous.selected/activate/emit_rust."""
    need(type(value) is dict and json.dumps(value, sort_keys=True, separators=(',', ':'))
         == json.dumps(load_manifest(), sort_keys=True, separators=(',', ':')),
         'exact pinned unarmed runtime view required')
    need(set(value) == {
        'schema', 'status', 'predecessor', 'runtimeData', 'sourceCandidate',
        'macCapture', 'dockerCapture', 'projectedCounts', 'notQualifiedFor',
        'rawSelectorArmed', 'source430Issued', 'proofExecuted', 'qualified',
    } and value['schema'] == 'compact-current-readable-raw-runtime-projected-view/v1'
         and value['status'] == 'UNARMED_DATA_REVIEWED'
         and value['predecessor'] == PREDECESSOR
         and value['runtimeData'] == DATA
         and value['sourceCandidate'] == CANDIDATE
         and value['projectedCounts'] == COUNTS
         and value['notQualifiedFor'] == EXCLUDED
         and all(value[key] is False for key in (
             'rawSelectorArmed', 'source430Issued', 'proofExecuted', 'qualified')),
         'runtime view predecessor, context, or unarmed scope differs')
    mac, docker = value['macCapture'], value['dockerCapture']
    need(type(mac) is dict and mac['head'] == MAC_HEAD
         and mac['reviewSHA256'] == MAC_REVIEW_SHA256
         and mac['positives'] == 76 and mac['originalRefusals'] == 2
         and mac['architecture'] == 'Darwin arm64' and mac['qualified'] is False,
         'exact unqualified Mac capture provenance required')
    need(type(docker) is dict and docker['head'] == DOCKER_HEAD
         and docker['comparisonSHA256'] == DOCKER_COMPARISON_SHA256
         and docker['positives'] == 76 and docker['originalRefusals'] == 2
         and docker['files'] == 1920 and docker['filesEqualMac'] == 1699
         and docker['differentPaths'] == DOCKER_DIFFERENCES
         and docker['architecture'] == 'Docker Linux ARM64 source mount'
         and docker['runtimeSourceMountOverride'] is True
         and all(docker[key] is False for key in (
             'exactCurrentNixPackageQualified', 'nativeX86Qualified', 'qualified')),
         'exact unqualified Docker capture provenance required')
    checked(PREDECESSOR)
    checked(DATA)
    checked(CANDIDATE)
    checked(data.METADATA['shared-source'])
    checked(data.METADATA['bundled-source'])
    verified = data.validate(data.load_data())
    need(verified['status'] == 'DATA_ONLY_UNQUALIFIED'
         and verified['compilerSource69'] == previous.CURRENT_SOURCE69
         and verified['runtimeSourceCount'] == 120
         and (verified['rawLibraryPins'], verified['vectorIRPins'],
              verified['vectorProgramPins']) == (76, 56, 59)
         and verified['qualified'] is False
         and verified['rawSelectorArmed'] is False
         and verified['source430Issued'] is False
         and verified['proofExecuted'] is False
         and verified['nativeLinuxQualified'] is False,
         'complete data-only predecessor required')
    old = previous._active_view()
    need(old['schema'] == 'current-readable-raw-byte-authority/v1'
         and old['sealState'] == 'ACCEPTED_ACTUAL_CAPTURE_DATA'
         and len(old['contextPins']) == 187,
         'fixed historical v2 view required')
    candidate = source.load_candidate()
    source_result = source.validate(candidate)
    need(source_result['status'] == 'SOURCE_ONLY_UNQUALIFIED'
         and source_result['sourceCommit'] == verified['checkedHead']
         and source_result['compilerSource69'] == previous.CURRENT_SOURCE69,
         'same live 69+120 source candidate required')
    old_runtime = {pin['path']: pin for pin in old['familySDK']['sharedMetadata']['runtimePins']}
    old_context = {pin['path']: pin for pin in old['contextPins']}
    compiler = [pin for name, pin in old_context.items() if name not in old_runtime]
    new_runtime = candidate['runtimePins']
    need(len(old_runtime) == 118 and len(old_context) == 187
         and len(compiler) == 69 and len(new_runtime) == 120
         and set(old_runtime) <= set(old_context)
         and [pin['path'] for pin in new_runtime] == sorted(pin['path'] for pin in new_runtime)
         and len({pin['path'] for pin in new_runtime}) == 120,
         'complete old and new compiler/runtime source roster required')
    compiler_rows = [{key: pin[key] for key in ('path', 'bytes', 'sha256')}
                     for pin in sorted(compiler, key=lambda row: row['path'])]
    need(sha(json.dumps(compiler_rows, sort_keys=True,
                        separators=(',', ':')).encode()) == previous.CURRENT_SOURCE69,
         'unchanged compiler69 identity required')
    projection = copy.deepcopy(old)
    projection['contextPins'] = sorted([*compiler, *new_runtime], key=lambda pin: pin['path'])
    metadata = projection['familySDK']['sharedMetadata']
    metadata['runtimePins'] = copy.deepcopy(new_runtime)
    metadata['current'] = copy.deepcopy(data.METADATA['shared-source'])
    bundled = checked(data.METADATA['bundled-source'])
    metadata['bundled'] = {'bytes': len(bundled), 'sha256': sha(bundled),
                           'utf8': bundled.decode('utf-8')}
    current = {pin['path']: pin for pin in projection['contextPins']}
    need(len(current) == 189 and len(projection['contextPins']) == 189
         and set(current) == set(old_context) | set(source.ADDED)
         and {name for name in old_context if current[name] != old_context[name]}
             == set(source.CHANGED)
         and all(current[pin['path']] == pin for pin in new_runtime)
         and len(metadata['runtimePins']) == 120
         and projection['sources'] == old['sources']
         and projection['owners'] == old['owners']
         and projection['familySDK']['entries'] == old['familySDK']['entries']
         and projection['familySDK']['cargoPatch'] == old['familySDK']['cargoPatch'],
         'only exact four runtime and metadata projection changes allowed')
    need(decode(checked(metadata['current']))['source_sha256']
         == {pin['path']: pin['sha256'] for pin in new_runtime}
         and decode(bundled)['source_sha256']
             == {pin['path']: pin['sha256'] for pin in new_runtime},
         'projected shared/bundled runtime metadata differs')
    return {'status': 'UNARMED_DATA_REVIEWED',
            'checkedHead': verified['checkedHead'],
            'captureHeads': [MAC_HEAD, DOCKER_HEAD],
            'counts': copy.deepcopy(COUNTS),
            'table': projection,
            'qualified': False, 'rawSelectorArmed': False,
            'source430Issued': False, 'proofExecuted': False,
            'nativeLinuxQualified': False}


if __name__ == '__main__':
    result = validate(load_manifest())
    print(json.dumps({key: value for key, value in result.items() if key != 'table'},
                     sort_keys=True))
