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

"""Optional evidence retention for the maintained fixture comparison gate.

Raw compiler output and the final (possibly rustfmt-modified) tree have separate
hashes. This is diagnostic evidence, not compiler authority or proof evidence.
"""

import hashlib
import json
from pathlib import Path
import stat


def file_identity(path: Path):
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError(f"audit input is not a regular file: {path}")
    contents = path.read_bytes()
    return {"bytes": len(contents), "sha256": hashlib.sha256(contents).hexdigest()}


def write_json(path: Path, value):
    with path.open("x") as output:
        json.dump(value, output, indent=2)
        output.write("\n")


def copy_tree(source: Path, destination: Path):
    """Retain complete regular-file trees without following symlinks/devices."""
    if not stat.S_ISDIR(source.lstat().st_mode):
        raise ValueError(f"audit output root is not a directory: {source}")
    destination.mkdir()
    files = {}
    directories = []

    def copy(directory, target):
        for item in sorted(directory.iterdir()):
            relative = item.relative_to(source).as_posix()
            mode = item.lstat().st_mode
            child = target / item.name
            if stat.S_ISDIR(mode):
                child.mkdir()
                directories.append(relative)
                copy(item, child)
            elif stat.S_ISREG(mode):
                contents = item.read_bytes()
                with child.open("xb") as output:
                    output.write(contents)
                files[relative] = {"bytes": len(contents),
                                   "sha256": hashlib.sha256(contents).hexdigest()}
            else:
                raise ValueError(f"audit output is not a regular file/directory: {item}")

    copy(source, destination)
    return {"files": files, "directories": directories}


class FixtureOutputAudit:
    def __init__(self, path: Path | None, root: Path, *, update: bool,
                 defer_create: bool = False):
        self.path = path
        self.root = root
        self.update = update
        self.rows = []
        self.result = None
        self.active = False
        if path is not None:
            if (not path.is_absolute() or ".." in path.parts or
                    any(p.is_symlink() for p in (path, *path.parents))):
                raise ValueError("audit destination must be absolute with no symlink components")
            # No overwrite, implicit parent creation, or deletion of older evidence.
            if not defer_create:
                self.activate()

    def activate(self):
        if self.path is not None and not self.active:
            self.path.mkdir()
            self.active = True

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception, traceback):
        if self.path is not None and self.active:
            write_json(self.path / "run.json", {
                "schema": "compact-fixture-output-audit/v1",
                "root": str(self.root), "update": self.update,
                "result": self.result,
                "exception": None if exception is None else {
                    "type": exception_type.__name__, "message": str(exception)},
                "fixtures": self.rows,
                "scope": "Comparison evidence only; no source authentication, execution or proof claim.",
            })

    def finish(self, result, **comparison):
        self.result = {"exit_code": result, **comparison}

    def fixture(self, source, fixture, output, failures, changed):
        return FixtureCapture(self, source, fixture, output, failures, changed)


class FixtureCapture:
    def __init__(self, audit, source, fixture, output, failures, changed):
        self.audit = audit
        self.output = output
        self.failures = failures
        self.changed = changed
        self.failure_start = len(failures)
        self.changed_start = len(changed)
        self.path = None
        self.snapshots_attempted = set()
        self.record = {}
        if audit.path is not None:
            # Ordinals cannot collide when different registry paths share a basename.
            name = f"{len(audit.rows):04d}"
            self.path = audit.path / name
            self.path.mkdir()
            audit.rows.append({"directory": name, "source": str(source), "fixture": str(fixture)})
            self.record = {
                "source": str(source), "source_identity": file_identity(source),
                "fixture": str(fixture), "fixture_predecessor": file_identity(fixture),
                "program_predecessors": {p.name: file_identity(p) for p in sorted(
                    (fixture.parent / "checked-programs").glob("*.json"))},
                "output": str(output), "commands": [], "raw": None, "final": None,
            }

    def __enter__(self):
        return self

    def run(self, phase, command, runner):
        if self.path is None:
            return runner(command)
        row = {"phase": phase, "argv": command, "cwd": str(self.audit.root),
               "exit_code": None, "stdout": None, "stderr": None}
        self.record["commands"].append(row)
        result = runner(command)
        row.update(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
        return result

    def snapshot_raw(self):
        self.snapshot("raw")

    def snapshot_final(self):
        self.snapshot("final")

    def snapshot(self, phase):
        if self.path is not None and phase not in self.snapshots_attempted:
            self.snapshots_attempted.add(phase)
            try:
                self.record[phase] = copy_tree(self.output, self.path / phase)
            except Exception as error:
                self.record["archive_error"] = {"type": type(error).__name__, "message": str(error)}
                raise

    def __exit__(self, exception_type, exception, traceback):
        if self.path is None:
            return
        self.record["comparison"] = {
            "failures": self.failures[self.failure_start:],
            "changed": self.changed[self.changed_start:],
        }
        self.record["exception"] = None if exception is None else {
            "type": exception_type.__name__, "message": str(exception)}
        try:
            self.snapshot_raw()
            self.snapshot_final()
        finally:
            # Final is not manifest-authenticated raw output: rustfmt may have run
            # or failed part way through. Its exact command status is kept above.
            write_json(self.path / "result.json", self.record)
