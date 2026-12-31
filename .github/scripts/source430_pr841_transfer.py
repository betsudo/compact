#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Bounded, same-run PR841 Source430 fixture-to-Vector transfer.

The fixture issuer's reader is deliberately job and inode bound. This module
authenticates its *artifact*, then re-renders its seven bodies using the
issuer's recorded identity. It never impersonates the issuer job or turns
unqualified fixture bytes into proof authority.
"""

import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
from types import SimpleNamespace
import zipfile
from contextlib import redirect_stdout

import current_emission_history_bridge as bridge
import current_emission_derived_gate as history
import source430_pr841_reader as reader
import source430_pr841_render as render
import source430_pr841_policy as scope
import source430_static_transport as static
import source430_v2_evidence as v2
import current_vector_qualification as vector

SCHEMA = 'pr841-source430-cross-job-transfer/v1'
RECEIPT_SCHEMA = 'pr841-source430-cross-job-transfer-receipt/v1'
ARTIFACT_TEMPLATE = 'pr841-source430-{run_id}-{run_attempt}-{source_sha}'
PRODUCER_JOB = 'Original289 routes and current75 emission'
RECEIPT = 'caller-receipt.json'
SUBJECT = '.github/pr841-source430-fixture/delegation.json'
SIGNATURE = SUBJECT + '.asc'
KEY = render.previous.KEY['path']
ROLES = '.github/pr841-source430-fixture/expected-roles.json'
NATIVE_REPRO = (render.previous.v2.TOOLS +
                'tests/current-emission-native/ci-reproduction.json')
STATIC = (render.STATIC_TRANSPORT['staticArchive']['path'],
          render.STATIC_TRANSPORT['staticIndex']['path'],
          *sorted(static.CONTROLS))
MEMBERS = frozenset((*render.FUTURE, RECEIPT, SUBJECT, SIGNATURE, KEY, ROLES,
                     NATIVE_REPRO,
                     *STATIC))
MAX_ZIP = 128 * 1024**2
MAX_EXPANDED = 192 * 1024**2
MAX_METADATA = 4 * 1024**2


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(name, raw, *, mode=None):
    result = {'path': name, 'bytes': len(raw), 'sha256': digest(raw)}
    if mode is not None:
        result['mode'] = '100' + format(mode, '03o')
    return result


def file_digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def zip_identity(state):
    """Bind file identity and writable metadata, excluding read-only atime."""
    return (state.st_dev, state.st_ino, state.st_mode, state.st_nlink,
            state.st_uid, state.st_gid, state.st_size,
            state.st_mtime_ns, state.st_ctime_ns)


def require_unchanged_zip(path, before, expected_digest):
    """Refuse replacement or mutation across a second whole ZIP read."""
    need(zip_identity(path.lstat()) == zip_identity(before),
         'PR841 fixture ZIP identity changed after service')
    need(file_digest(path) == expected_digest,
         'PR841 fixture ZIP digest changed after service')
    need(zip_identity(path.lstat()) == zip_identity(before),
         'PR841 fixture ZIP identity changed during second digest')


def ordinary_parents(root, name):
    current = Path(root)
    for part in Path(name).parts[:-1]:
        current /= part
        if current.exists():
            state = current.lstat()
            need(stat.S_ISDIR(state.st_mode) and not stat.S_ISLNK(state.st_mode),
                 'ordinary PR841 transfer parent required')


def contract(context):
    return dict(schema=SCHEMA, producerJob='fixture-freshness',
                artifactNameTemplate=ARTIFACT_TEMPLATE,
                staticArchive=render.STATIC_TRANSPORT['staticArchive'],
                staticIndex=render.STATIC_TRANSPORT['staticIndex'])


def service(root, context, artifact_id, artifact_digest, artifact, run, jobs, zip_path):
    """Require one completed producer and exact service ZIP custody."""
    v2.current_context(context, context['source_sha'])
    need(type(artifact_id) is str and re.fullmatch('[1-9][0-9]*', artifact_id),
         'positive Source430 transfer artifact ID required')
    need(type(artifact_digest) is str and
         re.fullmatch('sha256:[0-9a-f]{64}', artifact_digest),
         'independent upload-artifact digest required')
    expected = ARTIFACT_TEMPLATE.format(**context)
    need(type(run) is dict and str(run.get('id')) == context['run_id']
         and str(run.get('run_attempt')) == context['run_attempt']
         and run.get('path') == scope.WORKFLOW
         and run.get('repository', {}).get('full_name') == context['repository'],
         'same-head Source430 workflow run required')
    service_head = vector.workflow_run_identity(run, context, scope.WORKFLOW,
                                                root=Path(root))
    need(type(jobs) is dict and type(jobs.get('total_count')) is int
         and 0 < jobs['total_count'] <= 128 and type(jobs.get('jobs')) is list
         and len(jobs['jobs']) == jobs['total_count']
         and len({row.get('id') for row in jobs['jobs']}) == jobs['total_count'],
         'complete same-attempt Source430 job roster required')
    producers = [row for row in jobs['jobs'] if row.get('name') == PRODUCER_JOB]
    need(len(producers) == 1, 'one Source430 fixture producer required')
    producer = producers[0]
    need(type(producer.get('id')) is int and producer['id'] > 0
         and str(producer.get('run_id')) == context['run_id']
         and str(producer.get('run_attempt')) == context['run_attempt']
         and producer.get('head_sha') == service_head
         and type(producer.get('runner_id')) is int
         and producer['runner_id'] > 0
         and 'ubuntu-latest' in producer.get('labels', [])
         and producer.get('status') == 'completed'
         and producer.get('conclusion') == 'success',
         'successful exact-attempt Source430 fixture job required')
    need(type(artifact) is dict and str(artifact.get('id')) == artifact_id
         and artifact.get('name') == expected and artifact.get('expired') is False
         and str(artifact.get('workflow_run', {}).get('id')) == context['run_id']
         and artifact['workflow_run'].get('head_sha') == service_head
         and type(artifact.get('size_in_bytes')) is int
         and 0 < artifact['size_in_bytes'] <= MAX_ZIP,
         'same-run PR841 fixture artifact identity required')
    path = Path(zip_path)
    state = path.lstat()
    need(stat.S_ISREG(state.st_mode) and state.st_nlink == 1
         and state.st_size == artifact['size_in_bytes'] and state.st_size <= MAX_ZIP,
         'bounded ordinary Source430 ZIP required')
    with path.open('rb') as stream:
        zip_digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    need(artifact.get('digest') == artifact_digest == 'sha256:' + zip_digest,
         'service Source430 ZIP digest differs')
    return dict(artifact=dict(id=artifact_id, name=expected,
                              bytes=state.st_size, sha256=zip_digest),
                producer=dict(id=producer['id'], name=producer['name'],
                              runID=context['run_id'],
                              runAttempt=context['run_attempt'],
                              headSHA=service_head,
                              conclusion='success'))


def members(zip_path):
    """Read every exact member, bounding compressed and expanded bodies."""
    result = {}
    total = 0
    with zipfile.ZipFile(zip_path) as archive:
        need(not archive.comment and len(archive.infolist()) == len(MEMBERS),
             'exact PR841 fixture ZIP census required')
        for info in archive.infolist():
            name = info.filename
            need(name in MEMBERS and name not in result and not info.is_dir()
                 and info.flag_bits & 1 == 0
                 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                 and stat.S_IMODE(info.external_attr >> 16) == 0o644
                 and not info.comment and not info.extra,
                 'exact ordinary PR841 fixture ZIP member required')
            limit = render.STATIC_TRANSPORT['staticArchive']['bytes'] if name == STATIC[0] else MAX_METADATA
            need(0 < info.file_size <= limit and info.compress_size <= MAX_ZIP,
                 'bounded PR841 fixture ZIP member required')
            total += info.file_size
            need(total <= MAX_EXPANDED, 'bounded PR841 fixture expansion required')
            chunks = []
            count = 0
            with archive.open(info) as stream:
                while chunk := stream.read(1024**2):
                    count += len(chunk)
                    need(count <= info.file_size, 'PR841 ZIP member growth')
                    chunks.append(chunk)
            need(count == info.file_size, 'whole PR841 ZIP member required')
            result[name] = b''.join(chunks)
    need(set(result) == MEMBERS, 'complete PR841 fixture ZIP namespace required')
    return result


def whole(root, value, *, limit=MAX_METADATA):
    return reader.pin(root, value, limit=limit)


def fixture_native_source(admission, bodies):
    """Use the fixture job's authenticated Source-v2, never the consumer job's."""
    source = admission['qualification']['nativeSourceV2']
    need(source['path'] == NATIVE_REPRO
         and pin(NATIVE_REPRO, bodies[NATIVE_REPRO]) == source,
         'fixture Source-v2 body differs from signed Source430 admission')
    return source, bodies[NATIVE_REPRO]


def materialize_inputs(inputs_root, bodies):
    """Copy only fixed external assets; repeat calls must see the same bytes."""
    inputs_root = Path(inputs_root)
    need(inputs_root.is_absolute() and inputs_root.resolve(strict=True) == inputs_root,
         'canonical external PR841 input root required')
    for name in STATIC + (RECEIPT,):
        path = inputs_root / name
        ordinary_parents(inputs_root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            state = path.lstat()
            need(stat.S_ISREG(state.st_mode) and state.st_nlink == 1
                 and stat.S_IMODE(state.st_mode) == 0o444
                 and path.read_bytes() == bodies[name],
                 'retained PR841 transfer input changed')
        else:
            with path.open('xb') as stream:
                stream.write(bodies[name])
            path.chmod(0o444)
    need({p.relative_to(inputs_root).as_posix() for p in inputs_root.rglob('*')
          if p.is_file()} == set(STATIC) | {RECEIPT},
         'exact external PR841 transfer input namespace required')


def candidate(root, request, policy, context, *, api, check):
    """Return seven full pins and an independently bounded transfer receipt."""
    root = Path(root)
    need(type(request) is dict and set(request) ==
         {'artifactID', 'artifactDigest', 'artifactZIP', 'inputsRoot'}
         and type(policy) is dict and policy.get('source430Transfer') == contract(context)
         and root.is_absolute() and root.resolve(strict=True) == root,
         'signed PR841 cross-job transfer contract required')
    v2.current_context(context, context['source_sha'])
    need(os.environ.get('GITHUB_ACTIONS') == 'true'
         and os.environ.get('GITHUB_REPOSITORY') == context['repository']
         and os.environ.get('GITHUB_SHA') == context['source_sha']
         and os.environ.get('GITHUB_RUN_ID') == context['run_id']
         and os.environ.get('GITHUB_RUN_ATTEMPT') == context['run_attempt']
         and os.environ.get('GITHUB_JOB') in
             ('current-vector-native-legacy', 'component-vector-proof')
         and os.environ.get('GITHUB_WORKFLOW_REF') ==
             context['repository'] + '/' + scope.WORKFLOW + '@' +
             os.environ.get('GITHUB_REF', ''),
         'actual downstream native Vector audience required')
    zip_name = request['artifactZIP']
    render.previous.v2.relative(zip_name)
    zip_path = root / zip_name
    need(zip_path.resolve(strict=True) == zip_path
         and zip_name.startswith('target/current-vector-qualification/'),
         'fixed ignored PR841 ZIP location required')
    inputs_root = Path(request['inputsRoot'])
    need(inputs_root.is_absolute() and inputs_root.resolve(strict=True) == inputs_root
         and inputs_root != root and root not in inputs_root.parents
         and inputs_root not in root.parents,
         'disjoint external PR841 static input root required')
    check()
    base = f"repos/{context['repository']}/actions/runs/{context['run_id']}/attempts/{context['run_attempt']}"
    run = api(base)
    jobs = api(base + '/jobs?per_page=100&page=1')
    if len(jobs.get('jobs', [])) < jobs.get('total_count', 0):
        second = api(base + '/jobs?per_page=100&page=2')
        need(second.get('total_count') == jobs.get('total_count'),
             'Source430 service job roster changed')
        jobs = dict(total_count=jobs['total_count'], jobs=jobs['jobs'] + second['jobs'])
    artifact = api(f"repos/{context['repository']}/actions/artifacts/{request['artifactID']}")
    zip_state = zip_path.lstat()
    custody = service(root, context, request['artifactID'], request['artifactDigest'],
                      artifact, run, jobs, zip_path)
    bodies = members(zip_path)
    require_unchanged_zip(zip_path, zip_state, custody['artifact']['sha256'])
    check()
    need(pin(STATIC[0], bodies[STATIC[0]]) == render.STATIC_TRANSPORT['staticArchive']
         and pin(STATIC[1], bodies[STATIC[1]]) == render.STATIC_TRANSPORT['staticIndex'],
         'fixed external PR841 static transport differs')
    index, static_rows = static.index_rows(bodies[STATIC[1]])
    controls = {name: bodies[name] for name in static.CONTROLS}
    for name in static.CONTROLS:
        need(pin(name, bodies[name]) == static_rows[name],
             'fixed PR841 static control differs')
    static.controls_contract(controls, index, static_rows)
    materialize_inputs(inputs_root, bodies)
    if not (root / render.PREFIX.rstrip('/')).exists():
        with redirect_stdout(io.StringIO()) as output:
            static.install(SimpleNamespace(root=root, archive=inputs_root / STATIC[0],
                          index=inputs_root / STATIC[1],
                          archive_sha256=render.STATIC_TRANSPORT['staticArchive']['sha256'],
                          index_sha256=render.STATIC_TRANSPORT['staticIndex']['sha256']))
        need('INSTALLED_UNARMED_SOURCE430_STATIC108_SIDECAR_CHECK_ONLY' in
             output.getvalue(), 'actual fixed static108 installation required')
    for name, role in static_rows.items():
        location = inputs_root if name in static.CONTROLS else root
        reader.static_role(location, role)
    namespace = set(history.legacy.directory_files(root, render.PREFIX.rstrip('/')))
    need(namespace == {n for n in static_rows if n.startswith(render.PREFIX)}
         or namespace == {n for n in static_rows if n.startswith(render.PREFIX)} |
            set(render.FUTURE), 'exact installed Source430 namespace required')
    for name in (SUBJECT, SIGNATURE, KEY, ROLES):
        need(whole(root, pin(name, bodies[name]), limit=1024**2) == bodies[name],
             'artifact and downstream signed input differ')
    subject_pin = pin(SUBJECT, bodies[SUBJECT])
    signature_pin = pin(SIGNATURE, bodies[SIGNATURE])
    key_pin = pin(KEY, bodies[KEY])
    subject = reader.signed_subject(root, subject_pin, signature_pin, key_pin)
    import authorize_current_emission_corpus as delegated_tools
    tools_before = reader.system_tools_contract(subject, delegated_tools)
    need(subject['schema'] == scope.SUBJECT_SCHEMA
         and subject['profile'] == render.PROFILE
         and subject['repository'] == context['repository']
         and subject['workflow']['path'] == scope.WORKFLOW
         and subject['workflow']['job'] == scope.JOB
         and subject['expectedRoles'] == pin(ROLES, bodies[ROLES])
         and subject_pin == policy['inputs']['source430Subject']
         and signature_pin == policy['inputs']['source430Signature']
         and pin(ROLES, bodies[ROLES]) == policy['inputs']['source430ExpectedRoles'],
         'signed Source430 subject and native delegation differ')
    workflow_pin = {k: subject['workflow'][k] for k in ('path', 'bytes', 'sha256')}
    whole(root, workflow_pin)
    for role in (subject['bootstrap'], subject['caller'], *subject['code'].values(),
                 *bridge.AUTHORITY_PINS, *bridge.READABLE75_PINS.values()):
        whole(root, role)
    need(bridge.pin_bytes(root, subject['sourceCandidate'])
         and subject['systemTools'], 'physical signed Source430 roles required')
    receipt = render.decode(bodies[RECEIPT])
    need(type(receipt) is dict and receipt.get('schema') ==
         'root-delegated-pr841-runtime120-hydration-caller-receipt/v1'
         and receipt.get('context') == context
         and receipt.get('qualified') is False
         and receipt.get('source430Issued') is False
         and receipt.get('originalRust75') == 75
         and receipt.get('originalPrograms') == 67
         and type(receipt.get('rootIdentity')) is list,
         'same-context unqualified issuer caller receipt required')
    delegation = receipt.get('delegation')
    need(type(delegation) is dict
         and delegation.get('verificationMethod') ==
             'GPGV_EXACT_PINNED_PUBLIC_KEYRING'
         and delegation.get('fingerprint') == render.previous.KEY['fingerprint']
         and delegation.get('keySHA256') == key_pin['sha256']
         and delegation.get('policySHA256') == subject_pin['sha256']
         and delegation.get('signatureSHA256') == signature_pin['sha256'],
         'actual issuer F885 verification receipt required')
    current_pin = pin(render.FUTURE[5], bodies[render.FUTURE[5]])
    current = render.decode(bodies[render.FUTURE[5]])
    roles_pin = pin(ROLES, bodies[ROLES])
    roles = render.decode(bodies[ROLES])
    need(current.get('executionCommit') == context['source_sha']
         and len(current['rows']) == len(roles) <= render.LIMIT
         and {row['path']: row['role'] for row in current['rows']} == roles,
         'complete downstream current source roster required')
    v2.authenticate_current(root, current, context['source_sha'],
                            history_overlay=True, fixed_profile='source430')
    for row in current['rows']:
        value = {k: row[k] for k in ('path', 'bytes', 'sha256')}
        whole(root, value)
        need(stat.S_IMODE((root / row['path']).lstat().st_mode) == row['mode'],
             'downstream current source mode differs')
    admission = render.decode(bodies[render.FUTURE[0]])
    q = admission['qualification']
    native_source_v2 = fixture_native_source(admission, bodies)
    scheme = render.decode(whole(root, next(
        {k: row[k] for k in ('path', 'bytes', 'sha256')}
        for row in current['rows'] if row['path'] == '.github/scheme-ci/current.json')))
    compiler69 = [{k: row[k] for k in ('path', 'bytes', 'sha256')}
                  for row in scheme['source69']]
    arguments = dict(root_identity=receipt['rootIdentity'], current_context=context,
        source_candidate=(subject['sourceCandidate'], whole(root, subject['sourceCandidate'])),
        compiler69=compiler69, history_admission=admission['historyAdmission'],
        native_source_v2=native_source_v2,
        current_sources=(current_pin, bodies[render.FUTURE[5]]),
        expected_roles=(roles_pin, bodies[ROLES]),
        historical_roles=(render.HISTORICAL_ROLES, whole(root, render.HISTORICAL_ROLES)),
        archived_capture=subject['inputs']['archivedCapture'],
        static_template=(static_rows['controls/source430-admission-template.UNARMED.json'],
                         controls['controls/source430-admission-template.UNARMED.json']),
        sidecar=(subject['inputs']['sidecar'], whole(root, subject['inputs']['sidecar'])),
        capture_index=(subject['inputs']['captureIndex'], whole(root, subject['inputs']['captureIndex'])),
        runtime_wrapper=(q['originalSeven'], whole(root, q['originalSeven'])),
        delegation_policy=(subject_pin, bodies[SUBJECT]),
        delegation_signature=(signature_pin, bodies[SIGNATURE]),
        key=(key_pin, bodies[KEY]))
    expected = render.render(**arguments)
    render.validate(expected, expected_roles=(roles_pin, bodies[ROLES]))
    need(all(expected['bodies'][name] == bodies[name] for name in render.FUTURE)
         and receipt['outputs'] == expected['pins']
         and receipt['qualificationPins'] == expected['qualification_pins']
         and receipt['currentSources'] == current_pin,
         'artifact seven bodies differ from signed issuer inputs')
    for name in render.FUTURE:
        path = root / name
        ordinary_parents(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            state = path.lstat()
            need(stat.S_ISREG(state.st_mode) and state.st_nlink == 1
                 and stat.S_IMODE(state.st_mode) == 0o444
                 and path.read_bytes() == bodies[name],
                 'downstream Source430 output changed')
        else:
            with path.open('xb') as stream:
                stream.write(bodies[name])
            path.chmod(0o444)
    outputs = expected['pins']
    transfer = dict(schema=RECEIPT_SCHEMA, context=context, artifact=custody['artifact'],
        producer=custody['producer'], issuerRootIdentity=receipt['rootIdentity'],
        issuerCallerReceipt=pin(RECEIPT, bodies[RECEIPT]),
        source430=dict(subject=subject_pin, signature=signature_pin, key=key_pin,
                       expectedRoles=roles_pin), outputs=outputs,
        currentSourceSHA=context['source_sha'], qualified=False)
    def mode(value, location):
        return dict(value, mode='100' + format(stat.S_IMODE(
            (Path(location) / value['path']).lstat().st_mode), '03o'))
    seven = dict(subject=mode(subject_pin, root),
        signature=mode(signature_pin, root), expectedRoles=mode(roles_pin, root),
        callerReceipt=mode(pin(RECEIPT, bodies[RECEIPT]), inputs_root),
        admission=mode(outputs[render.FUTURE[0]], root),
        reproduction=mode(outputs[render.FUTURE[1]], root),
        map=mode(outputs[render.FUTURE[6]], root))
    reader.system_tools_contract(subject, delegated_tools, tools_before)
    check()
    return dict(roles=seven, transfer=transfer)


def pack(root, inputs_root, receipt_root, output, context):
    """Fixture-job-only staging, after the signed native Source430 consumer."""
    root, inputs_root, receipt_root, output = map(Path,
        (root, inputs_root, receipt_root, output))
    need(os.environ.get('GITHUB_JOB') == scope.JOB and not output.exists(),
         'successful fixture job must stage a fresh transfer root')
    raw_receipt = (receipt_root / RECEIPT).read_bytes()
    receipt = render.decode(raw_receipt)
    need(type(receipt) is dict and receipt.get('schema') ==
         'root-delegated-pr841-runtime120-hydration-caller-receipt/v1'
         and receipt.get('context') == context
         and receipt.get('qualified') is False
         and receipt.get('source430Issued') is False
         and type(receipt.get('outputs')) is dict
         and set(receipt['outputs']) == set(render.FUTURE),
         'issuer native consumer receipt required before transfer')
    admission = render.decode(whole(root, receipt['outputs'][render.FUTURE[0]]))
    native_pin = admission['qualification']['nativeSourceV2']
    need(native_pin['path'] == NATIVE_REPRO,
         'fixture Source-v2 role differs from signed Source430 admission')
    native_raw = whole(root, native_pin)
    output.mkdir(mode=0o700)
    for name in sorted(MEMBERS):
        source = ((receipt_root / RECEIPT) if name == RECEIPT else
                  (inputs_root / name) if name in STATIC else root / name)
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = native_raw if name == NATIVE_REPRO else source.read_bytes()
        if name in render.FUTURE:
            need(pin(name, raw) == receipt['outputs'][name],
                 'issuer output changed during transfer staging')
        if name in (STATIC[0], STATIC[1]):
            need(pin(name, raw) == render.STATIC_TRANSPORT[
                'staticArchive' if name == STATIC[0] else 'staticIndex'],
                'fixed issuer static transport differs')
        need(0 < len(raw) <= (render.STATIC_TRANSPORT['staticArchive']['bytes']
                             if name == STATIC[0] else MAX_METADATA),
             'bounded issuer transfer member required')
        with target.open('xb') as stream:
            stream.write(raw)
        target.chmod(0o644)
    return dict(schema=SCHEMA, context=context,
                members={name: pin(name, (output / name).read_bytes())
                         for name in sorted(MEMBERS)}, qualified=False)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('pack',))
    for name in ('root', 'inputs-root', 'receipt-root', 'output', 'context'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    value = pack(args.root, args.inputs_root, args.receipt_root, args.output,
                 render.decode(args.context.encode()))
    print(json.dumps(value, sort_keys=True))


if __name__ == '__main__':
    main()
