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

"""Retained Python Code domain for the first PR841 component-product owner.

This is an import domain, not an entry point or a proof admission. The caller
must authenticate this file, the finite pin table and its Python interpreter
before constructing the domain. The original owner and child stay unchanged.
"""

import hashlib
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import stat
import sys


# Conservative recursive graph of both original Python processes. Keep the
# namespace package children explicit: they are not sibling top-level modules.
SIBLINGS = frozenset("""
check_vector_component_products_proof check_vector_component_products
current_extended_sources current_readable_raw
current_readable_raw_proof_runtime120 did_proof_gate local_parity_gate
resolve_ledger_test_static check_constant_vector_projection
check_stateful_product_vector_widening consumer_cargo current_strict_sources
historical_source_licenses current_readable_raw_runtime_view
current_readable_raw_v3_selector normal_unit_identity
conformance_baseline_archive fixture_inventory guarded_point_zkir
parity_inventory source_consumer_gate check_compactc_target
check_functional_effects current_api_auxiliary_sources
check_functional_source_sdk current_vector_family_sources
current_vector_refusals current_readable_raw_runtime_data
current_readable_raw_runtime_successor specification_conformance
host_placement proof_commands current_vector_qualification
current_emission_derived_gate current_emission_gate
current_emission_history_bridge current_artifact_gate
source430_hydration current_artifact_composite_gate source430_v2_evidence
""".split())
TARGET_CHECKS = frozenset("""
application_checks collection_proofs generated_contract intent_checks
native_pair_checks native_targets proof_artifacts recording_checks
scalar_checks shared_runtime shielded
""".split())
ROOT_PREFIX = "tools/compact-rust-backend/"
DIRECT = ".github/scripts/compiler_closure.py"
DIRECT_NAME = "vector_compiler_closure"


def module_paths():
    """Exact physical Python graph; the package itself has no __init__.py."""
    return {**{name: ROOT_PREFIX + name + ".py" for name in SIBLINGS},
            **{"target_checks." + name: ROOT_PREFIX + "target_checks/" + name + ".py"
               for name in TARGET_CHECKS}}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(value):
    return (value.st_dev, value.st_ino, value.st_uid, value.st_gid,
            value.st_mode, value.st_nlink, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns)


def directory_identity(value):
    return (value.st_dev, value.st_ino, value.st_uid, value.st_gid,
            value.st_mode)


class HeldCode:
    """Retain a no-follow descriptor and every ancestor through execution."""

    def __init__(self, path, pin, uid):
        path = str(path)
        require(path.startswith("/") and path == os.path.normpath(path),
                "absolute canonical Code path required")
        parts = path.split("/")[1:]
        require(parts and all(part not in ("", ".", "..") for part in parts),
                "canonical Code components required")
        self.dirs = []
        self.fd = None
        try:
            parent = None
            for name in ["/", *parts[:-1]]:
                fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                             **({} if parent is None else {"dir_fd": parent}))
                self.dirs.append((parent, name, fd,
                                  directory_identity(os.fstat(fd))))
                parent = fd
            self.fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
            self.path = path
            self.leaf = parts[-1]
            self.state = identity(os.fstat(self.fd))
            require(stat.S_ISREG(self.state[4]) and self.state[2] == uid
                    and self.state[5] == 1 and self.state[6] == pin["bytes"]
                    and stat.S_IMODE(self.state[4]) == int(pin["mode"], 8)
                    and 0 < self.state[6] <= 4 * 1024**2,
                    "ordinary exact-size owned Code role required")
            chunks = []
            remaining = self.state[6]
            while remaining:
                data = os.read(self.fd, min(remaining, 1048576))
                require(data, "short retained Code read")
                chunks.append(data)
                remaining -= len(data)
            self.body = b"".join(chunks)
            require(hashlib.sha256(self.body).hexdigest() == pin["sha256"],
                    "retained Code SHA256 differs")
            self.check()
        except BaseException:
            self.close()
            raise

    def check(self):
        for parent, name, fd, before in self.dirs:
            named = os.stat(name, follow_symlinks=False,
                            **({} if parent is None else {"dir_fd": parent}))
            require(stat.S_ISDIR(named.st_mode)
                    and directory_identity(named)
                    == directory_identity(os.fstat(fd)) == before,
                    "held Code ancestor rebound")
        named = os.stat(self.leaf, dir_fd=self.dirs[-1][2], follow_symlinks=False)
        require(identity(named) == identity(os.fstat(self.fd)) == self.state,
                "held Code leaf rebound")

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        for _, _, fd, _ in reversed(self.dirs):
            os.close(fd)
        self.dirs = []


class OwnerImportDomain:
    """Execute only retained local bodies and admitted isolated stdlib code."""

    def __init__(self, root, pins):
        require(sys.flags.isolated and sys.flags.no_site and sys.flags.safe_path
                and sys.flags.dont_write_bytecode and not sys.flags.optimize,
                "owner requires Python -I -S -B without optimization")
        self.root = Path(root)
        require(self.root.is_absolute(), "absolute checkout root required")
        self.paths = module_paths()
        expected = set(self.paths.values()) | {DIRECT}
        require(type(pins) is dict and set(pins) == expected,
                "complete 51-module and direct-loader pin table required")
        self.held = {}
        self.initial_path = tuple(sys.path)
        self.initial_hooks = tuple(sys.path_hooks)
        self.previous_meta = None
        self.previous_direct = None
        try:
            for path in sorted(expected):
                pin = pins[path]
                require(type(pin) is dict and set(pin) == {"path", "bytes", "sha256", "mode"}
                        and pin["path"] == path and type(pin["bytes"]) is int
                        and type(pin["mode"]) is str and len(pin["mode"]) == 4
                        and all(c in "01234567" for c in pin["mode"])
                        and type(pin["sha256"]) is str and len(pin["sha256"]) == 64,
                        "exact finite Code pin required")
                self.held[path] = HeldCode(self.root / path, pin, os.getuid())
            self.check()
        except BaseException:
            self.close()
            raise

    def standard_origin(self, origin):
        if origin in ("built-in", "frozen"):
            return True
        if not isinstance(origin, str):
            return False
        return any(origin == base or origin.startswith(base.rstrip("/") + "/")
                   for base in self.initial_path if base.startswith("/"))

    def check(self):
        require(tuple(sys.path_hooks) == self.initial_hooks,
                "Python import hooks changed")
        if self.previous_meta is not None:
            require(sys.meta_path == [self]
                    and importlib.util.spec_from_file_location == self.direct_spec,
                    "closed owner import domain removed")
        for value in self.held.values():
            value.check()

    def activate(self):
        require(self.previous_meta is None, "owner domain already active")
        self.check()
        for name, module in tuple(sys.modules.items()):
            if module is None or name == "__main__":
                continue
            spec = getattr(module, "__spec__", None)
            require(spec is not None and self.standard_origin(spec.origin),
                    "unlisted preloaded Python module")
        self.previous_meta = list(sys.meta_path)
        self.previous_direct = importlib.util.spec_from_file_location
        sys.meta_path[:] = [self]
        importlib.util.spec_from_file_location = self.direct_spec
        self.check()

    def find_spec(self, fullname, path=None, target=None):
        self.check()
        if fullname == "target_checks":
            spec = importlib.util.spec_from_loader(fullname, loader=None, is_package=True)
            spec.submodule_search_locations[:] = [str(self.root / ROOT_PREFIX / "target_checks")]
            return spec
        if fullname in self.paths:
            return importlib.util.spec_from_loader(fullname, self,
                origin=str(self.root / self.paths[fullname]),
                is_package=False)
        require(fullname.split(".")[0] in sys.stdlib_module_names,
                "unlisted checkout Python module")
        for finder in (importlib.machinery.BuiltinImporter,
                       importlib.machinery.FrozenImporter):
            spec = finder.find_spec(fullname, path, target)
            if spec is not None:
                return spec
        search = self.initial_path if path is None else tuple(path)
        require(all(self.standard_origin(item) for item in search),
                "mutable Python package search")
        spec = importlib.machinery.PathFinder.find_spec(fullname, search, target)
        if spec is None:
            raise ModuleNotFoundError("isolated standard module unavailable: " + fullname,
                                      name=fullname)
        require(self.standard_origin(spec.origin), "unlisted Python origin")
        return spec

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        name = module.__spec__.name
        if name == DIRECT_NAME:
            self.exec_direct(module)
            return
        require(name in self.paths, "unlisted local Python execution")
        self.check()
        path = self.paths[name]
        module.__file__ = str(self.root / path)
        module.__current75_bootstrap__ = self
        exec(compile(self.held[path].body, module.__file__, "exec", dont_inherit=True),
             module.__dict__)
        self.check()

    def direct_spec(self, name, location, *args, **kwargs):
        """The original validator's named file loader must use retained Code."""
        self.check()
        require(name == DIRECT_NAME and str(location) == str(self.root / DIRECT)
                and not args and not kwargs,
                "unlisted direct Python file loader")
        return importlib.util.spec_from_loader(name, self,
            origin=str(self.root / DIRECT))

    def exec_direct(self, module):
        """Execute the sole direct-loader role from its retained body."""
        self.check()
        require(module.__spec__.name == DIRECT_NAME, "wrong direct-loader role")
        module.__file__ = str(self.root / DIRECT)
        exec(compile(self.held[DIRECT].body, module.__file__, "exec", dont_inherit=True),
             module.__dict__)
        self.check()

    def close(self):
        if self.previous_meta is not None:
            sys.meta_path[:] = self.previous_meta
            importlib.util.spec_from_file_location = self.previous_direct
            self.previous_meta = None
        for value in reversed(tuple(self.held.values())):
            value.close()
        self.held.clear()
