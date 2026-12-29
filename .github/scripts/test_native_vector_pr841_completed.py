#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Synthetic completed-record shape checks, never service qualification."""

import ast
import hashlib
from pathlib import Path
from types import SimpleNamespace
import unittest

CALLER = Path(__file__).with_name('authorize_native_vector_pr841.py')


class CompletedSourceTests(unittest.TestCase):
    def test_unqualified_same_run_records_and_mixed_source_refusal(self):
        tree = ast.parse(CALLER.read_text())
        node = next(row for row in tree.body if isinstance(row, ast.FunctionDef)
                    and row.name == 'completed')
        def need(ok, message):
            if not ok:
                raise ValueError(message)
        context = dict(repository='betsudo/compact', source_sha='a'*40,
                       run_id='7', run_attempt='1', producer_attempt='1',
                       artifact_id='12', system='x86_64-linux')
        source430 = {name: dict(path=name, bytes=1, sha256='1'*64,
                                mode='100644') for name in
                     ('subject','signature','expectedRoles','callerReceipt',
                      'admission','reproduction','map')}
        policy = dict(inputs=dict(cohortContext=dict(path='cohort.json',bytes=1,
            sha256='1'*64)), workflow=dict(path='workflow.yml',bytes=1,
            sha256='2'*64))
        inputs = dict(schema='finite-pr841-vector-native-job-inputs/v1',
            profile='pr841-runtime120-v1', cohortContext=dict(
                policy['inputs']['cohortContext'], mode='100644'),
            source430Authority=source430, context=context,
            source430Transfer=dict(path='target/current-vector-qualification/'
                'pr841-native-bootstrap-7-1/authority/source430-transfer.json',
                bytes=2, sha256=hashlib.sha256(b'{}').hexdigest(),mode='100444'),
            source69SHA256='8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c',
            recipe=dict(path='recipe.json'), producer=dict(path='producer.json',
                bytes=1,sha256='3'*64,mode='100444'),
            owners={name: dict(path=name+'.json',bytes=1,sha256='4'*64,
                mode='100444') for name in ('product','literal')},
            workflowSHA256='2'*64, jobID=11)
        writes = {}
        def write(name, value):
            writes[name] = value
            return dict(path=name, bytes=1, sha256='5'*64)
        session = SimpleNamespace(write=write, check=lambda: None)
        session.read = lambda pin: b'{}'
        previous = SimpleNamespace(service=lambda *args: ({},{}),
            numeric=lambda x: x == '99',
            native_job=lambda *args: {'id':11},
            api=lambda *args: {'id':99}, data=lambda value: b'{}')
        old = SimpleNamespace(workflow_run_identity=lambda *args, **kwargs: 'a'*40)
        scope = SimpleNamespace(WORKFLOW='workflow.yml',PROFILE='pr841-runtime120-v1',
            SOURCE69=inputs['source69SHA256'])
        namespace = dict(need=need,previous=previous,old_qualification=old,
            scope=scope,ROOT=Path('/checked'),
            AUTHORITY='target/current-vector-qualification/',
            hashlib=hashlib,source430_roles=lambda *a, **kw:
                dict(roles=source430,transfer={}),
            archive_inputs=lambda *a: (inputs,{'sha256':'6'*64},b'{}'))
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(CALLER),'exec'),
             namespace)
        request=dict(nativeArtifactID='99',nativeArtifactZIP='artifact.zip',
                     source430={'sealed':'request'})
        transfer_pin = dict(path='transfer.json',bytes=1,sha256='5'*64)
        result = namespace['completed'](session,policy,context,request,
            source430,transfer_pin,'read-only-token',
            'target/current-vector-qualification/authority')
        self.assertFalse(result['qualified'])
        admission = next(value for name,value in writes.items()
                         if name.endswith('/invocation-admission.json'))
        self.assertEqual(admission['schema'],
                         'finite-pr841-vector-native-invocation-admission/v1')
        self.assertEqual(set(admission), {'schema','profile','context',
            'cohortContext','source430Authority','source430Transfer',
            'producer','nativeLegacy','workflow'})
        self.assertFalse(next(value for name,value in writes.items()
                              if name.endswith('/native-legacy-observation.json'))['qualified'])
        changed = dict(inputs, source430Authority={})
        namespace['archive_inputs'] = lambda *a: (changed,{},b'{}')
        with self.assertRaisesRegex(ValueError, 'artifact/Source430 roles differ'):
            namespace['completed'](session,policy,context,request,
                source430,transfer_pin,'read-only-token',
                'target/current-vector-qualification/other')


if __name__ == '__main__':
    unittest.main()
