#!/usr/bin/env python3

# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Compare checked-in Rust fixtures with fresh Compact compiler output.

Set COMPACTC to a Ledger 9 compactc executable. Pass --update to replace
stale generated fixture libraries after reviewing the backend changes.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "examples" / "rust_backend"
FIXTURES = ROOT / "tests-rust-backend"
BACKEND = ROOT / "target" / "debug" / "compact-rustc"
import fixture_inventory
from fixture_output_audit import FixtureOutputAudit

# Compatibility alias for existing evidence scripts. The mapping is owned once.
EXTRA_SOURCES = fixture_inventory.extra_sources(ROOT)


def run(command: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="write fresh generated fixtures")
    parser.add_argument("--only", action="append", default=[],
                        help="check one source basename (repeatable) for a focused gate")
    parser.add_argument("--retain-output", type=Path,
                        help="retain compiler/formatter output and results in a new absolute directory")
    parser.add_argument("--compiler-launcher", type=Path,
                        help="invoke the compiler through this interpreter (one executable path)")
    parser.add_argument("--rustfmt", type=Path, default=Path("rustfmt"),
                        help="formatter executable (default: rustfmt from PATH)")
    args = parser.parse_args()

    with FixtureOutputAudit(args.retain_output, ROOT, update=args.update) as audit:
        return check(args, audit)


def check(args, audit: FixtureOutputAudit) -> int:
    compiler = os.environ.get("COMPACTC")
    if compiler is None:
        build = run(["cargo", "build", "-q", "-p", "compact-rust-backend", "--bin", "compact-rustc"])
        if build.returncode:
            sys.stderr.write(build.stderr)
            audit.finish(build.returncode, checked=0, changed=[], failures=[build.stderr])
            return build.returncode

    checked = 0
    changed = []
    failures = []
    registrations = {row.source: row for row in fixture_inventory.source_registry(ROOT)}
    source_fixtures = [(row.source, fixture_inventory.emission_fixture(row, ROOT))
                       for row in registrations.values()
                       if fixture_inventory.emission_fixture(row, ROOT) is not None]
    if args.only:
        selected = set(args.only)
        source_fixtures = [(source, fixture) for source, fixture in source_fixtures
                           if source.name in selected]
        missing = selected - {source.name for source, _ in source_fixtures}
        if missing:
            raise SystemExit(f"unknown fixture source basename(s): {sorted(missing)}")
    for source, fixture in sorted(source_fixtures):
        if not fixture.exists() and not args.update:
            failures.append(f"{source.name}: missing {fixture.relative_to(ROOT)}")
            continue
        with tempfile.TemporaryDirectory(prefix="compact-rust-fixture-") as output, \
             audit.fixture(source, fixture, Path(output), failures, changed) as capture:
            if compiler is None and registrations[source].frontend_flags:
                failures.append(f"{source.name}: set COMPACTC to pass registered frontend flags")
                continue
            functional = "--rust-functional-ledger9" in registrations[source].frontend_flags
            # Keep source labels portable in the complete, unmodified checked
            # program assets. Passing a relative source path is a compiler input,
            # not post-generation metadata rewriting.
            source_argument = str(source.relative_to(ROOT) if functional else source)
            compile_command = (
                [compiler, "--target", "rust", "--skip-zk",
                 *registrations[source].frontend_flags, source_argument, output]
                if compiler is not None
                else [str(BACKEND), str(source), output]
            )
            if args.compiler_launcher is not None:
                compile_command.insert(0, str(args.compiler_launcher))
            compile_result = capture.run("compiler", compile_command, run)
            capture.snapshot_raw()
            if compile_result.returncode:
                failures.append(f"{source.name}: {compile_result.stderr.strip()}")
                continue
            report = json.loads((Path(output) / "contract/rust-capabilities.json").read_text())
            if report["schema_version"] != 3:
                failures.append(f"{source.name}: wrong capability report schema")
                continue
            for capability in report["circuits"]:
                proof = capability.get("proof_required")
                expected_status = ("not_applicable" if proof is False else
                                   "available" if capability["recorded"] and capability["observed_call"] else
                                   "unavailable")
                if not isinstance(proof, bool) or capability.get("recording_status") != expected_status:
                    failures.append(f"{source.name}.{capability['name']}: proof applicability invariant failed")
                for available, unavailable in (("recorded", "recording_unavailable"),
                                               ("observed_call", "observed_call_unavailable")):
                    gap = capability.get(unavailable)
                    if capability[available] == (gap is not None):
                        failures.append(f"{source.name}.{capability['name']}: {available} reason invariant failed")
                    elif gap is not None and not all(gap.get(key) for key in ("code", "ir_node", "path", "detail")):
                        failures.append(f"{source.name}.{capability['name']}: incomplete {unavailable}")
            generated = Path(output) / "contract" / "lib.rs"
            format_result = capture.run("formatter", [str(args.rustfmt), "--edition", "2024", str(generated)], run)
            capture.snapshot_final()
            if format_result.returncode:
                failures.append(f"{source.name}: {format_result.stderr.strip()}")
                continue
            checked += 1
            fresh = generated.read_bytes()
            programs_changed = False
            if functional:
                fresh_programs = {p.name: p.read_bytes() for p in (Path(output) / "contract/checked-programs").glob("*.json")}
                program_directory = fixture.parent / "checked-programs"
                retained_programs = {p.name: p.read_bytes() for p in program_directory.glob("*.json")}
                if not fresh_programs:
                    failures.append(f"{source.name}: fresh functional checked programs are missing")
                    continue
                programs_changed = fresh_programs != retained_programs
                if programs_changed:
                    if args.update:
                        program_directory.mkdir(parents=True, exist_ok=True)
                        for name, contents in fresh_programs.items():
                            (program_directory / name).write_bytes(contents)
                        for name in retained_programs.keys() - fresh_programs.keys():
                            (program_directory / name).unlink()
                    else:
                        failures.append(f"{source.name}: complete functional checked programs differ")
            if not fixture.is_file() or fresh != fixture.read_bytes():
                changed.append(str(fixture.relative_to(ROOT)))
                if args.update:
                    fixture.parent.mkdir(parents=True, exist_ok=True)
                    fixture.write_bytes(fresh)
            elif programs_changed:
                changed.append(str(fixture.relative_to(ROOT)))

    for failure in failures:
        print(f"FAIL {failure}", file=sys.stderr)
    for path in changed:
        print(f"{'UPDATED' if args.update else 'STALE'} {path}")
    print(f"Checked {checked} fixtures; {len(changed)} {'updated' if args.update else 'stale'}; {len(failures)} failed")
    result = 1 if failures or (changed and not args.update) else 0
    audit.finish(result, checked=checked, changed=changed, failures=failures)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
