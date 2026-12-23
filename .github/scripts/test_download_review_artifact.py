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
"""Behavioral HTTP/cache/whole-body and process-bound tests; no GitHub calls."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import download_review_artifact as download


def zip_bytes(name="report.json"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(name, bytes(range(256)) * 600)
    return stream.getvalue()


def manifest(body):
    return {"schema": "compact-review-manifest/v1", "context": {
        "repository": "example/compact", "source_commit": "a" * 40,
        "execution_commit": "b" * 40, "tree": "c" * 40, "run_id": 1,
        "run_attempt": 1, "job_id": 2, "artifact_id": 3},
        "artifact": {"name": "review", "bytes": len(body),
                     "sha256": hashlib.sha256(body).hexdigest()},
        "body_verified": False, "zip": None, "review": [], "qualification": "index-only"}


@contextlib.contextmanager
def server(body, mode="normal", fail_after=None):
    state = {"mode": mode, "ranges": [], "auth": [], "fail_after": fail_after}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            value = self.headers["Range"]
            state["ranges"].append(value)
            state["auth"].append(self.headers.get("Authorization"))
            start, end = map(int, value.removeprefix("bytes=").split("-"))
            mode = state["mode"]
            if mode == "error" or (state["fail_after"] is not None and len(state["ranges"]) > state["fail_after"]):
                self.send_error(503)
                return
            piece = body[start:end + 1]
            self.send_response(200 if mode == "status" else 206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start + (mode == "range"), end, len(body)))
            self.send_header("Content-Length", str(len(piece)))
            if mode == "encoding":
                self.send_header("Content-Encoding", "gzip")
            self.end_headers()
            self.wfile.write(piece[:-7] if mode == "truncated" else piece)
    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:%d/zip" % http.server_port, state
    finally:
        http.shutdown()
        http.server_close()
        thread.join(timeout=2)


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.output = self.root / "whole.zip"
        self.body = zip_bytes()
        self.manifest = manifest(self.body)

    def transfer(self, url, **overrides):
        options = dict(seconds=5, request_seconds=.5, attempts=1, chunk_bytes=65536,
                       resolver=lambda refresh=False: url)
        options.update(overrides)
        return download.transfer(self.manifest, self.cache, self.output, **options)

    def test_real_ranges_whole_sha_crc_and_no_credentials(self):
        with server(self.body) as (url, state):
            result = self.transfer(url)
        self.assertTrue(result["whole_artifact_verified"])
        self.assertEqual(self.output.read_bytes(), self.body)
        self.assertEqual(result["members"], 1)
        self.assertEqual(len(state["ranges"]), 3)
        self.assertEqual(state["auth"], [None] * 3)

    def test_failed_range_retained_then_resume_only_missing(self):
        with server(self.body, fail_after=1) as (url, state):
            with self.assertRaises(ValueError):
                self.transfer(url)
            self.assertFalse(self.output.exists())
            self.assertEqual(len(list(self.cache.glob("failure-*.json"))), 1)
            state["fail_after"] = None
            state["ranges"].clear()
            result = self.transfer(url)
        self.assertEqual(result["reused_ranges"], 1)
        self.assertEqual(state["ranges"][0], "bytes=65536-131071")

    def test_changed_cached_range_is_not_silently_redownloaded(self):
        with server(self.body, fail_after=1) as (url, state):
            with self.assertRaises(ValueError):
                self.transfer(url)
            (self.cache / "part-000000.bin").write_bytes(b"x" * 65536)
            state["ranges"].clear()
            with self.assertRaisesRegex(ValueError, "cached range changed"):
                self.transfer(url)
            self.assertEqual(state["ranges"], [])

    def test_cache_context_cannot_be_retagged(self):
        with server(self.body, fail_after=1) as (url, state):
            with self.assertRaises(ValueError):
                self.transfer(url)
            self.manifest["context"]["run_attempt"] = 2
            with self.assertRaisesRegex(ValueError, "cache identity differs"):
                self.transfer(url)

    def test_non206_wrong_range_encoding_and_truncation_refuse(self):
        for mode in ("status", "range", "encoding", "truncated"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                self.cache = Path(tmp).resolve()
                with server(self.body, mode) as (url, state):
                    with self.assertRaises(ValueError):
                        self.transfer(url)
                self.assertFalse(self.output.exists())
                self.assertEqual(len(state["ranges"]), 1)

    def test_attempts_are_finite(self):
        with server(self.body, "error") as (url, state):
            with self.assertRaises(ValueError):
                self.transfer(url, attempts=2)
        self.assertEqual(len(state["ranges"]), 2)

    def test_wrong_whole_digest_has_no_published_output(self):
        self.manifest["artifact"]["sha256"] = "0" * 64
        with server(self.body) as (url, state):
            with self.assertRaisesRegex(ValueError, "whole artifact identity differs"):
                self.transfer(url)
        self.assertFalse(self.output.exists())

    def test_zip_namespace_and_crc_are_checked(self):
        damaged = bytearray(self.body)
        damaged[30 + len("report.json")] ^= 1
        for data in (zip_bytes("../escape"), b"not a zip", bytes(damaged)):
            with self.subTest(data=data[:20]), tempfile.TemporaryDirectory() as tmp:
                self.cache = Path(tmp).resolve()
                self.manifest = manifest(data)
                with server(data) as (url, state):
                    with self.assertRaises((ValueError, zipfile.BadZipFile)):
                        self.transfer(url)
                self.assertFalse(self.output.exists())

    def test_existing_output_and_symlink_cache_refuse(self):
        self.output.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "output already exists"):
            self.transfer("http://unused")
        self.assertEqual(self.output.read_bytes(), b"keep")
        alias = self.root / "alias"
        alias.symlink_to(self.cache, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "directory alias"):
            download.directory(alias)

    def test_cache_hardlink_refused(self):
        p = self.cache / "ledger.json"
        p.write_text("{}")
        os.link(p, self.cache / "alias")
        with self.assertRaisesRegex(ValueError, "single-link"):
            download.read_json(p)

    def test_metadata_identity_refusals(self):
        c, a = self.manifest["context"], self.manifest["artifact"]
        good = {"id": c["artifact_id"], "name": a["name"], "size_in_bytes": a["bytes"],
                "digest": "sha256:" + a["sha256"], "expired": False,
                "workflow_run": {"id": c["run_id"], "head_sha": c["source_commit"]}}
        download.check_service(good, self.manifest)
        for key, value in (("id", 99), ("expired", True), ("digest", "sha256:" + "0" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                download.check_service({**good, key: value}, self.manifest)

    def test_hard_parent_deadline_reaps_group(self):
        pid = self.root / "pid"
        code = "import os,time,signal;signal.signal(signal.SIGTERM,signal.SIG_IGN);open(%r,'w').write(str(os.getpid()));time.sleep(30)" % str(pid)
        start = time.monotonic()
        with self.assertRaises(download.SupervisionFailure) as error:
            download.supervise([sys.executable, "-c", code], .2)
        self.assertTrue(error.exception.group_closed)
        self.assertLess(time.monotonic() - start, 3)
        self.assertFalse(download.group_alive(int(pid.read_text())))

    def test_cli_cached_success_without_network(self):
        with server(self.body) as (url, state):
            self.transfer(url)
        self.output.unlink()
        source = self.root / "manifest.json"
        source.write_text(json.dumps(self.manifest))
        receipt = self.root / "receipt.json"
        cmd = [sys.executable, "-B", str(Path(download.__file__)), "--manifest", str(source),
               "--cache", str(self.cache), "--output", str(self.output), "--receipt", str(receipt),
               "--chunk-bytes", "65536", "--seconds", "5"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        self.assertEqual(result.returncode, 0, result.stderr)
        row = json.loads(receipt.read_text())
        self.assertTrue(row["whole_artifact_verified"] and row["process_group_closed"])
        self.assertFalse((self.cache / "active.lock").exists())

    def test_cli_equals_mixed_and_numeric_forms_preserve_worker_configuration(self):
        with server(self.body) as (url, state):
            self.transfer(url)
        self.output.unlink()
        source = self.root / "manifest.json"
        source.write_text(json.dumps(self.manifest))
        # Exercise both equals-form paths independently, then all mixed/equal options.
        for case, equals in enumerate(({"receipt"}, {"manifest"},
                                      {"manifest", "receipt", "seconds", "attempts"},
                                      {"manifest", "cache", "output", "receipt", "seconds",
                                       "request-seconds", "attempts", "chunk-bytes"})):
            with self.subTest(equals=equals):
                receipt = self.root / ("receipt-%d.json" % case)
                arguments = []
                for name, value in (("manifest", source), ("cache", self.cache),
                                    ("output", self.output), ("receipt", receipt),
                                    ("seconds", "5"), ("request-seconds", "0.25"),
                                    ("attempts", "3"), ("chunk-bytes", "65536")):
                    if name in equals:
                        arguments.append("--%s=%s" % (name, value))
                    else:
                        arguments.extend(("--" + name, str(value)))
                result = subprocess.run([sys.executable, "-B", str(Path(download.__file__)),
                                         *arguments], capture_output=True, text=True, timeout=8)
                self.assertEqual(result.returncode, 0, result.stderr)
                row = json.loads(receipt.read_text())
                self.assertTrue(row["whole_artifact_verified"] and row["process_group_closed"])
                self.assertEqual(row["reused_ranges"], 3)
                self.assertEqual(self.output.read_bytes(), self.body)
                self.assertFalse((self.cache / "active.lock").exists())
                self.output.unlink()

    def test_parent_freezes_manifest_before_child_reload(self):
        with server(self.body) as (url, state):
            self.transfer(url)
        self.output.unlink()
        source = self.root / "manifest.json"
        source.write_text(json.dumps(self.manifest))
        receipt = self.root / "receipt.json"
        original = download.supervise
        def mutate_then_launch(command, seconds):
            source.write_text('{"schema": "replaced"}')
            return original(command, seconds)
        with mock.patch.object(download, "supervise", side_effect=mutate_then_launch):
            code = download.main(["--manifest", str(source), "--cache", str(self.cache),
                "--output", str(self.output), "--receipt", str(receipt),
                "--chunk-bytes", "65536", "--seconds", "5"])
        self.assertEqual(code, 0)
        row = json.loads(receipt.read_text())
        self.assertEqual(row["context"], self.manifest["context"])
        self.assertEqual(row["manifest_sha256"], hashlib.sha256(
            (json.dumps(self.manifest, sort_keys=True) + "\n").encode()).hexdigest())

    def test_worker_failure_keeps_static_cause_and_context(self):
        with server(self.body) as (url, state):
            self.transfer(url)
        self.output.unlink()
        (self.cache / "part-000000.bin").write_bytes(b"x" * 65536)
        source = self.root / "manifest.json"
        source.write_text(json.dumps(self.manifest))
        receipt = self.root / "receipt.json"
        code = download.main(["--manifest", str(source), "--cache", str(self.cache),
            "--output", str(self.output), "--receipt", str(receipt),
            "--chunk-bytes", "65536", "--seconds", "5"])
        self.assertEqual(code, 1)
        row = json.loads(receipt.read_text())
        self.assertEqual(row["refusal"], "cached range changed")
        self.assertEqual(row["context"], self.manifest["context"])
        self.assertFalse(row["whole_artifact_verified"])
        self.assertTrue(row["process_group_closed"])

    def test_cli_malformed_descriptor_does_not_launch(self):
        source = self.root / "bad.json"
        source.write_text('{"schema": "wrong"}')
        result = subprocess.run([sys.executable, "-B", str(Path(download.__file__)),
            "--manifest", str(source), "--cache", str(self.cache),
            "--output", str(self.output), "--receipt", str(self.root / "r")],
            capture_output=True, timeout=3)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.cache / "active.lock").exists())
        self.assertFalse(self.output.exists())

    def test_cli_invalid_budget_does_not_launch(self):
        for budget in ("nan", "inf", "0", "-1"):
            with self.subTest(budget=budget):
                result = subprocess.run([sys.executable, "-B", str(Path(download.__file__)),
                    "--manifest", str(self.root / "missing"), "--cache", str(self.cache),
                    "--output", str(self.output), "--receipt", str(self.root / "r"),
                    "--seconds", budget], capture_output=True, timeout=3)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.cache / "active.lock").exists())


if __name__ == "__main__":
    unittest.main()
