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
"""Finite pure d2 controls; synthetic repins never grant actual Data authority."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest import mock
import source430_hydration as h

class D2BridgeControls(unittest.TestCase):
    def historical_d2_rows(self,repo):
        # Fixed retained D2 input; live current.json belongs to the PR831 source domain.
        raw=(repo/'tools/compact-rust-backend/tests/d2-historical-source69.json').read_bytes()
        self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(12788,'20be92f37ec8d300ac1e0685e85b73093f1df2c1389d430c1f894a22bec3f563'))
        rows=json.loads(raw)['source69']
        self.assertEqual(len(rows),69)
        self.assertTrue(all(set(row)=={'path','bytes','sha256','mode'}and row['mode']in (0o644,0o755)for row in rows))
        native=[{key:row[key]for key in ('path','bytes','sha256')}for row in rows]
        self.assertEqual(hashlib.sha256(json.dumps(sorted(native,key=lambda row:row['path']),sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                         'd2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f')
        return rows

    def facts(self):
        return dict(sourceHead=h.D2_CAPTURE_HEAD,currentSource69=h.D2_SOURCE69,predecessorSource69=h.E08_SOURCE69,
            commands=150,zeroExit=150,cases=75,outputFilePairs=10580,Programs=67,
            wholeOutputNamespaceModes=True,onlyCurrentVersionAndRootContextMetadataDiffer=True,
            actualRootContextMetadataChanges=0,all75RawRustEqual=True,all67ProgramsEqual=True,
            sourcePrePostEqual=True,softwarePrePostEqual=True,
            formatterReuse=dict(oldDataSHA256=h.E08_FORMATTER_DATA[1],oldCleanupSHA256=h.E08_FORMATTER_CLEANUP[1],
                raw75WholeEqual=True,retainedFormatted75WholeEqualHistorical=True,toolConfigArgvDependencyLawSame=True,
                newFormatterExecuted=False,platform='historical Darwin arm64 Rustfmt1.99 only; no new native Linux formatter grant'))
    def bridge(self,facts=None,**overrides):
        report=dict(schema='independent-current75-d2-capture-comparison-data-review/v1',verdict='ACCEPT_NO_BLOCKING_FINDINGS',
            findings=[],bridgeData=self.facts()if facts is None else facts,qualified=False,nativeCapture=False,
            source69Issued=False,SDKRuntimeOrProofExecuted=False,newFormatterExecuted=False,
            metadata=dict(actualOutputNormalizationPerformed=False,wholeBothManifestBodiesChecked=True))
        report.update(overrides);raw=h.data(report)
        return dict(profile='d2',purpose='RUST_PROGRAMS_BYTE_EQUALITY_ONLY',historicalOracleSource69=h.v2.SOURCE69,
            predecessorCompilerSource69=h.E08_SOURCE69,currentCompilerSource69=h.D2_SOURCE69,
            dataReview=dict(bytes=len(raw),sha256=h.digest(raw),utf8=raw.decode()))
    def bound(self,b):return mock.patch.object(h,'D2_DATA_REVIEW',(b['dataReview']['bytes'],b['dataReview']['sha256']))
    def test_literal_unarmed_default_refuses(self):
        with mock.patch.object(h,'D2_DATA_REVIEW',None),self.assertRaisesRegex(ValueError,'UNARMED d2'):
            h.d2_bridge_contract(self.bridge())
    def test_positive_typed_observation_only(self):
        b=self.bridge()
        with self.bound(b):a=h.d2_bridge_contract(b)
        self.assertEqual(a['fixedProfile'],'d2');self.assertEqual(a['currentCompilerSource69'],h.D2_SOURCE69)
        self.assertEqual(a['predecessorCompilerSource69'],h.E08_SOURCE69)
        self.assertEqual(a['historicalOracleSource69'],h.v2.SOURCE69)
        self.assertEqual(a['rawRosterScope'],'HISTORICAL_SOURCE430_ORACLE_NOT_CURRENT_METADATA')
    def test_missing_stale_or_mixed_source_and_purpose(self):
        for k,value in [('profile','e08'),('purpose','SDK'),('historicalOracleSource69',h.E08_SOURCE69),
                ('predecessorCompilerSource69',h.D2_SOURCE69),('currentCompilerSource69',h.E08_SOURCE69)]:
            b=self.bridge();b[k]=value
            with self.subTest(key=k),self.bound(b),self.assertRaises(ValueError):h.d2_bridge_contract(b)
        b=self.bridge();b.pop('dataReview')
        with mock.patch.object(h,'D2_DATA_REVIEW',(1,'a'*64)),self.assertRaises(ValueError):h.d2_bridge_contract(b)
    def test_whole_report_mutation_does_not_repin_itself(self):
        b=self.bridge();pin=(b['dataReview']['bytes'],b['dataReview']['sha256']);b['dataReview']['utf8']+='\n'
        with mock.patch.object(h,'D2_DATA_REVIEW',pin),self.assertRaises(ValueError):h.d2_bridge_contract(b)
    def test_all_counts_and_current_identity_are_required_even_with_test_only_repin(self):
        cases=[(('commands',),149),(('zeroExit',),149),(('cases',),74),
            (('outputFilePairs',),10579),(('Programs',),66),
            (('currentSource69',),h.E08_SOURCE69),(('sourceHead',),h.E08_CAPTURE_HEAD)]
        for keys,value in cases:
            f=self.facts();target=f
            for key in keys[:-1]:target=target[key]
            target[keys[-1]]=value;b=self.bridge(f)
            with self.subTest(keys=keys),self.bound(b),self.assertRaises(ValueError):h.d2_bridge_contract(b)
    def test_rust_programs_metadata_namespace_source_software_laws(self):
        for key in ('wholeOutputNamespaceModes','onlyCurrentVersionAndRootContextMetadataDiffer','all75RawRustEqual','all67ProgramsEqual','sourcePrePostEqual','softwarePrePostEqual'):
            f=self.facts();f[key]=False;b=self.bridge(f)
            with self.subTest(key=key),self.bound(b),self.assertRaises(ValueError):h.d2_bridge_contract(b)
    def test_formatter_tool_config_argv_dependencies_and_no_new_execution(self):
        for key in self.facts()['formatterReuse']:
            f=self.facts();f['formatterReuse'][key]=('0'*64 if key.endswith('SHA256')else 'native Linux'if key=='platform'else key=='newFormatterExecuted');b=self.bridge(f)
            with self.subTest(key=key),self.bound(b),self.assertRaises(ValueError):h.d2_bridge_contract(b)
    def test_observation_cannot_grant_native_proof_or_issuance(self):
        for key in ('qualified','nativeCapture','source69Issued','SDKRuntimeOrProofExecuted','newFormatterExecuted'):
            b=self.bridge(**{key:True})
            with self.subTest(key=key),self.bound(b),self.assertRaises(ValueError):h.d2_bridge_contract(b)
    def test_same_run_source69_is_not_an_epoch_alias(self):
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id='2',run_attempt='1',producer_attempt='1',artifact_id='3')
        rows=[dict(path='unit-%02d'%i,bytes=1,sha256='b'*64)for i in range(69)]
        native=dict(schema='compact-current-emission-nix-forwarder-reproduction/v2',compilerBuildCommit='a'*40,compilerSource=rows)
        with self.assertRaises(ValueError):h.d2_current_source(native,context)
        with mock.patch.object(h,'D2_SOURCE69',h.digest(h.canonical(rows))):
            self.assertEqual(h.d2_current_source(native,context),rows)
            native['compilerBuildCommit']='c'*40
            with self.assertRaisesRegex(ValueError,'same-run'):h.d2_current_source(native,context)
        native['compilerBuildCommit']='a'*40;native['compilerSource']=rows[:-1]
        with self.assertRaisesRegex(ValueError,'exact current'):h.d2_current_source(native,context)
    def test_predecessor_cannot_be_missing_mutated_or_consumer(self):
        with self.assertRaises(ValueError):h.d2_predecessor({}, {})
        bodies={r['path']:b'wrong'for r in h.D2_PREDECESSOR.values()};roles=dict.fromkeys(bodies,'verifier')
        with self.assertRaises(ValueError):h.d2_predecessor(bodies,roles)
        with self.assertRaises(ValueError):h.d2_predecessor(bodies,dict.fromkeys(bodies,'consumer'))
    def test_actual_fixed_predecessor_bytes_and_typed_subject(self):
        root=Path(h.v2.__file__).resolve().parents[2]
        bodies={r['path']:(root/r['path']).read_bytes()for r in h.D2_PREDECESSOR.values()}
        roles=json.loads((root/'.github/e08-fixture/expected-roles.json').read_bytes())
        self.assertEqual(h.d2_predecessor(bodies,h.D2_PREDECESSOR_ROLES)['schema'],h.E08_SUBJECT_SCHEMA)
        roles[h.D2_PREDECESSOR['subject']['path']]='consumer'
        with self.assertRaisesRegex(ValueError,'historical verifier'):h.d2_predecessor(bodies,{**h.D2_PREDECESSOR_ROLES,h.D2_PREDECESSOR['subject']['path']:'consumer'})
        roles[h.D2_PREDECESSOR['subject']['path']]='verifier'
        subject=json.loads(bodies[h.D2_PREDECESSOR['subject']['path']]);b=self.bridge()
        subject.update(schema=h.D2_SUBJECT_SCHEMA,predecessor=copy.deepcopy(h.D2_PREDECESSOR),semanticBridge=b)
        with self.bound(b):
            self.assertEqual(h.delegation_subject(h.data(subject),roles,fixed_profile='d2')['schema'],h.D2_SUBJECT_SCHEMA)
            with self.assertRaises(ValueError):h.delegation_subject(h.data(subject),roles,fixed_profile='e08')
            subject['predecessor']['signature']['sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'predecessor'):h.delegation_subject(h.data(subject),roles,fixed_profile='d2')

    def test_fixed_historical_signature_mutation_live132_base_and_exact137_bridge_union(self):
        root=Path(h.v2.__file__).resolve().parents[2]
        bodies={r['path']:(root/r['path']).read_bytes()for r in h.D2_PREDECESSOR.values()}
        bodies[h.D2_PREDECESSOR['signature']['path']]+=b'changed'
        with self.assertRaises(ValueError):h.d2_predecessor(bodies,h.D2_PREDECESSOR_ROLES)
        old=json.loads((root/'.github/e08-fixture/expected-roles.json').read_bytes())
        current=dict(old)
        for name in ('delegation.json','delegation.json.asc','expected-roles.json'):
            del current['.github/e08-fixture/'+name];current['.github/d2-fixture/'+name]='verifier'
        helpers={'tools/compact-rust-backend/host_placement.py',
                 'tools/compact-rust-backend/fixture_output_audit.py'}
        current.update(dict.fromkeys(helpers,'verifier'))
        # The default132 cap and complete pre-bridge base remain separate.
        self.assertEqual(len(current),h.v2.MAX_CURRENT_ROLES)
        self.assertEqual(h.v2.MAX_CURRENT_ROLES,132)
        self.assertEqual(h.digest(h.canonical(current)),'59e74b0a78bcb866518aca22122285eaef1b5e9364327013479110111f863373')
        bridge_helpers={'tools/compact-rust-backend/current_emission_history_bridge.py',
                        'tools/compact-rust-backend/test_current_emission_history_bridge.py',
                        '.github/scripts/test-data/current75-historical-code-f12.tar.gz',
                        'tools/compact-rust-backend/tests/current-emission-history-v1/source-data.tar.gz',
                        'tools/compact-rust-backend/tests/current-emission-history-v1/source-data.json'}
        self.assertFalse(bridge_helpers&set(current))
        subject=json.loads((root/'.github/d2-fixture/delegation.json').read_bytes())
        self.assertEqual(subject['historyBridge'],dict(schema='d2-history-domains/v1',authorities=[
            dict(path='.github/scripts/test-data/current75-historical-code-f12.tar.gz',bytes=66501,sha256='ce48d6265fb4dfbd46d3aec368f1e8fe3addaa0bfdb79b64297bdac28d3a675f'),
            dict(path='tools/compact-rust-backend/tests/current-emission-history-v1/source-data.tar.gz',bytes=1785736,sha256='42ee38393a49d9b6dad3b9e20250b1530b5270c7a5d0588f2f6dca083c3640c8'),
            dict(path='tools/compact-rust-backend/tests/current-emission-history-v1/source-data.json',bytes=513314,sha256='f53db3c59e87287b3a537246e59550981934e2ffdd2865efff72f34875f3c8dd')]))
        for pin in subject['historyBridge']['authorities']:
            raw=(root/pin['path']).read_bytes()
            self.assertEqual((len(raw),h.digest(raw)),(pin['bytes'],pin['sha256']))
        current.update(dict.fromkeys(bridge_helpers,'verifier'))
        self.assertEqual(len(current),137)
        actual=json.loads((root/'.github/d2-fixture/expected-roles.json').read_bytes())
        self.assertEqual(actual,current)
        self.assertEqual(set(current)-set(old),helpers|bridge_helpers|set('.github/d2-fixture/'+n for n in ('delegation.json','delegation.json.asc','expected-roles.json')))
        self.assertEqual({k for k,v in current.items()if v=='consumer'},{k for k,v in old.items()if v=='consumer'})
        self.assertEqual({k for k in old if k not in current},set('.github/e08-fixture/'+n for n in ('delegation.json','delegation.json.asc','expected-roles.json')))

    def test_actual_data_and_predecessor_render_distinct_d2_schema(self):
        import importlib.util
        import current_emission_source430_gate as gate
        root=Path(h.v2.__file__).resolve().parents[2]
        spec=importlib.util.spec_from_file_location('d2_shared_historical_fixture',root/'.github/scripts/test_source430_hydration.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);args=module.fixture()
        rows=self.historical_d2_rows(root)
        native=json.loads(args['native_source_v2'][1]);native['compilerSource']=[{k:r[k]for k in ('path','bytes','sha256')}for r in rows]
        args['native_source_v2']=module.pair(args['native_source_v2'][0]['path'],native)
        # Synthetic renderer fixture uses the actual accepted compact Data body.
        fixture=Path(__file__).parent/'tests/d2-accepted-bridge-review.json'
        raw=fixture.read_bytes();self.assertEqual((len(raw),h.digest(raw)),h.D2_DATA_REVIEW)
        bridge=self.bridge();bridge['dataReview']=dict(bytes=len(raw),sha256=h.digest(raw),utf8=raw.decode())
        subject=json.loads(args['delegation_policy'][1]);subject.update(schema=h.D2_SUBJECT_SCHEMA,
            semanticBridge=bridge,historicalSignedSubject=h.E08_HISTORICAL_SUBJECT,predecessor=h.D2_PREDECESSOR)
        args['delegation_policy']=module.pair(args['delegation_policy'][0]['path'],subject)
        current=json.loads(args['current_sources'][1]);pin=args['delegation_policy'][0]
        for row in current['rows']:
            if row['path']==pin['path']:row.update(bytes=pin['bytes'],sha256=pin['sha256'])
        args['current_sources']=module.pair(args['current_sources'][0]['path'],current)
        args.update(fixed_profile='d2',predecessor={r['path']:(root/r['path']).read_bytes()for r in h.D2_PREDECESSOR.values()})
        result=h.render_hydration(**args)
        self.assertEqual(set(result['bodies']),set(h.FUTURE))
        policy=json.loads(result['bodies'][h.FUTURE[2]]);issuance=json.loads(result['bodies'][h.FUTURE[3]])
        self.assertEqual(policy['schema'],'root-d2-current75-input-policy/v1')
        self.assertEqual(issuance['schema'],h.D2_ISSUANCE_SCHEMA)
        self.assertEqual(policy['currentCompilerSource69'],h.D2_SOURCE69)
        self.assertEqual(policy['historicalOracleSource69'],h.v2.SOURCE69)
        self.assertEqual(json.loads(result['bodies'][h.FUTURE[6]])['schema'],'d2-explicit-v2-input-map/v1')
        bad=dict(args);bad['predecessor']={}
        with self.assertRaises(ValueError):h.render_hydration(**bad)

    def test_actual_consumer_dispatch_accepts_d2_without_historical_fallthrough(self):
        import current_emission_source430_gate as gate
        root=Path(h.v2.__file__).resolve().parents[2]
        recipe=dict(source69=self.historical_d2_rows(root))
        rows=[{k:r[k]for k in ('path','bytes','sha256')}for r in recipe['source69']]
        context=dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id='2',run_attempt='1',producer_attempt='1',artifact_id='3')
        native=dict(schema='compact-current-emission-nix-forwarder-reproduction/v2',compilerBuildCommit='a'*40,compilerSource=rows)
        # Historical rows deliberately differ: the former independent-if/else bug rejected this genuine d2 identity.
        historical=[dict(path='historical-source430.ss',bytes=1,sha256='b'*64)]
        self.assertNotEqual(rows,historical)
        self.assertEqual(gate.current_compiler_source('d2',native,context,historical),rows)
        with self.assertRaises(ValueError):gate.current_compiler_source('source430',native,context,historical)
        with self.assertRaises(ValueError):gate.current_compiler_source('e08',native,context,historical)
        wrong=copy.deepcopy(native);wrong['compilerBuildCommit']='c'*40
        with self.assertRaisesRegex(ValueError,'same-run'):gate.current_compiler_source('d2',wrong,context,historical)
        wrong['compilerBuildCommit']='a'*40;wrong['compilerSource'][0]['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'compiler69 differs'):gate.current_compiler_source('d2',wrong,context,historical)
        old=dict(native,compilerSource=historical)
        self.assertEqual(gate.current_compiler_source('source430',old,context,historical),historical)
        with self.assertRaises(ValueError):gate.current_compiler_source('d2',old,context,historical)

    def test_profiles_remain_explicit(self):
        for value in (None,'d2-auto','current','e08-or-d2'):
            with self.subTest(value=value),self.assertRaises(ValueError):h.require_fixed_profile(value)
        self.assertEqual(h.require_fixed_profile('d2'),'d2')

if __name__=='__main__':unittest.main()
