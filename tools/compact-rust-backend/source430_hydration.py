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

E08_SOURCE69='e08eca55e8c772d47b15fb8e074dbcd69ed2039bb2178c53ebaa579a2b79a24a'
E08_CAPTURE_HEAD='c179275f58b126d9d67607f18100598e984934e7'
E08_BUILD_HEAD='b5b7835f1db6b23455991e4667a51a3b05a4c730'
E08_SUBJECT_SCHEMA='root-delegated-e08-rust-programs-hydration-policy/v1'
E08_ISSUANCE_SCHEMA='root-e08-current75-delegated-input-issuance/v2'
E08_FIELDS={'fixedProfile','historicalOracleSource69','currentCompilerSource69','semanticBridgeSHA256','oraclePurpose','rawRosterScope'}
# Actual independently accepted local observation Data. These are not native/SDK/proof authority.
E08_CAPTURE_DATA=(12207,'b4fbdcd765deb26f29798671194d27a0d56937081f72448511eeb49414d95c23')
E08_COMPARISON_DATA=(8547,'769e19a0a15ea1ddfb495aeafadaaeec3ac03b71539eb25b485ac4ed54fc7edf')
# Final independent Data only; the then-deferred ledger stays historical.
E08_FORMATTER_DATA=(12436,'ebd07381c8448ea949195c03edefa900fceec0fece5c86dbf565283f39db55ab')
E08_FORMATTER_CLEANUP=(1351,'a1704c4ca06b63a1b2ee10a7ea5cd88e768107cc0fc86fc1b9e16f4145931ce2')
E08_FORMATTER_OUTPUTS={
 'formatted-copies.tar':(3727360,'76be442a363531ef2269a07e03048b67144f83ad69d536913f7bfb71fb05dfe5'),
 'raw-copies.json':(11703,'9a3ae1a4662b241139664ff68ced4347ae58367f9918ad318535cf73a2f1a644'),
 'formatted-copies.json':(11701,'ec6d3426c0995d641f4eed01ae00c0554a52315bc310c118449c8e37e08d2914'),
 'full75rows.json':(299482,'e556d95828515a13526978113ef216525884e5549d26cc1c9d038b323bc31087'),
 'all75-log-closure-matrix.json':(173911,'18e9f83f3466fdd001e4d6efef354c37230bf6a274e9298eea1267e570305a0c')}
E08_HISTORICAL_SUBJECT={'path': '.github/source430-fixture/delegation.json', 'bytes': 8374, 'sha256': '14015b93e9941eb9c5e29d91a3dc4a482d98e2d9c20740a33db2edc3ed5e27a8'}

D2_SOURCE69='d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f'
D2_CAPTURE_HEAD='96ecb9ae2fda55f18663f5a6c448c16661516e8a'
D2_SUBJECT_SCHEMA='root-delegated-d2-rust-programs-hydration-policy/v1'
D2_ISSUANCE_SCHEMA='root-d2-current75-delegated-input-issuance/v2'
D2_FIELDS=E08_FIELDS|{'predecessorCompilerSource69'}
# Remains fail closed until the complete actual independent Data is accepted.
D2_DATA_REVIEW=(4383,'ee1d38ee2e398e788e340704bb62cf4fcd391bea0e02887089ce9e42d18b7c87')
D2_PREDECESSOR={
 'subject':{'path':'.github/e08-fixture/delegation.json','bytes':46084,'sha256':'1c9b2713f2ef1758b1d470a466714033c7f851a3463683ac70e6e5c8950186ae'},
 'signature':{'path':'.github/e08-fixture/delegation.json.asc','bytes':870,'sha256':'459032beb89ed644a93dba1e18ee4f8276817f3352e36b31c7b6b7f98f7db187'},
}

D2_PREDECESSOR_ROLES={r['path']:'verifier'for r in D2_PREDECESSOR.values()}


# Fixed PR831 successor: accepted RAW observations are separate from pending formats.
PR831_PROFILE='pr831-cohort-v1'
PR831_SOURCE69='352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc'
PR831_CAPTURE_HEAD='448f75b2b816db9557e029147afad21dc79877ae'
PR831_CAPTURE_TREE='95c8c9533ba757fb6cc84e2e4b9bbfef0b0ab715'
PR831_SUBJECT_SCHEMA='root-delegated-pr831-cohort-rust-programs-hydration-policy/v1'
PR831_ISSUANCE_SCHEMA='root-pr831-cohort-current75-delegated-input-issuance/v2'
PR831_RAW_DATA_REVIEW=(12646,'be763253574e853ebfa03c1dd0fb35196a07ebe04b5f386e7d1216130c7ed1fd')
# Independently accepted fresh75 formatter/final-validator Data; no native/proof authority.
PR831_FORMATTER_DATA_REVIEW=(10313,'9b9ce1294fda081ea301c43152a56e29d7ab2d9ec28d8d2f1c34fc47fe2a1794')
PR831_PREDECESSOR={
 'subject':{'path':'.github/d2-fixture/delegation.json','bytes':15997,'sha256':'d628221e27ed9ced4b66a4a399bc18f34667767cbd0a831f86c947305fa368e9'},
 'signature':{'path':'.github/d2-fixture/delegation.json.asc','bytes':870,'sha256':'237cffc37f954f63f87a4d4da28942c90cb6155c255b3ce652a4264bef2e405f'},
}
PR831_PREDECESSOR_ROLES={r['path']:'verifier'for r in PR831_PREDECESSOR.values()}

CURRENT_SOURCE69='8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c'
CURRENT_REUSE_ISSUANCE_SCHEMA='root-pr831-current-compiler-reuse-issuance/v1'
CURRENT_REUSE_POLICY_SCHEMA='root-pr831-current-compiler-reuse-input-policy/v1'
CURRENT_REUSE_CALLER_SCHEMA='root-delegated-pr831-current-compiler-reuse-caller-receipt/v1'
CURRENT_REUSE_FIELDS=D2_FIELDS|{'currentCompilerReuseSHA256'}
CURRENT_REUSE_PINS={
 'baseTable':dict(path=v2.TOOLS+'tests/current-readable-raw-v1/manifest.json',bytes=453184,sha256='eafdcd207786236179f27a4f51e6778ed341ef16e8163e10d9b07d8f0665c222',mode='100644'),
 'currentTable':dict(path=v2.TOOLS+'tests/current-readable-raw-v2/manifest.json',bytes=1501,sha256='9786b595e1372e9606d3febfb044c1a5626785842ba212e201199ce49a42662b',mode='100644'),
 'captureData':dict(path=v2.TOOLS+'tests/current-readable-raw-v2/capture-data.json',bytes=2188,sha256='a89cb6600e9d270cf2c47b3432c7f83b67ae1d8c930b3752d936711128d473f9',mode='100644'),
 'dataReview':dict(path=v2.TOOLS+'tests/current-readable-raw-v2/data-review.json',bytes=1040,sha256='b19a3267e0acdf1221b06463e2657f5a7fc84f2d7a22f722d026e7c092fb4aa1',mode='100644')}

def current_compiler_reuse_contract(value):
    expected=dict(schema='compact-pr831-compiler-reuse/v1',purpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',
        previousSource69=PR831_SOURCE69,currentSource69=CURRENT_SOURCE69,**CURRENT_REUSE_PINS)
    need(type(value)is dict and value==expected,'exact current compiler RAW reuse clause required')
    return dict(currentCompilerReuseSHA256=digest(canonical(value)))

def compiler_reuse_pins():
    return [{k:p[k]for k in ('path','bytes','sha256')}for p in CURRENT_REUSE_PINS.values()]

def check_compiler_reuse_inputs(value,bodies):
    current_compiler_reuse_contract(value)
    pins=compiler_reuse_pins();need(type(bodies)is dict and set(bodies)=={p['path']for p in pins},'complete four physical compiler reuse premises required')
    for p in pins:body(p,bodies[p['path']])
    base=decode(bodies[CURRENT_REUSE_PINS['baseTable']['path']]);wrapper=decode(bodies[CURRENT_REUSE_PINS['currentTable']['path']])
    capture=decode(bodies[CURRENT_REUSE_PINS['captureData']['path']]);review=decode(bodies[CURRENT_REUSE_PINS['dataReview']['path']])
    need(base['captureContext']['measuredSource69SHA256']==PR831_SOURCE69
         and wrapper['baseTable']==CURRENT_REUSE_PINS['baseTable']and wrapper['dataReview']==CURRENT_REUSE_PINS['dataReview']
         and review['captureData']==CURRENT_REUSE_PINS['captureData'],'historical/current RAW premise roles differ')
    need(capture['oldSource69']==review['oldSource69']==PR831_SOURCE69
         and capture['newSource69']==review['newSource69']==CURRENT_SOURCE69
         and capture['originalDescriptorRows']==364 and capture['allOriginalDescriptorOutcomesUnchanged']is True,
         'accepted complete ordinary RAW context Data required')
    need(all(report[k]is False for report in (capture,review)for k in ('qualified','source69Issued','formatterReuseApproved','NixPackageRecipe','SDKProofNativeX86Admission','publicEntryPointRealTwoContractHoldsReleased')),
         'RAW compiler reuse grants no broader qualification')
    return current_compiler_reuse_contract(value)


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


def require_fixed_profile(value):
    need(type(value)is str and value in ('source430','e08','d2',PR831_PROFILE),'explicit fixed Source430/e08/d2/pr831 profile required')
    return value

def e08_current_source(native,context):
    """Current import identity is independent of historical Source430/archive239."""
    v2.current_context(context,context.get('source_sha')if type(context)is dict else None)
    need(type(native)is dict and native.get('schema')=='compact-current-emission-nix-forwarder-reproduction/v2'
         and native.get('compilerBuildCommit')==context['source_sha'],'e08 requires genuine same-run native Source-v2')
    rows=native.get('compilerSource')
    need(type(rows)is list and len(rows)==69 and all(type(r)is dict and set(r)=={'path','bytes','sha256'}for r in rows)
         and len({r['path']for r in rows})==69,'e08 exact current compiler69 rows required')
    need(digest(canonical(sorted(rows,key=lambda r:r['path'])))==E08_SOURCE69,'e08 current compiler69 differs')
    return rows

def e08_inline_report(value,expected):
    need(type(value)is dict and set(value)=={'bytes','sha256','utf8'}and type(value['utf8'])is str,'exact inline review bytes required')
    raw=value['utf8'].encode('utf-8')
    need((value['bytes'],value['sha256'])==expected and len(raw)==value['bytes']and digest(raw)==value['sha256'],
         'e08 fixed whole review body differs')
    return decode(raw)

def e08_formatter_contract(value,cleanup_value):
    """Authenticate final actual Data and later Root cleanup, not formatter execution."""
    need(E08_FORMATTER_DATA is not None,'UNARMED e08: actual independently accepted formatter Data is NULL')
    formatted=e08_inline_report(value,E08_FORMATTER_DATA)
    need(formatted['schema']=='independent-current75-e08-format75-data-review/v1'
         and formatted['verdict']=='ACCEPT_LOCAL_CURRENT75_E08_FORMAT75_DATA_ONLY'and formatted['findings']==[]
         and formatted['sourceHead']==E08_CAPTURE_HEAD and formatted['source69']==E08_SOURCE69
         and formatted['compilerBuildSourceHead']==E08_BUILD_HEAD and formatted['commands']==75
         and formatted['formattedMatchesHistorical']==75 and formatted['all75FormattedMatchesHistorical']is True,
         'e08 actual formatter Source/complete75 joins differ')
    need(all(formatted[k]is False for k in ('qualified','nativeCapture','source69Issued','compilerExecuted',
         'CargoExecuted','SDKRuntimeOrProofCredit','registered')),'e08 formatter scope must remain observational')
    checks=formatted['checks']
    need(type(checks)is dict and all(checks.get(k)is True for k in ('formattedArchiveHash','exact75RawFormattedNamespace',
         'all75WholeBodiesMatchHistorical','all75RawInputsExactAndOtherStageGuardsEnforced','all75LogClosuresPerCaseCaps',
         'outerExitClosureRSSLogsCaps','global600AndLiveDiskPolicy','retainedProjectEvidence128MiBCaps'))
         and all(v is True for v in checks.values()),'e08 formatter whole bodies/raw75/log closure/caps differ')
    need(formatted['counts']==dict(rawFiles=75,formattedFiles=75,historicalMatches=75,formatLogs=150,
         versionLogs=2,outerLogs=2,inheritedProtectedPrograms=67)and formatted['version']['closureConfirmed']is True,
         'e08 formatter exact75/version closure counts differ')
    for name,pin in E08_FORMATTER_OUTPUTS.items():
        rows=[p for p in formatted['principalPins']if type(p)is dict and type(p.get('path'))is str and p['path'].endswith('/'+name)]
        need(len(rows)==1 and (rows[0].get('bytes'),rows[0].get('sha256'))==pin,'e08 formatter retained whole role differs: '+name)
    inherited=formatted['inheritedComparison']
    need((inherited['review']['bytes'],inherited['review']['sha256'])==E08_COMPARISON_DATA
         and inherited['Programs67WholeEqualAndRawIRSourcePositionsUnchanged']is True,'e08 formatter inherited comparison differs')
    cleanup=e08_inline_report(cleanup_value,E08_FORMATTER_CLEANUP)
    need(cleanup['status']=='COMPLETE'and cleanup['acceptedDataSHA256']==E08_FORMATTER_DATA[1]
         and cleanup['absent']is True and cleanup['ledgerDone']=='[]\n'
         and cleanup['formattedArchiveSHA256']==E08_FORMATTER_OUTPUTS['formatted-copies.tar'][1]
         and all(cleanup[k]is True for k in ('all75ClosuresAndOuterClosureConfirmed','noOpenFiles','noSourceReceiptsSharedResourcesRemoved')),
         'e08 formatter actual later cleanup/closure differs')
    return formatted

def e08_bridge_contract(bridge):
    """Typed fixed observations only; external Root signature remains mandatory."""
    need(type(bridge)is dict and set(bridge)=={'profile','purpose','historicalOracleSource69','currentCompilerSource69',
         'captureData','comparisonData','formatter','formatterCleanup'},'explicit finite e08 bridge required')
    need(bridge['profile']=='e08'and bridge['purpose']=='RUST_PROGRAMS_BYTE_EQUALITY_ONLY'
         and bridge['historicalOracleSource69']==v2.SOURCE69 and bridge['currentCompilerSource69']==E08_SOURCE69,
         'e08 bridge profile/source/purpose differs')
    capture=e08_inline_report(bridge['captureData'],E08_CAPTURE_DATA)
    comparison=e08_inline_report(bridge['comparisonData'],E08_COMPARISON_DATA)
    need(capture['verdict']=='ACCEPT_LOCAL_CURRENT75_ABC150_OBSERVATION_CUSTODY_ONLY'
         and capture['sourceHead']==E08_CAPTURE_HEAD and capture['source69']==E08_SOURCE69
         and capture['compilerBuildSourceHead']==E08_BUILD_HEAD and capture['commands']==150 and capture['cases']==75,
         'e08 actual capture observation joins differ')
    need(comparison['verdict']=='ACCEPT_COMPLETE_OLD430_TO_E08_COMPARISON_DATA_ONLY'
         and comparison['sourceHead']==E08_CAPTURE_HEAD and comparison['source69']==E08_SOURCE69
         and comparison['counts']['outputFilePairs']==10580 and comparison['counts']['changedOutputFiles']==375
         and comparison['counts']['Programs']==67 and all(v is True for v in comparison['checks'].values()),
         'e08 actual full comparison observations differ')
    e08_formatter_contract(bridge['formatter'],bridge['formatterCleanup'])
    return dict(fixedProfile='e08',historicalOracleSource69=v2.SOURCE69,currentCompilerSource69=E08_SOURCE69,
        semanticBridgeSHA256=digest(canonical(bridge)),oraclePurpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',
        rawRosterScope='HISTORICAL_SOURCE430_ORACLE_NOT_CURRENT_METADATA')

def d2_current_source(native,context):
    v2.current_context(context,context.get('source_sha')if type(context)is dict else None)
    need(type(native)is dict and native.get('schema')=='compact-current-emission-nix-forwarder-reproduction/v2'
         and native.get('compilerBuildCommit')==context['source_sha'],'d2 requires genuine same-run native Source-v2')
    rows=native.get('compilerSource')
    need(type(rows)is list and len(rows)==69 and all(type(r)is dict and set(r)=={'path','bytes','sha256'}for r in rows)
         and len({r['path']for r in rows})==69,'d2 exact current compiler69 rows required')
    need(digest(canonical(sorted(rows,key=lambda r:r['path'])))==D2_SOURCE69,'d2 current compiler69 differs')
    return rows

def d2_predecessor(bodies,historical_roles):
    need(type(bodies)is dict and historical_roles==D2_PREDECESSOR_ROLES,'d2 separate fixed historical verifier roles required')
    for value in D2_PREDECESSOR.values():
        need(value['path']in bodies and historical_roles.get(value['path'])=='verifier','d2 predecessor outside verifier roles or absent')
        body(value,bodies[value['path']],65536)
    raw=bodies[D2_PREDECESSOR['subject']['path']]
    archived_roles=dict(historical_roles);archived_roles[decode(raw)['inputs']['expectedRoles']['path']]='verifier'
    old=delegation_subject(raw,archived_roles,fixed_profile='e08')
    e08_bridge_contract(old['semanticBridge'])
    return old

def d2_bridge_contract(bridge):
    need(D2_DATA_REVIEW is not None,'UNARMED d2: actual independently accepted Data is NULL')
    need(type(bridge)is dict and set(bridge)=={'profile','purpose','historicalOracleSource69',
         'predecessorCompilerSource69','currentCompilerSource69','dataReview'},'explicit finite d2 bridge required')
    need(bridge['profile']=='d2'and bridge['purpose']=='RUST_PROGRAMS_BYTE_EQUALITY_ONLY'
         and bridge['historicalOracleSource69']==v2.SOURCE69 and bridge['predecessorCompilerSource69']==E08_SOURCE69
         and bridge['currentCompilerSource69']==D2_SOURCE69,'d2 bridge profile/source/purpose differs')
    review=e08_inline_report(bridge['dataReview'],D2_DATA_REVIEW)
    need(review['schema']=='independent-current75-d2-capture-comparison-data-review/v1'
         and review['verdict']=='ACCEPT_NO_BLOCKING_FINDINGS'and review['findings']==[],
         'd2 actual independent Data acceptance required')
    facts=review['bridgeData']
    need(facts['sourceHead']==D2_CAPTURE_HEAD and facts['currentSource69']==D2_SOURCE69
         and facts['predecessorSource69']==E08_SOURCE69,'d2 actual Data source identity differs')
    need({k:facts[k]for k in ('commands','zeroExit','cases','outputFilePairs','Programs')}==
         dict(commands=150,zeroExit=150,cases=75,outputFilePairs=10580,Programs=67),
         'd2 complete150/75/10580/67 Data required')
    keys=('wholeOutputNamespaceModes','onlyCurrentVersionAndRootContextMetadataDiffer','all75RawRustEqual',
          'all67ProgramsEqual','sourcePrePostEqual','softwarePrePostEqual')
    need(all(facts[k]is True for k in keys)and facts['actualRootContextMetadataChanges']==0,
         'd2 whole Rust/Programs/metadata/namespace/source/software equality differs')
    f=facts['formatterReuse']
    need(set(f)=={'oldDataSHA256','oldCleanupSHA256','raw75WholeEqual','retainedFormatted75WholeEqualHistorical',
         'toolConfigArgvDependencyLawSame','newFormatterExecuted','platform'}
         and f['oldDataSHA256']==E08_FORMATTER_DATA[1]and f['oldCleanupSHA256']==E08_FORMATTER_CLEANUP[1]
         and f['newFormatterExecuted']is False and all(f[k]is True for k in ('raw75WholeEqual',
         'retainedFormatted75WholeEqualHistorical','toolConfigArgvDependencyLawSame'))
         and f['platform']=='historical Darwin arm64 Rustfmt1.99 only; no new native Linux formatter grant',
         'd2 historical formatter reuse differs')
    need(all(review[k]is False for k in ('qualified','nativeCapture','source69Issued','SDKRuntimeOrProofExecuted',
         'newFormatterExecuted')),'d2 Data must remain observational')
    need(review['metadata']['actualOutputNormalizationPerformed']is False
         and review['metadata']['wholeBothManifestBodiesChecked']is True,'d2 actual metadata must not be normalized')
    return dict(fixedProfile='d2',historicalOracleSource69=v2.SOURCE69,predecessorCompilerSource69=E08_SOURCE69,
        currentCompilerSource69=D2_SOURCE69,semanticBridgeSHA256=digest(canonical(bridge)),
        oraclePurpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',rawRosterScope='HISTORICAL_SOURCE430_ORACLE_NOT_CURRENT_METADATA')

def require_profile_data(profile):
    if profile==PR831_PROFILE:
        need(PR831_FORMATTER_DATA_REVIEW is not None,'UNARMED pr831: actual independently accepted format75 Data is NULL')


def pr831_current_source(native,context,*,current_compiler_reuse=None):
    v2.current_context(context,context.get('source_sha')if type(context)is dict else None)
    need(type(native)is dict and native.get('schema')=='compact-current-emission-nix-forwarder-reproduction/v2'
         and native.get('compilerBuildCommit')==context['source_sha'],'pr831 requires genuine same-run native Source-v2')
    rows=native.get('compilerSource')
    need(type(rows)is list and len(rows)==69 and all(type(r)is dict and set(r)=={'path','bytes','sha256'}for r in rows)
         and len({r['path']for r in rows})==69,'pr831 exact current compiler69 rows required')
    expected=PR831_SOURCE69
    if current_compiler_reuse is not None:
        current_compiler_reuse_contract(current_compiler_reuse);expected=CURRENT_SOURCE69
    need(digest(canonical(sorted(rows,key=lambda r:r['path'])))==expected,'pr831 current compiler69 differs')
    return rows


def pr831_raw_contract(value):
    review=e08_inline_report(value,PR831_RAW_DATA_REVIEW)
    need(review['schema']=='independent-scoped-actual-raw-data-review/v1'
         and review['verdict']=='ACCEPT_EXACT_448_ABC150_RAW_DATA_ONLY_WITH_FAILED_BATCH_RETAINED'
         and review['findings']==[] and review['head']==PR831_CAPTURE_HEAD and review['tree']==PR831_CAPTURE_TREE
         and review['rawOnly']is True and review['originalBatchStatus']=='FAILED_RETAINED'
         and review['originalBatchFailurePreserved']is True,'pr831 accepted raw-only Data differs')
    raw=review['actualSourceSoftwareCommandsRetention'];namespace=review['wholeHistoricalNamespaceAndContext']
    need(raw['status']=='PASS_RAW_ONLY' and raw['source69MeasuredNotIssued']==PR831_SOURCE69
         and {k:raw[k]for k in ('compilerCommands','preValidators','postInputValidators','wholeNamespaceFiles','formattedCases')}
         ==dict(compilerCommands=150,preValidators=75,postInputValidators=75,wholeNamespaceFiles=10580,formattedCases=0),
         'pr831 actual150/raw namespace census differs')
    need(namespace['oldAndCurrentFiles']==10580 and namespace['siblingLockFiles']==75
         and namespace['siblingLocksIdenticalEmptyMode100644']is True and namespace['changedWholeBodies']==450
         and namespace['SDKsWithExactlySixExpectedWholeBodyChanges']==75 and namespace['unrelatedChangedBodies']==0
         and namespace['IRPairsEqual']==75 and namespace['formatterExecuted']is False
         and namespace['changedPathsPerSDK']==['compiler/contract-manifest.json','compiler/rust-compatibility.json',
             'contract/Cargo.toml','contract/runtime-rs/Cargo.toml','contract/runtime-rs/compatibility.json',
             'contract/runtime-rs/src/secp256r1_recovery.rs'],'pr831 exact reviewed whole-body delta differs')
    need(review['grants']['format75']is False and review['grants']['finalProgram67Assertions']is False
         and review['grants']['semanticBridge']is False,'raw observations cannot become formatter/bridge authority')
    return review


def pr831_bridge_contract(value):
    require_profile_data(PR831_PROFILE)
    need(type(value)is dict and set(value)=={'profile','purpose','historicalOracleSource69',
         'predecessorCompilerSource69','currentCompilerSource69','rawDataReview','formatterDataReview'},
         'explicit finite pr831 bridge required')
    need(value['profile']==PR831_PROFILE and value['purpose']=='RUST_PROGRAMS_BYTE_EQUALITY_ONLY'
         and value['historicalOracleSource69']==v2.SOURCE69 and value['predecessorCompilerSource69']==D2_SOURCE69
         and value['currentCompilerSource69']==PR831_SOURCE69,'pr831 bridge source/profile/purpose differs')
    pr831_raw_contract(value['rawDataReview'])
    # The eventual independent formatter join must explicitly retain fresh execution.
    review=e08_inline_report(value['formatterDataReview'],PR831_FORMATTER_DATA_REVIEW)
    need(review['schema']=='independent-scoped-actual-format-data-review/v1' and review['findings']==[]
         and review['verdict']=='ACCEPT_EXACT_448_DARWIN_RAW150_FORMAT75_DATA_ONLY'
         and review['head']==PR831_CAPTURE_HEAD and review['tree']==PR831_CAPTURE_TREE
         and review['rawReviewSHA256']==PR831_RAW_DATA_REVIEW[1] and review['originalV2BatchStillFailed']is True,
         'pr831 actual independent format75 review differs')
    facts=review['actual']
    need(facts['status']=='PASS_SCOPED_ACTUAL_FORMAT75_COMPOSED_WITH_ACCEPTED_RAW150'
         and facts['head']==PR831_CAPTURE_HEAD and facts['tree']==PR831_CAPTURE_TREE
         and {k:facts[k]for k in ('commands','compilerAndNixCommands','formats','originalFinalValidators',
                                 'originalProgramBodies','rawNamespaceFiles','rawSiblingLocks')}
         ==dict(commands=153,compilerAndNixCommands=0,formats=75,originalFinalValidators=75,
                 originalProgramBodies=67,rawNamespaceFiles=10580,rawSiblingLocks=75)
         and facts['counts']['formattedLibraries']==75 and facts['counts']['Programs']==67
         and facts['rawFailureUnchanged']is True and facts['fullSourceRawSoftwareCustodyJoined']is True,
         'pr831 fresh75 formatter/final-validator/custody predicates differ')
    need(facts['formatter']==dict(path='/Users/ysh/.rustup/toolchains/1.99.0-aarch64-apple-darwin/bin/rustfmt',
         bytes=4473176,sha256='5f552ee4d89172baa898b816c56dd5448f4060436d979ba8690d6007833996dd'),
         'pr831 actual Darwin formatter body differs')
    grants=review['grants']
    need(grants['DarwinRaw150Format75Data']is True and grants['finalOriginalRust75Program67Comparisons']is True
         and all(value is False for key,value in grants.items()if key not in
                 ('DarwinRaw150Format75Data','finalOriginalRust75Program67Comparisons')),
         'pr831 formatter Data remains observational')
    return dict(fixedProfile=PR831_PROFILE,historicalOracleSource69=v2.SOURCE69,
        predecessorCompilerSource69=D2_SOURCE69,currentCompilerSource69=PR831_SOURCE69,
        semanticBridgeSHA256=digest(canonical(value)),oraclePurpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',
        rawRosterScope='HISTORICAL_SOURCE430_ORACLE_NOT_CURRENT_METADATA')


def pr831_attestation(subject):
    result=pr831_bridge_contract(subject['semanticBridge'])
    if 'currentCompilerReuse'in subject:
        result.update(current_compiler_reuse_contract(subject['currentCompilerReuse']),
            predecessorCompilerSource69=PR831_SOURCE69,currentCompilerSource69=CURRENT_SOURCE69)
    return result

def pr831_policy_schema(subject):
    return CURRENT_REUSE_POLICY_SCHEMA if 'currentCompilerReuse'in subject else 'root-pr831-cohort-current75-input-policy/v1'


def pr831_predecessor(bodies,historical_roles):
    need(type(bodies)is dict and historical_roles==PR831_PREDECESSOR_ROLES,'pr831 separate fixed predecessor verifier roles required')
    for value in PR831_PREDECESSOR.values():
        need(value['path']in bodies and historical_roles.get(value['path'])=='verifier','pr831 predecessor absent/outside verifier roles')
        body(value,bodies[value['path']],65536)
    raw=bodies[PR831_PREDECESSOR['subject']['path']]
    archived_roles=dict(historical_roles);archived_roles[decode(raw)['inputs']['expectedRoles']['path']]='verifier'
    import current_emission_history_bridge as bridge
    archived_roles.update({p['path']:'verifier'for p in bridge.AUTHORITY_PINS})
    old=delegation_subject(raw,archived_roles,fixed_profile='d2',history_bridge=True)
    d2_bridge_contract(old['semanticBridge'])
    return old


def provenance_pins(issuance,*,fixed_profile='source430'):
    profile=require_fixed_profile(fixed_profile);require_profile_data(profile)
    current=profile==PR831_PROFILE and type(issuance)is dict and 'currentCompilerReuseSHA256'in issuance
    need(type(issuance)is dict and set(issuance)==(ISSUANCE_FIELDS|CURRENT_REUSE_FIELDS if current else ISSUANCE_FIELDS|D2_FIELDS if profile in ('d2',PR831_PROFILE)else ISSUANCE_FIELDS|E08_FIELDS if profile=='e08'else ISSUANCE_FIELDS)
         and issuance['schema']==(CURRENT_REUSE_ISSUANCE_SCHEMA if current else PR831_ISSUANCE_SCHEMA if profile==PR831_PROFILE else D2_ISSUANCE_SCHEMA if profile=='d2'else E08_ISSUANCE_SCHEMA if profile=='e08'else ISSUANCE_SCHEMA)
         and issuance['signaturePurpose']=='ROOT_DELEGATION'and issuance['key']==KEY
         and issuance['qualifiedFor']==QUALIFIED and issuance['notQualifiedFor']==EXCLUDED,'typed delegated issuance only')
    subject=whole(issuance['signedSubject']);original=whole(issuance['delegationSignature']);copied=whole(issuance['signature'])
    need(not subject['path'].startswith(PREFIX)and original['path']==subject['path']+'.asc'
         and copied['path']==FUTURE[4]and subject['path']!=KEY['path'],'distinct real signed subject and copied signature roles')
    return [subject,original,copied,{k:KEY[k]for k in ('path','bytes','sha256')},*(PR831_PREDECESSOR.values()if profile==PR831_PROFILE else D2_PREDECESSOR.values()if profile=='d2'else()),*(compiler_reuse_pins()if current else [])]

def delegation_subject(raw,expected_roles,*,fixed_profile='source430',history_bridge=False):
    profile=require_fixed_profile(fixed_profile);require_profile_data(profile)
    need(len(raw)<=65536,'delegation64KiB bound');subject=decode(raw)
    current=profile==PR831_PROFILE and 'currentCompilerReuse'in subject
    fields=SUBJECT_FIELDS|{'semanticBridge','historicalSignedSubject','predecessor'}if profile in ('d2',PR831_PROFILE)else SUBJECT_FIELDS|{'semanticBridge','historicalSignedSubject'}if profile=='e08'else SUBJECT_FIELDS
    if current:fields=fields|{'currentCompilerReuse'}
    if history_bridge:
        import current_emission_history_bridge as bridge
        need(profile in ('d2',PR831_PROFILE),'history bridge requires fixed d2/pr831 profile');fields=fields|{'historyBridge'}
        need(subject.get('historyBridge')==bridge.activation(),'signed fixed history authority differs')
        need(all(expected_roles.get(p['path'])=='verifier'for p in bridge.AUTHORITY_PINS),'history authorities must be explicit current verifier roles')
    if 'currentReadableRust75' in subject:
        import current_emission_history_bridge as bridge
        need(profile in ('d2',PR831_PROFILE) and history_bridge and subject['currentReadableRust75']==bridge.readable75_contract(),'explicit current D2 readable75 contract required')
        fields=fields|{'currentReadableRust75'}
    need(type(subject)is dict and set(subject)==fields
         and subject['schema']==(PR831_SUBJECT_SCHEMA if profile==PR831_PROFILE else D2_SUBJECT_SCHEMA if profile=='d2'else E08_SUBJECT_SCHEMA if profile=='e08'else SUBJECT_SCHEMA)
         and subject['purpose']=='CURRENT75_BYTE_EQUALITY_INPUTS_HYDRATION_ONLY'
         and subject['qualifiedFor']==QUALIFIED and subject['notQualifiedFor']==EXCLUDED
         and subject['authorizedActions']==['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS']
         and subject['source69SHA256']==v2.SOURCE69 and subject['key']==KEY
         and subject['repository']=='betsudo/compact','delegation scope/key differs')
    if profile==PR831_PROFILE:
        need(history_bridge and 'currentReadableRust75'in subject and subject['historicalSignedSubject']==E08_HISTORICAL_SUBJECT and subject['predecessor']==PR831_PREDECESSOR,'pr831 fixed predecessor/history differs')
        pr831_attestation(subject)
        v2.fixed_current_role_limit(expected_roles,history_bridge=subject['historyBridge'],fixed_profile=profile,current_compiler_reuse=current)
        if current:need(all(expected_roles.get(p['path'])=='verifier'for p in compiler_reuse_pins()),'compiler reuse premises must be verifier roles')
    if profile=='d2':
        need(subject['historicalSignedSubject']==E08_HISTORICAL_SUBJECT and subject['predecessor']==D2_PREDECESSOR,'d2 fixed predecessor differs')
        d2_bridge_contract(subject['semanticBridge'])
    if profile=='e08':
        need(subject['historicalSignedSubject']==E08_HISTORICAL_SUBJECT,'historical signed subject identity differs')
        e08_bridge_contract(subject['semanticBridge'])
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

def check_delegated_issuance(issuance,*,policy_sha,raw_roster_sha,rust75_sha,expected_roles,bodies,fixed_profile='source430',history_bridge=False):
    profile=require_fixed_profile(fixed_profile);require_profile_data(profile)
    pins=provenance_pins(issuance,fixed_profile=profile)
    need((issuance['policySHA256'],issuance['source69'],issuance['sourceHead'],issuance['admittedRawRosterSHA256'],issuance['expectedRust75SHA256'])
         ==(policy_sha,v2.SOURCE69,v2.REFERENCE_HEAD,raw_roster_sha,rust75_sha),'existing policy/source/roster/Rust75 joins differ')
    need(type(bodies)is dict and all(p['path']in bodies for p in pins),'missing delegation provenance body')
    for value in pins:body(value,bodies[value['path']],4*1024**2 if value in compiler_reuse_pins()else 65536)
    for value in (pins[0],pins[1],pins[3]):need(expected_roles.get(value['path'])=='verifier','delegation provenance outside declared verifier roles')
    need(bodies[pins[1]['path']]==bodies[pins[2]['path']],'copied bytes are not original delegation signature')
    subject=delegation_subject(bodies[pins[0]['path']],expected_roles,fixed_profile=profile,history_bridge=history_bridge);roster=subject['inputs']['expectedRoles']
    if profile==PR831_PROFILE:
        pr831_predecessor(bodies,PR831_PREDECESSOR_ROLES)
        need({k:issuance[k]for k in (CURRENT_REUSE_FIELDS if 'currentCompilerReuse'in subject else D2_FIELDS)}==pr831_attestation(subject),'pr831 issuance bridge differs')
        if 'currentCompilerReuse'in subject:check_compiler_reuse_inputs(subject['currentCompilerReuse'],{p['path']:bodies[p['path']]for p in compiler_reuse_pins()})
    if profile=='d2':
        d2_predecessor(bodies,D2_PREDECESSOR_ROLES)
        need({k:issuance[k]for k in D2_FIELDS}==d2_bridge_contract(subject['semanticBridge']),'d2 issuance bridge differs')
    if profile=='e08':need({k:issuance[k]for k in E08_FIELDS}==e08_bridge_contract(subject['semanticBridge']),'e08 issuance bridge differs')
    need(roster['path']in bodies,'missing signed role-domain body')
    need(decode(body(roster,bodies[roster['path']],1024**2))==expected_roles,'signed role domain differs')
    return dict(signaturePurpose='ROOT_DELEGATION',subject=subject,cryptographicVerificationPerformed=False,externalRootCallerVerificationRequired=True)

def render_hydration(*,root_identity,history_admission,native_source_v2,current_context,current_sources,
                     expected_roles,archived_capture,static_template,sidecar,capture_index,runtime_wrapper,
                     delegation_policy,delegation_signature,key,fixed_profile='source430',predecessor=None,history_bridge=None,compiler_reuse_inputs=None):
    """Return seven UNQUALIFIED candidate bodies. All authentication is external.

    Body roles are (whole portable pin,bytes); root_identity/context are data and
    history_admission/archived_capture are pins. No files are read or written.
    """
    profile=require_fixed_profile(fixed_profile);require_profile_data(profile)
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
    subject_early=decode(delegation_policy[1]);reuse=subject_early.get('currentCompilerReuse')if profile==PR831_PROFILE else None
    if reuse is not None:check_compiler_reuse_inputs(reuse,compiler_reuse_inputs)
    else:need(compiler_reuse_inputs is None,'unselected compiler reuse inputs')
    if profile==PR831_PROFILE:pr831_current_source(native,current_context,current_compiler_reuse=reuse)
    if profile=='d2':d2_current_source(native,current_context)
    if profile=='e08':e08_current_source(native,current_context)
    template_pin,template=unpack(static_template);side_pin,side=unpack(sidecar);index_pin,index=unpack(capture_index)
    wrapper_pin,wrapper=unpack(runtime_wrapper);current_pin,current=unpack(current_sources);roles_pin,roles=unpack(expected_roles)
    need(type(roles)is dict and roles and set(roles.values())=={'consumer','verifier'},'complete externally authenticated role domain')
    for name in roles:v2.relative(name)
    need(type(current)is dict and set(current)=={'schema','executionCommit','trackedSourceClean','rows'}
         and current['schema']=='original7-current-source/v1'and current['executionCommit']==current_context['source_sha']
         and current['trackedSourceClean']is True and current_pin['path']==FUTURE[5],'current manifest/context role differs')
    limit=v2.MAX_CURRENT_ROLES
    if history_bridge is not None:
        subject_for_roles=delegation_subject(delegation_policy[1],roles,fixed_profile=profile,history_bridge=True)
        limit=v2.fixed_current_role_limit(roles,history_bridge=subject_for_roles['historyBridge'],fixed_profile=profile,current_compiler_reuse=reuse is not None)
    need(type(current['rows'])is list and 0<len(current['rows'])<=limit and len({r['path']for r in current['rows']})==len(current['rows'])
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
    delegation_subject(delegation_policy[1],roles,fixed_profile=profile,history_bridge=history_bridge is not None)
    if profile==PR831_PROFILE:pr831_predecessor(predecessor,PR831_PREDECESSOR_ROLES)
    if profile=='d2':d2_predecessor(predecessor,D2_PREDECESSOR_ROLES)
    attestation=pr831_attestation(subject)if profile==PR831_PROFILE else d2_bridge_contract(subject['semanticBridge'])if profile=='d2'else e08_bridge_contract(subject['semanticBridge'])if profile=='e08'else{}
    current_rows={r['path']:{k:r[k]for k in ('path','bytes','sha256')}for r in current['rows']}
    if reuse is not None:
        full_rows={r['path']:r for r in current['rows']}
        for physical in CURRENT_REUSE_PINS.values():
            row=full_rows[physical['path']]
            need(current_rows.get(physical['path'])=={k:physical[k]for k in ('path','bytes','sha256')}and row['mode']==int(physical['mode'],8)&0o7777 and row['role']=='verifier','physical compiler reuse Source row differs')
    for value in (policy_pin,sig_pin,key_pin,roles_pin):
        need(current_rows.get(value['path'])==value and roles[value['path']]=='verifier','current manifest provenance differs')
    for role,value in [('staticTemplate',template_pin),('sidecar',side_pin),('captureIndex',index_pin),('runtimeWrapper',wrapper_pin),('expectedRoles',roles_pin),('archivedCapture',archived_capture)]:
        need(subject['inputs'][role]==value,'signed static input differs: '+role)
    policy=dict(schema='root-source430-current75-input-policy/v1',source69=v2.SOURCE69,sourceHead=v2.REFERENCE_HEAD,
        qualifiedFor=QUALIFIED,notQualifiedFor=EXCLUDED,captureIndexSHA256=index_pin['sha256'],formatterAuditSHA256=template['formatterAudit']['sha256'],
        originalSevenAuditSHA256=wrapper_pin['sha256'],archivedEvidenceRoles=wrapper['roles'],currentInvocationContext=copy.deepcopy(current_context),
        archivedCapture=archived_capture,currentConsumerSources=current_pin,currentConsumerRolesSHA256=digest(canonical(roles)))
    if profile==PR831_PROFILE:policy.update(schema=pr831_policy_schema(subject),**attestation)
    if profile=='d2':policy.update(schema='root-d2-current75-input-policy/v1',**attestation)
    if history_bridge is not None:
        import current_emission_history_bridge as bridge
        need(profile in ('d2',PR831_PROFILE),'history bridge requires fixed d2/pr831 profile');policy['historyBridge']=bridge.activation()
    if profile=='e08':policy.update(schema='root-e08-current75-input-policy/v1',**attestation)
    bodies={FUTURE[5]:current_sources[1],FUTURE[4]:sig_raw,FUTURE[2]:data(policy)};policy_out=pin(FUTURE[2],bodies[FUTURE[2]])
    issuance=dict(schema=ISSUANCE_SCHEMA,policySHA256=policy_out['sha256'],source69=v2.SOURCE69,sourceHead=v2.REFERENCE_HEAD,
        admittedRawRosterSHA256=digest(canonical(index['freshFiles'])),expectedRust75SHA256=digest(canonical(rust)),
        signaturePurpose='ROOT_DELEGATION',signedSubject=policy_pin,delegationSignature=sig_pin,key=KEY,signature=pin(FUTURE[4],sig_raw),qualifiedFor=QUALIFIED,notQualifiedFor=EXCLUDED)
    if profile==PR831_PROFILE:issuance.update(schema=CURRENT_REUSE_ISSUANCE_SCHEMA if reuse is not None else PR831_ISSUANCE_SCHEMA,**attestation)
    if profile=='d2':issuance.update(schema=D2_ISSUANCE_SCHEMA,**attestation)
    if profile=='e08':issuance.update(schema=E08_ISSUANCE_SCHEMA,**attestation)
    provenance={policy_pin['path']:delegation_policy[1],sig_pin['path']:sig_raw,key_pin['path']:key_raw,roles_pin['path']:expected_roles[1],FUTURE[4]:sig_raw}
    if profile in ('d2',PR831_PROFILE):provenance.update(predecessor)
    if reuse is not None:provenance.update(compiler_reuse_inputs)
    check_delegated_issuance(issuance,policy_sha=policy_out['sha256'],raw_roster_sha=issuance['admittedRawRosterSHA256'],rust75_sha=issuance['expectedRust75SHA256'],expected_roles=roles,bodies=provenance,fixed_profile=profile,history_bridge=history_bridge is not None)
    bodies[FUTURE[3]]=data(issuance);q=dict(originalSeven=wrapper_pin,nativeSourceV2=native_pin,rootPolicy=policy_out,issuance=pin(FUTURE[3],bodies[FUTURE[3]]))
    admission=copy.deepcopy(template);admission.update(rootIdentity=list(root_identity),historyAdmission=history_admission,qualification=q)
    if profile==PR831_PROFILE:admission.update(schema='compact-current-emission-pr831-cohort-corpus/v1',fixedProfile=PR831_PROFILE)
    if profile=='d2':admission.update(schema='compact-current-emission-d2-corpus/v1',fixedProfile='d2')
    if profile=='e08':admission.update(schema='compact-current-emission-e08-corpus/v1',fixedProfile='e08')
    bodies[FUTURE[0]]=data(admission);bodies[FUTURE[1]]=data(dict(schema=('compact-current-emission-pr831-cohort-reproduction/v1'if profile==PR831_PROFILE else'compact-current-emission-d2-reproduction/v1'if profile=='d2'else'compact-current-emission-e08-reproduction/v1'if profile=='e08'else'compact-current-emission-source430-reproduction/v1'),admissionSHA256=digest(bodies[FUTURE[0]]),historyReproduction=native_pin,context=current_context))
    bodies[FUTURE[6]]=data(dict(schema=('pr831-cohort-explicit-v2-input-map/v1'if profile==PR831_PROFILE else'd2-explicit-v2-input-map/v1'if profile=='d2'else'e08-explicit-v2-input-map/v1'if profile=='e08'else'source430-explicit-v2-input-map/v1'),current_sources=current_pin,expected_roles=roles,archived_capture=archived_capture,qualification_pins=q))
    if history_bridge is not None:bodies[FUTURE[6]]=data(bridge.wrap_input_map(decode(bodies[FUTURE[6]]),history_bridge,fixed_profile=profile))
    need(set(bodies)==set(FUTURE),'exactly seven output bodies')
    need(len(bodies[FUTURE[6]])<=1024**2 and all(len(raw)<=4*1024**2 for raw in bodies.values()),'reader map/metadata output bounds')
    pins={name:pin(name,raw)for name,raw in bodies.items()}
    result=dict(status='UNQUALIFIED_CANDIDATE_BYTES_ONLY',bodies=bodies,pins=pins,qualification_pins=q,authority_map=pins[FUTURE[6]],
                current_sources=current_pin,expected_roles=roles,cryptographicVerificationPerformed=False)
    if profile in ('e08','d2',PR831_PROFILE):result['profileAttestation']=attestation
    return copy.deepcopy(result)
