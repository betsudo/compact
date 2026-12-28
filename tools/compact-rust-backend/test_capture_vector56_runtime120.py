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

"""Small physical receipt refusal controls for the unarmed Vector capture."""

import os
from pathlib import Path
import tempfile
import unittest

import capture_vector56_runtime120 as capture


class ReceiptControls(unittest.TestCase):
    def test_unchanged_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "receipt.json"
            body = b'{"status":"passed"}\n'
            path.write_bytes(body)
            self.assertEqual(capture.unchanged_receipt(
                path, body, capture.receipt_stamp(path)), {"status": "passed"})

    def test_replaced_receipt_with_identical_bytes_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "receipt.json"
            replacement = Path(temporary) / "replacement.json"
            body = b'{"status":"passed"}\n'
            path.write_bytes(body)
            before = capture.receipt_stamp(path)
            replacement.write_bytes(body)
            os.replace(replacement, path)
            with self.assertRaisesRegex(ValueError, "physical identity changed"):
                capture.unchanged_receipt(path, body, before)

    def test_mutated_receipt_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "receipt.json"
            body = b'{"status":"passed"}\n'
            path.write_bytes(body)
            before = capture.receipt_stamp(path)
            path.write_bytes(b'{"status":"failed"}\n')
            with self.assertRaisesRegex(ValueError, "compiler receipt"):
                capture.unchanged_receipt(path, body, before)


if __name__ == "__main__":
    unittest.main()
