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

"""Unarmed byte comparison for one retained Vector-family compiler output.

The historical Vector owner, Source430 and the signed v3 RAW-only selector do
not import this module. Its result is Data, never an SDK/proof qualification or
an output authority. Root-dependent members have presence and namespace checks
only; their observed digests cannot be substituted for accepted goldens.
"""

import hashlib
import os
from pathlib import Path
import stat

import current_readable_raw as historical
import current_readable_raw_runtime_data as runtime_data
import current_readable_raw_runtime_view as runtime_view
import current_vector_family_sources as vector

ROOT = Path(__file__).resolve().parents[2]
MAX_MEMBER_BYTES = 16 * 1024 * 1024
MAX_TREE_BYTES = 128 * 1024 * 1024
_METADATA_VERSION_OLD = b'"compiler-version": "0.31.225"'
_METADATA_VERSION_NEW = b'"compiler-version": "0.31.227"'


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _sha(body):
    return hashlib.sha256(body).hexdigest()


def _pin(pin):
    """Use the historical physical, mode and digest verifier without arming it."""
    return historical._physical(pin)


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _generated_file(path):
    before = path.lstat()
    _need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
          and before.st_size <= MAX_MEMBER_BYTES,
          'single-link physical bounded generated member required: ' + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        _need(_stamp(opened) == _stamp(before), 'generated member rebound')
        body = b''
        while chunk := os.read(fd, 1024 * 1024):
            body += chunk
            _need(len(body) <= MAX_MEMBER_BYTES, 'oversized generated member')
        _need(_stamp(os.fstat(fd)) == _stamp(before)
              and _stamp(path.lstat()) == _stamp(before),
              'generated member changed during read')
    finally:
        os.close(fd)
    return body, _stamp(before)


def _namespace(generated, expected):
    generated = Path(generated).absolute()
    _need(generated.resolve(strict=True) == generated
          and stat.S_ISDIR(generated.lstat().st_mode),
          'canonical physical generated output root required')
    members, directories, total = {}, {}, 0
    for parent, dirs, files in os.walk(generated, followlinks=False):
        directory = Path(parent)
        directory_state = directory.lstat()
        _need(stat.S_ISDIR(directory_state.st_mode), 'physical output directory required')
        directories[directory.relative_to(generated).as_posix()] = _stamp(directory_state)
        for name in dirs:
            child = directory / name
            _need(stat.S_ISDIR(child.lstat().st_mode), 'aliased output directory refused')
        for name in files:
            child = directory / name
            body, stamp = _generated_file(child)
            total += len(body)
            _need(total <= MAX_TREE_BYTES, 'oversized generated output tree')
            members[child.relative_to(generated).as_posix()] = (body, stamp, _sha(body))
    required_directories = {str(parent) for relative in expected
                            for parent in list(Path(relative).parents)[:-1]}
    _need(set(members) == set(expected)
          and set(directories) == required_directories | {'.'},
          'complete generated Vector member namespace differs')
    return generated, (members, directories)


def compare(family, name, generated):
    """Compare one original Vector case without selecting any SDK/proof epoch."""
    _need(type(family) is str and type(name) is str and family and name,
          'one named original Vector case required')
    projection = runtime_view.validate(runtime_view.load_manifest())
    _need(projection['status'] == 'UNARMED_DATA_REVIEWED'
          and projection['qualified'] is False
          and projection['source430Issued'] is False
          and projection['proofExecuted'] is False,
          'unarmed reviewed Vector Data view required')
    table = projection['table']
    _need(len(table['familySDK']['entries']) == 56,
          'complete retained 56-case RAW Data roster required')
    rows = vector._rows()
    matches = [row for row in rows['goldens']
               if row['family'] == family and row['name'] == name]
    _need(len(matches) == 1, 'case outside exact original Vector roster')
    golden = matches[0]
    sources = [row for row in [*rows['entries'], *rows['retained']]
               if row['family'] == family and row['name'] == name]
    _need(len(sources) == 1, 'case source identity differs')
    source_row = sources[0]
    source_pin = source_row.get('current', source_row.get('source'))
    _need(source_pin is not None, 'current original source required')
    original_pin = source_row.get('original')
    if original_pin is not None:
        _pin(original_pin)
    _pin(source_pin)
    entries = [row for row in table['familySDK']['entries']
               if row['id'] == family + '/' + name]
    _need(len(entries) == 1 and entries[0]['current'] == source_pin,
          'reviewed RAW case/source identity differs')
    raw_pin = entries[0]['currentRaw']
    raw_body = _pin(raw_pin)
    _pin(golden['currentGeneratedRust'])
    _pin(golden['currentIR'])
    for pin in golden['currentPrograms']:
        _pin(pin)
    rows_by_name = {row['relative']: row['pin'] for row in golden['currentSdkFiles']}
    root_rows = {row['relative']: row['pin'] for row in golden['currentRootBoundFiles']}
    _need(len(rows_by_name) == len(golden['currentSdkFiles'])
          and len(root_rows) == len(golden['currentRootBoundFiles'])
          and set(root_rows) == {'compiler/contract-manifest.json',
                                'contract/Cargo.toml', 'contract/index.js.map'}
          and not set(rows_by_name) & set(root_rows)
          and 'contract/lib.rs' in rows_by_name
          and 'compiler/contract-info.json' in rows_by_name
          and 'compiler/rust-compatibility.json' in rows_by_name
          and 'contract/compact-rust-ir.json' in rows_by_name,
          'exact captured stable/root-bound Vector domains required')
    expected = {}
    for relative, pin in rows_by_name.items():
        expected[relative] = _pin(pin)
    for pin in root_rows.values():
        _pin(pin)
    old_rust = expected['contract/lib.rs']
    _need(golden['currentGeneratedRust']['sha256'] == _sha(old_rust),
          'older Vector Rust golden/member identity differs')
    expected['contract/lib.rs'] = raw_body
    old_info = expected['compiler/contract-info.json']
    _need(old_info.count(_METADATA_VERSION_OLD) == 1,
          'one historical compiler metadata version required')
    expected['compiler/contract-info.json'] = old_info.replace(
        _METADATA_VERSION_OLD, _METADATA_VERSION_NEW, 1)
    expected['compiler/rust-compatibility.json'] = _pin(
        runtime_data.METADATA['shared-source'])
    _need(_sha(expected['contract/compact-rust-ir.json'])
          == golden['currentIR']['sha256'], 'IR member/golden identity differs')
    program_members = {r for r in rows_by_name if r.startswith('contract/checked-programs/')}
    _need(program_members == {'contract/checked-programs/' + Path(pin['path']).name
                              for pin in golden['currentPrograms']},
          'complete current Program member/golden identity required')
    for pin in golden['currentPrograms']:
        relative = 'contract/checked-programs/' + Path(pin['path']).name
        _need(_sha(expected[relative]) == pin['sha256'],
              'Program member/golden identity differs')
    generated, before = _namespace(generated, set(expected) | set(root_rows))
    for relative, body in expected.items():
        _need(before[0][relative][0] == body,
              'generated Vector member differs: ' + relative)
    root_observed = {relative: before[0][relative][2]
                     for relative in sorted(root_rows)}
    _pin(source_pin)  # Sources cannot change while generated bytes are inspected.
    if original_pin is not None:
        _pin(original_pin)
    _, after = _namespace(generated, set(expected) | set(root_rows))
    _need(before == after, 'generated Vector tree changed during comparison')
    return {
        'schema': 'compact-current-vector-output-data-comparison/v1',
        'status': 'STABLE_MEMBERS_MATCH_UNQUALIFIED_DATA',
        'case': family + '/' + name,
        'source': source_pin, 'currentRaw': raw_pin,
        'olderRustGoldenEqual': _sha(old_rust) == _sha(raw_body),
        'stableMembersMatched': len(expected),
        'rootBoundObservedSHA256': root_observed,
        'programsMatched': len(golden['currentPrograms']),
        'qualified': False, 'sdkQualified': False,
        'source430Issued': False, 'proofExecuted': False,
        'nativeLinuxQualified': False,
    }
