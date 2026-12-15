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

"""Retain administrative evidence and remove only an independently audited run CID."""
import json
import re
from pathlib import Path
import subprocess
import time
import common


def admit_cleanup(evidence,data,data_base=Path('/')):
    result=json.loads((evidence/'host-result.json').read_bytes())
    plan=json.loads((evidence/'control/plan.json').read_bytes())
    common.need(re.fullmatch('[a-f0-9]{64}',result['cid']) and re.fullmatch('compact-original7-[a-f0-9]{16}',result['owner']), 'typed owned CID/name required')
    allowed={
        ('independent-original7-compiled-consumers-data-review/v1','ACCEPT_LOCAL_ORIGINAL_SEVEN_COMPILED_CONSUMERS_DATA_ONLY'),
        ('independent-original7-compiled-consumers-failed-data-review/v1','ACCEPT_FAILED_ORIGINAL7_CUSTODY_DATA_ONLY')}
    common.need((data.get('schema'),data.get('verdict'))in allowed,'independent Original7 custody Data required')
    for key in ('cid','owner','image','sourceHead'):
        common.need(data[key]==result[key],'cleanup Data/run identity differs')
    common.need(data['hostResult']==common.ref(evidence/'host-result.json')
                and data['inputPlanSHA256']==common.sha(evidence/'control/plan.json'),'Data does not bind this run')
    common.need(data['sourceHead']==plan['source']['head']and data['owner']==plan['owner']
                and data['image']==plan['image']and result['actualStopped']is True,'owned stopped run required')
    if result['status']=='ORIGINAL_SEVEN_CONSUMER_TESTS_PASSED_NOT_ADMITTED':
        common.need(data['testsPassed']==7 and data['testsFailed']==data['testsIgnored']==data['testsFiltered']==0
                    ,'full7 custody required')
        rows,_=common.json_ref(data['targetGeneratedPrerequisites2BodiesRetained'],data_base)
        common.need(type(rows)is list and len(rows)==2,'complete generated target source custody required')
        for row in rows:
            common.need(row['original'].startswith('/scratch/target/'),'wrong generated-source origin')
            common.read_ref(dict(path=row['retained'],bytes=row['bytes'],sha256=row['sha256']),data_base)
    else:
        common.need(data['verdict']=='ACCEPT_FAILED_ORIGINAL7_CUSTODY_DATA_ONLY','failed run needs explicit failed custody review')
    return result,plan


def cleanup(evidence,data_path,data_sha):
    common.need(__debug__,'optimized execution refused')
    pin=common.ref(data_path);common.need(pin['sha256']==data_sha,'independent Data digest differs')
    data=json.loads(Path(pin['path']).read_bytes());result,plan=admit_cleanup(evidence,data,Path(pin['path']).parent)
    directory=evidence/'results/cleanup';common.need(not directory.exists(),'fresh cleanup receipt required');directory.mkdir()
    before={str(p.relative_to(evidence)):common.ref(p) for p in evidence.rglob('*')if p.is_file()and directory not in p.parents}
    started=time.monotonic();deadline=started+120;steps=[];removed=False;error=None;unchanged=None;cid=result['cid']
    def call(label,argv):
        common.need(time.monotonic()<deadline,'cleanup120 deadline')
        q=subprocess.run(argv,capture_output=True,timeout=min(60,max(1,deadline-time.monotonic())))
        common.need(len(q.stdout)+len(q.stderr)<=4*1024**2,'bounded cleanup stdio')
        (directory/(label+'.stdout')).write_bytes(q.stdout);(directory/(label+'.stderr')).write_bytes(q.stderr)
        steps.append(dict(label=label,argv=argv,exit=q.returncode));return q
    try:
        state=call('inspect',['docker','inspect',cid]);common.need(state.returncode==0,'owned CID missing before cleanup')
        actual=json.loads(state.stdout)[0]
        common.need(actual['Id']==cid and actual['Image']==result['image'] and actual['Config']['Labels']['org.compact.owner']==result['owner']
                    and not actual['State']['Running'] and actual['State']['Pid']==0,'exact stopped ownership required')
        common.need(call('start',['docker','start',cid]).returncode==0,'administrative restart failed')
        common.need(call('delete-private',['docker','exec',cid,'python3','-B','/control/cleanup_guest.py']).returncode==0,'private cleanup failed')
        for path,pinned in before.items():common.need(common.ref(evidence/path)==pinned,'original evidence changed during cleanup')
        unchanged=True
        common.need(call('stop',['docker','stop','--time','5',cid]).returncode==0,'cleanup stop failed')
        common.need(call('remove',['docker','rm',cid]).returncode==0,'cleanup remove failed')
        absence=call('absence',['docker','inspect',cid])
        common.need(absence.returncode==1 and ('no such object'in absence.stderr.decode().casefold()or'no such container'in absence.stderr.decode().casefold()),'exact CID absence required')
        removed=True
    except BaseException as ex:error=repr(ex)
    finally:
        if not removed:
            try:call('failure-stop',['docker','stop','--time','5',cid])
            except BaseException as ex:error=error or repr(ex)
        receipt=dict(schema='local-original7-owned-cleanup/v1',status='COMPLETE'if removed and error is None else'FAILED',error=error,cid=cid,
            owner=result['owner'],acceptedData=pin,exactCIDAbsent=removed,originalEvidenceUnmodified=unchanged,
            originalLedgerUnmodified=True,imageRetained=result['image'],noCargoOrCompiler=True,qualified=False)
        (directory/'steps.json').write_text(json.dumps(steps,indent=2)+'\n')
        (directory/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        # Retention/hashing and both receipt serializations are inside the same120s budget.
        elapsed=time.monotonic()-started
        if elapsed>=120:
            receipt.update(status='FAILED',error=error or 'final cleanup120 deadline',seconds=elapsed)
            failure=(json.dumps(receipt,indent=2)+'\n').encode();common.need(len(failure)<=2*1024**2,'bounded failed cleanup receipt')
            (directory/'receipt.json').write_bytes(failure)
    return 0 if receipt['status']=='COMPLETE'else 1
