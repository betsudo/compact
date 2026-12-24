# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Write pinned, unqualified requests for the existing Vector record/issue CLI.

This helper authenticates no Root policy or GitHub service response. A trusted
caller must separately admit native actor inputs and the issuer's service pins.
It never executes an owner, issues a record, sets a view or changes the table.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import types

VALIDATOR_BYTES = 69895
VALIDATOR_SHA256 = '6f2d9a25aaf80c434634f62f515c12af9c472753335bfa431104eb2a6b6d5da2'


def load_validator(root):
    if root.resolve(strict=True) != root:
        raise ValueError('canonical actual checkout required')
    path = root / 'tools/compact-rust-backend/current_vector_qualification.py'
    before = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != VALIDATOR_BYTES:
        raise ValueError('fixed ordinary qualification validator required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if stamp(os.fstat(fd)) != stamp(before):
            raise ValueError('validator rebound')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(VALIDATOR_BYTES + 1)
        if stamp(os.fstat(fd)) != stamp(before) or stamp(path.lstat()) != stamp(before):
            raise ValueError('validator changed')
    finally:
        os.close(fd)
    if hashlib.sha256(raw).hexdigest() != VALIDATOR_SHA256:
        raise ValueError('fixed qualification validator body differs')
    module = types.ModuleType('vector_handoff_contract')
    module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module, dict(path=path.relative_to(root).as_posix(), bytes=len(raw),
                        sha256=VALIDATOR_SHA256, mode='100' + format(stat.S_IMODE(before.st_mode), '03o'))


def request(kind, roles, context, evidence, q,*,fixed_profile="d2",cohort=None):
    q.fixed_profile_value(fixed_profile)
    expected_epoch = q.PR831_SOURCE69
    if cohort is not None:
        q.require(fixed_profile == q.PR831_PROFILE, 'cohort context requires explicit successor profile')
        expected_epoch = q.cohort_shape(cohort)['currentCompilerSource69']
    def body(pin):
        return evidence.obj(pin)
    if kind == 'producer':
        q.require(set(roles) == q.MATERIALS and all(roles.values()), 'seven actual producer material pins required')
        for name, pin in roles.items():
            evidence.read(pin, archive=name == 'closureArchive')
        capture = body(roles['sourceCapture'])
        q.require(capture.get('schema') == 'compact-current-emission-ci-source/v2'
                  and capture.get('context') == context, 'explicit current Source-v2 context required')
        rows = capture.get('compilerSource')
        q.require(isinstance(rows, list) and len(rows) == 69
                  and len({row['path'] for row in rows}) == 69, 'whole compiler69 roster required')
        epoch = q.digest(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode())
        value = dict(context=context, source69SHA256=epoch, materials=roles)
        q.record_shape(dict(value, schema=q.SCHEMAS['producer'], qualified=False, scope=q.SCOPES['producer']),
                       'producer', context)
        if fixed_profile==q.PR831_PROFILE:q.require(value["source69SHA256"]==expected_epoch,"successor request source epoch differs")
        return value
    if kind == 'legacy':
        q.require(set(roles) == {'producer', 'owners', 'workflow'}
                  and set(roles['owners']) == {'product', 'literal'}
                  and set(roles['workflow']) == {'source', 'run', 'jobs', 'inputs'}
                  and all(roles['owners'].values()) and all(roles['workflow'].values()),
                  'both owner and four actual workflow pins required')
        producer = body(roles['producer'])
        q.record_shape(producer, 'producer', context)
        for pin in roles['owners'].values():
            owner = body(pin)
            q.require(owner.get('status') == 'legacy_ast_passed' and owner.get('head') == context['source_sha'],
                      'partial or different-head original owner cannot form a legacy request')
        for pin in roles['workflow'].values():
            evidence.read(pin)
        value = dict(context=context, source69SHA256=producer['source69SHA256'], **roles)
        q.record_shape(dict(value, schema=q.SCHEMAS['native-legacy'], qualified=False,
                            scope=q.SCOPES['native-legacy']), 'native-legacy', context)
        if fixed_profile==q.PR831_PROFILE:q.require(value["source69SHA256"]==expected_epoch,"successor request source epoch differs")
        return value
    q.require(kind == 'pair' and set(roles) == {'producer', 'nativeLegacy'}, 'exact issuance pair pins required')
    producer, legacy = body(roles['producer']), body(roles['nativeLegacy'])
    q.record_shape(producer, 'producer', context)
    q.record_shape(legacy, 'native-legacy', context)
    q.require(legacy['producer'] == roles['producer']
              and legacy['source69SHA256'] == producer['source69SHA256'], 'pair producer/source roles differ')
    if fixed_profile==q.PR831_PROFILE:q.require(producer["source69SHA256"]==expected_epoch,"successor pair source epoch differs")
    return roles


def main(argv=None):
    if not __debug__:
        raise ValueError('optimized Python refused')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('producer', 'legacy', 'pair'))
    parser.add_argument('--fixed-profile',choices=('d2','pr831-cohort-v1'),default='d2')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    for name in ('context', 'roles', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--context-sha256', required=True)
    parser.add_argument('--roles-sha256', required=True)
    parser.add_argument('--cohort-context', type=Path)
    parser.add_argument('--cohort-context-sha256')
    args = parser.parse_args(argv)
    if (args.cohort_context is None) != (args.cohort_context_sha256 is None):
        parser.error('--cohort-context and --cohort-context-sha256 must be supplied together')
    root = args.root.absolute()
    q, validator_pin = load_validator(root)
    evidence = q.Evidence(root)
    evidence.read(validator_pin)
    def supplied(path, sha):
        q.require(path.is_absolute() and path.is_relative_to(root), 'metadata must be under actual checkout')
        value = path.lstat()
        return evidence.obj(dict(path=path.relative_to(root).as_posix(), bytes=value.st_size,
            sha256=sha, mode='100' + format(stat.S_IMODE(value.st_mode), '03o')))
    context = q.context(supplied(args.context, args.context_sha256))
    roles = supplied(args.roles, args.roles_sha256)
    cohort = None if args.cohort_context is None else supplied(args.cohort_context, args.cohort_context_sha256)
    value = request(args.kind, roles, context, evidence, q,fixed_profile=args.fixed_profile,cohort=cohort)
    output = args.output
    q.require(output.is_absolute() and output.is_relative_to(root / q.RUNTIME_PREFIX)
              and output.parent.resolve(strict=True) == output.parent, 'fresh request must use ignored invocation prefix')
    q.require(not os.path.lexists(output), 'request output already exists')
    q.require(shutil.disk_usage(output.parent).free >= 30 * 1024**3 + q.MAX_METADATA,
              'request startup reserve requires 30GiB plus bounded output')
    evidence.final()
    q.write_packet(value, output)
    evidence.final()
    raw = output.read_bytes()
    output_pin = dict(path=output.relative_to(root).as_posix(), bytes=len(raw),
                      sha256=hashlib.sha256(raw).hexdigest(), mode='100444')
    evidence.read(output_pin)
    result = dict(status='UNQUALIFIED_REQUEST_WRITTEN', nativeQualification=False,
        rootAuthority='HOLD_NOT_AUTHENTICATED_BY_THIS_HELPER',
        requestPin=output_pin)
    print(json.dumps(result), flush=True)
    evidence.final()
    q.require(shutil.disk_usage(output.parent).free >= 30 * 1024**3, '30GiB live floor')
    q.require(time.monotonic() < evidence.deadline, '120-second request budget exceeded')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
