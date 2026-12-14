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

"""Portable input contracts and clean consumer-Git capture; no execution authority."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile
import tomllib


def need(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def relative(value):
    need(type(value) is str and value and '\\' not in value and not value.startswith('/')
         and all(p not in ('', '.', '..') for p in value.split('/')), 'canonical relative path required')
    return value


def ordinary(path):
    path = Path(path).absolute()
    need(path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode),
         'canonical ordinary file required: ' + str(path))
    return path


def ref(path):
    path = ordinary(path)
    return dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path))


def read_ref(pin, base):
    need(type(pin) is dict and set(pin) == {'path', 'bytes', 'sha256'}, 'whole file pin required')
    need(type(pin['path']) is str and type(pin['bytes']) is int and pin['bytes'] >= 0
         and type(pin['sha256']) is str and re.fullmatch('[0-9a-f]{64}', pin['sha256']), 'invalid file pin')
    path = Path(pin['path'])
    if not path.is_absolute():
        relative(pin['path']); path = base/path
    actual = ref(path)
    need((actual['bytes'], actual['sha256']) == (pin['bytes'], pin['sha256']), 'input pin differs: ' + str(path))
    return actual


def json_ref(pin, base):
    need(type(pin) is dict and type(pin.get('bytes')) is int and pin['bytes'] <= 4*1024**2, 'metadata4MiB cap')
    actual = read_ref(pin, base)
    return json.loads(Path(actual['path']).read_bytes()), actual


def profile(path):
    value = json.loads(ordinary(path).read_bytes())
    need(value['schema'] == 'local-original7-cache-profile/v1' and value['mode'] == 'docker', 'unsupported profile')
    return value


def load_manifest(path, expected_sha, config):
    path = ordinary(path)
    need(re.fullmatch('[0-9a-f]{64}', expected_sha or '') and sha(path) == expected_sha, 'independent manifest SHA required')
    need(path.stat().st_size <= 1024**2, 'manifest metadata cap')
    value = json.loads(path.read_bytes()); base = path.parent
    need(type(value) is dict and set(value) == {'schema', 'mode', 'capture', 'formatted', 'tools'}, 'explicit manifest roles required')
    need(value['schema'] == 'local-original7-inputs/v1' and value['mode'] in config['supportedModes'], 'native host X64 is not implemented')
    capture = value['capture']; formatted = value['formatted']; tools = value['tools']
    need(set(capture) == {'data', 'receiptZIP'} and set(formatted) == {'data', 'rust'}
         and set(tools) == {'readiness', 'inventory'}, 'unknown input selection')
    native, native_pin = json_ref(capture['data'], base)
    receipt = read_ref(capture['receiptZIP'], base)
    need(native['schema'] == 'independent-native-current75-artifact-data-review/v1'
         and native['verdict'] == 'ACCEPT_NATIVE_CURRENT75_150_AND_ORIGINAL_MODERN213_DATA_ONLY'
         and native['qualified'] is False and native['source69Issued'] is False
         and native['source69'] == config['source69'], 'actual native capture Data required')
    need(re.fullmatch('[0-9a-f]{40}', native['sourceHead']) and re.fullmatch('[1-9][0-9]*', native['runID'])
         and type(native['runAttempt']) is int and native['runAttempt'] > 0, 'producer context identity required')
    origin = native['artifactCustody']['receiptZIP']
    need((receipt['bytes'], receipt['sha256']) == (origin['bytes'], origin['sha256']), 'capture ZIP is not its audited body')
    data, format_pin = json_ref(formatted['data'], base)
    need(data['schema'] == 'independent-captured-current75-host-docker-format-oracle-data-review/v1'
         and data['verdict'] == 'ACCEPT_LOCAL_CAPTURED_NATIVE_FC8_CURRENT75_FORMAT_ORACLE_HOST_AND_DOCKER_DATA_ONLY'
         and data['qualified'] is False and data['source69Issued'] is False
         and data['source69'] == config['source69'], 'complete formatter Data required')
    for family in ('host', 'docker'):
        execution = data['executions'][family]
        need(execution['wholeRustMatches'] == 75 and execution['wholeCurrentProgramMatches'] == 67
             and execution['completeOrdinals'] == list(range(75)), 'incomplete formatting cohort')
    need(data['dockerClosure']['removed'] is True and data['dockerClosure']['freshExactCIDAbsent'] is True, 'formatter resources still open')
    need(set(formatted['rust']) == {o['key'] for o in config['owners']}, 'exact two formatted inputs required')
    selected = {}; materials = [dict(receipt, containerPath='/input/native-receipt.zip')]
    for owner in config['owners']:
        key = owner['key']; row = data['selectedOriginal7'][key]
        rust = read_ref(formatted['rust'][key], base); expected = row['dockerRust']
        need(row['ordinal'] == owner['ordinal'] and (rust['bytes'], rust['sha256']) == (expected['bytes'], expected['sha256']), 'wrong formatted case')
        ir = row['nativeIR']; need((ir['archive']['bytes'], ir['archive']['sha256']) == (receipt['bytes'], receipt['sha256']), 'IR producer differs')
        need(ir['member'] == 'observations/sdk/fixture-%02d/contract/compact-rust-ir.json' % owner['ordinal'], 'wrong IR role')
        selected[key] = dict(ordinal=owner['ordinal'], dockerRust=rust, nativeIR=dict(ir, archive=receipt))
        materials.append(dict(rust, containerPath='/input/'+key+'.rs'))
    ready, ready_pin = json_ref(tools['readiness'], base); inventory, inventory_pin = json_ref(tools['inventory'], base)
    architecture = validated_tools(ready, config)
    need(value['mode'] == 'docker-'+architecture, 'manifest and tools architecture differ')
    need((inventory_pin['bytes'], inventory_pin['sha256']) == (ready['fullInventory']['bytes'], ready['fullInventory']['sha256']), 'tool inventory differs')
    roles = ready['toolRoles']
    return dict(manifestSHA256=expected_sha, inputManifest=ref(path), captureData=native_pin, formatterData=format_pin,
                toolReadiness=ready_pin, toolInventory=inventory_pin, image=ready['image'], toolRoles=roles,
                toolchainRoot=ready['toolchainRoot'], dockerArchitecture=architecture, mode=value['mode'], selected=selected, materials=materials,
                captureProducer=dict(sourceHead=native['sourceHead'], sourceTree=native['sourceTree'], source69=native['source69'],
                                     runID=native['runID'], runAttempt=native['runAttempt'], scheme=native['actualProducerAndMaterial']['actualNewScheme']))


def git(root, *args):
    result = subprocess.run(['git', '--no-optional-locks', '-C', str(root), *args], capture_output=True, timeout=30)
    need(result.returncode == 0 and len(result.stdout) <= 8*1024**2, 'bounded Git command failed')
    return result.stdout


def validate_consumer(root, config):
    for pin in config['sourcePins']:
        path = root/relative(pin['repositoryPath'])
        need(path.stat().st_size == pin['bytes'] and sha(path) == pin['sha256'], 'original consumer/test/support changed')
    recipe = json.loads((root/'.github/scheme-ci/current.json').read_bytes())
    rows = [dict(path=r['path'], bytes=(root/r['path']).stat().st_size, sha256=sha(root/r['path'])) for r in recipe['source69']]
    need(len(rows) == 69 and digest(json.dumps(sorted(rows,key=lambda r:r['path']),sort_keys=True,separators=(',',':')).encode()) == config['source69'], 'physical compiler Source69 differs')


def snapshot(root, destination, expected_head):
    need(re.fullmatch('[0-9a-f]{40}', expected_head or '') and git(root, 'rev-parse', 'HEAD').decode().strip() == expected_head
         and git(root, 'status', '--porcelain=v1') == b'', 'exact clean consumer Git required')
    tree = git(root, 'rev-parse', 'HEAD^{tree}').decode().strip(); rows = []
    for entry in git(root, 'ls-tree', '-rz', '--full-tree', 'HEAD').split(b'\0'):
        if not entry: continue
        meta, name = entry.split(b'\t'); mode, kind, oid = meta.decode().split(); name = relative(name.decode())
        need(mode in ('100644','100755') and kind == 'blob', 'ordinary tracked source required')
        path = ordinary(root/name); raw = path.read_bytes()
        need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == oid
             and bool(path.stat().st_mode & 0o111) == (mode == '100755'), 'Git/body/mode differs')
        rows.append(dict(path=name, mode=int(mode[-3:],8), bytes=len(raw), sha256=digest(raw)))
    need(len(rows) <= 12000 and sum(r['bytes'] for r in rows) < 256*1024**2, 'finite Source cap')
    destination.mkdir(); archive = destination/'source.tar'
    with archive.open('xb') as stream:
        subprocess.run(['git','-C',str(root),'-c','tar.umask=0022','archive','--format=tar','HEAD'], stdout=stream, stderr=subprocess.PIPE, check=True, timeout=120)
    need(archive.stat().st_size <= 256*1024**2, 'source tar cap')
    pins={r['path']:r for r in rows};seen=set()
    with tarfile.open(archive) as source:
        for entry in source:
            relative(entry.name)
            if entry.isdir(): continue
            need(entry.isfile() and entry.name in pins and entry.name not in seen, 'source tar namespace')
            raw=source.extractfile(entry).read(); pin=pins[entry.name]
            need(entry.mode == pin['mode'] and len(raw) == pin['bytes'] and digest(raw) == pin['sha256'], 'source tar body/mode')
            seen.add(entry.name)
    need(seen == set(pins) and git(root,'rev-parse','HEAD').decode().strip() == expected_head and git(root,'status','--porcelain=v1') == b'', 'source changed during capture')
    rowfile=destination/'source-rows.json';rowfile.write_text(json.dumps(sorted(rows,key=lambda r:r['path']),indent=2)+'\n')
    return dict(head=expected_head,tree=tree,files=len(rows)),ref(archive),rowfile


def cache_policy(root, cache, config):
    for name in config['cacheMounts']:
        relative(name); need((cache/name).is_dir() and not (cache/name).is_symlink(), 'missing ordinary offline cache mount: '+name)
    policy=dict(schema='finite-rootlocked-private-registry-src/v1',linkedSources=[],privateUnpackArchives=[],unavailableArchives=[],scope='Rootlocked sources only; complete marker+manifest pins. No shared cache writes.')
    packages=tomllib.loads((root/'Cargo.lock').read_text())['package']
    for package in sorted(packages,key=lambda r:(r['name'],r['version'])):
        if not package.get('source','').startswith('registry+'): continue
        need(package['source'] == config['registrySource'], 'unsupported registry source')
        crate=package['name']+'-'+package['version'];relative(crate);complete=[];archives=[]
        for registry in sorted((cache/'registry/src').iterdir()):
            if not registry.is_dir() or registry.is_symlink(): continue
            relative(registry.name); source=registry/crate
            marker=source/'.cargo-ok';manifest=source/'Cargo.toml'
            if source.is_dir() and not source.is_symlink() and marker.is_file() and manifest.is_file():
                need(json.loads(marker.read_bytes()) == {'v':1}, 'invalid cache completion marker')
                complete.append(dict(registry=registry.name,crate=crate,source='/cache/registry/src/'+registry.name+'/'+crate,
                    markerBytes=marker.stat().st_size,markerSHA256=sha(marker),manifestBytes=manifest.stat().st_size,manifestSHA256=sha(manifest)))
        need(len(complete) <= 1, 'ambiguous complete cache source')
        if complete: policy['linkedSources'].extend(complete); continue
        for registry in sorted((cache/'registry/cache').iterdir()):
            file=registry/(crate+'.crate')
            if registry.is_dir() and not registry.is_symlink() and file.is_file() and not file.is_symlink() and sha(file) == package['checksum']:
                archives.append(dict(registry=registry.name,crate=crate,name=package['name'],version=package['version'],source=package['source'],path='/cache/registry/cache/'+registry.name+'/'+file.name,bytes=file.stat().st_size,sha256=package['checksum'],rootLockChecksum=package['checksum']))
        need(len(archives) == 1, 'missing/ambiguous locked offline cache archive: '+crate)
        policy['privateUnpackArchives'].extend(archives)
    return policy


def validated_tools(ready, config):
    aliases={'aarch64':'arm64','arm64':'arm64','x86_64':'amd64','amd64':'amd64'}
    need(ready['ready'] is True and ready['secureTarFilter'] is True
         and ready['platform']['system']=='linux' and ready['platform']['machine']in aliases
         and re.fullmatch('sha256:[0-9a-f]{64}',ready['image']), 'validated Linux Docker tools required')
    architecture=aliases[ready['platform']['machine']]
    need(ready['toolchainRoot']==config['toolchainRoots'][architecture], 'wrong toolchain architecture/version')
    roles=ready['toolRoles'];names=ready['roleNames'];primary=('rustc','cargo','rustup','python','cc','cc1','collect2','ar','as','ld')
    need(type(roles)is dict and 10<=len(roles)<=64 and all(Path(k).is_absolute()and type(v)is str and re.fullmatch('[0-9a-f]{64}',v)for k,v in roles.items()), 'bounded complete tool pins required')
    need(all(k in names for k in primary)and set(names.values())==set(roles), 'role/dependency membership differs')
    for key in ('rustc','cargo'):
        need(names[key]==ready['toolchainRoot']+'/bin/'+key,'toolchain role path differs')
    triplet='aarch64-linux-gnu'if architecture=='arm64'else'x86_64-linux-gnu'
    need(all(triplet in names[k]for k in ('cc','cc1','collect2','ar','as','ld')), 'C/linker role architecture differs')
    need(ready['versions']['rustc']['stdout']=='rustc 1.99.0 (b940084d7 2026-09-28)\n'
         and ready['versions']['cargo']['stdout']=='cargo 1.99.0 (5f94df478 2026-08-27)\n', 'exact Rust/Cargo1.99 versions required')
    return architecture
