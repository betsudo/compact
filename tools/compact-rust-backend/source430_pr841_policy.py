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

"""Unarmed Source430 successor source and audience checks for PR841.

This module does not authenticate a new Root delegation, hydrate fixtures, or
issue Source430. A future signed policy and native x86 entry must pin this code
and the final workflow bytes before any such operation can be enabled.
"""

import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PROFILE = 'pr841-runtime120-v1'
SUBJECT_SCHEMA = 'root-delegated-pr841-runtime120-source430-hydration-policy/v1'
REPORT_SCHEMA = 'compact-pr841-runtime120-source430-unarmed-policy-inputs/v1'
WORKFLOW = '.github/workflows/build-compiler.yml'
JOB = 'fixture-freshness'
EVENTS = ['pull_request', 'schedule', 'workflow_dispatch']
REPOSITORY = 'betsudo/compact'
SOURCE69 = '8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c'
HISTORICAL_ORACLE_SOURCE69 = '430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8'
FUTURE_SUBJECT = '.github/pr841-source430-fixture/delegation.json'
FUTURE_SIGNATURE = FUTURE_SUBJECT + '.asc'
FUTURE_ROLES = '.github/pr841-source430-fixture/expected-roles.json'
PREDECESSOR = {
    '.github/pr831-cohort-fixture/delegation.json': (37108, 'bab5c0e3dfd72648749b611143ab34f362fde3c6943470358723d43f0b96324c'),
    '.github/pr831-cohort-fixture/delegation.json.asc': (870, '08c6594b67b8a92df0abee6f5caa21d3a18f3158756acaaf6de0720cd398c77a'),
    '.github/pr831-cohort-fixture/expected-roles.json': (8746, 'e51a1eb9e2dd2e317597ae7ffd6d5792f25136095819813d1b4400791686ab6b'),
    '.github/scripts/source430_native_entry.py': (15432, 'b0aa598cb43e85c486498c524a273489613e61bdb9d3605af96e4fabf04c90cc'),
    '.github/scripts/authorize_source430_inputs.py': (25767, '054cf14896cc04ab58fd084fece725c84bb10f1a5504b6e71bc9a097ea686f0e'),
    'tools/compact-rust-backend/source430_hydration.py': (48704, '819444746116c3a82ee0d5ceb8906bed0eac1e3074bc1b6e94fad3a9daa372d4'),
}
LEGACY_WORKFLOW = (196370, '6bcd433f2359bd339fbfd0758dfcf4ae6b8e722edddf3a52fa09e4d788ddf44d')
CURRENT_SOURCE = {
    'tools/compact-rust-backend/current_readable_raw_runtime_successor.py': (7419, '64889ea348cea9de26ff3e405b7439b90e2081b04806d2ad29db492b185b0670'),
    'tools/compact-rust-backend/tests/current-readable-raw-v3/source-candidate.json': (24440, 'dd037e6a878bed0d539217fcc44bb3d3ecbb63dfb348658a80d40f559e9f66d6'),
}


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def identity(root):
    root = Path(root).absolute()
    need(root.resolve(strict=True) == root and root.is_dir(), 'ordinary checkout root required')
    need(not git(root, 'status', '--porcelain', '--untracked-files=normal'), 'clean checkout required')
    head = git(root, 'rev-parse', 'HEAD').decode().strip()
    tree = git(root, 'rev-parse', 'HEAD^{tree}').decode().strip()
    need(re.fullmatch('[0-9a-f]{40}', head) and re.fullmatch('[0-9a-f]{40}', tree),
         'exact Git head and tree required')
    return root, head, tree


def committed(root, head, name):
    path = root / name
    need(path.is_file() and path.resolve(strict=True) == path, 'ordinary Source file required: ' + name)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and stat.S_IMODE(before.st_mode) == 0o644
         and before.st_nlink == 1 and before.st_size <= 4 * 1024**2,
         'bounded single-link Source file required: ' + name)
    body = path.read_bytes()
    after = path.lstat()
    need((before.st_dev, before.st_ino, before.st_mode, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_dev, after.st_ino, after.st_mode, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         'Source file changed during read: ' + name)
    need(git(root, 'show', head + ':' + name) == body, 'physical and committed Source differ: ' + name)
    row = git(root, 'ls-tree', head, '--', name)
    need(row.startswith(b'100644 blob ') and row.rstrip().endswith(b'\t' + name.encode()),
         'ordinary committed mode required: ' + name)
    return body, {'path': name, 'bytes': len(body), 'sha256': sha(body), 'mode': '100644'}


def legacy_workflow(workflow_pin):
    """The old profile must refuse every changed workflow body."""
    need((workflow_pin['bytes'], workflow_pin['sha256']) == LEGACY_WORKFLOW,
         'sealed PR831 workflow pin refuses new head')


def successor_workflow(workflow_pin):
    need(workflow_pin['path'] == WORKFLOW and workflow_pin['mode'] == '100644'
         and re.fullmatch('[0-9a-f]{64}', workflow_pin['sha256'])
         and (workflow_pin['bytes'], workflow_pin['sha256']) != LEGACY_WORKFLOW,
         'versioned successor requires a changed committed workflow')


def audience(env, workflow_pin, head):
    """Check the proposed finite GitHub audience; this grants no authority."""
    successor_workflow(workflow_pin)
    need(env.get('GITHUB_ACTIONS') == 'true'
         and env.get('GITHUB_REPOSITORY') == REPOSITORY
         and env.get('GITHUB_JOB') == JOB
         and env.get('GITHUB_EVENT_NAME') in EVENTS
         and env.get('GITHUB_SHA') == head
         and env.get('GITHUB_WORKFLOW_REF') == REPOSITORY + '/' + WORKFLOW + '@' + env.get('GITHUB_REF', ''),
         'pr841 Source430 workflow audience differs')


def inspect(root=ROOT, *, successor=False, env=None):
    root, head, tree = identity(root)
    pins, bodies = {}, {}
    for name, expected in PREDECESSOR.items():
        body, pin = committed(root, head, name)
        need((pin['bytes'], pin['sha256']) == expected, 'sealed PR831 byte differs: ' + name)
        pins[name], bodies[name] = pin, body
    subject = json.loads(bodies['.github/pr831-cohort-fixture/delegation.json'])
    need(subject['bootstrap']['sha256'] == pins['.github/scripts/source430_native_entry.py']['sha256']
         and subject['caller']['sha256'] == pins['.github/scripts/authorize_source430_inputs.py']['sha256']
         and subject['code']['tools/compact-rust-backend/source430_hydration.py']['sha256']
         == pins['tools/compact-rust-backend/source430_hydration.py']['sha256']
         and subject['inputs']['expectedRoles']['sha256']
         == pins['.github/pr831-cohort-fixture/expected-roles.json']['sha256'],
         'sealed PR831 signed Code/role references differ')
    _, workflow = committed(root, head, WORKFLOW)
    signed_workflow = {'path': WORKFLOW, 'job': JOB,
                       'bytes': LEGACY_WORKFLOW[0], 'sha256': LEGACY_WORKFLOW[1]}
    need(subject['workflow'] == signed_workflow,
         'sealed PR831 signed workflow reference differs')
    if successor:
        successor_workflow(workflow)
        need(root == ROOT, 'successor inspector must execute from its own checkout')
        for name, expected in CURRENT_SOURCE.items():
            _, pin = committed(root, head, name)
            need((pin['bytes'], pin['sha256']) == expected,
                 'current runtime120 source verifier differs: ' + name)
            pins[name] = pin
        directory = str(root / 'tools/compact-rust-backend')
        sys.path.insert(0, directory)
        try:
            import current_readable_raw_runtime_successor as runtime
            need(Path(runtime.__file__).resolve(strict=True) == root / next(iter(CURRENT_SOURCE)),
                 'current runtime120 verifier module origin differs')
            source = runtime.validate(runtime.load_candidate())
        finally:
            sys.path.remove(directory)
        need(source['sourceCommit'] == head and source['compilerSource69'] == SOURCE69
             and (source['runtimeSourceCount'], source['contextSourceCount']) == (120, 189)
             and source['qualified'] is False and source['rawOutputsReused'] is False,
             'complete current unarmed 69+120 source view required')
        if env is not None:
            audience(env, workflow, head)
    else:
        legacy_workflow(workflow)
    need(identity(root)[1:] == (head, tree), 'source changed during inspection')
    return {'schema': REPORT_SCHEMA, 'profile': PROFILE, 'status':
            'UNARMED_SUCCESSOR_SOURCE_ONLY' if successor else 'SEALED_PR831_SOURCE_CONTROL',
            'head': head, 'tree': tree, 'predecessor': pins, 'workflow': workflow,
            'futureSubject': FUTURE_SUBJECT, 'futureSignature': FUTURE_SIGNATURE,
            'futureRoles': FUTURE_ROLES, 'futureSubjectSchema': SUBJECT_SCHEMA,
            'compilerSource69SHA256': SOURCE69, 'historicalOracleSource69SHA256': HISTORICAL_ORACLE_SOURCE69,
            'runtimeSources': 120, 'qualified': False, 'source430Issued': False,
            'nativeLinuxQualified': False, 'proofExecuted': False,
            'cryptographicVerificationPerformed': False}
