#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Synthetic contract checks for the separate original-owner PR841 driver."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    'native_vector_pr841_driver', ROOT / '.github/scripts/native_vector_pr841_driver.py')
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class Pr841NativeDriverSourceTests(unittest.TestCase):
    def test_only_current_compiler_source_is_admitted(self):
        self.assertEqual(driver.fixed_source69(driver.PR841_PROFILE), driver.CURRENT_SOURCE69)
        with self.assertRaisesRegex(ValueError, 'historical compiler source'):
            driver.fixed_source69(driver.PR841_PROFILE, driver.PR831_SOURCE69)
        with self.assertRaisesRegex(ValueError, 'explicit fixed native source profile'):
            driver.fixed_source69('invented')

    def test_parent_admission_requires_signed_and_source430_roles(self):
        cohort = json.loads((ROOT / '.github/vector-native-pr841-v1/cohort-context.UNARMED.json').read_bytes())
        cohort['schema'] = 'fixed-pr841-runtime120-native-cohort/v1'
        cohort['qualified'] = False
        cohort['refusalTable'] = driver.PR841_REFUSAL
        cohort['source430'] = {name: {'path': name, 'bytes': 1,
            'sha256': '1' * 64, 'mode': '100644'} for name in
            ('subject', 'signature', 'expectedRoles')}
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            cohort_file = base / 'cohort.json'
            cohort_file.write_text(json.dumps(cohort))
            cohort_pin = driver.pin(cohort_file)
            admission_file = base / 'admission.json'
            transfer_file = base / 'transfer.json'
            transfer_file.write_text(json.dumps(dict(schema=
                'pr841-source430-cross-job-transfer-receipt/v1')))
            transfer_pin = driver.pin(transfer_file)
            admission = dict(profile=driver.PR841_PROFILE, cohortContext=cohort_pin,
                             rootGO=True, source69SHA256=driver.CURRENT_SOURCE69,
                             source430Authority={'verified': True,
                                 'roles': cohort['source430']},
                             source430Transfer=transfer_pin,
                             delegation={'verificationMethod':
                                         'GPGV_EXACT_PINNED_PUBLIC_KEYRING'})
            def check(value):
                admission_file.write_text(json.dumps(value))
                return driver.admitted_pr841_source69(ROOT, cohort_pin,
                                                      driver.pin(admission_file))
            self.assertEqual(check(admission), driver.CURRENT_SOURCE69)
            for field, value in [('rootGO', False), ('source69SHA256', driver.PR831_SOURCE69),
                                 ('source430Authority', {}),
                                 ('delegation', {})]:
                with self.subTest(field=field):
                    changed = dict(admission, **{field: value})
                    with self.assertRaises(ValueError):
                        check(changed)
            transfer_file.write_text(json.dumps(dict(schema='wrong')))
            changed = dict(admission, source430Transfer=driver.pin(transfer_file))
            with self.assertRaisesRegex(ValueError, 'signed parent/Source430'):
                check(changed)
            transfer_file.write_text(json.dumps(dict(schema=
                'pr841-source430-cross-job-transfer-receipt/v1')))
            self.assertEqual(check(admission), driver.CURRENT_SOURCE69)
            changed = dict(cohort, runtime120SHA256='0' * 64)
            cohort_file.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, r'69\+120/56 source cohort'):
                driver.admitted_pr841_source69(ROOT, driver.pin(cohort_file),
                                              driver.pin(admission_file))


if __name__ == '__main__':
    unittest.main()
