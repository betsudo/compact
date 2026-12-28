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

"""Unarmed inputs for a future native Vector 120-runtime successor.

This is a source descriptor, not an execution selector or Root delegation.
The historical PR831 native profile, workflow and signed policies remain the
only wired native path. A later policy must independently admit these bytes,
the native x86 SDK output, both owner executions and completed service pins.
"""

import hashlib
import json
import os
from pathlib import Path
import platform

import current_vector_sdk_successor as sdk

ROOT = Path(__file__).resolve().parents[2]
PROFILE = 'vector-runtime120-unarmed-v1'
SOURCE69 = '8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c'
MIXED_MARKERS = (
    'COMPACT_CURRENT_READABLE_RAW_EPOCH', 'COMPACT_VECTOR_FAMILY_SOURCE_EPOCH',
    'COMPACT_EXTENDED_API_SOURCE_EPOCH', 'COMPACT_EXTENDED_READABLE_SDK_EPOCH',
    'COMPACT_EXTENDED_READABLE_SDK_PROFILE',
)
OWNERS = {
    'product': {
        'name': 'stateful_product_vector_widening', 'sources': 25, 'cases': 32,
        'code': {'path': 'tools/compact-rust-backend/check_stateful_product_vector_widening_sdk_v3.py',
                 'bytes': 33572, 'sha256': 'ef2e174aa9bec57f97a6720064cddb150d93de0ab5f3bf20ef4b482c689359a3', 'mode': '100644'},
        'sourcesManifest': {'path': 'tools/compact-rust-backend/tests/stateful_product_vector_widening/sources.json',
                            'bytes': 4913, 'sha256': '3488880595ed93e2c7a53714bacdef786fa9df47626299573ed2883744bf496e', 'mode': '100644'},
        'casesManifest': {'path': 'tools/compact-rust-backend/tests/stateful_product_vector_widening/cases.json',
                          'bytes': 14324, 'sha256': 'c120f2a363d2d23caad427933579373e794e4f2f20ccd1140d20177feebf9532', 'mode': '100644'},
        'sourceAggregateSHA256': '997b83e47757f70b30e8771978f4c4a13d293e11d184cc24374c47d75a2793cc',
    },
    'literal': {
        'name': 'direct_stateful_vector_literal_returns', 'sources': 31, 'cases': 50,
        'code': {'path': 'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns_sdk_v3.py',
                 'bytes': 30313, 'sha256': 'ff73e985df4b81553e2069475a860a80cf19a47084c2ca71a2eef0b9e83bee23', 'mode': '100644'},
        'sourcesManifest': {'path': 'tools/compact-rust-backend/tests/direct_stateful_vector_literal_returns/sources.json',
                            'bytes': 5692, 'sha256': '49a12c0bf7f28690939f2cdf08daf7441e7416c7e6ebcbcbfcded10960a8edd6', 'mode': '100644'},
        'casesManifest': {'path': 'tools/compact-rust-backend/tests/direct_stateful_vector_literal_returns/cases.json',
                          'bytes': 14628, 'sha256': '8a2786af0ffb7bfbb26caec049b1a93c73dd5899c5cae27acdaa6c1cda77533b', 'mode': '100644'},
        'sourceAggregateSHA256': 'e9af4dae7a38555c3483594a86be8de454ecc8e2aa6fed48d65cd3104b5356d3',
    },
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def _owner(role, spec):
    """Bind the original roster and complete source bytes, without running it."""
    code = sdk.historical._physical(spec['code'])
    need(code.count(b'--current-vector-sdk-successor') == 1,
         'current owner must retain one explicit SDK successor opt-in: ' + role)
    sources = sdk.decode(sdk.historical._physical(spec['sourcesManifest']))
    cases = sdk.decode(sdk.historical._physical(spec['casesManifest']))
    need(type(sources) is list and len(sources) == spec['sources']
         and all(type(row) is dict and type(row.get('source')) is str for row in sources),
         'original owner source roster differs: ' + role)
    names = {row['source'] for row in sources}
    need(len(names) == spec['sources'] and all(name and '/' not in name and name not in ('.', '..') for name in names),
         'duplicate or invalid original owner source: ' + role)
    need(type(cases) is list and len(cases) == spec['cases']
         and all(type(row) is dict and row.get('source') in names for row in cases)
         and len({row.get('id') for row in cases}) == spec['cases'],
         'original owner consumer cases differ: ' + role)
    directory = ROOT / 'examples/rust_backend' / spec['name']
    need(directory.resolve(strict=True) == directory and directory.is_dir(),
         'physical original owner source directory required: ' + role)
    actual = {path.stem for path in directory.glob('*.compact')}
    need(actual == names, 'original owner source files differ from roster: ' + role)
    rows = []
    for name in sorted(names):
        path = (directory / (name + '.compact')).relative_to(ROOT).as_posix()
        body, pin = sdk.historical._physical_file(path)
        need(pin['mode'] == '100644', 'ordinary original owner source required: ' + path)
        rows.append({key: pin[key] for key in ('path', 'bytes', 'sha256')})
    aggregate = hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    need(aggregate == spec['sourceAggregateSHA256'], 'original owner source bytes differ: ' + role)
    return {'code': spec['code'], 'sourcesManifest': spec['sourcesManifest'],
            'casesManifest': spec['casesManifest'], 'sourceAggregateSHA256': aggregate,
            'sources': len(sources), 'cases': len(cases)}


def _compiler_epoch():
    """Derive compiler69 from the same validated current runtime view."""
    projection = sdk.runtime_view.validate(sdk.runtime_view.load_manifest())
    table = projection['table']
    runtime = {pin['path'] for pin in table['familySDK']['sharedMetadata']['runtimePins']}
    contexts = table['contextPins']
    need(len(runtime) == 120 and len(contexts) == 189
         and len({pin['path'] for pin in contexts}) == 189,
         'complete current runtime/context source domains required')
    rows = sorted(({key: pin[key] for key in ('path', 'bytes', 'sha256')}
                   for pin in contexts if pin['path'] not in runtime),
                  key=lambda row: row['path'])
    need(len(rows) == 69, 'whole current compiler69 source domain required')
    epoch = hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    need(epoch == SOURCE69, 'current compiler69 epoch differs from native descriptor')
    return epoch


def inspect_unarmed(environment=None):
    """Return exact source inputs only; never claim native or proof admission."""
    env = os.environ if environment is None else environment
    need(not any(key in env for key in MIXED_MARKERS)
         and not any(key.startswith('COMPACT_VECTOR_QUALIFICATION_') for key in env),
         'mixed native Vector 120 profile environment refused')
    need(ROOT == sdk.ROOT, 'SDK and native Vector 120 roots differ')
    need(platform.system() + '/' + platform.machine() in ('Darwin/arm64', 'Linux/aarch64'),
         'native Vector 120 descriptor platform outside signed SDK scope')
    subject_pin, signature_pin, _ = sdk._signed_context()
    body, physical_pin = sdk.historical._physical_file(sdk.AUTHORITY)
    need(physical_pin == subject_pin, 'signed SDK subject changed after verification')
    subject = sdk.decode(body)
    need(subject['runtimeSources'] == 120 and subject['compilerSources'] == 69
         and subject['selectedCases'] == 56
         and subject['grant'] == 'VECTOR_READABLE_SDK_EXPECTATIONS_ONLY'
         and 'NATIVE_LINUX_INTEGRATION' in subject['notQualifiedFor']
         and 'LINUX_X86_64' in subject['notQualifiedFor'],
         'signed SDK scope cannot admit native Vector 120')
    epoch = _compiler_epoch()
    owners = {role: _owner(role, spec) for role, spec in OWNERS.items()}
    return {'profile': PROFILE, 'state': 'UNARMED_SOURCE_DESCRIPTOR',
            'source69SHA256': epoch, 'runtimeSources': 120,
            'sdkSubject': subject_pin, 'sdkSignature': signature_pin,
            'owners': owners, 'qualified': False, 'nativeLinuxQualified': False,
            'proofExecuted': False, 'source430Issued': False}
