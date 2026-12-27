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

"""Data-only runtime successor checks; all selectors remain closed."""

import copy
import os
import unittest
from unittest import mock

import current_readable_raw as old
import current_readable_raw_runtime_data as data


class RuntimeDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value = data.load_data()

    def test_complete_data_remains_unqualified(self):
        before = os.environ.get(old.MARKER)
        result = data.validate(self.value)
        self.assertEqual(result['status'], 'DATA_ONLY_UNQUALIFIED')
        self.assertEqual(result['runtimeSourceCount'], 120)
        self.assertEqual((result['rawLibraryPins'], result['vectorIRPins'],
                          result['vectorProgramPins']), (76, 56, 59))
        self.assertFalse(any(result[key] for key in (
            'qualified', 'rawSelectorArmed', 'source430Issued',
            'proofExecuted', 'nativeLinuxQualified')))
        self.assertEqual(os.environ.get(old.MARKER), before)
        with self.assertRaisesRegex(ValueError, 'physical current RAW pin identity differs'):
            old._table()

    def test_data_scope_and_epoch_mutations_refuse(self):
        for key, replacement in (
            ('status', 'QUALIFIED'), ('sourceCommit', '0' * 40),
            ('predecessor', {}), ('runtimeSourceCandidate', {}),
            ('darwinArm64Review', {}), ('qualified', True),
            ('rawSelectorArmed', True), ('source430Issued', True),
            ('proofExecuted', True), ('nativeLinuxQualified', True),
        ):
            value = copy.deepcopy(self.value)
            value[key] = replacement
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'identity or unqualified'):
                data.validate(value)

    def test_manifest_bytes_are_pinned(self):
        raw = data.pin_read({'path': data.DATA, 'bytes': data.DATA_BYTES,
                             'sha256': data.DATA_SHA256, 'mode': '100644'})
        with mock.patch.object(data, 'pin_read', return_value=raw + b'\n'):
            with self.assertRaisesRegex(ValueError, 'manifest bytes differ'):
                data.load_data()

    def test_metadata_and_vector_program_body_mutations_refuse(self):
        vector = data.decode(data.pin_read(data.VECTOR))
        program = next(pin for row in vector['goldens']
                       for pin in row['currentPrograms'])
        for name in (data.METADATA['shared-source']['path'],
                     data.METADATA['bundled-source']['path'], program['path']):
            def changed(pin):
                raw = data.pin_read(pin)
                return raw + b'\n' if pin['path'] == name else raw
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, 'pin bytes differ'):
                data.validate(self.value, read_pin=changed)

    def test_old_raw_library_body_mutation_refuses(self):
        predecessor = old._active_view()
        name = predecessor['sources'][0]['currentRaw']['path']
        def changed(pin):
            raw = data.pin_read(pin)
            return raw + b'\n' if pin['path'] == name else raw
        with self.assertRaisesRegex(ValueError, 'pin bytes differ'):
            data.validate(self.value, read_pin=changed)


if __name__ == '__main__':
    unittest.main()
