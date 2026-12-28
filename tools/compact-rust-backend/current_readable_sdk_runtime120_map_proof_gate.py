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

"""Reserved proof-only build admission CLI; never arms the current source.

The future implementation must verify a detached Root signature on a finite
authority, a separate short-lived GO, the clean-head preflight, and the
already claimed child before returning success. This command currently always
refuses. It is separate from the non-proof runtime120 SDK execution gate.
"""

import argparse

import current_readable_sdk_runtime120_map_proof_preflight as preflight

COMMAND = preflight.BUILD_ADMISSION_COMMAND
AUTHORITY_SCHEMA = preflight.AUTHORITY_SCHEMA
GO_SCHEMA = preflight.GO_SCHEMA
GRANT = preflight.GRANT
ENV = ('RUNTIME120_MAP_PROOF_AUTHORITY', 'RUNTIME120_MAP_PROOF_PREFLIGHT',
       'RUNTIME120_MAP_PROOF_GO', 'RUNTIME120_MAP_PROOF_CLAIM',
       'RUNTIME120_MAP_PROOF_CAP_FD')


def verify_build_grant(authority, receipt, go, claim):
    """Fail closed until a reviewed signed proof grant and launcher exist."""
    raise ValueError('runtime120 Map proof build grant is not implemented')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser(COMMAND)
    for argument in ('authority', 'preflight', 'go', 'claim'):
        check.add_argument('--' + argument, required=True)
    args = parser.parse_args()
    if args.command == COMMAND:
        verify_build_grant(args.authority, args.preflight, args.go, args.claim)


if __name__ == '__main__':
    main()
