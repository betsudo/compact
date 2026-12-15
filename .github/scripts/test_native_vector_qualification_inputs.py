# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Unqualified metadata-writer controls, never a native-positive fixture."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('handoff', Path(__file__).with_name('native_vector_qualification_inputs.py'))
handoff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handoff)


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='vector-handoff-unit-')
        self.root = Path(self.temporary.name).resolve()
        code = self.root / 'tools/compact-rust-backend/current_vector_qualification.py'
        code.parent.mkdir(parents=True)
        shutil.copyfile(REPO / 'tools/compact-rust-backend/current_vector_qualification.py', code)
        self.folder = self.root / 'target/current-vector-qualification/unit'
        self.folder.mkdir(parents=True)
        self.context = dict(repository='UNIT/fixture', source_sha='1' * 40, system='x86_64-linux',
                            run_id='1', run_attempt='1', producer_attempt='1', artifact_id='1')
        self.context_pin = self.put('context.json', self.context)
        self.capture = dict(schema='compact-current-emission-ci-source/v2', UNIT_ONLY=True,
                            context=self.context, compilerSource=[dict(path='compiler/unit-%02d.ss' % i,
                            bytes=0, sha256=hashlib.sha256(b'').hexdigest()) for i in range(69)])
        self.roles = {name: self.put(name + '.json', {'UNIT_ONLY': name}) for name in
                      ('closureManifest', 'importReceipt', 'sourceReproduction', 'historicalSource69', 'recipe')}
        self.roles['sourceCapture'] = self.put('capture.json', self.capture)
        self.roles['closureArchive'] = self.put('archive.body', b'UNIT_NOT_A_NAR')

    def tearDown(self):
        self.temporary.cleanup()

    def put(self, name, value):
        raw = value if isinstance(value, bytes) else (json.dumps(value) + '\n').encode()
        path = self.folder / name
        path.write_bytes(raw)
        return dict(path=path.relative_to(self.root).as_posix(), bytes=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(), mode='100644')

    def invoke(self, kind='producer', roles=None, output=None):
        role_pin = self.put('roles.json', self.roles if roles is None else roles)
        return handoff.main([kind, '--root', str(self.root), '--context', str(self.root / self.context_pin['path']),
            '--context-sha256', self.context_pin['sha256'], '--roles', str(self.root / role_pin['path']),
            '--roles-sha256', role_pin['sha256'], '--output', str(output or self.folder / 'request.json')])

    def test_unit_request_is_only_unqualified_input_not_issuer_or_native_proof(self):
        q, _ = handoff.load_validator(self.root)
        evidence = q.Evidence(self.root)
        # Exercise only the pure metadata writer here: no fake startup reserve
        # is needed on small test tmpfs. The production CLI keeps its real floor.
        value = handoff.request('producer', self.roles, self.context, evidence, q)
        q.write_packet(value, self.folder / 'request.json'); evidence.final()
        self.assertEqual(set(value), {'context', 'source69SHA256', 'materials'})
        self.assertNotIn('qualified', value)
        self.assertNotIn('rootGO', value)
        self.assertEqual((self.folder / 'request.json').stat().st_mode & 0o777, 0o444)
        # Deliberately incomplete UNIT materials cannot become an issued record.
        self.assertTrue(self.capture['UNIT_ONLY'])

    def test_missing_role_refuses_before_output(self):
        roles = dict(self.roles); del roles['sourceCapture']
        with self.assertRaises(ValueError): self.invoke(roles=roles)
        self.assertFalse((self.folder / 'request.json').exists())

    def test_null_material_refuses(self):
        roles = dict(self.roles, recipe=None)
        with self.assertRaises(ValueError): self.invoke(roles=roles)

    def test_wrong_capture_context_refuses(self):
        capture = copy.deepcopy(self.capture); capture['context']['run_id'] = '2'
        self.roles['sourceCapture'] = self.put('capture.json', capture)
        with self.assertRaises(ValueError): self.invoke()

    def test_duplicate_compiler_source_refuses(self):
        capture = copy.deepcopy(self.capture); capture['compilerSource'][-1] = capture['compilerSource'][0]
        self.roles['sourceCapture'] = self.put('capture.json', capture)
        with self.assertRaises(ValueError): self.invoke()

    def test_wrong_body_pin_refuses(self):
        self.roles['recipe']['sha256'] = '0' * 64
        with self.assertRaises(ValueError): self.invoke()

    def test_alias_or_hardlink_input_refuses(self):
        path = self.root / self.roles['recipe']['path']
        backup = path.with_suffix('.original'); path.rename(backup); path.symlink_to(backup)
        with self.assertRaises(ValueError): self.invoke()
        path.unlink(); os.link(backup, path)
        with self.assertRaises(ValueError): self.invoke()

    def test_duplicate_json_field_refuses(self):
        raw = b'{"recipe":null,"recipe":null}'
        pin = self.put('roles.json', raw)
        with self.assertRaises(ValueError):
            handoff.main(['producer', '--root', str(self.root), '--context', str(self.root / self.context_pin['path']),
                '--context-sha256', self.context_pin['sha256'], '--roles', str(self.root / pin['path']),
                '--roles-sha256', pin['sha256'], '--output', str(self.folder / 'request.json')])

    def test_existing_or_outside_output_refuses(self):
        existing = self.folder / 'existing.json'; existing.write_bytes(b'preserve')
        with self.assertRaises(ValueError): self.invoke(output=existing)
        self.assertEqual(existing.read_bytes(), b'preserve')
        with self.assertRaises(ValueError): self.invoke(output=self.root / 'tracked.json')
        self.assertFalse((self.root / 'tracked.json').exists())
        with patch.object(handoff.shutil, 'disk_usage', return_value=type('Usage', (), {'free': 30 * 1024**3 - 1})()):
            with self.assertRaisesRegex(ValueError, '30GiB'): self.invoke()
        self.assertFalse((self.folder / 'request.json').exists())

    def test_partial_original_owner_cannot_form_legacy_request(self):
        q, _ = handoff.load_validator(self.root)
        producer = dict(schema=q.SCHEMAS['producer'], qualified=False, scope=q.SCOPES['producer'],
            context=self.context, source69SHA256='2' * 64, materials=self.roles)
        roles = dict(producer=self.put('producer.json', producer), owners={
            'product': self.put('product.json', dict(UNIT_ONLY=True, status='legacy_ast_passed', head=self.context['source_sha'])),
            'literal': self.put('literal.json', dict(UNIT_ONLY=True, status='failed', head=self.context['source_sha']))},
            workflow={name: self.put(name + '-service.json', {'UNIT_ONLY': True}) for name in ('source', 'run', 'jobs', 'inputs')})
        with self.assertRaises(ValueError): self.invoke('legacy', roles)

    def test_already_qualified_input_cannot_be_relabelled_into_pair(self):
        q, _ = handoff.load_validator(self.root)
        producer = dict(schema=q.SCHEMAS['producer'], qualified=True, scope=q.SCOPES['producer'],
            context=self.context, source69SHA256='2' * 64, materials=self.roles)
        roles = dict(producer=self.put('producer.json', producer), nativeLegacy=self.put('legacy.json', {}))
        with self.assertRaises(ValueError): self.invoke('pair', roles)

    def test_validator_body_is_pinned_before_execution_and_help_is_direct(self):
        path = self.root / 'tools/compact-rust-backend/current_vector_qualification.py'
        path.write_bytes(path.read_bytes().replace(b'import argparse', b'print("NOLOAD")', 1))
        with self.assertRaises(ValueError): self.invoke()
        result = subprocess.run([sys.executable, '-B', handoff.__file__, '--help'], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertIn(b'producer,legacy,pair', result.stdout)


if __name__ == '__main__':
    unittest.main()
