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

"""Offline fixed-profile renderer/wiring and refusals; no formatter or authority execution."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import current_emission_source430_gate as gate
import source430_hydration as h

SOURCE_ROOT=Path(__file__).resolve().parents[2]

def historical_source69(raw):
    # Genuine c179 E08 rows, historical synthetic-unit fixture only; not live admission.
    if len(raw)!=10398 or hashlib.sha256(raw).hexdigest()!='bc76f3bdeacc31178d3b52195de24ced4d1706d03646419cec1a830dc20fa59d':
        raise ValueError('historical E08 source69 fixture whole bytes differ')
    rows=json.loads(raw)
    if len(rows)!=69 or h.digest(h.canonical(rows))!=h.E08_SOURCE69:
        raise ValueError('historical E08 source69 fixture identity differs')
    return rows

class E08BridgeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.subject=json.loads((Path(__file__).resolve().parents[2]/'.github/e08-fixture/delegation.json').read_bytes())
    def bridge(self):return copy.deepcopy(self.subject['semanticBridge'])
    def context(self):return dict(repository='betsudo/compact',source_sha='a'*40,system='x86_64-linux',run_id='2',run_attempt='1',producer_attempt='1',artifact_id='3')
    def native(self):return dict(schema='compact-current-emission-nix-forwarder-reproduction/v2',compilerBuildCommit='a'*40,
        compilerSource=[dict(path='unit-%02d'%i,bytes=1,sha256='b'*64)for i in range(69)])
    def test_historical_source_fixture_whole_bytes_refuse_changed_row(self):
        raw=(SOURCE_ROOT/'tools/compact-rust-backend/tests/e08-historical-source69.json').read_bytes()
        self.assertEqual(len(historical_source69(raw)),69)
        changed=json.loads(raw);changed[0]['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'whole bytes differ'):
            historical_source69(json.dumps(changed,sort_keys=True,indent=2).encode()+b'\n')

    def test_old_activation_nulls_and_new_formatter_pin_are_literal(self):
        self.assertEqual(gate.SOURCE69,h.v2.SOURCE69)
        self.assertEqual(gate.ACTIVATION,dict.fromkeys(('originalSeven','nativeSourceV2','rootPolicy','issuance')))
        self.assertIsNone(gate.ORIGINAL_SEVEN_DATA_VERDICT)
        self.assertEqual(h.E08_FORMATTER_DATA,(12436,'ebd07381c8448ea949195c03edefa900fceec0fece5c86dbf565283f39db55ab'))
        self.assertEqual(h.require_fixed_profile('source430'),'source430')
    def test_profile_is_explicit_closed_choice(self):
        for value in (None,{},'current','e08-auto','SOURCE430'):
            with self.subTest(value=value),self.assertRaises(ValueError):h.require_fixed_profile(value)
    def test_exact_capture_and_comparison_bytes_are_retained(self):
        b=self.bridge()
        for name,pin in [('captureData',h.E08_CAPTURE_DATA),('comparisonData',h.E08_COMPARISON_DATA)]:
            value=b[name];raw=value['utf8'].encode();self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),pin)
            self.assertIsInstance(h.e08_inline_report(value,pin),dict)
            value['utf8']+='\n'
            with self.assertRaisesRegex(ValueError,'whole review body differs'):h.e08_inline_report(value,pin)
    def test_explicit_none_formatter_pin_still_refuses(self):
        with mock.patch.object(h,'E08_FORMATTER_DATA',None):
            with self.assertRaisesRegex(ValueError,'UNARMED.*formatter.*NULL'):h.e08_bridge_contract(self.bridge())
            b=self.bridge();b['formatter']={'verdict':'invented acceptance'}
            with self.assertRaisesRegex(ValueError,'UNARMED.*formatter.*NULL'):h.e08_bridge_contract(b)
    def test_missing_data_or_mixed_source_profile_refuses(self):
        for key in ('captureData','comparisonData'):
            b=self.bridge();b.pop(key)
            with self.subTest(key=key),self.assertRaises(ValueError):h.e08_bridge_contract(b)
        for key,value in [('profile','source430'),('historicalOracleSource69',h.E08_SOURCE69),('currentCompilerSource69',h.v2.SOURCE69)]:
            b=self.bridge();b[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):h.e08_bridge_contract(b)
    def test_review_mutation_or_transformed_claim_refuses(self):
        for key in ('captureData','comparisonData'):
            b=self.bridge();v=json.loads(b[key]['utf8']);b[key]['utf8']=json.dumps(v,sort_keys=True)
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'whole review body differs'):h.e08_bridge_contract(b)
    def test_current_source_requires_independent_context(self):
        with self.assertRaises(ValueError):h.e08_current_source(self.native(),None)
        n=self.native();n['compilerBuildCommit']='c'*40
        with self.assertRaisesRegex(ValueError,'same-run'):h.e08_current_source(n,self.context())
    def test_current_source_rejects_wrong69_and_missing_rows(self):
        with self.assertRaisesRegex(ValueError,'compiler69 differs'):h.e08_current_source(self.native(),self.context())
        n=self.native();n['compilerSource'].pop()
        with self.assertRaisesRegex(ValueError,'exact current compiler69'):h.e08_current_source(n,self.context())
    def test_new_subject_is_not_accepted_under_historical_profile(self):
        roles={self.subject['inputs']['expectedRoles']['path']:'verifier'}
        with self.assertRaisesRegex(ValueError,'scope/key differs'):h.delegation_subject(h.data(self.subject),roles)
        incomplete=copy.deepcopy(self.subject);incomplete['caller']=None
        with self.assertRaisesRegex(ValueError,'whole bounded pin'):h.delegation_subject(h.data(incomplete),roles,fixed_profile='e08')
    def test_e08_cannot_use_unqualified_v1_path(self):
        with mock.patch.object(gate.history,'load_bindings')as old:
            with self.assertRaisesRegex(ValueError,'e08 requires explicit v2'):
                gate.load_bindings('/unused',gate.ADMISSION,'a'*64,'compiler',reproduction_path=gate.REPRODUCTION,
                    reproduction_sha256='b'*64,fixed_profile='e08')
            old.assert_not_called()
    def test_old_map_cannot_be_consumed_as_e08(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();name=gate.PREFIX+'authority/unit-map.json';p=root/name;p.parent.mkdir(parents=True)
            raw=h.data(dict(schema='source430-explicit-v2-input-map/v1',current_sources={},expected_roles={},archived_capture={},qualification_pins={}))
            p.write_bytes(raw)
            with mock.patch.object(gate,'load_bindings_v2')as load:
                with self.assertRaisesRegex(ValueError,'complete explicit Source430 v2 map required'):
                    gate.load_bindings_v2_map(root,gate.ADMISSION,'a'*64,'compiler',reproduction_path=gate.REPRODUCTION,
                        reproduction_sha256='b'*64,compiler_import_context=self.context(),authority_map_path=name,
                        authority_map_sha256=h.digest(raw),fixed_profile='e08')
                load.assert_not_called()

    def test_final_actual_formatter_and_bridge_pass_as_observations(self):
        b=self.bridge();formatted=h.e08_formatter_contract(b['formatter'],b['formatterCleanup'])
        self.assertEqual(formatted['commands'],75)
        a=h.e08_bridge_contract(b)
        self.assertEqual(a['fixedProfile'],'e08')
        self.assertEqual(a['historicalOracleSource69'],gate.SOURCE69)
        self.assertEqual(a['currentCompilerSource69'],h.E08_SOURCE69)
        self.assertEqual(a['rawRosterScope'],'HISTORICAL_SOURCE430_ORACLE_NOT_CURRENT_METADATA')
    def test_formatter_exact_bytes_reject_body_and_pin_mutation(self):
        b=self.bridge();b['formatter']['utf8']+='\n'
        with self.assertRaisesRegex(ValueError,'whole review body differs'):h.e08_bridge_contract(b)
        b=self.bridge();b['formatter']['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'whole review body differs'):h.e08_bridge_contract(b)
        b=self.bridge();b.pop('formatterCleanup')
        with self.assertRaisesRegex(ValueError,'finite e08 bridge'):h.e08_bridge_contract(b)
    def test_formatter_typed_semantic_refusals_even_with_test_only_repin(self):
        original=self.bridge();report=json.loads(original['formatter']['utf8'])
        cases=[(('commands',),74,'complete75'),(('all75FormattedMatchesHistorical',),False,'complete75'),
            (('sourceHead',),'d'*40,'complete75'),(('source69',),gate.SOURCE69,'complete75'),
            (('compilerBuildSourceHead',),h.E08_CAPTURE_HEAD,'complete75'),(('qualified',),True,'scope'),
            (('SDKRuntimeOrProofCredit',),True,'scope'),(('checks','all75LogClosuresPerCaseCaps'),False,'closure/caps'),
            (('counts','rawFiles'),74,'exact75'),(('version','closureConfirmed'),False,'closure counts'),
            (('inheritedComparison','Programs67WholeEqualAndRawIRSourcePositionsUnchanged'),False,'inherited comparison')]
        for path,value,message in cases:
            bad=copy.deepcopy(report);at=bad
            for key in path[:-1]:at=at[key]
            at[path[-1]]=value;raw=h.data(bad);inline=dict(bytes=len(raw),sha256=h.digest(raw),utf8=raw.decode())
            # This changes a closed Code pin only inside the UNIT, so typed laws
            # are tested independently of the unforgeable production byte pin.
            with self.subTest(path=path),mock.patch.object(h,'E08_FORMATTER_DATA',(len(raw),h.digest(raw))):
                with self.assertRaisesRegex(ValueError,message):h.e08_formatter_contract(inline,original['formatterCleanup'])
        for name in h.E08_FORMATTER_OUTPUTS:
            bad=copy.deepcopy(report);next(x for x in bad['principalPins']if x['path'].endswith('/'+name))['sha256']='0'*64
            raw=h.data(bad);inline=dict(bytes=len(raw),sha256=h.digest(raw),utf8=raw.decode())
            with self.subTest(role=name),mock.patch.object(h,'E08_FORMATTER_DATA',(len(raw),h.digest(raw))):
                with self.assertRaisesRegex(ValueError,'retained whole role differs'):h.e08_formatter_contract(inline,original['formatterCleanup'])
    def test_actual_cleanup_exact_bytes_and_lifecycle_refuse(self):
        b=self.bridge();b['formatterCleanup']['utf8']+='\n'
        with self.assertRaisesRegex(ValueError,'whole review body differs'):h.e08_bridge_contract(b)
        b=self.bridge();bad=json.loads(b['formatterCleanup']['utf8']);bad['ledgerDone']='["active"]\n'
        raw=h.data(bad);inline=dict(bytes=len(raw),sha256=h.digest(raw),utf8=raw.decode())
        with mock.patch.object(h,'E08_FORMATTER_CLEANUP',(len(raw),h.digest(raw))):
            with self.assertRaisesRegex(ValueError,'later cleanup/closure'):h.e08_formatter_contract(b['formatter'],inline)
    def renderer_args(self):
        path=SOURCE_ROOT/'.github/scripts/test_source430_hydration.py'
        spec=importlib.util.spec_from_file_location('e08_shared_renderer_fixture',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        args=m.fixture();native=json.loads(args['native_source_v2'][1])
        native['compilerSource']=historical_source69((SOURCE_ROOT/'tools/compact-rust-backend/tests/e08-historical-source69.json').read_bytes())
        args['native_source_v2']=m.pair(args['native_source_v2'][0]['path'],native)
        subject=json.loads(args['delegation_policy'][1]);subject.update(schema=h.E08_SUBJECT_SCHEMA,
            semanticBridge=self.bridge(),historicalSignedSubject=h.E08_HISTORICAL_SUBJECT)
        args['delegation_policy']=m.pair(args['delegation_policy'][0]['path'],subject)
        current=json.loads(args['current_sources'][1]);pin=args['delegation_policy'][0]
        for row in current['rows']:
            if row['path']==pin['path']:row.update(bytes=pin['bytes'],sha256=pin['sha256'])
        args['current_sources']=m.pair(args['current_sources'][0]['path'],current);args['fixed_profile']='e08'
        return args
    def test_positive_pure_renderer_explicit_current_vs_historical(self):
        args=self.renderer_args();result=h.render_hydration(**args)
        self.assertEqual(set(result['bodies']),set(h.FUTURE))
        admission=json.loads(result['bodies'][h.FUTURE[0]]);policy=json.loads(result['bodies'][h.FUTURE[2]])
        issuance=json.loads(result['bodies'][h.FUTURE[3]]);mapping=json.loads(result['bodies'][h.FUTURE[6]])
        self.assertEqual(admission['schema'],'compact-current-emission-e08-corpus/v1')
        self.assertEqual(mapping['schema'],'e08-explicit-v2-input-map/v1')
        for value in (policy,issuance):
            self.assertEqual(value['historicalOracleSource69'],gate.SOURCE69)
            self.assertEqual(value['currentCompilerSource69'],h.E08_SOURCE69)
            self.assertEqual(value['oraclePurpose'],'RUST_PROGRAMS_BYTE_EQUALITY_ONLY')
        self.assertEqual(issuance['signedSubject'],args['delegation_policy'][0])
        self.assertIs(result['cryptographicVerificationPerformed'],False)
        self.assertEqual(result['status'],'UNQUALIFIED_CANDIDATE_BYTES_ONLY')
    def test_positive_map_and_v2_gate_adapter_reach_same_shared_loader(self):
        args=self.renderer_args();result=h.render_hydration(**args)
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp).resolve();name=h.FUTURE[6];p=root/name;p.parent.mkdir(parents=True)
            raw=result['bodies'][name];p.write_bytes(raw);sentinel={i:object()for i in range(75)}
            # Historical I/O/large archives are outside this offline wiring UNIT.
            # The real map reader and v2 adapter run; only the common loader is
            # mocked. No accepted native/compiler/archive execution is claimed.
            with mock.patch.object(gate,'load_bindings',return_value=sentinel)as common:
                got=gate.load_bindings_v2_map(root,gate.ADMISSION,'a'*64,'compiler',reproduction_path=gate.REPRODUCTION,
                    reproduction_sha256='b'*64,compiler_import_context=args['current_context'],authority_map_path=name,
                    authority_map_sha256=h.digest(raw),fixed_profile='e08')
                self.assertIs(got,sentinel);self.assertEqual(common.call_count,1)
                kw=common.call_args.kwargs;self.assertEqual(kw['fixed_profile'],'e08')
                self.assertEqual(kw['_v2_inputs']['qualification_pins'],result['qualification_pins'])
                self.assertEqual(kw['_v2_inputs']['archived_capture'],args['archived_capture'])
                self.assertEqual(kw['compiler_import_context'],args['current_context'])

if __name__=='__main__':unittest.main()
