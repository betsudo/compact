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

"""One portable Docker Original7 command. Its inputs never issue a corpus epoch."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import time
import traceback

import common
import runtime

MODULES = Path(__file__).resolve().parent
ROOT = MODULES.parents[2]
CONTROL_FILES = ('worker.py', 'stage.py', 'custody.py', 'cache_preparation.py', 'resource_ledger.py', 'cleanup_guest.py')


def require_reserve(path, startup=False):
    threshold = int(34.5*2**30) if startup else 30*2**30
    common.need(shutil.disk_usage(path).free >= threshold, 'actual startup34.5/live30GiB reserve required')


def checked_directory(value):
    path = Path(value).absolute()
    common.need(path.resolve(strict=True) == path and path.is_dir() and ',' not in str(path), 'canonical ordinary mount directory required')
    return path


def image_present(image,architecture):
    result = subprocess.run(['docker', 'image', 'inspect', image], capture_output=True, timeout=20)
    common.need(result.returncode == 0 and len(result.stdout) < 1024**2, 'existing tools image required; this command never pulls/builds')
    actual = json.loads(result.stdout)[0]
    common.need(actual['Id'] == image and actual['Os'] == 'linux' and actual['Architecture'] == architecture, 'exact selected local Docker image required')
    return actual


def prepare(root, modules, config, inputs, cache, evidence, expected_head, started):
    common.need(evidence.is_absolute() and evidence.parent.resolve(strict=True) == evidence.parent
                and not evidence.exists() and not evidence.is_symlink() and root not in evidence.parents
                and evidence != root and ',' not in str(evidence), 'fresh evidence outside consumer Source required')
    common.validate_consumer(root, config)
    policy = common.cache_policy(root, cache, config)
    require_reserve(evidence.parent, True)
    image = image_present(inputs['image'],inputs['dockerArchitecture'])
    evidence.mkdir()
    source, archive, rowfile = common.snapshot(root, evidence/'source', expected_head)
    control = evidence/'control'; control.mkdir(); (evidence/'results').mkdir()
    for name in CONTROL_FILES:
        shutil.copyfile(modules/name, control/name)
    shutil.copyfile(rowfile, control/'source-rows.json')
    (control/'registry-cache-inputs.json').write_text(json.dumps(policy, indent=2)+'\n')
    (control/'tool-roles.json').write_text(json.dumps(inputs['toolRoles'], indent=2)+'\n')
    packet = [dict(path=f.name, bytes=f.stat().st_size, sha256=common.sha(f)) for f in sorted(control.iterdir())]
    owner = 'compact-original7-'+hashlib.sha256((str(evidence)+inputs['manifestSHA256']+source['head']).encode()).hexdigest()[:16]
    owners = json.loads(json.dumps(config['owners']))
    plan = dict(schema='portable-local-original7-run/v1', armed=True, owner=owner, image=inputs['image'], source=source,
                source69Issued=False, captureProducer=inputs['captureProducer'], tools=dict(toolchainRoot=inputs['toolchainRoot'],architecture=inputs['dockerArchitecture']),
                owners=owners, formatterBinding=dict(data=inputs['formatterData'], selectedOriginal7=inputs['selected']),
                nativeReceipt={k:v for k,v in inputs['materials'][0].items()if k!='containerPath'}, materials=[dict(archive,containerPath='/input/source.tar'), *inputs['materials']],
                cacheMounts=config['cacheMounts'], packetFiles=packet, deadlineUnix=time.time()+max(0,1200-(time.monotonic()-started)),
                limits=config['limits'], qualified=False, nativeHostX64Implemented=False,
                inputEvidence={k:inputs[k]for k in ('inputManifest','captureData','formatterData','toolReadiness','toolInventory')})
    (control/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    (evidence/'prepared.json').write_text(json.dumps(dict(schema='local-original7-prepared/v1',consumerSource=source,
        captureProducer=inputs['captureProducer'],materialManifestSHA256=inputs['manifestSHA256'],
        originalConsumerTestsUnchanged=True,cacheProfile=config['name'],toolsImage=image['Id'],
        nativeQualification=False,source69Issued=False),indent=2)+'\n')
    common.need(time.monotonic()-started<1160,'host deadline before Docker effects')
    return plan, control


def main(argv=None):
    common.need(__debug__, 'optimized execution refused')
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    run=sub.add_parser('run',help='Run the unchanged seven tests once; leave stopped custody for independent Data')
    run.add_argument('--manifest',type=Path,required=True)
    run.add_argument('--manifest-sha256',required=True)
    run.add_argument('--expect-source-head',required=True)
    run.add_argument('--cargo-cache-root',type=Path,required=True)
    run.add_argument('--evidence',type=Path,required=True)
    run.add_argument('--backend',choices=('docker-arm64','docker-amd64','native-host-x64'))
    clean=sub.add_parser('cleanup',help='Remove only this stopped owned container after accepted independent Data')
    clean.add_argument('--evidence',type=Path,required=True)
    clean.add_argument('--accepted-data',type=Path,required=True)
    clean.add_argument('--accepted-data-sha256',required=True)
    args=parser.parse_args(argv)
    if args.command=='cleanup':
        import cleanup_host
        return cleanup_host.cleanup(checked_directory(args.evidence),args.accepted_data,args.accepted_data_sha256)
    common.need(args.backend!='native-host-x64','native host X64 execution is not implemented')
    started=time.monotonic();evidence=args.evidence.absolute()
    config=common.profile(MODULES/'profile-v1.json')
    inputs=common.load_manifest(args.manifest,args.manifest_sha256,config)
    common.need(args.backend is None or args.backend==inputs['mode'],'backend and material architecture differ')
    cache=checked_directory(args.cargo_cache_root)
    try:
        plan,control=prepare(ROOT,MODULES,config,inputs,cache,evidence,args.expect_source_head,started)
        watched=[inputs[k] for k in ('inputManifest','captureData','formatterData','toolReadiness','toolInventory')]
        watched += [{k:v for k,v in row.items()if k!='containerPath'} for row in plan['materials']]
        watched += [common.ref(control/row['path']) for row in plan['packetFiles']]
        watched += [common.ref(control/'plan.json')]
        def guard():
            for pin in watched: common.read_ref(pin,Path('/'))
        guard()
        return runtime.execute(plan,control,evidence,cache,inputs['manifestSHA256'],started,guard)
    except BaseException:
        if evidence.exists():
            (evidence/'preparation-failure.txt').write_text(traceback.format_exc())
        raise
