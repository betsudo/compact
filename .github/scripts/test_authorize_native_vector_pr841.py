#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Synthetic Source430 join and direct-caller refusal controls."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CALLER = ROOT/'.github/scripts/authorize_native_vector_pr841.py'


class NativePr841CallerTests(unittest.TestCase):
    def test_direct_import_refuses_closed_bootstrap(self):
        result = subprocess.run([sys.executable, '-B', str(CALLER), 'run'],
                                capture_output=True, text=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('use native_vector_pr841_closed_entry', result.stderr)

    def test_source430_transfer_result_and_wrong_request_refusal(self):
        stubs = {name: ModuleType(name) for name in (
            'authorize_native_vector', 'native_vector_pr841_driver',
            'current_vector_qualification', 'source430_pr841_transfer')}
        old = stubs['authorize_native_vector']
        old.rel = old.obj = old.sha = lambda value: value
        for name in ('META', 'ZIP_BYTES', 'EXPANDED', 'MEMBER_BYTES',
                     'ZIP_INDEX', 'MAX_MEMBERS'):
            setattr(old, name, 1024)
        prior = {name: sys.modules.get(name) for name in stubs}
        try:
            sys.modules.update(stubs)
            spec = importlib.util.spec_from_file_location('synthetic_pr841_caller', CALLER)
            caller = importlib.util.module_from_spec(spec)
            caller.__current75_bootstrap__ = SimpleNamespace(isolated=lambda: True)
            spec.loader.exec_module(caller)
        finally:
            for name, value in prior.items():
                if value is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = value
        context = {'source_sha': 'a'*40}
        roles = {name: dict(path=name, bytes=1, sha256='1'*64, mode='100644')
                 for name in ('subject','signature','expectedRoles','callerReceipt',
                              'admission','reproduction','map')}
        result = dict(roles=roles, transfer=dict(
            schema='pr841-source430-cross-job-transfer-receipt/v1',
            context=context, qualified=False))
        stubs['source430_pr841_transfer'].candidate = lambda *a, **kw: result
        request = dict(artifactID='19', artifactDigest='sha256:'+'2'*64,
                       artifactZIP='transfer.zip', inputsRoot='/tmp/fixed-inputs')
        session = SimpleNamespace(check=lambda: None)
        old.api = lambda *args: {}
        with patch.dict(sys.modules, {'source430_pr841_transfer':
                                      stubs['source430_pr841_transfer']}):
            observed = caller.source430_roles(request, {}, context,
                                              token='read-only-token',session=session)
            self.assertEqual(observed, result)
            with self.assertRaisesRegex(ValueError, 'transfer request'):
                caller.source430_roles(dict(request, extra=True), {}, context,
                                       token='read-only-token',session=session)
            stubs['source430_pr841_transfer'].candidate = lambda *a, **kw: dict(
                result, transfer=dict(result['transfer'], qualified=True))
            with self.assertRaisesRegex(ValueError, 'transfer receipt required'):
                caller.source430_roles(request, {}, context,
                                       token='read-only-token',session=session)


if __name__ == '__main__':
    unittest.main()
