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

"""Unsigned candidate for explicit, local Vector SDK output expectations.

This module is not imported by an owner or workflow. It composes the existing
signed 56-case stable-member authority with exact, root-dependent Cargo, map
and manifest projections. It never grants source/API owners, Source430, proof,
native Linux x86, application or public EntryPoint qualification. Its proposed
subject has no signature until separately reviewed and signed.
"""

import copy
import hashlib
import json
from pathlib import Path
import platform
import tomllib

import current_readable_raw as historical
import current_readable_raw_runtime_data as runtime_data
import current_readable_raw_runtime_view as runtime_view
import current_vector_family_sources as vector
import current_vector_output_authority as stable
import current_vector_output_data as comparison

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = 'tools/compact-rust-backend/tests/current-vector-sdk-successor/authority.json'
SIGNATURE = AUTHORITY + '.asc'
CODE = 'tools/compact-rust-backend/current_vector_sdk_successor.py'
STABLE_CODE = {'path': stable.CODE, 'bytes': 9820,
               'sha256': '783710a4575f10a48fc5efac701225ea38ca0f40d257a84e81344a7ac5cd0c66',
               'mode': '100644'}
STABLE_SUBJECT = {'path': stable.AUTHORITY, 'bytes': 4452,
                  'sha256': '4da75a37a901d4b77c60c70da267b8b7c4bb199952abe4716cee08448f746aed',
                  'mode': '100644'}
STABLE_SIGNATURE = {'path': stable.SIGNATURE, 'bytes': 870,
                    'sha256': 'fb837b2f0876ed645421ed7232108b1ba469f793c51fccbb6b500ae02da0b896',
                    'mode': '100644'}
EXCLUDED = [
    'SOURCE_API_OWNER', 'VECTOR_PROOFS', 'SOURCE430', 'SDK_PROOF_VERIFICATION',
    'FUNDED_APPLICATION', 'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
    'NATIVE_LINUX_INTEGRATION', 'LINUX_X86_64', 'CARGO_EXECUTION',
]
ROOT_BOUND = ('compiler/contract-manifest.json', 'contract/Cargo.toml',
              'contract/index.js.map')
MANIFEST_CHANGED_LEAVES = ('compiler/contract-info.json',
                           'compiler/rust-compatibility.json',
                           'contract/Cargo.toml', 'contract/index.js.map',
                           'contract/lib.rs')
MAC_VECTOR56_REVIEW_SHA256 = '12581220848899cf68353078ad1657006ca9801b3b09cf6bb08c466e0d10f02a'
DOCKER_MAC76_REVIEW_SHA256 = 'e4d7d7b2c45e9caa6f70e0624fc8619c530f2c010a9de75bf142191d6ebec30f'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate Vector SDK authority JSON field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def _pin(pin):
    return historical._physical(pin)


def _source_group(family, name):
    table = vector._rows()
    groups = [row for row in table['goldens']
              if (row['family'], row['name']) == (family, name)]
    sources = [row for row in (*table['entries'], *table['retained'])
               if (row['family'], row['name']) == (family, name)]
    need(len(groups) == len(sources) == 1,
         'one retained original Vector SDK case required')
    source = sources[0]
    original = source.get('original', source.get('source'))
    current = source.get('current', source.get('source'))
    _pin(original)
    _pin(current)
    return groups[0], original, current


def _subject():
    body, subject_pin = historical._physical_file(AUTHORITY)
    need(0 < len(body) <= 65536 and subject_pin['mode'] == '100644',
         'bounded ordinary Vector SDK subject required')
    subject = decode(body)
    need(type(subject) is dict and set(subject) == {
        'schema', 'repository', 'grant', 'platformScope', 'basisView',
        'vectorTable', 'compilerVersionSource', 'sharedMetadata',
        'stableCode', 'stableSubject', 'stableSignature', 'sdkCode',
        'key', 'keyring', 'gpgvBinaries', 'signer', 'cargoPatch',
        'rootBoundMembers', 'manifestChangedLeaves', 'selectedCases',
        'stableMembers', 'vectorIR', 'vectorPrograms', 'runtimeSources',
        'compilerSources', 'contextSources', 'macVector56ReviewSHA256',
        'dockerMac76ReviewSHA256', 'notQualifiedFor',
    }, 'exact Vector SDK successor subject fields required')
    code_pin = historical._physical_file(CODE)[1]
    need(historical._physical_file(STABLE_CODE['path'])[1] == STABLE_CODE,
         'exact signed stable-member implementation required')
    need(_pin(STABLE_SUBJECT) and _pin(STABLE_SIGNATURE),
         'exact signed stable-member predecessor required')
    stable_context = stable._signed_context()
    projection = runtime_view.validate(runtime_view.load_manifest())
    need(projection['status'] == 'UNARMED_DATA_REVIEWED'
         and projection['counts']['contextSources'] == 189
         and projection['counts']['runtimeSources'] == 120
         and projection['qualified'] is False,
         'exact unarmed 69+120 Vector source view required')
    table = vector._rows()
    need(len(table['goldens']) == 56
         and sum(len(row['currentSdkFiles']) for row in table['goldens']) == 565
         and sum(len(row['currentRootBoundFiles']) for row in table['goldens']) == 168,
         'complete 56-case Vector SDK template roster required')
    for row in table['goldens']:
        need({r['relative'] for r in row['currentRootBoundFiles']} == set(ROOT_BOUND),
             'exact three root-bound Vector SDK roles required')
        for member in row['currentRootBoundFiles']:
            _pin(member['pin'])
    cargo_patch = projection['table']['familySDK']['cargoPatch']
    need(subject['schema'] == 'compact-current-vector-sdk-successor-authority/v1'
         and subject['repository'] == 'betsudo/compact'
         and subject['grant'] == 'VECTOR_READABLE_SDK_EXPECTATIONS_ONLY'
         and subject['platformScope'] == ['Darwin/arm64', 'Linux/aarch64']
         and subject['basisView'] == runtime_view.MANIFEST
         and subject['vectorTable'] == runtime_data.VECTOR
         and subject['compilerVersionSource'] == vector._CURRENT_METADATA_SOURCE
         and subject['sharedMetadata'] == runtime_data.METADATA['shared-source']
         and subject['stableCode'] == STABLE_CODE
         and subject['stableSubject'] == STABLE_SUBJECT
         and subject['stableSignature'] == STABLE_SIGNATURE
         and subject['sdkCode'] == code_pin
         and subject['key'] == stable.verifier.KEY
         and subject['keyring'] == stable.verifier.KEYRING
         and subject['gpgvBinaries'] == stable.verifier.GPGV_BINARIES
         and subject['signer'] == stable.verifier.SIGNER
         and subject['cargoPatch'] == cargo_patch
         and subject['rootBoundMembers'] == list(ROOT_BOUND)
         and subject['manifestChangedLeaves'] == list(MANIFEST_CHANGED_LEAVES)
         and subject['selectedCases'] == 56
         and subject['stableMembers'] == 565
         and subject['vectorIR'] == 56
         and subject['vectorPrograms'] == 59
         and subject['runtimeSources'] == 120
         and subject['compilerSources'] == 69
         and subject['contextSources'] == 189
         and subject['macVector56ReviewSHA256'] == MAC_VECTOR56_REVIEW_SHA256
         and subject['dockerMac76ReviewSHA256'] == DOCKER_MAC76_REVIEW_SHA256
         and subject['notQualifiedFor'] == EXCLUDED,
         'exact finite Vector readable SDK subject required')
    _pin(runtime_data.VECTOR)
    _pin(vector._CURRENT_METADATA_SOURCE)
    _pin(runtime_data.METADATA['shared-source'])
    _pin(stable.verifier.KEY)
    _pin(stable.verifier.KEYRING)
    return body, subject_pin, stable_context, subject


def inspect_candidate():
    _, _, _, subject = _subject()
    return {'schema': subject['schema'], 'grant': subject['grant'],
            'status': 'UNSIGNED_UNARMED_SDK_CANDIDATE',
            'platformScope': subject['platformScope'],
            'selectedCases': 56, 'rootBoundMembers': 168,
            'qualified': False, 'sdkQualified': False,
            'source430Issued': False, 'proofExecuted': False,
            'nativeLinuxQualified': False}


def _signed_context():
    need(platform.system() + '/' + platform.machine() in ('Darwin/arm64', 'Linux/aarch64'),
         'Vector SDK successor platform outside signed scope')
    body, subject_pin, stable_context, _ = _subject()
    try:
        signature, signature_pin = historical._physical_file(SIGNATURE)
    except OSError as error:
        raise ValueError('signed Vector readable SDK successor required') from error
    need(0 < len(signature) <= 65536 and signature_pin['mode'] == '100644',
         'bounded ordinary Vector SDK signature required')
    stable.verifier._verify_signature(body, signature, _pin(stable.verifier.KEYRING))
    return subject_pin, signature_pin, stable_context


def _cargo(old_body, patch):
    old = tomllib.loads(old_body.decode())
    need(old['patch'] == patch['historical']
         and old['dependencies']['midnight-compact-runtime']['path']
             == '/scratch/source/runtime-rs',
         'retained Vector Cargo baseline differs')
    expected = old_body
    prior = b'/scratch/source/runtime-rs'
    need(expected.count(prior) == 1, 'one retained runtime-root Cargo path required')
    expected = expected.replace(prior, str(ROOT / 'runtime-rs').encode(), 1)
    revisions = {}
    for name, entry in patch['historical']['crates-io'].items():
        newer = patch['current']['crates-io'][name]['rev']
        previous = entry['rev']
        need(previous not in revisions or revisions[previous] == newer,
             'ambiguous current Cargo patch revision')
        revisions[previous] = newer
    for previous, newer in revisions.items():
        expected = expected.replace(previous.encode(), newer.encode())
    projected = tomllib.loads(expected.decode())
    expected_structure = copy.deepcopy(old)
    expected_structure['patch'] = patch['current']
    expected_structure['dependencies']['midnight-compact-runtime']['path'] = str(ROOT / 'runtime-rs')
    need(projected == expected_structure,
         'only exact current Cargo runtime path and patch projection allowed')
    return expected


def _map(old_body):
    old = decode(old_body)
    need(old.get('sourceRoot') == '/scratch/source/'
         and old_body.count(b'/scratch/source/') == 1,
         'one retained Vector source-map root required')
    expected = old_body.replace(b'/scratch/source/', (str(ROOT) + '/').encode(), 1)
    need(decode(expected) == dict(old, sourceRoot=str(ROOT) + '/'),
         'only exact Vector source-map root projection allowed')
    return expected


def _manifest(old_body, files):
    old = decode(old_body)
    required = {'compiler', 'contract', 'compiler-version',
                'language-version', 'manifest-version', 'runtime-version'}
    need(set(old) in (required, required | {'zkir'})
         and old.get('compiler-version') == '0.31.225',
         'retained Vector compiler manifest version differs')
    projected = copy.deepcopy(old)
    projected['compiler-version'] = '0.31.227'
    for relative in MANIFEST_CHANGED_LEAVES:
        node = projected
        for part in relative.split('/'):
            node = node[part]
        need(set(node) == {'hash', 'size', 'type'} and node['type'] == 'file',
             'one exact projected Vector manifest file role required')
        body = files[relative][0]
        node['hash'], node['size'] = sha(body), len(body)
    def listed(directory, prefix):
        result = {}
        for name, row in directory.items():
            if name == 'type':
                continue
            need(type(row) is dict and 'type' in row,
                 'ordinary nested Vector compiler manifest member required')
            path = prefix + name
            if row['type'] == 'directory':
                result.update(listed(row, path + '/'))
            else:
                need(set(row) == {'hash', 'size', 'type'} and row['type'] == 'file',
                     'ordinary manifest leaf required')
                result[path] = row
        return result
    leaves = {}
    for top in ('compiler', 'contract', *(['zkir'] if 'zkir' in projected else [])):
        need(projected[top].get('type') == 'directory',
             'complete top-level Vector manifest directory required')
        leaves.update(listed(projected[top], top + '/'))
    need(set(leaves) == set(files) - {'compiler/contract-manifest.json'},
         'complete Vector compiler manifest member namespace required')
    for relative, row in leaves.items():
        body = files[relative][0]
        need(row['hash'] == sha(body) and row['size'] == len(body),
             'Vector compiler manifest member digest differs: ' + relative)
    return json.dumps(projected, indent=2).encode()


def validate_signed(family, name, generated):
    """Explicit signed SDK byte expectations; original owner/proofs remain held."""
    initial = _signed_context()
    stable_report = stable.compare_signed(family, name, generated)
    need(stable_report['status'] == 'SIGNED_STABLE_MEMBERS_MATCH'
         and stable_report['qualified'] is False
         and stable_report['sdkQualified'] is False,
         'signed stable-member predecessor required')
    golden, original, current = _source_group(family, name)
    roots = {row['relative']: row['pin'] for row in golden['currentRootBoundFiles']}
    need(len(roots) == len(golden['currentRootBoundFiles']) == 3
         and set(roots) == set(ROOT_BOUND),
         'complete physical root-bound Vector members required')
    names = {row['relative'] for row in golden['currentSdkFiles']} | set(roots)
    generated, before = comparison._namespace(generated, names)
    files = before[0]
    projection = runtime_view.validate(runtime_view.load_manifest())['table']
    patch = projection['familySDK']['cargoPatch']
    expected_cargo = _cargo(_pin(roots['contract/Cargo.toml']), patch)
    expected_map = _map(_pin(roots['contract/index.js.map']))
    need(files['contract/Cargo.toml'][0] == expected_cargo,
         'exact current Vector Cargo root/patch bytes differ')
    need(files['contract/index.js.map'][0] == expected_map,
         'exact current Vector source-map root bytes differ')
    expected_manifest = _manifest(_pin(roots['compiler/contract-manifest.json']), files)
    need(files['compiler/contract-manifest.json'][0] == expected_manifest,
         'exact current Vector compiler manifest differs')
    _pin(original)
    _pin(current)
    _, after = comparison._namespace(generated, names)
    need(before == after, 'Vector SDK tree changed during successor validation')
    need(_signed_context() == initial,
         'signed Vector SDK authority changed during validation')
    return {'schema': 'compact-current-vector-sdk-successor-match/v1',
            'status': 'SIGNED_SDK_EXPECTATIONS_MATCH',
            'grant': 'VECTOR_READABLE_SDK_EXPECTATIONS_ONLY',
            'case': family + '/' + name, 'stableComparison': stable_report,
            'rootBoundSHA256': {relative: files[relative][2] for relative in ROOT_BOUND},
            'qualified': False, 'sdkQualified': False,
            'source430Issued': False, 'proofExecuted': False,
            'nativeLinuxQualified': False}
