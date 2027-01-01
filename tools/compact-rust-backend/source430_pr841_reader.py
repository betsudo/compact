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

"""Separate PR841 Source430 full75/67 consumer.

The caller supplies independently authenticated whole-file digests for the
per-run map, admission, reproduction and native caller receipt. This reader
rechecks the Root signature and physical source/output roles. It never treats
the old PR831 profile as a PR841 authority or issues a proof qualification.
"""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import zipfile

import current_emission_derived_gate as history
import current_emission_history_bridge as bridge
import current_emission_source430_gate as historical430
import source430_pr841_render as render
import source430_pr841_policy as scope
import source430_v2_evidence as v2

import source430_static_transport as transport

FUTURE = render.FUTURE
PREFIX = render.PREFIX
PROFILE = render.PROFILE
MAX_METADATA = 4 * 1024**2


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    return render.decode(raw)


def system_tools_contract(subject, delegated_tools, before=None):
    """Bind signed literal tool paths and retain physical seals across consumption."""
    paths = subject['systemTools']
    need(paths == delegated_tools.TOOLS,
         'signed PR841 system Git/GPG/GPGV tools differ')
    observed = delegated_tools.tools()
    need(set(observed) == set(paths)
         and all(observed[name]['path'] == path for name, path in paths.items()),
         'PR841 physical system tool paths differ')
    if before is not None:
        need(observed == before,
             'PR841 system Git/GPG/GPGV tools changed after verification')
    return observed


def pin(root, value, *, limit=MAX_METADATA):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}
         and type(value['bytes']) is int and 0 <= value['bytes'] <= limit,
         'bounded PR841 physical role required')
    raw = bridge.pin_bytes(root, value)
    need(len(raw) == value['bytes'], 'PR841 physical role size differs')
    return raw


def bulk_static_archive(inputs_root):
    """Hash the 84 MiB fixed transport without the 64 MiB metadata reader."""
    value = render.STATIC_TRANSPORT['staticArchive']
    need(value['bytes'] <= transport.MAX_ARCHIVE,
         'bounded PR841 fixed static archive required')
    transport.stream_file(Path(inputs_root) / value['path'], value,
                          lambda stream: None)
    return value


def static_role(root, value):
    """The archived239 receipt exceeds the metadata reader's 64 MiB cap."""
    limit = transport.assembly.v2.V2_BULK_FILE_BYTES
    need(type(value) is dict and type(value.get('bytes')) is int
         and 0 <= value['bytes'] <= limit,
         'bounded installed PR841 static role required')
    if value['bytes'] > 64 * 1024**2:
        historical430.bulk_pin(root, value, limit=limit)
        return None
    return pin(root, value, limit=limit)


def signed_subject(root, subject_pin, signature_pin, key_pin):
    """Verify F885 with a fresh, isolated public keyring, before use of roles."""
    fixed = render.previous.KEY
    need(key_pin == {k: fixed[k] for k in ('path', 'bytes', 'sha256')},
         'fixed F885 public key required')
    key = pin(root, key_pin, limit=65536)
    subject = pin(root, subject_pin, limit=65536)
    signature = pin(root, signature_pin, limit=65536)
    need(signature_pin['path'] == subject_pin['path'] + '.asc',
         'detached PR841 signature role required')
    with tempfile.TemporaryDirectory(prefix='pr841-public-gpg-') as home:
        directory = Path(home)
        os.chmod(directory, 0o700)
        for name, body in (('key.asc', key), ('subject.json', subject),
                           ('subject.json.asc', signature)):
            (directory / name).write_bytes(body)
        env = dict(PATH='/usr/bin:/bin', LANG='C', LC_ALL='C', HOME=home)
        converted = subprocess.run(['/usr/bin/gpg', '--no-options', '--batch',
            '--no-autostart', '--homedir', home, '--no-auto-key-retrieve',
            '--auto-key-locate', 'clear', '--output', '-', '--dearmor',
            str(directory / 'key.asc')], env=env, capture_output=True, timeout=30)
        need(converted.returncode == 0 and 0 < len(converted.stdout) <= 65536,
             'PR841 public key dearmor failed')
        (directory / 'public-keyring.gpg').write_bytes(converted.stdout)
        result = subprocess.run(['/usr/bin/gpgv', '--homedir', home, '--keyring',
            str(directory / 'public-keyring.gpg'), '--status-fd', '1',
            str(directory / 'subject.json.asc'), str(directory / 'subject.json')],
            env=env, capture_output=True, timeout=30)
        need(result.returncode == 0 and
             ('[GNUPG:] VALIDSIG ' + fixed['fingerprint'] + ' ').encode() in result.stdout,
             'actual F885 PR841 Root signature required')
    return decode(subject)


def _actual_pin(root, name, expected):
    body = pin(root, expected)
    need(expected['path'] == name, 'PR841 whole role path differs')
    return body


def candidate(root, inputs_root, caller_receipt_root, caller_receipt_pin,
              *, admission_sha256, reproduction_sha256, map_sha256,
              compiler_import_context):
    """Re-render the exact seven bodies from signed and physical inputs."""
    root, inputs_root, caller_receipt_root = map(Path, (root, inputs_root, caller_receipt_root))
    need(root.is_absolute() and root.resolve(strict=True) == root
         and inputs_root.is_absolute() and inputs_root.resolve(strict=True) == inputs_root
         and caller_receipt_root.is_absolute() and caller_receipt_root.resolve(strict=True) == caller_receipt_root,
         'canonical PR841 roots required')
    need(len({root, inputs_root, caller_receipt_root}) == 3
         and all(not a.is_relative_to(b) for a in (root, inputs_root, caller_receipt_root)
                 for b in (root, inputs_root, caller_receipt_root) if a != b),
         'disjoint PR841 roots required')
    need(type(compiler_import_context) is dict, 'independent PR841 context required')
    v2.current_context(compiler_import_context, compiler_import_context.get('source_sha'))
    need(type(admission_sha256) is type(reproduction_sha256) is type(map_sha256) is str
         and all(re.fullmatch('[0-9a-f]{64}', value) for value in
                 (admission_sha256, reproduction_sha256, map_sha256)),
         'independent PR841 whole-body digests required')
    receipt_raw = pin(caller_receipt_root, caller_receipt_pin)
    receipt = decode(receipt_raw)
    need(type(receipt) is dict and receipt.get('schema') ==
         'root-delegated-pr841-runtime120-hydration-caller-receipt/v1'
         and receipt.get('qualified') is False and receipt.get('source430Issued') is False
         and receipt.get('context') == compiler_import_context
         and receipt.get('originalRust75') == 75 and receipt.get('originalPrograms') == 67,
         'actual unqualified PR841 native caller receipt required')
    admission_pin = dict(path=FUTURE[0], bytes=(root / FUTURE[0]).stat().st_size,
                         sha256=admission_sha256)
    reproduction_pin = dict(path=FUTURE[1], bytes=(root / FUTURE[1]).stat().st_size,
                            sha256=reproduction_sha256)
    map_pin = dict(path=FUTURE[6], bytes=(root / FUTURE[6]).stat().st_size,
                   sha256=map_sha256)
    admission = decode(pin(root, admission_pin))
    reproduction = decode(pin(root, reproduction_pin))
    mapping = decode(pin(root, map_pin))
    need(admission.get('schema') == render.SCHEMAS['admission']
         and reproduction.get('schema') == render.SCHEMAS['reproduction']
         and mapping.get('schema') == render.SCHEMAS['map']
         and reproduction.get('context') == compiler_import_context,
         'exact PR841 seven-body frame required')
    q = admission['qualification']
    issuance_pin, policy_pin = q['issuance'], q['rootPolicy']
    issuance = decode(pin(root, issuance_pin))
    policy = decode(pin(root, policy_pin))
    subject_pin = issuance['signedSubject']
    signature_pin = issuance['delegationSignature']
    key_pin = issuance['key']
    subject = signed_subject(root, subject_pin, signature_pin, key_pin)
    import authorize_current_emission_corpus as delegated_tools
    tools_before = system_tools_contract(subject, delegated_tools)
    need(subject['schema'] == scope.SUBJECT_SCHEMA and subject['profile'] == PROFILE
         and subject['currentReadableRust75'] == bridge.readable75_contract()
         and subject['historyBridge'] == bridge.activation()
         and subject['expectedRoles'] == policy['expectedRoles']
         and subject['sourceCandidate'] == policy['currentSources']['candidate'],
         'signed PR841 full75/67 subject scope differs')
    need(subject['workflow']['path'] == scope.WORKFLOW
         and subject['workflow']['job'] == scope.JOB,
         'signed PR841 workflow audience differs')
    env = os.environ
    need(env.get('GITHUB_ACTIONS') == 'true'
         and env.get('GITHUB_REPOSITORY') == subject['repository']
         and env.get('GITHUB_JOB') == subject['workflow']['job']
         and env.get('GITHUB_EVENT_NAME') in subject['events']
         and env.get('GITHUB_SHA') == compiler_import_context['source_sha']
         and env.get('GITHUB_RUN_ID') == compiler_import_context['run_id']
         and env.get('GITHUB_RUN_ATTEMPT') == compiler_import_context['run_attempt']
         and env.get('GITHUB_WORKFLOW_REF') ==
             subject['repository'] + '/' + subject['workflow']['path'] + '@' +
             env.get('GITHUB_REF', ''),
         'actual PR841 Source430 consumer audience differs')
    for role in (subject['bootstrap'], subject['caller'], *subject['code'].values(),
                 {k: subject['workflow'][k] for k in ('path', 'bytes', 'sha256')},
                 *bridge.AUTHORITY_PINS, *bridge.READABLE75_PINS.values()):
        pin(root, role)
    roles_pin = subject['expectedRoles']
    roles_raw = pin(root, roles_pin, limit=1024**2)
    roles = decode(roles_raw)
    current_pin = mapping['current_sources']
    current_raw = pin(root, current_pin, limit=1024**2)
    current = decode(current_raw)
    need(current['executionCommit'] == compiler_import_context['source_sha']
         and len(current['rows']) == len(roles) <= render.LIMIT
         and {row['path']: row['role'] for row in current['rows']} == roles,
         'complete current PR841 source roles required')
    # The generic Git/body validator has no PR841 admission branch. The signed
    # role and row count above, plus the renderer below, provide that branch.
    v2.authenticate_current(root, current, compiler_import_context['source_sha'],
                            history_overlay=True, fixed_profile='source430')
    for row in current['rows']:
        physical = {k: row[k] for k in ('path', 'bytes', 'sha256')}
        pin(root, physical)
        need(stat.S_IMODE((root / row['path']).lstat().st_mode) == row['mode'],
             'current PR841 physical Source mode differs')
    static_index = render.STATIC_TRANSPORT['staticIndex']
    raw_index = pin(inputs_root, static_index, limit=transport.MAX_INDEX)
    index, static = transport.index_rows(raw_index)
    bulk_static_archive(inputs_root)
    for name, role in static.items():
        static_role(inputs_root if name in transport.CONTROLS else root, role)
    controls = {name: pin(inputs_root, static[name]) for name in transport.CONTROLS}
    transport.controls_contract(controls, index, static)
    namespace = set(history.legacy.directory_files(root, PREFIX.rstrip('/')))
    need(namespace == {name for name in static if name.startswith(PREFIX)} | set(FUTURE),
         'exact static108 and PR841 seven-body namespace required')
    historical_roles = render.HISTORICAL_ROLES
    source_candidate = subject['sourceCandidate']
    candidate_raw = pin(root, source_candidate)
    scheme_path = '.github/scheme-ci/current.json'
    scheme_row = next(row for row in current['rows'] if row['path'] == scheme_path)
    scheme_pin = {k: scheme_row[k] for k in ('path', 'bytes', 'sha256')}
    compiler69 = [{k: row[k] for k in ('path', 'bytes', 'sha256')}
                  for row in decode(pin(root, scheme_pin))['source69']]
    args = dict(root_identity=list(bridge.identity(root)),
        current_context=compiler_import_context,
        source_candidate=(source_candidate, candidate_raw), compiler69=compiler69,
        history_admission=admission['historyAdmission'],
        native_source_v2=(q['nativeSourceV2'], pin(root, q['nativeSourceV2'])),
        current_sources=(current_pin, current_raw), expected_roles=(roles_pin, roles_raw),
        historical_roles=(historical_roles, pin(root, historical_roles)),
        archived_capture=subject['inputs']['archivedCapture'],
        static_template=(static['controls/source430-admission-template.UNARMED.json'],
                         controls['controls/source430-admission-template.UNARMED.json']),
        sidecar=(subject['inputs']['sidecar'], pin(root, subject['inputs']['sidecar'])),
        capture_index=(subject['inputs']['captureIndex'], pin(root, subject['inputs']['captureIndex'])),
        runtime_wrapper=(q['originalSeven'], pin(root, q['originalSeven'])),
        delegation_policy=(subject_pin, pin(root, subject_pin, limit=65536)),
        delegation_signature=(signature_pin, pin(root, signature_pin, limit=65536)),
        key=(key_pin, pin(root, key_pin, limit=65536)))
    expected = render.render(**args)
    render.validate(expected, expected_roles=(roles_pin, roles_raw))
    for name, body in expected['bodies'].items():
        need(pin(root, expected['pins'][name]) == body,
             'physical PR841 seven-body differs from signed inputs')
    need(receipt['outputs'] == expected['pins']
         and receipt['qualificationPins'] == expected['qualification_pins']
         and receipt['currentSources'] == current_pin
         and receipt['rootIdentity'] == list(bridge.identity(root)),
         'actual PR841 native caller outputs differ')
    system_tools_contract(subject, delegated_tools, tools_before)
    delegation = receipt.get('delegation')
    need(type(delegation) is dict
         and delegation.get('verificationMethod') == 'GPGV_EXACT_PINNED_PUBLIC_KEYRING'
         and delegation.get('fingerprint') == render.previous.KEY['fingerprint']
         and delegation.get('keySHA256') == render.previous.KEY['sha256']
         and delegation.get('policySHA256') == subject_pin['sha256']
         and delegation.get('signatureSHA256') == signature_pin['sha256'],
         'actual PR841 native caller signature receipt differs')
    tracked_root = {p['path']: p for p in
        (*expected['pins'].values(), *static.values(),
         *({k: row[k] for k in ('path', 'bytes', 'sha256')}
           for row in current['rows']),
         subject['bootstrap'], subject['caller'], *subject['code'].values(),
         {k: subject['workflow'][k] for k in ('path', 'bytes', 'sha256')},
         *bridge.AUTHORITY_PINS, *bridge.READABLE75_PINS.values(),
         source_candidate, roles_pin, historical_roles,
         q['nativeSourceV2'], subject_pin, signature_pin, key_pin)
        if p['path'] not in transport.CONTROLS}
    tracked_inputs = {p['path']: p for p in
        (render.STATIC_TRANSPORT['staticArchive'],
         render.STATIC_TRANSPORT['staticIndex'],
         *(static[name] for name in transport.CONTROLS))}
    states = tuple((domain, name, bridge.state(location, value))
        for domain, location, rows in (('root', root, tracked_root),
                                       ('inputs', inputs_root, tracked_inputs),
                                       ('receipt', caller_receipt_root,
                                        {caller_receipt_pin['path']: caller_receipt_pin}))
        for name, value in sorted(rows.items()))
    return dict(expected=expected, admission=admission, reproduction=reproduction,
                mapping=mapping, subject=subject, roles=roles, static=static,
                current=current, context=compiler_import_context,
                receipt=receipt, inputs_root=inputs_root,
                caller_receipt_root=caller_receipt_root,
                caller_receipt_pin=caller_receipt_pin,
                tracked_root=tracked_root, tracked_inputs=tracked_inputs,
                states=states)


@dataclass(frozen=True)
class Binding:
    source: Path
    original: object
    row: dict
    owner: object

    @property
    def fixture(self):
        return self.owner.root / self.row['readableRust']['path']


class Reader:
    """The existing fixture runner calls unchanged before/after every owner."""
    def __init__(self, root, base, historical, authority):
        self.root = Path(root)
        self.base = base
        self.historical = historical
        self.authority = authority
        self.static_original = authority['static_original']
        self.rows = bridge.readable75_rows(self.root)
        self.snapshot = bridge.Readable75Snapshot(self.root, self.rows)
        self.wrapped = {}
        need(len(historical) == 75, 'complete PR841 historical75 required')
        for row in self.rows:
            source = self.root / row['original']
            need(source in historical, 'unknown PR841 readable75 original')
            previous = historical[source]
            previous_rust, programs = base.expected_outputs(previous)
            need(row['historicalRust'] ==
                 self.static_original['originalRust75'][row['ordinal']]
                 and row['programs'] ==
                 self.static_original['originalProgramsByOrdinal'][row['ordinal']],
                 'PR841 readable75 and original Source430 75/67 roles differ')
            # Source430's original case42 is a separately admitted formatted
            # override; every other historical Rust stays in D2.
            rust = (pin(self.root, self.static_original['originalRust75'][42])
                    if row['ordinal'] == 42 else previous_rust)
            need(len(rust) == row['historicalRust']['bytes']
                 and sha(rust) == row['historicalRust']['sha256'],
                 'PR841 historical Rust predecessor differs')
            need(len(programs) == len(row['programs'])
                 and {name: sha(body) for name, body in programs.items()} ==
                 {Path(pin['path']).name: pin['sha256'] for pin in row['programs']},
                 'PR841 historical Program67 predecessor differs')
            self.wrapped[source] = Binding(source, previous, row, self)
        self.barrier()

    def barrier(self):
        self.snapshot.barrier()
        authority = self.authority
        locations = {'root': self.root, 'inputs': authority['inputs_root'],
                     'receipt': authority['caller_receipt_root']}
        for domain, name, state in authority['states']:
            need(bridge.state(locations[domain], {'path': name}) == state,
                 'PR841 Source430 physical snapshot changed')
        for value in authority['expected']['pins'].values():
            pin(self.root, value)

    def unchanged(self, binding):
        need(binding.owner is self, 'mixed PR841 full75 reader')
        self.base.unchanged(binding.original)
        if binding.row['ordinal'] == 42:
            pin(self.root, self.static_original['originalRust75'][42])
        self.barrier()

    def expected_outputs(self, binding):
        self.unchanged(binding)
        _, programs = self.base.expected_outputs(binding.original)
        rust = bridge.pin_bytes(self.root, binding.row['readableRust'])
        self.unchanged(binding)
        return rust, programs

    def finish_batch(self, bindings):
        need(len(bindings) == 75 and all(b.owner is self for b in bindings.values()),
             'complete PR841 full75 final barrier required')
        try:
            self.base.finish_batch(self.historical)
        finally:
            self.barrier()
            authority = self.authority
            candidate(self.root, authority['inputs_root'], authority['caller_receipt_root'],
                      authority['caller_receipt_pin'],
                      admission_sha256=authority['expected']['pins'][FUTURE[0]]['sha256'],
                      reproduction_sha256=authority['expected']['pins'][FUTURE[1]]['sha256'],
                      map_sha256=authority['expected']['pins'][FUTURE[6]]['sha256'],
                      compiler_import_context=authority['context'])


def original_static_joins(root, historical, authority):
    """Recheck the retained 10,086 raw capture and original Rust75/Program67."""
    root = Path(root)
    admission = authority['admission']
    q = admission['qualification']
    sample = next(iter(historical.values()))
    original_pins = json.loads(sample.snapshot.pins_bytes)
    prefix = history.RAW_ROOT + '/'
    previous_raw = {p['path'][len(prefix):]: p for p in original_pins
                    if p['path'].startswith(prefix)}
    def obj(value):
        return decode(pin(root, value))
    source = obj(admission['source69'])
    need(set(source) == {'commit', 'rows'}
         and source['commit'] == historical430.SOURCE_HEAD
         and sha(historical430.canonical(source['rows'])) == historical430.SOURCE69,
         'original Source430 compiler69 differs')
    for name, digest in (('captureIndex', historical430.CAPTURE_INDEX),
                         ('captureAudit', historical430.CAPTURE_AUDIT),
                         ('comparisonAudit', historical430.COMPARISON_AUDIT),
                         ('formatterAudit', historical430.FORMAT_AUDIT),
                         ('formatterRows', historical430.FORMAT_ROWS)):
        need(admission[name]['sha256'] == digest,
             'fixed original Source430 evidence role differs')
    index = obj(admission['captureIndex'])
    historical430.capture_index(index)
    observed = obj(admission['captureAudit'])
    comparison = obj(admission['comparisonAudit'])
    formatted = obj(admission['formatterAudit'])
    need(observed['verdict'] == 'ACCEPT_LOCAL_ABC150_CAPTURE_OBSERVATIONS_AND_CUSTODY_ONLY'
         and comparison['verdict'] == 'ACCEPT_SCOPED_CURRENT75_OFFLINE_EQUALITY_AND_DELTA_DATA_ONLY'
         and observed['findings'] == comparison['findings'] == [],
         'original Source430 observation reviews differ')
    need(formatted['schema'] == 'independent-fresh430-format75-scoped-data-join/v1'
         and formatted['verdict'] == 'ACCEPT_FRESH430_FORMAT75_SCOPED_DATA_JOIN_ONLY'
         and formatted['findings'] == []
         and formatted['sourceHead'] == historical430.SOURCE_HEAD
         and formatted['source69'] == historical430.SOURCE69
         and formatted['successfulDistinct'] == 75
         and formatted['totalAttempts'] == 76
         and formatted['completedOrdinals'] == list(range(75))
         and formatted['originalWorkerRemainsFAILED'] is True
         and formatted['all75WholeBodiesEqualHistoricalFormatted'] is True
         and formatted['allOwnedProjectLedgersClosed'] is True
         and formatted['qualified'] is False,
         'original 75 scoped formatter review differs')
    raw = historical430.merge_raw(previous_raw, admission['overrides'],
                                  index['freshFiles'])
    for value in admission['overrides'].values():
        pin(root, value)
    sidecar = obj(admission['sidecar'])
    need(admission['sidecar']['path'] == historical430.SIDECAR
         and set(sidecar) == {'schema', 'entries'}
         and sidecar['schema'] == historical430.SIDECAR_SCHEMA,
         'original Source430 sidecar differs')
    entries = history.indexed(sidecar['entries'], 'ordinal')
    formats = history.indexed(obj(admission['formatterRows']), 'ordinal')
    need(set(entries) == set(formats) == set(range(75)),
         'complete original75 selector/format rows required')
    cohort = decode(bridge.pin_bytes(root, dict(path=history.legacy.COHORT,
        bytes=(root / history.legacy.COHORT).stat().st_size,
        sha256=history.legacy.COHORT_SHA256)))
    need(type(cohort) is list and len(cohort) == 75,
         'complete original75 cohort required')
    rust = {}
    programs = []
    programs_by_ordinal = {}
    for ordinal, row in enumerate(cohort):
        base = historical[root / row['original']]
        entry = entries[ordinal]
        fmt = formats[ordinal]
        need(set(entry) == {'ordinal', 'original', 'currentSHA256', 'rust', 'programs'}
             and entry['original'] == row['original']
             and entry['currentSHA256'] == row['currentSHA256'],
             'original Source430 fixture/source selector differs')
        base_pins = json.loads(base.pins_bytes)
        if ordinal == 42:
            need(entry['rust']['path'] == PREFIX + 'golden/fixture-42/lib.rs',
                 'original Rust42 physical role differs')
            pin(root, entry['rust'])
        else:
            need(entry['rust'] == next(p for p in base_pins if p['path'] == base.rust),
                 'unaffected original formatted Rust changed')
        old_programs = [next(p for p in base_pins if p['path'] == path)
                        for path in base.programs]
        need(entry['programs'] == old_programs,
             'complete original67 Program bodies changed')
        raw_rust = raw['outputs/fixture-%02d/contract/lib.rs' % ordinal]
        need(fmt['rawRust'] == {'bytes': raw_rust['bytes'],
                                'sha256': raw_rust['sha256']}
             and (fmt['bytes'], fmt['sha256']) ==
                 (entry['rust']['bytes'], entry['rust']['sha256'])
             and fmt['actualAttemptOrdinal'] ==
                 (ordinal if ordinal < 69 else ordinal - 69)
             and fmt['sourceData']['sha256'] ==
                 formatted['prefixData' if ordinal < 69 else 'suffixData']['sha256'],
             'original raw/formatted whole bodies differ')
        rust[ordinal] = entry['rust']
        programs_by_ordinal[ordinal] = entry['programs']
        programs.extend(entry['programs'])
    policy = obj(q['rootPolicy'])
    need(policy['originalRust75SHA256'] == sha(render.canonical(rust))
         and policy['originalProgram67SHA256'] == sha(render.canonical(programs))
         and len(programs) == 67,
         'PR841 policy changed original75/67 assertions')
    runtime = obj(q['originalSeven'])
    v2.wrapper_contract(runtime)
    for family, ordinal in (('owned_calls', 40), ('owned_values', 42)):
        need(runtime['compiledRust'][family] == rust[ordinal]['sha256']
             and runtime['ir'][family] ==
                 raw['outputs/fixture-%02d/contract/compact-rust-ir.json' % ordinal]['sha256'],
             'original7 Rust/IR whole-body join differs')
    def streamed(value, reader):
        historical430.bulk_pin(root, value,
                                limit=v2.V2_BULK_FILE_BYTES, reader=reader)
    v2.runtime_contract(runtime, lambda value: obj(value), streamed)
    archive = authority['subject']['inputs']['archivedCapture']
    def archived(stream):
        with zipfile.ZipFile(stream) as source_zip:
            names = source_zip.namelist()
            need(len(names) <= 12000 and len(names) == len(set(names)),
                 'finite original archived239 namespace required')
            before = source_zip.read('observations/inputs-before.json')
            need(before == source_zip.read('observations/inputs-after.json'),
                 'original archived239 before/after differs')
            rows = decode(before)
            need(type(rows) is list and len(rows) == 239
                 and len({row['path'] for row in rows}) == 239,
                 'complete original archived239 required')
            need({name for name in names if name.startswith('observations/source-inputs/')} ==
                 {'observations/source-inputs/' + row['path'] for row in rows},
                 'original archived239 source namespace differs')
            for row in rows:
                info = source_zip.getinfo('observations/source-inputs/' + row['path'])
                need(info.file_size == row['bytes'] <= 16 * 1024**2
                     and stat.S_ISREG(info.external_attr >> 16)
                     and sha(source_zip.read(info)) == row['sha256'],
                     'original archived239 source body differs')
            original = {row['path']: row for row in rows}
            need(all(row['path'] in original and
                     all(row[key] == original[row['path']][key]
                         for key in ('bytes', 'sha256'))
                     for row in source['rows']),
                 'original compiler69/archive custody differs')
    streamed(archive, archived)
    return dict(originalRust75=rust, originalProgram67=programs,
                originalProgramsByOrdinal=programs_by_ordinal,
                originalRaw10086=raw)


def load_bindings(root, admission_path, admission_sha256, compiler, *,
                  reproduction_path, reproduction_sha256,
                  compiler_import_context, authority_map_path, authority_map_sha256,
                  inputs_root, caller_receipt_root, caller_receipt_path,
                  caller_receipt_sha256, consumer_evidence_root):
    """Return a complete owner and75/67 history view from authenticated roles."""
    boot = globals().get('__current75_bootstrap__')
    need(boot is not None and boot.isolated(),
         'PR841 full75 reader requires closed native Linux x86 entry')
    boot.check()
    need(admission_path == FUTURE[0] and reproduction_path == FUTURE[1]
         and authority_map_path == FUTURE[6],
         'exact PR841 per-run roles required')
    caller_receipt_root = Path(caller_receipt_root)
    caller_path = caller_receipt_root / caller_receipt_path
    receipt_pin = dict(path=caller_receipt_path, bytes=caller_path.stat().st_size,
                       sha256=caller_receipt_sha256)
    authority = candidate(root, inputs_root, caller_receipt_root, receipt_pin,
                          admission_sha256=admission_sha256,
                          reproduction_sha256=reproduction_sha256,
                          map_sha256=authority_map_sha256,
                          compiler_import_context=compiler_import_context)
    root = Path(root)
    consumer_evidence_root = Path(consumer_evidence_root)
    evidence_state = consumer_evidence_root.lstat()
    need(consumer_evidence_root.is_absolute()
         and consumer_evidence_root.resolve(strict=True) == consumer_evidence_root
         and stat.S_ISDIR(evidence_state.st_mode)
         and evidence_state.st_uid == os.getuid()
         and stat.S_IMODE(evidence_state.st_mode) == 0o700
         and all(consumer_evidence_root != other
                 and not consumer_evidence_root.is_relative_to(other)
                 and not other.is_relative_to(consumer_evidence_root)
                 for other in (root, Path(inputs_root), caller_receipt_root))
         and not list(consumer_evidence_root.iterdir()),
         'fresh disjoint owned PR841 consumer evidence root required')
    descriptor = bridge.build_projection(root,
        consumer_evidence_root / 'historical-data-v1',
        consumer_evidence_root / 'historical-code-f12')
    base = history
    historical = history.load_d2_history_bridge(root,
        authority['admission']['historyAdmission']['path'],
        authority['admission']['historyAdmission']['sha256'], compiler,
        reproduction_path=authority['admission']['qualification']['nativeSourceV2']['path'],
        reproduction_sha256=authority['admission']['qualification']['nativeSourceV2']['sha256'],
        compiler_import_context=compiler_import_context, descriptor=descriptor)
    try:
        authority['static_original'] = original_static_joins(root, historical, authority)
        # The workflow installs the fixed readable75 transport explicitly.
        # A missing destination is a refusal, never a reader side effect.
        reader = Reader(root, base, historical, authority)
        return reader.wrapped, reader
    except BaseException:
        history.finish_batch(historical)
        raise
