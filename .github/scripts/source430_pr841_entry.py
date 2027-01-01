#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""PR841 Source430 source-only inspection entry; hydration always refuses."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys


def main():
    f = sys.flags
    if not (f.isolated == 1 and f.no_site == 1 and f.ignore_environment == 1
            and f.no_user_site == 1 and f.safe_path and f.dont_write_bytecode == 1
            and f.optimize == 0):
        raise SystemExit('source-only entry requires python -I -S -B')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=('inspect-legacy', 'inspect-successor', 'hydrate'))
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument('--check-audience', action='store_true')
    args = ap.parse_args()
    if args.action == 'hydrate':
        raise SystemExit('UNARMED: no pr841 Source430 Root delegation or native issuer')
    path = Path(__file__).resolve().parents[2] / 'tools/compact-rust-backend/source430_pr841_policy.py'
    spec = importlib.util.spec_from_file_location('source430_pr841_policy', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.inspect(args.root, successor=args.action == 'inspect-successor',
                            env=__import__('os').environ if args.check_audience else None)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
