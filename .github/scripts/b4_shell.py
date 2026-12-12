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
"""Fixed B4 recorded shell material; no consumer flake evaluation or verdict."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile
import compiler_closure as transport

ROOT = transport.ROOT
ROLE = 'compiler-b4-shell'
SCHEMA = 'compact-b4-recorded-shell/v1'
ENV_LIMIT = 8 * 1024**2
NIX_VERSION = 'nix (Nix) 2.34.4'
STORE = transport.NATIVE_STORE
require = transport.require
sha = transport.sha


def load(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, 'duplicate JSON field')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs)


def bounded(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= ENV_LIMIT,
            'invalid or oversized environment data')
    return path.read_bytes()


def command(argv, *, cwd=ROOT, timeout=60, stdout=subprocess.PIPE):
    return subprocess.run(argv, cwd=cwd, check=True, stdout=stdout, timeout=timeout)


def output(argv, **kwargs):
    raw = command(argv, **kwargs).stdout
    require(len(raw) <= ENV_LIMIT, 'command output exceeds bound')
    return raw


def identity(args):
    require(re.fullmatch('[0-9a-f]{40}', args.source_sha), 'invalid issuer SHA')
    require(args.system in ('x86_64-linux', 'aarch64-linux') and sys.platform == 'linux',
            'B4 recorded shell requires Linux of the stated architecture')
    require(args.run_id.isdigit() and args.run_attempt.isdigit(), 'invalid run identity')
    require(transport.text(['git', 'rev-parse', 'HEAD']) == args.source_sha, 'issuer mismatch')
    require(not transport.text(['git', 'status', '--porcelain', '--untracked-files=no']),
            'tracked issuer mutation')
    require(output(['nix', '--version']).decode().strip() == NIX_VERSION, 'Nix 2.34.4 required')
    require(transport.text(['nix', 'eval', '--impure', '--raw', '--expr', 'builtins.currentSystem'])
            == args.system, 'platform mismatch')
    attempt = transport.producer_attempt(args.run_attempt, args.producer_attempt or args.run_attempt)
    return dict(material=ROLE, issuer=dict(source_sha=args.source_sha,
                flake_sha256=sha(ROOT/'flake.nix'), lock_sha256=sha(ROOT/'flake.lock')),
                compiler=transport.legacy_source_identity(), system=args.system,
                run_id=args.run_id, run_attempt=attempt, nix_version=NIX_VERSION)


def selector(system):
    return ('git+' + (ROOT/'.compiler-source-b4').as_uri() + '?rev=' + transport.B4_SHA
            + '&shallow=1#devShells.' + system + '.default')


def artifact_name(args, attempt):
    return f'{ROLE}-{args.run_id}-{attempt}-{args.system}-{args.source_sha}-{transport.B4_SHA}'


def roots(environment):
    found = set()
    def walk(value):
        if isinstance(value, str):
            found.update(STORE.findall(value))
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(environment)
    return found


def recognized_environment(value, *, raw):
    """Fixed B4 subset of Nix2.34.4 BuildEnvironment::fromJSON/toJSON.

    Keep the raw file hash separately. Nix omits unknown variable placeholders
    when serializing; no other raw fields or descriptor shapes are discarded.
    B4 does not use structuredAttrs, so that unsupported top-level shape fails.
    """
    require(isinstance(value, dict) and set(value) == {'variables', 'bashFunctions'}
            and isinstance(value['variables'], dict) and isinstance(value['bashFunctions'], dict),
            'unsupported recorded environment schema')
    require(all(isinstance(name, str) and name and isinstance(body, str)
                for name, body in value['bashFunctions'].items()), 'invalid captured functions')
    variables = {}
    for name, descriptor in value['variables'].items():
        require(isinstance(name, str) and name and isinstance(descriptor, dict),
                'invalid variable descriptor')
        kind = descriptor.get('type')
        if kind == 'unknown':
            require(raw and descriptor == {'type': 'unknown'}, 'unsupported unknown variable descriptor')
            continue
        require(set(descriptor) == {'type', 'value'}, 'variable descriptor fields mismatch')
        item = descriptor['value']
        if kind in ('var', 'exported'):
            require(isinstance(item, str), 'invalid string variable')
        elif kind == 'array':
            require(isinstance(item, list) and all(isinstance(part, str) for part in item),
                    'invalid array variable')
        elif kind == 'associative':
            require(isinstance(item, dict) and all(isinstance(key, str) and isinstance(part, str)
                                                  for key, part in item.items()),
                    'invalid associative variable')
        else:
            require(False, 'unsupported variable type')
        variables[name] = dict(descriptor)
    return dict(variables=variables, bashFunctions=dict(value['bashFunctions']))


def environment(value):
    require(isinstance(value, dict) and set(value) == {'variables', 'bashFunctions'}
            and isinstance(value['variables'], dict) and isinstance(value['bashFunctions'], dict),
            'invalid recorded environment')
    bash = value['variables'].get('BASH')
    require(isinstance(bash, dict) and set(bash) == {'type', 'value'}
            and bash['type'] in ('var', 'exported') and isinstance(bash['value'], str),
            'missing captured Bash')
    path = bash['value']
    match = STORE.match(path)
    require(match and path == match.group() + '/bin/bash', 'Bash must be the captured store executable')
    return path, match.group()


def requisites(paths):
    require(0 < len(paths) <= 10000 and all(STORE.fullmatch(p) for p in paths), 'invalid roots')
    result = sorted(set(transport.text(['nix-store', '--query', '--requisites', *sorted(paths)]).splitlines()))
    require(0 < len(result) <= 10000 and all(STORE.fullmatch(p) for p in result), 'invalid closure')
    return result


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


def validate(value, expected, archive):
    require(isinstance(value, dict) and set(value) == {'schema', 'identity', 'source_shell',
            'recorded', 'bash', 'roots', 'closure', 'archive_sha256'}, 'receipt fields mismatch')
    require(value['schema'] == SCHEMA and value['identity'] == expected, 'handoff identity mismatch')
    source = value['source_shell']
    require(isinstance(source, dict) and set(source) == {'attribute', 'derivation', 'output'}
            and source['attribute'] == 'devShells.' + expected['system'] + '.default', 'source selector mismatch')
    require(STORE.fullmatch(source['derivation']) and source['derivation'].endswith('.drv')
            and STORE.fullmatch(source['output']), 'invalid source shell identity')
    record = value['recorded']
    require(isinstance(record, dict) and set(record) == {'output', 'deriver', 'sha256'}
            and STORE.fullmatch(record['output']) and record['output'].endswith('-env')
            and STORE.fullmatch(record['deriver']) and record['deriver'].endswith('.drv')
            and re.fullmatch('[0-9a-f]{64}', record['sha256']), 'invalid recorded environment identity')
    bash = value['bash']
    require(isinstance(bash, dict) and set(bash) == {'path', 'root', 'sha256'}
            and STORE.fullmatch(bash['root']) and bash['path'] == bash['root'] + '/bin/bash'
            and re.fullmatch('[0-9a-f]{64}', bash['sha256']), 'invalid Bash identity')
    expected_roots = value['roots']
    require(isinstance(expected_roots, list) and expected_roots == sorted(set(expected_roots))
            and record['output'] in expected_roots and bash['root'] in expected_roots
            and all(isinstance(p, str) and STORE.fullmatch(p) for p in expected_roots), 'invalid root roster')
    closure = value['closure']
    require(isinstance(closure, dict) and 0 < len(closure) <= 10000 and set(expected_roots) <= set(closure)
            and all(STORE.fullmatch(p) and transport.canonical_sri(h) for p, h in closure.items()),
            'invalid closure identities')
    require(sha(archive) == value['archive_sha256'], 'archive digest mismatch')


def export(args, expected, directory):
    directory.mkdir(parents=True, exist_ok=False)
    target = selector(args.system)
    # Capture build-time dependencies ONCE in the producer. The old compiler
    # runtime and compiler-shell exports do not promise these dependencies.
    derivation = transport.text(['nix', 'eval', '--no-write-lock-file', '--raw', target+'.drvPath'])
    source_output = transport.text(['nix', 'eval', '--no-write-lock-file', '--raw', target+'.outPath'])
    raw = output(['nix', 'print-dev-env', '--no-write-lock-file', '--profile', str(directory/'profile'),
                  '--json', target], timeout=1800)
    record = (directory/'profile').resolve(strict=True)
    require(STORE.fullmatch(str(record)) and str(record).endswith('-env'), 'unexpected recorded output')
    stored = bounded(record)
    data = load(stored)
    require(recognized_environment(data, raw=True) == recognized_environment(load(raw), raw=False),
            'captured/profile recognized JSON mismatch')
    bash, bash_root = environment(data)
    require(os.access(bash, os.X_OK), 'captured Bash is not executable')
    root_set = roots(data) | {str(record), bash_root}
    paths = requisites(root_set)
    sizes = json.loads(transport.text(['nix', 'path-info', '--json', *paths]))
    require(set(sizes) == set(paths) and sum(sizes[p]['narSize'] for p in paths)
            <= transport.SHELL_TRANSFER_LIMIT, 'B4 shell closure exceeds decimal 10GB bound')
    archive = directory/'closure.nar-export'
    with archive.open('xb') as stream:
        command(['nix-store', '--export', *paths], stdout=stream, timeout=600)
    require(archive.stat().st_size <= transport.SHELL_TRANSFER_LIMIT, 'B4 shell export exceeds bound')
    value = dict(schema=SCHEMA, identity=expected,
            source_shell=dict(attribute='devShells.'+args.system+'.default', derivation=derivation, output=source_output),
            recorded=dict(output=str(record), deriver=transport.text(['nix-store', '--query', '--deriver', str(record)]),
                          sha256=sha(record)),
            bash=dict(path=bash, root=bash_root, sha256=sha(Path(bash))), roots=sorted(root_set),
            closure=transport.info(paths), archive_sha256=sha(archive))
    validate(value, expected, archive)
    require(identity(args) == expected, 'source changed during capture')
    write(directory/'manifest.json', value)
    print(record)


def unpack(args, directory):
    service = transport.service_artifact(args)
    attempt = transport.producer_attempt(args.run_attempt, args.producer_attempt)
    require(str(service['id']) == args.artifact_id and not service['expired']
            and str(service['workflow_run']['id']) == args.run_id
            and service['name'] == artifact_name(args, attempt), 'wrong same-run B4 shell producer')
    require(service.get('digest') == 'sha256:' + sha(args.artifact_zip), 'service digest mismatch')
    with zipfile.ZipFile(args.artifact_zip) as bundle:
        require(sorted(bundle.namelist()) == ['closure.nar-export', 'manifest.json'], 'ZIP roster mismatch')
        require(bundle.getinfo('manifest.json').file_size <= 4*1024**2
                and bundle.getinfo('closure.nar-export').file_size <= transport.SHELL_TRANSFER_LIMIT,
                'artifact exceeds bounds')
        directory.mkdir(parents=True, exist_ok=False)
        for name in ('manifest.json', 'closure.nar-export'):
            with bundle.open(name) as source, (directory/name).open('xb') as target:
                shutil.copyfileobj(source, target)
    return service


def read_record(value):
    record = Path(value['recorded']['output'])
    require(sha(record) == value['recorded']['sha256'], 'recorded environment digest mismatch')
    require(transport.text(['nix-store', '--query', '--deriver', str(record)])
            == value['recorded']['deriver'], 'recorded environment deriver mismatch')
    data = load(bounded(record))
    normalized = recognized_environment(data, raw=True)
    bash, bash_root = environment(data)
    require(value['bash'] == dict(path=bash, root=bash_root, sha256=sha(Path(bash)))
            and os.access(bash, os.X_OK), 'captured Bash mismatch')
    require(sorted(roots(data) | {str(record), bash_root}) == value['roots'], 'recorded root roster mismatch')
    require(requisites(set(value['roots'])) == sorted(value['closure'])
            and transport.info(sorted(value['closure'])) == value['closure'], 'imported closure mismatch')
    # A store -env input uses Nix's recorded-environment branch. In contrast,
    # nix develop --command would separately try nixpkgs#bashInteractive.
    check = output(nix_record(record, json_mode=True))
    require(recognized_environment(load(check), raw=False) == normalized,
            'consumer recognized JSON mismatch')
    return record


def nix_record(record, *, json_mode=False):
    return ['nix', 'print-dev-env', '--offline', '--option', 'substitute', 'false', '--max-jobs', '0',
            *(['--json'] if json_mode else []), str(record)]


def consume(args, expected, directory):
    service = unpack(args, directory)
    value = load(bounded(directory/'manifest.json'))
    validate(value, expected, directory/'closure.nar-export')
    with (directory/'closure.nar-export').open('rb') as stream:
        imported = transport.text_import(stream)
    require(len(imported) == len(set(imported)) and set(imported) == set(value['closure']),
            'NAR import membership mismatch')
    record = read_record(value)
    require(identity(args) == expected, 'source changed during import')
    digest = sha(directory/'manifest.json')
    write(directory/'import.json', dict(service_artifact=service, manifest_sha256=digest,
          identity=expected, recorded=str(record), material_only=True, qualified=False))
    if args.github_env:
        require('\n' not in str(directory), 'unsafe import directory')
        with args.github_env.open('a') as stream:
            stream.write('B4_SHELL_DIRECTORY='+str(directory)+'\nB4_SHELL_MANIFEST_SHA256='+digest+'\n')
    print(record)


def enter(args, expected, directory):
    require(re.fullmatch('[0-9a-f]{64}', args.manifest_sha256 or '')
            and sha(directory/'manifest.json') == args.manifest_sha256, 'authenticated manifest digest required')
    value = load(bounded(directory/'manifest.json'))
    validate(value, expected, directory/'closure.nar-export')
    record = read_record(value)
    require(args.command and args.command[0] == '--' and len(args.command) > 1, 'entry command required')
    require(args.cwd.is_dir() and not args.cwd.is_symlink(), 'ordinary entry directory required')
    rendered = output(nix_record(record), cwd=args.cwd)
    script = directory/('entry-'+args.phase+'.sh')
    with script.open('xb') as stream:
        stream.write(rendered)
    write(directory/('entry-'+args.phase+'.json'), dict(identity=expected,
          manifest_sha256=args.manifest_sha256, rendered_sha256=sha(script), bash=value['bash'],
          cwd=str(args.cwd), command=args.command[1:], material_only=True, qualified=False))
    # print-dev-env shell text includes the hook: source it exactly once.
    # Nix/store and runner administrators remain trusted, as for existing imports.
    command([value['bash']['path'], '--noprofile', '--norc', '-c',
             'source "$1"; status=$?; if [ "$status" -ne 0 ]; then exit "$status"; fi; shift; exec "$@"', 'b4-recorded-shell', str(script), *args.command[1:]],
            cwd=args.cwd, timeout=1800, stdout=None)
    require(identity(args) == expected, 'source changed during entry')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['export', 'import', 'enter'])
    for name in ('source-sha', 'system', 'run-id', 'run-attempt'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--producer-attempt')
    parser.add_argument('--repository')
    parser.add_argument('--artifact-id')
    parser.add_argument('--artifact-zip', type=Path)
    parser.add_argument('--github-env', type=Path)
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--phase', choices=['build', 'selected'])
    parser.add_argument('--cwd', type=Path)
    argv = sys.argv[1:]
    split = argv.index('--') if '--' in argv else len(argv)
    args = parser.parse_args(argv[:split])
    args.command = argv[split:]
    require(not args.command or args.mode == 'enter', 'unexpected command')
    require(args.mode != 'import' or all((args.repository, args.artifact_id, args.artifact_zip,
                                       args.producer_attempt)), 'same-run artifact identity required')
    require(args.mode != 'enter' or all((args.producer_attempt, args.phase, args.cwd)), 'entry identity required')
    expected = identity(args)
    directory = args.directory.absolute()
    require(directory == directory.resolve(), 'ordinary normalized material directory required')
    if args.mode == 'export':
        export(args, expected, directory)
    elif args.mode == 'import':
        consume(args, expected, directory)
    else:
        enter(args, expected, directory)


if __name__ == '__main__':
    main()
