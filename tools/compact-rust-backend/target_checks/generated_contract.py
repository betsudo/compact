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

"""Offline Cargo admission for a freshly generated, isolated Rust contract."""

from collections.abc import Callable
from pathlib import Path
import shutil
import tomllib


def _external_packages(lock: Path) -> dict[tuple[str, str, str], str | None]:
    packages = tomllib.loads(lock.read_text()).get("package", [])
    result = {}
    for package in packages:
        source = package.get("source")
        if source is None:
            continue
        key = (package["name"], package["version"], source)
        if key in result:
            raise ValueError(f"duplicate external package in {lock}: {key}")
        result[key] = package.get("checksum")
    return result


def check_locked_generated_manifest(manifest: Path, *, root: Path,
                                    run: Callable[..., None],
                                    cargo_command: str) -> None:
    """Resolve a generated crate or consumer from the exact root lock."""
    if cargo_command not in ("check", "test"):
        raise ValueError(f"unsupported locked Cargo command: {cargo_command}")
    child_lock = manifest.with_name("Cargo.lock")
    root_lock = root / "Cargo.lock"
    if child_lock.exists() or child_lock.is_symlink():
        raise ValueError(f"generated contract already has a Cargo.lock: {child_lock}")
    root_bytes = root_lock.read_bytes()
    root_external = _external_packages(root_lock)
    shutil.copyfile(root_lock, child_lock)
    run("cargo", "+1.99.0", "metadata", "--offline", "--format-version", "1",
        "--manifest-path", str(manifest))
    child_external = _external_packages(child_lock)
    if any(key not in root_external or root_external[key] != checksum
           for key, checksum in child_external.items()):
        raise ValueError("generated contract resolved an external package outside the exact root lock")
    if root_lock.read_bytes() != root_bytes:
        raise ValueError("root Cargo.lock changed during generated contract resolution")
    resolved_lock = child_lock.read_bytes()
    run("cargo", "+1.99.0", cargo_command, "--locked", "--offline",
        "--manifest-path", str(manifest))
    if child_lock.read_bytes() != resolved_lock or root_lock.read_bytes() != root_bytes:
        raise ValueError("Cargo.lock changed after locked generated contract check")


def check_generated_contract(output: Path, *, root: Path,
                             run: Callable[..., None]) -> None:
    """Compile an isolated generated contract after locked admission."""
    check_locked_generated_manifest(output / "contract/Cargo.toml", root=root,
                                    run=run, cargo_command="check")
