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
#
# Local current75/modern213 tools only; no project source, compiler or NAR.
# Build with --platform linux/arm64 from an exclusive context containing only
# this Dockerfile and the official checksum-bound component archive below.
# The local runner must select /opt/rustfmt/bin/rustfmt explicitly; this image
# intentionally provides neither rustup nor a Rust compiler/Cargo toolchain.
# Git is host-only. Nix bootstrap and compiler NAR are separate runtime inputs.
FROM --platform=linux/arm64 python:3.13.18-slim-trixie@sha256:23b1477718ab33f0a4ce93553ba085a09ac7ea65171c7f4af028a9aca223ab5d

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/rustfmt/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin"

# Fixed signed Debian snapshots make the dependency selection reproducible.
# Expiry is disabled only for these immutable historical snapshots; APT's
# archive signature and package digest checks remain enabled.
RUN /usr/bin/timeout --signal=TERM --kill-after=5s 300s /bin/sh -eu <<'APT'
rm -f /etc/apt/sources.list /etc/apt/sources.list.d/debian.sources \
 && printf '%s\n' \
    'Types: deb' \
    'URIs: https://snapshot.debian.org/archive/debian/20261212T000000Z/' \
    'Suites: trixie' \
    'Components: main' \
    'Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg' \
    'Check-Valid-Until: no' \
    '' \
    'Types: deb' \
    'URIs: https://snapshot.debian.org/archive/debian-security/20261212T000000Z/' \
    'Suites: trixie-security' \
    'Components: main' \
    'Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg' \
    'Check-Valid-Until: no' \
    > /etc/apt/sources.list.d/current75.sources \
 && apt-get update \
 && printf '%s\n' \
    'bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870  /var/lib/apt/lists/snapshot.debian.org_archive_debian_20261212T000000Z_dists_trixie_InRelease' \
    'a28f3623c5a3e607a8dc92bda28e41a7295fedd8e5063ac487a63ea99eec137d  /var/lib/apt/lists/snapshot.debian.org_archive_debian-security_20261212T000000Z_dists_trixie-security_InRelease' \
    | sha256sum --check --strict \
 && apt-get install -y --no-install-recommends xz-utils ca-certificates libgcc-s1 zlib1g \
 && mkdir -p /opt/current75-tools \
 && dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > /opt/current75-tools/dpkg-packages.tsv \
 && rm -rf /var/lib/apt/lists/*
APT

# Official Rust 1.99 release component, not a full rustup toolchain.
# https://static.rust-lang.org/dist/2026-10-01/rustfmt-1.99.0-aarch64-unknown-linux-gnu.tar.xz
COPY rustfmt-1.99.0-aarch64-unknown-linux-gnu.tar.xz /tmp/rustfmt-component.tar.xz
RUN python3 - <<'PY'
if not __debug__:
    raise RuntimeError('Assertions must remain enabled for archive validation')
import hashlib
from pathlib import Path, PurePosixPath
import shutil
import tarfile

archive = Path('/tmp/rustfmt-component.tar.xz')
assert archive.stat().st_size == 2285720
assert hashlib.sha256(archive.read_bytes()).hexdigest() == '4b9162fef99fd5246d2f83a2430c144e9bb9095aac6d1de0aaebde45ec01e09a'
root = 'rustfmt-1.99.0-aarch64-unknown-linux-gnu'
destination = Path('/opt/rustfmt-dist')
destination.mkdir()
with tarfile.open(archive, 'r:xz') as tar:
    members = tar.getmembers()
    names = set()
    total = 0
    assert 0 < len(members) <= 256
    for member in members:
        path = PurePosixPath(member.name)
        assert not path.is_absolute() and '..' not in path.parts
        assert path.parts[0] == root and member.name not in names
        assert member.isdir() or member.isfile()
        assert not member.mode & 0o7000
        names.add(member.name)
        total += member.size
    assert total <= 32 * 1024**2
    tar.extractall(destination, filter='data')
binary = destination / root / 'rustfmt-preview/bin/rustfmt'
assert binary.is_file() and not binary.is_symlink() and binary.stat().st_nlink == 1
shutil.move(destination / root / 'rustfmt-preview', '/opt/rustfmt')
assert Path('/opt/rustfmt/bin/rustfmt').resolve(strict=True) == Path('/opt/rustfmt/bin/rustfmt')
archive.unlink()
PY

# The formatter component links rustc_driver and LLVM from the same official
# Rust1.99 release. Mount the archive as input so its69MB compressed body is
# not retained as an image layer. Install only2 runtime libraries and their
# original license/provenance metadata, never rustc/Cargo or another toolchain.
RUN --mount=type=bind,source=rustc-1.99.0-aarch64-unknown-linux-gnu.tar.xz,target=/tmp/rustc-component.tar.xz,ro python3 - <<'LIBS'
if not __debug__:
    raise RuntimeError('Assertions must remain enabled for library validation')
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

archive = Path('/tmp/rustc-component.tar.xz')
assert archive.stat().st_size == 69067192
h = hashlib.sha256()
with archive.open('rb') as stream:
    while chunk := stream.read(1024 * 1024):
        h.update(chunk)
assert h.hexdigest() == '89c0f1a3a44df63c95e5d5f2ba093d0a12c5f5f57f8635f8a7a0ce50cf86600e'
expected = {'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/lib/libLLVM.so.23.1-rust-1.99.0-stable': {'bytes': 164458744, 'sha256': '44da9d9dea46341a8d216d0065b64765e02ca2dbe9259d594faa633f2491b70e', 'destination': 'lib/libLLVM.so.23.1-rust-1.99.0-stable'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/lib/librustc_driver-6b25b7eea82459b8.so': {'bytes': 104238880, 'sha256': 'b1ffcd5f65823627e9f506b5b975ab243d0170984e968b47fb1d58aa961054be', 'destination': 'lib/librustc_driver-6b25b7eea82459b8.so'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/LICENSE-APACHE': {'bytes': 9723, 'sha256': '62c7a1e35f56406896d7aa7ca52d0cc0d272ac022b5d2796e7d6905db8a3636a', 'destination': 'licenses/rustc-component/LICENSE-APACHE'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/COPYRIGHT': {'bytes': 1571, 'sha256': '172020dbfd5b53a226dfde77616190a48dcff519b0bc0e6deb91a8450782c4af', 'destination': 'licenses/rustc-component/COPYRIGHT'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/LICENSE-MIT': {'bytes': 1068, 'sha256': 'b71bd43a069ca0641a9ecfe585ca7b3c53b5cc1608f8b68321168698e28b5ea1', 'destination': 'licenses/rustc-component/LICENSE-MIT'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/git-commit-hash': {'bytes': 40, 'sha256': 'b3b0b363f55d5de9e262946a19b6b4d2613a3c42a75e134baf0ef2b8e54177d6', 'destination': 'licenses/rustc-component/git-commit-hash'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/COPYRIGHT.html': {'bytes': 14423589, 'sha256': 'd518ae2d76bc7a1f0cbf0069b8deafb56efc39c2614cab74a859ef0b467f8373', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/COPYRIGHT.html'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/COPYRIGHT-library.html': {'bytes': 1499465, 'sha256': '5647be074c8edf7339fd863055923a8fc80bc5610a8d4661ec3b767b9d392c27', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/COPYRIGHT-library.html'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/version': {'bytes': 29, 'sha256': '96471452a1e17483e96beb8eab962ae7eb062a768d0ff63877b25a9384089f52', 'destination': 'licenses/rustc-component/version'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/git-commit-info': {'bytes': 62, 'sha256': '429104bd0a12c3a9b3acda5206e664b6659716ca3913daa321bb99083634edba', 'destination': 'licenses/rustc-component/git-commit-info'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/Apache-2.0.txt': {'bytes': 10280, 'sha256': '074e6e32c86a4c0ef8b3ed25b721ca23aca83df277cd88106ef7177c354615ff', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/Apache-2.0.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/Unicode-3.0.txt': {'bytes': 1995, 'sha256': 'f5062c9a188d81dfe66b56db4182dcf9e4b17c0d9b0d311a8e20b3a1b075c443', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/Unicode-3.0.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/CC-BY-SA-4.0.txt': {'bytes': 20137, 'sha256': '23ee78c8bae49cf08ea2f0c84945c66b987ebe4520881fb51b3dad4fb43d07c2', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/CC-BY-SA-4.0.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/OFL-1.1.txt': {'bytes': 4016, 'sha256': '8eea8287e5876b539670cadb82e99f9a7afddec6f6730811be1daf25d2e9bcfd', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/OFL-1.1.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/GCC-exception-3.1.txt': {'bytes': 3320, 'sha256': 'a3966c9410ef94a1efbfa9ec04e9c1994026a70623fbf0885ce36737bfba3b54', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/GCC-exception-3.1.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/NCSA.txt': {'bytes': 1676, 'sha256': '39cb0234065c92b9e6cee3830cbb52b1aa289aa8fe9ba2e66730fec5cf05c630', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/NCSA.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/ISC.txt': {'bytes': 730, 'sha256': '0ff61769b238634e042ab759dddfd104a8e69d091e3600ae3410e401a6164381', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/ISC.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/MIT.txt': {'bytes': 1078, 'sha256': 'b85dcd3e453d05982552c52b5fc9e0bdd6d23c6f8e844b984a88af32570b0cc0', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/MIT.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/BSD-2-Clause.txt': {'bytes': 1267, 'sha256': 'f32fb3b417a194167cfad068223fc975ba96c5960513a10f66a3c28720aec1df', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/BSD-2-Clause.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/LLVM-exception.txt': {'bytes': 919, 'sha256': 'e34c58338bd89d43e709e226610d8f32b3e3c47f4ad9a99a8dc1d4ac7842488e', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/LLVM-exception.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/GPL-3.0-or-later.txt': {'bytes': 34795, 'sha256': '05315fce6c35f79b8a35454828995fa26336f235895ac64557abc028f4ffcea2', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/GPL-3.0-or-later.txt'}, 'rustc-1.99.0-aarch64-unknown-linux-gnu/rustc/share/doc/rust/licenses/GPL-2.0-only.txt': {'bytes': 17642, 'sha256': '54b212ba1f97f6948fa5486239ab505dd820b02e50cbfd296b4062c8609a70af', 'destination': 'licenses/rustc-component/rustc/share/doc/rust/licenses/GPL-2.0-only.txt'}}
root = Path('/opt/rustfmt')
assert root.resolve(strict=True) == root
copied = []
with tarfile.open(archive, 'r:xz') as tar:
    members = tar.getmembers()
    names = set()
    total = 0
    assert len(members) == 69
    for member in members:
        path = PurePosixPath(member.name)
        assert not path.is_absolute() and '..' not in path.parts
        assert path.parts[0] == 'rustc-1.99.0-aarch64-unknown-linux-gnu'
        assert member.name not in names and (member.isdir() or member.isfile())
        assert not member.mode & 0o7000
        names.add(member.name)
        total += member.size
    assert total == 315737804 and total <= 320 * 1024**2
    assert set(expected) <= names
    for member in members:
        if member.name not in expected:
            continue
        row = expected[member.name]
        assert member.isfile() and member.mode == 0o644 and member.size == row['bytes']
        destination = root / row['destination']
        destination.parent.mkdir(parents=True, exist_ok=True)
        assert destination.parent.resolve(strict=True) == destination.parent
        assert not destination.exists() and not destination.is_symlink()
        h = hashlib.sha256()
        count = 0
        with tar.extractfile(member) as source, destination.open('xb') as output:
            while chunk := source.read(1024 * 1024):
                count += len(chunk)
                assert count <= row['bytes']
                h.update(chunk)
                output.write(chunk)
        assert count == row['bytes'] and h.hexdigest() == row['sha256']
        destination.chmod(0o644)
        assert destination.stat().st_nlink == 1 and destination.resolve(strict=True) == destination
        copied.append(dict(source=member.name, path=str(destination), bytes=count, sha256=h.hexdigest()))
assert len(copied) == 22
Path('/opt/current75-tools/rustfmt-runtime-libraries.json').write_text(json.dumps(copied, indent=2) + '\n')
LIBS

# Actual future build must resolve all dynamic dependencies and run the tool.
# A successful layer is tools readiness only, never compiler/SDK qualification.
RUN unset LD_LIBRARY_PATH; ldd /opt/rustfmt/bin/rustfmt > /opt/current75-tools/rustfmt-ldd.txt \
 && ! grep -F 'not found' /opt/current75-tools/rustfmt-ldd.txt \
 && ldd /opt/rustfmt/lib/librustc_driver-6b25b7eea82459b8.so > /opt/current75-tools/driver-ldd.txt \
 && ! grep -F 'not found' /opt/current75-tools/driver-ldd.txt \
 && ldd /opt/rustfmt/lib/libLLVM.so.23.1-rust-1.99.0-stable > /opt/current75-tools/llvm-ldd.txt \
 && ! grep -F 'not found' /opt/current75-tools/llvm-ldd.txt \
 && test "$(rustfmt --version)" = 'rustfmt 1.10.0-stable (b940084d7e 2026-09-28)' \
 && python3 -c 'import json, lzma, tarfile, tomllib, zipfile, zlib; import sys; assert sys.version_info[:3] == (3, 13, 18)' \
 && xz --version \
 && sha256sum /opt/rustfmt/bin/rustfmt > /opt/current75-tools/rustfmt.sha256 \
 && rustfmt --version > /opt/current75-tools/rustfmt-version.txt \
 && python3 --version > /opt/current75-tools/python-version.txt

LABEL org.compact.local.scope="Tools readiness only; local ARM64 observer of separate x86 compiler material; no native qualification"
CMD ["python3"]
