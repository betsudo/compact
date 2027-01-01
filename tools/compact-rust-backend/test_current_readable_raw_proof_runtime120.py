#!/usr/bin/env python3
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

"""Fail-closed routes and physical selection for the signed PR841 RAW policy."""

import ast
import copy
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import current_readable_raw_proof_runtime120 as proof
import local_parity_gate as parity
import proof_commands


ROOT = proof.ROOT
ROUTE = ROOT / 'tools/compact-rust-backend/check_vector_component_products_proof.py'


class Runtime120ProofInputSelection(unittest.TestCase):
    def test_rust_build_grant_matches_signed_selector(self):
        body = (ROOT / 'tools/compact-rust-proof-smoke/build.rs').read_text()
        grants = re.findall(
            r'assert_eq!\(\s*report\["grant"\],\s*"([^"]+)"\s*\);', body
        )
        self.assertEqual(grants, [proof.GRANT])

    def test_signed_current_formatted_comparison_accepts_and_refuses_changed_roles(self):
        baseline = (ROOT / 'tools/compact-rust-backend/tests/effectful-return-current-typed-ledger9-artifacts.json').read_bytes()
        historical = 'tests-rust-backend/effectful-return-oracle/lib.rs'
        current = 'tools/compact-rust-backend/tests/current-readable-raw-v1/bodies/02.formatted.rs'
        def pin(path):
            body = (ROOT / path).read_bytes()
            return {'path': path, 'bytes': len(body),
                    'sha256': hashlib.sha256(body).hexdigest(), 'mode': '100644'}
        old_pin, current_pin = pin(historical), pin(current)
        table = {'owners': [{'id': 'typed:effectful-return',
                             'baseline': {'sha256': hashlib.sha256(baseline).hexdigest()},
                             'sourceID': 'current75-52'}],
                 'sources': [{'id': 'current75-52', 'currentFormatted': current_pin}]}
        with patch.object(proof, 'selected', return_value=True), \
             patch.object(proof, '_signed_selection', return_value=(table, b'signed', [])):
            self.assertEqual(proof.expected_formatted('typed:effectful-return', baseline, old_pin),
                             (ROOT / current).read_bytes())
            with self.assertRaisesRegex(ValueError, 'v3 RAW owner'):
                proof.expected_formatted('typed:wrong', baseline, old_pin)
            with self.assertRaisesRegex(ValueError, 'v3 RAW owner'):
                proof.expected_formatted('typed:effectful-return', baseline + b'changed', old_pin)
            changed = dict(current_pin, sha256='0' * 64)
            table['sources'][0]['currentFormatted'] = changed
            with self.assertRaises(ValueError):
                proof.expected_formatted('typed:effectful-return', baseline, old_pin)
            table['sources'][0]['currentFormatted'] = current_pin
            with self.assertRaises(ValueError):
                proof.expected_formatted('typed:effectful-return', baseline,
                                         dict(old_pin, sha256='0' * 64))

    def route(self, *extra):
        with tempfile.TemporaryDirectory(prefix='pr841-raw-route-') as directory:
            output = Path(directory) / 'proof-output'
            command = [sys.executable, '-B', str(ROUTE),
                       '--compiler-receipt', str(Path(directory) / 'absent-recipe.json'),
                       '--ts-runtime', str(Path(directory) / 'absent-runtime'),
                       '--zkir', str(Path(directory) / 'absent-zkir'),
                       '--output', str(output), *extra]
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
            env.pop(proof.MARKER, None)
            result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                                    text=True, timeout=45)
            self.assertFalse(output.exists(), 'refusal must precede proof output creation')
            return result

    def test_missing_policy_and_signature_refuse_before_input_census(self):
        absent = str(Path(proof.POLICY).with_name('absent-selection-authority.json'))
        self.assertFalse((ROOT / absent).exists())
        with patch.object(proof, 'POLICY', absent):
            with self.assertRaisesRegex(ValueError, 'distinct signed PR841 RAW proof-input policy required'):
                proof._signed_selection()
        with patch.object(proof, 'SIGNATURE', absent):
            with self.assertRaisesRegex(ValueError, 'distinct signed PR841 RAW proof-input policy required'):
                proof._signed_selection()

    def test_signed_policy_inspection_binds_subject_and_all_selected_inputs(self):
        subject = (ROOT / proof.POLICY).read_bytes()
        digest = hashlib.sha256(subject).hexdigest()
        self.assertEqual(digest, 'e7db6704f88024c43240752bd7dbf9577525c941f2f78f1b1f0ade1f50f2e380')
        with patch.dict(os.environ, {proof.MARKER: proof.PREFIX + digest}):
            inspection = proof.inspect_authority()
        self.assertEqual(inspection['grant'], proof.GRANT)
        self.assertEqual(len(inspection['inputs']), 1142)
        self.assertEqual(len(inspection['members']), 82)
        self.assertIn(proof.POLICY, {row['path'] for row in inspection['inputs']})
        self.assertIn(proof.SIGNATURE, {row['path'] for row in inspection['inputs']})

    def test_new_profile_requires_explicit_selection(self):
        result = self.route('--current-readable-raw-profile', proof.PROFILE)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('requires explicit --current-readable-raw', result.stderr)

    def test_old_profile_still_refuses_changed_live_runtime(self):
        result = self.route('--current-readable-raw')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('physical current RAW pin identity differs', result.stderr)

    def test_changed_runtime_or_owner_roster_refuses_before_policy(self):
        table, roles = proof.outputs._v3_table()
        projected = {'status': 'UNARMED_DATA_REVIEWED',
                     'counts': {'compilerSources': 69, 'runtimeSources': 120,
                                'contextSources': 189}}
        with patch.object(proof.outputs, '_v3_table', return_value=(table, roles)), \
             patch.object(proof.view, 'validate', return_value=dict(
                 projected, counts=dict(projected['counts'], runtimeSources=119))):
            with self.assertRaisesRegex(ValueError, '69\\+120 RAW source roster'):
                proof._input_roster()
        changed = copy.deepcopy(table)
        changed['owners'].pop()
        with patch.object(proof.outputs, '_v3_table', return_value=(changed, roles)), \
             patch.object(proof.view, 'validate', return_value=projected):
            with self.assertRaisesRegex(ValueError, 'RAW source roster'):
                proof._input_roster()

    def test_mixed_inherited_epoch_refuses_without_setting_marker(self):
        table = {'owners': [{}] * 25}
        env = {proof.MARKER: proof.old.TABLE_SHA256}
        with patch.object(proof, '_signed_selection', return_value=(table, b'subject', [])):
            with self.assertRaisesRegex(ValueError, 'inherited current RAW epoch differs'):
                proof.activate(True, env)
        self.assertEqual(env[proof.MARKER], proof.old.TABLE_SHA256)

    def test_new_marker_dispatches_cargo_and_requires_native_family_profile(self):
        marker = proof.PREFIX + '0' * 64
        previous = parity._RAW_AUTHORITY
        parity._RAW_AUTHORITY = None
        try:
            with patch.dict(os.environ, {proof.MARKER: marker}), \
                 patch.object(proof, 'selected', return_value=True):
                self.assertIs(parity._current_raw_authority(), proof)
                owner = [sys.executable, 'check_stateful_product_vector_widening.py']
                with self.assertRaisesRegex(ValueError, 'matching PR841 native Vector profile'):
                    proof.owner_command(owner, os.environ)
                self.assertEqual(proof.owner_command(owner,
                    dict(os.environ, COMPACT_VECTOR_QUALIFICATION_PROFILE=proof.PROFILE))[:2],
                    owner)
                command = ['cargo', 'run', '-p', 'compact-rust-proof-smoke', '--', '--proof']
                selected = proof_commands.command(command, os.environ)
                self.assertEqual(selected[:selected.index('--')][-4:],
                                 ['--profile', 'proof-checks', '--features', 'current-readable-raw'])
                self.assertEqual(selected[selected.index('--'):], ['--', '--proof'])
        finally:
            parity._RAW_AUTHORITY = previous

    def test_first_owner_actual_cargo_commands_preserve_and_merge_features(self):
        owner_commands = {}
        for node in ast.walk(ast.parse(ROUTE.read_text())):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == 'execute' and len(node.args) >= 2:
                try:
                    owner_commands[ast.literal_eval(node.args[0])] = ast.literal_eval(node.args[1])
                except (ValueError, TypeError):
                    continue
        marker = proof.PREFIX + '0' * 64
        labels = ('default-runner-check', 'all-features-runner-clippy-without-sdk',
                  'prepare-runner-inputs', 'build-runner', 'runner-clippy')
        self.assertTrue(all(label in owner_commands for label in labels))
        with patch.object(proof, 'selected', return_value=True):
            for label in labels:
                original = owner_commands[label]
                selected = proof.owner_command(original, {proof.MARKER: marker})
                if label == 'all-features-runner-clippy-without-sdk':
                    self.assertEqual(selected, original)
                    continue
                self.assertEqual(selected.count('--features'), 1)
                value = selected[selected.index('--features') + 1]
                if label == 'default-runner-check':
                    self.assertEqual(value, 'current-readable-raw')
                else:
                    self.assertEqual(value, 'vector-component-products,extended-current-api,current-readable-raw')
                    self.assertEqual(selected[:selected.index('--features')],
                                     original[:original.index('--features')])
                    self.assertEqual(selected[selected.index('--features') + 2:],
                                     original[original.index('--features') + 2:])

    def test_cargo_feature_ambiguity_refuses_before_command(self):
        marker = proof.PREFIX + '0' * 64
        base = ['cargo', 'check', '-p', 'compact-rust-proof-smoke']
        with patch.object(proof, 'selected', return_value=True):
            for flags in (['--features', 'a,a'], ['--features', 'a,,b'],
                          ['--features', '--offline'], ['--features', 'a', '--all-features'],
                          ['--features', 'a', '--features', 'b'], ['-Fa'],
                          ['--features=a']):
                with self.subTest(flags=flags), self.assertRaisesRegex(
                        ValueError, 'PR841 RAW Cargo feature'):
                    proof.cargo_command(base + flags, {proof.MARKER: marker})
            selected = proof.cargo_command(base + ['--features', 'current-readable-raw'],
                                           {proof.MARKER: marker})
            self.assertEqual(selected, base + ['--features', 'current-readable-raw'])

    def test_rust_binding_emitter_requires_marker_and_complete_roster(self):
        table, _ = proof.outputs._v3_table()
        raw = b'hypothetical-signed-selection-tested-only-in-memory'
        with tempfile.TemporaryDirectory(prefix='pr841-raw-staged-test-') as directory:
            stage = Path(directory)
            with patch.object(proof, '_signed_selection', return_value=(table, raw, [])):
                with self.assertRaisesRegex(ValueError, 'explicit PR841 RAW build marker'):
                    proof.emit_rust(stage)
                with patch.dict(os.environ, {proof.MARKER: proof._epoch(raw)}):
                    with self.assertRaisesRegex(ValueError, 'staged include directory'):
                        proof.emit_rust(None)
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        proof.emit_rust(stage)
            body = output.getvalue()
            members = proof._members(table)
            self.assertEqual(len(members), 82)
            self.assertEqual(len({row['pin']['path'] for row in members}), 77)
            self.assertEqual(body.count('include_bytes!('), 82)
            self.assertEqual(body.count('RawSelectedSlice { kind:'), 82)
            self.assertIn('const CURRENT_RAW_SELECTED_SLICES: &[RawSelectedSlice]', body)
            self.assertEqual(body.count('current: CURRENT_RAW_SELECTED_SLICES['), 81)
            self.assertIn('CURRENT_RAW_SDK_METADATA: &[u8] = CURRENT_RAW_SELECTED_SLICES[81].bytes', body)
            self.assertNotIn(str(ROOT) + '/', body)
            for row in members:
                self.assertIn('include_bytes!("' + str(stage / row['pin']['sha256']) + '")',
                              body)
            if shutil.which('rustc'):
                # Compile one emitted include after its source path changes.
                first = members[0]['pin']
                source = stage / 'source-copy'
                source.write_bytes((ROOT / first['path']).read_bytes())
                cached = stage / first['sha256']
                cached.write_bytes(source.read_bytes())
                source.write_bytes(b'changed after staging')
                include = 'include_bytes!("' + str(cached) + '")'
                probe = stage / 'embedded.rs'
                probe.write_text('fn main() { use std::io::Write; '
                                 'std::io::stdout().write_all(' + include + ').unwrap(); }')
                binary = stage / 'embedded'
                compile_result = subprocess.run(['rustc', '--edition=2024',
                                                 str(probe), '-o', str(binary)],
                                                capture_output=True, timeout=45)
                self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
                self.assertEqual(subprocess.check_output([str(binary)], timeout=10),
                                 cached.read_bytes())
        self.assertEqual(body.count('RawBinding { owner:'), 25)
        self.assertEqual(body.count('RawSdkBinding { owner:'), 56)
        self.assertIn('CURRENT_RAW_SDK_METADATA', body)

    def test_changed_detached_signature_refuses_in_pinned_verifier(self):
        subject = proof.old._physical_file(proof.outputs.AUTHORITY)[0]
        signature = proof.old._physical_file(proof.outputs.SIGNATURE)[0]
        keyring = proof.old._physical(proof.outputs.KEYRING)
        lines = signature.splitlines(keepends=True)
        lines[3] = lines[3][:20] + (b'A' if lines[3][20:21] != b'A' else b'B') + lines[3][21:]
        bad = b''.join(lines)
        self.assertNotEqual(bad, signature)
        with self.assertRaisesRegex(ValueError, 'signed v3 RAW-only output authority required'):
            proof.outputs._verify_signature(subject, bad, keyring)
        # The new input delegation uses the same pinned verifier, but is a
        # separate subject/signature pair from the v3 output authority.
        raw_subject = (ROOT / proof.POLICY).read_bytes()
        raw_signature = (ROOT / proof.SIGNATURE).read_bytes()
        lines = raw_signature.splitlines(keepends=True)
        lines[3] = lines[3][:20] + (b'A' if lines[3][20:21] != b'A' else b'B') + lines[3][21:]
        with self.assertRaisesRegex(ValueError, 'signed v3 RAW-only output authority required'):
            proof.outputs._verify_signature(raw_subject, b''.join(lines), keyring)

    def test_rust_build_branch_precedes_historical_v2_reader(self):
        body = (ROOT / 'tools/compact-rust-proof-smoke/build.rs').read_text()
        helper = (ROOT / 'tools/compact-rust-backend/current_readable_raw_proof_runtime120.py').read_bytes()
        self.assertIn('if marker.starts_with("pr841-runtime120-v1:")', body)
        self.assertIn('"--inspect-authority-json"', body)
        self.assertIn('"bytes": %d' % len(helper), body)
        self.assertIn('"sha256": "%s"' % hashlib.sha256(helper).hexdigest(), body)
        self.assertLess(body.index('if marker.starts_with("pr841-runtime120-v1:")'),
                        body.index('let (inspection, _) = inspect_current_raw_authority(&root);',
                                   body.index('fn configure_current_readable_raw()')))

    def test_rust_selector_entry_executes_retained_bytes_after_path_changes(self):
        body = (ROOT / 'tools/compact-rust-proof-smoke/build.rs').read_text()
        entry = re.search(r'const ENTRY: &str = r#"(.*?)"#;', body, re.S)
        self.assertIsNotNone(entry)
        bootstrap = entry.group(1)
        self.assertIn('read_current_raw_pin(&root, &helper_pin)', body)
        self.assertIn('let sibling_pins = pr841_raw_sibling_pins();', body)
        self.assertIn('"--emit-rust",\n                Some(&stage)', body)
        self.assertNotIn('.arg(&helper)\n                .arg("--emit-rust")', body)
        pins = body.split('fn pr841_raw_sibling_pins()', 1)[1].split(
            'fn run_pr841_raw_selector(', 1)[0]
        for name in ('current_readable_raw.py', 'current_readable_raw_v3_selector.py',
                     'current_readable_raw_runtime_view.py',
                     'current_readable_raw_runtime_data.py',
                     'current_readable_raw_runtime_successor.py'):
            source = ROOT / 'tools/compact-rust-backend' / name
            self.assertIn('"bytes": %d' % source.stat().st_size, pins)
            self.assertIn('"sha256": "%s"' % hashlib.sha256(source.read_bytes()).hexdigest(),
                          pins)
        with tempfile.TemporaryDirectory(prefix='pr841-held-selector-') as directory:
            path = Path(directory) / 'selector.py'
            names = ('current_readable_raw', 'current_readable_raw_v3_selector',
                     'current_readable_raw_runtime_view', 'current_readable_raw_runtime_data',
                     'current_readable_raw_runtime_successor')
            siblings = [b'VALUE = "retained"\n'] + [b'VALUE = "held"\n'] * 4
            held = b'import sys\nimport current_readable_raw as old\nprint(old.VALUE + ":" + sys.argv[1])\n'
            path.write_bytes(held)
            for name, source in zip(names, siblings):
                (Path(directory) / (name + '.py')).write_bytes(source)
            # The child receives retained bytes even after the physical
            # selector and sibling paths have been changed before launch.
            path.write_text('print("changed")\n')
            (Path(directory) / (names[0] + '.py')).write_text('VALUE = "changed"\n')
            frames = b''.join(len(source).to_bytes(8, 'big') + source
                              for source in [*siblings, held])
            for action in ('--inspect-authority-json', '--emit-rust'):
                result = subprocess.run([sys.executable, '-I', '-B', '-c', bootstrap,
                                         str(path), action], input=frames,
                                        capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, ('retained:' + action + '\n').encode())
            unlisted = b'import current_readable_raw_unlisted\n'
            (Path(directory) / 'current_readable_raw_unlisted.py').write_text('print("disk")\n')
            refused = subprocess.run([sys.executable, '-I', '-B', '-c', bootstrap,
                                      str(path), '--emit-rust'],
                                     input=b''.join(len(source).to_bytes(8, 'big') + source
                                                    for source in [*siblings, unlisted]),
                                     capture_output=True, timeout=10)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn(b'unlisted PR841 RAW sibling', refused.stderr)

    def test_rust_selector_blocks_unlisted_local_stdlib_shadow(self):
        body = (ROOT / 'tools/compact-rust-proof-smoke/build.rs').read_text()
        entry = re.search(r'const ENTRY: &str = r#"(.*?)"#;', body, re.S)
        self.assertIsNotNone(entry)
        bootstrap = entry.group(1)
        with tempfile.TemporaryDirectory(prefix='pr841-local-shadow-') as directory:
            path = Path(directory) / 'selector.py'
            (Path(directory) / 'platform.py').write_text(
                'raise RuntimeError("UNLISTED LOCAL PLATFORM EXECUTED")\n')
            siblings = [b'VALUE = 1\n'] * 5
            selector = (b'import sys\nfrom pathlib import Path\n'
                        b'sys.path.insert(0, str(Path(__file__).resolve().parent))\n'
                        b'sys.modules.pop("platform", None)\nimport platform\n'
                        b'print(platform.system())\n')
            frames = b''.join(len(source).to_bytes(8, 'big') + source
                              for source in [*siblings, selector])
            result = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', bootstrap,
                                     str(path), '--inspect-authority-json'],
                                    input=frames, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(b'UNLISTED LOCAL PLATFORM EXECUTED', result.stderr)
            self.assertEqual(result.stdout.strip(), __import__('platform').system().encode())
            bad_path = b'import sys\nsys.path.insert(0, "/tmp/unlisted")\n'
            refused = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', bootstrap,
                                      str(path), '--emit-rust'],
                                     input=b''.join(len(source).to_bytes(8, 'big') + source
                                                    for source in [*siblings, bad_path]),
                                     capture_output=True, timeout=10)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn(b'PR841 RAW attempted to add an unlisted import path',
                          refused.stderr)


if __name__ == '__main__':
    unittest.main()
