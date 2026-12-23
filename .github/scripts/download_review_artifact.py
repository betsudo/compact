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
"""Finite resumable GitHub ZIP transport; successful transport is not qualification.

Only completed, hash-checked ranges resume. Failed partial bodies remain for
inspection. A POSIX parent owns the wall deadline, process group and cache lock.
Credentials and signed storage URLs never enter cache state or receipts.
"""
import argparse
import contextlib
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import signal
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from review_artifacts import load_manifest, validate_manifest, inspect_zip, read_regular, parse_json

MAX_BYTES = 2 * 1024**3


class Refusal(ValueError):
    """A static local refusal code, safe to retain without network URLs."""


def require(condition, message):
    if not condition:
        raise Refusal(message)


def safe_failure(error):
    result = {"error_type": type(error).__name__}
    if isinstance(error, Refusal):
        result["refusal"] = str(error)
    if isinstance(error, urllib.error.HTTPError):
        result["http_status"] = error.code
    return result


def directory(path):
    path = Path(path).absolute()
    for part in reversed([path, *path.parents]):
        require(stat.S_ISDIR(part.lstat().st_mode), "directory alias refused")
    return path


def ordinary(path):
    directory(path.parent)
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "ordinary single-link file required")
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def deadline_check(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("work deadline")


def digest(path, deadline):
    before = ordinary(path)
    h = hashlib.sha256()
    count = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        require(os.fstat(stream.fileno()).st_ino == before[1], "file rebound")
        while body := stream.read(1024**2):
            deadline_check(deadline)
            h.update(body)
            count += len(body)
    require(ordinary(path) == before, "file changed")
    return count, h.hexdigest()


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def read_json(path):
    ordinary(path)
    return parse_json(read_regular(path, 8 * 1024**2))


def write_json(path, value, *, replace=False):
    directory(path.parent)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            os.chmod(temporary, 0o600)
            json.dump(value, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            if path.exists() or path.is_symlink():
                ordinary(path)
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
            temporary.unlink()
    finally:
        if temporary.exists():
            temporary.unlink()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check_service(metadata, manifest):
    c, a = manifest["context"], manifest["artifact"]
    require(metadata["id"] == c["artifact_id"] and metadata["name"] == a["name"], "artifact identity")
    require(metadata["size_in_bytes"] == a["bytes"] and metadata["digest"] == "sha256:" + a["sha256"], "artifact body identity")
    require(metadata["expired"] is False and metadata["workflow_run"]["id"] == c["run_id"], "artifact run identity")
    require(metadata["workflow_run"]["head_sha"] == c["source_commit"], "artifact source identity")


class GitHubResolver:
    def __init__(self, manifest, deadline, request_seconds):
        self.manifest, self.deadline, self.request_seconds = manifest, deadline, request_seconds
        self.location = None
        self.refreshed = 0.0
        self.opener = urllib.request.build_opener(NoRedirect())
        self.token = None

    def command(self, args):
        deadline_check(self.deadline)
        return subprocess.check_output(args, stderr=subprocess.DEVNULL,
                                       timeout=min(10, max(.01, self.deadline - time.monotonic())))

    def __call__(self, refresh=False):
        deadline_check(self.deadline)
        if self.location and not refresh and time.monotonic() - self.refreshed < 30:
            return self.location
        c = self.manifest["context"]
        route = "repos/" + c["repository"] + "/actions/artifacts/" + str(c["artifact_id"])
        check_service(json.loads(self.command(["gh", "api", route])), self.manifest)
        if self.token is None:
            self.token = self.command(["gh", "auth", "token"]).decode().strip()
            require(bool(self.token), "GitHub authentication unavailable")
        request = urllib.request.Request("https://api.github.com/" + route + "/zip",
                                         headers={"Authorization": "Bearer " + self.token})
        try:
            with self.opener.open(request, timeout=self.request_seconds):
                raise ValueError("artifact API redirect required")
        except urllib.error.HTTPError as error:
            try:
                require(error.code == 302, "artifact API redirect required")
                location = error.headers["Location"]
            finally:
                error.close()
        url = urllib.parse.urlsplit(location)
        require(url.scheme == "https" and not url.username and not url.password
                and url.port in (None, 443) and not url.fragment and url.hostname
                and (url.hostname.endswith(".blob.core.windows.net")
                     or url.hostname.endswith(".actions.githubusercontent.com")), "unapproved artifact storage")
        self.location, self.refreshed = location, time.monotonic()
        return location


def validate_zip(path, deadline, artifact=None):
    result = inspect_zip(path, artifact, deadline=deadline)
    return {key: result[key] for key in ("members", "expanded_bytes")}


def transfer(manifest, cache, output, *, seconds, request_seconds, attempts, chunk_bytes,
             resolver=None, opener=None):
    """Internal worker; caller holds the exclusive cache lock. Test URL injection
    is an internal API, never a CLI bypass of GitHub identity checks.
    """
    deadline = time.monotonic() + seconds
    directory(cache)
    directory(output.parent)
    require(not output.exists() and not output.is_symlink(), "output already exists")
    expected = manifest["artifact"]
    require(0 < expected["bytes"] <= MAX_BYTES, "artifact byte cap")
    identity = {"schema": "compact-artifact-cache/v1", "context": manifest["context"],
                "artifact": expected, "chunk_bytes": chunk_bytes}
    ledger_path = cache / "ledger.json"
    if ledger_path.exists() or ledger_path.is_symlink():
        ledger = read_json(ledger_path)
        require(ledger["identity"] == identity, "cache identity differs")
    else:
        ledger = {"identity": identity, "parts": {}}
        write_json(ledger_path, ledger)
    require(isinstance(ledger["parts"], dict), "cache parts")
    total = expected["bytes"]
    require(set(ledger["parts"]) <= {str(i) for i in range(math.ceil(total / chunk_bytes))}, "unknown cached range")
    resolver = resolver or GitHubResolver(manifest, deadline, request_seconds)
    opener = opener or urllib.request.build_opener(NoRedirect())
    reused = 0
    for i, start in enumerate(range(0, total, chunk_bytes)):
        deadline_check(deadline)
        end = min(start + chunk_bytes, total) - 1
        target = cache / ("part-%06d.bin" % i)
        row = ledger["parts"].get(str(i))
        if row:
            require(row["start"] == start and row["end"] == end, "cache geometry differs")
            require(digest(target, deadline) == (end - start + 1, row["sha256"]), "cached range changed")
            reused += 1
            continue
        require(not target.exists() and not target.is_symlink(), "unrecorded completed range")
        success = False
        for attempt in range(attempts):
            deadline_check(deadline)
            require(shutil.disk_usage(cache).free >= 2 * total + 1024**2, "insufficient artifact reserve")
            partial = cache / ("partial-%06d-%s.bin" % (i, uuid.uuid4().hex))
            try:
                location = resolver(refresh=attempt > 0)
                request = urllib.request.Request(location, headers={"Range": "bytes=%d-%d" % (start, end), "Accept-Encoding": "identity"})
                with opener.open(request, timeout=min(request_seconds, max(.01, deadline - time.monotonic()))) as response:
                    require(response.status == 206 and response.headers.get("Content-Range") == "bytes %d-%d/%d" % (start, end, total), "exact HTTP206 range required")
                    require(response.headers.get("Content-Encoding", "identity") == "identity", "encoded range refused")
                    if response.headers.get("Content-Length") is not None:
                        require(response.headers["Content-Length"] == str(end - start + 1), "range length differs")
                    count, h = 0, hashlib.sha256()
                    with partial.open("xb") as stream:
                        os.chmod(partial, 0o600)
                        while body := response.read(min(65536, end - start + 2 - count)):
                            deadline_check(deadline)
                            count += len(body)
                            require(count <= end - start + 1, "oversized range")
                            h.update(body)
                            stream.write(body)
                        require(count == end - start + 1, "truncated range")
                        stream.flush()
                        os.fsync(stream.fileno())
                os.link(partial, target)
                partial.unlink()
                ledger["parts"][str(i)] = {"start": start, "end": end, "sha256": h.hexdigest()}
                write_json(ledger_path, ledger, replace=True)
                success = True
                break
            except (OSError, ValueError, TimeoutError, http.client.HTTPException) as error:
                if isinstance(error, urllib.error.HTTPError):
                    error.close()
                write_json(cache / ("failure-%s.json" % uuid.uuid4().hex),
                           {"range": i, "attempt": attempt + 1, "error_type": type(error).__name__, "partial": partial.name if partial.exists() else None})
        require(success, "bounded range attempts exhausted")
    require(shutil.disk_usage(cache).free >= 2 * total + 1024**2, "insufficient assembly reserve")
    require(shutil.disk_usage(output.parent).free >= total + 1024**2, "insufficient output reserve")
    assembled = cache / ("assembled-%s.zip" % uuid.uuid4().hex)
    with assembled.open("xb") as stream:
        for i in range(math.ceil(total / chunk_bytes)):
            path = cache / ("part-%06d.bin" % i)
            row = ledger["parts"][str(i)]
            require(digest(path, deadline) == (row["end"] - row["start"] + 1, row["sha256"]), "range changed before assembly")
            with path.open("rb") as source:
                while body := source.read(1024**2):
                    deadline_check(deadline)
                    stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    require(digest(assembled, deadline) == (total, expected["sha256"]), "whole artifact identity differs")
    info = validate_zip(assembled, deadline, expected)
    deadline_check(deadline)
    # Copy to a private sibling first; a killed copy never exposes the final name.
    publication = output.with_name(output.name + ".partial-" + uuid.uuid4().hex)
    with publication.open("xb") as target, assembled.open("rb") as source:
        os.chmod(publication, 0o600)
        while body := source.read(1024**2):
            deadline_check(deadline)
            target.write(body)
        target.flush()
        os.fsync(target.fileno())
    require(digest(publication, deadline) == (total, expected["sha256"]), "publication identity differs")
    deadline_check(deadline)
    os.link(publication, output)
    publication.unlink()
    return {"status": "complete", "whole_artifact_verified": True, "bytes": total,
            "sha256": expected["sha256"], "reused_ranges": reused, **info}


def group_alive(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


class SupervisionFailure(RuntimeError):
    def __init__(self, closed):
        super().__init__("worker timeout, interruption or failure")
        self.group_closed = closed


def supervise(argv, seconds):
    process = subprocess.Popen(argv, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    failed, code = False, None
    try:
        code = process.wait(timeout=seconds)
    except (Exception, KeyboardInterrupt):
        failed = True
    finally:
        if group_alive(process.pid):
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
            if group_alive(process.pid):
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
        until = time.monotonic() + 1
        while group_alive(process.pid) and time.monotonic() < until:
            time.sleep(.01)
        closed = not group_alive(process.pid)
    if failed or not closed:
        raise SupervisionFailure(closed)
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "cache", "output", "receipt"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--request-seconds", type=float, default=20)
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument("--chunk-bytes", type=int, default=1024**2)
    parser.add_argument("--_worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--_token", help=argparse.SUPPRESS)
    parser.add_argument("--_manifest-sha", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    require(os.name == "posix", "POSIX supervision required")
    require(math.isfinite(args.seconds) and 0 < args.seconds <= 9000, "finite work budget required")
    require(math.isfinite(args.request_seconds) and 0 < args.request_seconds <= 120, "finite request budget required")
    require(1 <= args.attempts <= 3 and 65536 <= args.chunk_bytes <= 4 * 1024**2, "bounded attempts/geometry required")
    if args._worker:
        raw = read_regular(args.manifest, 4 * 1024**2)
        require(hashlib.sha256(raw).hexdigest() == args._manifest_sha, "frozen manifest differs")
        manifest = validate_manifest(parse_json(raw))
        owner = read_json(args.cache / "active.lock")
        require(owner["token"] == args._token and owner["pid"] == os.getppid(), "worker cache lock differs")
        binding = {"context": manifest["context"], "artifact": manifest["artifact"],
                   "manifest_sha256": args._manifest_sha}
        try:
            result = transfer(manifest, args.cache, args.output, seconds=args.seconds,
                              request_seconds=args.request_seconds, attempts=args.attempts, chunk_bytes=args.chunk_bytes)
        except Exception as error:
            write_json(args.receipt, {"status": "failed", "whole_artifact_verified": False,
                                     **binding, **safe_failure(error)})
            return 1
        write_json(args.receipt, {**result, **binding})
        return 0
    manifest = load_manifest(args.manifest)
    directory(args.cache.parent)
    if not args.cache.exists():
        args.cache.mkdir(mode=0o700)
    directory(args.cache)
    directory(args.receipt.parent)
    require(not args.receipt.exists() and not args.receipt.is_symlink(), "receipt already exists")
    token = uuid.uuid4().hex
    lock = args.cache / "active.lock"
    write_json(lock, {"token": token, "pid": os.getpid()})
    started = time.monotonic()
    closed = True
    raw = (json.dumps(manifest, sort_keys=True) + "\n").encode()
    frozen_sha = hashlib.sha256(raw).hexdigest()
    binding = {"context": manifest["context"], "artifact": manifest["artifact"], "manifest_sha256": frozen_sha}
    outcome = {"status": "failed", "whole_artifact_verified": False, **binding}
    def interrupted(signum, frame):
        raise InterruptedError("download interrupted")
    old_handler = signal.signal(signal.SIGTERM, interrupted)
    try:
        frozen = args.cache / ("manifest-%s.json" % token)
        with frozen.open("xb") as stream:
            os.chmod(frozen, 0o600)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        worker = args.cache / ("worker-%s.json" % token)
        # Reconstruct from parsed values: argparse also permits --option=value.
        command = [sys.executable, "-B", str(Path(__file__).resolve()),
                   "--manifest", str(frozen), "--cache", str(args.cache),
                   "--output", str(args.output), "--receipt", str(worker),
                   "--seconds", str(args.seconds),
                   "--request-seconds", str(args.request_seconds),
                   "--attempts", str(args.attempts),
                   "--chunk-bytes", str(args.chunk_bytes),
                   "--_worker", "--_token", token, "--_manifest-sha", frozen_sha]
        closed = False
        code = supervise(command, args.seconds)
        closed = True
        if worker.exists():
            result = read_json(worker)
            require(all(result.get(k) == v for k, v in binding.items()), "worker receipt binding differs")
            outcome.update(result)
        require(code == 0 and outcome["whole_artifact_verified"] is True, "worker failed")
    except (Exception, KeyboardInterrupt) as error:
        if isinstance(error, SupervisionFailure):
            closed = error.group_closed
        for key, value in safe_failure(error).items():
            outcome.setdefault(key, value)
    finally:
        signal.signal(signal.SIGTERM, old_handler)
        if closed and read_json(lock)["token"] == token:
            lock.unlink()
        outcome.update(process_group_closed=closed, elapsed_seconds=time.monotonic() - started,
                       transport_only=True, credentials_or_signed_urls_recorded=False)
        write_json(args.receipt, outcome)
    return 0 if outcome["whole_artifact_verified"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(type(error).__name__ + ": artifact transport refused", file=sys.stderr)
        raise SystemExit(1)
