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
"""Regenerate the one committed public data capsule from retained reviewed rows.

No compiler or proof material is read. Original absolute Source paths are used
only by the owner of the retained evidence. Publish only after independent
byte/index/channel review; this script emits hashes, never admission authority.
"""
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import time
import zlib

helper = Path(__file__).with_name('current_emission_payload.py')
if hashlib.sha256(helper.read_bytes()).hexdigest() != '3fb8414523835c85c4d398c4f2a26bbe125667123d8bfc9dcb11498a558dcf63':
    raise ValueError('reviewed finite importer changed')
spec = importlib.util.spec_from_file_location('public_payload', helper)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
SOURCE_ROSTER_SHA256 = '6eb71f8892f7f0fd89fb73be1012606875f7996713a9e827da4d6ffb3b52aadf'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source-roster', required=True); ap.add_argument('--output', required=True)
    args = ap.parse_args(); begun = time.monotonic()
    rpath = Path(args.source_roster); root = m.Root(rpath.parent)
    try: raw, _ = root.read(rpath.name)
    finally: root.close()
    m.require(m.digest(raw) == SOURCE_ROSTER_SHA256, 'reviewed10350 Source roster differs')
    sources = json.loads(raw)['rows']
    index = dict(schema='compact-current-emission-payload-index/v1', rows=sorted([
        dict(path=row['destination'], bytes=row['bytes'], sha256=row['sha256'], role=row['role'])
        for row in sources], key=lambda row: row['path']))
    index_bytes = (json.dumps(index, sort_keys=True, indent=2) + '\n').encode()
    rows = m.index_rows(index_bytes); by_path = {row['destination']: row for row in sources}
    m.require(len(by_path) == 10350, 'duplicate Source destination')
    output = Path(args.output); parent = m.Root(output.parent); fd = None
    try:
        m.require(m.shutil.disk_usage(parent.path).free >= m.FREE_FLOOR + m.MAX_ARCHIVE, 'packaging disk floor')
        fd = os.open(output.name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent.fd)
        with os.fdopen(os.dup(fd), 'wb') as stream, gzip.GzipFile(filename='', mode='wb', fileobj=stream, mtime=0, compresslevel=9) as gz:
            with tarfile.open(fileobj=gz, mode='w|', format=tarfile.USTAR_FORMAT) as tar:
                def add(name, body):
                    info = tarfile.TarInfo(name); info.mode = 0o444; info.mtime = 0; info.uid = info.gid = 0
                    info.uname = info.gname = ''; info.size = len(body); tar.addfile(info, io.BytesIO(body))
                add('payload-index.json', index_bytes)
                for name in sorted(rows):
                    parent.check(); m.require(time.monotonic() - begun <= 300, 'packaging deadline')
                    m.require(m.shutil.disk_usage(parent.path).free >= m.FREE_FLOOR + m.MAX_ARCHIVE, 'packaging disk floor')
                    row = by_path[name]; path = Path(row['source']); source = m.Root(path.parent)
                    try: body, _ = source.read(path.name)
                    finally: source.close()
                    m.require(len(body) == row['bytes'] and m.digest(body) == row['sha256'], 'retained public Source body differs')
                    add(name, body)
                    m.require(os.fstat(fd).st_size <= m.MAX_ARCHIVE, 'compressed payload cap')
        os.fchmod(fd, 0o444); os.fsync(fd); st = os.fstat(fd); seal = m.stamp(st)
        m.require(m.stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1, 'ordinary new capsule')
        digest = m.hash_input(parent, fd, output.name, seal)
        m.require(seal[6] <= m.MAX_ARCHIVE and time.monotonic() - begun <= 300, 'final capsule cap/deadline')
        print(json.dumps(dict(path=str(output), bytes=seal[6], sha256=digest, indexSHA256=m.INDEX_SHA256,
                              files=10350, bodyBytes=m.TOTAL_BYTES, python=sys.version, zlib=zlib.ZLIB_VERSION,
                              qualified=False, admissionIssued=False)))
    finally:
        if fd is not None: os.close(fd)
        parent.close()


if __name__ == '__main__':
    main()
