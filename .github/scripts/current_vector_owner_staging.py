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
"""Finite staging custody for the new original Vector owner job only.

Run after independently authenticated import/capture/payload/stage and before
the recorder or owner source snapshot. This does not authenticate those inputs
or qualify compiler behavior. Existing payload and historical readers are not
changed; a historical reader needing the hydrated selector must run beforehand.
"""
if not __debug__:
    raise RuntimeError("optimized staging validation refused")

import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import tarfile
import time

import current_emission_payload as payload

NATIVE = "tools/compact-rust-backend/tests/current-emission-native/"
NATIVE_MODES = {NATIVE + name: mode for name, mode in (
    ("compiler/compactc", 0o555), ("import.json", 0o444),
    ("ci-source.json", 0o444), ("ci-staging-admission.json", 0o444),
    ("ci-reproduction.json", 0o444))}
CHANNEL = "tools/compact-rust-backend/tests/current-emission-payload.json"
ARCHIVE = "tools/compact-rust-backend/tests/current-emission-payload.tar.gz"
require = payload.require


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def git(root, *args):
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=root,
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15).stdout


def expected_directories(names, prefix):
    return {str(parent) for name in names for parent in PurePosixPath(name).parents
            if str(parent).startswith(prefix.rstrip("/"))}


def retained(root, name, body):
    require(len(body) <= 8 * 1024**2, "bounded staging evidence required")
    parent, leaf, chain, opened = root.parent(name)
    fd = None
    try:
        root.check_parent(chain)
        fd = os.open(leaf, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=parent)
        pending = memoryview(body)
        while pending:
            count = os.write(fd, pending)
            require(count > 0, "short staging evidence write")
            pending = pending[count:]
        os.fchmod(fd, 0o444); os.fsync(fd)
        before = os.fstat(fd)
        os.lseek(fd, 0, os.SEEK_SET)
        actual = bytearray()
        while chunk := os.read(fd, 1048576):
            actual.extend(chunk)
        require(bytes(actual) == body and stat.S_ISREG(before.st_mode)
                and before.st_nlink == 1 and before.st_uid == os.getuid()
                and payload.stamp(before) == payload.stamp(os.fstat(fd))
                == payload.stamp(os.stat(leaf, dir_fd=parent, follow_symlinks=False)),
                "staging evidence changed during write")
        root.check_parent(chain)
    finally:
        if fd is not None:
            os.close(fd)
        for held in reversed(opened):
            os.close(held)
    return dict(path=str(root.path / name), bytes=len(body), sha256=payload.digest(body), mode="100444")


def payload_index(root):
    channel_raw, _ = root.read(CHANNEL)
    require(channel_raw == git(root.path, "show", "HEAD:" + CHANNEL), "committed payload channel required")
    channel = json.loads(channel_raw)
    require(channel["schema"] == "compact-current-emission-payload-channel/v1"
            and channel["archive"] == "current-emission-payload.tar.gz"
            and channel["index_sha256"] == payload.INDEX_SHA256
            and channel["files"] == payload.ROW_COUNT
            and channel["body_bytes"] == payload.TOTAL_BYTES,
            "fixed payload channel contract required")
    parent, fd, before = payload.read_input(root.path / ARCHIVE, payload.MAX_ARCHIVE)
    try:
        require(before[6] == channel["archive_bytes"]
                and payload.hash_input(parent, fd, Path(ARCHIVE).name, before) == channel["archive_sha256"],
                "committed payload archive differs")
        source, _ = root.read(NATIVE + "ci-source.json")
        require(json.loads(source)["archiveSHA256"] == channel["archive_sha256"],
                "captured payload channel/archive differs")
        os.lseek(fd, 0, os.SEEK_SET)
        with os.fdopen(os.dup(fd), "rb") as stream, tarfile.open(fileobj=stream, mode="r:gz") as archive:
            first = archive.next()
            require(first is not None and first.name == "payload-index.json"
                    and first.type == tarfile.REGTYPE and first.mode == 0o444
                    and not first.pax_headers and first.size == payload.INDEX_BYTES,
                    "fixed payload index member required")
            with archive.extractfile(first) as item:
                raw = item.read(first.size + 1)
            require(len(raw) == first.size, "payload index size differs")
        require(payload.hash_input(parent, fd, Path(ARCHIVE).name, before) == channel["archive_sha256"],
                "payload archive changed during index read")
        return raw, payload.index_rows(raw)
    finally:
        os.close(fd); parent.close()


class Staging:
    def __init__(self, root, required):
        self.root = payload.Root(Path(root))
        try:
            self.required = required
            self.states, self.rows = {}, {}
            self.head = git(self.root.path, "rev-parse", "HEAD").decode().strip()
            self.stub = git(self.root.path, "show", "HEAD:" + payload.SIDECAR)
            entry = git(self.root.path, "ls-tree", "HEAD", "--", payload.SIDECAR).decode().split()
            require(entry[0] == "100644" and len(self.stub) == 80
                    and payload.digest(self.stub) == payload.EMPTY_SIDECAR_SHA256,
                    "exact committed empty selector and mode required")
        except BaseException:
            self.root.close()
            raise

    def measure(self, name, sha, size, mode, *, initial=False):
        body, state = self.root.read(name, None if initial else self.states[name])
        require(len(body) == size and payload.digest(body) == sha
                and stat.S_IMODE(state[4]) == mode, "staged body/mode differs: " + name)
        if initial:
            self.states[name] = state
        return body

    def namespace(self, prefix, names):
        actual = self.root.namespace(prefix)
        require(actual == (set(names), expected_directories(names, prefix)),
                "extra/incomplete staged namespace: " + prefix)

    def check(self):
        deadline = time.monotonic() + 120
        require(git(self.root.path, "rev-parse", "HEAD").decode().strip() == self.head,
                "staging execution head changed")
        if self.required:
            for name, row in self.rows.items():
                self.measure(name, row["sha256"], row["bytes"], 0o444)
            for name, row in self.native.items():
                self.measure(name, row["sha256"], row["bytes"], NATIVE_MODES[name])
            for prefix in payload.PREFIXES:
                self.namespace(prefix, [name for name in self.rows if name.startswith(prefix)])
            self.namespace(NATIVE, self.native)
        else:
            require(all(not os.path.lexists(self.root.path / prefix.rstrip("/"))
                        for prefix in (*payload.PREFIXES, NATIVE)), "local lane acquired staged namespace")
        self.measure(payload.SIDECAR, payload.EMPTY_SIDECAR_SHA256, 80, 0o644)
        require(not git(self.root.path, "status", "--porcelain"), "owner staging requires wholly clean Git")
        self.root.check()
        require(time.monotonic() < deadline, "staging guard 120-second deadline")

    def close(self):
        self.root.close()


def restore_stub(stage):
    """Restore only the authenticated selector; no checkout/reset or exclusions."""
    root = stage.root
    parent, leaf, chain, opened = root.parent(payload.SIDECAR)
    fd = None
    try:
        root.check_parent(chain)
        # Owner-created 0444 payload file: hold its inode before enabling write.
        fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
        require(payload.stamp(os.fstat(fd)) == stage.states[payload.SIDECAR], "selector rebound before restore")
        os.fchmod(fd, 0o644)
        changed = payload.stamp(os.fstat(fd))
        require(changed == payload.stamp(os.stat(leaf, dir_fd=parent, follow_symlinks=False)), "selector rebound during mode restore")
        writable = os.open(leaf, os.O_RDWR | os.O_NOFOLLOW, dir_fd=parent)
        try:
            require(payload.stamp(os.fstat(writable)) == changed, "selector writable inode rebound")
            os.ftruncate(writable, 0)
            count = os.write(writable, stage.stub)
            require(count == len(stage.stub), "short selector restore")
            os.fsync(writable)
            stage.states[payload.SIDECAR] = payload.stamp(os.fstat(writable))
        finally:
            os.close(writable)
        root.check_parent(chain)
    finally:
        if fd is not None:
            os.close(fd)
        for held in reversed(opened):
            os.close(held)
    stage.measure(payload.SIDECAR, payload.EMPTY_SIDECAR_SHA256, 80, 0o644)


def prepare(root, evidence, *, required=True):
    """Return a held .check()/.close() guard and .receipt pin.

    required=False is an explicit wholly unstaged local lane, never a partial
    native fallback. The caller still authenticates import and Source-v2 inputs.
    """
    require(type(required) is bool, "explicit staging lane required")
    deadline = time.monotonic() + 120
    stage = Staging(root, required)
    eroot = None
    try:
        require(not git(stage.root.path, "diff", "--cached", "--name-only"), "staged Git changes refused")
        if required:
            require(git(stage.root.path, "status", "--porcelain", "--untracked-files=all")
                    == (" M " + payload.SIDECAR + "\n").encode(),
                    "unrelated dirty Source refused before restore")
            require(git(stage.root.path, "diff", "--name-only", "HEAD").decode().splitlines() == [payload.SIDECAR],
                    "only hydrated selector may differ before restore")
            raw, rows = payload_index(stage.root)
            for name, row in rows.items():
                stage.measure(name, row["sha256"], row["bytes"], 0o444, initial=True)
            stage.native = {}
            for name, mode in NATIVE_MODES.items():
                body, state = stage.root.read(name)
                stage.native[name] = dict(bytes=len(body), sha256=payload.digest(body))
                stage.measure(name, payload.digest(body), len(body), mode, initial=True)
            for prefix in payload.PREFIXES:
                stage.namespace(prefix, [name for name in rows if name.startswith(prefix)])
            stage.namespace(NATIVE, stage.native)
            stage.rows = {name: row for name, row in rows.items() if name != payload.SIDECAR}
            hydrated = stage.root.read(payload.SIDECAR, stage.states[payload.SIDECAR])[0]
        else:
            require(all(not os.path.lexists(stage.root.path / prefix.rstrip("/"))
                        for prefix in (*payload.PREFIXES, NATIVE)), "partial/present staging forbidden in local lane")
            require(not git(stage.root.path, "status", "--porcelain"), "unstaged local lane requires clean Git")
            stage.measure(payload.SIDECAR, payload.EMPTY_SIDECAR_SHA256, 80, 0o644, initial=True)
        evidence = Path(evidence)
        require(not evidence.is_relative_to(stage.root.path)
                or evidence.is_relative_to(stage.root.path / "target"), "staging evidence must be outside Source or under target")
        eroot = payload.Root(evidence)
        os.mkdir("owner-staging", 0o700, dir_fd=eroot.fd)
        eroot.check()
        receipt = dict(schema="current-vector-owner-staging/v1", qualified=False,
                       head=stage.head, required=required, hydratedSelectorInstalled=False)
        if required:
            receipt.update(payloadIndex=retained(eroot, "owner-staging/payload-index.json", raw),
                hydratedSelector=retained(eroot, "owner-staging/hydrated-selector.json", hydrated),
                initialStates=retained(eroot, "owner-staging/initial-states.json", encoded(stage.states)),
                native=stage.native, installedPayloadFiles=len(stage.rows))
            restore_stub(stage)
        stage.check()
        receipt.update(status="RESTORED_COMMITTED_SELECTOR_CLEAN_NOT_QUALIFIED" if required else "UNSTAGED_LOCAL_CLEAN_NOT_QUALIFIED",
                       stub=dict(path=payload.SIDECAR, bytes=80, sha256=payload.EMPTY_SIDECAR_SHA256, mode="100644"))
        stage.receipt = retained(eroot, "owner-staging/receipt.json", encoded(receipt))
        eroot.check(); eroot.close(); eroot = None
        require(time.monotonic() < deadline, "staging prepare 120-second deadline")
        return stage
    except BaseException:
        stage.close()
        raise
    finally:
        if eroot is not None:
            eroot.close()
