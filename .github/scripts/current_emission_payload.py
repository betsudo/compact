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
"""Import only reviewed public current75 data; grant no execution/admission.

The index digest is a code-reviewed authority over all 10,350 file bodies.
The caller must bind --archive-sha256 to the reviewed committed archive at GITHUB_SHA.
No URLs, tool commands, route lists or Source identities are accepted from tar.
Compiler imports requiring clean tracked Source must finish BEFORE this overlay.
Failures retain partial outputs. No compiler, signer, cleanup or network runs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tarfile
import time

INDEX_SHA256 = '48e5ab9e438014cfca88fd0c456cd11d9bdb8f19def7ead56a41273a91fe9c6b'
ROW_COUNT = 10350
INDEX_BYTES = 2856904
SIDECAR = 'tools/compact-rust-backend/current_emission_derived_fixtures.json'
EMPTY_SIDECAR_SHA256 = '9d46e025aab7df7c6d669c6902d7cc827e58828cacc9126daecb3ceffe058437'
PREFIXES = ('tools/compact-rust-backend/tests/current-emission-capture/',
            'tools/compact-rust-backend/tests/current-emission-metadata/',
            'tools/compact-rust-backend/tests/current-emission/')
COUNTS = dict(retainedMetadata=117, raw=10086, formattedRust=75,
              programGolden=67, candidateAfterimage=5)
TOTAL_BYTES = 99713489
MAX_FILE = 64 * 1024**2
MAX_ARCHIVE = 64 * 1024**2
FREE_FLOOR = (2 if sys.platform == 'linux' else 50) * 1024**3


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def relative(value):
    require(type(value) is str and value and '\\' not in value, 'relative payload path')
    parts = value.split('/')
    require(all(p not in ('', '.', '..') for p in parts) and not value.startswith('/'), 'canonical payload path')
    return PurePosixPath(value)


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_uid, s.st_gid, s.st_mode,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


class Root:
    """Held absolute ancestors; finite named directory identity ledger."""
    def __init__(self, path):
        self.path = Path(path)
        require(self.path.is_absolute() and str(self.path) == os.path.normpath(str(self.path)), 'canonical Root')
        self.held = []; self.dirs = {}; self.files = {}
        try:
            parent = None
            for name in ('/', *self.path.parts[1:]):
                fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                             **({} if parent is None else dict(dir_fd=parent)))
                self.held.append((parent, name, fd, stamp(os.fstat(fd))[:5])); parent = fd
            self.fd = parent
            self.check()
        except BaseException:
            self.close(); raise

    def check(self):
        for parent, name, fd, identity in self.held:
            named = os.stat(name, follow_symlinks=False, **({} if parent is None else dict(dir_fd=parent)))
            require(stat.S_ISDIR(named.st_mode) and stamp(named)[:5] == stamp(os.fstat(fd))[:5] == identity,
                    'Root/ancestor rebound')

    def parent(self, name, create=False):
        parts = relative(name).parts; self.check(); opened = [os.dup(self.fd)]; chain = []; walked = []
        try:
            for part in parts[:-1]:
                walked.append(part); parent = opened[-1]
                if create:
                    try: os.mkdir(part, 0o755, dir_fd=parent)
                    except FileExistsError: pass
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                opened.append(child); observed = os.fstat(child)
                named = os.stat(part, dir_fd=parent, follow_symlinks=False)
                identity = stamp(observed)[:5]; key = '/'.join(walked)
                require(stat.S_ISDIR(named.st_mode) and stamp(named)[:5] == identity
                        and self.dirs.get(key, identity) == identity, 'payload directory rebound')
                self.dirs[key] = identity; chain.append((parent, part, child, identity))
            self.check_parent(chain); return opened[-1], parts[-1], chain, opened
        except BaseException:
            for fd in reversed(opened): os.close(fd)
            raise

    def check_parent(self, chain):
        self.check()
        for parent, name, child, identity in chain:
            named = os.stat(name, dir_fd=parent, follow_symlinks=False)
            require(stat.S_ISDIR(named.st_mode) and stamp(named)[:5] == stamp(os.fstat(child))[:5] == identity,
                    'payload ancestor/final parent rebound')

    def read(self, name, expected=None):
        parent, leaf, chain, opened = self.parent(name); fd = None
        try:
            self.check_parent(chain)
            fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent); before = os.fstat(fd)
            require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                    and before.st_nlink == 1 and before.st_size <= MAX_FILE, 'ordinary single-link payload file')
            body = bytearray()
            while len(body) <= MAX_FILE:
                chunk = os.read(fd, min(1048576, MAX_FILE + 1 - len(body)))
                if not chunk: break
                body.extend(chunk)
            after = os.fstat(fd); named = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
            require(stamp(before) == stamp(after) == stamp(named) and len(body) == before.st_size, 'payload read rebound')
            if expected is not None: require(stamp(after) == expected, 'produced inode/state changed')
            self.check_parent(chain); return bytes(body), stamp(after)
        finally:
            if fd is not None: os.close(fd)
            for held in reversed(opened): os.close(held)

    def write(self, name, body):
        require(name == SIDECAR or any(name.startswith(prefix) for prefix in PREFIXES), 'finite destination role')
        parent, leaf, chain, opened = self.parent(name, create=True); fd = None
        try:
            self.check_parent(chain)
            if name == SIDECAR:
                old, oldstamp = self.read(name)
                require(len(old) == 80 and digest(old) == EMPTY_SIDECAR_SHA256, 'only empty derived sidecar may be replaced')
                fd = os.open(leaf, os.O_RDWR | os.O_NOFOLLOW, dir_fd=parent)
                require(stamp(os.fstat(fd)) == oldstamp, 'sidecar rebound before replacement')
                os.ftruncate(fd, 0)
            else:
                fd = os.open(leaf, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
            pending = memoryview(body)
            while pending:
                count = os.write(fd, pending); require(count > 0, 'short payload write'); pending = pending[count:]
            os.fchmod(fd, 0o444); os.fsync(fd); before = os.fstat(fd); os.lseek(fd, 0, os.SEEK_SET)
            check = bytearray()
            while len(check) <= len(body):
                part = os.read(fd, min(1048576, len(body) + 1 - len(check)))
                if not part: break
                check.extend(part)
            after = os.fstat(fd); named = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
            require(stat.S_ISREG(after.st_mode) and after.st_uid == os.getuid() and after.st_nlink == 1
                    and stat.S_IMODE(after.st_mode) == 0o444 and bytes(check) == body
                    and stamp(before) == stamp(after) == stamp(named), 'produced body/inode/named entry changed')
            self.files[name] = stamp(after); self.check_parent(chain)
        finally:
            if fd is not None: os.close(fd)
            for held in reversed(opened): os.close(held)

    def namespace(self, prefix):
        base = prefix.rstrip('/'); found = set(); directories = set()
        for current, names, files, fd in os.fwalk(base, dir_fd=self.fd, follow_symlinks=False):
            relative(current); observed = os.fstat(fd); identity = stamp(observed)[:5]
            parent, leaf, chain, opened = self.parent(current)
            try:
                self.check_parent(chain); named = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                require(stat.S_ISDIR(named.st_mode) and stamp(named)[:5] == identity
                        and self.dirs.get(current) == identity, 'final payload directory rebound')
                for name in names:
                    require(stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode), 'directory alias')
                directories.add(current)
                found.update(current + '/' + name for name in files)
                self.check_parent(chain)
            finally:
                for held in reversed(opened): os.close(held)
        self.check(); return found, directories

    def close(self):
        for _, _, fd, _ in reversed(self.held): os.close(fd)
        self.held = []


def read_input(path, limit):
    """External input stream, held with its complete absolute parent chain."""
    path = Path(path); parent = Root(path.parent); fd = None
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent.fd); before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid() and before.st_nlink == 1
                and 0 <= before.st_size <= limit, 'ordinary bounded external input')
        return parent, fd, stamp(before)
    except BaseException:
        if fd is not None: os.close(fd)
        parent.close(); raise


def hash_input(parent, fd, name, initial):
    parent.check(); os.lseek(fd, 0, os.SEEK_SET); result = hashlib.sha256()
    while True:
        body = os.read(fd, 1048576)
        if not body: break
        result.update(body)
    require(stamp(os.fstat(fd)) == stamp(os.stat(name, dir_fd=parent.fd, follow_symlinks=False)) == initial,
            'external input changed'); parent.check(); return result.hexdigest()


def index_rows(raw):
    require(digest(raw) == INDEX_SHA256, 'Source-pinned payload index differs')
    value = json.loads(raw)
    require(set(value) == {'schema', 'rows'} and value['schema'] == 'compact-current-emission-payload-index/v1', 'payload schema')
    rows = value['rows']; require(len(rows) == ROW_COUNT, 'complete finite payload required')
    mapped = {}; counts = dict.fromkeys(COUNTS, 0)
    for row in rows:
        require(set(row) == {'path', 'bytes', 'sha256', 'role'}, 'payload row fields')
        name = str(relative(row['path']))
        require(name == SIDECAR or any(name.startswith(prefix) for prefix in PREFIXES), 'payload role escape')
        require(name not in mapped and row['role'] in COUNTS and type(row['bytes']) is int
                and 0 <= row['bytes'] <= MAX_FILE and re.fullmatch('[0-9a-f]{64}', row['sha256']), 'payload row pin')
        mapped[name] = row; counts[row['role']] += 1
    require(counts == COUNTS and sum(r['bytes'] for r in rows) == TOTAL_BYTES and SIDECAR in mapped, 'payload count/byte roster')
    return mapped


def members(archive, rows, guard=lambda: None):
    """Continue after the embedded index: files only, exact headers and whitelist."""
    found = {}
    while True:
        guard(); entry = archive.next()
        if entry is None: break
        require(len(found) < len(rows), 'too many payload members')
        name = str(relative(entry.name))
        require(name in rows and name not in found and entry.type == tarfile.REGTYPE
                and not entry.pax_headers and entry.mode == 0o444 and entry.size == rows[name]['bytes'], 'archive member differs')
        found[name] = entry
    require(set(found) == set(rows) and not archive.pax_headers, 'incomplete/extra payload namespace')
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ('root', 'archive', 'archive-sha256'): ap.add_argument('--' + arg, required=True)
    args = ap.parse_args(); require(re.fullmatch('[0-9a-f]{64}', args.archive_sha256), 'external archive digest required')
    start = time.monotonic(); root = Root(args.root); inputs = []
    def budget():
        root.check(); require(time.monotonic() - start <= 300, 'payload import deadline')
        require(shutil.disk_usage(root.path).free >= FREE_FLOOR + TOTAL_BYTES, 'payload disk floor')
    try:
        budget()
        for prefix in PREFIXES: require(not os.path.lexists(root.path / prefix.rstrip('/')), 'fresh payload namespace required')
        old, _ = root.read(SIDECAR); require(len(old) == 80 and digest(old) == EMPTY_SIDECAR_SHA256, 'derived sidecar not empty')
        ar, afd, ars = read_input(args.archive, MAX_ARCHIVE); inputs.append((ar, afd))
        require(hash_input(ar, afd, Path(args.archive).name, ars) == args.archive_sha256, 'archive digest differs')
        os.lseek(afd, 0, os.SEEK_SET)
        with os.fdopen(os.dup(afd), 'rb') as stream, tarfile.open(fileobj=stream, mode='r:gz') as archive:
            first = archive.next()
            require(first is not None and first.name == 'payload-index.json' and first.type == tarfile.REGTYPE
                    and first.mode == 0o444 and not first.pax_headers and first.size == INDEX_BYTES, 'first Source index member')
            with archive.extractfile(first) as source: index = source.read(first.size + 1)
            require(len(index) == first.size, 'index size differs'); rows = index_rows(index)
            roster = members(archive, rows, budget)
            for name in sorted(roster, key=lambda n: (n == SIDECAR, n)):
                budget(); entry = roster[name]
                with archive.extractfile(entry) as source: body = source.read(entry.size + 1)
                require(len(body) == entry.size and digest(body) == rows[name]['sha256'], 'payload whole body differs')
                root.write(name, body)
        require(hash_input(ar, afd, Path(args.archive).name, ars) == args.archive_sha256, 'archive changed during import')
        for name, row in rows.items():
            budget(); body, _ = root.read(name, root.files[name])
            require(len(body) == row['bytes'] and digest(body) == row['sha256'], 'final produced body changed')
        for prefix in PREFIXES:
            expected = {name for name in rows if name.startswith(prefix)}
            directories = {str(parent) for name in expected for parent in PurePosixPath(name).parents
                           if str(parent).startswith(prefix.rstrip('/'))}
            require(root.namespace(prefix) == (expected, directories), 'extra/incomplete final payload namespace')
        budget()
        print(json.dumps(dict(schema='compact-current-emission-payload-import/v1', indexSHA256=INDEX_SHA256,
                              archiveSHA256=args.archive_sha256, files=len(rows), bodyBytes=TOTAL_BYTES,
                              stagingAdmissionIssued=False, compilerExecuted=False, qualified=False)))
        return 0
    finally:
        for parent, fd in inputs: os.close(fd); parent.close()
        root.close()


if __name__ == '__main__':
    raise SystemExit(main())
