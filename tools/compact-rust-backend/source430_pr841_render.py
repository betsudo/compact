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

"""Pure PR841 Source430 seven-body renderer; the native caller owns authentication.

Every input is a (whole-file pin, bytes) pair. This function performs no I/O,
signature verification, installation, or qualification. Its distinct schemas
prevent the sealed PR831 renderer/reader from accepting these candidate bodies.
"""

import copy
import hashlib
import json
import re
import stat

import source430_hydration as previous
import source430_pr841_policy as scope
import current_emission_history_bridge as bridge

PREFIX = previous.PREFIX
FUTURE = tuple(previous.FUTURE)
PROFILE = scope.PROFILE
SUBJECT_SCHEMA = scope.SUBJECT_SCHEMA
GRANT = 'BYTE_INPUT_CONSISTENCY_ONLY'
ROLES = frozenset(('consumer', 'verifier'))
INPUTS = frozenset(previous.INPUTS)
LIMIT = 512
STATIC_TRANSPORT = {
    'staticArchive': {'bytes': 84456454, 'path': 'source430-static.tar.gz',
                      'sha256': 'b6dd3cf95c691910324331682bd0640cc4c0446a70c491edb1d244d365bb6b14'},
    'staticIndex': {'bytes': 28725, 'path': 'source430-static-index.json',
                    'sha256': '67289fbe394acf1c1a3fbba7c648ae794bb1511cd76eab00ed0d001cddf07773'},
}
HISTORICAL_ROLES = {'path': '.github/pr831-cohort-fixture/expected-roles.json',
                    'bytes': 8746,
                    'sha256': 'e51a1eb9e2dd2e317597ae7ffd6d5792f25136095819813d1b4400791686ab6b'}
SOURCE69 = scope.SOURCE69
RUNTIME120 = '1b08e84a9ae17d4886f4879c77d2b8512d18428e614a331a116f87c2afb2e549'
SCHEMAS = {
    'admission': 'compact-current-emission-pr841-runtime120-corpus/v1',
    'reproduction': 'compact-current-emission-pr841-runtime120-reproduction/v1',
    'policy': 'root-pr841-runtime120-current75-input-policy/v1',
    'issuance': 'root-pr841-runtime120-delegated-input-issuance/v1',
    'map': 'pr841-runtime120-explicit-v2-input-map/v1',
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def decode(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, 'duplicate PR841 Source430 JSON field')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=unique)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def body(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, raw):
    previous.v2.relative(path)
    need(type(raw) is bytes and len(raw) <= 4 * 1024**2,
         'bounded ordinary PR841 Source430 body required')
    return dict(path=path, bytes=len(raw), sha256=digest(raw))


def unpack(value, *, limit=4 * 1024**2):
    need(type(value) is tuple and len(value) == 2
         and type(value[0]) is dict and type(value[1]) is bytes,
         'whole PR841 Source430 pin/body pair required')
    name, raw = value[0], value[1]
    need(set(name) == {'path', 'bytes', 'sha256'} and len(raw) <= limit
         and name == pin(name['path'], raw), 'PR841 Source430 body/pin differs')
    return name, decode(raw)


def source_contract(candidate):
    need(type(candidate) is dict and candidate.get('schema') ==
         'compact-current-readable-raw-runtime-source-candidate/v1'
         and candidate.get('status') == 'SOURCE_ONLY_UNQUALIFIED'
         and candidate.get('compilerSource69') == SOURCE69
         and candidate.get('runtimeSourceCount') == 120
         and candidate.get('contextSourceCount') == 189
         and type(candidate.get('runtimePins')) is list
         and len(candidate['runtimePins']) == 120,
         'complete unqualified PR841 source candidate required')
    rows = candidate['runtimePins']
    need(len({r.get('path') for r in rows if type(r) is dict}) == 120
         and all(type(r) is dict and set(r) == {'path', 'bytes', 'sha256', 'mode'}
                 and r['mode'] in ('100644', '100755') for r in rows)
         and digest(canonical(rows)) == RUNTIME120,
         'complete 120 runtime source roster differs')


def render(*, root_identity, current_context, source_candidate, compiler69,
           history_admission, native_source_v2, current_sources,
           expected_roles, historical_roles, archived_capture, static_template, sidecar,
           capture_index, runtime_wrapper, delegation_policy,
           delegation_signature, key):
    """Render seven unqualified bodies after exact original/current role joins.

    Authentication of the pairs, Git tree, Root signature and static transport
    remains a mandatory responsibility of the future native x86 caller.
    """
    need(type(root_identity) is list and len(root_identity) == 4
         and all(type(x) is int for x in root_identity)
         and stat.S_ISDIR(root_identity[3]),
         'physical Root identity must be supplied by caller')
    previous.v2.current_context(current_context, current_context.get('source_sha'))
    candidate_pin, candidate = unpack(source_candidate)
    source_contract(candidate)
    need(candidate_pin['path'] ==
         'tools/compact-rust-backend/tests/current-readable-raw-v3/source-candidate.json'
         and type(compiler69) is list and len(compiler69) == 69
         and len({r.get('path') for r in compiler69 if type(r) is dict}) == 69
         and all(type(r) is dict and set(r) == {'path', 'bytes', 'sha256'} for r in compiler69)
         and digest(canonical(sorted(compiler69, key=lambda r: r['path']))) == SOURCE69,
         'complete current compiler69 source roster differs')
    history_pin = history_admission
    need(type(history_pin) is dict and set(history_pin) == {'path', 'bytes', 'sha256'}
         and history_pin['path'] == previous.v2.TOOLS +
         'tests/current-emission-native/ci-staging-admission.json',
         'actual current history admission pin required')
    native_pin, native = unpack(native_source_v2)
    need(native_pin['path'] == previous.v2.TOOLS +
         'tests/current-emission-native/ci-reproduction.json'
         and native.get('schema') ==
         'compact-current-emission-nix-forwarder-reproduction/v2'
         and native.get('compilerBuildCommit') == current_context['source_sha'],
         'same-head native Source-v2 required')
    roles_pin, roles = unpack(expected_roles, limit=1024**2)
    historical_pin, historical = unpack(historical_roles, limit=1024**2)
    need(historical_pin == HISTORICAL_ROLES and type(historical) is dict
         and len(historical) == 146
         and all(roles.get(name) == role for name, role in historical.items()),
         'all original PR831 Source430 roles must remain exact')
    current_pin, current = unpack(current_sources, limit=1024**2)
    need(current_pin['path'] == FUTURE[5] and type(roles) is dict
         and 146 <= len(roles) <= LIMIT and set(roles.values()) == ROLES
         and type(current) is dict and set(current) ==
         {'schema', 'executionCommit', 'trackedSourceClean', 'rows'}
         and current['schema'] == 'original7-current-source/v1'
         and current['executionCommit'] == current_context['source_sha']
         and current['trackedSourceClean'] is True
         and type(current['rows']) is list and len(current['rows']) == len(roles),
         'complete PR841 Source430 current role domain required')
    rows = current['rows']
    need(len({r.get('path') for r in rows if type(r) is dict}) == len(roles)
         and {r['path']: r['role'] for r in rows} == roles
         and all(type(r) is dict and set(r) ==
                 {'path', 'bytes', 'sha256', 'mode', 'role'}
                 and r['mode'] in (0o644, 0o755)
                 and type(r['bytes']) is int and 0 <= r['bytes'] <= 4 * 1024**2
                 for r in rows), 'whole current PR841 Source430 role rows differ')
    row_map = {r['path']: r for r in rows}
    for value in (candidate_pin, roles_pin):
        row = row_map.get(value['path'])
        need(row is not None and all(row[k] == value[k] for k in value)
             and row['role'] == 'verifier',
             'source candidate or role roster lacks current verifier provenance')
    subject_pin, subject = unpack(delegation_policy, limit=65536)
    signature_pin, signature = delegation_signature
    key_pin, key_raw = key
    need(type(signature) is bytes and signature_pin == pin(signature_pin['path'], signature)
         and signature_pin['path'] == subject_pin['path'] + '.asc'
         and type(key_raw) is bytes and key_pin == pin(key_pin['path'], key_raw)
         and key_pin == {k: previous.KEY[k] for k in ('path', 'bytes', 'sha256')},
         'opaque detached subject/signature/key provenance differs')
    need(type(subject) is dict and set(subject) ==
         {'schema', 'profile', 'repository', 'grant', 'workflow', 'source69SHA256',
          'runtime120SHA256', 'inputs', 'expectedRoles', 'sourceCandidate',
          'notQualifiedFor', 'bootstrap', 'caller', 'code', 'python',
          'systemTools', 'key', 'events', 'authorizedActions', 'qualifiedFor',
          'historyBridge', 'currentReadableRust75'}
         and subject['schema'] == SUBJECT_SCHEMA and subject['profile'] == PROFILE
         and subject['repository'] == 'betsudo/compact' and subject['grant'] == GRANT
         and subject['source69SHA256'] == SOURCE69
         and subject['runtime120SHA256'] == RUNTIME120
         and subject['expectedRoles'] == roles_pin
         and subject['sourceCandidate'] == candidate_pin
         and subject['key'] == key_pin
         and subject['events'] == scope.EVENTS
         and subject['historyBridge'] == bridge.activation()
         and subject['currentReadableRust75'] == bridge.readable75_contract()
         and subject['authorizedActions'] == ['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS']
         and subject['qualifiedFor'] == ['CURRENT75_BYTE_EQUALITY_INPUTS']
         and type(subject['bootstrap']) is dict
         and type(subject['caller']) is dict
         and type(subject['code']) is dict and subject['code']
         and all(type(v) is dict and set(v) == {'path', 'bytes', 'sha256'}
                 for v in (subject['bootstrap'], subject['caller'], *subject['code'].values()))
         and len({v['path'] for v in (subject['bootstrap'], subject['caller'],
                 *subject['code'].values())}) == len(subject['code']) + 2
         and type(subject['python']) is dict and subject['python']
         and type(subject['systemTools']) is dict and subject['systemTools']
         and type(subject['workflow']) is dict
         and set(subject['workflow']) == {'path', 'job', 'bytes', 'sha256'}
         and subject['workflow'].get('path') == scope.WORKFLOW
         and subject['workflow'].get('job') == scope.JOB
         and type(subject['workflow']['bytes']) is int
         and subject['workflow']['bytes'] > 0
         and type(subject['workflow']['sha256']) is str
         and re.fullmatch('[0-9a-f]{64}', subject['workflow']['sha256'])
         and subject['workflow'].get('sha256') != scope.LEGACY_WORKFLOW[1]
         and subject['notQualifiedFor'] == ['PROOF', 'SDK_MATRIX', 'NATIVE_LINUX_RESULT',
              'CI_RESULT', 'MERGE', 'FULL_DEFAULT_NIX_SUITE'],
         'separate bounded PR841 Root subject shape required')
    subject_inputs = subject['inputs']
    need(type(subject_inputs) is dict and set(subject_inputs) == INPUTS,
         'exact eight static/source input roles required')
    template_pin, template = unpack(static_template)
    side_pin, side = unpack(sidecar)
    index_pin, index = unpack(capture_index, limit=2 * 1024**2)
    wrapper_pin, wrapper = unpack(runtime_wrapper)
    archive_pin = archived_capture
    need(type(archive_pin) is dict and archive_pin ==
         {'path': previous.v2.TOOLS +
          'tests/current-emission-corpus-source430/evidence/archived239.zip',
          'bytes': previous.v2.ARCHIVE239_BYTES,
          'sha256': previous.v2.ARCHIVE239_SHA},
         'original archived239 capture role differs')
    static_roles = dict(staticTemplate=template_pin, sidecar=side_pin,
                        captureIndex=index_pin, runtimeWrapper=wrapper_pin,
                        archivedCapture=archive_pin, expectedRoles=roles_pin)
    need(all(subject_inputs[name] == value for name, value in static_roles.items())
         and all(subject_inputs[name] == value for name, value in STATIC_TRANSPORT.items())
         and all(subject_inputs[name]['path'] != subject_inputs[other]['path']
                 for name in subject_inputs for other in subject_inputs if name != other),
         'signed static input role or separation differs')
    need(type(template) is dict and set(template) ==
         {'schema', 'rootIdentity', 'historyAdmission', 'captureIndex',
          'captureAudit', 'comparisonAudit', 'source69', 'overrides',
          'formatterAudit', 'formatterRows', 'sidecar', 'qualification'}
         and template.get('schema') ==
         'compact-current-emission-source430-corpus/v1'
         and template.get('rootIdentity') is None
         and template.get('historyAdmission') is None
         and template.get('qualification') ==
         dict.fromkeys(('originalSeven', 'nativeSourceV2', 'rootPolicy', 'issuance'))
         and template.get('sidecar') == side_pin
         and template.get('captureIndex') == index_pin,
         'exact unarmed Source430 static template required')
    need(type(side) is dict and side.get('schema') ==
         'compact-current-emission-source430-fixtures/v1'
         and type(side.get('entries')) is list and len(side['entries']) == 75,
         'complete original75 sidecar required')
    entries = side['entries']
    need({r.get('ordinal') for r in entries if type(r) is dict} == set(range(75))
         and all(type(r) is dict and set(r) ==
                 {'ordinal', 'original', 'currentSHA256', 'rust', 'programs'}
                 and type(r['programs']) is list for r in entries)
         and sum(len(r['programs']) for r in entries) == 67
         and all(type(r['rust']) is dict
                 and set(r['rust']) == {'path', 'bytes', 'sha256'}
                 and all(type(p) is dict and set(p) == {'path', 'bytes', 'sha256'}
                         for p in r['programs']) for r in entries),
         'complete original75 Rust and67 Program assertions required')
    rust = {r['ordinal']: r['rust'] for r in entries}
    programs = [p for r in entries for p in r['programs']]
    need(index.get('source69') == previous.v2.SOURCE69
         and index.get('qualified') is False and index.get('nativeCapture') is False
         and type(index.get('freshFiles')) is dict
         and len(index['freshFiles']) == 10086,
         'actual original static capture roster differs')
    previous.v2.wrapper_contract(wrapper)
    for family, ordinal in (('owned_calls', 40), ('owned_values', 42)):
        need(wrapper['compiledRust'][family] == rust[ordinal]['sha256']
             and wrapper['ir'][family] ==
             index['freshFiles'][f'outputs/fixture-{ordinal:02d}/contract/compact-rust-ir.json'],
             'original Rust/IR whole-body join differs')
    for value in (subject_pin, signature_pin, key_pin):
        row = row_map.get(value['path'])
        need(row is not None and all(row[k] == value[k] for k in value)
             and row['role'] == 'verifier',
             'Root policy/signature/key absent from current verifier rows')
    source_pair = dict(candidate=candidate_pin, compiler69SHA256=SOURCE69,
                       runtime120SHA256=RUNTIME120, currentSources=current_pin)
    policy = dict(schema=SCHEMAS['policy'], profile=PROFILE, grant=GRANT,
                  sourceHead=current_context['source_sha'],
                  historicalSource69=previous.v2.SOURCE69,
                  currentSources=source_pair, expectedRoles=roles_pin,
                  originalRust75SHA256=digest(canonical(rust)),
                  originalProgram67SHA256=digest(canonical(programs)),
                  originalProgramCount=67, captureIndex=index_pin,
                  runtimeWrapper=wrapper_pin, historyBridge=bridge.activation(),
                  qualified=False)
    bodies = {FUTURE[5]: current_sources[1], FUTURE[4]: signature,
              FUTURE[2]: body(policy)}
    policy_out = pin(FUTURE[2], bodies[FUTURE[2]])
    issuance = dict(schema=SCHEMAS['issuance'], profile=PROFILE,
                    grant=GRANT, signedSubject=subject_pin,
                    delegationSignature=signature_pin, key=key_pin,
                    policy=policy_out, currentSources=source_pair,
                    originalRust75SHA256=policy['originalRust75SHA256'],
                    originalProgram67SHA256=policy['originalProgram67SHA256'],
                    originalProgramCount=67, qualified=False,
                    historyBridge=bridge.activation(),
                    cryptographicVerificationPerformed=False,
                    externalRootCallerVerificationRequired=True)
    bodies[FUTURE[3]] = body(issuance)
    q = dict(originalSeven=wrapper_pin, nativeSourceV2=native_pin,
             rootPolicy=policy_out, issuance=pin(FUTURE[3], bodies[FUTURE[3]]))
    admission = copy.deepcopy(template)
    admission.update(schema=SCHEMAS['admission'], fixedProfile=PROFILE,
                     rootIdentity=root_identity, historyAdmission=history_pin,
                     qualification=q, sourceContext=source_pair,
                     qualified=False)
    bodies[FUTURE[0]] = body(admission)
    bodies[FUTURE[1]] = body(dict(schema=SCHEMAS['reproduction'],
        profile=PROFILE, admissionSHA256=digest(bodies[FUTURE[0]]),
        historyReproduction=native_pin, context=copy.deepcopy(current_context),
        qualified=False))
    bodies[FUTURE[6]] = body(dict(schema=SCHEMAS['map'], profile=PROFILE,
        current_sources=current_pin, expected_roles=roles,
        archived_capture=archive_pin, qualification_pins=q,
        sourceContext=source_pair, qualified=False))
    need(set(bodies) == set(FUTURE) and all(len(raw) <= 4 * 1024**2
         for raw in bodies.values()), 'exact bounded seven-body output required')
    pins = {path: pin(path, raw) for path, raw in bodies.items()}
    return dict(status='UNQUALIFIED_PR841_SEVEN_BODY_CANDIDATE',
                bodies=bodies, pins=pins, qualification_pins=q,
                authority_map=pins[FUTURE[6]], originalRust75=75,
                originalPrograms=67, qualified=False,
                source430Issued=False, cryptographicVerificationPerformed=False)


def validate(result, *, expected_roles):
    """Consume seven bodies against the caller's authenticated role file."""
    roles_pin, roles = unpack(expected_roles, limit=1024**2)
    need(type(result) is dict and result.get('status') ==
         'UNQUALIFIED_PR841_SEVEN_BODY_CANDIDATE'
         and result.get('qualified') is False
         and result.get('source430Issued') is False
         and result.get('cryptographicVerificationPerformed') is False
         and set(result['bodies']) == set(FUTURE)
         and result['pins'] == {path: pin(path, raw)
                                for path, raw in result['bodies'].items()}
         and result['authority_map'] == result['pins'][FUTURE[6]],
         'unqualified complete PR841 candidate required')
    values = {path: decode(raw) for path, raw in result['bodies'].items()
              if path != FUTURE[4]}
    policy, issuance = values[FUTURE[2]], values[FUTURE[3]]
    admission, reproduction, mapping = (values[FUTURE[i]] for i in (0, 1, 6))
    need(policy['schema'] == SCHEMAS['policy']
         and issuance['schema'] == SCHEMAS['issuance']
         and admission['schema'] == SCHEMAS['admission']
         and reproduction['schema'] == SCHEMAS['reproduction']
         and mapping['schema'] == SCHEMAS['map']
         and all(v['profile'] == PROFILE for v in
                 (policy, issuance, reproduction, mapping))
         and issuance['policy'] == result['pins'][FUTURE[2]]
         and issuance['delegationSignature']['sha256'] == digest(result['bodies'][FUTURE[4]])
         and admission['qualification']['issuance'] == result['pins'][FUTURE[3]]
         and admission['qualification']['rootPolicy'] == result['pins'][FUTURE[2]]
         and reproduction['admissionSHA256'] == result['pins'][FUTURE[0]]['sha256']
         and mapping['qualification_pins'] == admission['qualification']
         and mapping['current_sources'] == result['pins'][FUTURE[5]]
         and policy['expectedRoles'] == roles_pin
         and mapping['expected_roles'] == roles
         and policy['currentSources'] == issuance['currentSources']
         == admission['sourceContext'] == mapping['sourceContext']
         and policy['currentSources']['currentSources'] == result['pins'][FUTURE[5]]
         and policy['historyBridge'] == issuance['historyBridge'] == bridge.activation()
         and policy['originalProgramCount'] == 67
         and re.fullmatch('[0-9a-f]{64}', policy['originalRust75SHA256'])
         and re.fullmatch('[0-9a-f]{64}', policy['originalProgram67SHA256'])
         and issuance['originalRust75SHA256'] == policy['originalRust75SHA256']
         and issuance['originalProgram67SHA256'] == policy['originalProgram67SHA256']
         and issuance['originalProgramCount'] == 67
         and result['originalRust75'] == 75
         and result['originalPrograms'] == 67
         and all(v.get('qualified') is False for v in
                 (policy, issuance, admission, reproduction, mapping)),
         'PR841 seven-body DAG or scope differs')
    return dict(status='VALID_UNQUALIFIED_PR841_SEVEN_BODY_CANDIDATE',
                originalRust75=result['originalRust75'],
                originalPrograms=result['originalPrograms'],
                qualified=False, source430Issued=False)
