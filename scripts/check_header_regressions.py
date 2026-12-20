#!/usr/bin/env python3

# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Report inherited full-header debt and reject new violations on pull requests."""
import argparse
import hashlib
import io
import os
import json
import logging
from pathlib import Path
import re
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from add_headers import HeaderManager


# This sole copy is a byte-authenticated historical compiler regression, not
# newly authored code. Preserve its original source/proof binding. All three
# byte identities (base authority, current authority, current copy) must match.
RETAINED_SOURCE_COPIES = {
    'examples/rust_backend/vector_component_products/original_regression.compact': (
        'tools/compact-rust-backend/tests/stateful_vector_product_elements/unsupported/product_below_component.compact',
        '6fb741f1171b87312d8e9e0815c148e7d2f010cfcecfefd135f819a5d26df07c'),
}

# These originals retain exact pinned upstream bytes. The release script's
# copyright holder differs from this repository's header template; the compiler
# aggregate is a complete source fragment. Adding headers would break their
# original-source identities. Exceptions are confined to each path and digest,
# not to file types or copyright names in general.
RETAINED_PINNED_ORIGINALS = {
    'scripts/read-version.sh': (
        '672bd0f226f47a7d036c5c074ce71fbe1af1925e',
        '31eac9e602ec4b28c3ac28cd9519a190cf1ef6157844eadc93dca4375ff3e874'),
    # Exact complete aggregate from the pinned compiler test suite. Its source
    # bytes and assertions stay untouched; the third member names its locator.
    'tools/compact-rust-backend/fixtures/bytes-to-uint-diagnostic-original/original-aggregate.ss': (
        '672bd0f226f47a7d036c5c074ce71fbe1af1925e',
        '976f2ae40e0a215bd53b3534d54a8c97ce60cc0f8f1938456d9ef4df600d1654',
        'compiler/test.ss[bytes=2891189:2892440]'),
}

# These compiler-emitted snapshots are test inputs, not authored source. Their
# exact capture authority is frozen by this code pin; changing a byte, path or
# executable bit requires a separately reviewed authority change. This affects
# only PR classification, never HeaderManager's full-template validator/writer.
CAPTURED_SDK_HEADER_REGISTRY = 'scripts/retained_captured_sdk_headers.json'
CAPTURED_SDK_HEADER_REGISTRY_SHA256 = '9bec2559659471b7853104a563d3837195adc5c5995696b8db48e434b98404d4'
CAPTURED_SDK_MANIFEST = 'tools/compact-rust-backend/tests/vector-family-current/captured-sdk-header-manifest.json'
WIDENING_CAPTURE_TABLE = 'tools/compact-rust-backend/tests/strict-field-successors/vector-widening-current/sources.json'
WIDENING_CAPTURE_TABLE_SHA256 = '7bb16bde6b73fef19ca44a076e59093526eb1f5d48c191e6039da6a7bf134f13'


def physical_snapshot_bytes(root, relative, limit):
    literal = str(relative)
    relative = Path(literal)
    if relative.is_absolute() or '..' in relative.parts or relative.as_posix() != literal:
        raise ValueError('canonical captured-snapshot path required')
    parent = Path(root).resolve(strict=True)
    for part in relative.parts[:-1]:
        parent = parent / part
        if not stat.S_ISDIR(parent.lstat().st_mode):
            raise ValueError('physical captured-snapshot parent required')
    path = parent / relative.name
    entry = path.lstat()
    if not stat.S_ISREG(entry.st_mode) or entry.st_size > limit:
        raise ValueError('bounded physical captured-snapshot file required')
    body = path.read_bytes()
    if len(body) != entry.st_size:
        raise ValueError('captured-snapshot file changed while reading')
    return body, entry


def captured_snapshot_authorities(root):
    registry_path = Path(root) / CAPTURED_SDK_HEADER_REGISTRY
    try:
        registry_path.lstat()
    except FileNotFoundError:
        return {}  # No registry grants no exceptions in older trees/fixtures.
    body, _ = physical_snapshot_bytes(root, CAPTURED_SDK_HEADER_REGISTRY, 256 * 1024)
    if hashlib.sha256(body).hexdigest() != CAPTURED_SDK_HEADER_REGISTRY_SHA256:
        raise ValueError('fixed captured-snapshot registry changed')
    registry = json.loads(body)
    if registry['schema'] != 'finite-captured-sdk-header-exceptions/v1':
        raise ValueError('unsupported captured-snapshot registry')
    pin = registry['captureManifest']
    if pin['path'] != CAPTURED_SDK_MANIFEST:
        raise ValueError('fixed capture authority path required')
    raw, _ = physical_snapshot_bytes(root, pin['path'], 2 * 1024 * 1024)
    if len(raw) != pin['bytes'] or hashlib.sha256(raw).hexdigest() != pin['sha256']:
        raise ValueError('fixed complete capture authority changed')
    manifest = json.loads(raw)
    if (manifest['schema'] != 'exact-captured-current-sdk-header-authority/v1'
            or manifest['groups'] != 56 or manifest['memberCount'] != 733
            or len(manifest['members']) != 733):
        raise ValueError('complete 56-group/733-member capture authority required')
    members = {row['path']: row for row in manifest['members']}
    if len(members) != 733 or len({row['captureMember'] for row in members.values()}) != 733:
        raise ValueError('duplicate captured member authority')
    rows = registry['entries']
    if len(rows) != 168 or len({row['path'] for row in rows}) != 168:
        raise ValueError('exact 168 captured-snapshot exceptions required')
    groups, accepted = {}, {}
    prefix = 'tools/compact-rust-backend/tests/vector-family-current/goldens/'
    for row in rows:
        name = row['path']
        if name not in members or row != members[name] or not name.startswith(prefix):
            raise ValueError('snapshot not in fixed complete capture authority')
        parts = name[len(prefix):].split('/')
        if (len(parts) != 5 or parts[0] not in {
                'stateful_product_vector_widening', 'direct_stateful_vector_literal_returns'}
                or parts[2:4] != ['sdk', 'contract']
                or parts[4] not in {'Cargo.toml', 'index.js', 'index.d.ts'}
                or row['mode'] != '100644'):
            raise ValueError('snapshot outside finite captured contract-header domain')
        groups.setdefault(tuple(parts[:2]), set()).add(parts[4])
        actual, entry = physical_snapshot_bytes(root, name, 1024 * 1024)
        if (len(actual) != row['bytes'] or hashlib.sha256(actual).hexdigest() != row['sha256']
                or entry.st_mode & 0o111 != int(row['mode'], 8) & 0o111):
            raise ValueError('captured snapshot body or executable mode changed: ' + name)
        accepted[name] = dict(row, authority=pin['path'], capture_manifest_sha256=pin['sha256'])
    if (len(groups) != 56 or any(names != {'Cargo.toml', 'index.js', 'index.d.ts'}
                                  for names in groups.values())):
        raise ValueError('exact three snapshots from each captured group required')
    return accepted


def widening_captured_snapshot_authorities(root):
    # Reuse the separately reviewed capture table without rewriting emitted
    # snapshots to satisfy an authored-source template. This finite addition
    # grants only PR debt classification, never full-header compliance.
    try:
        (Path(root) / WIDENING_CAPTURE_TABLE).lstat()
    except FileNotFoundError:
        return {}
    raw, _ = physical_snapshot_bytes(root, WIDENING_CAPTURE_TABLE, 2 * 1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != WIDENING_CAPTURE_TABLE_SHA256:
        raise ValueError('fixed widening capture table changed')
    table = json.loads(raw)
    if (table['schema'] != 'finite-current-vector-widening-sources/v1'
            or len(table['entries']) != 143 or len(table['refusals']) != 34
            or len(table['controls']) != 3):
        raise ValueError('complete widening capture table required')
    families = {'stateful_local_vector_widening': 24,
                'stateful_vector_value_widening': 23,
                'fold_vector_result_widening': 18,
                'vector_alias_source_widening': 20,
                'stateful_vector_product_elements': 19,
                'aggregate_literal_projection_widening': 21,
                'struct_member_literal_widening': 18}
    prefix = WIDENING_CAPTURE_TABLE.removesuffix('sources.json') + 'goldens/'
    names = {'Cargo.toml', 'index.js', 'index.d.ts'}
    groups, counts, accepted = set(), dict.fromkeys(families, 0), {}
    for index, group in enumerate(table['entries']):
        family, name = group['family'], group['name']
        if (family not in families or not re.fullmatch(r'[a-z][a-z0-9_]*', name)
                or (family, name) in groups):
            raise ValueError('unique fixed widening capture group required')
        groups.add((family, name))
        counts[family] += 1
        contract = prefix + family + '/' + name + '/sdk/contract/'
        members = {row['path']: (member, row)
                   for member, row in enumerate(group['capturedSDK'])}
        if len(members) != len(group['capturedSDK']):
            raise ValueError('duplicate widening captured SDK member')
        for leaf in sorted(names):
            path = contract + leaf
            if path not in members:
                raise ValueError('complete widening contract header capture required')
            member, row = members[path]
            actual, entry = physical_snapshot_bytes(root, path, 1024 * 1024)
            if (row['mode'] != '100644' or len(actual) != row['bytes']
                    or hashlib.sha256(actual).hexdigest() != row['sha256']
                    or entry.st_mode & 0o111):
                raise ValueError('widening captured body or executable mode changed: ' + path)
            accepted[path] = dict(row, authority=WIDENING_CAPTURE_TABLE,
                                 captureMember=f'/entries/{index}/capturedSDK/{member}',
                                 capture_manifest_sha256=WIDENING_CAPTURE_TABLE_SHA256)
    if counts != families or len(groups) != 143 or len(accepted) != 429:
        raise ValueError('exact 143-group/429-member widening captures required')
    return accepted


def base_contents(root, base, names):
    # Resolve paths once, then read unique blobs in one process. Filenames never
    # become line-delimited batch commands, so spaces/newlines remain unambiguous.
    tree = subprocess.run(['git', 'ls-tree', '-rz', '--full-tree', base], cwd=root,
                          capture_output=True, check=True).stdout
    wanted = set(names)
    ids = {}
    for entry in tree.split(b'\0'):
        if not entry:
            continue
        metadata, name = entry.split(b'\t', 1)
        name = os.fsdecode(name)
        if name in wanted:
            mode, kind, oid = metadata.split()
            if kind != b'blob':
                raise ValueError('base path is not a blob: ' + name)
            ids[name] = oid
    unique = list(dict.fromkeys(ids.values()))
    blobs = {}
    if unique:
        raw = subprocess.run(['git', 'cat-file', '--batch'], cwd=root,
                             input=b'\n'.join(unique) + b'\n', capture_output=True, check=True).stdout
        stream = io.BytesIO(raw)
        for expected in unique:
            header = stream.readline().split()
            if len(header) != 3 or header[:2] != [expected, b'blob']:
                raise ValueError('cannot read base blob')
            size = int(header[2])
            content = stream.read(size)
            if len(content) != size or stream.read(1) != b'\n':
                raise ValueError('incomplete base blob')
            blobs[expected] = content
        if stream.read():
            raise ValueError('unexpected base blob output')
    return {name: blobs[ids[name]] if name in ids else None for name in wanted}


def base_bytes(root, base, name):
    return base_contents(root, base, [name])[name]


def rust_header_start(content):
    """Skip a Rust shebang, but not an inner attribute separated by trivia."""
    if not content.startswith('#!'):
        return 0
    index = 2
    while index < len(content):
        if content[index].isspace():
            index += 1
        elif content.startswith('//', index):
            end = content.find('\n', index)
            index = len(content) if end == -1 else end + 1
        elif content.startswith('/*', index):
            index += 2
            depth = 1
            while index < len(content) and depth:
                if content.startswith('/*', index):
                    depth += 1
                    index += 2
                elif content.startswith('*/', index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            if depth:
                return 0
        else:
            break
    if content.startswith('[', index):
        return 0
    newline = content.find('\n')
    return len(content) if newline == -1 else newline + 1


def rust_header_placement_violations(root, base, manager):
    """Check only new/modified tracked Rust files; leave shared writer rules intact."""
    names = subprocess.run(
        ['git', 'diff', '--name-only', '--no-renames', '--diff-filter=ACMRT', '-z',
         base, '--', '*.rs'], cwd=root, capture_output=True, check=True).stdout
    invalid = []
    pattern = manager._get_header_pattern('//')
    for name in names.split(b'\0'):
        if not name:
            continue
        path = Path(root) / os.fsdecode(name)
        if path.is_symlink():
            raise ValueError('changed Rust source must be a regular file: ' + str(path))
        try:
            # Match the existing validator's universal-newline text view without
            # rewriting source bytes; Rust also permits a leading UTF-8 BOM.
            content = path.read_text(encoding='utf-8-sig')
        except UnicodeDecodeError:
            invalid.append(path)
            continue
        start = rust_header_start(content)
        while start < len(content) and content[start].isspace():
            start += 1
        if not pattern.match(content, start):
            invalid.append(path)
    return invalid


def classify(root, base, missing):
    snapshots = {**captured_snapshot_authorities(root),
                 **widening_captured_snapshot_authorities(root)}
    names = [Path(path).relative_to(root).as_posix() for path in missing]
    authorities = [RETAINED_SOURCE_COPIES[name][0] for name in names if name in RETAINED_SOURCE_COPIES]
    originals = base_contents(root, base, names + authorities)
    inherited, retained, captured, violations = [], [], [], []
    for path in sorted(missing):
        path = Path(path)
        name = path.relative_to(root).as_posix()
        current = path.read_bytes()
        original = originals[name]
        row = dict(path=name, sha256=hashlib.sha256(current).hexdigest())
        if original is not None and original == current:
            inherited.append(row)
            continue
        snapshot = snapshots.get(name)
        if snapshot is not None:
            if row['sha256'] != snapshot['sha256'] or len(current) != snapshot['bytes']:
                raise ValueError('captured snapshot changed after authority check')
            captured.append(dict(row, authority=snapshot['authority'],
                                 capture_member=snapshot['captureMember'],
                                 capture_manifest_sha256=snapshot['capture_manifest_sha256'],
                                 reason='pinned exact genuine compiler capture; PR scope only'))
            continue
        authority = RETAINED_SOURCE_COPIES.get(name)
        if authority is not None:
            source, expected = authority
            current_authority = root / source
            if (not path.is_symlink() and current_authority.is_file() and not current_authority.is_symlink()
                    and row['sha256'] == expected and originals[source] == current
                    and current_authority.read_bytes() == current):
                retained.append(dict(row, authority=source, reason='pinned exact historical source copy'))
                continue
        pinned = RETAINED_PINNED_ORIGINALS.get(name)
        if pinned is not None and not path.is_symlink() and row['sha256'] == pinned[1]:
            try:
                physical, _ = physical_snapshot_bytes(root, name, len(current))
            except (OSError, ValueError):
                physical = None
            if physical == current:
                locator = pinned[2] if len(pinned) == 3 else name
                retained.append(dict(row, authority=f'{pinned[0]}:{locator}',
                                     reason=('pinned exact upstream original fragment' if len(pinned) == 3
                                             else 'pinned exact upstream host script')))
                continue
        violations.append(row)
    return dict(scope='PR header regressions; not full-tree license compliance', base_commit=base,
                missing_full_headers=len(missing), inherited_unchanged=inherited, retained_source_copies=retained,
                retained_captured_snapshots=captured, new_or_modified_violations=violations, passed=not violations)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, help='frozen full PR base commit SHA')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args(argv)
    if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', args.base):
        parser.error('full base commit SHA required')
    subprocess.run(['git', 'cat-file', '-e', args.base + '^{commit}'], cwd=ROOT, check=True)
    # Preserve the original full-template validator and writer. Add placement
    # enforcement only for changed Rust sources, including headers inside strings.
    # Keep per-file debt
    # in the receipt instead of flooding the log with inherited warnings.
    logging.getLogger().setLevel(logging.ERROR)
    manager = HeaderManager(str(ROOT / 'header_config.json'), str(ROOT))
    misplaced = rust_header_placement_violations(ROOT, args.base, manager)
    missing = list(dict.fromkeys([*manager.validate_headers(), *misplaced]))
    report = classify(ROOT, args.base, missing)
    report['rust_placement_violations'] = [p.relative_to(ROOT).as_posix() for p in misplaced]
    with args.report.open('x') as output:
        json.dump(report, output, indent=2)
        output.write('\n')
    print(json.dumps(dict(scope=report['scope'], missing_full_headers=report['missing_full_headers'],
                         inherited_count=len(report['inherited_unchanged']), retained_source_copies=report['retained_source_copies'],
                         retained_captured_snapshots=report['retained_captured_snapshots'],
                         violations=report['new_or_modified_violations'], passed=report['passed']), indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
