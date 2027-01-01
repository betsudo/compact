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

"""Refusal controls for the read-only literal Vector proof-data auditor.

The small result fixture is an exact copy of the PR831 literal proof output at
source head 54fb1fab0d71040ed653498e992f112f928c19fd. It is historical
shape evidence, not a runtime120 proof or a signed execution grant.
"""

import copy
import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest

import audit_constant_vector_projection_runtime120_proof as auditor


FIXTURE = (Path(__file__).resolve().parent / 'tests/runtime120-literal-vector-auditor/'
           'legacy-pr831-literal-vector-proof-result.json')
FIXTURE_SHA256 = 'f7abff99f60e5eeeda7fedd9710e088a41b666ee7dda836ea27e3626c737bf1a'


class LiteralVectorProofAuditorTests(unittest.TestCase):
    def test_historical_result_shape_and_semantic_tampering(self):
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(), FIXTURE_SHA256)
        original = auditor.read_json(FIXTURE)
        auditor.validate_summary(original)
        for edit in (
                lambda row: row.update(source='constant-valued-vector-indices'),
                lambda row: row['calls'][0].update(expected=17),
                lambda row: row['calls'][1].update(changed_input_rejected=False),
                lambda row: row['calls'][0].update(replay_refusal='accepted'),
                lambda row: row['calls'].reverse()):
            with self.subTest(edit=edit.__code__.co_firstlineno):
                changed = copy.deepcopy(original)
                edit(changed)
                with self.assertRaises(ValueError):
                    auditor.validate_summary(changed)

    def test_original_seven_goldens_whole_equal_and_tamper_refuses(self):
        table = auditor.read_json(auditor.TABLE)
        rows = [row for row in table['entries']
                if row.get('owner') == 'constant-vector-projection-source']
        self.assertEqual(len(rows), 1)
        row = rows[0]
        with tempfile.TemporaryDirectory(prefix='literal-vector-golden-audit-') as temporary:
            generated = Path(temporary).resolve(strict=True)
            for pair in row['artifacts']:
                source = auditor.ROOT / pair['readable']['path']
                relative = source.relative_to(auditor.ROOT / row['root']).as_posix()
                selected = ('contract/lib.rs' if relative == 'lib.raw.rs' else
                            'contract/compact-rust-ir.json' if relative == 'source-ir.json'
                            else 'contract/' + relative)
                target = generated / selected
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            self.assertEqual(len(auditor.original_goldens(generated)), 7)
            program = generated / 'contract/checked-programs/program-0.json'
            program.write_bytes(program.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'whole original golden differs'):
                auditor.original_goldens(generated)

    def test_duplicate_json_and_symlink_refuse(self):
        with tempfile.TemporaryDirectory(prefix='literal-vector-json-audit-') as temporary:
            root = Path(temporary).resolve(strict=True)
            value = root / 'value.json'
            value.write_text('{"status":"passed","status":"failed"}')
            with self.assertRaisesRegex(ValueError, 'duplicate JSON field'):
                auditor.read_json(value)
            link = root / 'link.json'
            link.symlink_to(FIXTURE)
            with self.assertRaisesRegex(ValueError, 'bounded ordinary JSON required'):
                auditor.read_json(link)


if __name__ == '__main__':
    unittest.main()
