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

"""Retain finite command diagnostics without changing subprocess failure semantics."""
import json
from pathlib import Path
import subprocess
import time


def _bytes(value):
    if value is None:
        return b""
    return value if isinstance(value, bytes) else value.encode("utf-8")


def run_retained(label, command, *, cwd, output, commands, env=None, stdin=None,
                 success=True, timeout=300):
    command = list(map(str, command))
    output = Path(output)
    began = time.monotonic()

    def retain(stdout, stderr, row):
        (output / f"{label}.stdout").write_bytes(_bytes(stdout))
        (output / f"{label}.stderr").write_bytes(_bytes(stderr))
        commands.append(row)

    try:
        process = subprocess.run(command, cwd=cwd, env=env, input=stdin,
                                 capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        row = dict(label=label, command=command, exit_code=None,
                   seconds=time.monotonic() - began, timed_out=True,
                   error_type="subprocess.TimeoutExpired", timeout_seconds=error.timeout)
        retain(error.stdout, error.stderr, row)
        (output / f"{label}.timeout.json").write_text(json.dumps(row, indent=2) + "\n")
        raise
    retain(process.stdout, process.stderr,
           dict(label=label, command=command, exit_code=process.returncode,
                seconds=time.monotonic() - began))
    if success and process.returncode:
        raise RuntimeError(f"{label} failed; retained stdout/stderr in {output}")
    return process
