#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Source and refusal controls; no new signed subject or native issuance exists."""

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import source430_pr841_reader as current


def body_pin(name, raw):
    return dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class Pr841ReaderSource(unittest.TestCase):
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
                         context=dict(source_sha='0'*40))
        snapshot = SimpleNamespace(barrier=lambda: None)
        with mock.patch.object(current.bridge, 'readable75_rows', return_value=rows), \
             mock.patch.object(current.bridge, 'Readable75Snapshot', return_value=snapshot), \
             mock.patch.object(current.bridge, 'pin_bytes', return_value=b'readable Rust'), \
             mock.patch.object(current, 'pin', return_value=b'unit'):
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
