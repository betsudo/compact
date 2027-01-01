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
"""Distinct, signed Linux x86 CI audience for one runtime120 readable16 case.

This entry does not reinterpret or relax the Darwin one-use SDK and proof GOs.
A Root signature authorizes fixed Code, workflow, source, case and job roles.
The actor binds the actual GitHub run, compiler recipe and one child with an
exclusive claim and a private pipe token. Its receipt is not proof admission;
the corresponding original checker and independent post-run audit still decide
that result. No signing key is present in CI.
"""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import select
import shutil
import signal
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
CODE = 'tools/compact-rust-backend/pr841_runtime120_ci_entry.py'
WORKFLOW = '.github/workflows/build-compiler.yml'
KEYRING = '.github/keys/ledger9-vector-source-signing.gpg'
SIGNER = 'F8851C118C66BF98DB9B1B5DB75A9FB8C6327844'
POLICIES = {
    'sdk': '.github/pr841-runtime120-ci/sdk-policy.json',
    'proof': '.github/pr841-runtime120-ci/proof-policy.json',
}
SCHEMAS = {
    'sdk': 'compact-pr841-runtime120-readable16-linux-sdk-policy/v1',
    'proof': 'compact-pr841-runtime120-readable16-linux-proof-policy/v1',
}
GRANTS = {
    'sdk': 'ONE_PR841_NATIVE_LINUX_X64_READABLE16_SDK_CASE',
    'proof': 'ONE_PR841_NATIVE_LINUX_X64_READABLE16_PROOF_CASE',
}
JOBS = {'sdk': 'generated-api', 'proof': 'build'}
LOCATORS = ('RUNTIME120_CI_POLICY', 'RUNTIME120_CI_SESSION',
            'RUNTIME120_CI_CLAIM', 'RUNTIME120_CI_CAP_FD')
SOURCE69 = '8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c'
RUNTIME_INPUTS = '0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0'
GOLDENS = '1be6d0e850910a9e03e31f6de881c3e0273ca8fe7c551a4a05768717c9078d98'
MIN_FREE_BYTES = 30 * 1024**3
MAX_SECONDS = 10800
MATERIAL = (
    'Cargo.lock', 'flake.nix', 'flake.lock', 'runtime/package.json',
    'runtime/package-lock.json', 'runtime-rs/compatibility.json',
    'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/manifest.json',
    'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/actor-manifest.json',
    'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json',
    'tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json.asc',
)
EXCLUDED = ('PUBLIC_ENTRYPOINT', 'TWO_CONTRACT_FINALIZATION',
            'NATIVE_LINUX_INTEGRATION', 'WHOLE_PR841_AGGREGATE')

# The seven SDK and seven proof invocations retain their original case split.
# Code chooses every script and profile; a subject cannot introduce a script.
SDK = {
    'constant-vector-projection': ('check_constant_vector_projection_runtime120.py', 'runtime120-readable16-v1', None),
    'constant-valued-vector-indices': ('check_constant_vector_projection_runtime120.py', 'runtime120-readable16-v1',
                                       'examples/rust_backend/constant_valued_vector_indices.compact'),
    'map-size-expression': ('check_map_size_expression_runtime120.py', 'runtime120-readable16-v1', None),
    'direct-fold': ('check_direct_fold_runtime120.py', 'runtime120-readable16-v1', None),
    'field-return-wrappers': ('check_field_return_wrappers_runtime120.py', 'runtime120-readable16-v1', None),
    'tuple-return-wrappers': ('check_tuple_return_wrappers_runtime120.py', 'runtime120-readable16-v1', None),
    'unit-mutation-initializers': ('check_unit_mutation_initializers_runtime120.py', 'runtime120-readable16-v1', None),
}
PROOF = {
    'literal-vector-projection': ('check_constant_vector_projection_proof_runtime120.py',
                                  'runtime120-readable16-literal-vector-proof-v1', None),
    'constant-valued-vector-indices': ('check_constant_valued_vector_indices_proof_runtime120.py',
                                       'runtime120-readable16-valued-vector-proof-v1', 'constant-valued-indices'),
    'map-size-expression': ('check_map_size_expression_proof_runtime120.py', 'runtime120-readable16-proof-v1', None),
    'direct-fold': ('check_direct_fold_proof_runtime120.py', 'runtime120-readable16-direct-fold-proof-v1', None),
    'field-return-wrappers': ('check_field_return_wrappers_proof_runtime120.py',
                              'runtime120-readable16-field-proof-v1', None),
    'tuple-return-wrappers': ('check_tuple_return_wrappers_proof_runtime120.py',
                              'runtime120-readable16-tuple-proof-v1', None),
    'unit-mutation-initializers': ('check_unit_mutation_initializers_proof_runtime120.py',
                                   'runtime120-readable16-unit-proof-v1', None),
}
CASES = {'sdk': SDK, 'proof': PROOF}


def case_seconds(kind, case):
    need(kind in CASES and case in CASES[kind], 'one finite CI case required')
    return (5400 if kind == 'proof' and case == 'field-return-wrappers'
            else 10800 if kind == 'proof' and case in (
                'direct-fold', 'tuple-return-wrappers', 'unit-mutation-initializers')
            else 3600)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def decode(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate PR841 CI JSON field')
            result[key] = value
        return result
    return json.loads(body, object_pairs_hook=unique)


def canonical(body):
    return (json.dumps(body, sort_keys=True, separators=(',', ':')) + '\n').encode()


def git(*args):
    return subprocess.check_output(['/usr/bin/git', '-C', str(ROOT), *args],
                                   timeout=60)


def source_state(*, clean=True):
    if clean:
        need(not git('status', '--porcelain', '--untracked-files=normal'),
             'clean exact CI Source required')
    head = git('rev-parse', 'HEAD').decode().strip()
    tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
    need(re.fullmatch('[0-9a-f]{40}', head) and re.fullmatch('[0-9a-f]{40}', tree),
         'exact Git Source identity required')
    return head, tree


def pin(path, *, limit=4 * 1024**2):
    """Bind an ordinary physical tracked file to the selected Git HEAD."""
    need(type(path) is str and path and not path.startswith('/')
         and all(part not in ('', '.', '..') for part in path.split('/')),
         'bounded repository path required')
    selected = ROOT / path
    info = selected.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
         and stat.S_IMODE(info.st_mode) in (0o644, 0o444, 0o755, 0o555)
         and 0 < info.st_size <= limit and selected.resolve(strict=True) == selected,
         'ordinary single-link CI Source role required: ' + path)
    body = selected.read_bytes()
    after = selected.lstat()
    state = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                       s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(state(info) == state(after) and len(body) == info.st_size,
         'CI Source role changed during read: ' + path)
    head, _ = source_state(clean=False)
    tree_mode = (b'100755' if stat.S_IMODE(info.st_mode) in (0o755, 0o555)
                 else b'100644')
    need(git('show', head + ':' + path) == body
         and git('ls-tree', head, '--', path).startswith(tree_mode + b' blob '),
         'physical and committed CI Source role differs: ' + path)
    return {'path': path, 'bytes': len(body), 'sha256': sha(body)}


def external(path, *, limit=8 * 1024**2):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not path.is_relative_to(ROOT),
         'ordinary outside-checkout CI evidence required')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
         and info.st_nlink == 1 and not info.st_mode & 0o022
         and 0 < info.st_size <= limit,
         'owned bounded CI evidence required')
    body = path.read_bytes()
    after = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_uid, s.st_mode, s.st_nlink,
                       s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(info) == stamp(after) and len(body) == info.st_size,
         'CI evidence changed during read')
    return body, {'path': str(path), 'bytes': len(body), 'sha256': sha(body)}


def code_roster():
    names = [os.fsdecode(name) for name in git('ls-files', '-z', '--',
             'tools/compact-rust-backend').split(b'\0') if name]
    selected = sorted(name for name in names if name.endswith('.py'))
    need(CODE in selected and len(selected) >= 500,
         'complete retained Python CI Source roster required')
    return {name: pin(name) for name in selected}


def proposal(kind):
    """Construct a reviewable unsigned subject from committed bytes only."""
    need(kind in CASES, 'one CI policy kind required')
    source_state()
    cases = {name: {'script': 'tools/compact-rust-backend/' + spec[0],
                    'profile': spec[1], 'extra': spec[2],
                    'maxSeconds': case_seconds(kind, name)}
             for name, spec in CASES[kind].items()}
    return {'schema': SCHEMAS[kind], 'grant': GRANTS[kind],
            'repository': 'betsudo/compact', 'platform': 'Linux/x86_64',
            'job': JOBS[kind], 'events': ['pull_request', 'schedule', 'workflow_dispatch'],
            'workflow': pin(WORKFLOW), 'entry': pin(CODE),
            'code': code_roster(), 'material': {name: pin(name) for name in MATERIAL},
            'keyring': pin(KEYRING), 'cases': cases,
            'source69SHA256': SOURCE69,
            'runtimeInputAggregateSHA256': RUNTIME_INPUTS,
            'goldenAggregateSHA256': GOLDENS,
            'rustToolchain': '1.99.0',
            'targetMode': 'shared-sequential-rebuildable-cache',
            'minimumFreeBytes': MIN_FREE_BYTES, 'maxSeconds': MAX_SECONDS,
            'notQualifiedFor': list(EXCLUDED)}


def signed_policy(kind):
    """Authenticate one separately signed, committed, exact Code/audience subject."""
    need(kind in CASES, 'one CI policy kind required')
    path = POLICIES[kind]
    subject_pin, signature_pin = pin(path, limit=1024**2), pin(path + '.asc')
    need(pin(KEYRING) == proposal(kind)['keyring'], 'pinned CI public keyring differs')
    gpgv = Path('/usr/bin/gpgv')
    info = gpgv.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == 0
         and not info.st_mode & 0o022,
         'root-owned fixed GPGV required for CI policy verification')
    result = subprocess.run([str(gpgv), '--status-fd', '1',
                             '--keyring', str(ROOT / KEYRING),
                             str(ROOT / (path + '.asc')), str(ROOT / path)],
                            capture_output=True, timeout=30, check=False,
                            env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
    need(result.returncode == 0
         and re.search(rb'\[GNUPG:\] VALIDSIG ' + SIGNER.encode() + rb' ',
                       result.stdout),
         'distinct F885 Root CI policy signature required')
    body = (ROOT / path).read_bytes()
    subject = decode(body)
    need(body == canonical(subject) and subject == proposal(kind),
         'signed finite CI policy differs from committed code-owned proposal')
    return subject, subject_pin, signature_pin


def ci_locators_present(environment=None):
    env = os.environ if environment is None else environment
    return any(name in env for name in LOCATORS)


def _event(path):
    raw, _ = external(path, limit=1024**2)
    return decode(raw)


def commit_parents(head, tree):
    """Read the commit object's parents, including in a depth-one checkout."""
    raw = git('cat-file', '-p', head)
    header, separator, _ = raw.partition(b'\n\n')
    lines = header.splitlines()
    need(separator and lines and lines[0] == b'tree ' + tree.encode(),
         'actual commit object/tree required')
    parents = []
    for line in lines[1:]:
        if line.startswith(b'parent'):
            match = re.fullmatch(rb'parent ([0-9a-f]{40})', line)
            need(match is not None, 'canonical commit parent required')
            parents.append(match.group(1).decode())
    need(len(parents) == len(set(parents)), 'distinct commit parents required')
    return parents


def context(kind, environment=None):
    """Bind the real native runner, PR merge topology and signed workflow."""
    need(kind in CASES, 'one CI context kind required')
    env = os.environ if environment is None else environment
    need(sys.platform == 'linux' and platform.machine() == 'x86_64'
         and os.geteuid() != 0 and env.get('RUNNER_OS') == 'Linux'
         and env.get('RUNNER_ARCH') == 'X64',
         'non-root native Linux x86 runner required')
    need(env.get('GITHUB_ACTIONS') == 'true'
         and env.get('GITHUB_REPOSITORY') == 'betsudo/compact'
         and env.get('GITHUB_JOB') == JOBS[kind]
         and env.get('GITHUB_EVENT_NAME') in ('pull_request', 'schedule', 'workflow_dispatch')
         and env.get('GITHUB_WORKFLOW_REF')
             == 'betsudo/compact/' + WORKFLOW + '@' + env.get('GITHUB_REF', ''),
         'signed PR841 runtime120 CI workflow audience required')
    for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'):
        need(re.fullmatch('[1-9][0-9]*', env.get(key, '')),
             'positive CI run identity required')
    head, tree = source_state()
    need(env.get('GITHUB_SHA') == head,
         'execution checkout differs from actual GitHub event SHA')
    parents = commit_parents(head, tree)
    event_name = env['GITHUB_EVENT_NAME']
    if event_name == 'pull_request':
        event = _event(env.get('GITHUB_EVENT_PATH', ''))
        pr = event.get('pull_request') if type(event) is dict else None
        need(type(pr) is dict and type(pr.get('head')) is dict
             and type(pr.get('base')) is dict,
             'actual PR event head/base required')
        pr_head, pr_base = pr['head'].get('sha'), pr['base'].get('sha')
        need(all(type(value) is str and re.fullmatch('[0-9a-f]{40}', value)
                 for value in (pr_head, pr_base))
             and parents == [pr_base, pr_head] and head != pr_head,
             'actual PR merge checkout must have exact base/head parents')
    else:
        pr_head = pr_base = None
    return {'schema': 'compact-pr841-runtime120-ci-context/v1',
            'kind': kind, 'job': JOBS[kind], 'repository': 'betsudo/compact',
            'sourceHead': head, 'sourceTree': tree,
            'eventName': event_name, 'eventSHA': head,
            'prHeadSHA': pr_head, 'prBaseSHA': pr_base,
            'runId': env['GITHUB_RUN_ID'], 'runAttempt': env['GITHUB_RUN_ATTEMPT']}


def source_scope(policy, *, head):
    """Recheck the signed readable16 source, original goldens and all Code."""
    need(type(policy) is dict and policy.get('code') == code_roster()
         and policy.get('material') == {name: pin(name) for name in MATERIAL}
         and policy.get('workflow') == pin(WORKFLOW),
         'signed CI Code, workflow or material changed')
    sys.path.insert(0, str(ROOT / 'tools/compact-rust-backend'))
    try:
        import current_extended_sources_runtime120 as readable
        observed = readable.inspect_unarmed()
    finally:
        sys.path.remove(str(ROOT / 'tools/compact-rust-backend'))
    need(observed['status'] == 'UNARMED_SOURCE_INPUTS_ONLY'
         and observed['sourceCommit'] == head
         and observed['runtimeInputPaths'] == 838
         and observed['runtimeInputAggregateSHA256'] == RUNTIME_INPUTS
         and observed['originalGoldens'] == 108
         and observed['readableOwners'] == 16
         and observed['compilerSources'] == 69
         and observed['runtimeSources'] == 120
         and observed['sdkExecuted'] is False
         and observed['proofExecuted'] is False,
         'exact signed runtime120 readable16 source and golden roster required')
    return observed


def recipe_identity(path, compiler, head, tree):
    """Check the exact-head existing-compiler recipe supplied by the job."""
    raw, receipt_pin = external(path, limit=1024**2)
    value = decode(raw)
    compiler = Path(compiler).resolve(strict=True)
    need(compiler.name == 'compactc' and os.access(compiler, os.X_OK),
         'actual existing compiler executable required')
    scheme = (compiler.parent / 'compactc-scheme').resolve(strict=True)
    need(scheme.parent == compiler.parent and os.access(scheme, os.X_OK),
         'same-package Scheme compiler required')
    need(type(value) is dict
         and value.get('format') == 'compact-original-existing-compiler-recipe/v1'
         and value.get('status') == 'passed'
         and value.get('head') == head and value.get('tree') == tree
         and value.get('compactc') == {'path': str(compiler), 'sha256': sha(compiler.read_bytes())}
         and value.get('compactc-scheme') == {'path': str(scheme), 'sha256': sha(scheme.read_bytes())}
         and value.get('store') == str(compiler.parent.parent),
         'same-source existing compiler recipe differs')
    selected = ('flake.nix', 'flake.lock', 'Cargo.lock',
                'tools/compact-rust-backend/Cargo.lock',
                'compiler/compiler-version.ss',
                'tools/compact-rust-backend/record_compiler_recipe.py')
    need(all(value.get('inputs_before_use', {}).get(str(ROOT / name))
             == pin(name)['sha256'] for name in selected),
         'existing compiler recipe source inputs differ')
    return {'receipt': receipt_pin, 'binary': {'path': str(compiler),
            'sha256': value['compactc']['sha256']},
            'scheme': {'path': str(scheme),
            'sha256': value['compactc-scheme']['sha256']}}


def runtime_identity(runtime):
    """Bind the TypeScript runtime to this source head's Nix recipe."""
    runtime = Path(runtime).resolve(strict=True)
    sys.path.insert(0, str(ROOT / 'tools/compact-rust-backend'))
    try:
        import check_upstream_ledger9_vector_casts as provenance
        identity = provenance.runtime_identity(runtime)
        nix = Path(shutil.which('nix') or '')
        need(nix.is_absolute(), 'Nix tool required for runtime recipe')
        recipe = provenance.runtime_recipe_identity(runtime, nix)
    finally:
        sys.path.remove(str(ROOT / 'tools/compact-rust-backend'))
    source_package = decode((ROOT / 'runtime/package.json').read_bytes())
    runtime_package = decode((runtime / 'package.json').read_bytes())
    need(all(source_package.get(key) == runtime_package.get(key)
             for key in ('name', 'version', 'dependencies')),
         'TypeScript runtime package differs from exact source')
    return {'identity': identity, 'recipe': recipe}


def executable(path, label):
    path = Path(path).resolve(strict=True)
    info = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(info.st_mode)
         and not info.st_mode & 0o022 and os.access(path, os.X_OK),
         'ordinary non-writable ' + label + ' executable required')
    return {'path': str(path), 'bytes': info.st_size,
            'sha256': sha(path.read_bytes())}


def toolchain_identity():
    """Pin the exact physical executables resolved by child checker commands."""
    tools = {}
    environment = {key: value for key, value in os.environ.items()
                   if key not in ('NODE_OPTIONS', 'LD_LIBRARY_PATH')}
    environment['RUSTUP_TOOLCHAIN'] = '1.99.0'
    for name in ('cargo', 'rustc', 'node', 'sha256sum', 'nix'):
        selected = shutil.which(name)
        need(selected is not None and Path(selected).is_absolute(),
             'required physical CI tool missing: ' + name)
        row = {'command': selected, 'binary': executable(selected, name)}
        if name in ('cargo', 'rustc', 'node'):
            completed = subprocess.run([selected, '--version'],
                                       capture_output=True, text=True,
                                       timeout=30, check=False,
                                       env=environment)
            version = completed.stdout.strip()
            need(completed.returncode == 0 and '\n' not in version
                 and ((name in ('cargo', 'rustc')
                       and version.startswith(name + ' 1.99.0 '))
                      or (name == 'node' and version == 'v25.6.1')),
                 'Rust 1.99 or pinned Nix Node 25.6.1 CI toolchain required: ' + name)
            row['version'] = version
        tools[name] = row
    return tools


def _destination(path, label, *, allow_directory=False):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=False) == path
         and not path.is_relative_to(ROOT) and path.parent.is_dir(),
         'absolute outside-checkout ' + label + ' required')
    parent = path.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.getuid()
         and not parent.st_mode & 0o022,
         'owned non-writable ' + label + ' parent required')
    if allow_directory and path.exists():
        current = path.lstat()
        need(stat.S_ISDIR(current.st_mode) and current.st_uid == os.getuid()
             and not current.st_mode & 0o022 and not path.is_symlink(),
             'ordinary owned shared Cargo target required')
    else:
        need(not path.exists() and not path.is_symlink(),
             'new ' + label + ' required')
    return path


def _new_file(path, body):
    path = _destination(path, 'CI claim or receipt')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    return {'path': str(path), 'bytes': len(body), 'sha256': sha(body)}


def checker_argv(kind, case, compiler, output, target, runtime=None, zkir=None):
    need(kind in CASES and case in CASES[kind],
         'one code-owned runtime120 CI checker case required')
    script, profile, extra = CASES[kind][case]
    command = [str(ROOT / 'tools/compact-rust-backend' / script),
               '--compiler', str(compiler), '--output', str(output),
               '--readable-sdk', '--readable-sdk-profile', profile]
    if kind == 'sdk':
        need(runtime is not None and zkir is None,
             'SDK TypeScript runtime required and proof tool forbidden')
        command.extend(['--report', str(output.with_name(output.name + '.json')),
                        '--ts-runtime', str(runtime)])
        if extra is not None:
            command.extend(['--source', extra])
    else:
        need(zkir is not None, 'proof ZKIR executable required')
        command.extend(['--zkir', str(zkir), '--target-dir', str(target)])
        if extra is not None:
            command.append('--' + extra)
    return command


def _mixed_grants(env):
    need(all(env.get(name) for name in LOCATORS)
         and {name for name in env if name.startswith('RUNTIME120_')}
             == set(LOCATORS)
         and not any(name.startswith('COMPACT_VECTOR_QUALIFICATION_')
                     or name.startswith('COMPACT_RUNTIME120_READABLE_')
                     for name in env),
         'exclusive PR841 CI child capability required')


def _session_material(session, policy, ctx):
    need(type(session) is dict and set(session) == {
        'schema', 'kind', 'case', 'context', 'policy', 'checkerArgv',
        'compiler', 'runtime', 'zkir', 'python', 'toolchain',
        'output', 'report', 'target',
        'parentPid', 'nonce', 'tokenSHA256', 'startedAt', 'maxSeconds'},
        'complete finite CI child session required')
    kind, case = session['kind'], session['case']
    need(kind in CASES and case in CASES[kind]
         and session['schema'] == 'compact-pr841-runtime120-ci-child-session/v1'
         and session['context'] == ctx
         and session['policy'] == policy
         and type(session['parentPid']) is int
         and type(session['nonce']) is str
         and re.fullmatch('[0-9a-f]{32}', session['nonce'])
         and type(session['tokenSHA256']) is str
         and re.fullmatch('[0-9a-f]{64}', session['tokenSHA256'])
         and type(session['startedAt']) in (int, float)
         and type(session['maxSeconds']) is int
         and session['maxSeconds'] == case_seconds(kind, case),
         'CI child session scope differs from signed policy')
    output = Path(session['output'])
    report = (output.with_name(output.name + '.json')
              if kind == 'sdk' else None)
    target = Path(session['target'])
    need(output.is_absolute() and not output.is_relative_to(ROOT)
         and target.is_absolute() and not target.is_relative_to(ROOT)
         and (session['report'] == str(report) if report else session['report'] is None),
         'CI checker output, report or target differs')
    need(executable(sys.executable, 'Python') == session['python'],
         'CI child Python interpreter changed')
    need(toolchain_identity() == session['toolchain'],
         'CI child physical Rust, Node, hash or Nix toolchain changed')
    compiler = recipe_identity(session['compiler']['receipt']['path'],
                               session['compiler']['binary']['path'],
                               ctx['sourceHead'], ctx['sourceTree'])
    need(compiler == session['compiler'], 'CI child compiler material changed')
    if kind == 'sdk':
        runtime = runtime_identity(session['runtime']['identity']['path'])
        need(runtime == session['runtime'] and session['zkir'] is None,
             'CI SDK runtime material changed')
    else:
        runtime = None
        need(session['runtime'] is None
             and executable(session['zkir']['path'], 'ZKIR') == session['zkir'],
             'CI proof ZKIR material changed')
    argv = checker_argv(kind, case, compiler['binary']['path'], output, target,
                        runtime['identity']['path'] if runtime else None,
                        session['zkir']['path'] if session['zkir'] else None)
    need(session['checkerArgv'] == argv,
         'CI child checker argv differs from code-owned case')
    return argv


def verify_child(kind: str, case: str | None):
    """Consume one actor-issued token; never accept a local Darwin grant."""
    need(kind in CASES and (case is None if kind == 'sdk'
                            else case in CASES[kind]),
         'explicit CI child kind and proof case required')
    env = os.environ
    _mixed_grants(env)
    need(env['RUNTIME120_CI_POLICY'] == str(ROOT / POLICIES[kind]),
         'code-owned distinct CI policy locator required')
    subject, subject_pin, _ = signed_policy(kind)
    ctx = context(kind)
    source_scope(subject, head=ctx['sourceHead'])
    raw, session_pin = external(env['RUNTIME120_CI_SESSION'])
    session = decode(raw)
    need(session['kind'] == kind
         and (case is None or session['case'] == case)
         and session['policy'] == subject_pin,
         'CI child kind/case/policy differs')
    argv = _session_material(session, subject_pin, ctx)
    need(sys.argv == argv and os.getppid() == session['parentPid']
         and time.time() <= session['startedAt'] + session['maxSeconds']
         and env.get('CARGO_TARGET_DIR') == session['target']
         and env.get('CARGO_INCREMENTAL') == '0'
         and env.get('RUSTUP_TOOLCHAIN') == '1.99.0'
         and env.get('COMPACTC_SCHEME') == session['compiler']['scheme']['path'],
         'claimed CI child process, argv or lifetime differs')
    claim_path = Path(env['RUNTIME120_CI_CLAIM'])
    expected_claim = Path(session['output']).with_name(
        Path(session['output']).name + '.go.claim')
    need(claim_path == expected_claim, 'fixed CI claim path differs')
    claim_raw, claim_pin = external(claim_path, limit=4096)
    claim = decode(claim_raw)
    need(claim == {'schema': 'compact-pr841-runtime120-ci-claim/v1',
                   'sessionSHA256': session_pin['sha256'],
                   'policySHA256': subject_pin['sha256'],
                   'nonce': session['nonce'],
                   'tokenSHA256': session['tokenSHA256'],
                   'parentPid': session['parentPid']},
         'exclusive CI claim differs from actor session')
    fd_text = env['RUNTIME120_CI_CAP_FD']
    need(fd_text.isdecimal() and 2 < int(fd_text) < 1024,
         'inherited CI capability pipe required')
    fd = int(fd_text)
    need(stat.S_ISFIFO(os.fstat(fd).st_mode),
         'inherited CI capability pipe required')
    try:
        token = os.read(fd, 33)
    finally:
        os.close(fd)
        os.environ.pop('RUNTIME120_CI_CAP_FD', None)
    need(len(token) == 32 and sha(token) == session['tokenSHA256'],
         'one CI child token differs from claimed actor')
    _new_file(str(claim_path) + '.child', canonical({
        'claimSHA256': claim_pin['sha256'], 'childPid': os.getpid()}))
    return {'claim': claim_pin, 'case': session['case'],
            'sourceHead': ctx['sourceHead']}


RUNNER_CODE = (
    'import runpy,sys; from pathlib import Path; '
    'script=sys.argv[1]; sys.argv=sys.argv[1:]; '
    'sys.path.insert(0,str(Path(script).parent)); '
    'runpy.run_path(script,run_name="__main__")'
)


def _private_dir(path, label):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=False) == path
         and not path.is_relative_to(ROOT) and path.is_dir(),
         'absolute ordinary outside-checkout ' + label + ' directory required')
    info = path.lstat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
         and stat.S_IMODE(info.st_mode) == 0o700,
         'private owned ' + label + ' directory required')
    return path


def _free_space(path):
    need(shutil.disk_usage(path).free >= MIN_FREE_BYTES,
         '30 GiB free space required before CI runtime120 execution')


def _watchdog(pid, read_fd, deadline, path):
    """A separate supervisor kills the checker on parent death or deadline."""
    wait = max(0, deadline - time.monotonic())
    ready, _, _ = select.select([read_fd], [], [], wait)
    release = os.read(read_fd, 1) if ready else b''
    os.close(read_fd)
    reason = ('PARENT_RELEASE' if release == b'C' else
              'PARENT_EOF' if ready else 'DEADLINE')
    if reason != 'PARENT_RELEASE':
        for action in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(pid, action)
            except ProcessLookupError:
                pass
            if action == signal.SIGTERM:
                time.sleep(1)
    _new_file(path, canonical({'schema': 'compact-pr841-runtime120-ci-watchdog/v1',
                               'reason': reason, 'checkerGroup': pid}))
    return reason


def _open_log(path):
    _destination(path, 'retained checker log')
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                             os.O_NOFOLLOW, 0o600), 'wb')


def _log_pin(path):
    path = Path(path)
    need(path.is_absolute() and not path.is_relative_to(ROOT),
         'retained outside-checkout checker log required')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
         and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600
         and info.st_size <= 64 * 1024**2,
         'ordinary bounded retained checker log required')
    body = path.read_bytes()
    need(len(body) == info.st_size and path.lstat().st_mtime_ns == info.st_mtime_ns,
         'retained checker log changed')
    return {'path': str(path), 'bytes': len(body), 'sha256': sha(body)}


def _audit_child(kind, case, output, report, compiler, ctx, claim_pin, pid):
    child_raw, child_pin = external(str(output) + '.go.claim.child', limit=4096)
    need(decode(child_raw) == {'claimSHA256': claim_pin['sha256'],
                                'childPid': pid},
         'exact one-case CI child claim required')
    need(output.is_dir() and not output.is_symlink(),
         'actual checker output directory required')
    if kind == 'proof':
        raw, result_pin = external(output / 'receipt.json')
        result = decode(raw)
        need(type(result) is dict and result.get('status') == 'passed'
             and type(result.get('commands')) is list and result['commands']
             and ((type(result.get('result_hashes')) is dict and result['result_hashes'])
                  or (type(result.get('proof_result')) is dict
                      and result['proof_result'])),
             'actual one-case proof checker passed receipt required')
        return {'child': child_pin, 'checker': result_pin,
                'status': 'PROOF_CHECKER_PASSED_INDEPENDENT_AUDIT_PENDING'}
    raw, result_pin = external(report)
    result = decode(raw)
    need(type(result) is dict and result.get('status') == 'passed',
         'actual one-case generated Rust and TypeScript checker passed report required')
    # The existing SDK checker result auditor validates per-case routes,
    # refusals, original owners, full premises and tool hashes. Reuse it.
    sys.path.insert(0, str(ROOT / 'tools/compact-rust-backend'))
    try:
        import current_readable_sdk_runtime120_execution_gate as sdk_gate
        bindings = sdk_gate.preflight._binding_paths(case)
        receipt = {'plan': {'output': str(output), 'report': str(report)},
                   'case': case, 'bindings': bindings,
                   'lockfile': {'sha256': pin('Cargo.lock')['sha256']},
                   'compiler': compiler,
                   'source': {'head': ctx['sourceHead']}}
        audited = sdk_gate._checker_result(receipt, claim_pin, pid)
    finally:
        sys.path.remove(str(ROOT / 'tools/compact-rust-backend'))
    return {'child': child_pin, 'checker': result_pin,
            'existingCheckerAudit': audited,
            'status': 'SDK_CHECKER_PASSED_INDEPENDENT_AUDIT_PENDING'}


def run(args):
    """Issue one real-run, one-case capability and retain a bounded receipt."""
    kind, case = args.kind, args.case
    need(kind in CASES and case in CASES[kind],
         'one code-owned CI runtime120 case required')
    need(not ci_locators_present() and not any(
         name.startswith('RUNTIME120_LOCAL_') or
         name.startswith('COMPACT_RUNTIME120_READABLE_') or
         name.startswith('COMPACT_VECTOR_QUALIFICATION_')
         for name in os.environ),
         'actor must start without child or Darwin grant environment')
    subject, policy_pin, signature_pin = signed_policy(kind)
    ctx = context(kind)
    source_scope(subject, head=ctx['sourceHead'])
    output = Path(args.output)
    target = Path(args.target_dir)
    _private_dir(output.parent, 'CI evidence')
    _private_dir(target.parent, 'CI target parent')
    _destination(output, 'checker output')
    for suffix in ('.json', '.go.claim', '.go.claim.child', '.ci.session.json',
                   '.ci.stdout.log', '.ci.stderr.log', '.ci.receipt.json',
                   '.ci.watchdog.json'):
        _destination(str(output) + suffix, 'one-case CI evidence')
    _destination(target, 'shared Cargo target', allow_directory=True)
    _free_space(output.parent)
    compiler = recipe_identity(args.compiler_receipt, args.compiler,
                               ctx['sourceHead'], ctx['sourceTree'])
    runtime = runtime_identity(args.ts_runtime) if kind == 'sdk' else None
    zkir = executable(args.zkir, 'ZKIR') if kind == 'proof' else None
    need((kind == 'sdk' and args.ts_runtime and not args.zkir)
         or (kind == 'proof' and args.zkir and not args.ts_runtime),
         'distinct SDK runtime or proof ZKIR material required')
    python = executable(sys.executable, 'Python')
    toolchain = toolchain_identity()
    report = output.with_name(output.name + '.json') if kind == 'sdk' else None
    argv = checker_argv(kind, case, compiler['binary']['path'], output, target,
                        runtime['identity']['path'] if runtime else None,
                        zkir['path'] if zkir else None)
    lock = target.parent / (target.name + '.pr841.lock')
    lock_fd = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        lock_info = os.fstat(lock_fd)
        need(stat.S_ISREG(lock_info.st_mode) and lock_info.st_uid == os.getuid()
             and stat.S_IMODE(lock_info.st_mode) == 0o600,
             'owned sequential target lock required')
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        target.mkdir(mode=0o700, exist_ok=True)
        _private_dir(target, 'shared Cargo target')
        _free_space(target)
        token = secrets.token_bytes(32)
        session = {
            'schema': 'compact-pr841-runtime120-ci-child-session/v1',
            'kind': kind, 'case': case, 'context': ctx, 'policy': policy_pin,
            'checkerArgv': argv, 'compiler': compiler, 'runtime': runtime,
            'zkir': zkir, 'python': python, 'toolchain': toolchain,
            'output': str(output),
            'report': str(report) if report else None, 'target': str(target),
            'parentPid': os.getpid(), 'nonce': secrets.token_hex(16),
            'tokenSHA256': sha(token), 'startedAt': time.time(),
            'maxSeconds': case_seconds(kind, case),
        }
        session_pin = _new_file(str(output) + '.ci.session.json', canonical(session))
        claim = {'schema': 'compact-pr841-runtime120-ci-claim/v1',
                 'sessionSHA256': session_pin['sha256'],
                 'policySHA256': policy_pin['sha256'],
                 'nonce': session['nonce'],
                 'tokenSHA256': session['tokenSHA256'],
                 'parentPid': os.getpid()}
        claim_pin = _new_file(str(output) + '.go.claim', canonical(claim))
        read_fd, write_fd = os.pipe()
        parent_read, parent_write = os.pipe()
        child_env = {key: value for key, value in os.environ.items()
                     if not key.startswith('RUNTIME120_')
                     and not key.startswith('COMPACT_RUNTIME120_READABLE_')
                     and key not in ('PYTHONPATH', 'NODE_OPTIONS', 'NODE_PATH',
                                     'LD_LIBRARY_PATH')}
        child_env.update({'RUNTIME120_CI_POLICY': str(ROOT / POLICIES[kind]),
                          'RUNTIME120_CI_SESSION': session_pin['path'],
                          'RUNTIME120_CI_CLAIM': claim_pin['path'],
                          'RUNTIME120_CI_CAP_FD': str(read_fd),
                          'CARGO_TARGET_DIR': str(target),
                          'CARGO_INCREMENTAL': '0',
                          'RUSTUP_TOOLCHAIN': '1.99.0',
                          'COMPACTC_SCHEME': compiler['scheme']['path'],
                          'PYTHONDONTWRITEBYTECODE': '1'})
        command = [python['path'], '-I', '-S', '-B', '-c', RUNNER_CODE, *argv]
        exit_code = None
        timed_out = False
        checker = None
        watchdog_pid = None
        try:
            with _open_log(str(output) + '.ci.stdout.log') as out, \
                 _open_log(str(output) + '.ci.stderr.log') as err:
                checker = subprocess.Popen(command, cwd=ROOT, env=child_env,
                                           pass_fds=(read_fd,), stdout=out,
                                           stderr=err, start_new_session=True)
                os.close(read_fd)
                read_fd = -1
                watchdog_pid = os.fork()
                if watchdog_pid == 0:
                    try:
                        os.close(parent_write)
                        os.close(write_fd)
                        out.close()
                        err.close()
                        _watchdog(checker.pid, parent_read,
                                  time.monotonic() + session['maxSeconds'],
                                  str(output) + '.ci.watchdog.json')
                    finally:
                        os._exit(0)
                os.close(parent_read)
                parent_read = -1
                os.write(write_fd, token)
                os.close(write_fd)
                write_fd = -1
                try:
                    exit_code = checker.wait(timeout=session['maxSeconds'])
                except subprocess.TimeoutExpired:
                    timed_out = True
                    for action in (signal.SIGTERM, signal.SIGKILL):
                        try:
                            os.killpg(checker.pid, action)
                        except ProcessLookupError:
                            pass
                        if action == signal.SIGTERM:
                            time.sleep(1)
                    exit_code = checker.wait(timeout=10)
        finally:
            for fd in (read_fd, write_fd, parent_read):
                if fd >= 0:
                    os.close(fd)
            if checker is not None and checker.poll() is None:
                try:
                    os.killpg(checker.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            os.write(parent_write, b'C' if checker is not None
                     and exit_code is not None and not timed_out else b'F')
            os.close(parent_write)
            if watchdog_pid:
                os.waitpid(watchdog_pid, 0)
        watchdog_raw, watchdog_pin = external(str(output) + '.ci.watchdog.json',
                                               limit=4096)
        watchdog_reason = decode(watchdog_raw).get('reason')
        outcome = {'schema': 'compact-pr841-runtime120-ci-execution/v1',
                   'kind': kind, 'case': case, 'source': ctx,
                   'policy': policy_pin, 'policySignature': signature_pin,
                   'session': session_pin, 'claim': claim_pin,
                   'watchdog': watchdog_pin, 'childPid': checker.pid,
                   'watchdogReason': watchdog_reason,
                   'exitCode': exit_code, 'timedOut': timed_out,
                   'stdout': _log_pin(str(output) + '.ci.stdout.log'),
                   'stderr': _log_pin(str(output) + '.ci.stderr.log'),
                   'qualified': False}
        try:
            need(watchdog_reason == 'PARENT_RELEASE',
                 'bounded CI watchdog did not release normally')
            need(exit_code == 0 and not timed_out,
                 'actual one-case CI checker failed; retained logs and claim remain')
            audited = _audit_child(kind, case, output, report, compiler, ctx,
                                   claim_pin, checker.pid)
            need(signed_policy(kind)[1] == policy_pin
                 and context(kind) == ctx
                 and source_scope(subject, head=ctx['sourceHead'])
                 and toolchain_identity() == toolchain,
                 'CI Code, audience or source changed after child execution')
            outcome.update(audited)
        except Exception as error:
            outcome['status'] = 'CI_EXECUTION_OR_AUDIT_FAILED_RETAINED'
            outcome['error'] = type(error).__name__ + ': ' + str(error)
            _new_file(str(output) + '.ci.receipt.json', canonical(outcome))
            raise
        _new_file(str(output) + '.ci.receipt.json', canonical(outcome))
        print(json.dumps({'status': outcome['status'],
                          'receipt': str(output) + '.ci.receipt.json'},
                         sort_keys=True))
        return 0
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    proposal_parser = sub.add_parser('propose', help='write an unsigned review subject')
    proposal_parser.add_argument('--kind', choices=tuple(CASES), required=True)
    proposal_parser.add_argument('--output', required=True)
    runner = sub.add_parser('run', help='execute one signed native CI case')
    runner.add_argument('--kind', choices=tuple(CASES), required=True)
    runner.add_argument('--case', required=True)
    runner.add_argument('--compiler', required=True)
    runner.add_argument('--compiler-receipt', required=True)
    runner.add_argument('--output', required=True)
    runner.add_argument('--target-dir', required=True)
    runner.add_argument('--ts-runtime')
    runner.add_argument('--zkir')
    args = parser.parse_args()
    if args.command == 'propose':
        _new_file(args.output, canonical(proposal(args.kind)))
        return 0
    return run(args)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'PR841 runtime120 CI gate refused: {error}', file=sys.stderr)
        raise SystemExit(1)
