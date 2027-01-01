#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Unarmed, separately versioned PR841 native Vector entry source.

The inspect command is source review only. No run/completed action is exposed
until a separately reviewed closed entry, exact workflow and Root signature
replace this unarmed version.
"""
import sys


def main():
    flags = sys.flags
    if not (flags.isolated == 1 and flags.no_site == 1
            and flags.ignore_environment == 1 and flags.no_user_site == 1
            and flags.safe_path and flags.dont_write_bytecode == 1
            and flags.optimize == 0):
        raise SystemExit("PR841 source inspection requires python -I -S -B")
    if len(sys.argv) != 2 or sys.argv[1] not in ("inspect", "run", "completed"):
        raise SystemExit("explicit PR841 native action required")
    if sys.argv[1] != "inspect":
        raise SystemExit("PR841 native policy is unarmed: Root signed subject and workflow are absent")

    import importlib.util
    import json
    from pathlib import Path
    root = Path(__file__).absolute().parents[2]
    source = root / ".github/scripts/native_vector_pr841_policy.py"
    spec = importlib.util.spec_from_file_location("native_vector_pr841_policy", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    print(json.dumps(module.inspect(root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
