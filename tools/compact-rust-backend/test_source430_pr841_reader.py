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

"""Source and refusal controls; no new signed subject or native issuance exists."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

# The reader's transport peer lives beside the native CI entry scripts.
# Resolve that peer for this standalone unit module without changing the
# isolated subprocess used by the old-checker import refusal below.
SCRIPTS = Path(__file__).resolve().parents[2] / '.github/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import source430_pr841_reader as current
from fixture_output_audit import FixtureOutputAudit


def body_pin(name, raw):
    return dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class Pr841ReaderSource(unittest.TestCase):
    def test_signed_system_tool_paths_and_physical_seals(self):
        paths = {name: '/usr/bin/' + name for name in ('git', 'gpg', 'gpgv')}
        subject = {'systemTools': paths}
        seals = {name: dict(path=path, sha256='a' * 64,
                            seal=[1, 2, 3], trust='ROOT_OWNED_LITERAL_SYSTEM_TOOL')
                 for name, path in paths.items()}
        delegated = SimpleNamespace(TOOLS=paths, tools=lambda: seals)
        before = current.system_tools_contract(subject, delegated)
        self.assertEqual(current.system_tools_contract(subject, delegated, before), seals)
        with self.assertRaisesRegex(ValueError, 'signed PR841 system'):
            current.system_tools_contract({'systemTools': dict(paths, git='/tmp/git')}, delegated)
        with self.assertRaisesRegex(ValueError, 'physical system tool paths'):
            current.system_tools_contract(subject, SimpleNamespace(
                TOOLS=paths, tools=lambda: dict(seals, git=dict(seals['git'], path='/tmp/git'))))
        with self.assertRaisesRegex(ValueError, 'physical system tool paths'):
            current.system_tools_contract(subject, SimpleNamespace(
                TOOLS=paths, tools=lambda: dict(seals, extra=dict(seals['git']))))
        with self.assertRaisesRegex(ValueError, 'changed after verification'):
            current.system_tools_contract(subject, SimpleNamespace(
                TOOLS=paths, tools=lambda: dict(seals, git=dict(seals['git'], seal=[1, 2, 4]))), before)

    def test_retained_readable75_and_source430_75_67_roles_match(self):
        root = Path(__file__).resolve().parents[2]
        readable = current.bridge.readable75_rows(root)
        sidecar = json.loads((root / current.historical430.SIDECAR).read_bytes())['entries']
        self.assertEqual(len(readable), len(sidecar), 75)
        self.assertEqual(sum(len(row['programs']) for row in sidecar), 67)
        for ordinal, (left, right) in enumerate(zip(readable, sidecar)):
            with self.subTest(ordinal=ordinal):
                self.assertEqual(left['ordinal'], right['ordinal'])
                self.assertEqual(left['historicalRust'], right['rust'])
                self.assertEqual(left['programs'], right['programs'])
        assembled = Path(os.environ.get('COMPACT_SOURCE430_ASSEMBLED_ROOT',
            '/Users/ysh/.codex/local-evidence/ledger9-exported-map-lookup-20261126/'
            'ledger9-source430-unarmed-assembly-offline-20261214-v1/assembled'))
        if (assembled / sidecar[42]['rust']['path']).is_file():
            actual = current.pin(assembled, sidecar[42]['rust'])
            self.assertEqual(len(actual), 38284)

    def test_pr841_audit_output_waits_for_signed_reader_admission(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve(strict=True)
            output = root / 'pr841-output'
            with FixtureOutputAudit(output, root, update=False,
                                    defer_create=True) as audit:
                self.assertFalse(output.exists())
                audit.finish(1, checked=0, failures=['missing signed input'])
            self.assertFalse(output.exists())
            with FixtureOutputAudit(output, root, update=False,
                                    defer_create=True) as audit:
                audit.activate()
                self.assertTrue(output.is_dir())
                audit.finish(0, checked=75, failures=[])
            self.assertTrue((output / 'run.json').is_file())
            old = root / 'historical-output'
            with FixtureOutputAudit(old, root, update=False) as audit:
                self.assertTrue(old.is_dir())
                audit.finish(0, checked=0, failures=[])
            self.assertTrue((old / 'run.json').is_file())

    def test_old_checker_import_does_not_load_pr841_or_change_module_path(self):
        tools = Path(__file__).resolve().parent
        env = dict(os.environ, PYTHONPATH=str(tools))
        code = ('import check_fixture_outputs,sys; '
                'assert "source430_pr841_reader" not in sys.modules; '
                'assert not any(p.endswith("/.github/scripts") for p in sys.path)')
        result = subprocess.run([sys.executable, '-B', '-c', code],
                                env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_real_eighty_four_megabyte_archive_streams_with_exact_pin(self):
        root = Path(os.environ.get('COMPACT_SOURCE430_STATIC_ARCHIVE_ROOT',
            '/Users/ysh/.codex/local-evidence/ledger9-exported-map-lookup-20261126/'
            'ledger9-source430-static-transport-offline-20261214-v1'))
        if not (root / 'source430-static.tar.gz').is_file():
            self.skipTest('retained fixed static transport unavailable')
        value = current.bulk_static_archive(root)
        self.assertEqual(value['bytes'], 84456454)
        self.assertEqual(value['sha256'],
            'b6dd3cf95c691910324331682bd0640cc4c0446a70c491edb1d244d365bb6b14')
        changed = dict(current.render.STATIC_TRANSPORT)
        changed['staticArchive'] = dict(value, sha256='0' * 64)
        with mock.patch.object(current.render, 'STATIC_TRANSPORT', changed):
            with self.assertRaises(ValueError):
                current.bulk_static_archive(root)
        assembled = Path(os.environ.get('COMPACT_SOURCE430_ASSEMBLED_ROOT',
            '/Users/ysh/.codex/local-evidence/ledger9-exported-map-lookup-20261126/'
            'ledger9-source430-unarmed-assembly-offline-20261214-v1/assembled'))
        name = ('tools/compact-rust-backend/tests/current-emission-corpus-source430/'
                'evidence/archived239.zip')
        if not (assembled / name).is_file():
            self.skipTest('retained installed archived239 role unavailable')
        _, rows = current.transport.index_rows(
            (root / 'source430-static-index.json').read_bytes())
        archive = rows[name]
        self.assertEqual(archive['bytes'], 69945406)
        self.assertIsNone(current.static_role(assembled, archive))
        with self.assertRaises(ValueError):
            current.static_role(assembled, dict(archive, sha256='0'*64))

    def test_seventy_five_original_rows_and_sixty_seven_programs_are_required(self):
        root = Path('/unit-pr841-reader')
        old_rust = b'historical Rust'
        old_program = b'historical Program'
        rows = []
        historical = {}
        for ordinal in range(75):
            source = 'source-%02d.compact' % ordinal
            programs = ([body_pin('goldens/%02d/program-0.json' % ordinal,
                                  old_program)] if ordinal < 67 else [])
            rows.append(dict(ordinal=ordinal, original=source,
                             historicalRust=body_pin('historical/%02d.rs' % ordinal,
                                                     old_rust),
                             readableRust=body_pin('readable/%02d.rs' % ordinal,
                                                   b'readable Rust'),
                             programs=programs))
            historical[root / source] = ordinal
        def expected(ordinal):
            return old_rust, ({'program-0.json': old_program}
                              if ordinal < 67 else {})
        base = SimpleNamespace(expected_outputs=expected,
                               unchanged=lambda ordinal: None,
                               finish_batch=lambda bindings: None)
        authority = dict(states=(),
                         expected=dict(pins={name: body_pin(name, b'unit')
                                             for name in current.FUTURE}),
                         inputs_root=root, caller_receipt_root=root,
                         caller_receipt_pin=body_pin('receipt.json', b'unit'),
                         context=dict(source_sha='0'*40),
                         static_original=dict(
                             originalRust75={row['ordinal']: row['historicalRust']
                                             for row in rows},
                             originalProgramsByOrdinal={row['ordinal']: row['programs']
                                                        for row in rows}))
        snapshot = SimpleNamespace(barrier=lambda: None)
        with mock.patch.object(current.bridge, 'readable75_rows', return_value=rows), \
             mock.patch.object(current.bridge, 'Readable75Snapshot', return_value=snapshot), \
             mock.patch.object(current.bridge, 'pin_bytes', return_value=b'readable Rust'), \
             mock.patch.object(current, 'pin', side_effect=lambda root, value:
                 old_rust if value['path']=='historical/42.rs' else b'unit'):
            reader = current.Reader(root, base, historical, authority)
            self.assertEqual(len(reader.wrapped), 75)
            self.assertEqual(sum(len(row['programs']) for row in rows), 67)
            binding = reader.wrapped[root / 'source-00.compact']
            self.assertEqual(reader.expected_outputs(binding),
                             (b'readable Rust', {'program-0.json': old_program}))
            with mock.patch.object(current, 'candidate', return_value=authority) as final:
                reader.finish_batch(reader.wrapped)
                final.assert_called_once()
        rows[1]['programs'][0]['sha256'] = '0' * 64
        with mock.patch.object(current.bridge, 'readable75_rows', return_value=rows), \
             mock.patch.object(current.bridge, 'Readable75Snapshot', return_value=snapshot):
            with self.assertRaisesRegex(ValueError, 'historical Program67'):
                current.Reader(root, base, historical, authority)

    def test_missing_independent_receipt_refuses_before_static_or_history(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            for name in ('repo', 'inputs', 'receipt'):
                (path / name).mkdir()
            with mock.patch.object(current, 'signed_subject') as signature, \
                 mock.patch.object(current.bridge, 'build_projection') as history:
                with self.assertRaises((ValueError, OSError)):
                    current.candidate(path / 'repo', path / 'inputs',
                        path / 'receipt', body_pin('caller-receipt.json', b'absent'),
                        admission_sha256='0'*64, reproduction_sha256='0'*64,
                        map_sha256='0'*64,
                        compiler_import_context=dict(source_sha='0'*40))
                signature.assert_not_called()
                history.assert_not_called()

    def test_public_cli_requires_explicit_pr841_readable_and_external_roles(self):
        entry = Path(__file__).with_name('check_fixture_outputs.py')
        for args in (
            ['--current-emission-schema', 'corpus-pr841-runtime120-v1'],
            ['--current-emission-schema', 'corpus-pr841-runtime120-v1',
             '--current-readable75', '--fixture-source', 'current',
             '--current-emission-admission', current.FUTURE[0],
             '--current-emission-admission-sha256', '0'*64,
             '--current-emission-v2-map', current.FUTURE[6],
             '--current-emission-v2-map-sha256', '0'*64,
             '--current-emission-reproduction-admission', current.FUTURE[1],
             '--current-emission-reproduction-admission-sha256', '0'*64,
             '--current-emission-compiler-import-context', '{}'],
        ):
            result = subprocess.run([sys.executable, str(entry), *args],
                                    capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('error:', result.stderr)
        legacy = subprocess.run([sys.executable, str(entry),
            '--current-emission-schema', 'corpus-pr831-cohort-v2'],
            capture_output=True, text=True, timeout=10)
        self.assertNotEqual(legacy.returncode, 0)
        self.assertIn('explicit complete current-readable75', legacy.stderr)
        complete = [
            '--current-emission-schema', 'corpus-pr841-runtime120-v1',
            '--current-readable75', '--fixture-source', 'current',
            '--current-emission-admission', current.FUTURE[0],
            '--current-emission-admission-sha256', '0'*64,
            '--current-emission-v2-map', current.FUTURE[6],
            '--current-emission-v2-map-sha256', '0'*64,
            '--current-emission-reproduction-admission', current.FUTURE[1],
            '--current-emission-reproduction-admission-sha256', '0'*64,
            '--current-emission-compiler-import-context', '{}',
            '--current-emission-source430-inputs-root', '/tmp/inputs',
            '--current-emission-caller-receipt-root', '/tmp/caller',
            '--current-emission-caller-receipt-path', 'caller-receipt.json',
            '--current-emission-caller-receipt-sha256', '0'*64,
            '--current-emission-consumer-evidence-root', '/tmp/consumer',
        ]
        direct = subprocess.run([sys.executable, str(entry), *complete],
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(direct.returncode, 0)
        self.assertIn('closed native Linux x86 entry', direct.stderr)


if __name__ == '__main__':
    unittest.main()
