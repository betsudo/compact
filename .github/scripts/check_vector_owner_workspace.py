# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0

"""Exercise Cargo1.99 standalone SDK layout, offline; no build or owner run."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import tomllib


def need(value, message):
    if not value:
        raise ValueError(message)


def main():
    started = time.monotonic()
    result = dict(status='FAILED', scope='offline Cargo metadata layout only', commands=[])
    try:
        need(__debug__, 'optimized Python refused')
        cargo = shutil.which('cargo')
        need(cargo is not None, 'Cargo1.99 via rustup is required; no silent skip')
        workspace = tomllib.loads((Path(__file__).resolve().parents[2]/'Cargo.toml').read_text())['workspace']
        excluded = workspace.get('exclude', [])
        need(excluded.count('target/current-vector-qualification') == 1, 'exact qualification subtree exclusion required')
        with tempfile.TemporaryDirectory(prefix='scope76-workspace-layout-') as name:
            base = Path(name).resolve()
            env = dict(os.environ, CARGO_NET_OFFLINE='true', CARGO_HOME=str(base/'cargo-home'))

            def run(label, argv, expected):
                remaining = 60-(time.monotonic()-started)
                need(remaining > 0, '60s metadata qualification deadline exhausted')
                completed = subprocess.run(argv, env=env, capture_output=True, timeout=min(20, remaining))
                result['commands'].append(dict(label=label, argv=list(map(str, argv)), exit=completed.returncode,
                                               stdout=completed.stdout.decode(), stderr=completed.stderr.decode()))
                need(completed.returncode == expected, label+' unexpected Cargo exit')
                if expected:
                    need(b"current package believes it's in a workspace when it's not" in completed.stderr,
                         label+' must refuse specifically for enclosing workspace')
                    return None
                return completed.stdout

            version = run('cargo-version', [cargo, '+1.99.0', '--version'], 0).decode().strip()
            need(version.startswith('cargo 1.99.0 '), 'actual Cargo1.99.0 required')
            repo = base/'repo'
            repo.mkdir()
            outer = repo/'Cargo.toml'
            outer_body = '[workspace]\nresolver="3"\nmembers=["member"]\n'
            outer.write_text(outer_body)
            manifest = b'[package]\nname="same-sdk-name"\nversion="0.1.0"\nedition="2024"\n[lib]\npath="lib.rs"\n'
            outside = base/'outside/strict-sdk-roots/aliases'
            product = repo/'target/current-vector-qualification/invocation/owners/product/strict-sdk-roots/aliases'
            literal = repo/'target/current-vector-qualification/invocation/owners/literal/strict-sdk-roots/aliases'
            nearby = repo/'target/current-vector-qualification-nearby/strict-sdk-roots/aliases'
            member = repo/'member'
            for path in (outside, product, literal, nearby, member):
                path.mkdir(parents=True)
                (path/'Cargo.toml').write_bytes(manifest if path != member else manifest.replace(b'same-sdk-name', b'original-member'))
                (path/'lib.rs').write_text('pub fn layout_probe() {}\n')
            original = {str(path): (path/'Cargo.toml').read_bytes() for path in (outside, product, literal, nearby, member)}

            def metadata(label, path, expected, standalone=True):
                raw = run(label, [cargo, '+1.99.0', 'metadata', '--offline', '--no-deps', '--manifest-path',
                                  str(path/'Cargo.toml'), '--format-version', '1'], expected)
                if raw is not None:
                    data = json.loads(raw)
                    need(data['workspace_root'] == str(path if standalone else repo), label+' workspace root changed')
                    need(len(data['packages']) == len(data['workspace_members']) == 1, label+' independent graph changed')
                    need(data['packages'][0]['manifest_path'] == str(path/'Cargo.toml'), label+' selected another package')

            metadata('outside-standalone', outside, 0)
            metadata('nested-product-unexcluded', product, 101)
            metadata('nested-literal-unexcluded', literal, 101)
            outer.write_text(outer_body+'exclude='+json.dumps(excluded)+'\n')
            metadata('repaired-product-standalone', product, 0)
            metadata('repaired-literal-standalone', literal, 0)
            metadata('nearby-subtree-still-refuses', nearby, 101)
            metadata('original-workspace-member-unchanged', member, 0, standalone=False)
            need(all((Path(path)/'Cargo.toml').read_bytes() == body for path, body in original.items()),
                 'SDK or original member manifest changed')
            result.update(status='PASSED', cargoVersion=version, exclusion=excluded,
                          sdkManifestSHA256=hashlib.sha256(manifest).hexdigest(),
                          duplicateSDKNamesRemainIndependent=True, sdkManifestsUnchanged=True)
        result['temporaryProbeRemoved'] = True
    except BaseException as error:
        result.update(status='FAILED', error=repr(error))
    result['seconds'] = time.monotonic()-started
    text = json.dumps(result, indent=2)
    print(text, flush=True)
    return 0 if result['status'] == 'PASSED' and time.monotonic()-started < 60 else 1


if __name__ == '__main__':
    raise SystemExit(main())
