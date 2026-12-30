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

"""Pure PR841 seven-body, original fixture join and refusal controls."""

import copy
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.github/scripts'))
import test_source430_hydration as historical
import source430_pr841_render as current

STATIC = Path(os.environ.get('COMPACT_SOURCE430_STATIC_ROOT', '/nonexistent'))


def pair(path, value):
    raw = value if type(value) is bytes else current.body(value)
    return current.pin(path, raw), raw


def fixture():
    args = historical.fixture()
    candidate_path = 'tools/compact-rust-backend/tests/current-readable-raw-v3/source-candidate.json'
    candidate_raw = (ROOT / candidate_path).read_bytes()
    args['source_candidate'] = pair(candidate_path, candidate_raw)
    compiler = json.loads((ROOT / '.github/scheme-ci/current.json').read_bytes())['source69']
    args['compiler69'] = [{k: r[k] for k in ('path', 'bytes', 'sha256')} for r in compiler]
    historical_raw = (ROOT / current.HISTORICAL_ROLES['path']).read_bytes()
    args['historical_roles'] = pair(current.HISTORICAL_ROLES['path'], historical_raw)
    roles_path = args['expected_roles'][0]['path']
    roles = dict(json.loads(historical_raw), **json.loads(args['expected_roles'][1]))
    roles[candidate_path] = 'verifier'
    args['expected_roles'] = pair(roles_path, roles)
    subject_path = args['delegation_policy'][0]['path']
    static = dict(json.loads(args['delegation_policy'][1])['inputs'])
    static.update(current.STATIC_TRANSPORT)
    static['expectedRoles'] = args['expected_roles'][0]
    subject = dict(schema=current.SUBJECT_SCHEMA, profile=current.PROFILE,
                   repository='betsudo/compact', grant=current.GRANT,
                   workflow=dict(path=current.scope.WORKFLOW, job=current.scope.JOB,
                                 bytes=196371, sha256='1' * 64),
                   source69SHA256=current.SOURCE69,
                   runtime120SHA256=current.RUNTIME120,
                   inputs=static, expectedRoles=args['expected_roles'][0],
                   sourceCandidate=args['source_candidate'][0],
                   bootstrap=dict(path='.github/scripts/source430_pr841_native_entry.py',bytes=1,sha256='1'*64),
                   caller=dict(path='.github/scripts/authorize_source430_pr841_inputs.py',bytes=1,sha256='2'*64),
                   code={'tools/compact-rust-backend/source430_pr841_render.py':
                         dict(path='tools/compact-rust-backend/source430_pr841_render.py',bytes=1,sha256='3'*64)},
                   python={'test': True}, systemTools={'test': True},
                   key=args['key'][0], events=current.scope.EVENTS,
                   historyBridge=current.bridge.activation(),
                   currentReadableRust75=current.bridge.readable75_contract(),
                   authorizedActions=['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS'],
                   qualifiedFor=['CURRENT75_BYTE_EQUALITY_INPUTS'],
                   notQualifiedFor=['PROOF', 'SDK_MATRIX', 'NATIVE_LINUX_RESULT',
                                    'CI_RESULT', 'MERGE', 'FULL_DEFAULT_NIX_SUITE'])
    args['delegation_policy'] = pair(subject_path, subject)
    known = {item[0]['path']: item[1] for item in
             (args['source_candidate'], args['expected_roles'],
              args['delegation_policy'], args['delegation_signature'], args['key'])}
    args['current_sources'] = pair(current.FUTURE[5],
        dict(schema='original7-current-source/v1', executionCommit='c' * 40,
             trackedSourceClean=True,
             rows=[dict(path=name, bytes=len(known.get(name, b'unit')),
                        sha256=current.digest(known.get(name, b'unit')),
                        mode=0o644, role=role) for name, role in sorted(roles.items())]))
    return args


def rebind_mutated_pair(args, key):
    """Keep surrounding pin rows coherent so a refusal reaches its semantic check."""
    subject = json.loads(args['delegation_policy'][1])
    if key in ('sidecar', 'capture_index'):
        field, role = (('sidecar', 'sidecar') if key == 'sidecar'
                       else ('captureIndex', 'captureIndex'))
        template = json.loads(args['static_template'][1])
        template[field] = args[key][0]
        args['static_template'] = pair(args['static_template'][0]['path'], template)
        subject['inputs'][role] = args[key][0]
        subject['inputs']['staticTemplate'] = args['static_template'][0]
    if key == 'source_candidate':
        subject['sourceCandidate'] = args[key][0]
    if key != 'delegation_policy':
        args['delegation_policy'] = pair(args['delegation_policy'][0]['path'], subject)
    manifest = json.loads(args['current_sources'][1])
    changed = {args[name][0]['path']: args[name][0] for name in
               ('source_candidate', 'delegation_policy')}
    for row in manifest['rows']:
        if row['path'] in changed:
            row.update(bytes=changed[row['path']]['bytes'],
                       sha256=changed[row['path']]['sha256'])
    args['current_sources'] = pair(current.FUTURE[5], manifest)


class Pr841PureRender(unittest.TestCase):
    def test_seven_body_dag_and_original_75_67_join(self):
        args = fixture()
        before = copy.deepcopy(args)
        result = current.render(**args)
        self.assertEqual(args, before)
        self.assertEqual(set(result['bodies']), set(current.FUTURE))
        self.assertEqual((result['originalRust75'], result['originalPrograms']), (75, 67))
        self.assertEqual(current.validate(result, expected_roles=args['expected_roles'])['status'],
                         'VALID_UNQUALIFIED_PR841_SEVEN_BODY_CANDIDATE')
        self.assertFalse(result['source430Issued'])

    def test_cross_epoch_and_original_assertion_refusals(self):
        for key, mutation, error in (
            ('source_candidate', lambda x: x.update(compilerSource69='0' * 64),
             'complete unqualified PR841 source candidate'),
            ('source_candidate', lambda x: x['runtimePins'][0].update(sha256='0' * 64),
             'complete 120 runtime source roster'),
            ('sidecar', lambda x: x['entries'][0].update(programs=[]),
             'complete original75 Rust and67 Program'),
            ('sidecar', lambda x: x['entries'][40]['rust'].update(sha256='0' * 64),
             'original Rust/IR whole-body join'),
            ('capture_index', lambda x: x['freshFiles'].update(
                {'outputs/fixture-40/contract/compact-rust-ir.json': '0' * 64}),
             'original Rust/IR whole-body join'),
            ('delegation_policy', lambda x: x['workflow'].update(
                sha256=current.scope.LEGACY_WORKFLOW[1]),
             'separate bounded PR841 Root subject'),
            ('delegation_policy', lambda x: x.update(grant='PROOF'),
             'separate bounded PR841 Root subject'),
            ('delegation_policy', lambda x: x.update(historyBridge={}),
             'separate bounded PR841 Root subject'),
            ('delegation_policy', lambda x: x.update(currentReadableRust75={}),
             'separate bounded PR841 Root subject'),
        ):
            with self.subTest(key=key, mutation=mutation):
                args = fixture()
                value = json.loads(args[key][1])
                mutation(value)
                args[key] = pair(args[key][0]['path'], value)
                rebind_mutated_pair(args, key)
                with self.assertRaisesRegex(ValueError, error):
                    current.render(**args)

    def test_changed_output_refuses_pure_consumer(self):
        args = fixture()
        result = current.render(**args)
        changed = copy.deepcopy(result)
        admission = json.loads(changed['bodies'][current.FUTURE[0]])
        admission['qualified'] = True
        changed['bodies'][current.FUTURE[0]] = current.body(admission)
        changed['pins'][current.FUTURE[0]] = current.pin(
            current.FUTURE[0], changed['bodies'][current.FUTURE[0]])
        with self.assertRaises(ValueError):
            current.validate(changed, expected_roles=args['expected_roles'])

    def test_recomputed_map_pin_still_refuses_changed_roles_and_source_context(self):
        args = fixture()
        result = current.render(**args)
        for target in ('roles', 'sourceContext'):
            with self.subTest(target=target):
                changed = copy.deepcopy(result)
                mapping = json.loads(changed['bodies'][current.FUTURE[6]])
                if target == 'roles':
                    name = next(iter(mapping['expected_roles']))
                    mapping['expected_roles'][name] = (
                        'consumer' if mapping['expected_roles'][name] == 'verifier'
                        else 'verifier')
                else:
                    mapping['sourceContext']['runtime120SHA256'] = '0' * 64
                changed['bodies'][current.FUTURE[6]] = current.body(mapping)
                changed['pins'][current.FUTURE[6]] = current.pin(
                    current.FUTURE[6], changed['bodies'][current.FUTURE[6]])
                changed['authority_map'] = changed['pins'][current.FUTURE[6]]
                with self.assertRaisesRegex(ValueError, 'seven-body DAG or scope'):
                    current.validate(changed, expected_roles=args['expected_roles'])

    def test_historical_roles_and_policy_provenance_refuse(self):
        args = fixture()
        current_roles = json.loads(args['expected_roles'][1])
        old_name = next(iter(json.loads(args['historical_roles'][1])))
        current_roles[old_name] = ('consumer' if current_roles[old_name] == 'verifier'
                                   else 'verifier')
        args['expected_roles'] = pair(args['expected_roles'][0]['path'], current_roles)
        with self.assertRaisesRegex(ValueError, 'original PR831 Source430 roles'):
            current.render(**args)
        args = fixture()
        manifest = json.loads(args['current_sources'][1])
        policy_path = args['delegation_policy'][0]['path']
        next(row for row in manifest['rows'] if row['path'] == policy_path)['sha256'] = '0' * 64
        args['current_sources'] = pair(current.FUTURE[5], manifest)
        with self.assertRaisesRegex(ValueError, 'Root policy/signature/key absent'):
            current.render(**args)

    def test_retained_actual_static_75_67(self):
        if not STATIC.is_dir():
            self.skipTest('retained actual Source430 static input root unavailable')
        args = fixture()
        base = 'tools/compact-rust-backend/tests/current-emission-corpus-source430/'
        actual = {
            'static_template': 'controls/source430-admission-template.UNARMED.json',
            'capture_index': base + 'observations/captureIndex.json',
            'runtime_wrapper': base + 'evidence/runtime-wrapper.UNARMED.json',
        }
        for key, path in actual.items():
            args[key] = pair(path, (STATIC / path).read_bytes())
        args['sidecar'] = pair('tools/compact-rust-backend/current_emission_source430_fixtures.json',
                               (ROOT / 'tools/compact-rust-backend/current_emission_source430_fixtures.json').read_bytes())
        subject = json.loads(args['delegation_policy'][1])
        for key, role in (('static_template', 'staticTemplate'), ('capture_index', 'captureIndex'),
                          ('runtime_wrapper', 'runtimeWrapper'), ('sidecar', 'sidecar')):
            subject['inputs'][role] = args[key][0]
        args['delegation_policy'] = pair(args['delegation_policy'][0]['path'], subject)
        roles = json.loads(args['expected_roles'][1])
        known = {item[0]['path']: item[1] for item in
                 (args['source_candidate'], args['expected_roles'],
                  args['delegation_policy'], args['delegation_signature'], args['key'])}
        args['current_sources'] = pair(current.FUTURE[5],
            dict(schema='original7-current-source/v1', executionCommit='c' * 40,
                 trackedSourceClean=True,
                 rows=[dict(path=name, bytes=len(known.get(name, b'unit')),
                            sha256=current.digest(known.get(name, b'unit')),
                            mode=0o644, role=role) for name, role in sorted(roles.items())]))
        result = current.render(**args)
        self.assertEqual(current.validate(result, expected_roles=args['expected_roles'])['originalPrograms'], 67)


if __name__ == '__main__':
    unittest.main()
