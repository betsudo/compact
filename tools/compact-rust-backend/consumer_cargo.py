#!/usr/bin/env python3

# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# 	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Render the pinned Cargo patch table at an isolated consumer root."""

from pathlib import Path
import hashlib
import json
import re
import stat
import subprocess
import tomllib


def with_pinned_patches(manifest: str, workspace: Path) -> str:
    # Cargo applies patches only from the root manifest, not from dependencies.
    source = (workspace / "Cargo.toml").read_text()
    patches = re.search(r"(?ms)^\[patch\.crates-io\]\n.*?(?=^\[|\Z)", source)
    if patches is None:
        raise ValueError("workspace manifest is missing the pinned Ledger source patches")
    if re.search(r"(?m)^\[patch(?:\.|\])", manifest):
        raise ValueError("consumer manifest already has Cargo patches")
    return manifest.rstrip() + "\n\n" + patches.group().rstrip() + "\n"


def _generated_snapshot(root: Path) -> dict:
    """Guard the complete generated namespace without writing into the crate."""
    result = {}
    for path in (root, *sorted(root.rglob("*"))):
        value = path.lstat()
        if not (stat.S_ISDIR(value.st_mode) or stat.S_ISREG(value.st_mode)):
            raise ValueError("generated crate contains an alias or special file")
        stamp = (value.st_dev, value.st_ino, value.st_uid, value.st_gid,
                 value.st_mode, value.st_nlink, value.st_size,
                 value.st_mtime_ns, value.st_ctime_ns)
        content = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        result[path.relative_to(root).as_posix()] = (stamp, content)
    return result


def _external_lock(lock: dict) -> dict:
    result = {}
    for package in lock["package"]:
        if package.get("source"):
            key = package["name"], package["version"], package["source"]
            if key in result:
                raise ValueError("duplicate external lock identity")
            result[key] = package.get("checksum")
    return result


def check_generated_crate(generated: Path, consumer: Path, *, workspace: Path,
                          run, capture=subprocess.run) -> None:
    """Check one immutable generated library with the root's pinned resolution.

    Offline metadata may reconcile only new local package rows. Every external
    package identity/checksum must remain in the exact root lock; the final
    check is locked and offline. No generated manifest or asset is rewritten.
    """
    generated = generated.resolve(strict=True)
    workspace = workspace.resolve(strict=True)
    if consumer.exists() or consumer.is_symlink():
        raise ValueError("isolated consumer must be fresh")
    consumer = consumer.resolve()
    if consumer.is_relative_to(generated):
        raise ValueError("isolated consumer must be fresh and outside generated output")
    if consumer.is_relative_to(workspace):
        raise ValueError("isolated consumer must be outside source workspace")
    initial = _generated_snapshot(generated)
    contract = generated / "contract"
    package = tomllib.loads((contract / "Cargo.toml").read_text())["package"]["name"]
    root_lock = (workspace / "Cargo.lock").read_bytes()
    root_manifest = (workspace / "Cargo.toml").read_bytes()
    locked = _external_lock(tomllib.loads(root_lock.decode()))
    manifest_text = with_pinned_patches(
        '[workspace]\n[package]\nname="compact-intent-check"\nversion="0.1.0"\n'
        'edition="2024"\n[dependencies]\ncontract_under_test={package='
        + json.dumps(package) + ',path=' + json.dumps(str(contract)) + '}\n', workspace)
    consumer.mkdir()
    (consumer / "src").mkdir()
    (consumer / "src/lib.rs").write_text("")
    manifest = consumer / "Cargo.toml"
    manifest.write_text(manifest_text)
    lock = consumer / "Cargo.lock"
    lock.write_bytes(root_lock)

    def unchanged():
        if (_generated_snapshot(generated) != initial
                or (workspace / "Cargo.lock").read_bytes() != root_lock
                or (workspace / "Cargo.toml").read_bytes() != root_manifest
                or manifest.read_text() != manifest_text
                or (consumer / "src/lib.rs").read_bytes() != b""):
            raise ValueError("generated assets or pinned consumer inputs changed")

    try:
        unchanged()
        resolved = capture(["cargo", "+1.99.0", "metadata", "--offline",
                            "--manifest-path", str(manifest), "--format-version", "1"],
                           cwd=consumer, capture_output=True, text=True, check=True)
        metadata = json.loads(resolved.stdout)
        unchanged()
        actual_lock = lock.read_bytes()
        external = _external_lock(tomllib.loads(actual_lock.decode()))
        if any(key not in locked or checksum != locked[key]
               for key, checksum in external.items()):
            raise ValueError("external lock identity/checksum differs from root lock")
        local = set()
        for dependency in metadata["packages"]:
            key = dependency["name"], dependency["version"], dependency.get("source")
            if key[2] is None:
                path = Path(dependency["manifest_path"]).resolve(strict=True)
                if path != manifest and not path.is_relative_to(contract):
                    raise ValueError("unexpected local consumer dependency")
                local.add(path)
            elif key not in locked or key not in external:
                raise ValueError("resolved external identity differs from root lock")
        if metadata["workspace_root"] != str(consumer) or not {manifest, contract / "Cargo.toml"} <= local:
            raise ValueError("isolated/generated package ownership differs")
        run("cargo", "+1.99.0", "check", "--locked", "--offline",
            "--manifest-path", str(manifest), cwd=consumer)
        if lock.read_bytes() != actual_lock:
            raise ValueError("locked consumer check changed its resolution")
    finally:
        unchanged()
