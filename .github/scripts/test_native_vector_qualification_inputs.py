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

# The successor cohort is a sealed historical fixture. The live Scheme source
# roster advances when the compiler changes; these are the three pre-#839 rows.
COHORT_SOURCE_ROWS = {
    'compiler/circuit-passes.ss': (216013, 'aeb9185485f26983ee1f5c00aab16a59c43e27d8661e0b2e49402bb6411e3111'),
    'compiler/contract-entry-point.ss': (2356, '2c73b4a2656106e9fa16594ad290d04099f92d1ebf8918b45ba1ab374d484899'),
    'compiler/rust-ir-passes.ss': (300290, '534ac91df138deb28889e462e2e975ad0021f4b4abc866d117b998f2872bb764'),
}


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

    def invoke(self, kind='producer', roles=None, output=None, extra=()):
        role_pin = self.put('roles.json', self.roles if roles is None else roles)
        return handoff.main([kind, '--root', str(self.root), '--context', str(self.root / self.context_pin['path']),
            '--context-sha256', self.context_pin['sha256'], '--roles', str(self.root / role_pin['path']),
            '--roles-sha256', role_pin['sha256'], '--output', str(output or self.folder / 'request.json'), *extra])

    def cohort(self, q, current=True):
        value = json.loads((REPO / '.github/vector-native-pr831-v1/cohort-context.json').read_bytes())
        if not current:
            value.update(schema='fixed-pr831-cohort-context/v1', currentCompilerSource69=q.PR831_SOURCE69,
                predecessorCompilerSource69='d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f',
                currentReadableRaw=q.PR831_RAW, currentRefusalTable=q.PR831_REFUSAL)
            for name in q.CURRENT_EXTRA: del value[name]
            for name, (size, sha) in q.PR831_DATA.items():
                value[name] = dict(value[name], bytes=size, sha256=sha)
        return q.cohort_shape(value)

    def source_capture(self, current=True, live=False):
        rows = json.loads((REPO / '.github/scheme-ci/current.json').read_bytes())['source69']
        rows = sorted(({k: row[k] for k in ('path', 'bytes', 'sha256')} for row in rows), key=lambda row: row['path'])
        if not live:
            for row in rows:
                if row['path'] in COHORT_SOURCE_ROWS:
                    row['bytes'], row['sha256'] = COHORT_SOURCE_ROWS[row['path']]
        if not current:
            bridge = json.loads((REPO / 'tools/compact-rust-backend/tests/current-readable-raw-v2/manifest.json').read_bytes())
            previous = bridge['compilerContextBridge']['replace'][0]['previous']
            rows = [{k: previous[k] for k in ('path', 'bytes', 'sha256')} if row['path'] == previous['path'] else row for row in rows]
        if not live:
            q, _ = handoff.load_validator(self.root)
            expected = q.CURRENT_SOURCE69 if current else q.PR831_SOURCE69
            self.assertEqual(q.digest(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()), expected)
        capture = dict(self.capture, compilerSource=rows)
        self.roles['sourceCapture'] = self.put('capture.json', capture)

    def test_live_compiler_epoch_refuses_sealed_successor_cohort(self):
        q, _ = handoff.load_validator(self.root)
        self.source_capture(live=True)
        with self.assertRaisesRegex(ValueError, 'source epoch differs'):
            handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q,
                fixed_profile=q.PR831_PROFILE, cohort=self.cohort(q))

    def unqualified_pair(self, q, epoch):
        # Unit metadata only: these rows do not authenticate owners or service results.
        producer = dict(schema=q.SCHEMAS['producer'], qualified=False, scope=q.SCOPES['producer'],
            context=self.context, source69SHA256=epoch, materials=self.roles)
        producer_pin = self.put('producer.json', producer)
        roles = dict(producer=producer_pin, owners={name: self.put(name+'.json', dict(
            UNIT_ONLY=True, status='legacy_ast_passed', head=self.context['source_sha'])) for name in ('product', 'literal')},
            workflow={name: self.put(name+'-service.json', {'UNIT_ONLY': True}) for name in ('source', 'run', 'jobs', 'inputs')})
        legacy = dict(schema=q.SCHEMAS['native-legacy'], qualified=False, scope=q.SCOPES['native-legacy'],
            context=self.context, source69SHA256=epoch, **roles)
        return roles, dict(producer=producer_pin, nativeLegacy=self.put('legacy.json', legacy))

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

    def test_explicit_current_cohort_producer_metadata_keeps_unqualified_wire_shape(self):
        q, _ = handoff.load_validator(self.root); self.source_capture()
        evidence = q.Evidence(self.root)
        value = handoff.request('producer', self.roles, self.context, evidence, q,
            fixed_profile=q.PR831_PROFILE, cohort=self.cohort(q))
        evidence.final()
        self.assertEqual(value['source69SHA256'], q.CURRENT_SOURCE69)
        self.assertEqual(set(value), {'context', 'source69SHA256', 'materials'})
        self.assertNotIn('qualified', value); self.assertNotIn('rootGO', value)

    def test_explicit_current_legacy_and_pair_are_only_unqualified_requests(self):
        q, _ = handoff.load_validator(self.root)
        roles, pair = self.unqualified_pair(q, q.CURRENT_SOURCE69)
        evidence = q.Evidence(self.root)
        value = handoff.request('legacy', roles, self.context, evidence, q,
            fixed_profile=q.PR831_PROFILE, cohort=self.cohort(q))
        self.assertEqual(value['source69SHA256'], q.CURRENT_SOURCE69)
        self.assertNotIn('qualified', value); self.assertNotIn('rootGO', value)
        self.assertEqual(handoff.request('pair', pair, self.context, evidence, q,
            fixed_profile=q.PR831_PROFILE, cohort=self.cohort(q)), pair)
        evidence.final()

    def test_absent_cohort_keeps_historical_successor_and_d2_defaults(self):
        q, _ = handoff.load_validator(self.root)
        self.source_capture(current=False)
        self.assertEqual(handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q,
            fixed_profile=q.PR831_PROFILE)['source69SHA256'], q.PR831_SOURCE69)
        self.assertEqual(handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q,
            fixed_profile=q.PR831_PROFILE, cohort=self.cohort(q, current=False))['source69SHA256'], q.PR831_SOURCE69)
        self.source_capture()
        self.assertEqual(handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q)['source69SHA256'], q.CURRENT_SOURCE69)
        with self.assertRaisesRegex(ValueError, 'source epoch differs'):
            handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q, fixed_profile=q.PR831_PROFILE)

    def test_mixed_old_current_epoch_refuses_for_each_request_kind(self):
        q, _ = handoff.load_validator(self.root)
        for current in (False, True):
            cohort = self.cohort(q, current=current)
            self.source_capture(current=not current)
            epoch = q.PR831_SOURCE69 if current else q.CURRENT_SOURCE69
            legacy, pair = self.unqualified_pair(q, epoch)
            for kind, roles in [('producer', self.roles), ('legacy', legacy), ('pair', pair)]:
                with self.subTest(current=current, kind=kind), self.assertRaisesRegex(ValueError, 'source epoch differs'):
                    handoff.request(kind, roles, self.context, q.Evidence(self.root), q,
                        fixed_profile=q.PR831_PROFILE, cohort=cohort)

    def test_cohort_requires_explicit_profile_and_closed_unmixed_shape(self):
        q, _ = handoff.load_validator(self.root); cohort = self.cohort(q)
        with self.assertRaisesRegex(ValueError, 'explicit successor profile'):
            handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q, cohort=cohort)
        for change in [dict(schema='fixed-pr831-cohort-context/v99'), dict(unknown=True),
                       dict(currentCompilerSource69=q.PR831_SOURCE69), dict(currentReadableRaw=q.PR831_RAW)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q,
                    fixed_profile=q.PR831_PROFILE, cohort=dict(cohort, **change))
        missing = dict(cohort); del missing['source69BridgeBase']
        with self.assertRaises(ValueError):
            handoff.request('producer', self.roles, self.context, q.Evidence(self.root), q,
                fixed_profile=q.PR831_PROFILE, cohort=missing)

    def test_cohort_cli_pairing_unknown_arguments_and_physical_binding_refuse(self):
        q, _ = handoff.load_validator(self.root)
        pin = self.put('cohort.json', self.cohort(q)); path = str(self.root / pin['path'])
        for extra in [('--cohort-context', path), ('--cohort-context-sha256', pin['sha256']), ('--unknown-cohort', path)]:
            with self.subTest(extra=extra), self.assertRaises(SystemExit) as error:
                self.invoke(extra=extra)
            self.assertEqual(error.exception.code, 2)
        prefix = ('--fixed-profile', q.PR831_PROFILE, '--cohort-context', path, '--cohort-context-sha256')
        self.source_capture()
        existing = self.folder / 'existing-current.json'; existing.write_bytes(b'preserve')
        with self.assertRaisesRegex(ValueError, 'request output already exists'):
            self.invoke(output=existing, extra=(*prefix, pin['sha256']))
        self.assertEqual(existing.read_bytes(), b'preserve')
        with self.assertRaises(ValueError): self.invoke(extra=(*prefix, '0'*64))
        target = self.root / pin['path']; saved = target.with_suffix('.original'); target.rename(saved); target.symlink_to(saved)
        with self.assertRaises(ValueError): self.invoke(extra=(*prefix, pin['sha256']))
        target.unlink(); os.link(saved, target)
        with self.assertRaises(ValueError): self.invoke(extra=(*prefix, pin['sha256']))
        self.assertFalse((self.folder / 'request.json').exists())


if __name__ == '__main__':
    unittest.main()
