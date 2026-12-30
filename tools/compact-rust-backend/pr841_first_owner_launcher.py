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

"""Retained first PR841 component-product owner and protocol child entry.

The workflow or the selected parent supplies a retained, SHA-pinned ``-c``
bootstrap. This file does not select RAW proof inputs: the distinct signed
selection must pass inside each process before original owner code executes.
"""

import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys


ROOT = Path(__file__).absolute().parents[2]
MANIFEST = "tools/compact-rust-backend/tests/current-readable-raw-proof-runtime120/code-closure.pr841.tsv"
DOMAIN = "tools/compact-rust-backend/pr841_owner_import_domain.py"
SELF = "tools/compact-rust-backend/pr841_first_owner_launcher.py"
OWNER = "tools/compact-rust-backend/check_vector_component_products_proof.py"
CHILD = "tools/compact-rust-backend/check_vector_component_products.py"
PYTHON = "/usr/bin/python3.14"
PYTHON_SHA256 = "be9a2a5eada8c89c1c399fdfb8397179e877c20d8db0739c802f726d4d0e69fd"
ROUTE = "COMPACT_PR841_FIRST_OWNER_ROUTE"
MANIFEST_DIGEST = "COMPACT_PR841_FIRST_OWNER_MANIFEST_SHA256"
OWNER_OUTPUT = "COMPACT_PR841_FIRST_OWNER_OUTPUT"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def identity(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def directory_identity(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode)


class RetainedRole:
    """Open a regular Code/manifest role without following any path component."""

    def __init__(self, path, *, size=None, digest=None, mode=0o644, limit=4 * 1024**2):
        path = str(path)
        require(path.startswith("/") and path == os.path.normpath(path),
                "canonical absolute retained role required")
        parts = path.split("/")[1:]
        require(parts and all(part not in ("", ".", "..") for part in parts),
                "canonical retained path components required")
        self.directories = []
        self.fd = None
        try:
            parent = None
            for name in ["/", *parts[:-1]]:
                fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                             **({} if parent is None else {"dir_fd": parent}))
                self.directories.append((parent, name, fd, directory_identity(os.fstat(fd))))
                parent = fd
            self.leaf = parts[-1]
            self.fd = os.open(self.leaf, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
            before = os.fstat(self.fd)
            self.before = identity(before)
            require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                    and before.st_nlink == 1 and stat.S_IMODE(before.st_mode) == mode
                    and 0 < before.st_size <= limit and (size is None or before.st_size == size),
                    "ordinary bounded retained role required")
            data = bytearray()
            while len(data) <= limit:
                part = os.read(self.fd, min(65536, limit + 1 - len(data)))
                if not part:
                    break
                data.extend(part)
            self.body = bytes(data)
            require(len(self.body) == before.st_size
                    and (digest is None or sha(self.body) == digest),
                    "exact retained role bytes required")
            self.check()
        except BaseException:
            self.close()
            raise

    def check(self):
        require(self.fd is not None and self.directories, "closed retained role")
        for parent, name, fd, original in self.directories:
            named = os.stat(name, follow_symlinks=False,
                            **({} if parent is None else {"dir_fd": parent}))
            require(stat.S_ISDIR(named.st_mode)
                    and directory_identity(named) == directory_identity(os.fstat(fd)) == original,
                    "retained role ancestor rebound")
        named = os.stat(self.leaf, dir_fd=self.directories[-1][2], follow_symlinks=False)
        require(identity(named) == identity(os.fstat(self.fd)) == self.before,
                "retained role leaf rebound")

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        for _, _, fd, _ in reversed(self.directories):
            os.close(fd)
        self.directories = []


def python_domain():
    flags = sys.flags
    require(not os.environ.get("LD_LIBRARY_PATH"),
            "unset dynamic library override at root Python exec required")
    require(sys.platform == "linux" and os.uname().machine == "x86_64"
            and os.getuid() != 0 and sys.executable == PYTHON
            and flags.isolated == flags.no_site == flags.ignore_environment == 1
            and flags.no_user_site == 1 and flags.safe_path and flags.dont_write_bytecode
            and flags.optimize == 0, "pinned non-root Linux/x86 isolated Python required")
    require(sha(Path(PYTHON).read_bytes()) == PYTHON_SHA256,
            "root Python binary SHA256 differs")
    for path in (PYTHON, *sys.path):
        require(path.startswith("/") and path == os.path.normpath(path),
                "absolute isolated platform path required")
        current = "/"
        for part in path.split("/")[1:]:
            current = os.path.join(current, part)
            if not os.path.lexists(current):
                require(current == path and path.endswith(".zip"),
                        "only absent terminal stdlib ZIP is allowed")
                break
            info = os.lstat(current)
            require(info.st_uid == 0 and not info.st_mode & 0o022
                    and not stat.S_ISLNK(info.st_mode),
                    "root-owned non-job-writable Python platform required")


def manifest_rows(body):
    rows = {}
    lines = body.decode("ascii").splitlines()
    require(lines and len(lines) <= 128, "finite Code manifest required")
    for line in lines:
        parts = line.split("\t")
        require(len(parts) == 4, "exact Code manifest TSV row required")
        mode, size, digest, path = parts
        require(mode in ("0644", "0755") and size.isdigit() and int(size) > 0
                and re.fullmatch("[0-9a-f]{64}", digest) is not None
                and not path.startswith("/") and path == os.path.normpath(path)
                and all(part not in ("", ".", "..") for part in path.split("/"))
                and path not in rows, "canonical distinct Code manifest row required")
        rows[path] = {"path": path, "mode": mode, "bytes": int(size), "sha256": digest}
    require(list(rows) == sorted(rows), "sorted finite Code manifest required")
    return rows


def arguments(action, args):
    if action == "owner":
        names = ("--compiler-receipt", "--ts-runtime", "--zkir", "--output")
        require(len(args) == 11 and args[8:] == ["--current-readable-raw",
                "--current-readable-raw-profile", "pr841-runtime120-v1"],
                "exact first owner flags required")
    elif action == "child":
        names = ("--ts-runtime", "--compiler-receipt", "--output")
        require(len(args) == 6, "exact protocol child flags required")
    else:
        raise ValueError("fixed first owner/child action required")
    for index, name in enumerate(names):
        value = str(args[2 * index + 1])
        require(args[2 * index] == name and value.startswith("/")
                and value == os.path.normpath(value),
                "ordered absolute first owner arguments required")


def canonical_owner_output(path):
    """Match the original owner's requested_output.resolve(strict=False)."""
    return str(Path(path).resolve(strict=False))


def signed_code_rows(selector, rows):
    _, raw, pins = selector._signed_selection()
    require(os.environ.get(selector.MARKER) == selector._epoch(raw)
            and os.environ.get("COMPACT_VECTOR_QUALIFICATION_PROFILE") == selector.PROFILE,
            "exact signed first owner epoch/profile required")
    code = {pin["path"]: pin for pin in pins if pin["path"] in selector.CODE}
    require(set(code) == set(rows) == set(selector.CODE),
            "signed Code closure and physical manifest roster differ")
    for path, row in rows.items():
        pin = code[path]
        require(pin["bytes"] == row["bytes"] and pin["sha256"] == row["sha256"]
                and pin["mode"] == "100" + row["mode"][1:],
                "signed Code role and retained manifest row differ")


def execute_original(domain, manifest, domain_source, path, args):
    """Run retained original bytes and check them even through SystemExit."""
    script = {"__name__": "__main__", "__file__": str(ROOT / path)}
    previous = sys.argv
    sys.argv = [script["__file__"], *args]
    try:
        domain.check()
        exec(compile(domain.held[path].body, script["__file__"], "exec", dont_inherit=True), script)
    finally:
        try:
            domain.check()
            manifest.check()
            domain_source.check()
        finally:
            sys.argv = previous


def main():
    python_domain()
    require(len(sys.argv) >= 4 and re.fullmatch("[0-9a-f]{64}", sys.argv[2]),
            "fixed manifest SHA256 and first action required")
    action, manifest_sha, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    arguments(action, args)
    require(os.environ.get(ROUTE) in (None, "owner") if action == "owner"
            else os.environ.get(ROUTE) == "owner", "first owner route marker required")
    require(os.environ.get(MANIFEST_DIGEST) in (None, manifest_sha),
            "inherited first owner manifest differs")
    self_sha = globals().get("__bootstrap_sha__")
    require(isinstance(self_sha, str) and re.fullmatch("[0-9a-f]{64}", self_sha),
            "retained first owner bootstrap required")
    manifest = RetainedRole(ROOT / MANIFEST, digest=manifest_sha, limit=65536)
    domain_source = None
    domain = None
    try:
        rows = manifest_rows(manifest.body)
        require(SELF in rows and rows[SELF]["sha256"] == self_sha
                and rows[SELF]["bytes"] == globals().get("__bootstrap_size__"),
                "bootstrap launcher and Code manifest differ")
        require(DOMAIN in rows, "retained import-domain role required")
        domain_pin = rows[DOMAIN]
        domain_source = RetainedRole(ROOT / DOMAIN, size=domain_pin["bytes"],
                                     digest=domain_pin["sha256"],
                                     mode=int(domain_pin["mode"], 8))
        module = {"__name__": "pr841_owner_import_domain", "__file__": str(ROOT / DOMAIN)}
        exec(compile(domain_source.body, module["__file__"], "exec", dont_inherit=True), module)
        module_paths = set(module["module_paths"]().values()) | {module["DIRECT"]}
        require(len(module_paths) == 52 and module_paths <= set(rows),
                "complete first owner Python graph required")
        domain = module["OwnerImportDomain"](ROOT, {path: rows[path] for path in module_paths})
        domain.activate()
        selector = importlib.import_module("current_readable_raw_proof_runtime120")
        signed_code_rows(selector, rows)
        os.environ[ROUTE] = "owner"
        os.environ[MANIFEST_DIGEST] = manifest_sha
        if action == "owner":
            os.environ[OWNER_OUTPUT] = canonical_owner_output(args[7])
        path = OWNER if action == "owner" else CHILD
        execute_original(domain, manifest, domain_source, path, args)
    finally:
        if domain is not None:
            domain.close()
        if domain_source is not None:
            domain_source.close()
        manifest.close()


if __name__ == "__main__":
    main()
