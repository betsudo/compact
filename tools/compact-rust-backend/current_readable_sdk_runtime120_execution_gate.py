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

"""Source-only contract for a future one-case local runtime120 SDK GO.

The checked-in derived checker and runtime120 helper still refuse execution.
This module validates a proposed external authority/GO and models the atomic
one-use claim. It does not consume a real GO or launch any checker. A future
reviewed adapter must explicitly invoke the signed path before SDK execution.
The fixed claim path prevents ordinary replay or a second GO for the same
output while retained. Same-user deletion or rollback of local evidence is
outside this local claim guarantee; it is not transaction replay protection.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import time

import current_readable_raw_v3_selector as signatures
import current_readable_sdk_runtime120_candidate as candidate
import current_readable_sdk_runtime120_toolchain_preflight as preflight
import verify_current_readable_sdk_runtime120_preflight as receipts

ROOT = candidate.ROOT
AUTHORITY_SCHEMA = 'compact-runtime120-default-projection-local-sdk-authority/v1'
GO_SCHEMA = 'compact-runtime120-default-projection-local-sdk-go/v1'
GRANT = 'ONE_DARWIN_ARM64_DEFAULT_PROJECTION_SDK_EXECUTION_ONLY'
CODE = 'tools/compact-rust-backend/current_readable_sdk_runtime120_execution_gate.py'
PLATFORM = 'Darwin/arm64'
MAX_SECONDS = 3600
MIN_FREE_BYTES = 30 * 1024 ** 3
NOT_QUALIFIED = ['VECTOR_PROOFS', 'SOURCE430', 'FUNDED_APPLICATION',
                 'PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
                 'NATIVE_LINUX_INTEGRATION', 'READABLE16_COHORT_COMPLETE']


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate execution authority field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def external(path, *, max_bytes=65536):
    """Read an ordinary, nonalias local evidence file, never repository policy."""
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not path.is_relative_to(ROOT),
         'absolute outside-checkout authority evidence required')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
         and 0 < info.st_size <= max_bytes and not info.st_mode & 0o022,
         'bounded owned ordinary authority evidence required')
    body = path.read_bytes()
    after = path.lstat()
    def stamp(value):
        return (value.st_dev, value.st_ino, value.st_uid, value.st_mode,
                value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    need(len(body) == info.st_size and stamp(after) == stamp(info),
         'authority evidence changed during read')
    return body, {'path': str(path), 'bytes': len(body), 'sha256': sha(body)}


def _authority(subject, receipt_path):
    need(platform.system() + '/' + platform.machine() == PLATFORM,
         'one-case execution authority is Mac arm64 only')
    receipt_body, receipt_pin = external(receipt_path, max_bytes=1_000_000)
    receipt = receipts.load_receipt(receipt_path)
    need(receipt == decode(receipt_body),
         'preflight receipt changed between pinned and validated reads')
    checked = receipts.verify(receipt)
    need(checked['status'] == 'INDEPENDENT_UNARMED_PREFLIGHT_MATCH'
         and checked['sdkExecuted'] is False and checked['goIssued'] is False,
         'fresh exact-head unarmed toolchain receipt required')
    need(type(subject) is dict and set(subject) == {
        'schema', 'repository', 'grant', 'platform', 'case', 'profile',
        'source', 'preflight', 'gateCode', 'checker', 'helper',
        'signedGoldenPolicy', 'runtimeInputAggregateSHA256', 'argv',
        'output', 'report', 'cargoTarget', 'maxSeconds', 'minimumFreeBytes',
        'key', 'keyring', 'signer', 'notQualifiedFor',
    }, 'finite one-case execution authority fields required')
    bindings = receipt['bindings']
    need(subject['schema'] == AUTHORITY_SCHEMA
         and subject['repository'] == 'betsudo/compact'
         and subject['grant'] == GRANT
         and subject['platform'] == PLATFORM
         and subject['case'] == preflight.CASE
         and subject['profile'] == preflight.EXECUTION_PROFILE
         and subject['source'] == receipt['source']
         and subject['preflight'] == receipt_pin
         and subject['gateCode'] == candidate.physical._physical_file(CODE)[1]
         and subject['checker'] == bindings['derivedChecker']
         and subject['helper'] == bindings['inputHelper']
         and subject['signedGoldenPolicy'] == {
             'subject': bindings['signedPolicySubject'],
             'signature': bindings['signedPolicySignature']}
         and subject['runtimeInputAggregateSHA256']
             == receipt['sourceCounts']['runtimeInputAggregateSHA256']
         and subject['argv'] == receipt['plan']['argv']
         and all(subject[name] == receipt['plan'][name] for name in
                 ('output', 'report', 'cargoTarget'))
         and type(subject['maxSeconds']) is int
         and 0 < subject['maxSeconds'] <= MAX_SECONDS
         and subject['minimumFreeBytes'] == MIN_FREE_BYTES
         and subject['key'] == signatures.KEY
         and subject['keyring'] == signatures.KEYRING
         and subject['signer'] == signatures.SIGNER
         and subject['notQualifiedFor'] == NOT_QUALIFIED,
         'exact one-case Mac authority differs from clean-head receipt')
    output_parent = Path(subject['output']).parent.lstat()
    need(stat.S_ISDIR(output_parent.st_mode)
         and output_parent.st_uid == os.getuid()
         and stat.S_IMODE(output_parent.st_mode) == 0o700,
         'one-case SDK output and GO claim require private owned evidence directory')
    for destination in ('output', 'cargoTarget'):
        need(shutil.disk_usage(Path(subject[destination]).parent).free
             >= MIN_FREE_BYTES,
             'one-case SDK ' + destination + ' disk budget below 30 GiB')
    return receipt_body, receipt_pin, receipt


def inspect_unsigned(authority_path, receipt_path):
    """Validate an unsigned proposal; never interpret it as permission."""
    raw, authority_pin = external(authority_path)
    _, receipt_pin, receipt = _authority(decode(raw), receipt_path)
    return {'status': 'UNSIGNED_SOURCE_ONLY_EXECUTION_CANDIDATE',
            'authority': authority_pin, 'preflight': receipt_pin,
            'head': receipt['source']['head'], 'sdkExecuted': False,
            'goIssued': False, 'qualified': False}


def _signed(path):
    raw, pin = external(path)
    signature, signature_pin = external(str(path) + '.asc')
    signatures._verify_signature(
        raw, signature, candidate.physical._physical(signatures.KEYRING))
    return decode(raw), pin, signature_pin


def inspect_signed(authority_path, receipt_path, go_path, *, now=None):
    """Check both detached Root signatures without consuming the GO."""
    authority, authority_pin, authority_signature = _signed(authority_path)
    _, receipt_pin, receipt = _authority(authority, receipt_path)
    go, go_pin, go_signature = _signed(go_path)
    need(type(go) is dict and set(go) == {
        'schema', 'grant', 'platform', 'case', 'authoritySHA256',
        'preflightSHA256', 'sourceHead', 'output', 'claim', 'nonce',
        'issuedAt', 'expiresAt', 'maxSeconds',
    }, 'finite one-use GO fields required')
    moment = time.time() if now is None else now
    claim = Path(go['claim'])
    need(go['schema'] == GO_SCHEMA and go['grant'] == GRANT
         and go['platform'] == PLATFORM and go['case'] == preflight.CASE
         and go['authoritySHA256'] == authority_pin['sha256']
         and go['preflightSHA256'] == receipt_pin['sha256']
         and go['sourceHead'] == receipt['source']['head']
         and go['output'] == authority['output']
         and type(go['nonce']) is str
         and re.fullmatch(r'[0-9a-f]{32}', go['nonce'])
         and type(go['issuedAt']) in (int, float)
         and type(go['expiresAt']) in (int, float)
         and type(go['maxSeconds']) is int
         and 0 < go['maxSeconds'] <= authority['maxSeconds']
         and go['issuedAt'] <= moment <= go['expiresAt']
         and 0 < go['expiresAt'] - go['issuedAt'] <= MAX_SECONDS
         and claim == Path(authority['output']).with_name(
             Path(authority['output']).name + '.go.claim')
         and claim.is_absolute() and claim.resolve(strict=False) == claim
         and claim.parent.is_dir() and not claim.is_relative_to(ROOT)
         and not claim.exists() and not claim.is_symlink(),
         'fresh finite one-use signed GO or claim differs')
    parent = claim.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.getuid()
         and stat.S_IMODE(parent.st_mode) == 0o700,
         'one-use GO claim requires private owned evidence directory')
    return {'status': 'SIGNED_GO_PREFLIGHT_ONLY',
            'authority': authority_pin, 'authoritySignature': authority_signature,
            'go': go_pin, 'goSignature': go_signature,
            'claim': str(claim), 'maxSeconds': go['maxSeconds'],
            'sdkExecuted': False, 'qualified': False}


def _claim_once(path, body):
    """Atomically consume one fixed GO; never remove its persistent claim."""
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=False) == path
         and path.parent.is_dir() and not path.is_relative_to(ROOT),
         'fixed outside-checkout GO claim required')
    payload = json.dumps(body, sort_keys=True).encode() + b'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.write(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'path': str(path), 'bytes': len(payload), 'sha256': sha(payload)}


def execute(*_args, **_kwargs):
    """The source-only candidate cannot consume a GO or launch SDK work."""
    raise ValueError('reviewed checker adapter and signed one-use GO required')
