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

#!/usr/bin/env python3
"""Track exact temporary paths owned by one Codex iteration; never delete data."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import sys
from datetime import datetime, timezone


def owner_id(value: str | None) -> str:
    value = value or os.environ.get("CODEX_THREAD_ID")
    if not value or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value):
        raise ValueError("set CODEX_THREAD_ID or pass a simple --owner identifier")
    return value


def resource_path(value: str) -> str:
    path = Path(value).expanduser()
    if not path.is_absolute() or str(path) in {"/", str(Path.home())}:
        raise ValueError("--path must be an absolute resource path, not / or home")
    return str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", help="defaults to CODEX_THREAD_ID")
    parser.add_argument("--ledger-dir", type=Path, default=Path.home() / ".codex/iteration-resources")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="record a resource this iteration created exclusively")
    add.add_argument("--kind", choices=("target", "worktree"), required=True)
    add.add_argument("--path", required=True)
    sub.add_parser("list", help="show resources still owned by this iteration")
    done = sub.add_parser("done", help="close a record after the exact path is gone")
    done.add_argument("--path", required=True)
    defer = sub.add_parser("defer", help="keep a record and explain why it remains")
    defer.add_argument("--path", required=True)
    defer.add_argument("--reason", required=True)
    args = parser.parse_args()
    try:
        owner = owner_id(args.owner)
        args.ledger_dir.mkdir(parents=True, exist_ok=True)
        ledger = args.ledger_dir / f"{owner}.json"
        lock = args.ledger_dir / f"{owner}.lock"
        with lock.open("a+") as lock_file:
            fcntl.flock(lock_file, fcntl.LOCK_EX)
            records = json.loads(ledger.read_text()) if ledger.exists() else []
            if args.command == "list":
                print(json.dumps(records, indent=2))
                return 0
            path = resource_path(args.path)
            current = next((r for r in records if r["path"] == path), None)
            if args.command == "add":
                if current is None:
                    records.append({"kind": args.kind, "path": path,
                                    "created_at": datetime.now(timezone.utc).isoformat(),
                                    "state": "owned"})
                elif current["kind"] != args.kind:
                    raise ValueError("path already recorded with a different kind")
                else:
                    current["state"] = "owned"
                    current.pop("reason", None)
            elif current is None:
                raise ValueError("path is not in this iteration's ledger")
            elif args.command == "done":
                if os.path.lexists(path):
                    raise ValueError("path still exists; clean it before marking done")
                records.remove(current)
            elif args.command == "defer":
                current["state"] = "deferred"
                current["reason"] = args.reason
            temporary = ledger.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(records, indent=2) + "\n")
            os.replace(temporary, ledger)
            print(json.dumps(records, indent=2))
            return 0
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"resource_ledger: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
