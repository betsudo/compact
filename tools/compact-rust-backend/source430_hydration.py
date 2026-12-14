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

"""Pure candidate rendering and typed delegation provenance; never GPGV or authority."""
import copy
import hashlib
import json
import re
import stat
import source430_v2_evidence as v2

PREFIX=v2.PREFIX
ISSUANCE_SCHEMA='root-source430-current75-delegated-input-issuance/v2'
SUBJECT_SCHEMA='root-delegated-source430-hydration-policy/v1'
QUALIFIED=['CURRENT75_BYTE_EQUALITY_INPUTS']
EXCLUDED=list(v2.EXCLUDED)
KEY=dict(path='.github/keys/ledger9-vector-source-signing.asc',bytes=1704,
         sha256='b0805d6781792f7cc9d49a864315af1511c5a246975c8415073182061f59cf62',
         fingerprint='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844')
FUTURE=[PREFIX+p for p in ('admission.json','reproduction.json','authority/root-policy.json',
        'authority/issuance.json','authority/issuance.json.asc','authority/current-source.json','authority/qualification-map.json')]
INPUTS={'staticArchive','staticIndex','staticTemplate','expectedRoles','archivedCapture','captureIndex','runtimeWrapper','sidecar'}
SUBJECT_FIELDS={'schema','purpose','qualifiedFor','notQualifiedFor','authorizedActions','source69SHA256','key',
                'caller','code','bootstrap','repository','workflow','events','inputs','systemTools','python'}
ISSUANCE_FIELDS={'schema','policySHA256','source69','sourceHead','admittedRawRosterSHA256','expectedRust75SHA256',
                 'signaturePurpose','signedSubject','delegationSignature','key','signature','qualifiedFor','notQualifiedFor'}

def need(ok,message):
    if not ok:raise ValueError(message)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def data(value):return json.dumps(value,sort_keys=True,indent=2).encode()+b'\n'
def pin(path,raw):return dict(path=path,bytes=len(raw),sha256=digest(raw))
def whole(value):
    need(type(value)is dict and set(value)=={'path','bytes','sha256'}and type(value['bytes'])is int
         and 0<value['bytes']<=256*1024**2 and type(value['sha256'])is str and re.fullmatch('[a-f0-9]{64}',value['sha256']), 'whole bounded pin')
    v2.relative(value['path']);return value
def body(value,raw,limit=4*1024**2):
    whole(value);need(type(raw)is bytes and 0<len(raw)<=limit and pin(value['path'],raw)==value,'whole body differs');return raw
def decode(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:need(key not in result,'duplicate metadata key');result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=unique)
def unpack(pair,limit=4*1024**2):
    need(type(pair)is tuple and len(pair)==2,'explicit pin/body pair');return pair[0],decode(body(*pair,limit))

def provenance_pins(issuance):
    need(type(issuance)is dict and set(issuance)==ISSUANCE_FIELDS and issuance['schema']==ISSUANCE_SCHEMA
         and issuance['signaturePurpose']=='ROOT_DELEGATION'and issuance['key']==KEY
         and issuance['qualifiedFor']==QUALIFIED and issuance['notQualifiedFor']==EXCLUDED,'typed delegated issuance only')
    subject=whole(issuance['signedSubject']);original=whole(issuance['delegationSignature']);copied=whole(issuance['signature'])
    need(not subject['path'].startswith(PREFIX)and original['path']==subject['path']+'.asc'
         and copied['path']==FUTURE[4]and subject['path']!=KEY['path'],'distinct real signed subject and copied signature roles')
    return [subject,original,copied,{k:KEY[k]for k in ('path','bytes','sha256')}]

def delegation_subject(raw,expected_roles):
    need(len(raw)<=65536,'delegation64KiB bound');subject=decode(raw)
    need(type(subject)is dict and set(subject)==SUBJECT_FIELDS and subject['schema']==SUBJECT_SCHEMA
         and subject['purpose']=='CURRENT75_BYTE_EQUALITY_INPUTS_HYDRATION_ONLY'
         and subject['qualifiedFor']==QUALIFIED and subject['notQualifiedFor']==EXCLUDED
         and subject['authorizedActions']==['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS']
         and subject['source69SHA256']==v2.SOURCE69 and subject['key']==KEY
         and subject['repository']=='betsudo/compact','delegation scope/key differs')
    need(type(subject['inputs'])is dict and set(subject['inputs'])==INPUTS,'finite static delegation inputs; no current-manifest self-cycle')
    for value in subject['inputs'].values():whole(value)
    for key in ('caller','bootstrap'):whole(subject[key])
    need(type(subject['code'])is dict and subject['code']and type(subject['python'])is dict
         and type(subject['workflow'])is dict and type(subject['systemTools'])is dict
         and type(subject['events'])is list and subject['events'],'explicit externally verified caller/tool/workflow roles')
    for value in subject['code'].values():whole(value)
    for value in (subject['inputs']['expectedRoles'],):
        need(expected_roles.get(value['path'])=='verifier','role-domain provenance must be a declared verifier')
    return subject

def check_delegated_issuance(issuance,*,policy_sha,raw_roster_sha,rust75_sha,expected_roles,bodies):
    pins=provenance_pins(issuance)
    need((issuance['policySHA256'],issuance['source69'],issuance['sourceHead'],issuance['admittedRawRosterSHA256'],issuance['expectedRust75SHA256'])
         ==(policy_sha,v2.SOURCE69,v2.REFERENCE_HEAD,raw_roster_sha,rust75_sha),'existing policy/source/roster/Rust75 joins differ')
    need(type(bodies)is dict and all(p['path']in bodies for p in pins),'missing delegation provenance body')
    for value in pins:body(value,bodies[value['path']],65536)
    for value in (pins[0],pins[1],pins[3]):need(expected_roles.get(value['path'])=='verifier','delegation provenance outside declared verifier roles')
    need(bodies[pins[1]['path']]==bodies[pins[2]['path']],'copied bytes are not original delegation signature')
    subject=delegation_subject(bodies[pins[0]['path']],expected_roles);roster=subject['inputs']['expectedRoles']
    need(roster['path']in bodies,'missing signed role-domain body')
    need(decode(body(roster,bodies[roster['path']],1024**2))==expected_roles,'signed role domain differs')
    return dict(signaturePurpose='ROOT_DELEGATION',subject=subject,cryptographicVerificationPerformed=False,externalRootCallerVerificationRequired=True)

def render_hydration(*,root_identity,history_admission,native_source_v2,current_context,current_sources,
                     expected_roles,archived_capture,static_template,sidecar,capture_index,runtime_wrapper,
                     delegation_policy,delegation_signature,key):
    """Return seven UNQUALIFIED candidate bodies. All authentication is external.

    Body roles are (whole portable pin,bytes); root_identity/context are data and
    history_admission/archived_capture are pins. No files are read or written.
    """
    need(type(root_identity)is list and len(root_identity)==4 and all(type(x)is int for x in root_identity)
         and stat.S_ISDIR(root_identity[3]),'independently authenticated Root identity')
    v2.current_context(current_context,current_context.get('source_sha')if type(current_context)is dict else None)
    whole(history_admission);whole(archived_capture)
    need(history_admission['path']==v2.TOOLS+'tests/current-emission-native/ci-staging-admission.json'
         and (archived_capture['bytes'],archived_capture['sha256'])==(v2.ARCHIVE239_BYTES,v2.ARCHIVE239_SHA),'history/archive roles differ')
    native_pin,native=unpack(native_source_v2)
    need(native_pin['path']==v2.TOOLS+'tests/current-emission-native/ci-reproduction.json'
         and native['schema']=='compact-current-emission-nix-forwarder-reproduction/v2'
         and native['compilerBuildCommit']==current_context['source_sha'],'genuine current native Source-v2 role required')
    template_pin,template=unpack(static_template);side_pin,side=unpack(sidecar);index_pin,index=unpack(capture_index)
    wrapper_pin,wrapper=unpack(runtime_wrapper);current_pin,current=unpack(current_sources);roles_pin,roles=unpack(expected_roles)
    need(type(roles)is dict and roles and set(roles.values())=={'consumer','verifier'},'complete externally authenticated role domain')
    for name in roles:v2.relative(name)
    need(type(current)is dict and set(current)=={'schema','executionCommit','trackedSourceClean','rows'}
         and current['schema']=='original7-current-source/v1'and current['executionCommit']==current_context['source_sha']
         and current['trackedSourceClean']is True and current_pin['path']==FUTURE[5],'current manifest/context role differs')
    need(type(current['rows'])is list and 0<len(current['rows'])<=v2.MAX_CURRENT_ROLES and len({r['path']for r in current['rows']})==len(current['rows'])
         and {r['path']:r['role']for r in current['rows']}==roles,'current roster differs')
    for row in current['rows']:
        need(type(row)is dict and set(row)=={'path','bytes','sha256','mode','role'}and type(row['mode'])is int
             and row['mode']in (0o644,0o755)and row['bytes']<=4*1024**2,'current row shape/mode differs')
        whole({k:row[k]for k in ('path','bytes','sha256')})
    need(set(template)=={'schema','rootIdentity','historyAdmission','captureIndex','captureAudit','comparisonAudit','source69','overrides','formatterAudit','formatterRows','sidecar','qualification'}
         and template['schema']=='compact-current-emission-source430-corpus/v1'and template['rootIdentity']is None
         and template['historyAdmission']is None and template['qualification']==dict.fromkeys(('originalSeven','nativeSourceV2','rootPolicy','issuance')),'unarmed exact static template')
    need(template['sidecar']==side_pin and template['captureIndex']==index_pin and set(side)=={'schema','entries'}
         and side['schema']=='compact-current-emission-source430-fixtures/v1','static pin/schema join')
    entries=side['entries'];need(type(entries)is list and len(entries)==75 and {e['ordinal']for e in entries}==set(range(75)),'complete75 selectors')
    for row in entries:
        need(set(row)=={'ordinal','original','currentSHA256','rust','programs'}and type(row['ordinal'])is int
             and type(row['programs'])is list,'exact static selector shape')
        for value in row['programs']:whole(value)
    rust={e['ordinal']:whole(e['rust'])for e in entries};need(sum(len(e['programs'])for e in entries)==67,'complete67 Programs')
    need(index['source69']==v2.SOURCE69 and index['qualified']is False and index['nativeCapture']is False
         and type(index['freshFiles'])is dict and len(index['freshFiles'])==10086,'actual raw roster shape')
    v2.wrapper_contract(wrapper)
    for family,ordinal in [('owned_calls',40),('owned_values',42)]:
        need(wrapper['compiledRust'][family]==rust[ordinal]['sha256']and wrapper['ir'][family]
             ==index['freshFiles']['outputs/fixture-%02d/contract/compact-rust-ir.json'%ordinal],'actual Original7 Rust/IR joins')
    policy_pin,subject=unpack(delegation_policy,65536);sig_pin,sig_raw=delegation_signature;key_pin,key_raw=key
    body(sig_pin,sig_raw,65536);body(key_pin,key_raw,65536)
    need(key_pin=={k:KEY[k]for k in ('path','bytes','sha256')},'fixed key bytes required')
    delegation_subject(delegation_policy[1],roles)
    current_rows={r['path']:{k:r[k]for k in ('path','bytes','sha256')}for r in current['rows']}
    for value in (policy_pin,sig_pin,key_pin,roles_pin):
        need(current_rows.get(value['path'])==value and roles[value['path']]=='verifier','current manifest provenance differs')
    for role,value in [('staticTemplate',template_pin),('sidecar',side_pin),('captureIndex',index_pin),('runtimeWrapper',wrapper_pin),('expectedRoles',roles_pin),('archivedCapture',archived_capture)]:
        need(subject['inputs'][role]==value,'signed static input differs: '+role)
    policy=dict(schema='root-source430-current75-input-policy/v1',source69=v2.SOURCE69,sourceHead=v2.REFERENCE_HEAD,
        qualifiedFor=QUALIFIED,notQualifiedFor=EXCLUDED,captureIndexSHA256=index_pin['sha256'],formatterAuditSHA256=template['formatterAudit']['sha256'],
        originalSevenAuditSHA256=wrapper_pin['sha256'],archivedEvidenceRoles=wrapper['roles'],currentInvocationContext=copy.deepcopy(current_context),
        archivedCapture=archived_capture,currentConsumerSources=current_pin,currentConsumerRolesSHA256=digest(canonical(roles)))
    bodies={FUTURE[5]:current_sources[1],FUTURE[4]:sig_raw,FUTURE[2]:data(policy)};policy_out=pin(FUTURE[2],bodies[FUTURE[2]])
    issuance=dict(schema=ISSUANCE_SCHEMA,policySHA256=policy_out['sha256'],source69=v2.SOURCE69,sourceHead=v2.REFERENCE_HEAD,
        admittedRawRosterSHA256=digest(canonical(index['freshFiles'])),expectedRust75SHA256=digest(canonical(rust)),
        signaturePurpose='ROOT_DELEGATION',signedSubject=policy_pin,delegationSignature=sig_pin,key=KEY,signature=pin(FUTURE[4],sig_raw),qualifiedFor=QUALIFIED,notQualifiedFor=EXCLUDED)
    provenance={policy_pin['path']:delegation_policy[1],sig_pin['path']:sig_raw,key_pin['path']:key_raw,roles_pin['path']:expected_roles[1],FUTURE[4]:sig_raw}
    check_delegated_issuance(issuance,policy_sha=policy_out['sha256'],raw_roster_sha=issuance['admittedRawRosterSHA256'],rust75_sha=issuance['expectedRust75SHA256'],expected_roles=roles,bodies=provenance)
    bodies[FUTURE[3]]=data(issuance);q=dict(originalSeven=wrapper_pin,nativeSourceV2=native_pin,rootPolicy=policy_out,issuance=pin(FUTURE[3],bodies[FUTURE[3]]))
    admission=copy.deepcopy(template);admission.update(rootIdentity=list(root_identity),historyAdmission=history_admission,qualification=q)
    bodies[FUTURE[0]]=data(admission);bodies[FUTURE[1]]=data(dict(schema='compact-current-emission-source430-reproduction/v1',admissionSHA256=digest(bodies[FUTURE[0]]),historyReproduction=native_pin,context=current_context))
    bodies[FUTURE[6]]=data(dict(schema='source430-explicit-v2-input-map/v1',current_sources=current_pin,expected_roles=roles,archived_capture=archived_capture,qualification_pins=q))
    need(set(bodies)==set(FUTURE),'exactly seven output bodies')
    need(len(bodies[FUTURE[6]])<=1024**2 and all(len(raw)<=4*1024**2 for raw in bodies.values()),'reader map/metadata output bounds')
    pins={name:pin(name,raw)for name,raw in bodies.items()}
    return copy.deepcopy(dict(status='UNQUALIFIED_CANDIDATE_BYTES_ONLY',bodies=bodies,pins=pins,qualification_pins=q,authority_map=pins[FUTURE[6]],
                current_sources=current_pin,expected_roles=roles,cryptographicVerificationPerformed=False))
