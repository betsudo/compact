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
"""Staging-only controls; no fake authenticated Source-v2/native qualification."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import current_vector_owner_staging as staging

payload = staging.payload
REPO = Path(__file__).resolve().parents[2]


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vector-staging-test-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.root = self.base / "source"; self.root.mkdir()
        self.evidence = self.base / "evidence"; self.evidence.mkdir()
        self.stub = (REPO / payload.SIDECAR).read_bytes()
        self.assertEqual(payload.digest(self.stub), payload.EMPTY_SIDECAR_SHA256)
        path = self.root / payload.SIDECAR; path.parent.mkdir(parents=True)
        path.write_bytes(self.stub)
        (self.root / ".gitignore").write_bytes((REPO / ".gitignore").read_bytes())
        (self.root / "unrelated.txt").write_bytes(b"committed\n")
        self.git("init", "-q")
        self.commit()

    def git(self, *args):
        return subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
            "-c", "user.name=Staging UNIT", "-c", "user.email=staging-unit@example.invalid", *args],
            cwd=self.root, capture_output=True, check=True, timeout=30).stdout

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "UNIT staging input only", "--no-gpg-sign")

    def native(self, archive_sha="UNIT-NOT-NATIVE-AUTHORITY"):
        for name, mode in staging.NATIVE_MODES.items():
            path = self.root / name; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(json.dumps(dict(UNIT_ONLY=True, archiveSHA256=archive_sha)).encode())
            path.chmod(mode)

    def mini(self):
        rows = {}
        for prefix in payload.PREFIXES:
            path = self.root / prefix / "unit.body"
            path.parent.mkdir(parents=True); path.write_bytes(b"UNIT body, not current75 evidence\n"); path.chmod(0o444)
            rows[path.relative_to(self.root).as_posix()] = dict(bytes=path.stat().st_size, sha256=payload.digest(path.read_bytes()))
        sidecar = self.root / payload.SIDECAR
        sidecar.write_bytes(b'{"UNIT_ONLY":"hydrated selector"}\n'); sidecar.chmod(0o444)
        rows[payload.SIDECAR] = dict(bytes=sidecar.stat().st_size, sha256=payload.digest(sidecar.read_bytes()))
        self.native()
        # Unit namespace fixtures never claim fixed payload index authority.
        self.unit_index = patch.object(staging, "payload_index", return_value=(b"UNIT INDEX ONLY\n", rows))
        self.unit_index.start(); self.addCleanup(self.unit_index.stop)
        return rows

    def prepare(self, required=True):
        guard = staging.prepare(self.root, self.evidence, required=required)
        self.addCleanup(guard.close)
        return guard

    def test_exact_restore_retains_hydrated_body_and_whole_clean_transition(self):
        rows = self.mini()
        hydrated = (self.root / payload.SIDECAR).read_bytes()
        self.assertEqual(self.git("status", "--porcelain"), (" M " + payload.SIDECAR + "\n").encode())
        guard = self.prepare(); guard.check()
        self.assertEqual((self.root / payload.SIDECAR).read_bytes(), self.stub)
        self.assertEqual((self.root / payload.SIDECAR).stat().st_mode & 0o777, 0o644)
        self.assertEqual(self.git("status", "--porcelain"), b"")
        receipt = json.loads(Path(guard.receipt["path"]).read_bytes())
        self.assertFalse(receipt["qualified"])
        self.assertFalse(receipt["hydratedSelectorInstalled"])
        self.assertEqual(Path(receipt["hydratedSelector"]["path"]).read_bytes(), hydrated)
        self.assertEqual(receipt["installedPayloadFiles"], len(rows)-1)

    def test_wrong_payload_body_refuses_before_stub_restore(self):
        rows = self.mini(); sidecar = (self.root / payload.SIDECAR).read_bytes()
        name = next(n for n in rows if n != payload.SIDECAR)
        (self.root / name).chmod(0o644); (self.root / name).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "body/mode"):
            self.prepare()
        self.assertEqual((self.root / payload.SIDECAR).read_bytes(), sidecar)
        self.assertFalse((self.evidence / "owner-staging").exists())

    def test_alias_and_extra_native_member_refuse(self):
        self.mini(); path = self.root / next(iter(staging.NATIVE_MODES))
        original = path.read_bytes(); mode = path.stat().st_mode & 0o777
        outside = self.base / "outside"; outside.write_bytes(original)
        path.unlink(); path.symlink_to(outside)
        with self.assertRaises((ValueError, OSError)):
            self.prepare()
        path.unlink(); path.write_bytes(original); path.chmod(mode)
        # *.log is otherwise ignored, but exact generated namespace still refuses.
        (self.root / staging.NATIVE / "unexpected.log").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "namespace|directory"):
            self.prepare()

    def test_extra_payload_and_unrelated_dirty_refuse_without_restore(self):
        self.mini(); sidecar = (self.root / payload.SIDECAR).read_bytes()
        extra = self.root / payload.PREFIXES[0] / "extra.body"; extra.write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "namespace"):
            self.prepare()
        extra.unlink(); (self.root / "unrelated.txt").write_bytes(b"dirty")
        with self.assertRaisesRegex(ValueError, "unrelated dirty"):
            self.prepare()
        self.assertEqual((self.root / payload.SIDECAR).read_bytes(), sidecar)

    def test_authenticated_source430_prefix_does_not_dirty_owner_checkout(self):
        self.mini()
        source430 = self.root / "tools/compact-rust-backend/tests/current-emission-corpus-source430"
        source430.mkdir(parents=True)
        (source430 / "unit-transfer.body").write_bytes(b"UNIT only; Source430 transfer validates real bytes\n")
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all"),
                         (" M " + payload.SIDECAR + "\n").encode())
        guard = self.prepare(); guard.check()
        (self.root / "unrelated-new.txt").write_bytes(b"unrelated\n")
        with self.assertRaisesRegex(ValueError, "wholly clean Git"):
            guard.check()

    def test_late_body_mode_alias_and_membership_refuse(self):
        self.mini(); guard = self.prepare()
        extra = self.root / payload.PREFIXES[0] / "late.log"
        extra.write_bytes(b"not admitted by the index")
        with self.assertRaisesRegex(ValueError, "namespace"):
            guard.check()
        extra.unlink(); guard.check()
        path = self.root / payload.PREFIXES[0] / "unit.body"
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            guard.check()
        path.chmod(0o444)
        # Any inode/state change remains a refusal even after body restoration.
        with self.assertRaises(ValueError):
            guard.check()

    def test_committed_stub_body_is_fixed_not_selected_by_checkout(self):
        path = self.root / payload.SIDECAR
        path.write_bytes(b"x" * 80); self.commit()
        with self.assertRaisesRegex(ValueError, "exact committed empty selector"):
            self.prepare(required=False)
        self.assertFalse((self.evidence / "owner-staging").exists())

    def test_explicit_local_lane_requires_wholly_absent_staging(self):
        guard = self.prepare(required=False); guard.check()
        self.assertEqual(json.loads(Path(guard.receipt["path"]).read_bytes())["status"], "UNSTAGED_LOCAL_CLEAN_NOT_QUALIFIED")
        (self.root / staging.NATIVE).mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "namespace"):
            guard.check()
        other = self.base / "evidence2"; other.mkdir()
        with self.assertRaisesRegex(ValueError, "partial/present"):
            staging.prepare(self.root, other, required=False)

    def test_optimized_import_refuses_before_effects(self):
        result = subprocess.run([sys.executable, "-O", "-B", "-c",
            "import runpy;runpy.run_path(" + repr(str(Path(staging.__file__))) + ")"],
            capture_output=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"optimized staging validation refused", result.stderr)

    def test_genuine_fixed_payload_index_and_bodies_restore_clean(self):
        # Real protected payload, no compiler or Source-v2 authentication fixture.
        for relative in (staging.CHANNEL, staging.ARCHIVE):
            path = self.root / relative; path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / relative, path)
        self.commit()
        channel = json.loads((self.root / staging.CHANNEL).read_bytes())
        argv = ["current_emission_payload.py", "--root", str(self.root), "--archive",
                str(self.root / staging.ARCHIVE), "--archive-sha256", channel["archive_sha256"]]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(payload.main(), 0)
        self.native(channel["archive_sha256"])
        guard = self.prepare(); guard.check()
        receipt = json.loads(Path(guard.receipt["path"]).read_bytes())
        self.assertEqual(receipt["installedPayloadFiles"], 10349)
        self.assertEqual(receipt["payloadIndex"]["sha256"], payload.INDEX_SHA256)
        self.assertEqual(self.git("status", "--porcelain"), b"")
        self.assertEqual((self.root / payload.SIDECAR).read_bytes(), self.stub)


if __name__ == "__main__":
    unittest.main()
