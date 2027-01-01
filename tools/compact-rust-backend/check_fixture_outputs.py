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
import hashlib
import json
import os
import stat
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
import source_consumer_gate
import current_emission_gate
import current_emission_derived_gate
import current_emission_corpus_epoch_gate
import current_emission_source430_gate

# Compatibility alias for existing evidence scripts. The mapping is owned once.
EXTRA_SOURCES = fixture_inventory.extra_sources(ROOT)


def run(command: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)



# The original B4 package has its own immutable whole-output oracles. These are
# separate from current Cargo libraries and independently admitted current75.
B4_ORACLES = ".github/scripts/original_b4_fixture_oracles.json"
B4_ORACLES_SHA256 = "85d06d1806d7a9cbb7b4292124d00295a53d2129c966a6414486e2a18867cf27"


def original_b4_fixtures(registrations, selected):
    """Validate the fixed full76 original/B4 view, never a missing-file fallback."""
    def need(value, message):
        if not value:
            raise ValueError("original B4 oracle: " + message)

    def read(relative):
        need(isinstance(relative, str) and relative and not relative.startswith("/")
             and all(p not in ("", ".", "..") for p in relative.split("/")), "relative ordinary path required")
        current = ROOT
        need(stat.S_ISDIR(current.lstat().st_mode), "ordinary root required")
        for i, part in enumerate(relative.split("/")):
            current = current / part
            st = current.lstat()
            need(stat.S_ISDIR(st.st_mode) if i < len(relative.split("/")) - 1
                 else stat.S_ISREG(st.st_mode) and st.st_nlink == 1,
                 "aliased or special input refused: " + relative)
        return current.read_bytes()

    def checked(value):
        need(isinstance(value, dict) and set(value) == {"path", "bytes", "sha256"}, "exact body pin required")
        raw = read(value["path"])
        need(type(value["bytes"]) is int and value["bytes"] == len(raw)
             and isinstance(value["sha256"], str)
             and hashlib.sha256(raw).hexdigest() == value["sha256"], "body changed: " + value["path"])
        return ROOT / value["path"]

    raw = read(B4_ORACLES)
    need(hashlib.sha256(raw).hexdigest() == B4_ORACLES_SHA256, "fixed manifest changed")
    data = json.loads(raw)
    need(set(data) == {"schema", "b4Source", "oracleBase", "routes", "entries"}
         and data["schema"] == "compact-original-b4-fixture-oracles/v1"
         and data["b4Source"] == "b4fe21fade2818ea77798033e206a6d03ca5e631"
         and data["oracleBase"] == "34816fa827775834c22689633af39b662de10e49", "fixed manifest epoch required")
    need(data["routes"]["path"] == ".github/scripts/original_fixture_routes.json", "fixed route role required")
    routes = json.loads(checked(data["routes"]).read_bytes())
    entries = data["entries"]
    need(isinstance(entries, list) and len(entries) == 76, "complete76 manifest required")
    sources = [entry["source"]["path"] for entry in entries]
    need(sources == routes["routes"]["b4"] and len(set(sources)) == 76, "exact B4 route domain required")
    need(len(selected) == 76 and {source.relative_to(ROOT).as_posix() for source, _ in selected} == set(sources),
         "full76 selection required")
    expected = dict(selected)
    result = []
    program_paths = set()
    for entry in entries:
        need(set(entry) == {"source", "currentSource", "frontendFlags", "currentFixture", "originalFixture", "baseFixturePath", "programs"},
             "exact original row required")
        source = checked(entry["source"])
        row = registrations[source]
        need(entry["source"]["sha256"] == row.source_sha256 and entry["frontendFlags"] == list(row.frontend_flags),
             "original source/flags changed")
        if row.current_source is None:
            need(entry["currentSource"] is None, "unexpected current source")
        else:
            need(checked(entry["currentSource"]) == row.current_source
                 and entry["currentSource"]["sha256"] == row.current_source_sha256, "current source pair changed")
        need(checked(entry["currentFixture"]) == expected[source], "current fixture role changed")
        original = checked(entry["originalFixture"])
        programs = entry["programs"]
        need(isinstance(programs, list), "complete Program list required")
        names = set()
        for program in programs:
            path = checked(program)
            need(path.parent == original.parent / "checked-programs" and path.suffix == ".json"
                 and path.name not in names and path not in program_paths, "Program role/duplicate changed")
            names.add(path.name)
            program_paths.add(path)
        actual = original.parent / "checked-programs"
        if actual.exists() or actual.is_symlink():
            need(stat.S_ISDIR(actual.lstat().st_mode), "aliased or special Program directory refused")
            need({p.name for p in actual.iterdir()} == names, "complete Program namespace changed")
        else:
            need(not names, "complete Program namespace missing")
        result.append((source, original))
    need(len(program_paths) == 67, "complete B4 Program67 required")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="write fresh generated fixtures")
    parser.add_argument("--original-b4-oracles", action="store_true",
                        help="explicit immutable original/B4 full76 oracle view")
    parser.add_argument("--only", action="append", default=[],
                        help="check a source basename or exact repository-relative source path (repeatable)")
    parser.add_argument("--current-emission-admission", help="explicit repository-relative current-golden admission")
    parser.add_argument("--current-emission-admission-sha256", help="independently authenticated admission SHA256")
    parser.add_argument("--current-emission-schema", choices=("legacy-v1", "derived-audit-v2", "corpus-epoch-v1", "corpus-source430-v1", "corpus-source430-v2", "corpus-e08-v2", "corpus-d2-v2", "corpus-pr831-cohort-v2", "corpus-pr841-runtime120-v1"), default="legacy-v1")
    parser.add_argument("--current-readable75", action="store_true", help="explicit signed current D2 readable Rust75 comparison; Programs remain historical")
    parser.add_argument("--current-emission-v2-map", help="explicit repository-relative Root-authenticated v2 input map")
    parser.add_argument("--current-emission-v2-map-sha256", help="independently authenticated whole v2 map SHA256")
    parser.add_argument("--current-emission-reproduction-admission")
    parser.add_argument("--current-emission-reproduction-admission-sha256")
    parser.add_argument("--current-emission-compiler-import-context", help="independent same-run native import context JSON; never inferred from an admission")
    parser.add_argument("--current-emission-source430-inputs-root", type=Path,
                        help="separate fixed static archive and controls for PR841")
    parser.add_argument("--current-emission-caller-receipt-root", type=Path,
                        help="separate native caller evidence root for PR841")
    parser.add_argument("--current-emission-caller-receipt-path",
                        help="relative native caller receipt role for PR841")
    parser.add_argument("--current-emission-caller-receipt-sha256",
                        help="independently authenticated native caller receipt digest")
    parser.add_argument("--current-emission-consumer-evidence-root", type=Path,
                        help="fresh 0700 evidence root for PR841 historical projection")
    parser.add_argument("--fixture-source", choices=("registered", "original", "current"), default="registered",
                        help="explicit original retained lane or admitted current-only lane; registered preserves existing default")
    parser.add_argument("--retain-output", type=Path,
                        help="retain compiler/formatter output and results in a new absolute directory")
    parser.add_argument("--compiler-launcher", type=Path,
                        help="invoke the compiler through this interpreter (one executable path)")
    parser.add_argument("--rustfmt", type=Path, default=Path("rustfmt"),
                        help="formatter executable (default: rustfmt from PATH)")
    args = parser.parse_args()

    with FixtureOutputAudit(args.retain_output, ROOT, update=args.update,
                            defer_create=args.current_emission_schema == "corpus-pr841-runtime120-v1") as audit:
        return check(args, audit, parser)


def check(args, audit: FixtureOutputAudit, parser) -> int:
    current_requested = args.current_emission_admission is not None
    original_b4 = getattr(args, "original_b4_oracles", False)
    if original_b4 and (args.fixture_source != "original" or args.update or current_requested):
        parser.error("original B4 oracles require the explicit read-only original lane")
    if original_b4 and not os.environ.get("COMPACTC"):
        parser.error("original B4 oracles require explicit COMPACTC")
    if current_requested != (args.current_emission_admission_sha256 is not None):
        parser.error("current admission path and independent SHA256 are required together")
    if current_requested and args.compiler_launcher is not None:
        parser.error("current emission admission forbids an unbound compiler launcher")

    e08_v2 = args.current_emission_schema == "corpus-e08-v2"
    d2_v2 = args.current_emission_schema == "corpus-d2-v2"
    pr831_v2 = args.current_emission_schema == "corpus-pr831-cohort-v2"
    pr841_v1 = args.current_emission_schema == "corpus-pr841-runtime120-v1"
    readable75=getattr(args,"current_readable75",False)
    if (pr831_v2 or pr841_v1) and not readable75:
        parser.error("versioned Source430 requires explicit complete current-readable75 comparison")
    if readable75 and (not (d2_v2 or pr831_v2 or pr841_v1) or args.fixture_source!="current" or args.update or args.only or not current_requested):
        parser.error("readable75 requires complete explicit read-only D2 current lane")
    source430_v2 = args.current_emission_schema in ("corpus-source430-v2", "corpus-e08-v2", "corpus-d2-v2", "corpus-pr831-cohort-v2", "corpus-pr841-runtime120-v1")
    if (e08_v2 or d2_v2 or pr831_v2 or pr841_v1) and args.only:
        parser.error("explicit e08 fixture audience requires the full75 cohort")
    v2_map_present = args.current_emission_v2_map is not None
    if v2_map_present != (args.current_emission_v2_map_sha256 is not None) or source430_v2 != v2_map_present:
        parser.error("explicit Source430 v2 requires its independent map path/SHA256 pair; other routes forbid it")
    source430_requested = args.current_emission_schema in ("corpus-source430-v1", "corpus-source430-v2", "corpus-e08-v2", "corpus-d2-v2", "corpus-pr831-cohort-v2", "corpus-pr841-runtime120-v1")
    epoch_requested = args.current_emission_schema in ("corpus-epoch-v1", "corpus-source430-v1", "corpus-source430-v2", "corpus-e08-v2", "corpus-d2-v2", "corpus-pr831-cohort-v2", "corpus-pr841-runtime120-v1")
    derived_requested = args.current_emission_schema in ("derived-audit-v2", "corpus-epoch-v1", "corpus-source430-v1", "corpus-source430-v2", "corpus-e08-v2", "corpus-d2-v2", "corpus-pr831-cohort-v2", "corpus-pr841-runtime120-v1")
    compiler_import_context = None
    if args.current_emission_compiler_import_context is not None:
        if not derived_requested or args.fixture_source != "current" or args.update:
            parser.error("compiler import context requires the explicit read-only derived current lane")
        try:
            compiler_import_context = json.loads(args.current_emission_compiler_import_context)
        except ValueError:
            parser.error("compiler import context must be JSON")
    if epoch_requested and (args.fixture_source != "current" or args.update or compiler_import_context is None):
        parser.error("corpus epoch requires explicit read-only current lane and independent same-run context")
    reproduction_present = args.current_emission_reproduction_admission is not None
    if reproduction_present != (args.current_emission_reproduction_admission_sha256 is not None):
        parser.error("reproduction admission path and independent SHA256 are required together")
    if derived_requested and (not current_requested or not reproduction_present):
        parser.error("derived audit requires explicit staging and host reproduction admissions")
    if not derived_requested and reproduction_present:
        parser.error("reproduction admission requires explicit derived-audit-v2 schema")
    if args.fixture_source == "original" and current_requested:
        parser.error("original fixture lane cannot use current-golden admissions")
    if args.fixture_source == "current" and not current_requested:
        parser.error("current fixture lane requires explicit admission")
    pr841_options = tuple(getattr(args, name, None) for name in (
        'current_emission_source430_inputs_root',
        'current_emission_caller_receipt_root',
        'current_emission_caller_receipt_path',
        'current_emission_caller_receipt_sha256',
        'current_emission_consumer_evidence_root'))
    if pr841_v1 != all(value is not None for value in pr841_options) or (
            not pr841_v1 and any(value is not None for value in pr841_options)):
        parser.error("PR841 requires its five explicit static/caller/consumer roles; other lanes forbid them")
    if pr841_v1:
        boot = globals().get('__current75_bootstrap__')
        if boot is None or not boot.isolated():
            parser.error("PR841 full75 requires the closed native Linux x86 entry")
        boot.check()
        import source430_pr841_reader as pr841_reader
    else:
        pr841_reader = None
    current_reader = (pr841_reader if pr841_v1 else
                      current_emission_source430_gate if source430_requested else
                      current_emission_corpus_epoch_gate if epoch_requested else
                      current_emission_derived_gate if derived_requested else current_emission_gate)

    compiler = os.environ.get("COMPACTC")
    if current_requested and compiler is None:
        failure = "current emission requires explicitly admitted COMPACTC"
        print(f"FAIL {failure}", file=sys.stderr)
        audit.finish(1, checked=0, changed=[], failures=[failure])
        return 1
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
    if args.fixture_source == "current":
        source_fixtures = [(source, fixture) for source, fixture in source_fixtures
                           if registrations[source].current_source is not None]
    if args.only:
        selected = set(args.only)
        source_fixtures = [(source, fixture) for source, fixture in source_fixtures
                           if source.name in selected or source.relative_to(ROOT).as_posix() in selected]
        missing = selected - {selector for source, _ in source_fixtures
                              for selector in (source.name, source.relative_to(ROOT).as_posix())}
        if missing:
            raise SystemExit(f"unknown fixture source selector(s): {sorted(missing)}")
    original_b4_selection = list(source_fixtures)
    if original_b4:
        try:
            source_fixtures = original_b4_fixtures(registrations, original_b4_selection)
        except (ValueError, OSError, KeyError, TypeError) as error:
            failure = f"original B4 oracle binding: {error}"
            print(f"FAIL {failure}", file=sys.stderr)
            audit.finish(1, checked=0, changed=[], failures=[failure])
            return 1
    current_bindings = {}
    if current_requested and not args.update and (source430_v2 or any(registrations[source].current_source is not None
                                                      for source, _ in source_fixtures)):
        try:
            if pr841_v1:
                current_bindings, current_reader = current_reader.load_bindings(
                    ROOT, args.current_emission_admission, args.current_emission_admission_sha256,
                    compiler, reproduction_path=args.current_emission_reproduction_admission,
                    reproduction_sha256=args.current_emission_reproduction_admission_sha256,
                    compiler_import_context=compiler_import_context,
                    authority_map_path=args.current_emission_v2_map,
                    authority_map_sha256=args.current_emission_v2_map_sha256,
                    inputs_root=args.current_emission_source430_inputs_root,
                    caller_receipt_root=args.current_emission_caller_receipt_root,
                    caller_receipt_path=args.current_emission_caller_receipt_path,
                    caller_receipt_sha256=args.current_emission_caller_receipt_sha256,
                    consumer_evidence_root=args.current_emission_consumer_evidence_root)
            elif source430_v2:
                current_bindings = current_reader.load_bindings_v2_map(
                    ROOT, args.current_emission_admission, args.current_emission_admission_sha256, compiler,
                    reproduction_path=args.current_emission_reproduction_admission,
                    reproduction_sha256=args.current_emission_reproduction_admission_sha256,
                    compiler_import_context=compiler_import_context,
                    authority_map_path=args.current_emission_v2_map,
                    authority_map_sha256=args.current_emission_v2_map_sha256,
                    fixed_profile="pr831-cohort-v1" if pr831_v2 else "d2" if d2_v2 else "e08" if e08_v2 else "source430")
            elif derived_requested:
                if compiler_import_context is None:
                    current_bindings = current_reader.load_bindings(
                        ROOT, args.current_emission_admission, args.current_emission_admission_sha256, compiler,
                        reproduction_path=args.current_emission_reproduction_admission,
                        reproduction_sha256=args.current_emission_reproduction_admission_sha256)
                else:
                    current_bindings = current_reader.load_bindings(
                        ROOT, args.current_emission_admission, args.current_emission_admission_sha256, compiler,
                        reproduction_path=args.current_emission_reproduction_admission,
                        reproduction_sha256=args.current_emission_reproduction_admission_sha256,
                        compiler_import_context=compiler_import_context)
            else:
                current_bindings = current_reader.load_bindings(
                    ROOT, args.current_emission_admission, args.current_emission_admission_sha256, compiler)
            if readable75 and not pr841_v1:
                import current_emission_history_bridge as bridge
                try:
                    readable_reader=bridge.Readable75Reader(ROOT,current_reader,current_bindings,args.current_emission_v2_map,args.current_emission_v2_map_sha256,fixed_profile="pr831-cohort-v1" if pr831_v2 else "d2")
                except BaseException:
                    current_reader.finish_batch(current_bindings)
                    raise
                current_reader=readable_reader
                current_bindings=current_reader.wrapped
            # load_bindings checked this exact file; never hand a basename to PATH.
            compiler = str(Path(compiler) if Path(compiler).is_absolute() else ROOT / compiler)
        except (ValueError, OSError, KeyError, TypeError) as error:
            failure = f"current emission admission: {error}"
            print(f"FAIL {failure}", file=sys.stderr)
            audit.finish(1, checked=0, changed=[], failures=[failure])
            return 1
    try:
        if pr841_v1:
            audit.activate()  # No retained output before the F885/source admission.
        if derived_requested and args.fixture_source == "current" and not args.only:
            if {source for source, _ in source_fixtures} != set(current_bindings):
                failures.append("current lane does not cover the complete admitted75 cohort")
        for source, fixture in sorted(source_fixtures) if not failures else []:
            registration = registrations[source]
            if args.update and registration.current_source is not None:
                failures.append(f"{source.name}: current source cannot update an original oracle")
                continue
            if current_requested and registration.current_source is not None:
                # Missing bindings refuse; the retained oracle is never a fallback.
                fixture = current_bindings[source].fixture
            if not fixture.exists() and not args.update:
                failures.append(f"{source.name}: missing {fixture.relative_to(ROOT)}")
                continue
            with tempfile.TemporaryDirectory(prefix="compact-rust-fixture-") as temporary_output:
                # Resolve this newly owned root once. Readers still refuse aliases
                # within it; producer, audit and formatter receive the same canonical root.
                output = str(Path(temporary_output).resolve(strict=True))
                with audit.fixture(source, fixture, Path(output), failures, changed) as capture:
                    if compiler is None and registrations[source].frontend_flags:
                        failures.append(f"{source.name}: set COMPACTC to pass registered frontend flags")
                        continue
                    functional = "--rust-functional-ledger9" in registrations[source].frontend_flags
                    # Keep source labels portable in the complete, unmodified checked
                    # program assets. Passing a relative source path is a compiler input,
                    # not post-generation metadata rewriting.
                    current = registration.source if args.fixture_source == "original" else registration.compile_source
                    source_argument = str(current.relative_to(ROOT) if functional or source in current_bindings else current)
                    compile_command = (
                        [compiler, "--target", "rust", "--skip-zk",
                         *(["--feature-zkir-v3"] if source in current_bindings else []),
                         *registrations[source].frontend_flags, source_argument, output]
                        if compiler is not None
                        else [str(BACKEND), str(current), output]
                    )
                    if args.compiler_launcher is not None:
                        compile_command.insert(0, str(args.compiler_launcher))
                    try:
                        source_consumer_gate.check_input_fingerprints([registration])
                        if source in current_bindings:
                            current_reader.unchanged(current_bindings[source])
                        compile_result = capture.run("compiler", compile_command, run)
                        capture.snapshot_raw()
                        source_consumer_gate.check_input_fingerprints([registration])
                        if source in current_bindings:
                            current_reader.unchanged(current_bindings[source])
                    except ValueError as error:
                        failures.append(f"{source.name}: {error}")
                        continue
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
                    try:
                        source_consumer_gate.check_input_fingerprints([registration])
                        if source in current_bindings:
                            current_reader.unchanged(current_bindings[source])
                    except ValueError as error:
                        failures.append(f"{source.name}: {error}")
                        continue
                    checked += 1
                    fresh = generated.read_bytes()
                    current_expected = None
                    if source in current_bindings:
                        try:
                            current_expected = current_reader.expected_outputs(current_bindings[source])
                            if not functional and current_emission_gate.fresh_programs(Path(output)):
                                raise ValueError("unexpected programs for ordinary current output")
                        except (ValueError, OSError) as error:
                            failures.append(f"{source.name}: {error}")
                            continue
                    programs_changed = False
                    if functional:
                        try:
                            fresh_programs = (current_emission_gate.fresh_programs(Path(output)) if current_expected is not None
                                else {p.name: p.read_bytes() for p in (Path(output) / "contract/checked-programs").glob("*.json")})
                        except (ValueError, OSError) as error:
                            failures.append(f"{source.name}: {error}")
                            continue
                        program_directory = fixture.parent / "checked-programs"
                        retained_programs = (current_expected[1] if current_expected is not None
                            else {p.name: p.read_bytes() for p in program_directory.glob("*.json")})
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
                    if not fixture.is_file() or fresh != (current_expected[0] if current_expected is not None else fixture.read_bytes()):
                        changed.append(str(fixture.relative_to(ROOT)))
                        if args.update:
                            fixture.parent.mkdir(parents=True, exist_ok=True)
                            fixture.write_bytes(fresh)
                    elif programs_changed:
                        changed.append(str(fixture.relative_to(ROOT)))

    finally:
        if original_b4:
            try:
                original_b4_fixtures(registrations, original_b4_selection)
            except (ValueError, OSError, KeyError, TypeError) as error:
                failures.append(f"final original B4 snapshot barrier: {error}")
        if derived_requested and current_bindings:
            try:
                current_reader.finish_batch(current_bindings)
            except (ValueError, OSError, KeyError, TypeError) as error:
                failures.append(f"final current snapshot barrier: {error}")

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
