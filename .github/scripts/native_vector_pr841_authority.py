#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Closed policy contract for a distinct PR841 native Vector Root delegation.

This is consumed only after the closed caller verifies the detached F885
signature. It describes authority; it does not manufacture a signature, issue
Source430 bodies, or promote an original-owner observation to qualification.
"""

import re

PROFILE = 'pr841-runtime120-v1'
SCHEMA = 'root-delegated-native-vector-pr841-runtime120-policy/v1'
COHORT = '.github/vector-native-pr841-v1/cohort-context.json'
SOURCE430 = '.github/pr841-source430-fixture/delegation.json'
WORKFLOW = '.github/workflows/build-compiler.yml'
TRANSFER = {
    'schema': 'pr841-source430-cross-job-transfer/v1',
    'producerJob': 'fixture-freshness',
    'artifactNameTemplate': 'pr841-source430-{run_id}-{run_attempt}-{source_sha}',
    'staticArchive': {'path': 'source430-static.tar.gz', 'bytes': 84456454,
        'sha256': 'b6dd3cf95c691910324331682bd0640cc4c0446a70c491edb1d244d365bb6b14'},
    'staticIndex': {'path': 'source430-static-index.json', 'bytes': 28725,
        'sha256': '67289fbe394acf1c1a3fbba7c648ae794bb1511cd76eab00ed0d001cddf07773'},
}
SOURCE69 = '8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c'
RUNTIME120 = '1b08e84a9ae17d4886f4879c77d2b8512d18428e614a331a116f87c2afb2e549'
ACTION = ['EXECUTE_PR841_ORIGINAL_VECTOR_OWNERS',
          'ADMIT_PR841_COMPLETED_NATIVE_SERVICE_PINS',
          'QUALIFY_PR841_NATIVE_VECTOR_RECORDS']
EXCLUDED = ['PROOF', 'SDK_MATRIX', 'NATIVE_RESULT_WITHOUT_COMPLETED_SERVICE',
            'SOURCE69_ISSUANCE', 'SOURCE430_ISSUANCE', 'MERGE', 'ACTIVATION']
INPUTS = {'cohortContext', 'actorPlan', 'actorPeer', 'software', 'runtime',
          'source430Subject', 'source430Signature', 'source430ExpectedRoles'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(value):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}
         and type(value['path']) is str and value['path']
         and not value['path'].startswith('/')
         and all(part not in ('', '.', '..') for part in value['path'].split('/'))
         and type(value['bytes']) is int and 0 < value['bytes'] <= 4 * 1024**2
         and type(value['sha256']) is str
         and re.fullmatch('[0-9a-f]{64}', value['sha256']),
         'whole bounded physical PR841 native role required')
    return value


def contract(subject, *, code, entry, python, key, tools, environment, read):
    """Validate a *previously verified* Root subject and each bound source role."""
    need(type(subject) is dict and set(subject) == {
        'schema', 'profile', 'repository', 'grant', 'actions', 'notQualifiedFor',
        'workflow', 'events', 'bootstrap', 'caller', 'code', 'python', 'key',
        'systemTools', 'inputs', 'source69SHA256', 'runtime120SHA256',
        'originalOwnerCases', 'source430Schema', 'source430Transfer'},
        'exact separate PR841 native Root subject required')
    need(subject['schema'] == SCHEMA and subject['profile'] == PROFILE
         and subject['repository'] == 'betsudo/compact'
         and subject['grant'] == 'PR841_NATIVE_VECTOR_ORIGINAL_OWNERS_ONLY'
         and subject['actions'] == ACTION and subject['notQualifiedFor'] == EXCLUDED
         and subject['source69SHA256'] == SOURCE69
         and subject['runtime120SHA256'] == RUNTIME120
         and subject['originalOwnerCases'] == {'product': 25, 'literal': 31}
         and subject['source430Schema'] ==
         'root-delegated-pr841-runtime120-source430-hydration-policy/v1'
         and subject['source430Transfer'] == TRANSFER,
         'PR841 native scope or source epoch differs')
    need(subject['bootstrap'] == entry and subject['caller'] == code[
        '.github/scripts/authorize_native_vector_pr841.py']
         and subject['code'] == {name: value for name, value in code.items()
                                 if name != '.github/scripts/authorize_native_vector_pr841.py'}
         and subject['python'] == python and subject['key'] == key
         and subject['systemTools'] == tools,
         'signed PR841 native Code, Python, key or system closure differs')
    workflow = pin(subject['workflow'])
    need(workflow['path'] == WORKFLOW and subject['events'] ==
         ['pull_request', 'schedule', 'workflow_dispatch']
         and environment.get('GITHUB_ACTIONS') == 'true'
         and environment.get('GITHUB_REPOSITORY') == subject['repository']
         and environment.get('GITHUB_EVENT_NAME') in subject['events']
         and environment.get('GITHUB_WORKFLOW_REF') ==
         subject['repository'] + '/' + WORKFLOW + '@' +
         environment.get('GITHUB_REF', ''),
         'actual PR841 native workflow audience differs')
    inputs = subject['inputs']
    need(type(inputs) is dict and set(inputs) == INPUTS,
         'complete distinct PR841 native input roles required')
    need(inputs['cohortContext']['path'] == COHORT
         and inputs['actorPlan']['path'] ==
         '.github/vector-native-pr841-v1/actor-plan.json'
         and inputs['source430Subject']['path'] == SOURCE430
         and inputs['source430Signature']['path'] == SOURCE430 + '.asc'
         and inputs['source430ExpectedRoles']['path'] ==
         '.github/pr841-source430-fixture/expected-roles.json',
         'PR841 native cohort/Source430 paths differ')
    roles = [workflow, pin(entry), *(pin(v) for v in code.values()),
             *(pin(v) for v in inputs.values())]
    need(len({v['path'] for v in inputs.values()}) == len(INPUTS),
         'aliased PR841 native inputs refused')
    for role in roles:
        need(read(role) is not None,
             'PR841 native physical role unavailable: ' + role['path'])
    return {'profile': PROFILE, 'source69SHA256': SOURCE69,
            'runtime120SHA256': RUNTIME120,
            'originalOwnerCases': {'product': 25, 'literal': 31},
            'qualified': False}
