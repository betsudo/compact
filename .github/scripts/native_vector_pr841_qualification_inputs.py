#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Write bounded unqualified PR841 producer, owner or pair requests.

This source helper grants no Root, service, native, proof or Source430 authority.
It retains the original seven producer materials and 25/31 owner receipt roles.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/compact-rust-backend'))
import current_vector_pr841_qualification as native

old = native.old


def request(kind, roles, context, evidence, cohort):
    native.cohort_shape(cohort)
    if kind == 'producer':
        native.need(type(roles) is dict and set(roles) == old.MATERIALS and
                    all(roles.values()), 'seven actual producer material pins required')
        for name, role in roles.items():
            evidence.read(role, archive=name == 'closureArchive')
        capture = evidence.obj(roles['sourceCapture'])
        native.need(capture.get('schema') == 'compact-current-emission-ci-source/v2' and
                    capture.get('context') == context and
                    type(capture.get('compilerSource')) is list and
                    len(capture['compilerSource']) == 69 and
                    len({row['path'] for row in capture['compilerSource']}) == 69,
                    'whole current Source69 capture/context required')
        source69 = old.digest(json.dumps(capture['compilerSource'],
            sort_keys=True, separators=(',', ':')).encode())
        native.need(source69 == cohort['source69SHA256'], 'PR841 source epoch differs')
        value = dict(context=context, source69SHA256=source69, materials=roles)
        old.record_shape(dict(value, schema=old.SCHEMAS['producer'], qualified=False,
                              scope=old.SCOPES['producer']), 'producer', context)
        return value
    if kind == 'legacy':
        native.need(type(roles) is dict and set(roles) == {'producer', 'owners', 'workflow'}
                    and type(roles['owners']) is dict and
                    set(roles['owners']) == {'product', 'literal'} and
                    type(roles['workflow']) is dict and
                    set(roles['workflow']) == {'source', 'run', 'jobs', 'inputs'} and
                    all(roles['owners'].values()) and all(roles['workflow'].values()),
                    'both original owners and four service roles required')
        producer = evidence.obj(roles['producer'])
        old.record_shape(producer, 'producer', context)
        native.need(producer['source69SHA256'] == cohort['source69SHA256'],
                    'PR841 producer source epoch differs')
        for name, role in roles['owners'].items():
            owner = evidence.obj(role)
            old.owner_observations(owner, name, context, root=evidence.root)
        for role in roles['workflow'].values():
            evidence.read(role)
        value = dict(context=context, source69SHA256=producer['source69SHA256'], **roles)
        old.record_shape(dict(value, schema=old.SCHEMAS['native-legacy'], qualified=False,
                              scope=old.SCOPES['native-legacy']), 'native-legacy', context)
        return value
    native.need(kind == 'pair' and type(roles) is dict and
                set(roles) == {'producer', 'nativeLegacy'},
                'exact original owner pair pins required')
    producer, legacy = (evidence.obj(roles[name]) for name in ('producer', 'nativeLegacy'))
    old.record_shape(producer, 'producer', context)
    old.record_shape(legacy, 'native-legacy', context)
    native.need(producer['source69SHA256'] == legacy['source69SHA256'] ==
                cohort['source69SHA256'] and legacy['producer'] == roles['producer'],
                'pair producer/native source roles differ')
    return roles


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('producer', 'legacy', 'pair'))
    parser.add_argument('--fixed-profile', required=True, choices=(native.PROFILE,))
    parser.add_argument('--root', type=Path, default=ROOT)
    for name in ('context', 'roles', 'cohort-context', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('context-sha256', 'roles-sha256', 'cohort-context-sha256'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args(argv)
    root = args.root.absolute()
    evidence = old.Evidence(root)
    context = old.context(native._external(evidence, args.context, args.context_sha256))
    roles = native._external(evidence, args.roles, args.roles_sha256)
    cohort = native.cohort_shape(native._external(evidence, args.cohort_context,
                                                   args.cohort_context_sha256))
    native.need(args.cohort_context.relative_to(root).as_posix() == native.COHORT_PATH,
                'exact future signed PR841 cohort path required')
    value = request(args.kind, roles, context, evidence, cohort)
    output = args.output
    native.need(output.is_absolute() and output.is_relative_to(root / old.RUNTIME_PREFIX)
                and output.parent.resolve(strict=True) == output.parent and
                not os.path.lexists(output),
                'fresh unqualified request under ignored invocation prefix required')
    native.need(shutil.disk_usage(output.parent).free >= 30 * 1024**3 + old.MAX_METADATA,
                '30 GiB request output reserve required')
    evidence.final()
    old.write_packet(value, output)
    raw = output.read_bytes()
    output_pin = dict(path=output.relative_to(root).as_posix(), bytes=len(raw),
                      sha256=hashlib.sha256(raw).hexdigest(), mode='100444')
    evidence.read(output_pin)
    evidence.final()
    print(json.dumps(dict(status='UNQUALIFIED_PR841_REQUEST_WRITTEN',
                          nativeQualification=False, source430Qualification=False,
                          requestPin=output_pin)), flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
