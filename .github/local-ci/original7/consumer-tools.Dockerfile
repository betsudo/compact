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

# Reusable local Original7 Cargo consumer tools; no project or compiler build.
ARG RUST_BASE=docker.io/library/rust@sha256:bd61df3270f144e8b72b5e6108cd3dcd8ff3e97ffa9bc05d27061e8e82f57728
FROM ${RUST_BASE}
LABEL org.compact.profile="original7-rust199-v1"
LABEL org.compact.purpose="local-original7-offline-consumer-tools"
RUN timeout --signal=TERM --kill-after=5s 300s sh -ec 'apt-get update; apt-get install -y --no-install-recommends python3 xz-utils; dpkg-query -W python3 xz-utils gcc libc6-dev; rm -rf /var/lib/apt/lists/*'
RUN python3 -c 'import inspect,tarfile,tomllib,lzma,zipfile,sys; assert sys.version_info >= (3,13); assert "filter" in inspect.signature(tarfile.TarFile.extractall).parameters' \
 && rustc --version | grep -E '^rustc 1\.99\.0 ' \
 && cargo --version | grep -E '^cargo 1\.99\.0 ' \
 && python3 --version && cc --version && rustup show active-toolchain

# Fixed consumer job passes the authenticated official AMD64 digest; no mutable tag.
RUN timeout --signal=TERM --kill-after=5s 300s rustup component add rustfmt --toolchain 1.99.0 \
 && rustfmt --version | grep -Fx 'rustfmt 1.10.0-stable (b940084d7e 2026-09-28)'
