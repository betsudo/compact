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

"""Finite Source430 v2 evidence roles; no policy, issuance or current-run authority."""
import hashlib,json,re,stat,zipfile,subprocess
from pathlib import Path

TOOLS='tools/compact-rust-backend/'
PREFIX=TOOLS+'tests/current-emission-corpus-source430/'
REFERENCE_HEAD='59c73b6b357ba9cfdd2b3682491e1762be00449b'
CAPTURE_HEAD='611e3b68e615210e40a28baf75c5b1b23a6eda2d'
EXECUTION_HEAD=VERIFIER_HEAD='34ba2c7023dcd7d7b70c91668c4f0e0dfa20e5e9'
SOURCE69='430ddb7bc3113f3a028e2099c531ac75e222bb16e588743306b8e6bae7ed15e8'
SCHEME='fc8c1bb86086be1f2aa63200f3b7eb9ad4745540743d8122aa6965b6979f8c6e'
ARCHIVED_RUN='49183513763'
HASHES=dict(seven='0c59f7314b0fee8929817e3b98674274cf3db0c383e6e80ce2688494766d2bc8',
 cleanup='0a8f0b0136601ca6f0c85db8845aadfca4b48768a73c68352cd9cbc7a3d799ae',
 readback='c49230085d25a060dd7fd432404313141614c600d162dde0c717c4dbd81e99da',
 formatter='b1567e1224c9d9270b51120267752728060081a944b435383a47716867f62111',
 native='de51d5a874ce1f261261ab40ca9978dbbc17c278cf6105037dcada7a8bf48edb')
SEVEN_SCHEMA='independent-original7-compiled-consumers-data-review/v1'
SEVEN_VERDICT='ACCEPT_LOCAL_ORIGINAL_SEVEN_COMPILED_CONSUMERS_DATA_ONLY'
CLEANUP_SCHEMA='exact-owned-fc8-original-seven-cleanup/v1'
READBACK_SCHEMA='independent-fc8-original-seven-owned-cleanup-readback/v1'
READBACK_VERDICT='ACCEPT_EXACT_FC8_ORIGINAL_SEVEN_CLEANUP_READBACK_ONLY'
FORMAT_SCHEMA='independent-captured-current75-host-docker-format-oracle-data-review/v1'
FORMAT_VERDICT='ACCEPT_LOCAL_CAPTURED_NATIVE_FC8_CURRENT75_FORMAT_ORACLE_HOST_AND_DOCKER_DATA_ONLY'
NATIVE_SCHEMA='independent-native-current75-artifact-data-review/v1'
NATIVE_VERDICT='ACCEPT_NATIVE_CURRENT75_150_AND_ORIGINAL_MODERN213_DATA_ONLY'
WRAPPER_SCHEMA='compact-source430-seven-consumer-audit/v2'
TEST_NAMES={
 'owned_calls':['owned_internal_interfaces_preserve_nested_argument_order_and_alias_reuse',
 'every_callback_failure_preserves_source_prefix_and_branch_skipping',
 'owned_helper_assertion_runs_after_its_callback_and_is_skipped_with_branch'],
 'owned_values':['tests::generated_pure_owned_interfaces_roundtrip_nonempty_payloads',
 'owned_locals_defaults_branches_and_reuse_preserve_public_and_witness_order',
 'pure_aggregate_coercions_and_repeated_vector_arguments_match_reference',
 'pure_and_witness_failure_preserve_observed_prefix_write']}
EXCLUDED=['PROOF','SDK_MATRIX','NATIVE_LINUX_RESULT','CI_RESULT','MERGE','FULL_DEFAULT_NIX_SUITE']
MAX_OUTPUT=128*1024**2
# D2 retains all 130 admitted roles and adds exactly the two verifier helpers
# extracted by PR828: host placement and fixture-output custody.
MAX_CURRENT_ROLES=132

ARCHIVE239_SHA='edfd32ea95d8bd93b7b72321e6d2b6b28a85fa14ad1aa72f10325d0f3e1257fd'
ARCHIVE239_BYTES=69945406
V2_BULK_BYTES=ARCHIVE239_BYTES+49609728+44198440
V2_BULK_FILE_BYTES=ARCHIVE239_BYTES

def need(ok,message):
    if not ok:raise ValueError(message)

def digest(raw):return hashlib.sha256(raw).hexdigest()
def relative(name):
    need(type(name)is str and name and '\\'not in name and not name.startswith('/')
        and all(p not in ('','.','..')for p in name.split('/')),'canonical relative path required')
    return name

def current_role_limit(expected_roles,*,history_bridge=None):
    """A separate exact D2-history route; the legacy132 ceiling is unchanged.

    The caller must authenticate the signed D2 subject before supplying its
    historyBridge field. This function grants no signature or native authority.
    """
    if history_bridge is None:return MAX_CURRENT_ROLES
    import current_emission_history_bridge as bridge
    need(history_bridge==bridge.activation(),'exact signed D2 history activation required for extended roles')
    additions={
        '.github/scripts/test-data/current75-historical-code-f12.tar.gz':'verifier',
        TOOLS+'current_emission_history_bridge.py':'verifier',
        TOOLS+'test_current_emission_history_bridge.py':'verifier',
        TOOLS+'tests/current-emission-history-v1/source-data.tar.gz':'verifier',
        TOOLS+'tests/current-emission-history-v1/source-data.json':'verifier'}
    need(type(expected_roles)is dict and len(expected_roles)==137
         and all(expected_roles.get(n)==role for n,role in additions.items()),'exact five D2 history verifier additions required')
    original={n:role for n,role in expected_roles.items()if n not in additions}
    need(len(original)==MAX_CURRENT_ROLES and digest(json.dumps(original,sort_keys=True,separators=(',',':')).encode())
         =='59e74b0a78bcb866518aca22122285eaef1b5e9364327013479110111f863373','original132 D2 role authority differs')
    return 137

PR831_PROFILE='pr831-cohort-v1'
PR831_ROLE_ADDITIONS={'.github/pr831-cohort-fixture/delegation.json': 'verifier', '.github/pr831-cohort-fixture/delegation.json.asc': 'verifier', '.github/pr831-cohort-fixture/expected-roles.json': 'verifier', 'tools/compact-rust-backend/tests/pr831-cohort-v1/raw-data-review.json': 'verifier', 'tools/compact-rust-backend/tests/pr831-cohort-v1/format-data-review.json': 'verifier'}
PR831_ROLES_SHA256='485948bdbc7af2da75adc92c81a7e68c9ab1b03c064f54124c8506474869caaf'


def pr831_current_role_limit(expected_roles,*,history_bridge):
    """One explicit142-role sibling; old137/132 laws and ceilings stay exact."""
    import current_emission_history_bridge as bridge
    need(history_bridge==bridge.activation(),'pr831 requires exact authenticated f12 history activation')
    need(type(expected_roles)is dict and len(expected_roles)==142
         and all(expected_roles.get(name)==role for name,role in PR831_ROLE_ADDITIONS.items()),
         'exact five pr831 sibling verifier additions required')
    historical={name:role for name,role in expected_roles.items()if name not in PR831_ROLE_ADDITIONS}
    need(current_role_limit(historical,history_bridge=history_bridge)==137,'exact original d2 predecessor roles required')
    need(digest(json.dumps(expected_roles,sort_keys=True,separators=(',',':')).encode())==PR831_ROLES_SHA256,
         'exact pr831 sibling142 role authority differs')
    return 142


CURRENT_REUSE_ROLE_ADDITIONS={TOOLS+'tests/current-readable-raw-v1/manifest.json':'verifier',
    **{TOOLS+'tests/current-readable-raw-v2/'+name:'verifier'
       for name in ('manifest.json','capture-data.json','data-review.json')}}
CURRENT_REUSE_ROLES_SHA256='e64ad6cf73df9e55ca061c5ac27867838b4564d626457d3134618259c272b347'

def current_reuse_role_limit(expected_roles,*,history_bridge):
    """Exactly four verifier additions; the original142/137/132 remain exact."""
    need(type(expected_roles)is dict and len(expected_roles)==146
         and all(expected_roles.get(n)==role for n,role in CURRENT_REUSE_ROLE_ADDITIONS.items()),
         'exact four current RAW reuse verifier roles required')
    previous={n:role for n,role in expected_roles.items()if n not in CURRENT_REUSE_ROLE_ADDITIONS}
    need(pr831_current_role_limit(previous,history_bridge=history_bridge)==142,
         'current reuse requires exact historical142 roles')
    need(digest(json.dumps(expected_roles,sort_keys=True,separators=(',',':')).encode())==CURRENT_REUSE_ROLES_SHA256,
         'exact current reuse146 role authority differs')
    return 146


def fixed_current_role_limit(expected_roles,*,history_bridge=None,fixed_profile='source430',current_compiler_reuse=False):
    need(fixed_profile in ('source430','e08','d2',PR831_PROFILE),'explicit fixed current role profile required')
    need(type(current_compiler_reuse)is bool and (not current_compiler_reuse or fixed_profile==PR831_PROFILE),'explicit pr831 compiler reuse only')
    if current_compiler_reuse:return current_reuse_role_limit(expected_roles,history_bridge=history_bridge)
    if fixed_profile==PR831_PROFILE:
        return pr831_current_role_limit(expected_roles,history_bridge=history_bridge)
    return current_role_limit(expected_roles,history_bridge=history_bridge)


def current_context(context,expected_head):
    keys={'repository','source_sha','system','run_id','run_attempt','producer_attempt','artifact_id'}
    need(type(context)is dict and set(context)==keys and all(type(v)is str for v in context.values()),'independent seven-field current context')
    need(context['run_id']!=ARCHIVED_RUN,'archived capture cannot become current invocation')
    need(context['repository']=='betsudo/compact'
        and context['source_sha']==expected_head and re.fullmatch('[0-9a-f]{40}',expected_head)is not None
        and context['system']=='x86_64-linux'and all(re.fullmatch('[1-9][0-9]*',context[k])for k in ('run_id','run_attempt','producer_attempt','artifact_id'))
        and int(context['producer_attempt'])<=int(context['run_attempt']),'current issuer/source/system/attempt differs')

def evidence_contract(seven,cleanup,readback,formatter,native):
    need(seven['schema']==SEVEN_SCHEMA and seven['verdict']==SEVEN_VERDICT and seven['findings']==[],'actual original7 Data scope')
    need(seven['sourceHead']==EXECUTION_HEAD and seven['captureProducerHead']==CAPTURE_HEAD
        and seven['nativeCaptureScheme']==SCHEME,'execution and capture heads must stay separate')
    need(seven['source69']==SOURCE69 and seven['source69Issued']is False,'Source430 input domain, not issuance')
    need(all(seven[k]is False for k in ('qualified','nativeCapture','current52Activated','compactCompilerInvoked','keysOrProofs')),'local7 cannot grant native/proof/arming')
    need((seven['testsPassed'],seven['testsFailed'],seven['testsIgnored'],seven['testsFiltered'])==(7,0,0,0)
        and sorted(seven['actualTestNames'])==sorted(sum(TEST_NAMES.values(),[])),'all seven original tests without skips required')
    need((seven['normalBuildCrates'],seven['normalRlibsRetained'],seven['normalRmetaRetained'],seven['testELFsRetained'])==(2,2,2,4)
        and seven['sourceGuardPrerequisites72']is True and all(seven[k]is True for k in ('twoActualMetadataDomains',
        'rootLockExternalIdentitiesChecksumsExact','sourceAndSoftwareBeforeAfterExact','unchangedOriginalTestsFixturesSupportAndManifests')),'complete normal/test/Source/dependency custody required')
    need(cleanup['schema']==CLEANUP_SCHEMA and cleanup['status']=='COMPLETE'
        and cleanup['acceptedDataReviewSHA256']==HASHES['seven'] and cleanup['cid']==seven['cid']and cleanup['owner']==seven['owner']
        and all(cleanup[k]is True for k in ('exactCIDAbsent','targetDeleted','outputsDeleted','originalEvidencePreserved'))
        and cleanup['ledgerAfter']==[],'direct cleanup must accept earlier seven Data, no hash cycle')
    need(readback['schema']==READBACK_SCHEMA and readback['verdict']==READBACK_VERDICT
        and readback['cleanupReceipt']['sha256']==HASHES['cleanup']and readback['acceptedDataReview']['sha256']==HASHES['seven']
        and readback['cid']==seven['cid']and readback['owner']==seven['owner']
        and readback['exactCIDAbsent']is True and readback['linkedLedgerAfter']==[],'independent cleanup readback required')
    need(formatter['schema']==FORMAT_SCHEMA and formatter['verdict']==FORMAT_VERDICT and formatter['verifierHead']==VERIFIER_HEAD
        and formatter['source69']==SOURCE69 and formatter['source69Issued']is False and formatter['qualified']is False,'actual formatter verifier role required')
    need(set(formatter['executions'])=={'host','docker'}and all(x['wholeRustMatches']==75 and x['wholeCurrentProgramMatches']==67
        and x['completeOrdinals']==list(range(75))for x in formatter['executions'].values()),'whole75/67 formatting prerequisites')
    need(native['schema']==NATIVE_SCHEMA and native['verdict']==NATIVE_VERDICT and native['sourceHead']==CAPTURE_HEAD
        and native['source69']==SOURCE69 and native['source69Issued']is False and native['qualified']is False
        and native['runID']==ARCHIVED_RUN and native['runAttempt']==1
        and native['actualProducerAndMaterial']['actualNewScheme']['sha256']==SCHEME,'genuine archived nativefc8 capture role required')
    return dict(referenceCaptureHead=REFERENCE_HEAD,captureProducerHead=CAPTURE_HEAD,captureSchemeSHA256=SCHEME,
                consumerExecutionHead=EXECUTION_HEAD,formatterVerifierHead=VERIFIER_HEAD)

def wrapper_contract(wrapper):
    need(type(wrapper)is dict and set(wrapper)=={'schema','armed','qualified','source69Issued','source69','scope','roles','tests','inputReviews','normalArtifacts','testArtifacts','sourceInputs','dependencyCustody','compiledRust','ir','dependencyCustodyVerified','artifactCensus','wholeOutputsArchive','privateLocks','privateLockCensus','rootLock','archivedNativeProvenance','archivedNativeContextIsNotCurrentInvocation','productionReaderAdapterAndRootIssuanceRequired'} and wrapper['schema']==WRAPPER_SCHEMA and wrapper['armed']is False
        and wrapper['qualified']is False and wrapper['source69Issued']is False and wrapper['source69']==SOURCE69
        and wrapper['scope']=='CURRENT75_BYTE_EQUALITY_INPUTS_ONLY'and wrapper['tests']==TEST_NAMES
        and wrapper['archivedNativeContextIsNotCurrentInvocation']is True
        and wrapper['productionReaderAdapterAndRootIssuanceRequired']is True,'complete unarmed typed wrapper required')
    need(wrapper['roles']==dict(referenceCaptureHead=REFERENCE_HEAD,captureProducerHead=CAPTURE_HEAD,captureSchemeSHA256=SCHEME,
        consumerExecutionHead=EXECUTION_HEAD,formatterVerifierHead=VERIFIER_HEAD),'explicit evidence role heads required')
    need(set(wrapper['inputReviews'])==set(HASHES)and all(wrapper['inputReviews'][k]['sha256']==v for k,v in HASHES.items()),'actual five input reviews required')
    need(len(wrapper['normalArtifacts'])==4 and len(wrapper['testArtifacts'])==4 and len(wrapper['sourceInputs'])==72
        and len(wrapper['privateLocks'])==2 and wrapper['dependencyCustodyVerified']is True,'complete artifact/Source/lock custody required')
    need(type(wrapper['archivedNativeProvenance'])is dict and set(wrapper['archivedNativeProvenance'])=={'sourceSnapshot','reproduction','stagingAdmission'},'complete exact archived native roles required')
    pins=[*wrapper['normalArtifacts'],*wrapper['testArtifacts'],*wrapper['sourceInputs'],*wrapper['privateLocks'],
        wrapper['rootLock'],wrapper['privateLockCensus'],wrapper['artifactCensus'],wrapper['wholeOutputsArchive'],wrapper['dependencyCustody'],
        *wrapper['inputReviews'].values(),*wrapper['archivedNativeProvenance'].values()]
    need(len({p['path']for p in pins})==len(pins),'duplicate evidence role paths')
    for pin in pins:
        need(type(pin)is dict and set(pin)=={'path','bytes','sha256'}and relative(pin['path']).startswith(PREFIX+'evidence/')
            and type(pin['bytes'])is int and 0<pin['bytes']<=64*1024**2
            and re.fullmatch('[0-9a-f]{64}',pin['sha256'])is not None,'non-null bounded physical evidence role')
    return pins


def bulk_roles(wrapper,archived_capture):
    """Exactly the reviewed SDK archive, eight artifacts and separate239 ZIP."""
    wrapper_contract(wrapper)
    need(type(archived_capture)is dict and set(archived_capture)=={'path','bytes','sha256'}
        and (archived_capture['bytes'],archived_capture['sha256'])==(ARCHIVE239_BYTES,ARCHIVE239_SHA),'genuine archived239 bulk role required')
    pins=[wrapper['wholeOutputsArchive'],*wrapper['normalArtifacts'],*wrapper['testArtifacts'],archived_capture]
    need(len(pins)==10 and len({p['path']for p in pins})==10
        and all(type(p['bytes'])is int and 0<p['bytes']<=V2_BULK_FILE_BYTES for p in pins)
        and wrapper['wholeOutputsArchive']['bytes']==49609728
        and sum(p['bytes']for p in wrapper['normalArtifacts']+wrapper['testArtifacts'])==44198440
        and sum(p['bytes']for p in pins)==V2_BULK_BYTES,'exact ten fixed v2 bulk roles/count/budget required')
    return pins


def runtime_contract(wrapper,obj,archive):
    """Authenticate custody joins after all pins have been captured by the caller."""
    wrapper_contract(wrapper)
    reviews={k:obj(pin)for k,pin in wrapper['inputReviews'].items()}
    evidence_contract(*(reviews[k]for k in ('seven','cleanup','readback','formatter','native')))
    same=lambda a,b:(a['bytes'],a['sha256'])==(b['bytes'],b['sha256'])
    need(same(wrapper['wholeOutputsArchive'],reviews['seven']['wholeOutputs']),'actual whole output archive authority')
    need(same(wrapper['artifactCensus'],reviews['seven']['artifactCensus']),'independent artifact census authority')
    census=obj(wrapper['artifactCensus'])
    need(type(census)is list and len(census)==8,'exact eight retained artifacts')
    expected={PREFIX+'evidence/'+relative(r['retained'].removeprefix('/scratch/outputs/')):(r['bytes'],r['sha256'],r['kind'])for r in census}
    actual={p['path']:(p['bytes'],p['sha256'],'ELF'if p in wrapper['testArtifacts']else expected.get(p['path'],(None,None,None))[2])for p in wrapper['normalArtifacts']+wrapper['testArtifacts']}
    need(actual==expected and len(actual)==8 and sorted(v[2]for v in actual.values())==['ELF']*4+['rlib']*2+['rmeta']*2,'exact normal/test bodies and roles')
    inv=obj(wrapper['dependencyCustody'])
    need(inv['rawDepfiles']==337 and inv['fingerprintFiles']==734 and len(inv['physicalPrerequisites'])==4652,'actual final dependency census')
    expected={PREFIX+'evidence/source-inputs/'+relative(p.removeprefix('/scratch/source/')):(v['bytes'],v['sha256'])for p,v in inv['physicalPrerequisites'].items()if p.startswith('/scratch/source/')}
    need({p['path']:(p['bytes'],p['sha256'])for p in wrapper['sourceInputs']}==expected and len(expected)==72,'actual compiled72 Source bodies')
    private=obj(wrapper['privateLockCensus'])
    need(same(wrapper['privateLockCensus'],reviews['seven']['privateReconciledLockWholeBodiesRetained'])
        and {(p['bytes'],p['sha256'])for p in wrapper['privateLocks']}=={(p['bytes'],p['sha256'])for p in private},'actual reconciled private lock bodies')
    selected=reviews['seven']['freshFormattedSourceAndIRBinding']['selectedOriginal7']
    need(wrapper['compiledRust']=={k:selected[k]['dockerRust']['sha256']for k in TEST_NAMES}
        and wrapper['ir']=={k:selected[k]['nativeIR']['sha256']for k in TEST_NAMES},'actual compiled current Rust/IR pins')
    for key,pin in wrapper['archivedNativeProvenance'].items():
        need(same(pin,reviews['native']['nativeSourceV2'][key]),'archived native provenance body differs')
    # The complete SDK archive binds dependency raw bodies and retained artifacts.
    import tarfile
    def check(stream):
        seen=set();total=0;wanted={'outputs/dependency-custody/inventory.json':wrapper['dependencyCustody'],
            **{'outputs/'+p['path'].removeprefix(PREFIX+'evidence/'):p for p in wrapper['normalArtifacts']+wrapper['testArtifacts']}}
        found=set()
        with tarfile.open(fileobj=stream,mode='r|*')as t:
            for m in t:
                name=m.name.removeprefix('./')
                if name in ('','.'):need(m.isdir(),'tar root directory required');continue
                relative(name);total+=m.size
                need(name not in seen and (m.isfile()or m.isdir())and total<=256*1024**2 and len(seen)<20000,'finite ordinary unique SDK archive')
                seen.add(name)
                if name in wanted:
                    p=wanted[name];need(m.isfile()and m.size==p['bytes'],'SDK archive role size differs')
                    hs=hashlib.sha256();count=0
                    with t.extractfile(m)as f:
                        while body:=f.read(1024**2):count+=len(body);hs.update(body)
                    need(count==p['bytes']and hs.hexdigest()==p['sha256'],'SDK archive whole role differs');found.add(name)
        need(found==set(wanted),'SDK archive custody role missing')
    archive(wrapper['wholeOutputsArchive'],check)
    return reviews


def source_boundary(archive_pin,archive,compiler_rows,current,execution_commit,expected_roles,*,history_bridge=None,fixed_profile='source430',current_compiler_reuse=False):
    """Root authenticates the complete current manifest and roster independently.

    Archived239 is checked against its exact611 receipt; only compiler69 and
    explicitly admitted current roles are compared with live files by callers.
    """
    need(type(archive_pin)is dict and (archive_pin.get('bytes'),archive_pin.get('sha256'))==(ARCHIVE239_BYTES,ARCHIVE239_SHA),'genuine archived239 receipt required')
    need(type(execution_commit)is str and re.fullmatch('[a-f0-9]{40}',execution_commit)
        and type(expected_roles)is dict and expected_roles and set(expected_roles.values())=={'consumer','verifier'},'independent complete current consumer/verifier roster required')
    need(type(current)is dict and set(current)=={'schema','executionCommit','trackedSourceClean','rows'}
        and current['schema']=='original7-current-source/v1'and current['executionCommit']==execution_commit
        and current['trackedSourceClean']is True,'authenticated current clean execution manifest required')
    limit=fixed_current_role_limit(expected_roles,history_bridge=history_bridge,fixed_profile=fixed_profile,current_compiler_reuse=current_compiler_reuse)
    rows=current['rows'];need(type(rows)is list and 0<len(rows)<=limit,'bounded current role rows required')
    for r in rows:
        need(type(r)is dict and set(r)=={'path','bytes','sha256','mode','role'}and type(r['bytes'])is int and 0<=r['bytes']<=4*1024**2
            and type(r['sha256'])is str and re.fullmatch('[a-f0-9]{64}',r['sha256'])and type(r['mode'])is int and r['mode']in (0o644,0o755),'whole current Source row required');relative(r['path'])
    need(len({r['path']for r in rows})==len(rows)and {r['path']:r['role']for r in rows}==expected_roles,'complete current consumer/verifier roster differs')
    triples=[{k:r[k]for k in ('path','bytes','sha256')}for r in compiler_rows]
    need(len(triples)==69 and len({r['path']for r in triples})==69
        and digest(json.dumps(sorted(triples,key=lambda r:r['path']),sort_keys=True,separators=(',',':')).encode())==SOURCE69,'physical compiler69 Source430 differs')
    archived=[]
    def check(stream):
        with zipfile.ZipFile(stream)as z:
            names=z.namelist();need(len(names)<=12000 and len(names)==len(set(names)),'finite unique receipt namespace')
            need(all(z.getinfo('observations/'+n).file_size<=1024**2 for n in ('inputs-before.json','inputs-after.json')),'archived manifest1MiB cap')
            before=z.read('observations/inputs-before.json');need(before==z.read('observations/inputs-after.json'),'archived manifests differ')
            source=json.loads(before);need(len(source)==239 and len({r['path']for r in source})==239,'complete archived239 required')
            need({n for n in names if n.startswith('observations/source-inputs/')}=={'observations/source-inputs/'+r['path']for r in source},'archived239 namespace differs')
            total=0
            for r in source:
                relative(r['path']);info=z.getinfo('observations/source-inputs/'+r['path']);total+=r['bytes']
                need(stat.S_ISREG(info.external_attr>>16)and info.file_size==r['bytes']<=16*1024**2 and total<=32*1024**2,'bounded ordinary archived Source')
                need(digest(z.read(info))==r['sha256']and r['state'][4]&0o777 in (0o644,0o755),'archived Source body/mode differs');archived.append(r)
            by_path={r['path']:r for r in source}
            need(all(r['path']in by_path and all(r[k]==by_path[r['path']][k]for k in ('bytes','sha256'))for r in triples),'compiler69 must remain equal archived611 Source')
    archive(archive_pin,check)
    return rows,archived


def authenticate_current(root,current,expected_head,*,history_overlay=False,fixed_profile='source430',expected_roles=None,history_bridge=None,current_compiler_reuse=False):
    """Check externally pinned host manifest against the actual clean tracked Git tree."""
    if fixed_profile==PR831_PROFILE:
        limit=fixed_current_role_limit(expected_roles,history_bridge=history_bridge,fixed_profile=fixed_profile,current_compiler_reuse=current_compiler_reuse)
        need(type(current)is dict and type(current.get('rows'))is list
             and len(current['rows'])==limit and len({r['path']for r in current['rows']})==limit
             and {r['path']:r['role']for r in current['rows']}==expected_roles,'pr831 complete current142 manifest required')
    else:need(fixed_profile in ('source430','e08','d2'),'explicit fixed current authentication profile required')
    root=Path(root);need(root.is_absolute()and root.resolve(strict=True)==root,'canonical current Source Root required')
    def git(*args):
        result=subprocess.run(['git','--no-optional-locks','-C',str(root),*args],capture_output=True,timeout=30)
        need(result.returncode==0,'current Source Git authentication failed');return result.stdout
    need(type(expected_head)is str and re.fullmatch('[a-f0-9]{40}',expected_head)
        and current['executionCommit']==expected_head and git('rev-parse','HEAD').decode().strip()==expected_head,'current Source host commit differs')
    if history_overlay:
        # Exactly the existing hydrated historical sidecar; no code or current role is excluded.
        need(not git('diff','--name-only','HEAD','--','.',':(exclude)'+TOOLS+'current_emission_derived_fixtures.json'),
            'current Source changed outside authenticated historical overlay')
    else:need(not git('status','--porcelain','--untracked-files=no'),'current Source host is not the authenticated clean commit')
    for r in current['rows']:
        body=git('show',expected_head+':'+relative(r['path']))
        entry=git('ls-tree',expected_head,'--',r['path']).split(b' ',1)[0]
        need(len(body)==r['bytes']and digest(body)==r['sha256']and entry==('100%03o'%r['mode']).encode(),
            'current Source body/mode differs from authenticated commit')
