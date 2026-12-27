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

"""Unarmed Vector 120 owner inverse for a future native driver.

The PR831 driver and its signed execution path remain byte-for-byte unchanged.
This source-only preflight proves that the two current SDK-opted-in owners can
be reduced to the already frozen legacy owner derivation inputs. A distinct
signed native and Source430 policy must admit any later execution.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import types

import current_vector_native_120_profile as profile

ROOT = Path(__file__).resolve().parents[2]
LEGACY_DRIVER = {'path': '.github/scripts/native_vector_legacy.py',
                 'bytes': 53563,
                 'sha256': '34c2ac2da22f7ac254f089f11982233edc1574a36dd0b9c17c01eb66e82e77bc',
                 'mode': '100644'}
NEW_OPTIN = b'''    parser.add_argument("--current-readable-raw", action="store_true")
    parser.add_argument("--current-vector-sdk-successor", action="store_true")
    args = parser.parse_args()
    require(not (args.current_readable_raw and args.current_vector_sdk_successor),
            "one current Vector SDK expectation profile required")
    sdk = sdk_context = None
    if args.current_vector_sdk_successor:
        require(not any(key in os.environ for key in (
            "COMPACT_CURRENT_READABLE_RAW_EPOCH", "COMPACT_VECTOR_FAMILY_SOURCE_EPOCH",
            "COMPACT_EXTENDED_API_SOURCE_EPOCH", "COMPACT_EXTENDED_READABLE_SDK_EPOCH",
            "COMPACT_EXTENDED_READABLE_SDK_PROFILE"))
            and not any(key.startswith("COMPACT_VECTOR_QUALIFICATION_")
                        for key in os.environ),
            "mixed current Vector SDK expectation profile refused")
        import current_vector_sdk_successor as sdk
        sdk_context = sdk._signed_context()
    elif args.current_readable_raw:
        import current_readable_raw
        current_readable_raw.activate(True, os.environ)
    else:
        require("COMPACT_CURRENT_READABLE_RAW_EPOCH" not in os.environ,
                "explicit --current-readable-raw required")
'''
OLD_VALIDATION = b'            family_api.validate_sdk(original_source, target)\n'
NEW_FINAL_GUARD = b'''        if sdk is not None:
            require(sdk._signed_context() == sdk_context
                    and set(report.get("signed_sdk_expectations", {}))
                        == {spec["source"] for spec in definitions},
                    "complete signed Vector SDK expectations changed during qualification")
'''


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def _legacy_driver():
    """Load only the reviewed historical inverse, without invoking its main."""
    body = profile.sdk.historical._physical(LEGACY_DRIVER)
    module = types.ModuleType('vector_120_frozen_legacy_inverse')
    module.__file__ = str(ROOT / LEGACY_DRIVER['path'])
    exec(compile(body, module.__file__, 'exec', dont_inherit=True), module.__dict__)
    need(module.PR831_PROFILE == 'pr831-cohort-v1', 'historical PR831 inverse profile differs')
    return module


def _new_validation(owner):
    return ('''            if sdk is None:
                family_api.validate_sdk(original_source, target)
            else:
                report.setdefault("signed_sdk_expectations", {})[name] = sdk.validate_signed(
                    "''' + owner + '''", name, target)
''').encode()


def inverse_owner(actual, role, legacy):
    """Exactly invert three reviewed SDK opt-in edits, then the frozen inverse."""
    need(role in profile.OWNERS, 'only the two original Vector owners are admitted')
    source = profile.OWNERS[role]['code']['path']
    expected = profile.OWNERS[role]['code']
    need(type(actual) is bytes and len(actual) == expected['bytes']
         and digest(actual) == expected['sha256'], 'whole current Vector 120 owner differs')
    replacement = _new_validation(profile.OWNERS[role]['name'])
    need(actual.count(NEW_OPTIN) == 1 and actual.count(replacement) == 1
         and actual.count(NEW_FINAL_GUARD) == 1,
         'exact three-part Vector 120 owner opt-in required')
    prior = actual.replace(NEW_OPTIN, legacy.CURRENT_OWNER_OPTIN, 1)
    prior = prior.replace(replacement, OLD_VALIDATION, 1)
    prior = prior.replace(NEW_FINAL_GUARD, b'', 1)
    row = legacy.CURRENT_OWNER_PREINVERSE[source]
    need(len(prior) == row['currentBytes'] and digest(prior) == row['currentSHA256'],
         'Vector 120 inverse differs from frozen PR831 owner')
    canonical = legacy.current_owner_before_raw(prior, source)
    return {'currentCode': expected, 'pr831CurrentSHA256': digest(prior),
            'canonicalOwnerSHA256': digest(canonical)}


def inspect_unarmed(requested_profile, environment=None):
    """Produce source facts only; no native invocation or service assertion."""
    need(requested_profile == profile.PROFILE, 'explicit Vector 120 profile required')
    need(ROOT == profile.ROOT, 'preflight and descriptor roots differ')
    descriptor = profile.inspect_unarmed(environment)
    legacy = _legacy_driver()
    owners = {}
    for role, spec in profile.OWNERS.items():
        current = profile.sdk.historical._physical(spec['code'])
        owners[role] = inverse_owner(current, role, legacy)
    return {'schema': 'unarmed-vector-120-native-preflight/v1',
            'profile': profile.PROFILE, 'state': 'SOURCE_ONLY_NOT_ADMITTED',
            'descriptor': descriptor, 'legacyDriver': LEGACY_DRIVER,
            'ownerInverse': owners, 'qualified': False,
            'nativeLinuxQualified': False, 'source430Issued': False,
            'proofExecuted': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--expected-tree', required=True)
    args = parser.parse_args(argv)
    need(args.profile == profile.PROFILE, 'explicit Vector 120 profile required')
    git = lambda *words: subprocess.check_output(['git', *words], cwd=ROOT, text=True).strip()
    head, tree = git('rev-parse', 'HEAD'), git('rev-parse', 'HEAD^{tree}')
    need(re.fullmatch('[0-9a-f]{40}', args.expected_head) is not None
         and re.fullmatch('[0-9a-f]{40}', args.expected_tree) is not None
         and head == args.expected_head and tree == args.expected_tree
         and not git('status', '--porcelain'), 'exact clean Vector 120 source HEAD/tree required')
    result = inspect_unarmed(args.profile)
    need(git('rev-parse', 'HEAD') == head and git('rev-parse', 'HEAD^{tree}') == tree
         and not git('status', '--porcelain'),
         'Vector 120 source HEAD/tree changed during preflight')
    print(json.dumps(dict(result, head=head, tree=tree), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
