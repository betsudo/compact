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
"""Compact, offline review indexes. An index never grants qualification."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time
import zipfile

SCHEMA = "compact-review-manifest/v1"
MAX_MANIFEST = 4 * 1024**2
MAX_RECEIPT = 256 * 1024
MAX_RECEIPTS = 2 * 1024**2
MAX_ARCHIVE = 2 * 1024**3
MAX_EXPANDED = 8 * 1024**3
MAX_MEMBERS = 50_000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse_json(raw):
    def reject_constant(value):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)


def stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def open_regular(path):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "ordinary input required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        require(stamp(os.fstat(fd)) == stamp(before), "input rebound")
        return os.fdopen(fd, "rb"), stamp(before)
    except BaseException:
        os.close(fd)
        raise


def read_regular(path, limit):
    stream, before = open_regular(path)
    with stream:
        require(before[4] <= limit, "input size cap")
        body = stream.read(limit + 1)
        require(len(body) <= limit and stamp(os.fstat(stream.fileno())) == before,
                "input changed or exceeds cap")
    require(stamp(Path(path).lstat()) == before, "input path changed")
    return body


def positive(value):
    return type(value) is int and value > 0


def digest(value, width):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{%d}" % width, value) is not None


def canonical_name(name):
    require(isinstance(name, str) and bool(name) and "\\" not in name and "\x00" not in name,
            "member name")
    p = PurePosixPath(name.rstrip("/"))
    require(not p.is_absolute() and ".." not in p.parts and str(p) == name.rstrip("/")
            and str(p) != "." and not re.match(r"^[A-Za-z]:", name), "member path")
    return name


def validate_context(context):
    require(isinstance(context, dict) and set(context) == {
        "repository", "source_commit", "execution_commit", "tree", "run_id",
        "run_attempt", "job_id", "artifact_id"}, "context fields")
    require(isinstance(context["repository"], str) and re.fullmatch(
        r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", context["repository"]), "repository")
    require(all(digest(context[k], 40) for k in ("source_commit", "execution_commit", "tree")),
            "full source/execution/tree identities")
    require(all(positive(context[k]) for k in ("run_id", "run_attempt", "job_id", "artifact_id")),
            "positive context IDs")


def validate_manifest(value):
    require(isinstance(value, dict) and set(value) == {
        "schema", "context", "artifact", "body_verified", "zip", "review", "qualification"},
        "manifest fields")
    require(value["schema"] == SCHEMA and value["qualification"] == "index-only", "manifest scope")
    validate_context(value["context"])
    artifact = value["artifact"]
    require(isinstance(artifact, dict) and set(artifact) == {"name", "bytes", "sha256"}, "artifact fields")
    require(isinstance(artifact["name"], str) and 0 < len(artifact["name"]) <= 512
            and not any(ord(c) < 32 for c in artifact["name"]), "artifact name")
    require(positive(artifact["bytes"]) and artifact["bytes"] <= MAX_ARCHIVE
            and digest(artifact["sha256"], 64), "bounded artifact identity")
    require(type(value["body_verified"]) is bool, "body verification flag")
    z = value["zip"]
    if value["body_verified"]:
        require(isinstance(z, dict) and set(z) == {"members", "expanded_bytes", "entries"}, "ZIP fields")
        require(type(z["members"]) is int and 0 <= z["members"] <= MAX_MEMBERS
                and isinstance(z["entries"], list) and len(z["entries"]) == z["members"], "ZIP count")
        names, total = set(), 0
        for row in z["entries"]:
            require(isinstance(row, dict) and set(row) == {"name", "bytes", "compressed_bytes", "crc32"},
                    "ZIP entry fields")
            canonical_name(row["name"])
            require(row["name"].rstrip("/") not in names, "duplicate ZIP entry")
            names.add(row["name"].rstrip("/"))
            require(all(type(row[k]) is int and row[k] >= 0 for k in ("bytes", "compressed_bytes", "crc32"))
                    and row["crc32"] < 2**32, "ZIP entry sizes")
            total += row["bytes"]
        require(type(z["expanded_bytes"]) is int and total == z["expanded_bytes"] <= MAX_EXPANDED,
                "ZIP expansion cap")
    else:
        require(z is None, "descriptor cannot claim ZIP inspection")
    require(isinstance(value["review"], list), "review list")
    names, total = set(), 0
    for row in value["review"]:
        require(isinstance(row, dict) and set(row) == {"name", "bytes", "sha256", "content"}, "receipt fields")
        canonical_name(row["name"])
        require(row["name"] not in names and isinstance(row["content"], str), "receipt identity")
        names.add(row["name"])
        raw = row["content"].encode("utf-8")
        require(type(row["bytes"]) is int and len(raw) == row["bytes"] <= MAX_RECEIPT
                and hashlib.sha256(raw).hexdigest() == row["sha256"], "receipt bytes/digest")
        parse_json(raw)
        total += len(raw)
    require(total <= MAX_RECEIPTS, "receipt total cap")
    return value


def load_manifest(path):
    return validate_manifest(parse_json(read_regular(path, MAX_MANIFEST)))


def descriptor(context, metadata):
    validate_context(context)
    require(isinstance(metadata, dict) and isinstance(metadata["workflow_run"], dict), "service metadata")
    require(positive(metadata["id"]) and positive(metadata["workflow_run"]["id"]), "service IDs")
    require(metadata["id"] == context["artifact_id"] and metadata["expired"] is False,
            "artifact ID/expiry")
    require(metadata["workflow_run"]["id"] == context["run_id"]
            and metadata["workflow_run"]["head_sha"] == context["source_commit"], "service source/run")
    require(isinstance(metadata["digest"], str) and metadata["digest"].startswith("sha256:"),
            "service digest required")
    return validate_manifest(dict(schema=SCHEMA, context=context,
        artifact=dict(name=metadata["name"], bytes=metadata["size_in_bytes"],
                      sha256=metadata["digest"][7:]), body_verified=False,
        zip=None, review=[], qualification="index-only"))


def inspect_zip(path, artifact=None, *, deadline=None):
    """Read the whole file and every ZIP body/CRC, without extracting members."""
    def tick():
        if deadline is not None:
            require(time.monotonic() < deadline, "archive inspection deadline")
    stream, before = open_regular(path)
    with stream:
        require(before[4] <= MAX_ARCHIVE, "archive byte cap")
        whole = hashlib.sha256()
        for block in iter(lambda: stream.read(1024**2), b""):
            tick()
            whole.update(block)
        if artifact is not None:
            require((before[4], whole.hexdigest()) == (artifact["bytes"], artifact["sha256"]),
                    "whole archive identity")
        stream.seek(0)
        entries, names, total = [], set(), 0
        with zipfile.ZipFile(stream) as archive:
            require(len(archive.infolist()) <= MAX_MEMBERS, "ZIP member cap")
            for entry in archive.infolist():
                tick()
                canonical_name(entry.filename)
                name = entry.filename.rstrip("/")
                kind = stat.S_IFMT(entry.external_attr >> 16)
                require(name not in names and kind in (0, stat.S_IFREG, stat.S_IFDIR)
                        and not entry.flag_bits & 1, "ZIP namespace/type/encryption")
                names.add(name)
                total += entry.file_size
                require(total <= MAX_EXPANDED, "ZIP expansion cap")
                count = 0
                with archive.open(entry) as member:
                    for block in iter(lambda: member.read(64 * 1024), b""):
                        tick()
                        count += len(block)
                        require(count <= entry.file_size, "ZIP body exceeds header")
                require(count == entry.file_size, "ZIP body truncated")
                entries.append(dict(name=entry.filename, bytes=entry.file_size,
                                    compressed_bytes=entry.compress_size, crc32=entry.CRC))
        require(stamp(os.fstat(stream.fileno())) == before, "archive changed")
    require(stamp(Path(path).lstat()) == before, "archive path changed")
    return {"members": len(entries), "expanded_bytes": total, "entries": entries}


def add_receipts(manifest, receipts):
    result = dict(manifest, review=list(manifest["review"]))
    for name, path in receipts:
        raw = read_regular(path, MAX_RECEIPT)
        parse_json(raw)
        result["review"].append(dict(name=name, bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(), content=raw.decode("utf-8")))
    return validate_manifest(result)


def write_manifest(path, manifest):
    validate_manifest(manifest)
    body = (json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                       allow_nan=False) + "\n").encode()
    require(len(body) <= MAX_MANIFEST, "manifest size cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    describe = sub.add_parser("describe", help="Bind supplied context to GitHub artifact metadata; no body claim")
    describe.add_argument("--context", required=True)
    describe.add_argument("--metadata", required=True)
    describe.add_argument("--review-json", action="append", default=[], metavar="NAME=PATH")
    describe.add_argument("--output", required=True)
    create = sub.add_parser("create", help="Inspect a whole archive and embed explicitly selected JSON receipts")
    create.add_argument("--manifest", required=True)
    create.add_argument("--archive", required=True)
    create.add_argument("--review-json", action="append", default=[], metavar="NAME=PATH")
    create.add_argument("--output", required=True)
    create.add_argument("--seconds", type=float, default=300)
    verify = sub.add_parser("verify", help="Check the manifest and independently inspect its whole archive")
    verify.add_argument("--manifest", required=True)
    verify.add_argument("--archive", required=True)
    verify.add_argument("--seconds", type=float, default=300)
    args = parser.parse_args(argv)
    try:
        receipts = []
        for value in getattr(args, "review_json", []):
            require("=" in value, "receipt NAME=PATH required")
            receipts.append(value.split("=", 1))
        if args.command == "describe":
            context = parse_json(read_regular(args.context, MAX_RECEIPT))
            metadata = parse_json(read_regular(args.metadata, MAX_RECEIPT))
            write_manifest(args.output, add_receipts(descriptor(context, metadata), receipts))
        else:
            require(math.isfinite(args.seconds) and 0 < args.seconds <= 3600, "finite inspection budget")
            manifest = load_manifest(args.manifest)
            observed = inspect_zip(args.archive, manifest["artifact"], deadline=time.monotonic() + args.seconds)
            if args.command == "verify":
                require(manifest["body_verified"] and observed == manifest["zip"], "archive index differs")
            else:
                manifest = add_receipts(dict(manifest, body_verified=True, zip=observed), receipts)
                write_manifest(args.output, manifest)
        print(json.dumps({"status": "SUCCESS", "qualification": "index-only"}))
        return 0
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, RecursionError, zipfile.BadZipFile) as error:
        print(json.dumps({"status": "FAILED", "errorType": type(error).__name__}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
