#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Separate PR841 native Vector caller; require signed Source430 before owners.

Only the closed PR841 x86 entry may import this module. Root signature and
same-run Source430 verification precede the expensive original-owner driver.
"""

import sys
_boot = globals().get('__current75_bootstrap__')
if _boot is None or not _boot.isolated():
    raise SystemExit('use native_vector_pr841_closed_entry with python -I -S -B')

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import zipfile
import time
import tempfile
from types import SimpleNamespace

import authorize_native_vector as previous
import native_vector_pr841_authority as scope
import native_vector_pr841_driver as driver
import current_vector_qualification as old_qualification

ROOT = Path(__file__).absolute().parents[2]
SUBJECT = '.github/vector-native-pr841-v1/delegation.json'
SIGNATURE = SUBJECT + '.asc'
AUTHORITY = 'target/current-vector-qualification/'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def policy_contract(subject, key, environment, read):
    return scope.contract(subject, code=_boot.code_pins(), entry=_boot.entry_pin,
        python=_boot.python_contract(),
        key=dict(path=previous.trust.KEY, bytes=len(key),
                 sha256=previous.trust.KEY_SHA,
                 fingerprint=previous.trust.SIGNER),
        tools=previous.trust.TOOLS, environment=environment, read=read)


def authenticated_policy(session, context, environment):
    """Reverify the native Root subject for a downstream proof consumer."""
    previous.invocation(context, environment, session.git)
    key = session.read(session.file(previous.trust.KEY))
    need(previous.sha(key) == previous.trust.KEY_SHA,
         'fixed F885 public key differs')
    subject = session.read(session.file(SUBJECT))
    signature = session.read(session.file(SIGNATURE))
    need(len(subject) <= 65536 and len(signature) <= 65536,
         'bounded separate PR841 delegation required')
    with tempfile.TemporaryDirectory(prefix='pr841-downstream-gpg-',
            dir=ROOT / AUTHORITY) as directory:
        home = previous.payload.Root(Path(directory))
        try:
            os.mkdir('delegation-gpg', 0o700, dir_fd=home.fd)
            gpg_root = previous.payload.Root(Path(directory) / 'delegation-gpg')
            def write(root, name, raw, allowed):
                need(name in allowed and len(raw) <= 65536,
                     'undeclared bounded PR841 GPG output')
                fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                             os.O_NOFOLLOW, 0o600, dir_fd=root.fd)
                try:
                    pending = memoryview(raw)
                    while pending:
                        count = os.write(fd, pending)
                        need(count > 0, 'short PR841 GPG write')
                        pending = pending[count:]
                    os.fsync(fd)
                finally:
                    os.close(fd)
                root.files[name] = previous.payload.stamp(
                    os.stat(name, dir_fd=root.fd, follow_symlinks=False))
            try:
                verified = previous.trust.verify_policy(
                    SimpleNamespace(write=write), gpg_root, key, subject, signature)
            finally:
                gpg_root.close()
        finally:
            home.close()
    policy = previous.obj(subject)
    policy_contract(policy, key, environment, session.read)
    for role in (policy['workflow'], policy['caller'], *policy['code'].values(),
                 _boot.entry_pin):
        need(session.git('show', context['source_sha'] + ':' + role['path']) ==
             session.read(role), 'PR841 signed Code/workflow differs from Git')
    session.finish_metadata()
    return policy, verified


def source430_roles(request, policy, context, *, token, session):
    """Require the separate authenticated fixture artifact transfer verifier."""
    need(type(request) is dict and set(request) == {
        'artifactID', 'artifactDigest', 'artifactZIP', 'inputsRoot'},
        'exact cross-job PR841 Source430 transfer request required')
    import source430_pr841_transfer as transfer
    result = transfer.candidate(ROOT, request, policy, context,
        api=lambda path: previous.api(path, token, session.check),
        check=session.check)
    need(type(result) is dict and set(result) == {'roles','transfer'}
         and type(result['roles']) is dict
         and set(result['roles']) == {'subject','signature','expectedRoles',
              'callerReceipt','admission','reproduction','map'}
         and result['transfer'].get('schema') ==
             'pr841-source430-cross-job-transfer-receipt/v1'
         and result['transfer'].get('context') == context
         and result['transfer'].get('qualified') is False,
         'independent PR841 Source430 transfer receipt required')
    return result


def actor_contract(plan, peer, policy):
    need(type(plan) is dict and set(plan) == {
        'profile', 'driver', 'code', 'bootstrap', 'mode', 'sourceSystem',
        'runtimeCount', 'rustVersion', 'limits'}
        and plan['profile'] == scope.PROFILE
        and plan['driver'] == _boot.code_pins()[
            '.github/scripts/native_vector_pr841_driver.py']
        and plan['code'] == _boot.code_pins()
        and plan['bootstrap'] == _boot.entry_pin
        and plan['mode'] == 'native-linux-x64'
        and plan['sourceSystem'] == 'x86_64-linux'
        and plan['runtimeCount'] == 437
        and plan['rustVersion'] == '1.99.0'
        and plan['limits'] == dict(seconds=1800, targetBytes=4*1024**3,
                                  outputBytes=512*1024**2,
                                  cargoHomeBytes=1024**3, liveGiB=30),
        'exact separately reviewed PR841 actor plan required')
    need(peer.get('verdict') == previous.scope.ACTOR_VERDICT
         and peer.get('findings') == []
         and peer.get('inputPlanSHA256') == policy['inputs']['actorPlan']['sha256'],
         'independent PR841 actor review required')


def run_native(session, policy, context, request, delegation, source430_pins,
               transfer_pin, token, authority):
    need(type(request) is dict and set(request) == {
        'materials', 'runtimeRoot', 'compilerZIP', 'source430'},
        'exact PR841 owner/source request required')
    inputs = policy['inputs']
    plan = previous.obj(session.read(inputs['actorPlan']))
    peer = previous.obj(session.read(inputs['actorPeer']))
    actor_contract(plan, peer, policy)
    software = previous.obj(session.read(inputs['software']))
    runtime = previous.obj(session.read(inputs['runtime']))
    runtime_root = ROOT / previous.rel(request['runtimeRoot'])
    previous.software_contract(software, runtime, runtime_root)
    materials = request['materials']
    need(set(materials) == old_qualification.MATERIALS,
         'complete seven actual producer roles required')
    service = previous.api('repos/betsudo/compact/actions/artifacts/' +
                           context['artifact_id'], token, session.check)
    previous.compiler_archive(session, request['compilerZIP'], context,
                              materials, service)
    evidence = old_qualification.Evidence(ROOT)
    source = evidence.obj(materials['sourceCapture'])
    source69 = hashlib.sha256(json.dumps(source['compilerSource'],
        sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    need(source69 == scope.SOURCE69, 'PR841 current compiler69 differs')
    producer = dict(schema=old_qualification.SCHEMAS['producer'],
        qualified=False, scope=old_qualification.SCOPES['producer'],
        context=context, source69SHA256=source69, materials=materials)
    old_qualification.producer_material(evidence, producer, context)
    evidence.final()
    producer_pin = session.write(authority+'/producer-observation.json', producer)
    run, jobs = previous.service(context, token, session.check)
    service_head = old_qualification.workflow_run_identity(
        run, context, scope.WORKFLOW, root=ROOT)
    job = previous.native_job(jobs, context, service_head, False)
    tree = session.git('rev-parse', 'HEAD^{tree}').decode().strip()
    recipe = evidence.obj(materials['recipe'])
    need(recipe.get('status') == 'passed'
         and recipe.get('head') == context['source_sha']
         and recipe.get('tree') == tree,
         'actual PR841 clean current-head recipe required')
    scheme = driver.pin(Path(recipe['compactc-scheme']['path']))
    admission = dict(rootGO=True, profile=scope.PROFILE,
        cohortContext=dict(path=str(ROOT/inputs['cohortContext']['path']),
                           bytes=inputs['cohortContext']['bytes'],
                           sha256=inputs['cohortContext']['sha256']),
        source69SHA256=scope.SOURCE69,
        source430Authority=dict(verified=True, roles=source430_pins),
        source430Transfer=dict(path=str(ROOT/transfer_pin['path']),
                               bytes=transfer_pin['bytes'],
                               sha256=transfer_pin['sha256']),
        sourceHead=context['source_sha'], sourceTree=tree,
        planSHA256=inputs['actorPlan']['sha256'],
        actorSourceAcceptedSHA256=inputs['actorPeer']['sha256'],
        delegation=delegation)
    admission_pin = session.write(authority + '/owner-admission.json', admission)
    def absolute(value):
        return dict(path=str(ROOT/value['path']), bytes=value['bytes'],
                    sha256=value['sha256'])
    config = dict(schema='pr841-private-scope76-driver-inputs/v1',
        profile=scope.PROFILE, cohortContext=absolute(inputs['cohortContext']),
        head=context['source_sha'], tree=tree, mode='native-linux-x64',
        scheme=scheme, publicRecipe=absolute(materials['recipe']),
        tsRuntime=str(runtime_root), software=software['rows'],
        cargoHome=software['cargoHome'], actorPeer=absolute(inputs['actorPeer']),
        admission=absolute(admission_pin), planSHA256=inputs['actorPlan']['sha256'],
        toolPath=software['toolPath'], rustupHome=software['rustupHome'])
    config_pin = session.write(authority + '/driver-inputs.json', config)
    session.finish_metadata()
    output = ROOT / AUTHORITY / ('pr841-native-owners-' + context['run_id'] +
                                  '-' + context['run_attempt'])
    previous_env = dict(os.environ)
    os.environ['PATH'] = software['toolPath']
    try:
        code = driver.main(['--fixed-profile', scope.PROFILE,
            '--source-root', str(ROOT), '--inputs', str(ROOT/config_pin['path']),
            '--inputs-sha256', config_pin['sha256'], '--output', str(output),
            '--deadline-unix', str(time.time()+max(0,1800-(time.monotonic()-session.started)))])
    finally:
        os.environ.clear(); os.environ.update(previous_env)
    need(code == 0, 'PR841 original-owner driver failed; preserve every byte')
    owners = {name: previous.qualified_pin(output/'owners'/name/'receipt.json')
              for name in ('product', 'literal')}
    for name, owner_pin in owners.items():
        held = old_qualification.Evidence(ROOT)
        value = held.obj(owner_pin)
        old_qualification.owner_observations(value, name, context, root=ROOT)
        finish = old_qualification.owner_live(ROOT, owner_pin, value, name)
        finish(); held.final()
    fresh = source430_roles(request['source430'], policy, context,
                           token=token, session=session)
    need(fresh['roles'] == source430_pins
         and previous.data(fresh['transfer']) == session.read(transfer_pin),
         'PR841 Source430 changed after original owners')
    body = dict(schema='finite-pr841-vector-native-job-inputs/v1',
        profile=scope.PROFILE, cohortContext=dict(inputs['cohortContext'], mode='100644'),
        source430Authority=source430_pins,
        source430Transfer=dict(transfer_pin, mode='100444'), context=context,
        source69SHA256=scope.SOURCE69, recipe=materials['recipe'],
        producer=dict(producer_pin, mode='100444'),
        owners=owners, workflowSHA256=policy['workflow']['sha256'],
        jobID=job['id'])
    return dict(status='PR841_NATIVE_OWNERS_OBSERVED_NOT_SERVICE_ADMITTED',
        inputs=session.write(authority+'/native-job-inputs.json', body),
        qualified=False)


rel=previous.rel
obj=previous.obj
sha=previous.sha
META=previous.META
ZIP_BYTES=previous.ZIP_BYTES
EXPANDED=previous.EXPANDED
MEMBER_BYTES=previous.MEMBER_BYTES
ZIP_INDEX=previous.ZIP_INDEX
MAX_MEMBERS=previous.MAX_MEMBERS

def archive_inputs(session,name,metadata,ctx):
    rel(name);parent,leaf,chain,opened=session.root.parent(name);fd=None
    try:
        fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent);s=os.fstat(fd);state=previous.payload.stamp(s)
        need(stat.S_ISREG(s.st_mode)and s.st_uid==os.getuid()and s.st_nlink==1 and 0<s.st_size<=ZIP_BYTES,'native ZIP2GiB ordinary single-link bound')
        session.bulk.append((fd,opened,parent,leaf,chain,state));opened=[]
        expected='vector-native-pr841-'+ctx['run_id']+'-'+ctx['run_attempt']+'-'+ctx['source_sha']
        need(metadata.get('name')==expected and metadata.get('expired')is False and str(metadata.get('workflow_run',{}).get('id'))==ctx['run_id']
            and metadata.get('size_in_bytes')==s.st_size,'exact same-run native artifact required')
        with os.fdopen(os.dup(fd),'rb')as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest();need(metadata.get('digest')=='sha256:'+digest,'authenticated service artifact digest differs')
            stream.seek(max(0,s.st_size-65557));tail=stream.read(65557);at=tail.rfind(b'PK\x05\x06');need(at>=0 and len(tail)-at>=22,'bounded ordinary ZIP end required')
            end=struct.unpack('<4s4H2LH',tail[at:at+22]);need(end[1]==end[2]==0 and end[3]==end[4]and 0<end[4]<=MAX_MEMBERS
                and end[5]<=ZIP_INDEX and end[6]+end[5]==s.st_size-(len(tail)-at) and at+22+end[7]==len(tail),'finite nonZip64 central index required')
            stream.seek(0);prefix='pr841-native-bootstrap-'+ctx['run_id']+'-'+ctx['run_attempt']+'/authority/'
            needed=prefix+'native-job-inputs.json';needed_transfer=prefix+'source430-transfer.json'
            found=None;found_transfer=None;seen=set();expanded=0
            with zipfile.ZipFile(stream)as archive:
                members=archive.infolist();need(len(members)==end[4],'ZIP entry census differs')
                for member in members:
                    name=member.filename[:-1]if member.is_dir()else member.filename;rel(name);need(len(name)<=4096 and name.casefold()not in seen,'ZIP namespace duplicate/alias');seen.add(name.casefold())
                    mode=stat.S_IFMT(member.external_attr>>16);need(mode in(0,stat.S_IFDIR if member.is_dir()else stat.S_IFREG),'ZIP special/link member')
                    need(not member.flag_bits&1 and member.compress_type in(zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)and member.file_size<=MEMBER_BYTES,'ZIP encrypted/unsupported/oversize member')
                    expanded+=member.file_size;need(expanded<=EXPANDED,'ZIP expanded8GiB bound');count=0;chunks=[]
                    with archive.open(member)as body:
                        while chunk:=body.read(65536):
                            count+=len(chunk);need(count<=member.file_size,'ZIP member growth')
                            if name in (needed,needed_transfer):
                                need(count<=META,'native input/transfer metadata4MiB bound');chunks.append(chunk)
                            session.check()
                    need(count==member.file_size,'ZIP member truncated')
                    if name==needed:need(found is None,'one native input member');found=b''.join(chunks)
                    if name==needed_transfer:
                        need(found_transfer is None,'one native transfer member');found_transfer=b''.join(chunks)
            need(found is not None and found_transfer is not None,
                 'authenticated native-job-inputs/transfer members missing')
        need(previous.payload.stamp(os.fstat(fd))==previous.payload.stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False))==state,'native archive rebound');session.root.check_parent(chain)
        return obj(found),dict(bytes=s.st_size,sha256=digest,members=len(members),expandedBytes=expanded),found_transfer
    finally:
        if fd is not None and not any(item[0]==fd for item in session.bulk):os.close(fd)
        for d in reversed(opened):os.close(d)


def completed(session, policy, context, request, source430_pins,
              transfer_pin, token, authority):
    need(type(request) is dict and set(request) == {
        'nativeArtifactID', 'nativeArtifactZIP', 'source430'},
        'exact completed PR841 artifact/source request required')
    need(previous.numeric(request['nativeArtifactID']),
         'actual PR841 artifact ID required')
    run, jobs = previous.service(context, token, session.check)
    service_head = old_qualification.workflow_run_identity(
        run, context, scope.WORKFLOW, root=ROOT)
    job = previous.native_job(jobs, context, service_head, True)
    metadata = previous.api('repos/betsudo/compact/actions/artifacts/' +
                            request['nativeArtifactID'], token, session.check)
    inputs, archive, transfer_body = archive_inputs(session, request['nativeArtifactZIP'],
                                     metadata, context)
    old_transfer = inputs.get('source430Transfer',{})
    need(type(old_transfer) is dict and set(old_transfer) ==
         {'path','bytes','sha256','mode'}
         and old_transfer['path'] == AUTHORITY + 'pr841-native-bootstrap-' +
             context['run_id'] + '-' + context['run_attempt'] +
             '/authority/source430-transfer.json'
         and old_transfer['bytes'] == len(transfer_body)
         and old_transfer['sha256'] == hashlib.sha256(transfer_body).hexdigest()
         and old_transfer['mode'] == '100444'
         and transfer_body == session.read(transfer_pin),
         'authenticated PR841 bootstrap transfer receipt differs')
    need(type(inputs) is dict and set(inputs) == {
        'schema', 'profile', 'cohortContext', 'source430Authority',
        'source430Transfer', 'context',
        'source69SHA256', 'recipe', 'producer', 'owners', 'workflowSHA256', 'jobID'}
        and inputs['schema'] == 'finite-pr841-vector-native-job-inputs/v1'
        and inputs['profile'] == scope.PROFILE
        and inputs['cohortContext'] == dict(policy['inputs']['cohortContext'], mode='100644')
        and inputs['source430Authority'] == source430_pins
        and inputs['context'] == context
        and inputs['source69SHA256'] == scope.SOURCE69
        and inputs['workflowSHA256'] == policy['workflow']['sha256']
        and str(inputs['jobID']) == str(job['id'])
        and set(inputs['owners']) == {'product', 'literal'},
        'actual PR841 native job artifact/Source430 roles differ')
    pins = {name: session.write(authority+'/'+name+'.json', value)
            for name, value in dict(run=run, jobs=jobs, inputs=inputs).items()}
    workflow = dict(source=dict(policy['workflow'], mode='100644'),
                    **{key: dict(pin, mode='100444') for key, pin in pins.items()})
    legacy = dict(schema='finite-current-vector-native-legacy-record/v1',
        qualified=False, scope='ORIGINAL_VECTOR_25_31_OWNER_BINDING',
        context=context, source69SHA256=scope.SOURCE69,
        producer=inputs['producer'], owners=inputs['owners'], workflow=workflow)
    legacy_pin = dict(session.write(authority+'/native-legacy-observation.json',
                                    legacy), mode='100444')
    admission = dict(schema='finite-pr841-vector-native-invocation-admission/v1',
        profile=scope.PROFILE, context=context,
        cohortContext=inputs['cohortContext'],
        source430Authority=source430_pins,
        source430Transfer=dict(transfer_pin, mode='100444'),
        producer=inputs['producer'], nativeLegacy=legacy_pin,
        workflow=workflow)
    fresh = source430_roles(request['source430'], policy, context,
                           token=token, session=session)
    need(fresh['roles'] == source430_pins
         and previous.data(fresh['transfer']) == session.read(transfer_pin),
         'PR841 Source430 changed after completed service')
    return dict(status='PR841_COMPLETED_NATIVE_SERVICE_PINS_ADMITTED_NOT_QUALIFIED',
        admission=session.write(authority+'/invocation-admission.json', admission),
        archive=archive, qualified=False)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'completed'))
    for name in ('policy', 'policy-signature', 'context', 'context-sha256',
                 'request', 'request-sha256'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--fixed-profile', choices=(scope.PROFILE,), required=True)
    args = parser.parse_args()
    need(sys.platform == 'linux' and os.uname().machine == 'x86_64'
         and os.getuid() != 0, 'nonroot native Linux x86_64 required')
    need(shutil.disk_usage(ROOT).free >= 30*1024**3,
         'PR841 native startup30GiB reserve required')
    need(args.policy == SUBJECT and args.policy_signature == SIGNATURE,
         'separate PR841 native Root subject/signature required')
    environment = dict(os.environ)
    expected_job = 'current-vector-native-legacy' if args.action == 'run' else 'component-vector-proof'
    need(environment.get('GITHUB_JOB') == expected_job,
         'actual PR841 native job audience required')
    session = previous.Session(1800 if args.action == 'run' else 600)
    home = None
    try:
        key_pin = session.file(previous.trust.KEY)
        key = session.read(key_pin)
        need(previous.sha(key) == previous.trust.KEY_SHA,
             'fixed F885 public key differs')
        subject_pin = session.file(SUBJECT)
        subject = session.read(subject_pin)
        signature_pin = session.file(SIGNATURE)
        signature = session.read(signature_pin)
        need(len(subject) <= 65536 and len(signature) <= 65536,
             'bounded separate PR841 delegation required')
        context = previous.obj(session.read(dict(session.file(args.context),
            sha256=args.context_sha256)))
        previous.invocation(context, environment, session.git)
        authority = (AUTHORITY + ('pr841-native-bootstrap-' if args.action == 'run'
            else 'pr841-native-service-') + context['run_id'] + '-' +
            context['run_attempt'] + '/authority')
        destination = ROOT/authority
        destination.mkdir(parents=True, mode=0o700, exist_ok=False)
        home = previous.payload.Root(destination)
        os.mkdir('delegation-gpg', 0o700, dir_fd=home.fd)
        gpg_root = previous.payload.Root(destination/'delegation-gpg')
        def write(root, name, raw, allowed):
            need(name in allowed and len(raw) <= 65536,
                 'undeclared bounded PR841 GPG output')
            fd = os.open(name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,
                         0o600, dir_fd=root.fd)
            try:
                pending = memoryview(raw)
                while pending:
                    count = os.write(fd, pending)
                    need(count > 0, 'short PR841 GPG write')
                    pending = pending[count:]
                os.fsync(fd)
            finally:
                os.close(fd)
            root.files[name] = previous.payload.stamp(
                os.stat(name, dir_fd=root.fd, follow_symlinks=False))
        tools_before = previous.trust.tools()
        try:
            verified = previous.trust.verify_policy(
                SimpleNamespace(write=write), gpg_root, key, subject, signature)
        finally:
            gpg_root.close()
        policy = previous.obj(subject)
        policy_contract(policy, key, environment, session.read)
        for role in (policy['workflow'], policy['caller'],
                     *policy['code'].values(), _boot.entry_pin):
            need(session.git('show', context['source_sha']+':'+role['path']) ==
                 session.read(role), 'PR841 signed Code/workflow differs from Git')
        request = previous.obj(session.read(dict(session.file(args.request),
            sha256=args.request_sha256)))
        token = environment.get('GH_TOKEN') or environment.get('GITHUB_TOKEN')
        need(token, 'read-only PR841 service token required')
        source430_request = request.get('source430')
        transfer_result = source430_roles(source430_request, policy, context,
                                          token=token, session=session)
        source430_pins = transfer_result['roles']
        transfer_pin = session.write(authority+'/source430-transfer.json',
                                     transfer_result['transfer'])
        if args.action == 'run':
            result = run_native(session, policy, context, request, verified,
                                source430_pins, transfer_pin, token, authority)
        else:
            result = completed(session, policy, context, request,
                               source430_pins, transfer_pin, token, authority)
        need(previous.trust.tools() == tools_before,
             'PR841 Root system tools changed')
        session.finish_metadata()
        result['delegation'] = verified
        sys.stdout.write(previous.data(result).decode())
        sys.stdout.flush()
        session.check()
        return 0
    finally:
        if home is not None:
            home.close()
        session.close()


if __name__ == '__main__':
    raise SystemExit(main())
