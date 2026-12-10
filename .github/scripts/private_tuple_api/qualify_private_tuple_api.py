#!/usr/bin/env python3
"""Draft: source-bound generated tuple public API compile on hosted Linux.

Source-only until independently reviewed and staged with the diagnostic workflow.
No proof or contract execution is attempted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import time
import tomllib

SOURCE_HEAD = "d55183d8d38a5f82ffd0ac5ae98ad5785dd21dd6"
ROOT_LOCK_SHA256 = "3896eb2c06d7ce6fe118958ec9c8ec52ecf63bcea5a0bdf6fd004a5476f9b899"
CASES = {
    "tuple12_result": {
        "source": "examples/rust_backend/recorded_tuple12_result.compact",
        "source_sha256": "3aa29231e12dcdff65d7fbd4647490cce678493a4198132b006285553931a2bd",
        "ir": "tools/compact-rust-backend/tests/tuple12-result-ir.json",
        "ir_sha256": "674210c425451d4d6fcdefc9344f781fd7e748262c26d43bf7023aeaff3c2733",
        "package": "compact-contract-recorded-tuple12-result",
        "api": "api_tuple12.rs",
        "api_sha256": "98469c9fa534b68a057b2819dce1fce4b8c05325c7d92a2d03677821e2820773",
    },
    "tuple13_result": {
        "source": "examples/rust_backend/recorded_tuple13_result.compact",
        "source_sha256": "7f36e0d12d22b1231f37ec00d54d908d13459d70697f867699bccdf795710985",
        "ir": "tools/compact-rust-backend/tests/tuple13-result-ir.json",
        "ir_sha256": "b638ea13297abc2da67ee3925af207f844d4966419e4bb1b43fca8df8f2ccbd1",
        "package": "compact-contract-recorded-tuple13-result",
        "api": "api_tuple13.rs",
        "api_sha256": "212b2b9961fbb6d4accbae1ac7881f971ea2a890db6a6f12539dcc408e82acae",
    },
}


def sha(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"regular file required: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tool_sha(path: Path) -> tuple[str, str]:
    # Nix outputs may contain an executable symlink. The authenticated closure
    # already verifies its NAR; record and hash the resolved regular target.
    target = path.resolve(strict=True)
    if not str(target).startswith("/nix/store/") or not os.access(path, os.X_OK):
        raise ValueError(f"imported executable is outside Nix store or not executable: {path}")
    return str(target), sha(target)


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def inventory(root: Path) -> dict[str, str]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"regular directory required: {root}")
    found = {}
    for path in sorted(root.rglob("*")):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f"nonregular generated entry: {path}")
        name = path.relative_to(root).as_posix()
        if ".." in Path(name).parts:
            raise ValueError(f"unsafe generated name: {name}")
        found[name] = sha(path)
    return found


def external_key(row: dict) -> tuple[str, str, str | None]:
    return row["name"], row["version"], row.get("source")


def check_graph(metadata: dict, root_lock: Path, private_lock: Path,
                manifest: Path, root: Path) -> dict:
    nodes = metadata.get("resolve", {}).get("nodes")
    packages = metadata.get("packages")
    if not isinstance(nodes, list) or not isinstance(packages, list):
        raise ValueError("complete Cargo metadata required")
    active = {node["id"] for node in nodes}
    resolved = [row for row in packages if row["id"] in active]
    expected_local = {
        manifest.resolve(),
        (root / "runtime-rs/Cargo.toml").resolve(),
        (root / "runtime-rs-macros/Cargo.toml").resolve(),
    }
    actual_local = {Path(row["manifest_path"]).resolve() for row in resolved if row.get("source") is None}
    if actual_local != expected_local or sum(row.get("source") is None for row in resolved) != 3:
        raise ValueError(f"unexpected source-local graph: {sorted(map(str, actual_local))}")
    root_rows = tomllib.loads(root_lock.read_text())["package"]
    private_rows = tomllib.loads(private_lock.read_text())["package"]
    root_external = {external_key(row): row.get("checksum") for row in root_rows if row.get("source")}
    private_external = {external_key(row): row.get("checksum") for row in private_rows if row.get("source")}
    active_rows = [row for row in resolved if row.get("source")]
    active_external = {external_key(row) for row in active_rows}
    if (len(active_external) != len(active_rows)
            or active_external != set(private_external)
            or any(key not in root_external or root_external[key] != checksum
                   for key, checksum in private_external.items())):
        raise ValueError("metadata external set or private/root lock checksums differ")
    return {"local_manifests": sorted(map(str, actual_local)),
            "root_external_count": len(root_external),
            "private_external_count": len(private_external)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--workflow", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--diagnostic-head", required=True)
    args = parser.parse_args()
    root, compiler, output = args.root.resolve(strict=True), args.compiler.absolute(), args.output.absolute()
    if not __debug__ or output.exists() or output.is_symlink():
        parser.error("nonoptimized Python and absent output directory required")
    output.mkdir(parents=True, mode=0o700)
    report_path = output / "report.json"
    report = {"status": "INCOMPLETE", "source_head": SOURCE_HEAD,
              "diagnostic_head": args.diagnostic_head, "scope": "generated public Rust API compile only",
              "commands": [], "cases": {}}
    began = time.monotonic()

    def run(label: str, command: list[str], *, timeout: int = 300) -> str:
        command = list(map(str, command))
        out, err = output / f"{label}.stdout", output / f"{label}.stderr"
        row = {"label": label, "command": command, "stdout": str(out), "stderr": str(err)}
        report["commands"].append(row)
        started = time.monotonic()
        caps = {"stdout": 32 * 1024**2 if label.endswith("-metadata") else 8 * 1024**2,
                "stderr": 8 * 1024**2}
        streams = {name: {"cap_bytes": cap, "observed_bytes": 0, "retained_bytes": 0,
                          "observed_hash": hashlib.sha256(), "truncated": False, "complete": False}
                   for name, cap in caps.items()}
        reason = None
        with out.open("xb") as stdout_log, err.open("xb") as stderr_log:
            try:
                process = subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, start_new_session=True,
                                           env=dict(os.environ, CARGO_NET_OFFLINE="true"))
            except BaseException as error:
                row["spawn_error"] = repr(error)
                raise
            selector = selectors.DefaultSelector()
            selector.register(process.stdout, selectors.EVENT_READ, ("stdout", stdout_log))
            selector.register(process.stderr, selectors.EVENT_READ, ("stderr", stderr_log))
            killed_at = None

            def stop(message: str) -> None:
                nonlocal reason, killed_at
                if reason is None:
                    reason = message
                    killed_at = time.monotonic()
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

            try:
                while selector.get_map():
                    if time.monotonic() - started >= timeout:
                        stop(f"wall_timeout_{timeout}_seconds")
                    if killed_at is not None and time.monotonic() - killed_at > 10:
                        break  # A descendant kept a pipe open after the process group was killed.
                    for key, _ in selector.select(timeout=0.25):
                        name, retained = key.data
                        chunk = os.read(key.fileobj.fileno(), 65536)
                        state = streams[name]
                        if not chunk:
                            state["complete"] = True
                            selector.unregister(key.fileobj)
                            key.fileobj.close()
                            continue
                        state["observed_bytes"] += len(chunk)
                        state["observed_hash"].update(chunk)
                        remaining = state["cap_bytes"] - state["retained_bytes"]
                        kept = chunk[:remaining] if remaining else b""
                        if kept:
                            retained.write(kept)
                            state["retained_bytes"] += len(kept)
                        if len(chunk) > len(kept):
                            state["truncated"] = True
                            stop(f"{name}_exceeded_{state['cap_bytes']}_bytes")
            finally:
                for key in list(selector.get_map().values()):
                    selector.unregister(key.fileobj)
                    key.fileobj.close()
                selector.close()
                if process.poll() is None:
                    stop(reason or "pipe_drain_incomplete")
                try:
                    exit_code = process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    stop(reason or "process_unreaped")
                    exit_code = process.wait(timeout=5)
        row.update(exit_code=exit_code, elapsed_seconds=round(time.monotonic() - started, 3),
                   stop_reason=reason)
        for name, path in (("stdout", out), ("stderr", err)):
            state = streams[name]
            row[name + "_stream"] = {
                "cap_bytes": state["cap_bytes"], "observed_bytes": state["observed_bytes"],
                "retained_bytes": state["retained_bytes"], "truncated": state["truncated"],
                "complete": state["complete"],
                "observed_sha256": state["observed_hash"].hexdigest(),
                "retained_sha256": sha(path),
            }
        if reason or exit_code or any(state["truncated"] or not state["complete"] for state in streams.values()):
            raise RuntimeError(f"{label} failed, exceeded log cap, timed out, or left output incomplete")
        return out.read_text()

    try:
        if git(root, "rev-parse", "HEAD") != SOURCE_HEAD or git(root, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError("source checkout is not clean exact 9ad8167a")
        if sha(root / "Cargo.lock") != ROOT_LOCK_SHA256:
            raise ValueError("exact root Cargo.lock changed")
        if compiler.name != "compactc" or not (compiler.parent / "compactc-scheme").is_file():
            raise ValueError("imported compiler/sibling Scheme executable missing")
        report["compiler_resolved_path"], report["compiler_sha256"] = tool_sha(compiler)
        report["scheme_resolved_path"], report["scheme_sha256"] = tool_sha(compiler.parent / "compactc-scheme")
        report["root_lock_sha256"] = ROOT_LOCK_SHA256
        if not args.diagnostic_head or len(args.diagnostic_head) != 40:
            raise ValueError("exact diagnostic source commit required")
        report["diagnostic_script_sha256"] = sha(Path(__file__))
        report["diagnostic_workflow_sha256"] = sha(args.workflow)
        sys.path.insert(0, str(root / "tools/compact-rust-backend"))
        from check_functional_effects import generated_manifest_snapshot
        registry = json.loads((root / "tools/compact-rust-backend/fixture_registry.json").read_text())
        rows = {row["source"]: row for row in registry["sources"]}
        root_patch = tomllib.loads((root / "Cargo.toml").read_text())["patch"]["crates-io"]
        runtime_dependencies = tomllib.loads((root / "runtime-rs/Cargo.toml").read_text())["dependencies"]
        zk_patches = {name: {"git": runtime_dependencies[name]["git"],
                             "rev": runtime_dependencies[name]["rev"]}
                      for name in ("midnight-circuits", "midnight-curves", "midnight-proofs",
                                   "midnight-zk-stdlib")}
        expected_patch = dict(root_patch, **zk_patches)
        for case, spec in CASES.items():
            source, ir = root / spec["source"], root / spec["ir"]
            entry = rows[spec["source"]]
            if (entry["role"] != "compiler_probe" or entry["frontend_flags"] != []
                    or entry["source_sha256"] != spec["source_sha256"]
                    or entry["retained_ir_sha256"] != spec["ir_sha256"]
                    or sha(source) != spec["source_sha256"] or sha(ir) != spec["ir_sha256"]):
                raise ValueError(f"registry/source/retained-IR binding changed: {case}")
            api = Path(__file__).with_name(spec["api"])
            if sha(api) != spec["api_sha256"]:
                raise ValueError(f"reviewed API source changed: {case}")
            child, raw, private = output / case, output / case / "raw", output / case / "private"
            child.mkdir()
            run(f"{case}-generate", [compiler, "--target", "rust", "--skip-zk",
                                        "--rust-runtime-root", root, source, raw])
            assets = generated_manifest_snapshot(raw)
            raw_map = inventory(raw)
            if not {"compiler/contract-manifest.json", "contract/Cargo.toml", "contract/lib.rs"} <= raw_map.keys():
                raise ValueError(f"incomplete generated publication: {case}")
            cargo = tomllib.loads((raw / "contract/Cargo.toml").read_text())
            if (cargo["package"]["name"] != spec["package"]
                    or cargo["dependencies"]["midnight-compact-runtime"] !=
                        {"path": str(root / "runtime-rs"), "package": "midnight-compact-runtime"}
                    or cargo["patch"]["crates-io"] != expected_patch
                    or (raw / "contract/Cargo.lock").exists()):
                raise ValueError(f"generated package/runtime/patch identity changed: {case}")
            shutil.copytree(raw, private, symlinks=False)
            if inventory(private) != raw_map:
                raise ValueError(f"private copy differs from raw publication: {case}")
            lock = private / "contract/Cargo.lock"
            lock.write_bytes((root / "Cargo.lock").read_bytes())
            manifest = private / "contract/Cargo.toml"
            case_report = {"source_sha256": sha(source), "retained_ir_sha256": sha(ir),
                           "api_source_sha256": sha(api), "raw_files_sha256": raw_map,
                           "authenticated_assets": assets, "private_lock_seed_sha256": sha(lock)}
            report["cases"][case] = case_report
            metadata = json.loads(run(f"{case}-metadata", ["cargo", "metadata", "--offline",
                                                           "--format-version", "1", "--all-features",
                                                           "--manifest-path", manifest], timeout=600))
            case_report["graph"] = check_graph(metadata, root / "Cargo.lock", lock, manifest, root)
            resolved_lock_sha = sha(lock)
            if inventory(private) != dict(raw_map, **{"contract/Cargo.lock": resolved_lock_sha}):
                raise ValueError(f"metadata changed source beyond private lock: {case}")
            case_report["resolved_lock_sha256"] = resolved_lock_sha
            run(f"{case}-crate", ["cargo", "check", "--locked", "--offline", "--all-features",
                                  "--manifest-path", manifest], timeout=900)
            if inventory(private) != dict(raw_map, **{"contract/Cargo.lock": resolved_lock_sha}):
                raise ValueError(f"crate check changed private source/lock: {case}")
            api_target = private / "contract/tests/api_signatures.rs"
            api_target.parent.mkdir()
            shutil.copyfile(api, api_target)
            run(f"{case}-api", ["cargo", "check", "--locked", "--offline", "--all-features",
                                "--tests", "--manifest-path", manifest], timeout=900)
            expected = dict(raw_map, **{"contract/Cargo.lock": resolved_lock_sha,
                                        "contract/tests/api_signatures.rs": spec["api_sha256"]})
            if (inventory(private) != expected or inventory(raw) != raw_map
                    or generated_manifest_snapshot(raw) != assets
                    or sha(root / "Cargo.lock") != ROOT_LOCK_SHA256
                    or tool_sha(compiler) != (report["compiler_resolved_path"], report["compiler_sha256"])
                    or tool_sha(compiler.parent / "compactc-scheme") !=
                        (report["scheme_resolved_path"], report["scheme_sha256"])):
                raise ValueError(f"source/asset/compiler binding changed after API compile: {case}")
            case_report["status"] = "PASS_PUBLIC_API_COMPILE_ONLY"
        if git(root, "rev-parse", "HEAD") != SOURCE_HEAD or git(root, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError("tracked source changed during qualification")
        report["status"] = "PASS_TWO_PRIVATE_TUPLE_PUBLIC_APIS_ONLY"
    except BaseException as error:
        report["status"] = "FAIL_OR_INCOMPLETE"
        report["error"] = repr(error)
        raise
    finally:
        report["elapsed_seconds"] = round(time.monotonic() - began, 3)
        with report_path.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps({"status": report["status"], "report": str(report_path),
                          "report_sha256": sha(report_path)}))


if __name__ == "__main__":
    main()
