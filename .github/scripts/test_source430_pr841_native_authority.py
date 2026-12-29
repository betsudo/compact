#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Source-only refusal controls for the separate PR841 native caller.

The signed positive route is reserved for the final native x86 workflow.
"""

import ast
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ENTRY = HERE / 'source430_pr841_native_entry.py'
CALLER = HERE / 'authorize_source430_pr841_inputs.py'
LEGACY = HERE / 'authorize_current_emission_corpus.py'
sys.path.insert(0, str(ROOT / 'tools/compact-rust-backend'))
import source430_pr841_policy as scope
import source430_pr841_render as render
import current_emission_history_bridge as bridge
import test_source430_pr841_render as render_fixture


def selected(path, names):
    tree = ast.parse(path.read_bytes())
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    namespace = {'__builtins__': __builtins__, 'scope': scope}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


def assignments(path):
    out = {}
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    return out


def pin(path, raw=b'x'):
    return dict(path=path, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class Pr841NativeAuthority(unittest.TestCase):
    def setUp(self):
        self.pins = assignments(ENTRY)['PINS']
        self.entry = pin('.github/scripts/source430_pr841_native_entry.py')
        self.d = selected(CALLER, {'need', 'pin', 'policy_contract', 'source_manifest',
                                   'current_source_roles'})
        self.d.update(assignments(CALLER))
        self.d.update(re=re, stat=stat, os=os, scope=scope, pr841=render,bridge=bridge,
                      gate=SimpleNamespace(SIDECAR='static-sidecar.json'),
                      legacy=SimpleNamespace(TOOLS={'git': '/usr/bin/git'}),
                      _boot=SimpleNamespace(entry_pin=self.entry,
                          code_pins=lambda: self.pins,
                          python_contract=lambda: {'fixed': True}),
                      PYTHON={'fixed': True}, KEY='key.asc', KEY_SHA='a'*64,
                      EXCLUDED=['PROOF', 'SDK_MATRIX', 'NATIVE_LINUX_RESULT',
                                'CI_RESULT', 'MERGE', 'FULL_DEFAULT_NIX_SUITE'],
                      SCHEMA=scope.SUBJECT_SCHEMA, SOURCE69=scope.SOURCE69,
                      INPUTS={'staticArchive','staticIndex','staticTemplate','expectedRoles',
                              'archivedCapture','captureIndex','runtimeWrapper','sidecar'},
                      ARCHIVE=render.STATIC_TRANSPORT['staticArchive'],
                      INDEX=render.STATIC_TRANSPORT['staticIndex'],
                      SELF='.github/scripts/authorize_source430_pr841_inputs.py',
                      v2=SimpleNamespace(relative=lambda path: path))
        self.d['KEY_SHA'] = hashlib.sha256(b'key').hexdigest()
        static = {name: pin(name+'.json') for name in self.d['INPUTS']}
        static.update(staticArchive=self.d['ARCHIVE'], staticIndex=self.d['INDEX'])
        self.subject = dict(schema=scope.SUBJECT_SCHEMA,profile=scope.PROFILE,
            repository=scope.REPOSITORY,grant=render.GRANT,
            workflow=dict(path=scope.WORKFLOW,job=scope.JOB,bytes=1,sha256='b'*64),
            source69SHA256=scope.SOURCE69,runtime120SHA256=render.RUNTIME120,
            inputs=static,expectedRoles=static['expectedRoles'],
            sourceCandidate=pin('source-candidate.json'),notQualifiedFor=self.d['EXCLUDED'],
            bootstrap=self.entry,caller=self.pins[self.d['SELF']],
            code={k:v for k,v in self.pins.items() if k!=self.d['SELF']},
            python={'fixed': True},systemTools={'git':'/usr/bin/git'},
            key=pin('key.asc',b'key'),events=scope.EVENTS,
            historyBridge=bridge.activation(),
            currentReadableRust75=bridge.readable75_contract(),
            authorizedActions=['AUTHORIZE_EXACT_INPUT_CONSISTENCY_DIGESTS'],
            qualifiedFor=['CURRENT75_BYTE_EQUALITY_INPUTS'])
        self.env=dict(GITHUB_ACTIONS='true',GITHUB_REPOSITORY=scope.REPOSITORY,
            GITHUB_JOB=scope.JOB,GITHUB_EVENT_NAME='workflow_dispatch',
            GITHUB_REF='refs/heads/pr841',
            GITHUB_WORKFLOW_REF=scope.REPOSITORY+'/'+scope.WORKFLOW+'@refs/heads/pr841')

    def check(self, subject=None, env=None):
        return self.d['policy_contract'](self.subject if subject is None else subject,
            b'key',self.env if env is None else env,lambda value: b'x')

    def test_separate_code_pin_and_audience_refusals(self):
        self.check()
        for key, value in (('schema','old'),('profile','pr831-cohort-v1'),
                           ('grant','PROOF'),('bootstrap',{}),('caller',{}),
                           ('code',{}),('key',{}),('python',{}),('systemTools',{}),
                           ('historyBridge',{}),('currentReadableRust75',{}),
                           ('expectedRoles',{}),('runtime120SHA256','0'*64),
                           ('qualifiedFor',['PROOF'])):
            with self.subTest(key=key):
                changed=copy.deepcopy(self.subject);changed[key]=value
                with self.assertRaises(ValueError):self.check(changed)
        for key,value in (('GITHUB_JOB','other'),('GITHUB_EVENT_NAME','push'),
                          ('GITHUB_WORKFLOW_REF','other')):
            with self.subTest(key=key):
                env=dict(self.env);env[key]=value
                with self.assertRaises(ValueError):self.check(env=env)

    def test_code_pin_records_match_actual_source(self):
        for name, value in self.pins.items():
            raw=(ROOT/name).read_bytes()
            self.assertEqual(value,pin(name,raw))
        self.assertNotIn('.github/scripts/authorize_source430_inputs.py',self.pins)
        self.assertIn('tools/compact-rust-backend/source430_pr841_render.py',self.pins)

    def test_complete_69_plus_120_roles_and_changed_input_refusals(self):
        candidate=json.loads((ROOT/'tools/compact-rust-backend/tests/current-readable-raw-v3/source-candidate.json').read_bytes())
        compiler=json.loads((ROOT/'.github/scheme-ci/current.json').read_bytes())['source69']
        compiler=[{k:r[k]for k in ('path','bytes','sha256')}for r in compiler]
        rows={r['path']:dict(r,mode=0o644,role='verifier')for r in compiler}
        rows.update({r['path']:dict(path=r['path'],bytes=r['bytes'],sha256=r['sha256'],
                                    mode=int(r['mode'],8),role='verifier')
                     for r in candidate['runtimePins']})
        current={'rows':list(rows.values())}
        self.d['current_source_roles'](current,compiler,candidate)
        for target in (compiler[0]['path'],candidate['runtimePins'][0]['path']):
            with self.subTest(target=target):
                changed=copy.deepcopy(current)
                next(r for r in changed['rows']if r['path']==target)['sha256']='0'*64
                with self.assertRaises(ValueError):
                    self.d['current_source_roles'](changed,compiler,candidate)

    def test_missing_source_candidate_refuses_before_archive_install(self):
        candidate='tools/compact-rust-backend/tests/current-readable-raw-v3/source-candidate.json'
        mandatory=set(self.pins)|{self.entry['path'],'key.asc','static-sidecar.json',
            '.github/scheme-ci/current.json',scope.WORKFLOW,scope.FUTURE_SUBJECT,
            scope.FUTURE_SIGNATURE,scope.FUTURE_ROLES}|{p['path']for p in bridge.AUTHORITY_PINS}
        mandatory.discard(candidate)
        roles={path:'verifier'for path in mandatory}
        roles['consumer.compact']='consumer'
        for index in range(146-len(roles)):
            roles[f'other-{index}.py']='consumer'
        def must_not_read(*_args):
            self.fail('source bytes were read before candidate role refusal')
        with self.assertRaisesRegex(ValueError,'omits Code, key, sidecar or policy'):
            self.d['source_manifest'](None,roles,'0'*40,must_not_read,must_not_read,
                                      candidate_path=candidate)
        tree=ast.parse(CALLER.read_bytes())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        lines={ast.unparse(n.func):n.lineno for n in ast.walk(main)
               if isinstance(n,ast.Call) and ast.unparse(n.func) in
               ('source_manifest','transport.install_stream')}
        self.assertLess(lines['source_manifest'],lines['transport.install_stream'])

    def test_native_entry_refuses_non_native_platform(self):
        result=subprocess.run([sys.executable,'-I','-S','-B',str(ENTRY),'hydrate'],
                              capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('native Linuxx86',result.stderr)

    def test_closed_consume_argument_roster_refuses_duplicates_and_writes(self):
        selected_entry=selected(ENTRY,{'consume_arguments','require'})
        selected_entry.update(os=os,ROOT=ROOT)
        path='tools/compact-rust-backend/tests/current-emission-corpus-source430/'
        values={
            '--current-emission-schema':'corpus-pr841-runtime120-v1',
            '--fixture-source':'current',
            '--current-emission-admission':path+'admission.json',
            '--current-emission-admission-sha256':'a'*64,
            '--current-emission-v2-map':path+'authority/qualification-map.json',
            '--current-emission-v2-map-sha256':'b'*64,
            '--current-emission-reproduction-admission':path+'reproduction.json',
            '--current-emission-reproduction-admission-sha256':'c'*64,
            '--current-emission-compiler-import-context':'{}',
            '--current-emission-source430-inputs-root':'/tmp/pr841-inputs',
            '--current-emission-caller-receipt-root':'/tmp/pr841-caller',
            '--current-emission-caller-receipt-path':'caller-receipt.json',
            '--current-emission-caller-receipt-sha256':'d'*64,
            '--current-emission-consumer-evidence-root':'/tmp/pr841-consumer',
            '--rustfmt':'/usr/bin/rustfmt',
            '--retain-output':'/tmp/pr841-output',
        }
        args=['--current-readable75']
        for key,value in values.items():args.extend((key,value))
        with mock.patch.dict(os.environ,{'COMPACTC':'/nix/store/unit-compactc'}):
            self.assertEqual(selected_entry['consume_arguments'](args)[
                '--current-emission-schema'],'corpus-pr841-runtime120-v1')
            for tail in (['--current-emission-schema','legacy-v1'],
                         ['--fixture-source','original'],
                         ['--current-readable75'],['--update'],['--only','fixture-0']):
                with self.subTest(tail=tail),self.assertRaises(ValueError):
                    selected_entry['consume_arguments'](args+tail)
            nested=list(args)
            nested[nested.index('--retain-output')+1]='/tmp/pr841-inputs/output'
            with self.assertRaisesRegex(ValueError,'disjoint PR841'):
                selected_entry['consume_arguments'](nested)
        with mock.patch.dict(os.environ,{'COMPACTC':'relative-compactc'}):
            with self.assertRaisesRegex(ValueError,'absolute Source-v2 compiler'):
                selected_entry['consume_arguments'](args)

    def test_fixed_key_signature_rejects_changed_subject(self):
        # Exercise the production verifier that the PR841 caller invokes,
        # without constructing a synthetic PR841 Root signature.
        tools={name:shutil.which(name)for name in ('gpg','gpgv')}
        if not all(tools.values()):self.skipTest('GPG tools unavailable')
        spec=importlib.util.spec_from_file_location('pr841_payload',
            HERE/'current_emission_payload.py')
        payload=importlib.util.module_from_spec(spec);spec.loader.exec_module(payload)
        verifier=selected(LEGACY,{'verify_policy','require','sha'})
        verifier.update(subprocess=subprocess,TOOLS=tools,
            SIGNER='F8851C118C66BF98DB9B1B5DB75A9FB8C6327844',
            KEY_SHA=hashlib.sha256((ROOT/'.github/keys/ledger9-vector-source-signing.asc').read_bytes()).hexdigest())
        writer=selected(CALLER,{'write','need','sha'})
        writer['hashlib']=hashlib
        writer.update(os=os,stat=stat,payload=payload)
        raw=(ROOT/'.github/current75-corpus/delegation.json').read_bytes()
        signature=(ROOT/'.github/current75-corpus/delegation.json.asc').read_bytes()
        key=(ROOT/'.github/keys/ledger9-vector-source-signing.asc').read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            home=payload.Root(Path(directory).resolve(strict=True))
            try:
                with self.assertRaises(ValueError):
                    verifier['verify_policy'](SimpleNamespace(write=writer['write']),
                        home,key,raw+b' ',signature)
            finally:home.close()

    def test_signature_precedes_archive_install_and_render(self):
        tree=ast.parse(CALLER.read_bytes())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        calls={}
        for node in ast.walk(main):
            if isinstance(node,ast.Call):
                try:name=ast.unparse(node.func)
                except ValueError:continue
                calls.setdefault(name,[]).append(node.lineno)
        self.assertLess(calls['legacy.verify_policy'][0],calls['transport.install_stream'][0])
        self.assertLess(calls['legacy.verify_policy'][0],calls['pr841.render'][0])

    def test_candidate_seven_body_install_is_exclusive_and_exact(self):
        # Test the caller's actual physical writer with an unqualified pure
        # candidate. This does not simulate a signed native authority.
        args=render_fixture.fixture();result=render.render(**args)
        render.validate(result,expected_roles=args['expected_roles'])
        spec=importlib.util.spec_from_file_location('pr841_payload',
            HERE/'current_emission_payload.py')
        payload=importlib.util.module_from_spec(spec);spec.loader.exec_module(payload)
        writer=selected(CALLER,{'write','need','sha'})
        writer.update(os=os,stat=stat,hashlib=hashlib,payload=payload)
        with tempfile.TemporaryDirectory() as directory:
            root=payload.Root(Path(directory).resolve(strict=True))
            try:
                for name,raw in result['bodies'].items():
                    self.assertEqual(writer['write'](root,name,raw,set(render.FUTURE)),
                                     render.pin(name,raw))
                    self.assertEqual(root.read(name,root.files[name])[0],raw)
                with self.assertRaises(OSError):
                    writer['write'](root,render.FUTURE[0],b'changed',set(render.FUTURE))
            finally:root.close()


class Pr841RetainedEntryLaunch(unittest.TestCase):
    """Exercise the literal workflow launcher with ordinary synthetic entries."""

    @classmethod
    def setUpClass(cls):
        workflow = (ROOT / '.github/workflows/build-compiler.yml').read_text()
        pattern = (r"/usr/bin/python3\.14 -I -S -B -c '\n(.*?)\n          ' "
                   r'"\$PWD/\.github/scripts/source430_pr841_native_entry\.py" '
                   r"'([0-9a-f]{64})' (hydrate|consume)")
        routes = re.findall(pattern, workflow, re.S)
        if len(routes) != 2:
            raise AssertionError('both Source430 workflow launch routes required')
        cls.launches = {action: textwrap.dedent(code) for code, digest, action in routes}
        assert set(cls.launches) == {'hydrate', 'consume'}
        assert len({code for code in cls.launches.values()}) == 1
        assert {digest for _, digest, _ in routes} == {
            hashlib.sha256(ENTRY.read_bytes()).hexdigest()}

    def run_entry(self, action, path, expected, *args):
        return subprocess.run([sys.executable, '-I', '-S', '-B', '-c',
            self.launches[action], str(path), expected, action, *args],
            capture_output=True, text=True, timeout=15)

    def test_both_routes_preserve_entry_contract(self):
        body = (b'import os,sys\n'
                b'print(__name__, __file__, os.getcwd(), sys.argv[1:])\n'
                b'raise SystemExit(0)\n')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / 'entry.py'
            path.write_bytes(body)
            path.chmod(0o644)
            digest = hashlib.sha256(body).hexdigest()
            for action in ('hydrate', 'consume'):
                with self.subTest(action=action):
                    result = self.run_entry(action, path, digest, '--value', 'x')
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(str(path), result.stdout)
                    self.assertIn(str([action, '--value', 'x']), result.stdout)

    def test_reviewed_entry_bytes_reach_native_platform_refusal(self):
        digest = hashlib.sha256(ENTRY.read_bytes()).hexdigest()
        for action in ('hydrate', 'consume'):
            with self.subTest(action=action):
                result = self.run_entry(action, ENTRY, digest)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('native Linuxx86', result.stderr)
                self.assertEqual(result.stdout, '')

    def test_changed_missing_symlink_and_rename_refuse_before_output(self):
        body = b'print("AUTHORIZED_OUTPUT")\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / 'entry.py'
            path.write_bytes(body)
            path.chmod(0o644)
            digest = hashlib.sha256(body).hexdigest()
            for action in ('hydrate', 'consume'):
                with self.subTest(action=action):
                    path.write_bytes(b'print("FORGED_____OUTPUT")\n')
                    result = self.run_entry(action, path, digest)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, '')
                    path.unlink()
                    result = self.run_entry(action, path, digest)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, '')
                    target = root / 'target.py'
                    target.write_bytes(body)
                    path.symlink_to(target)
                    result = self.run_entry(action, path, digest)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, '')
                    path.unlink()
                    path.write_bytes(body)
                    path.chmod(0o644)
                    ready = root / 'ready'
                    go = root / 'go'
                    racing = (b'import pathlib,time\n'
                              + f'pathlib.Path({str(ready)!r}).touch()\n'.encode()
                              + f'while not pathlib.Path({str(go)!r}).exists(): time.sleep(0.01)\n'.encode()
                              + b'print("AUTHORIZED_OUTPUT")\nraise SystemExit(7)\n')
                    path.write_bytes(racing)
                    race_digest = hashlib.sha256(racing).hexdigest()
                    process = subprocess.Popen([sys.executable, '-I', '-S', '-B', '-c',
                        self.launches[action], str(path), race_digest, action],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    try:
                        for _ in range(300):
                            if ready.exists():
                                break
                            time.sleep(0.01)
                        self.assertTrue(ready.exists(), 'entry did not reach rename window')
                        path.rename(root / 'moved.py')
                        path.write_bytes(body)
                        path.chmod(0o644)
                        go.touch()
                        stdout, stderr = process.communicate(timeout=10)
                        self.assertNotEqual(process.returncode, 0, stderr)
                        self.assertEqual(stdout, '')
                        self.assertIn('rebound', stderr)
                    finally:
                        process.kill() if process.poll() is None else None
                        process.communicate()
                        ready.unlink(missing_ok=True)
                        go.unlink(missing_ok=True)
                        (root / 'moved.py').unlink(missing_ok=True)


if __name__=='__main__':unittest.main()
