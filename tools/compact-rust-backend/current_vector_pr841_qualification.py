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

"""Closed PR841 native Vector qualification for the original 25 + 31 owners.

Records are observations. Only the separate closed Root entry may issue or
check a qualified view, after Source430, service, material and owner checks.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys

import current_vector_qualification as old

ROOT = Path(__file__).resolve().parents[2]
PROFILE = 'pr841-runtime120-v1'
SOURCE69 = old.CURRENT_SOURCE69
RUNTIME120 = '1b08e84a9ae17d4886f4879c77d2b8512d18428e614a331a116f87c2afb2e549'
COHORT_SCHEMA = 'fixed-pr841-runtime120-native-cohort/v1'
INPUT_SCHEMA = 'finite-pr841-vector-native-job-inputs/v1'
ADMISSION_SCHEMA = 'finite-pr841-vector-native-invocation-admission/v1'
VIEW_SCHEMA = 'finite-pr841-vector-activation-view/v1'
COHORT_PATH = '.github/vector-native-pr841-v1/cohort-context.json'
ROLES = {'subject', 'signature', 'expectedRoles', 'callerReceipt', 'admission', 'reproduction', 'map'}
COUNTS = {'compilerSources': 69, 'runtimeSources': 120, 'contextSources': 189,
          'originalVectorCases': 56, 'originalOwnerFamilies': 2}
COHORT_KEYS = {'schema', 'profile', 'source69SHA256', 'runtime120SHA256',
               'counts', 'sourceCandidate', 'sourceView', 'tsRuntime',
               'vectorTable', 'originalOwnerSources', 'expectations', 'source430',
               'refusalTable', 'qualified'}


def need(value, message):
    old.require(value, message)


def pin(value):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256', 'mode'},
         'complete PR841 body/mode pin required')
    return value


def admission_shape(value):
    need(type(value) is dict and set(value) == {'schema', 'profile', 'context',
        'cohortContext', 'source430Authority', 'source430Transfer',
        'producer', 'nativeLegacy', 'workflow'}
        and value['schema'] == ADMISSION_SCHEMA and value['profile'] == PROFILE,
        'exact PR841 completed admission required')
    old.context(value['context'])
    need(pin(value['cohortContext'])['path'] == COHORT_PATH,
         'signed PR841 cohort role required')
    need(type(value['source430Authority']) is dict and
         set(value['source430Authority']) == ROLES,
         'seven independent Source430 authority roles required')
    for value_pin in (*value['source430Authority'].values(), value['producer'],
                      value['nativeLegacy'], value['source430Transfer'],
                      *value['workflow'].values()):
        pin(value_pin)
    need(type(value['workflow']) is dict and set(value['workflow']) ==
         {'source', 'run', 'jobs', 'inputs'}, 'four native service pins required')
    return value


def cohort_shape(value):
    need(type(value) is dict and set(value) == COHORT_KEYS and
         value['schema'] == COHORT_SCHEMA and value['profile'] == PROFILE and
         value['qualified'] is False and value['source69SHA256'] == SOURCE69 and
         value['runtime120SHA256'] == RUNTIME120 and value['counts'] == COUNTS,
         'exact signed PR841 runtime120 cohort required')
    need(value['vectorTable'] == old.PR831_BASE and
         value['refusalTable'] == old.CURRENT_REFUSAL,
         'exact original Vector table and current 14-refusal body required')
    need(type(value['source430']) is dict and set(value['source430']) ==
         {'subject', 'signature', 'expectedRoles'}, 'signed Source430 roles required')
    need(type(value['originalOwnerSources']) is dict and
         set(value['originalOwnerSources']) == {'product', 'literal'},
         'both original owner source roles required')
    for role, count, path in (('product', 25, 'check_stateful_product_vector_widening.py'),
                              ('literal', 31, 'check_direct_stateful_vector_literal_returns.py')):
        row = value['originalOwnerSources'][role]
        need(type(row) is dict and set(row) == {'originalCases', 'source'} and
             row['originalCases'] == count and
             pin(row['source'])['path'] == 'tools/compact-rust-backend/' + path,
             'original owner source/case role differs')
    need(type(value['expectations']) is dict and
         set(value['expectations']) == {'raw', 'sdk', 'vectorX86'},
         'complete independently signed expectation roles required')
    for row in value['expectations'].values():
        need(type(row) is dict and set(row) == {'subject', 'signature'},
             'signed expectation pair required')
        pin(row['subject']); pin(row['signature'])
    for name in ('sourceCandidate', 'sourceView', 'tsRuntime', 'vectorTable',
                 'refusalTable'):
        pin(value[name])
    for row in value['source430'].values():
        pin(row)
    return value


def _source430_authority(root, admission, cohort):
    roles = admission['source430Authority']
    need({name: roles[name] for name in cohort['source430']} == cohort['source430'],
         'Source430 native and cohort subjects differ')
    boot = globals().get('__current75_bootstrap__')
    need(boot is not None and boot.isolated(),
         'closed PR841 Root entry required for Source430 replay')
    environment = dict(os.environ)
    inputs = environment.get('COMPACT_PR841_SOURCE430_INPUTS_ROOT')
    archive = environment.get('COMPACT_PR841_SOURCE430_ARTIFACT_ZIP')
    token = environment.get('GH_TOKEN') or environment.get('GITHUB_TOKEN')
    need(inputs and archive and token,
         'physical Source430 transfer and read-only service token required')
    import authorize_native_vector_pr841 as caller
    import source430_pr841_transfer as transfer
    session = caller.previous.Session(600)
    try:
        policy, verified = caller.authenticated_policy(
            session, admission['context'], environment)
        need(verified.get('verificationMethod') ==
             'GPGV_EXACT_PINNED_PUBLIC_KEYRING',
             'fresh PR841 Root signature required')
        need({key: admission['cohortContext'][key] for key in
              ('path', 'bytes', 'sha256')} == policy['inputs']['cohortContext'],
             'completed cohort differs from signed PR841 Root input')
        for role, signed in (('subject', 'source430Subject'),
                             ('signature', 'source430Signature'),
                             ('expectedRoles', 'source430ExpectedRoles')):
            need({key: roles[role][key] for key in ('path', 'bytes', 'sha256')}
                 == policy['inputs'][signed],
                 'completed Source430 role differs from signed PR841 Root input')
        evidence = old.Evidence(root)
        retained = evidence.obj(admission['source430Transfer'])
        evidence.final()
        artifact = retained.get('artifact')
        need(retained.get('schema') ==
             'pr841-source430-cross-job-transfer-receipt/v1' and
             retained.get('context') == admission['context'] and
             retained.get('qualified') is False and
             type(artifact) is dict and type(artifact.get('id')) is str and
             type(artifact.get('sha256')) is str and
             re.fullmatch('[0-9a-f]{64}', artifact['sha256']),
             'pinned Source430 artifact identity required')
        request = dict(artifactID=artifact['id'],
                       artifactDigest='sha256:' + artifact['sha256'],
                       artifactZIP=archive, inputsRoot=inputs)
        fresh = transfer.candidate(root, request, policy, admission['context'],
            api=lambda path: caller.previous.api(path, token, session.check),
            check=session.check)
        replay = old.Evidence(root)
        need(fresh['roles'] == roles and
             caller.previous.data(fresh['transfer']) ==
                 replay.read(admission['source430Transfer']),
             'fresh Source430 service transfer differs from native admission')
        external = Path(inputs)
        index_pin = dict(policy['source430Transfer']['staticIndex'], mode='100444')
        current_name = transfer.render.FUTURE[5]
        current_pin = dict(fresh['transfer']['outputs'][current_name], mode='100444')
        need(index_pin['path'] == transfer.STATIC[1] and
             current_pin['path'] == current_name,
             'signed Source430 dependency roster pins differ')
        static_evidence = old.Evidence(external)
        index_body = static_evidence.read(index_pin)
        current_body = replay.read(current_pin)
        _, static_rows = transfer.static.index_rows(index_body)
        current = transfer.render.decode(current_body)
        static_evidence.final()
        replay.final()
        session.finish_metadata()
        dependencies = {root / archive, root / admission['source430Transfer']['path'],
                        *(external / name for name in (*transfer.STATIC, transfer.RECEIPT)),
                        *(root / name for name in transfer.render.FUTURE),
                        *(root / name for name in (transfer.SUBJECT, transfer.SIGNATURE,
                                                  transfer.KEY, transfer.ROLES)),
                        *(root / row['path'] for row in current['rows'])}
        dependencies.update(external / name if name in transfer.static.CONTROLS
                            else root / name for name in static_rows)
        return dependencies
    finally:
        session.close()


def _cohort(evidence, admission):
    cohort = cohort_shape(evidence.obj(admission['cohortContext']))
    for name in ('sourceCandidate', 'sourceView', 'tsRuntime', 'vectorTable',
                 'refusalTable'):
        evidence.read(cohort[name])
    for row in cohort['originalOwnerSources'].values():
        evidence.read(row['source'])
    for row in cohort['expectations'].values():
        evidence.read(row['subject']); evidence.read(row['signature'])
    for row in cohort['source430'].values():
        evidence.read(row)
    import current_vector_refusals as refusals
    need(refusals.TABLE == cohort['refusalTable']['path'] and
         refusals.TABLE_SHA256 == cohort['refusalTable']['sha256'],
         'current 14-refusal implementation differs')
    evidence.dependencies.update(refusals.inputs())
    return cohort


def native_service(evidence, admission, cohort, producer, legacy):
    workflow = admission['workflow']
    need(workflow['source']['path'] == '.github/workflows/build-compiler.yml' and
         legacy['workflow'] == workflow, 'exact native workflow role required')
    text = evidence.read(workflow['source']).decode()
    committed = subprocess.run(['git', 'show', admission['context']['source_sha'] +
         ':' + workflow['source']['path']], cwd=evidence.root, check=True,
         stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15).stdout
    need(committed == text.encode(), 'workflow differs from execution-head Git body')
    def block(name):
        match = re.search(r'(?m)^  ' + re.escape(name) +
            r':\n(.*?)(?=^  [A-Za-z0-9_-]+:|\Z)', text, re.S)
        need(match is not None, 'required native workflow job missing: ' + name)
        return match[1]
    native = block(old.NATIVE_REQUIRED_JOB)
    need('    name: ' + old.NATIVE_JOB_NAME + '\n' in native and
         '    runs-on: ubuntu-latest\n' in native and
         'continue-on-error:' not in native and
         'check_stateful_product_vector_widening' in native and
         'check_direct_stateful_vector_literal_returns' in native,
         'required native original-owner job changed')
    for name, minimum in ((old.NATIVE_REQUIRED_JOB,
            {'license-check', 'source-preflight', 'compiler-linux', 'fixture-freshness'}),
            ('component-vector-proof', {old.NATIVE_REQUIRED_JOB}),
            ('complete', old.OLD_REQUIRED_JOBS | {old.NATIVE_REQUIRED_JOB})):
        match = re.search(r'(?m)^    needs: \[([^\]\n]+)\]$', block(name))
        need(match is not None and minimum <= {part.strip() for part in match[1].split(',')},
             'required native job DAG changed: ' + name)
    need(re.search(r'(?m)^    if:', native) is None and
         'native_vector_pr841_closed_entry.py issue' in block('component-vector-proof'),
         'closed proof issuance or required native job absent')
    run, jobs, inputs = (evidence.obj(workflow[name]) for name in ('run', 'jobs', 'inputs'))
    head = old.workflow_run_identity(run, admission['context'], workflow['source']['path'],
                                     root=evidence.root)
    rows = jobs.get('jobs')
    need(type(rows) is list and jobs.get('total_count') == len(rows) and
         0 < len(rows) <= 128, 'whole same-attempt job snapshot required')
    found = [row for row in rows if row.get('name') == old.NATIVE_JOB_NAME]
    need(len(found) == 1, 'exactly one original-owner job required')
    row = found[0]
    ctx = admission['context']
    need(row.get('status') == 'completed' and row.get('conclusion') == 'success' and
         str(row.get('run_id')) == ctx['run_id'] and
         str(row.get('run_attempt')) == ctx['run_attempt'] and
         row.get('head_sha') == head and row.get('runner_id', 0) > 0 and
         'ubuntu-latest' in row.get('labels', []),
         'actual native original-owner service success required')
    need(type(inputs) is dict and set(inputs) == {'schema', 'profile', 'cohortContext',
         'source430Authority', 'source430Transfer', 'context', 'source69SHA256', 'recipe', 'owners',
         'workflowSHA256', 'jobID', 'producer'} and
         inputs['schema'] == INPUT_SCHEMA and inputs['profile'] == PROFILE and
         inputs['cohortContext'] == admission['cohortContext'] and
         inputs['source430Authority'] == admission['source430Authority'] and
         evidence.read(inputs['source430Transfer']) ==
             evidence.read(admission['source430Transfer']) and
         inputs['context'] == ctx and inputs['source69SHA256'] == SOURCE69 and
         inputs['recipe'] == producer['materials']['recipe'] and
         inputs['owners'] == legacy['owners'] and
         inputs['producer'] == admission['producer'] and
         inputs['workflowSHA256'] == workflow['source']['sha256'] and
         str(inputs['jobID']) == str(row.get('id')),
         'native job input/owner/material/Source430 roles differ')


def validate_completed(root, admission, *, expected_context=None):
    """Recheck complete native provenance; return physical dependencies, not a claim."""
    root = Path(root)
    admission_shape(admission)
    if expected_context is not None:
        need(admission['context'] == old.context(expected_context),
             'independent PR841 context differs')
    need(platform.system() == 'Linux' and platform.machine() == 'x86_64',
         'native Linux x86_64 consumer required')
    evidence = old.Evidence(root)
    cohort = _cohort(evidence, admission)
    transfer_paths = _source430_authority(root, admission, cohort)
    producer = evidence.obj(admission['producer'])
    legacy = evidence.obj(admission['nativeLegacy'])
    old.record_shape(producer, 'producer', admission['context'])
    old.record_shape(legacy, 'native-legacy', admission['context'])
    need(producer['source69SHA256'] == legacy['source69SHA256'] == SOURCE69 and
         legacy['producer'] == admission['producer'] and
         set(legacy['owners']) == {'product', 'literal'},
         'original producer/native owner source roles differ')
    owners = {name: evidence.obj(legacy['owners'][name]) for name in ('product', 'literal')}
    for name, value in owners.items():
        old.owner_observations(value, name, admission['context'], root=root)
    native_service(evidence, admission, cohort, producer, legacy)
    material, source, final_recipe = old.producer_material(evidence, producer,
                                                            admission['context'])
    finals = [old.owner_live(root, legacy['owners'][name], owners[name], name)
              for name in ('product', 'literal')]
    for value in owners.values():
        need(value['tree'] == source['sourceTree'], 'original owner/producer tree differs')
        need(all(row['command'][0] == material['nix']['output'] + '/bin/compactc-scheme'
                 for row in value['commands'] if row['label'].startswith('independent-')),
             'original generation did not use admitted Scheme sibling')
        for tool in (p for p in material['packageFiles'] if p['path'].endswith(
                     ('/bin/compactc', '/bin/compactc-scheme'))):
            need(value['tools'].get(tool['path']) == tool['sha256'],
                 'original owner package tool differs')
    final_recipe()
    for final in finals:
        evidence.dependencies.update(final.paths)
        final()
    evidence.final()
    return ({root / name for name in evidence.pins} |
            {Path(p) for p in evidence.dependencies} | transfer_paths)


def _external(evidence, name, sha):
    path = Path(name)
    need(path.is_absolute() and path.is_relative_to(evidence.root),
         'PR841 invocation outside actual checkout')
    state = path.lstat()
    return evidence.obj(dict(path=path.relative_to(evidence.root).as_posix(),
        bytes=state.st_size, sha256=sha,
        mode='100' + format(stat.S_IMODE(state.st_mode), '03o')))


def view_shape(value, admission_sha, admission, cohort):
    need(type(value) is dict and set(value) == {'schema', 'profile',
         'baseTableSHA256', 'cohortContext', 'invocationAdmissionSHA256', 'slots'} and
         value['schema'] == VIEW_SCHEMA and value['profile'] == PROFILE and
         value['baseTableSHA256'] == old.PR831_BASE['sha256'] and
         value['cohortContext'] == admission['cohortContext'] and
         value['invocationAdmissionSHA256'] == admission_sha and
         type(value['slots']) is dict and set(value['slots']) == old.SLOTS and
         value['slots']['freshSource69Epoch'] == cohort['source69SHA256'],
         'exact PR841 issued activation view required')
    return value


def effective_data(base, view, cohort, admission_sha):
    """Pure projection for synthetic tests; no authority comes from this function."""
    cohort_shape(cohort)
    need(view['schema'] == VIEW_SCHEMA and view['profile'] == PROFILE and
         view['invocationAdmissionSHA256'] == admission_sha and
         set(view['slots']) == old.SLOTS and
         view['slots']['freshSource69Epoch'] == SOURCE69 and
         all(base['activation'][name] is None for name in old.SLOTS),
         'PR841 view or immutable base differs')
    data = json.loads(json.dumps(base))
    data['armState'] = old.BOUND
    data['activation'].update(view['slots'])
    data['activation']['currentRefusalTable'] = cohort['refusalTable']
    return data, old.digest(json.dumps(data, sort_keys=True, separators=(',', ':')).encode())


def issued_records(evidence, view, admission):
    """Bind qualified output bodies to the two checked unqualified inputs."""
    producer = evidence.obj(view['slots']['freshProducerDescriptor'])
    legacy = evidence.obj(view['slots']['nativeLegacyWorkflowBinding'])
    old.record_shape(producer, 'producer', admission['context'], qualified=True)
    old.record_shape(legacy, 'native-legacy', admission['context'], qualified=True)
    unqualified_producer = evidence.obj(admission['producer'])
    unqualified_legacy = evidence.obj(admission['nativeLegacy'])
    need(dict(producer, qualified=False) == unqualified_producer and
         dict(legacy, qualified=False, producer=admission['producer']) == unqualified_legacy and
         legacy['producer'] == view['slots']['freshProducerDescriptor'] and
         producer['source69SHA256'] == legacy['source69SHA256'] == SOURCE69,
         'issued records differ from authenticated original owner inputs')


def selected_effective_selection(base, *, root=ROOT, environment=None, qualify=True):
    env = os.environ if environment is None else environment
    need(env.get('COMPACT_VECTOR_QUALIFICATION_PROFILE') == PROFILE,
         'explicit PR841 profile required')
    for name in ('VIEW', 'VIEW_SHA256', 'CONTEXT', 'CONTEXT_SHA256'):
        need(env.get('COMPACT_VECTOR_QUALIFICATION_' + name),
             'complete PR841 pinned invocation required')
    bootstrap = globals().get('__current75_bootstrap__')
    if bootstrap is None:
        # Proof CLIs import this module directly. Delegate the actual read and
        # signature check to the exact pinned closed entry, never JSON alone.
        need(root == ROOT, 'closed PR841 selector requires actual checkout')
        command = ['/usr/bin/python3.14', '-I', '-S', '-B',
                   '.github/scripts/native_vector_pr841_closed_entry.py', 'check',
                   '--fixed-profile', PROFILE, '--context', env['COMPACT_VECTOR_QUALIFICATION_CONTEXT'],
                   '--context-sha256', env['COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256'],
                   '--table-sha256', old.PR831_BASE['sha256'],
                   '--view', env['COMPACT_VECTOR_QUALIFICATION_VIEW'],
                   '--view-sha256', env['COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256']]
        completed = subprocess.run(command, cwd=root, env=dict(env), stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, timeout=600, check=True)
        packet = old.decode(completed.stdout)
        need(set(packet) == {'data', 'epoch', 'dependencies'} and
             type(packet['dependencies']) is list and packet['data']['armState'] == old.BOUND,
             'closed PR841 selector packet differs')
        return packet['data'], packet['epoch'], [Path(p) for p in packet['dependencies']]
    bootstrap.check()
    evidence = old.Evidence(root)
    sha = env['COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256']
    admission = admission_shape(_external(evidence,
        env['COMPACT_VECTOR_QUALIFICATION_CONTEXT'], sha))
    cohort = _cohort(evidence, admission)
    need(env.get('COMPACT_CURRENT_READABLE_RAW_EPOCH') in
         (None, cohort['expectations']['raw']['subject']['sha256']),
         'mixed current RAW/PR841 cohort')
    view = view_shape(_external(evidence, env['COMPACT_VECTOR_QUALIFICATION_VIEW'],
        env['COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256']), sha, admission, cohort)
    need(old.decode(evidence.read(old.PR831_BASE)) == base,
         'immutable original 56-family base differs')
    data, epoch = effective_data(base, view, cohort, sha)
    dependencies = validate_completed(root, admission) if qualify else set()
    if qualify:
        issued_records(evidence, view, admission)
    evidence.final()
    return data, epoch, sorted(dependencies | {root / name for name in evidence.pins})


def issue_pair(request, output, *, root, admission, admission_sha):
    need(globals().get('__current75_bootstrap__') is not None,
         'closed PR841 Root entry required for issuance')
    admission_shape(admission)
    need(type(request) is dict and set(request) == {'producer', 'nativeLegacy'} and
         request == {key: admission[key] for key in request},
         'exact completed original-owner pair required')
    validate_completed(root, admission)
    output = Path(output)
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent and
         output.is_relative_to(Path(root) / old.RUNTIME_PREFIX),
         'exclusive ignored PR841 issuance directory required')
    evidence = old.Evidence(root)
    producer = dict(evidence.obj(request['producer']), qualified=True)
    legacy = dict(evidence.obj(request['nativeLegacy']), qualified=True)
    os.mkdir(output, 0o700)
    try:
        old.write_packet(producer, output / 'producer.json')
        raw = (output / 'producer.json').read_bytes()
        producer_pin = dict(path=(output / 'producer.json').relative_to(root).as_posix(),
                            bytes=len(raw), sha256=old.digest(raw), mode='100444')
        legacy['producer'] = producer_pin
        old.write_packet(legacy, output / 'native-legacy.json')
        raw = (output / 'native-legacy.json').read_bytes()
        legacy_pin = dict(path=(output / 'native-legacy.json').relative_to(root).as_posix(),
                          bytes=len(raw), sha256=old.digest(raw), mode='100444')
        cohort = cohort_shape(evidence.obj(admission['cohortContext']))
        view = dict(schema=VIEW_SCHEMA, profile=PROFILE,
                    baseTableSHA256=old.PR831_BASE['sha256'],
                    cohortContext=admission['cohortContext'],
                    invocationAdmissionSHA256=admission_sha,
                    slots=dict(freshProducerDescriptor=producer_pin,
                               nativeLegacyWorkflowBinding=legacy_pin,
                               freshSource69Epoch=SOURCE69))
        view_shape(view, admission_sha, admission, cohort)
        old.write_packet(view, output / 'activation-view.json')
        issued_records(evidence, view, admission)
        evidence.final()
        # Revisit the signed service, transfer and original owners after the
        # output writes. A changed premise cannot leave qualified records.
        validate_completed(root, admission)
        return producer, legacy, view
    except BaseException:
        shutil.rmtree(output)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('record', 'issue', 'check'))
    parser.add_argument('--fixed-profile', required=True, choices=(PROFILE,))
    parser.add_argument('--role', choices=tuple(old.SCHEMAS))
    for name in ('request', 'context', 'output', 'view'):
        parser.add_argument('--' + name, type=Path)
    for name in ('request-sha256', 'context-sha256', 'table-sha256', 'view-sha256'):
        parser.add_argument('--' + name)
    args = parser.parse_args(argv)
    need(os.environ.get('COMPACT_VECTOR_QUALIFICATION_PROFILE') == PROFILE,
         'explicit matching PR841 environment required')
    need(args.context and args.context_sha256, 'pinned PR841 invocation required')
    need(args.mode == 'record' or globals().get('__current75_bootstrap__') is not None,
         'closed PR841 Root entry required')
    evidence = old.Evidence(ROOT)
    invocation = _external(evidence, args.context, args.context_sha256)
    expected = old.context(invocation) if args.mode == 'record' else admission_shape(invocation)['context']
    if args.mode == 'record':
        need(args.request and args.request_sha256 and args.role and args.output,
             'complete unqualified PR841 record request required')
        old.write_observation(_external(evidence, args.request, args.request_sha256),
                              args.role, args.output, expected_context=expected)
    elif args.mode == 'issue':
        need(args.request and args.request_sha256 and args.output,
             'complete PR841 issuance request required')
        issue_pair(_external(evidence, args.request, args.request_sha256), args.output,
                   root=ROOT, admission=invocation, admission_sha=args.context_sha256)
    else:
        need(args.table_sha256 == old.PR831_BASE['sha256'] and
             args.view and args.view_sha256, 'pinned immutable PR841 table/view required')
        base = _external(evidence, ROOT / old.TABLE, args.table_sha256)
        data, epoch, paths = selected_effective_selection(base, root=ROOT)
        print(json.dumps(dict(data=data, epoch=epoch,
                              dependencies=[str(p) for p in paths])))
    evidence.final()


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError,
            subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
