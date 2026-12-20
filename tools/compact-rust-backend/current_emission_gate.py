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

"""Finite emission-only lane. No producer, updater or consumer qualification.

The caller must independently authenticate the external admission SHA256 and
compiler Software/source closure. Consistency checks do not authenticate an
unsigned receipt or prove that commands ran. All metadata/path roles are new,
portable contracts, not an adapter that rewrites old execution receipts.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import os
import platform
import sys
import re
import stat

# Reuse ordinary/nofollow/bounded/single-link readers, not two-family admission.
import current_artifact_gate as safe

TOOLS = 'tools/compact-rust-backend/'
COHORT = TOOLS+'current_emission_cohort.json'
COHORT_SHA256 = 'dedb6c20823e16d3707f7e4df156c71d24e3bcd4c368242fb18af1d6f1e44377'
SIDECAR = TOOLS+'current_emission_fixtures.json'
GOLDENS = TOOLS+'tests/current-emission'
# original291/readability-v1; exact reviewed ownership/consumer revision.
# Historical original291/delivery-v1 remains evidence, never a fallback.
# See doc/rust/qualification/original291-readability-v1.md.
ORIGINAL_FIELDS_SHA256 = '58358d42081dcbd96bc52eda0c0c344a85cf3aa7564b149cdffb9e19102b5991'
ROW_KEYS = {'original','currentSHA256','outputPrefix','rust','programs'}
STATUS_KEYS = {'exit','limitError','postcheckError','survivingGroupPids'}
require = safe.require


def digest(value):
    return hashlib.sha256(value).hexdigest()


def relative(value):
    require(isinstance(value,str) and value and not Path(value).is_absolute()
            and value == Path(value).as_posix() and not set(Path(value).parts)&{'.','..'},
            'unsafe portable emission path')
    return value


def successful(value):
    require(isinstance(value,dict) and set(value) == STATUS_KEYS
            and type(value['exit']) is int and value['exit'] == 0
            and value['limitError'] is None and value['postcheckError'] is None
            and value['survivingGroupPids'] == [], 'failed or incomplete producer/formatter')


def directory_files(root, directory):
    """Closed namespace, including errors and files with unexpected extensions."""
    relative(directory)
    current=root
    for part in Path(directory).parts:
        current/=part
        require(stat.S_ISDIR(current.lstat().st_mode), 'current golden directory alias')
    found=set()
    for folder, children, files in os.walk(current,followlinks=False,onerror=safe.sdk_walk_error):
        for name in children:
            require(stat.S_ISDIR((Path(folder)/name).lstat().st_mode), 'current golden directory alias')
        for name in files:
            path=(Path(folder)/name).relative_to(root).as_posix()
            safe.ordinary(root,path);found.add(path)
    return found


@dataclass(frozen=True)
class EmissionBinding:
    root: Path
    original: str
    rust: str
    programs: tuple
    roster_bytes: bytes
    producer_roster_bytes: bytes
    pins_bytes: bytes
    root_identity: tuple

    @property
    def fixture(self):
        return self.root/self.rust


def unchanged(binding):
    info=binding.root.lstat()
    require((info.st_dev,info.st_ino,info.st_uid,info.st_mode) == binding.root_identity,
            'emission Source root changed')
    for row in json.loads(binding.pins_bytes):
        safe.pin(binding.root,row)
    require(directory_files(binding.root,GOLDENS) == set(json.loads(binding.roster_bytes)),
            'current golden output roster changed')
    require(directory_files(binding.root,'outputs/current-emission') == set(json.loads(binding.producer_roster_bytes)),
            'producer output roster changed')


def load_bindings(root, admission_path, admission_sha256, compiler):
    """Admission path and expected digest are explicit external caller authority.

    No moving HEAD, platform default, sidecar-provided expected digest, old epoch
    fallback or consumer/runtime qualification is permitted by this function.
    """
    root=Path(root)
    require(root.is_absolute() and root == Path(os.path.normpath(str(root))), 'absolute ordinary Source root required')
    info=root.lstat();identity=(info.st_dev,info.st_ino,info.st_uid,info.st_mode)
    pins=[]
    def capture(row):
        relative(row['path']);result=safe.pin(root,row);pins.append(dict(row));return result
    def obj(row):
        value=json.loads(capture(row));require(isinstance(value,dict),'metadata object required');return value
    def snapshot(path, expected=None):
        relative(path);raw=safe.read(root,path)
        if expected is not None:require(digest(raw)==expected,'external admission/cohort digest differs')
        pins.append(dict(path=path,bytes=len(raw),sha256=digest(raw)));return json.loads(raw)
    require(isinstance(admission_sha256,str) and re.fullmatch('[0-9a-f]{64}',admission_sha256),
            'explicit external admission SHA256 required')
    cohort=snapshot(COHORT,COHORT_SHA256)
    require(isinstance(cohort,list) and len(cohort)==75,'finite75 cohort required')
    registry=snapshot(TOOLS+'fixture_registry.json')
    require(isinstance(registry,dict) and isinstance(registry.get('sources'),list),'original registry required')
    originals=json.loads(json.dumps(registry));paired=[]
    for row in originals['sources']:
        if 'current_source' in row:
            paired.append(dict(original=row['source'],originalSHA256=row['source_sha256'],
                current=row['current_source'],currentSHA256=row['current_source_sha256'],role=row['role'],flags=row['frontend_flags']))
        row.pop('current_source',None);row.pop('current_source_sha256',None)
    require(len(originals['sources'])==291 and digest(json.dumps(originals,sort_keys=True,separators=(',',':')).encode())
            == ORIGINAL_FIELDS_SHA256,'original291 fields changed')
    require(sorted(paired,key=lambda row:row['original']) == cohort,'finite75 current identities changed')
    for row in cohort:
        for path,key in ((row['original'],'originalSHA256'),(row['current'],'currentSHA256')):
            raw=safe.read(root,relative(path));require(digest(raw)==row[key],'original/current input changed')
            pins.append(dict(path=path,bytes=len(raw),sha256=digest(raw)))
    admission=snapshot(relative(admission_path),admission_sha256)
    require(isinstance(admission,dict) and set(admission)=={'schema','compilerCommit','sourceCommit','compilerExecutable',
            'compilerSoftware','compilerSource','producer','formatter','sidecar','host'}
            and admission['schema']=='compact-current-emission-admission/v1','unknown current emission admission')
    for key in ('compilerCommit','sourceCommit'):
        require(isinstance(admission[key],str) and re.fullmatch('[0-9a-f]{40}',admission[key]),'admitted epoch required')
    require(admission['host']=={'system':sys.platform,'machine':platform.machine()},
            'admission host differs; no platform qualification transfer')
    executable=relative(admission['compilerExecutable'])
    actual=Path(compiler)
    if not actual.is_absolute():actual=root/actual
    require(actual==root/executable,'compiler executable differs from admission')
    software=admission['compilerSoftware'];source=admission['compilerSource']
    require(isinstance(software,list) and software and len({r['path'] for r in software})==len(software)
            and executable in {r['path'] for r in software},'compiler Software closure required')
    require(isinstance(source,list) and len(source)==69 and {r['path'] for r in source}==safe.COMPILER_PATHS,
            'compiler Source69 closure required')
    for row in software+source:capture(row)
    require(admission['sidecar']['path']==SIDECAR,'wrong emission sidecar role')
    sidecar=obj(admission['sidecar'])
    require(set(sidecar)=={'schema','entries'} and sidecar['schema']=='compact-current-emission-fixtures/v1'
            and isinstance(sidecar['entries'],list),'unknown current emission sidecar')
    entries=sidecar['entries']
    require(entries,'UNREGISTERED current emission artifacts')
    require(all(isinstance(e,dict) and set(e)==ROW_KEYS for e in entries),'partial current emission entry')
    require(len(entries)==75 and len({e['original'] for e in entries})==75
            and {e['original'] for e in entries}=={r['original'] for r in cohort},'incomplete/extra current emission cohort')
    produced=obj(admission['producer']);formatted=obj(admission['formatter'])
    require(set(produced)=={'schema','compilerCommit','sourceCommit','inputs','phases','outputs'}
            and produced['schema']=='compact-current-emission-producer/v1'
            and produced['compilerCommit']==admission['compilerCommit']
            and produced['sourceCommit']==admission['sourceCommit'] and produced['inputs']==cohort,
            'producer epoch/input selection differs')
    require(set(formatted)=={'schema','rows'} and formatted['schema']=='compact-current-emission-format/v1',
            'unknown formatter metadata')
    def index(rows,key):
        require(isinstance(rows,list) and all(isinstance(r,dict) and key in r for r in rows),'missing evidence rows')
        require(len({r[key] for r in rows})==len(rows),'duplicate evidence row')
        return {r[key]:r for r in rows}
    phases=index(produced['phases'],'original');formats=index(formatted['rows'],'original')
    by_original={r['original']:r for r in cohort}
    require(set(phases)==set(formats)==set(by_original),'partial/extra producer or formatter phases')
    outputs=index(produced['outputs'],'path');required_outputs=set();golden_paths=set();validated=[];prefixes=[]
    for entry in entries:
        original=entry['original'];selected=by_original[original];relative(original)
        require(entry['currentSHA256']==selected['currentSHA256'],'wrong current output owner')
        stem=Path(original).with_suffix('').as_posix()
        prefix='outputs/current-emission/'+stem
        destination=GOLDENS+'/'+stem;prefixes.append(prefix)
        require(entry['outputPrefix']==prefix and entry['rust']['path']==destination+'/lib.rs',
                'wrong separate current output role')
        phase=phases[original]
        require(set(phase)=={'original','cwd','argv','status'} and phase['cwd']=='.'
                and phase['argv']==[executable,'--target','rust','--skip-zk','--feature-zkir-v3',
                    *selected['flags'],selected['current'],prefix], 'nonportable or wrong producer argv/cwd')
        successful(phase['status'])
        raw_path=prefix+'/contract/lib.rs'
        required_outputs.update({raw_path,prefix+'/contract/compact-rust-ir.json',
            prefix+'/contract/rust-capabilities.json',prefix+'/compiler/rust-compatibility.json'})
        record=formats[original]
        require(set(record)=={'original','rawRust','formattedRust','status'}
                and record['rawRust']==outputs.get(raw_path) and record['formattedRust']==entry['rust'],
                'formatter raw/current output join differs')
        successful(record['status']);capture(entry['rust']);golden_paths.add(entry['rust']['path'])
        programs=entry['programs']
        require(isinstance(programs,list) and len({r['path'] for r in programs})==len(programs),'duplicate/invalid program roster')
        require(bool(programs)==('--rust-functional-ledger9' in selected['flags']), 'wrong functional program applicability')
        for program in programs:
            path=relative(program['path']);name=Path(path).name
            require(path==destination+'/checked-programs/'+name and name.endswith('.json'),'wrong current program role')
            producer_path=prefix+'/contract/checked-programs/'+name
            require(outputs.get(producer_path)==dict(program,path=producer_path),'raw checked program differs')
            capture(program);required_outputs.add(producer_path);golden_paths.add(path)
        expected_programs={prefix+'/contract/checked-programs/'+Path(p['path']).name for p in programs}
        require({path for path in outputs if path.startswith(prefix+'/contract/checked-programs/')} == expected_programs,
                'incomplete/extra raw producer checked program roster')
        validated.append((original,entry))
    require(required_outputs <= set(outputs) and all(any(path.startswith(prefix+'/') for prefix in prefixes) for path in outputs),
            'incomplete/extra producer output roster')
    require(directory_files(root,'outputs/current-emission') == set(outputs),
            'incomplete/extra producer output roster')
    for row in outputs.values():capture(row)
    require(directory_files(root,GOLDENS)==golden_paths,'incomplete/extra current golden output roster')
    immutable=json.dumps(pins,sort_keys=True).encode()
    bindings={root/original:EmissionBinding(root,original,entry['rust']['path'],tuple(p['path'] for p in entry['programs']),
                  json.dumps(sorted(golden_paths)).encode(),json.dumps(sorted(outputs)).encode(),immutable,identity)
              for original,entry in validated}
    unchanged(next(iter(bindings.values())))
    return bindings


def expected_outputs(binding):
    """Return byte-exact admitted data through the ordinary pin reader."""
    unchanged(binding)
    pins={row['path']:row for row in json.loads(binding.pins_bytes)}
    rust=safe.pin(binding.root,pins[binding.rust])
    programs={Path(path).name:safe.pin(binding.root,pins[path]) for path in binding.programs}
    unchanged(binding)
    return rust,programs


def fresh_programs(root):
    """No extension/suffix filtering may hide an extra fresh program file."""
    directory='contract/checked-programs'
    try:(root/directory).lstat()
    except FileNotFoundError:return {}
    paths=directory_files(root,directory)
    require(all(path==directory+'/'+Path(path).name and path.endswith('.json') for path in paths),
            'unexpected fresh checked program output')
    return {Path(path).name:safe.read(root,path) for path in paths}
