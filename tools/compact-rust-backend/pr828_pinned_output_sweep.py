#!/usr/bin/env python3
"""One-off, exact-emitter diagnostic for retained Ledger 9 contract/lib.rs pins."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parent / "tests"
OUT = Path(os.environ["RUNNER_TEMP"]) / "pr828-pinned-output-sweep"
COMPILER = Path(os.environ["COMPACTC"])

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_pins(path):
    data = json.loads((ROOT / path).read_text())
    return data["source"] if "source" in data else data

named = [
    ("micro-dao", "test-center/test-contracts/micro-dao.compact", ["--skip-zk"], ["micro-dao-state-ledger9-artifacts.json"]),
    ("field-observation", "examples/rust_backend/field_observation_oracle.compact", ["--rust-require-recording", "--skip-zk"], ["field-observation-ledger9-artifacts.json"]),
    ("canonical-output-order", "examples/rust_backend/canonical_output_order_oracle.compact", ["--rust-require-recording", "--skip-zk"], ["canonical-output-order-ledger9-artifacts.json"]),
    ("terminal-lexical", "examples/rust_backend/terminal_lexical_return_oracle.compact", ["--rust-require-recording", "--skip-zk"], ["terminal-lexical-ledger9-artifacts.json"]),
    ("transient-receive-send", "examples/rust_backend/transient_receive_send_oracle.compact", ["--rust-require-recording", "--skip-zk"], ["transient-receive-send-ledger9-artifacts.json"]),
    ("composite-planned", "examples/rust_backend/stateful_struct_oracle.compact", ["--rust-require-recording"], ["composite-planned-ledger9-artifacts.json"]),
    ("composite-transfer", "examples/rust_backend/composite_zswap_transfer_oracle.compact", ["--rust-require-recording"], ["composite-transfer-ledger9-artifacts.json"]),
    ("coracle", "test-center/test-contracts/coracle.compact", ["--skip-zk"], ["coracle-guess-ledger9-artifacts.json", "coracle-concede-ledger9-artifacts.json", "coracle-start-ledger9-artifacts.json", "coracle-withdraw-ledger9-artifacts.json"]),
    ("stateful-assert", "examples/rust_backend/stateful_assert_oracle.compact", ["--skip-zk"], ["stateful-assert-ledger9-artifacts.json"]),
]
vector = [
    ("aggregate_literal_projection_widening", "helper"),
    ("direct_stateful_vector_literal_returns", "direct_branch_proofs"),
    ("fold_vector_result_widening", "helper"),
    ("stateful_local_vector_widening", "proofs"),
    ("stateful_product_vector_widening", "proofs"),
    ("stateful_vector_value_widening", "proofs"),
    ("vector_alias_source_widening", "helper"),
    ("stateful_vector_product_elements", "helper"),
    ("stateful_vector_product_elements", "proof_candidate"),
    ("stateful_vector_product_elements", "checked_helper"),
    ("struct_member_literal_widening", "helper"),
]

cases = []
for name, source, flags, manifests in named:
    cases.append((name, source, ["--target", "rust", *flags],
                  [f"tools/compact-rust-backend/tests/{p}" for p in manifests], False))
cases.append(("shielded-send", "examples/rust_backend/shielded_send_oracle.compact",
              ["--target", "rust", "--rust-require-recording"], [], False))
for owner, name in vector:
    source = f"examples/rust_backend/{owner}/{name}.compact"
    flags = ["--target", "rust", "--target", "ts", "--skip-zk", "--feature-zkir-v3",
             "--rust-runtime-root", str(ROOT), "--rust-functional-ledger9", "--rust-require-recording"]
    manifest = f"tools/compact-rust-backend/tests/{owner}/ledger9-goldens/{name}/artifacts.json"
    cases.append((f"{owner}__{name}", source, flags, [manifest], True))
assert len(cases) == 21 and len({row[0] for row in cases}) == 21
assert COMPILER.is_file() and OUT.is_dir()
rows = []
for name, source, flags, manifests, relative_source in cases:
    source_file = ROOT / source
    assert source_file.is_file(), source
    pins = [(manifest, read_pins(manifest)) for manifest in manifests]
    if name == "shielded-send":
        pins = [("tools/compact-rust-proof-smoke/src/shielded_send.rs:45", {
            "contract/lib.rs": "4ee769974c7896ed75aa78f9092e5c776a6ec6ebd12efbc6676e71aee7d2e465",
            "zkir/send_to_self.zkir": "8af8fdfcd1c11a1813ea0933cde79968b634848a0164c2c417d11d6d19868fc9",
        })]
    with tempfile.TemporaryDirectory(prefix="pr828-pinned-") as temp:
        output = Path(temp) / "generated"
        source_arg = source if relative_source else str(source_file)
        command = [str(COMPILER), *flags, source_arg, str(output)]
        process = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=300)
        row = {"case": name, "source": source, "source_sha256": sha(source_file.read_bytes()),
               "command": command, "exit_code": process.returncode,
               "stdout_sha256": sha(process.stdout.encode()), "stderr_sha256": sha(process.stderr.encode()),
               "manifest_comparisons": []}
        (OUT / f"{name}.log").write_text(process.stdout + "\nSTDERR\n" + process.stderr)
        if process.returncode == 0:
            lib = output / "contract/lib.rs"
            assert lib.is_file(), name
            target = OUT / "files" / name / "contract"
            target.mkdir(parents=True)
            shutil.copyfile(lib, target / "lib.rs")
            row["generated_sha256"] = sha(lib.read_bytes())
            row["generated_bytes"] = lib.stat().st_size
            ir = output / "contract/compact-rust-ir.json"
            if ir.is_file():
                shutil.copyfile(ir, target / "compact-rust-ir.json")
                row["ir_sha256"] = sha(ir.read_bytes())
            for manifest, expected in pins:
                comparisons = {}
                for path, digest in expected.items():
                    if path.startswith("keys/") or path.endswith(".bzkir"):
                        continue
                    item = output / path
                    actual = sha(item.read_bytes()) if item.is_file() else None
                    comparisons[path] = {"expected": digest, "actual": actual, "match": actual == digest}
                    if actual != digest and item.is_file() and path != "contract/lib.rs":
                        mismatch = OUT / "mismatches" / name / path
                        mismatch.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(item, mismatch)
                row["manifest_comparisons"].append({"manifest": manifest, "paths": comparisons})
        rows.append(row)
        print(name, process.returncode, row.get("generated_sha256"), flush=True)
result = {"schema": "pr828-pinned-output-sweep/v1", "cases": len(rows), "rows": rows,
          "compile_failures": [r["case"] for r in rows if r["exit_code"] != 0]}
(OUT / "sweep.json").write_text(json.dumps(result, indent=2) + "\n")
print("compiled", len(rows) - len(result["compile_failures"]), "of", len(rows), flush=True)
sys.exit(1 if result["compile_failures"] else 0)
