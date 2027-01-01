#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Exercise the actual copied completed ZIP parser without a service call."""

import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import tempfile
from types import SimpleNamespace
import unittest
import zipfile

CALLER = Path(__file__).with_name('authorize_native_vector_pr841.py')


class ArchiveInputsTests(unittest.TestCase):
    def test_exact_completed_member_and_wrong_digest_refusal(self):
        source = CALLER.read_text()
        node = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'archive_inputs')
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_uid, s.st_gid, s.st_mode,
                           s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        def need(ok, message):
            if not ok:
                raise ValueError(message)
        namespace = dict(os=os, stat=stat, struct=struct, zipfile=zipfile,
            hashlib=hashlib, rel=lambda value: value, need=need,
            obj=json.loads, META=4*1024**2, ZIP_BYTES=2*1024**3,
            EXPANDED=8*1024**3, MEMBER_BYTES=2*1024**3,
            ZIP_INDEX=32*1024**2, MAX_MEMBERS=50000,
            previous=SimpleNamespace(payload=SimpleNamespace(stamp=stamp)))
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(CALLER), 'exec'),
             namespace)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            archive = root/'native.zip'
            context = dict(run_id='7', run_attempt='1', source_sha='a'*40)
            member = 'pr841-native-bootstrap-7-1/authority/native-job-inputs.json'
            with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as bundle:
                info = zipfile.ZipInfo(member)
                info.external_attr = (stat.S_IFREG | 0o444) << 16
                bundle.writestr(info, json.dumps({'schema': 'finite-pr841-vector-native-job-inputs/v1'}))
                transfer_info = zipfile.ZipInfo(
                    'pr841-native-bootstrap-7-1/authority/source430-transfer.json')
                transfer_info.external_attr = (stat.S_IFREG | 0o444) << 16
                bundle.writestr(transfer_info, b'{"schema":"transfer"}')
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            metadata = dict(id=99, name='vector-native-pr841-7-1-'+'a'*40,
                expired=False, workflow_run={'id': 7},
                size_in_bytes=archive.stat().st_size, digest='sha256:'+digest)
            def invoke(meta):
                holder = SimpleNamespace(
                    parent=lambda name: (os.open(root, os.O_RDONLY|os.O_DIRECTORY),
                                         name, (), []),
                    check_parent=lambda chain: None)
                session = SimpleNamespace(root=holder, bulk=[], check=lambda: None)
                try:
                    return namespace['archive_inputs'](session, archive.name,
                                                       meta, context)
                finally:
                    for fd, opened, parent, leaf, chain, state in session.bulk:
                        os.close(fd)
            inputs, evidence, transfer = invoke(metadata)
            self.assertEqual(inputs['schema'], 'finite-pr841-vector-native-job-inputs/v1')
            self.assertEqual(evidence['sha256'], digest)
            self.assertEqual(transfer, b'{"schema":"transfer"}')
            with self.assertRaisesRegex(ValueError, 'artifact digest differs'):
                invoke(dict(metadata, digest='sha256:'+'0'*64))
            with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as bundle:
                info = zipfile.ZipInfo(member)
                info.external_attr = (stat.S_IFREG | 0o444) << 16
                bundle.writestr(info, b'{}')
            missing = dict(metadata, size_in_bytes=archive.stat().st_size,
                           digest='sha256:'+hashlib.sha256(archive.read_bytes()).hexdigest())
            with self.assertRaisesRegex(ValueError, 'transfer members missing'):
                invoke(missing)


if __name__ == '__main__':
    unittest.main()
