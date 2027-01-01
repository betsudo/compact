#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Synthetic service ZIP custody and refusal tests for the PR841 handoff."""

import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import zipfile

import source430_pr841_transfer as transfer


CONTEXT = dict(repository='betsudo/compact', source_sha='a' * 40,
               system='x86_64-linux', run_id='123456', run_attempt='2',
               producer_attempt='2', artifact_id='7654321')


def fixture(path, *, omit=None, duplicate=None, mode=0o644):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(transfer.MEMBERS):
            if name == omit:
                continue
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(info, name.encode())
        if duplicate:
            info = zipfile.ZipInfo(duplicate)
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(info, b'collision')


def custody(path, context=CONTEXT, service_head=None):
    raw = path.read_bytes()
    name = transfer.ARTIFACT_TEMPLATE.format(**context)
    service_head = service_head or context['source_sha']
    artifact = dict(id=12, name=name, expired=False, size_in_bytes=len(raw),
                    digest='sha256:' + hashlib.sha256(raw).hexdigest(),
                    workflow_run=dict(id=int(context['run_id']),
                                      head_sha=service_head))
    run = dict(id=int(context['run_id']), run_attempt=2,
               head_sha=service_head, path=transfer.scope.WORKFLOW,
               event='workflow_dispatch', status='in_progress',
               repository=dict(full_name='betsudo/compact'))
    job = dict(id=919, name=transfer.PRODUCER_JOB,
               run_id=int(context['run_id']), run_attempt=2,
               head_sha=service_head, runner_id=3, labels=['ubuntu-latest'],
               status='completed', conclusion='success')
    jobs = dict(total_count=1, jobs=[job])
    return artifact, run, jobs


class TransferTest(unittest.TestCase):
    def test_workflow_pack_uses_repository_tooling_import_root(self):
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/build-compiler.yml').read_text()
        self.assertIn(
            'PYTHONPATH=tools/compact-rust-backend /usr/bin/python3.14 -B '
            '.github/scripts/source430_pr841_transfer.py pack', workflow)

    def test_workflow_exposes_api_form_of_independent_artifact_digest(self):
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/build-compiler.yml').read_text()
        self.assertIn(
            'pr841-artifact-digest: sha256:${{ '
            'steps.pr841-source430-custody.outputs.artifact-digest }}', workflow)
        self.assertEqual(workflow.count(
            'PR841_SOURCE430_ARTIFACT_DIGEST: '
            '${{ needs.fixture-freshness.outputs.pr841-artifact-digest }}'), 2)
        with self.assertRaisesRegex(ValueError, 'independent upload-artifact digest required'):
            self.verify(digest=hashlib.sha256(self.path.read_bytes()).hexdigest())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'fixture.zip'
        fixture(self.path)
        self.context = copy.deepcopy(CONTEXT)
        self.artifact, self.run, self.jobs = custody(self.path)

    def verify(self, artifact=None, run=None, jobs=None, digest=None):
        return transfer.service(self.temp.name, self.context, '12',
            digest or self.artifact['digest'],
            artifact or self.artifact, run or self.run, jobs or self.jobs,
            self.path)

    def test_synthetic_service_and_exact_members(self):
        receipt = self.verify()
        self.assertEqual(receipt['artifact']['name'],
                         transfer.ARTIFACT_TEMPLATE.format(**CONTEXT))
        self.assertEqual(receipt['producer']['conclusion'], 'success')
        self.assertEqual(set(transfer.members(self.path)), transfer.MEMBERS)
        self.assertEqual(len(transfer.MEMBERS), 18)

    def test_fixture_source_v2_uses_producer_body_and_refuses_other_bytes(self):
        producer = b'{"job":"fixture"}\n'
        consumer = b'{"job":"native"}\n'
        source = transfer.pin(transfer.NATIVE_REPRO, producer)
        admission = {'qualification': {'nativeSourceV2': source}}
        bodies = {transfer.NATIVE_REPRO: producer}
        self.assertEqual(transfer.fixture_native_source(admission, bodies),
                         (source, producer))
        self.assertNotEqual(producer, consumer)
        with self.assertRaisesRegex(ValueError, 'fixture Source-v2 body differs'):
            transfer.fixture_native_source(admission,
                                           {transfer.NATIVE_REPRO: consumer})
        wrong = copy.deepcopy(admission)
        wrong['qualification']['nativeSourceV2']['path'] = 'other.json'
        with self.assertRaisesRegex(ValueError, 'fixture Source-v2 body differs'):
            transfer.fixture_native_source(wrong, bodies)
        fixture(self.path, omit=transfer.NATIVE_REPRO)
        with self.assertRaises(ValueError):
            transfer.members(self.path)
        fixture(self.path, duplicate=transfer.NATIVE_REPRO)
        with self.assertRaises(ValueError):
            transfer.members(self.path)

    def test_pack_retains_only_pinned_fixture_source_v2(self):
        base = Path(self.temp.name).resolve()
        root, inputs, receipts = (base / name for name in ('root', 'inputs', 'receipts'))
        for directory in (root, inputs, receipts):
            directory.mkdir()
        producer = b'{"schema":"fixture-source-v2"}\n'
        source_pin = transfer.pin(transfer.NATIVE_REPRO, producer)
        admission = {'qualification': {'nativeSourceV2': source_pin}}
        for name in sorted(transfer.MEMBERS - {transfer.RECEIPT}):
            directory = inputs if name in transfer.STATIC else root
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            body = (producer if name == transfer.NATIVE_REPRO else
                    (json.dumps(admission) + '\n').encode()
                    if name == transfer.render.FUTURE[0] else name.encode())
            path.write_bytes(body)
        outputs = {name: transfer.pin(name, (root / name).read_bytes())
                   for name in transfer.render.FUTURE}
        receipt = dict(schema='root-delegated-pr841-runtime120-hydration-caller-receipt/v1',
                       context=self.context, qualified=False, source430Issued=False,
                       outputs=outputs)
        (receipts / transfer.RECEIPT).write_text(json.dumps(receipt) + '\n')
        static = copy.deepcopy(transfer.render.STATIC_TRANSPORT)
        for key, name in (('staticArchive', transfer.STATIC[0]),
                          ('staticIndex', transfer.STATIC[1])):
            static[key] = transfer.pin(name, (inputs / name).read_bytes())
        with mock.patch.dict(transfer.render.STATIC_TRANSPORT, static, clear=True), \
                mock.patch.dict(os.environ, {'GITHUB_JOB': transfer.scope.JOB}):
            output = base / 'first'
            manifest = transfer.pack(root, inputs, receipts, output, self.context)
            self.assertEqual((output / transfer.NATIVE_REPRO).read_bytes(), producer)
            self.assertEqual(manifest['members'][transfer.NATIVE_REPRO], source_pin)
            (root / transfer.NATIVE_REPRO).write_bytes(b'{"schema":"native-job"}\n')
            with self.assertRaisesRegex(ValueError, 'Software pin changed'):
                transfer.pack(root, inputs, receipts, base / 'second', self.context)

    def test_service_refuses_other_run_head_attempt_job_and_digest(self):
        for field, changed in [('id', 123457), ('run_attempt', 3),
                               ('head_sha', 'b' * 40),
                               ('path', '.github/workflows/other.yml'),
                               ('status', 'queued'), ('event', 'other')]:
            with self.subTest(run=field):
                value = copy.deepcopy(self.run)
                value[field] = changed
                with self.assertRaises(ValueError):
                    self.verify(run=value)
        for field, changed in [('run_id', 123457), ('run_attempt', 3),
                               ('runner_id', 0), ('labels', ['other']),
                               ('head_sha', 'b' * 40),
                               ('conclusion', 'failure'), ('status', 'in_progress'),
                               ('name', 'other job')]:
            with self.subTest(job=field):
                value = copy.deepcopy(self.jobs)
                value['jobs'][0][field] = changed
                with self.assertRaises(ValueError):
                    self.verify(jobs=value)
        with self.assertRaises(ValueError):
            self.verify(digest='sha256:' + '0' * 64)

    def test_pr_merge_commit_binds_service_branch_head_and_exact_parents(self):
        repo = Path(self.temp.name)
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        tree = subprocess.check_output(['git', '-C', str(repo), 'mktree'], input=b'').decode().strip()
        env = dict(os.environ, GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='test@example.com',
                   GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='test@example.com')
        def commit(label, *parents):
            argv = ['git', '-C', str(repo), 'commit-tree', tree]
            for parent in parents:
                argv.extend(['-p', parent])
            return subprocess.check_output(argv, input=label.encode(), env=env).decode().strip()
        base = commit('base')
        head = commit('head', base)
        merge = commit('merge', base, head)
        self.context['source_sha'] = merge
        self.artifact, self.run, self.jobs = custody(self.path, self.context, head)
        self.run.update(event='pull_request', pull_requests=[dict(
            head=dict(sha=head), base=dict(sha=base))])
        self.assertEqual(self.verify()['producer']['headSHA'], head)
        for mutation in (dict(head_sha=merge),
                         dict(pull_requests=[dict(head=dict(sha=base), base=dict(sha=head))]),
                         dict(pull_requests=[])):
            with self.subTest(mutation=mutation):
                bad = copy.deepcopy(self.run)
                bad.update(mutation)
                with self.assertRaises((ValueError, AssertionError)):
                    self.verify(run=bad)
        bad = copy.deepcopy(self.artifact)
        bad['workflow_run']['head_sha'] = merge
        with self.assertRaises(ValueError):
            self.verify(artifact=bad)

    def test_service_refuses_artifact_id_name_size_and_head(self):
        for change in (dict(id=13), dict(name='fixture-lanes-legacy'),
                       dict(size_in_bytes=self.artifact['size_in_bytes'] + 1),
                       dict(expired=True), dict(digest='sha256:' + '0' * 64),
                       dict(workflow_run=dict(id=123456, head_sha='b' * 40))):
            with self.subTest(change=change):
                value = copy.deepcopy(self.artifact)
                value.update(change)
                with self.assertRaises(ValueError):
                    self.verify(artifact=value)

    def test_zip_refuses_missing_duplicate_mode_and_unknown(self):
        name = next(iter(sorted(transfer.MEMBERS)))
        for mutation in (dict(omit=name), dict(duplicate=name), dict(mode=0o777),
                         dict(duplicate='../escape')):
            with self.subTest(mutation=mutation):
                fixture(self.path, **mutation)
                with self.assertRaises(ValueError):
                    transfer.members(self.path)

    def test_unsigned_candidate_fails_before_api(self):
        called = []
        with self.assertRaises(ValueError):
            transfer.candidate(Path(self.temp.name), {}, {}, CONTEXT,
                api=lambda path: called.append(path), check=lambda: None)
        self.assertEqual(called, [])

    def test_zip_reads_allow_access_time_change_only(self):
        state = self.path.lstat()
        os.utime(self.path, ns=(state.st_mtime_ns - 86400 * 10**9,
                                state.st_mtime_ns))
        before = self.path.lstat()
        receipt = self.verify()
        transfer.members(self.path)
        after = self.path.lstat()
        if before.st_atime_ns != after.st_atime_ns:
            self.assertNotEqual(before, after)
        access_only = SimpleNamespace(**{
            name: getattr(after, name) for name in (
                'st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_uid', 'st_gid',
                'st_size', 'st_mtime_ns', 'st_ctime_ns')},
            st_atime_ns=after.st_atime_ns - 86400 * 10**9)
        self.assertEqual(transfer.zip_identity(access_only),
                         transfer.zip_identity(after))
        transfer.require_unchanged_zip(
            self.path, before, receipt['artifact']['sha256'])

    def test_zip_second_read_refuses_replacement_and_mutation(self):
        for mutation in ('replacement', 'mode', 'mtime', 'body'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'fixture.zip'
                fixture(path)
                before = path.lstat()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if mutation == 'replacement':
                    replacement = Path(directory) / 'replacement.zip'
                    fixture(replacement)
                    os.replace(replacement, path)
                elif mutation == 'mode':
                    path.chmod(0o600)
                elif mutation == 'mtime':
                    os.utime(path, ns=(before.st_atime_ns,
                                       before.st_mtime_ns + 10**9))
                else:
                    with path.open('r+b') as stream:
                        stream.write(b'X')
                with self.assertRaisesRegex(ValueError,
                        'PR841 fixture ZIP (identity|digest) changed'):
                    transfer.require_unchanged_zip(path, before, digest)


if __name__ == '__main__':
    unittest.main()
