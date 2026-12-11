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

"""Synthetic protocol consistency only: no genuine audit, signature or product.

Production owner/digest constants are replaced ONLY within this test fixture.
Nothing here supplies a real Root qualification, service receipt, native run or
Source epoch. Both actual readers, their old-history laws and their final byte,
inode and namespace barriers run without substitution. No compiler is executed.
"""
from contextlib import contextmanager, ExitStack
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

import current_emission_corpus_epoch_gate as epoch
import test_current_emission_native_import as native_fixture

history = epoch.history
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / '.github/scripts'
with mock.patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
    spec = importlib.util.spec_from_file_location('synthetic_corpus_epoch_stager', SCRIPTS / 'stage_current_emission_ci.py')
    stager = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stager)


def sha(body):
    return hashlib.sha256(body).hexdigest()


class SyntheticCorpus:
    """One owned, finite fake corpus; all qualifying names are test schema data."""
    def __init__(self, owner):
        self.native = native_fixture.NativeImportReproductionControls(
            'test_native_build_revision_stays_separate_from_raw_owners')
        owner.addClassCleanup(self.native.doCleanups)
        self.native.setUp()
        self.d = self.native.d
        self.root = self.d.root
        self.put = self.d.put
        self.json = self.d.json
        self.prefix = epoch.PREFIX
        # Preserve the old loader's complete case/global ownership joins while
        # exercising the new loader's exact 10,086-path law, not a smaller mock.
        old = {row['path']: row for row in self.d.manifest['rows']}
        for path in epoch.OVERRIDES:
            if path not in old:
                ordinal = int(path.split('/')[1].split('-')[1])
                self.add_old(ordinal, path, b'SYNTHETIC old raw predecessor: ' + path.encode() + b'\n')
        count = len(self.d.manifest['rows'])
        for index in range(10086 - count):
            self.add_old(0, 'outputs/fixture-00/contract/synthetic-padding/%05d.txt' % index,
                         b'SYNTHETIC unexecuted raw namespace member\n')
        self.d.sync()
        self.native.source_epoch()
        self.context = copy.deepcopy(self.native.context)
        self.historical_source69 = copy.deepcopy(self.native.historical69)
        self.source = {'commit': self.context['source_sha'],
                       'rows': copy.deepcopy(self.d.reproduction['compilerSource'])}
        self.old_raw = {row['path']: dict(row, path=history.RAW_ROOT + '/' + row['path'])
                        for row in self.d.manifest['rows']}
        self.overrides = {}
        self.override_law = {}
        for logical in epoch.OVERRIDES:
            body = b'SYNTHETIC new sparse override, not compiler output: ' + logical.encode() + b'\n'
            pin = self.put(self.prefix + 'raw/' + logical, body)
            before = self.old_raw[logical]
            self.overrides[logical] = pin
            self.override_law[logical] = dict(oldBytes=before['bytes'], oldSHA256=before['sha256'],
                                             bytes=pin['bytes'], sha256=pin['sha256'])
        self.fresh_hashes = {path: self.overrides.get(path, pin)['sha256']
                             for path, pin in self.old_raw.items()}
        self.sidecar = {'schema': epoch.SIDECAR_SCHEMA, 'entries': []}
        self.job = {'schema': 'compact-current-emission-format-job/v1', 'phases': []}
        self.formatter = {'schema': 'compact-current-emission-corpus-format/v1', 'rows': []}
        for ordinal, old_entry in enumerate(self.d.sidecar['entries']):
            rust = copy.deepcopy(old_entry['rust'])
            if ordinal == 42:
                rust = self.put(self.prefix + 'golden/fixture-42/lib.rs',
                                b'// SYNTHETIC formatted successor42, never compiled.\n')
            entry = {key: copy.deepcopy(old_entry[key]) for key in ('ordinal', 'original', 'currentSHA256', 'programs')}
            entry['rust'] = rust
            self.sidecar['entries'].append(entry)
            logical = 'outputs/fixture-%02d/contract/lib.rs' % ordinal
            raw = dict(self.overrides.get(logical, self.old_raw[logical]), path=logical)
            self.formatter['rows'].append(dict(ordinal=ordinal, rawRust=raw, formattedRust=rust, jobOrdinal=ordinal))
            self.job['phases'].append(dict(ordinal=ordinal, rawSHA256=raw['sha256'], formattedSHA256=rust['sha256'],
                argv=['/SYNTHETIC-NEVER-EXECUTED/rustfmt', '--edition', '2024', '/SYNTHETIC/copy.rs'],
                cwd='/SYNTHETIC', **self.d.fixture.success()))
        observation = dict(exit=0, dispatchError=None, captureErrors=[], supervision=dict(
            exit=0, limitError=None, pipeError=None,
            cleanup=dict(closureConfirmed=True, leaderReaped=True, errors=[], survivors=[])))
        self.capture_result = dict(synthetic='NOT AN ACTUAL CAPTURE', completed=True, guardsAfter=True,
            freshFileCount=10086, oldFileCount=10086, missingRawPaths=[], extraRawPaths=[],
            freshFiles=self.fresh_hashes,
            baselineDifferences=[dict(path=path, oldSHA256=value['oldSHA256'], newSHA256=value['sha256'],
                oldBytes=value['oldBytes'], newBytes=value['bytes']) for path, value in sorted(self.override_law.items())],
            pairs=[dict(ordinal=i, rustExit=0, schemeExit=0,
                **{'compact-rust-ir.jsonEqual': True, 'compact-rust-origins.raw.jsonEqual': True}) for i in range(75)],
            observations=[copy.deepcopy(observation) for _ in range(150)])
        self.runtime = dict(schema='compact-current75-native7-derived-audit/v1',
            tests=copy.deepcopy(epoch.TEST_NAMES), sourceAndDependencyFootprintsVerified=True,
            sourceInputs=[self.put(self.prefix + 'synthetic/native-source.txt', b'SYNTHETIC native Source, not compiled\n')],
            normalArtifacts=[self.put(self.prefix + 'synthetic/native-artifact.txt', b'SYNTHETIC artifact metadata, not an artifact\n')],
            rust={}, ir={}, compiledRust={}, scope='DARWIN_NATIVE_SEVEN_ORIGINAL_ASSERTIONS_ONLY')
        for family, ordinal in [('owned_calls', 40), ('owned_values', 42)]:
            stem = 'outputs/fixture-%02d/contract/' % ordinal
            self.runtime['rust'][family] = self.overrides.get(stem + 'lib.rs', self.old_raw[stem + 'lib.rs'])['sha256']
            self.runtime['ir'][family] = self.overrides[stem + 'compact-rust-ir.json']['sha256']
            self.runtime['compiledRust'][family] = dict(kind='FORMATTED_WITH_RECORD',
                sha256=self.sidecar['entries'][ordinal]['rust']['sha256'])
        self.delta_extra = {}
        self.qualification_extra = {}
        self.native_review_extra = {}
        self.format_review_extra = {}
        self.seal()

    def add_old(self, ordinal, logical, body):
        pin = self.put(history.RAW_ROOT + '/' + logical, body)
        logical_pin = dict(pin, path=logical)
        self.d.manifest['rows'].append(logical_pin)
        self.d.case_records[ordinal]['rows'].append(logical_pin)

    def seal(self):
        """Rejoin fake records after a test edit, never a production issuer."""
        self.source_digest = sha(epoch.canonical(self.source['rows']))
        def doc(name, value):
            return self.json(self.prefix + 'synthetic/' + name, value)
        source_pin = doc('source69.json', self.source)
        actor = self.put(self.prefix + 'synthetic/actor.py', b'SYNTHETIC actor, never run\n')
        source_review = doc('capture-source-review.json', {'synthetic': 'NO INDEPENDENT REVIEW'})
        material = doc('material.json', {'synthetic': 'NO REAL TOOL MATERIAL'})
        roster = doc('roster.json', {'synthetic': 'FAKE ROSTER RECORD ONLY'})
        plan = doc('capture-plan.json', dict(actorSHA256=actor['sha256'], sourceHead=self.context['source_sha'],
            rosterSHA256=roster['sha256'], materialSHA256=material['sha256'], commands=150, expectedFullIRPairs=75))
        authority = doc('authority.json', dict(synthetic='NOT ROOT AUTHORITY', planSHA256=plan['sha256'],
            actorSHA256=actor['sha256'], independentSourceReviewSHA256=source_review['sha256']))
        self.capture_result.update(authoritySHA256=authority['sha256'], planSHA256=plan['sha256'])
        result = doc('capture-result.json', self.capture_result)
        actual_review = doc('capture-actual-review.json', {'synthetic': 'NO ACTUAL AUDIT'})
        self.capture_digest = result['sha256']
        self.capture_audit_digest = actual_review['sha256']
        capture = dict(plan=plan, actor=actor, result=result, sourceReview=source_review, actualReview=actual_review,
            authority=authority, signature=self.put(self.prefix + 'synthetic/authority.asc', b'SYNTHETIC-NOT-A-SIGNATURE'),
            verification=doc('verification.json', {'synthetic': 'NOT VERIFIED'}), material=material, roster=roster)
        delta = dict(schema='compact-current75-case40-case42-delta-audit/v1',
            verdict='ACCEPT_EXACT_CASE40_CASE42_SOURCE_DELTAS_ONLY', captureResultSHA256=self.capture_digest,
            source69SHA256=self.source_digest, overrides=self.override_law, scope='SOURCE_DELTA_ONLY_NO_RUNTIME_EQUIVALENCE')
        delta.update(self.delta_extra)
        delta_pin = doc('delta.json', delta)
        native_result = doc('native-result.json', {'synthetic': 'NO NATIVE EXECUTION'})
        native_review = dict(synthetic='NOT AN INDEPENDENT ACTUAL REVIEW',
            verdict='ACCEPT_CASE40_CASE42_NATIVE_SEVEN_ASSERTIONS_ONLY', findings=[], inputResultSHA256=native_result['sha256'])
        native_review.update(self.native_review_extra)
        self.runtime.update(rawReceipt=native_result, independentReview=doc('native-review.json', native_review))
        runtime_pin = doc('runtime.json', self.runtime)
        job_pin = doc('format-job.json', self.job)
        fmt_result = doc('format-result.json', {'synthetic': 'NO FORMATTER EXECUTION'})
        fmt_review = dict(synthetic='NOT AN INDEPENDENT ACTUAL REVIEW', verdict='ACCEPT_FRESH_ALL75_FORMATTING_ONLY',
            findings=[], inputResultSHA256=fmt_result['sha256'], jobSHA256=job_pin['sha256'])
        fmt_review.update(self.format_review_extra)
        fmt_audit = dict(schema='compact-current75-format-derived-audit/v1', jobSHA256=job_pin['sha256'],
            captureResultSHA256=self.capture_digest, verdict='ACCEPT_ALL75_FRESH_FORMAT_COMMANDS_ONLY',
            actualResult=fmt_result, independentReview=doc('format-review.json', fmt_review))
        fmt_audit_pin = doc('format-audit.json', fmt_audit)
        self.formatter.update(job=job_pin, audit=fmt_audit_pin)
        fmt_pin = doc('formatter.json', self.formatter)
        q = dict(schema='root-qualified-current75-corpus-epoch/v1', epoch=self.context['source_sha'],
            captureResultSHA256=self.capture_digest, captureAuditSHA256=self.capture_audit_digest,
            deltaAuditSHA256=delta_pin['sha256'], formatJobSHA256=job_pin['sha256'],
            formatAuditSHA256=fmt_audit_pin['sha256'], runtimeAuditSHA256=runtime_pin['sha256'],
            source69SHA256=self.source_digest, rawRosterSHA256=sha(epoch.canonical(self.fresh_hashes)),
            expectedRust75SHA256=sha(epoch.canonical({entry['ordinal']: entry['rust'] for entry in self.sidecar['entries']})),
            qualifiedFor=['CURRENT75_BYTE_EQUALITY_INPUTS'],
            notQualifiedFor=['PROOF', 'SDK_MATRIX', 'NATIVE_LINUX_RESULT', 'CI_RESULT', 'MERGE'])
        q.update(self.qualification_extra)
        historical_admission = self.put(history.legacy.TOOLS + 'tests/current-emission-native/ci-staging-admission.json',
                                       (self.root / self.d.stage_pin['path']).read_bytes())
        historical_repro = self.put(history.legacy.TOOLS + 'tests/current-emission-native/ci-reproduction.json',
                                   (self.root / self.d.reproduction_pin['path']).read_bytes())
        s = self.root.lstat()
        self.admission = dict(schema=epoch.SCHEMA, rootIdentity=[s.st_dev, s.st_ino, s.st_uid, s.st_mode],
            historyAdmission=historical_admission, capture=capture, source69=source_pin, overrides=self.overrides,
            deltaAudit=delta_pin, formatter=fmt_pin, runtimeAudit=runtime_pin,
            qualification=dict(receipt=doc('SYNTHETIC-NOT-ROOT-Q.json', q),
                signature=self.put(self.prefix + 'synthetic/SYNTHETIC-NOT-ROOT-Q.asc', b'SYNTHETIC-NOT-A-SIGNATURE')),
            sidecar=self.json(epoch.SIDECAR, self.sidecar))
        self.admission_pin = self.json(epoch.ADMISSION, self.admission)
        self.repro = dict(schema=epoch.REPRO_SCHEMA, epochAdmissionSHA256=self.admission_pin['sha256'],
                          historyReproduction=historical_repro, context=copy.deepcopy(self.context))
        self.repro_pin = self.json(epoch.REPRODUCTION, self.repro)

    @contextmanager
    def authority_fixture(self):
        # Synthetic consistency boundary, never real-data self authentication.
        with ExitStack() as stack:
            stack.enter_context(self.d.authority_fixture())
            stack.enter_context(mock.patch.object(history.legacy.sys, 'platform', 'linux'))
            stack.enter_context(mock.patch.object(history.legacy.platform, 'machine', return_value='x86_64'))
            stack.enter_context(mock.patch.multiple(epoch, SCHEME=self.context['source_sha'],
                SOURCE69=self.source_digest, CAPTURE_RESULT=self.capture_digest,
                CAPTURE_AUDIT=self.capture_audit_digest, OVERRIDES=self.override_law))
            yield

    def load(self, context='EXTERNAL_DEFAULT', digest='EXTERNAL_DEFAULT'):
        context = self.context if context == 'EXTERNAL_DEFAULT' else context
        digest = self.admission_pin['sha256'] if digest == 'EXTERNAL_DEFAULT' else digest
        with self.authority_fixture():
            return epoch.load_bindings(self.root, epoch.ADMISSION, digest, str(self.root / history.NIX_FORWARDER),
                reproduction_path=epoch.REPRODUCTION, reproduction_sha256=self.repro_pin['sha256'],
                compiler_import_context=context)



class CorpusEpochIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = SyntheticCorpus(cls)

    def test_complete_positive_load_outputs_and_both_final_barriers(self):
        f = self.fixture
        before_history = (f.root / f.d.stage['raw']['result']['path']).read_bytes()
        bindings = f.load()
        self.assertEqual(len(f.source['rows']), 69)
        self.assertEqual(len(f.old_raw), 10086)
        self.assertEqual(len(f.overrides), 7)
        self.assertEqual(len(bindings), 75)
        self.assertEqual(sum(len(b.programs) for b in bindings.values()), 67)
        for ordinal in range(75):
            binding = bindings[f.root / f.d.cohort[ordinal]['original']]
            rust, programs = epoch.expected_outputs(binding)
            self.assertEqual(rust, (f.root / f.sidecar['entries'][ordinal]['rust']['path']).read_bytes())
            self.assertEqual(programs, {Path(pin['path']).name: (f.root / pin['path']).read_bytes()
                for pin in f.sidecar['entries'][ordinal]['programs']})
        self.assertEqual(len(f.runtime['tests']['owned_calls']) + len(f.runtime['tests']['owned_values']), 7)
        with mock.patch.object(history, 'finish_batch', wraps=history.finish_batch) as old_barrier:
            result = epoch.finish_batch(bindings)
            old_barrier.assert_called_once_with(next(iter(bindings.values())).snapshot.old)
        self.assertTrue(result['oldAndNewBarriersVerified'])
        self.assertFalse(result['qualified'])
        self.assertEqual((f.root / f.d.stage['raw']['result']['path']).read_bytes(), before_history)
        self.assertNotEqual(f.source['rows'], f.historical_source69)

    def test_readonly_stager_genuine_loader_and_finally_barrier(self):
        f = self.fixture
        def snapshot():
            return {p.relative_to(f.root).as_posix(): (sha(p.read_bytes()), history.file_state(f.root, {'path': p.relative_to(f.root).as_posix()}))
                    for p in f.root.rglob('*') if p.is_file()}
        before = snapshot()
        args = type('SyntheticArgs', (), dict(epoch_admission=epoch.ADMISSION,
            epoch_admission_sha256=f.admission_pin['sha256'], epoch_reproduction=epoch.REPRODUCTION,
            epoch_reproduction_sha256=f.repro_pin['sha256']))()
        root = stager.payload.Root(f.root)
        try:
            with f.authority_fixture(), mock.patch.object(stager, 'ROOT', f.root), \
                 mock.patch.object(stager, 'git', return_value=(f.context['source_sha'] + '\n').encode()), \
                 mock.patch.object(epoch, 'finish_batch', wraps=epoch.finish_batch) as barrier:
                result = stager.validate_corpus_epoch(root, f.context, args)
                barrier.assert_called_once()
            self.assertEqual(result, dict(corpusBindings=75, compilerExecuted=False, qualified=False,
                scope='ADMITTED_NEW_CORPUS_INPUT_READINESS_ONLY_NOT_COMPARISON'))
        finally:
            root.close()
        self.assertEqual(snapshot(), before)

    def test_synthetic_records_cannot_enter_production_without_test_overrides(self):
        f = self.fixture
        with self.assertRaises(ValueError):
            epoch.load_bindings(f.root, epoch.ADMISSION, f.admission_pin['sha256'],
                str(f.root / history.NIX_FORWARDER), reproduction_path=epoch.REPRODUCTION,
                reproduction_sha256=f.repro_pin['sha256'], compiler_import_context=f.context)

    def test_external_context_and_null_authentication_refuse(self):
        f = self.fixture
        for context in (None, {}, dict(f.context, artifact_id='43'), dict(f.context, source_sha='f' * 40),
                        dict(f.context, run_id='101'), dict(f.context, producer_attempt='2'),
                        dict(f.context, run_attempt='4'), dict(f.context, repository='other/repo'),
                        dict(f.context, system='aarch64-linux')):
            with self.subTest(context=context), self.assertRaises(ValueError):
                f.load(context=context)
        for digest in (None, '', '0' * 64):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                f.load(digest=digest)

    def test_capture_delta_native_and_qualification_joins_refuse(self):
        f = self.fixture
        changes = [('capture_result', lambda v: v['pairs'][74].update(schemeExit=1)),
                   ('capture_result', lambda v: v['observations'][149]['supervision']['cleanup'].update(survivors=[123])),
                   ('delta_extra', lambda v: v.update(scope='RUNTIME_EQUIVALENCE')),
                   ('native_review_extra', lambda v: v.update(inputResultSHA256='0' * 64)),
                   ('runtime', lambda v: v['tests']['owned_values'].pop()),
                   ('runtime', lambda v: v['compiledRust']['owned_values'].update(sha256='0' * 64)),
                   ('qualification_extra', lambda v: v.update(qualifiedFor=['CI_RESULT']))]
        for attribute, change in changes:
            old = copy.deepcopy(getattr(f, attribute))
            try:
                change(getattr(f, attribute)); f.seal()
                with self.subTest(attribute=attribute), mock.patch.object(history, 'finish_batch', wraps=history.finish_batch) as failed_barrier:
                    with self.assertRaises(ValueError):
                        f.load()
                    failed_barrier.assert_called_once()
            finally:
                setattr(f, attribute, old); f.seal()

    def test_formatter_source69_program_and_sparse_override_refusals(self):
        f = self.fixture
        changes = [('job', lambda v: v['phases'][74].update(exit=1)),
                   ('job', lambda v: v['phases'].pop()),
                   ('format_review_extra', lambda v: v.update(jobSHA256='0' * 64)),
                   ('source', lambda v: v['rows'].pop()),
                   ('sidecar', lambda v: v['entries'][5]['programs'].pop()),
                   ('overrides', lambda v: v.pop(next(iter(v))))]
        for attribute, change in changes:
            old = copy.deepcopy(getattr(f, attribute))
            try:
                change(getattr(f, attribute)); f.seal()
                with self.subTest(attribute=attribute), self.assertRaises(ValueError):
                    f.load()
            finally:
                setattr(f, attribute, old); f.seal()

    def test_old_history_cannot_be_bypassed_by_new_admission(self):
        f = self.fixture
        path = f.root / f.d.stage['raw']['terminal']['path']
        before = path.read_bytes()
        try:
            value = json.loads(before); value['terminalExit'] = 0
            path.write_text(json.dumps(value))
            with self.assertRaises(ValueError):
                f.load()
        finally:
            path.write_bytes(before)
        bindings = f.load()
        path = f.root / (history.RAW_ROOT + '/outputs/.fixture-00.compactc.lock')
        try:
            path.write_bytes(b'changed original empty lock')
            with self.assertRaises(ValueError):
                epoch.finish_batch(bindings)
        finally:
            path.write_bytes(b'')

    def test_new_final_barrier_refuses_body_inode_and_namespace_changes(self):
        f = self.fixture
        selected = f.root / f.sidecar['entries'][42]['rust']['path']
        before = selected.read_bytes()
        bindings = f.load()
        try:
            selected.write_bytes(before + b'// drift\n')
            with self.assertRaises(ValueError):
                epoch.finish_batch(bindings)
        finally:
            selected.write_bytes(before)
        bindings = f.load()
        displaced = selected.with_name('synthetic-displaced.rs')
        selected.rename(displaced)
        try:
            selected.write_bytes(before)
            with self.assertRaises(ValueError):
                epoch.finish_batch(bindings)
        finally:
            selected.unlink(); displaced.rename(selected)
        bindings = f.load()
        extra = f.root / (epoch.PREFIX + 'synthetic/undeclared.json')
        try:
            extra.write_bytes(b'{}\n')
            with self.assertRaises(ValueError):
                epoch.finish_batch(bindings)
            with self.assertRaises(ValueError):
                f.load()
        finally:
            extra.unlink()


if __name__ == '__main__':
    unittest.main()
