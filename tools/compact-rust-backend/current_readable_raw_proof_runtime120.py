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

"""Versioned RAW proof-input selection, closed until a new Root signature exists.

The existing v3 signature grants output expectations only. This separate
selection must authenticate a future, finite proof-input policy before it
sets an epoch, forwards a child, or emits Rust bindings. Proof success is
established by each original owner after this input selection, never here.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

# The Rust build caller runs this file with -I; imports must resolve only from
# the reviewed sibling source directory, not ambient Python paths or site code.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import current_readable_raw as old
import current_readable_raw_runtime_view as view
import current_readable_raw_v3_selector as outputs

ROOT = old.ROOT
PROFILE = 'pr841-runtime120-v1'
GRANT = 'RAW_PROOF_AND_FORMATTED_COMPARISON_INPUT_SELECTION_ONLY'
PREFIX = PROFILE + ':'
MARKER = old.MARKER
POLICY = 'tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/selection-authority.json'
SIGNATURE = POLICY + '.asc'
WORKFLOW = '.github/workflows/build-compiler.yml'
SEALED_WORKFLOW_SHA256 = '6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d'
CODE = (
    'tools/compact-rust-backend/current_readable_raw_proof_runtime120.py',
    'tools/compact-rust-backend/current_readable_raw.py',
    'tools/compact-rust-backend/current_readable_raw_v3_selector.py',
    'tools/compact-rust-backend/current_readable_raw_runtime_view.py',
    'tools/compact-rust-backend/current_readable_raw_runtime_data.py',
    'tools/compact-rust-backend/current_readable_raw_runtime_successor.py',
    'tools/compact-rust-backend/current_strict_sources.py',
    'tools/compact-rust-backend/proof_commands.py',
    'tools/compact-rust-backend/local_parity_gate.py',
    'tools/compact-rust-backend/check_vector_component_products_proof.py',
    'tools/compact-rust-backend/check_aggregate_literal_projection_widening_proof.py',
    'tools/compact-rust-backend/check_fold_vector_result_widening_proof.py',
    'tools/compact-rust-backend/check_stateful_local_vector_widening_proof.py',
    'tools/compact-rust-backend/check_stateful_vector_value_widening_proof.py',
    'tools/compact-rust-backend/check_struct_member_literal_widening_proof.py',
    'tools/compact-rust-backend/check_vector_alias_source_widening_proof.py',
    'tools/compact-rust-backend/check_vector_product_elements_proof.py',
    'tools/compact-rust-backend/check_stateful_product_vector_widening_proof.py',
    'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns_proof.py',
    'tools/compact-rust-backend/current_vector_family_sources.py',
    'tools/compact-rust-backend/current_vector_pr841_family_sources.py',
    'tools/compact-rust-backend/current_vector_pr841_qualification.py',
    '.github/scripts/native_vector_pr841_qualification_inputs.py',
    '.github/scripts/native_vector_pr841_closed_entry.py',
    '.github/scripts/source430_pr841_transfer.py',
    'tools/compact-rust-backend/current_vector_widening_sources.py',
    'tools/compact-rust-backend/check_nested_component_products_proof.py',
    'tools/compact-rust-backend/check_nested_component_products.py',
    'tools/compact-rust-backend/check_nested_component_products_boundaries.py',
    'tools/compact-rust-backend/check_stateful_product_vector_widening.py',
    'tools/compact-rust-backend/check_constant_vector_projection.py',
    'tools/compact-rust-backend/current_extended_sources.py',
    'tools/compact-rust-backend/consumer_cargo.py',
    'tools/compact-rust-backend/check_passport_current_profile.py',
    'tools/compact-rust-backend/resolve_ledger_test_static.py',
    'tools/compact-rust-backend/did_proof_gate.py',
    'tools/compact-rust-backend/check_compactc_target.py',
    'tools/compact-rust-backend/check_native_ci.sh',
    'tools/compact-rust-backend/native_scenario_shards.json',
    'tools/compact-rust-backend/source_consumer_gate.py',
    'tools/compact-rust-backend/target_checks/application_checks.py',
    'tools/compact-rust-backend/target_checks/collection_proofs.py',
    'tools/compact-rust-backend/target_checks/generated_contract.py',
    'tools/compact-rust-backend/target_checks/intent_checks.py',
    'tools/compact-rust-backend/target_checks/native_pair_checks.py',
    'tools/compact-rust-backend/target_checks/native_targets.py',
    'tools/compact-rust-backend/target_checks/proof_artifacts.py',
    'tools/compact-rust-backend/target_checks/recording_checks.py',
    'tools/compact-rust-backend/target_checks/scalar_checks.py',
    'tools/compact-rust-backend/target_checks/shared_runtime.py',
    'tools/compact-rust-backend/target_checks/shielded.py',
    'tools/compact-rust-backend/check_wallet_handoff.mjs',
    'tools/compact-rust-backend/check_oracle_acceptance.py',
    'tools/compact-rust-proof-smoke/build.rs',
    'tools/compact-rust-proof-smoke/src/current_readable_raw.rs',
    'tools/compact-rust-backend/check_functional_effects.py',
    'tools/compact-rust-backend/check_functional_source_sdk.py',
    'tools/compact-rust-backend/check_vector_component_products.py',
    '.github/scripts/compiler_closure.py',
    'tools/compact-rust-backend/conformance_baseline_archive.py',
    'tools/compact-rust-backend/current_api_auxiliary_sources.py',
    'tools/compact-rust-backend/current_artifact_composite_gate.py',
    'tools/compact-rust-backend/current_artifact_gate.py',
    'tools/compact-rust-backend/current_emission_derived_gate.py',
    'tools/compact-rust-backend/current_emission_gate.py',
    'tools/compact-rust-backend/current_emission_history_bridge.py',
    'tools/compact-rust-backend/current_vector_qualification.py',
    'tools/compact-rust-backend/current_vector_refusals.py',
    'tools/compact-rust-backend/fixture_inventory.py',
    'tools/compact-rust-backend/guarded_point_zkir.py',
    'tools/compact-rust-backend/historical_source_licenses.py',
    'tools/compact-rust-backend/host_placement.py',
    'tools/compact-rust-backend/normal_unit_identity.py',
    'tools/compact-rust-backend/parity_inventory.py',
    'tools/compact-rust-backend/pr841_first_owner_launcher.py',
    'tools/compact-rust-backend/pr841_owner_import_domain.py',
    'tools/compact-rust-backend/source430_hydration.py',
    'tools/compact-rust-backend/source430_v2_evidence.py',
    'tools/compact-rust-backend/specification_conformance.py',
    'tools/compact-rust-backend/tests/vector_component_products/capture.mjs',
)
EXCLUDED = ['PROOF_RESULT', 'INDEPENDENT_VERIFICATION', 'FUNDED_APPLICATION',
            'NATIVE_LINUX_INTEGRATION', 'SOURCE430_ISSUANCE',
            'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION']
_FIRST = object()
_UNSET = _FIRST
_SELECTED_CODE_PINS = None
FIRST_OWNER_ROUTE = 'COMPACT_PR841_FIRST_OWNER_ROUTE'
FIRST_OWNER_MANIFEST = 'COMPACT_PR841_FIRST_OWNER_MANIFEST_SHA256'
FIRST_OWNER_OUTPUT = 'COMPACT_PR841_FIRST_OWNER_OUTPUT'
FIRST_OWNER_LAUNCHER = 'tools/compact-rust-backend/pr841_first_owner_launcher.py'
FIRST_OWNER_CHILD = 'tools/compact-rust-backend/check_vector_component_products.py'
FIRST_OWNER_BOOTSTRAP = '''import hashlib, os, stat, sys
path, expected, *args = sys.argv[1:]
fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
try:
    before = os.fstat(fd)
    if not (stat.S_ISREG(before.st_mode) and stat.S_IMODE(before.st_mode) == 0o644
            and before.st_uid == os.getuid() and before.st_nlink == 1
            and 0 < before.st_size <= 1024 * 1024):
        raise SystemExit("ordinary retained first-owner entry required")
    body = bytearray()
    while len(body) <= 1024 * 1024:
        chunk = os.read(fd, min(65536, 1024 * 1024 + 1 - len(body)))
        if not chunk:
            break
        body.extend(chunk)
    if len(body) != before.st_size or hashlib.sha256(body).hexdigest() != expected:
        raise SystemExit("exact retained first-owner entry bytes required")
    sys.argv = [path, *args]
    scope = {"__name__": "__main__", "__file__": path,
             "__bootstrap_sha__": expected, "__bootstrap_size__": len(body)}
    exec(compile(bytes(body), path, "exec", dont_inherit=True), scope)
finally:
    now = os.fstat(fd)
    named = os.stat(path, follow_symlinks=False)
    os.close(fd)
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_uid, value.st_gid,
                           value.st_mode, value.st_nlink, value.st_size,
                           value.st_mtime_ns, value.st_ctime_ns)
    if stamp(before) != stamp(now) or stamp(before) != stamp(named):
        raise SystemExit("retained first-owner entry rebound")
'''


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def _pin(path):
    return old._physical_file(path)[1]


def _decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate PR841 RAW policy field')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def _input_roster():
    table, output_roles = outputs._v3_table()  # Independently signed RAW-only data.
    projected = view.validate(view.load_manifest())
    need(projected['status'] == 'UNARMED_DATA_REVIEWED'
         and projected['counts']['compilerSources'] == 69
         and projected['counts']['runtimeSources'] == 120
         and projected['counts']['contextSources'] == 189
         and len(table['sources']) == 22 and len(table['owners']) == 25
         and len(table['familySDK']['entries']) == 56,
         'complete unarmed 69+120 RAW source roster required')
    return table, output_roles


def _signed_selection():
    # Missing delegation is a cheap refusal. It must precede the costly
    # 1,055-file physical RAW census, particularly on Docker bind mounts.
    try:
        raw, subject_pin = old._physical_file(POLICY)
        signature, signature_pin = old._physical_file(SIGNATURE)
    except OSError as error:
        raise ValueError('distinct signed PR841 RAW proof-input policy required') from error
    need(0 < len(raw) <= 65536 and 0 < len(signature) <= 65536
         and subject_pin['mode'] == signature_pin['mode'] == '100644',
         'bounded ordinary PR841 RAW policy required')
    table, output_roles = _input_roster()
    subject = _decode(raw)
    need(type(subject) is dict and set(subject) == {
        'schema', 'repository', 'profile', 'grant', 'outputAuthority',
        'outputSignature', 'sourceView', 'ownerIDs', 'familyIDs',
        'codeClosure', 'workflow', 'key', 'keyring', 'signer',
        'gpgvBinaries', 'notQualifiedFor'},
        'exact PR841 RAW proof-input subject required')
    workflow = _pin(WORKFLOW)
    code = [_pin(path) for path in CODE]
    owner_ids = sorted(row['id'] for row in table['owners'])
    family_ids = sorted(row['id'] for row in table['familySDK']['entries'])
    need(subject['schema'] == 'compact-pr841-runtime120-raw-proof-input-selection/v1'
         and subject['repository'] == 'betsudo/compact'
         and subject['profile'] == PROFILE
         and subject['grant'] == GRANT
         and subject['outputAuthority'] == output_roles[0]
         and subject['outputSignature'] == output_roles[1]
         and subject['sourceView'] == view.MANIFEST
         and subject['ownerIDs'] == owner_ids
         and subject['familyIDs'] == family_ids
         and subject['codeClosure'] == code
         and subject['workflow'] == workflow
         and workflow['sha256'] != SEALED_WORKFLOW_SHA256
         and subject['key'] == outputs.KEY
         and subject['keyring'] == outputs.KEYRING
         and subject['signer'] == outputs.SIGNER
         and subject['gpgvBinaries'] == outputs.GPGV_BINARIES
         and subject['notQualifiedFor'] == EXCLUDED,
         'PR841 RAW proof-input roles or changed workflow differ')
    old._physical(outputs.KEY)
    keyring = old._physical(outputs.KEYRING)
    outputs._verify_signature(raw, signature, keyring)
    subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT)
    need(not subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT),
         'clean PR841 RAW proof-input checkout required')
    pins = {}
    for pin in (*old._authority_pins(table), *output_roles,
                subject_pin, signature_pin, *code, workflow):
        previous = pins.get(pin['path'])
        need(previous is None or previous == pin,
             'conflicting PR841 RAW input role: ' + pin['path'])
        pins[pin['path']] = pin
    need(len(pins) >= 1055, 'complete PR841 RAW input roster required')
    # _authority_pins already checked every table body; avoid a second
    # thousand-file scan here. Rust independently rebinds the returned roster
    # before and after emitting the compile-time include.
    for pin in (subject_pin, signature_pin, *code, workflow):
        need(_pin(pin['path']) == pin, 'PR841 RAW input changed: ' + pin['path'])
    return table, raw, [pins[name] for name in sorted(pins)]


def _epoch(raw):
    return PREFIX + sha(raw)


def activate(enabled, environment):
    need(enabled, 'explicit PR841 RAW proof-input selection required')
    table, raw, _ = _signed_selection()
    need(len(table['owners']) == 25, 'complete PR841 RAW owner roster required')
    epoch = _epoch(raw)
    need(environment.get(MARKER) in (None, epoch), 'inherited current RAW epoch differs')
    environment[MARKER] = epoch


def selected():
    global _FIRST, _SELECTED_CODE_PINS
    marker = os.environ.get(MARKER)
    if _FIRST is _UNSET:
        _FIRST = marker
    else:
        need(marker == _FIRST, 'PR841 RAW marker changed during execution')
    if marker is None:
        return False
    table, raw, pins = _signed_selection()
    need(marker == _epoch(raw), 'unknown PR841 RAW immutable epoch')
    _SELECTED_CODE_PINS = {pin['path']: pin for pin in pins if pin['path'] in CODE}
    return True


def expected_artifacts(owner, baseline, artifacts):
    need(selected(), 'explicit PR841 RAW proof-input selection required')
    table, _, _ = _signed_selection()
    row, source = outputs._v3_owner(table, owner, baseline)
    need(artifacts.get('contract/lib.rs') == row['historicalLibrarySHA256'],
         'original RAW library descriptor differs')
    return dict(artifacts, **{'contract/lib.rs': source['currentRaw']['sha256']})


def expected_formatted(owner, baseline, historical_pin):
    """Select only the signed current formatted body for comparison."""
    need(selected(), 'explicit PR841 formatted comparison selection required')
    table, _, _ = _signed_selection()
    _, source = outputs._v3_owner(table, owner, baseline)
    old._physical(historical_pin)
    need(source['currentFormatted'] is not None,
         'signed current formatted library authority absent')
    return old._physical(source['currentFormatted'])


def cargo_command(arguments, environment):
    args = list(map(str, arguments))
    need(environment.get(MARKER, '').startswith(PREFIX), 'PR841 RAW Cargo epoch required')
    selected()
    if not args or Path(args[0]).name != 'cargo':
        return args
    verb = 2 if len(args) > 1 and args[1].startswith('+') else 1
    if len(args) <= verb or args[verb] not in {'build', 'check', 'clippy', 'run'}:
        return args
    boundary = args.index('--') if '--' in args else len(args)
    options = args[verb + 1:boundary]
    packages = [options[i + 1] for i, item in enumerate(options[:-1])
                if item in {'-p', '--package'}]
    if packages != ['compact-rust-proof-smoke']:
        return args
    feature_flags = [i for i, item in enumerate(options)
                     if item == '--features' or item == '--all-features'
                     or item.startswith(('--features=', '-F', '--all-features='))]
    need(len(feature_flags) <= 1, 'ambiguous PR841 RAW Cargo feature selection')
    if feature_flags:
        index = feature_flags[0]
        flag = options[index]
        need(flag in {'--features', '--all-features'},
             'ambiguous PR841 RAW Cargo feature selection')
        if flag == '--all-features':
            return args  # The RAW feature is already included.
        need(index + 1 < len(options), 'missing PR841 RAW Cargo feature list')
        features = options[index + 1].split(',')
        need(all(feature and (feature[0].isalnum() or feature[0] == '_')
                 and all(char.isalnum() or char in '_-./+' for char in feature)
                 for feature in features) and len(features) == len(set(features)),
             'ambiguous PR841 RAW Cargo feature selection')
        if 'current-readable-raw' not in features:
            features.append('current-readable-raw')
        args[verb + 2 + index] = ','.join(features)
        return args
    return args[:boundary] + ['--features', 'current-readable-raw'] + args[boundary:]


def owner_command(arguments, environment):
    args = list(map(str, arguments))
    need(environment.get(MARKER, '').startswith(PREFIX), 'PR841 RAW owner epoch required')
    selected()
    if environment.get(FIRST_OWNER_ROUTE) == 'owner':
        need(bool(args), 'first owner command required')
        output = environment.get(FIRST_OWNER_OUTPUT, '')
        need(output.startswith('/') and output == os.path.normpath(output),
             'fixed first owner output required')
        if len(args) == 8 and args[1] == str(ROOT / FIRST_OWNER_CHILD):
            need(args[0] == sys.executable
             and args[2] == '--ts-runtime' and Path(args[3]).is_absolute()
             and args[4] == '--compiler-receipt' and Path(args[5]).is_absolute()
             and args[6] == '--output' and args[7] == str(Path(output) / 'protocol'),
             'exact first owner protocol child command required')
            manifest = environment.get(FIRST_OWNER_MANIFEST, '')
            need(len(manifest) == 64 and all(c in '0123456789abcdef' for c in manifest),
                 'parent-authenticated first owner Code manifest required')
            pin = (_SELECTED_CODE_PINS or {}).get(FIRST_OWNER_LAUNCHER)
            need(pin is not None and pin['mode'] == '100644',
                 'signed first owner launcher Code role required')
            return [sys.executable, '-I', '-S', '-B', '-c', FIRST_OWNER_BOOTSTRAP,
                    str(ROOT / FIRST_OWNER_LAUNCHER), pin['sha256'], 'child', manifest,
                    *args[2:]]
        allowed = {'cargo', str(Path(output) / 'bin/proof-runner'),
                   str(Path(output) / 'bin/zkir')}
        need(args[0] == 'cargo' or (Path(args[0]).name == 'cargo' and Path(args[0]).is_absolute())
             or args[0] in allowed, 'unlisted first owner child command')
    allowed = {'check_stateful_product_vector_widening.py',
               'check_direct_stateful_vector_literal_returns.py'}
    if len(args) > 1 and Path(args[1]).name in allowed:
        need(environment.get('COMPACT_VECTOR_QUALIFICATION_PROFILE') == PROFILE,
             'matching PR841 native Vector profile required for original owner')
    return cargo_command(args, environment)


def inspect_authority():
    table, raw, pins = _signed_selection()
    need(os.environ.get(MARKER) == _epoch(raw), 'explicit PR841 RAW build marker required')
    return {'schema': 'compact-pr841-runtime120-raw-proof-inspection/v1',
            'grant': GRANT, 'inputs': pins,
            'members': _members(table)}


def _members(table):
    sources = {row['id']: row for row in table['sources']}
    rows = ([{'kind': 'owner', 'id': row['id'],
              'pin': sources[row['sourceID']]['currentRaw']}
             for row in table['owners']]
            + [{'kind': 'family', 'id': row['id'], 'pin': row['currentRaw']}
               for row in table['familySDK']['entries']]
            + [{'kind': 'metadata', 'id': 'shared',
                'pin': table['familySDK']['sharedMetadata']['current']}])
    need(len(rows) == 82 and len({(row['kind'], row['id']) for row in rows}) == 82,
         'complete finite PR841 RAW include roster required')
    return rows


def _staged_path(stage, pin):
    need(stage is not None and stage.is_absolute() and stage.is_dir()
         and len(pin['sha256']) == 64
         and all(char in '0123456789abcdef' for char in pin['sha256']),
         'exclusive PR841 RAW staged include directory required')
    return str(stage / pin['sha256'])


def emit_rust(stage):
    table, raw, _ = _signed_selection()
    need(os.environ.get(MARKER) == _epoch(raw), 'explicit PR841 RAW build marker required')
    members = _members(table)
    staged = {(row['kind'], row['id']): _staged_path(stage, row['pin'])
              for row in members}
    indices = {(row['kind'], row['id']): index
               for index, row in enumerate(members)}
    print('const CURRENT_RAW_SELECTED_SLICES: &[RawSelectedSlice] = &[')
    for row in members:
        print('RawSelectedSlice { kind: %s, id: %s, bytes: include_bytes!(%s) },' % (
            json.dumps(row['kind']), json.dumps(row['id']),
            json.dumps(staged[row['kind'], row['id']])))
    print('];')
    print('const CURRENT_RAW_BINDINGS: &[RawBinding] = &[')
    for row in table['owners']:
        source = next(item for item in table['sources'] if item['id'] == row['sourceID'])
        print('RawBinding { owner: %s, baseline: %s, historical: %s, current: CURRENT_RAW_SELECTED_SLICES[%d].bytes },' % (
            json.dumps(row['id']), json.dumps(row['baseline']['sha256']),
            json.dumps(row['historicalLibrarySHA256']),
            indices['owner', row['id']]))
    print('];')
    print('#[cfg(compact_vector_family_current)]')
    print('const CURRENT_RAW_SDK_BINDINGS: &[RawSdkBinding] = &[')
    for row in table['familySDK']['entries']:
        print('RawSdkBinding { owner: %s, historical: %s, current: CURRENT_RAW_SELECTED_SLICES[%d].bytes },' % (
            json.dumps(row['id']), json.dumps(row['historicalLibrarySHA256']),
            indices['family', row['id']]))
    print('];')
    metadata = table['familySDK']['sharedMetadata']
    print('#[cfg(compact_vector_family_current)]')
    print('const CURRENT_RAW_SDK_METADATA_OLD: &str = %s;' %
          json.dumps(metadata['historicalSHA256']))
    print('#[cfg(compact_vector_family_current)]')
    print('const CURRENT_RAW_SDK_METADATA: &[u8] = CURRENT_RAW_SELECTED_SLICES[%d].bytes;' %
          indices['metadata', 'shared'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--inspect-authority-json', action='store_true')
    choice.add_argument('--emit-rust', action='store_true')
    parser.add_argument('--stage-root', type=Path)
    args = parser.parse_args()
    if args.inspect_authority_json:
        need(args.stage_root is None, 'inspection cannot select a staging directory')
        print(json.dumps(inspect_authority(), sort_keys=True))
    else:
        emit_rust(args.stage_root)
