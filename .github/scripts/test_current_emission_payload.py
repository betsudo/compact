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
"""Owned-temp mechanism controls; no real payload, compiler or admission."""
import importlib.util
import contextlib
import gzip
import json
import sys
import io
import os
from pathlib import Path
import stat
import tarfile
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('payload', Path(__file__).with_name('current_emission_payload.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
EMPTY = b'{\n  "schema": "compact-current-emission-derived-fixtures/v2",\n  "entries": []\n}\n'


class PayloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name).resolve(); self.root = m.Root(self.path)
        self.addCleanup(self.root.close)

    def test_relative_paths_preserve_component_boundary(self):
        self.assertEqual(str(m.relative('one/two')), 'one/two')
        for path in ('/absolute', '../escape', 'one/../two', 'one/./two', 'one//two', 'one/', r'one\two', ''):
            with self.subTest(path=path), self.assertRaises(ValueError): m.relative(path)

    def test_index_bytes_are_code_pinned(self):
        for raw in (b'{}', b'{"schema":"compact-current-emission-payload-index/v1","rows":[]}', b'null'):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, 'Source-pinned'): m.index_rows(raw)

    def test_new_file_whole_body_mode_and_namespace(self):
        name = m.PREFIXES[0] + 'outputs/public.rs'; body = b'public Source\n'
        self.root.write(name, body); read, seal = self.root.read(name, self.root.files[name])
        self.assertEqual(read, body); self.assertEqual(stat.S_IMODE(seal[4]), 0o444); self.assertEqual(seal[5], 1)
        files, directories = self.root.namespace(m.PREFIXES[0]); self.assertEqual(files, {name})
        self.assertIn(m.PREFIXES[0].rstrip('/'), directories)
        (self.path / name).with_name('extra').write_bytes(b'extra')
        self.assertNotEqual(self.root.namespace(m.PREFIXES[0])[0], {name})

    def test_only_exact_empty_derived_sidecar_may_be_replaced(self):
        path = self.path / m.SIDECAR; path.parent.mkdir(parents=True); path.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'only empty'): self.root.write(m.SIDECAR, b'new')
        self.assertEqual(path.read_bytes(), b'wrong')
        path.write_bytes(EMPTY); self.root.write(m.SIDECAR, b'new')
        self.assertEqual(self.root.read(m.SIDECAR, self.root.files[m.SIDECAR])[0], b'new')
        with self.assertRaises(ValueError): self.root.write(m.SIDECAR, b'twice')
        with self.assertRaises(ValueError): self.root.write('compiler/forbidden', b'never')

    def test_aliases_hardlinks_and_existing_files_refuse(self):
        name = m.PREFIXES[0] + 'public'; self.root.write(name, b'unchanged')
        with self.assertRaises(FileExistsError): self.root.write(name, b'overwrite')
        self.assertEqual((self.path / name).read_bytes(), b'unchanged')
        target = self.path / name; os.link(target, target.with_name('hardlink'))
        with self.assertRaises(ValueError): self.root.read(name)
        target.with_name('hardlink').unlink(); target.with_name('alias').symlink_to(target)
        with self.assertRaises(OSError): self.root.read(str(Path(name).with_name('alias')))
        (self.path / 'dir-alias').symlink_to(target.parent, target_is_directory=True)
        with self.assertRaises(OSError): self.root.read('dir-alias/public')

    def test_held_parent_rebind_refuses(self):
        (self.path / 'one/two').mkdir(parents=True)
        parent, leaf, chain, opened = self.root.parent('one/two/file')
        try:
            (self.path / 'one').rename(self.path / 'saved'); (self.path / 'one/two').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, 'ancestor/final parent rebound'): self.root.check_parent(chain)
        finally:
            for fd in reversed(opened): os.close(fd)

    def test_byte_equal_produced_inode_replacement_refuses(self):
        name = m.PREFIXES[0] + 'public'; self.root.write(name, b'same')
        path = self.path / name; path.unlink(); path.write_bytes(b'same'); path.chmod(0o444)
        with self.assertRaisesRegex(ValueError, 'produced inode/state'): self.root.read(name, self.root.files[name])

    def test_tar_requires_exact_ordinary_roster_and_mode(self):
        def check(entries):
            stream = io.BytesIO()
            with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as tar:
                for name, kind, mode, body in entries:
                    info = tarfile.TarInfo(name); info.type = kind; info.mode = mode
                    info.size = len(body) if kind == tarfile.REGTYPE else 0
                    tar.addfile(info, io.BytesIO(body) if kind == tarfile.REGTYPE else None)
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode='r:') as tar: return m.members(tar, {'one': {'bytes': 1}})
        regular = ('one', tarfile.REGTYPE, 0o444, b'x')
        self.assertEqual(set(check([regular])), {'one'})
        for entries in ([], [regular, regular], [('other', tarfile.REGTYPE, 0o444, b'x')],
                        [('one', tarfile.SYMTYPE, 0o444, b'')], [('one', tarfile.REGTYPE, 0o644, b'x')],
                        [('one', tarfile.REGTYPE, 0o444, b'xx')]):
            with self.subTest(entries=entries), self.assertRaises(ValueError): check(entries)


    def test_main_authenticated_hash_rewinds_before_real_gzip_import(self):
        data = {
            m.PREFIXES[0] + 'outputs/public.rs': (b'raw', 'raw'),
            m.PREFIXES[1] + 'public.json': (b'{}', 'retainedMetadata'),
            m.PREFIXES[2] + 'example/lib.rs': (b'golden', 'formattedRust'),
            m.SIDECAR: (b'admitted-data', 'candidateAfterimage'),
        }
        index = (json.dumps(dict(schema='compact-current-emission-payload-index/v1', rows=[
            dict(path=name, bytes=len(body), sha256=m.digest(body), role=role)
            for name, (body, role) in sorted(data.items())]), sort_keys=True, indent=2) + '\n').encode()
        packed = io.BytesIO()
        with gzip.GzipFile(filename='', mode='wb', fileobj=packed, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.USTAR_FORMAT) as tar:
                for name, body in [('payload-index.json', index), *[(name, body) for name, (body, _) in sorted(data.items())]]:
                    info = tarfile.TarInfo(name); info.mode = 0o444; info.mtime = 0
                    info.uid = info.gid = 0; info.uname = info.gname = ''; info.size = len(body)
                    tar.addfile(info, io.BytesIO(body))
        archive = self.path / 'owned-public.tar.gz'; archive.write_bytes(packed.getvalue())
        sidecar = self.path / m.SIDECAR; sidecar.parent.mkdir(parents=True); sidecar.write_bytes(EMPTY)
        captured = io.StringIO(); total = sum(len(body) for body, _ in data.values())
        counts = dict(retainedMetadata=1, raw=1, formattedRust=1, programGolden=0, candidateAfterimage=1)
        argv = ['current_emission_payload.py', '--root', str(self.path), '--archive', str(archive),
                '--archive-sha256', m.digest(packed.getvalue())]
        # Only finite fixture constants and CLI argv change. Hashing, seek, gzip,
        # tar/member/body checks, writes, named seals and final namespace are real.
        with patch.multiple(m, INDEX_SHA256=m.digest(index), ROW_COUNT=4, INDEX_BYTES=len(index),
                            COUNTS=counts, TOTAL_BYTES=total, FREE_FLOOR=0), patch.object(sys, 'argv', argv), \
                contextlib.redirect_stdout(captured):
            self.assertEqual(m.main(), 0)
        result = json.loads(captured.getvalue())
        self.assertEqual(result['files'], 4); self.assertEqual(result['bodyBytes'], total)
        self.assertEqual(result['indexSHA256'], m.digest(index))
        self.assertFalse(result['qualified']); self.assertFalse(result['stagingAdmissionIssued'])
        self.assertFalse(result['compilerExecuted'])
        for name, (body, _) in data.items():
            self.assertEqual((self.path / name).read_bytes(), body)
            self.assertEqual(stat.S_IMODE((self.path / name).stat().st_mode), 0o444)


    def test_host_disk_reserve_refuses_below_floor_and_allows_real_import(self):
        data = {
            m.PREFIXES[0] + 'outputs/public.rs': (b'raw', 'raw'),
            m.PREFIXES[1] + 'public.json': (b'{}', 'retainedMetadata'),
            m.PREFIXES[2] + 'example/lib.rs': (b'golden', 'formattedRust'),
            m.SIDECAR: (b'admitted-data', 'candidateAfterimage'),
        }
        index = (json.dumps(dict(schema='compact-current-emission-payload-index/v1', rows=[
            dict(path=name, bytes=len(body), sha256=m.digest(body), role=role)
            for name, (body, role) in sorted(data.items())]), sort_keys=True, indent=2) + '\n').encode()
        packed = io.BytesIO()
        with gzip.GzipFile(filename='', mode='wb', fileobj=packed, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.USTAR_FORMAT) as tar:
                for name, body in [('payload-index.json', index), *[(name, body) for name, (body, _) in sorted(data.items())]]:
                    info = tarfile.TarInfo(name); info.mode = 0o444; info.mtime = 0
                    info.uid = info.gid = 0; info.uname = info.gname = ''; info.size = len(body)
                    tar.addfile(info, io.BytesIO(body))
        archive = self.path / 'owned-budget-control.tar.gz'; archive.write_bytes(packed.getvalue())
        total = sum(len(body) for body, _ in data.values())
        counts = dict(retainedMetadata=1, raw=1, formattedRust=1, programGolden=0, candidateAfterimage=1)
        usage_type = type(m.shutil.disk_usage(self.path))
        # Load the actual Source under each platform. FREE_FLOOR is never patched.
        for host, reserve in (('linux', 2 * 1024**3), ('darwin', 50 * 1024**3)):
            with self.subTest(host=host):
                loaded_spec = importlib.util.spec_from_file_location('payload_budget_' + host,
                    Path(__file__).with_name('current_emission_payload.py'))
                loaded = importlib.util.module_from_spec(loaded_spec)
                with patch.object(sys, 'platform', host): loaded_spec.loader.exec_module(loaded)
                root = self.path / host; root.mkdir(); sidecar = root / loaded.SIDECAR
                sidecar.parent.mkdir(parents=True); sidecar.write_bytes(EMPTY)
                argv = ['current_emission_payload.py', '--root', str(root), '--archive', str(archive),
                        '--archive-sha256', loaded.digest(packed.getvalue())]
                fixture = dict(INDEX_SHA256=loaded.digest(index), ROW_COUNT=4, INDEX_BYTES=len(index),
                               COUNTS=counts, TOTAL_BYTES=total)
                required = reserve + total
                below = usage_type(total=required + 1024, used=1025, free=required - 1)
                enough = usage_type(total=required + 1024, used=1024, free=required)
                with patch.multiple(loaded, **fixture), patch.object(sys, 'argv', argv):
                    # Only the disk query is simulated. Real main must refuse
                    # before touching data at one byte below the host reserve.
                    with patch.object(loaded.shutil, 'disk_usage', return_value=below), \
                            self.assertRaisesRegex(ValueError, 'payload disk floor'):
                        loaded.main()
                    self.assertEqual(sidecar.read_bytes(), EMPTY)
                    self.assertTrue(all(not (root / prefix).exists() for prefix in loaded.PREFIXES))
                    captured = io.StringIO()
                    with patch.object(loaded.shutil, 'disk_usage', return_value=enough), \
                            contextlib.redirect_stdout(captured):
                        self.assertEqual(loaded.main(), 0)
                receipt = json.loads(captured.getvalue())
                self.assertEqual(receipt['files'], 4); self.assertFalse(receipt['qualified'])
                self.assertFalse(receipt['stagingAdmissionIssued']); self.assertFalse(receipt['compilerExecuted'])
                for name, (body, _) in data.items():
                    self.assertEqual((root / name).read_bytes(), body)
                    self.assertEqual(stat.S_IMODE((root / name).stat().st_mode), 0o444)


if __name__ == '__main__':
    unittest.main()
