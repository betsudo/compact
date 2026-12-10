// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//  	http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
fn main() {
    let input = "../../tools/compact-rust-backend/tests/effect-plan-merkle-schema20-ir.json";
    println!("cargo:rerun-if-changed={input}");
    let contract = serde_json::from_slice(&std::fs::read(input).unwrap()).unwrap();
    let rendered = compact_rust_backend::render_with_capabilities(&contract).unwrap();
    assert_eq!(rendered.capabilities.circuits.len(), 7);
    for circuit in &rendered.capabilities.circuits {
        assert!(
            circuit.recorded && circuit.observed_call,
            "{}: {circuit:?}",
            circuit.name
        );
    }
    std::fs::write(
        std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap()).join("contract.rs"),
        rendered.source,
    )
    .unwrap();
    let nested_input =
        "../../tools/compact-rust-backend/tests/effect-plan-merkle-nested-schema20-ir.json";
    println!("cargo:rerun-if-changed={nested_input}");
    let nested_ir: serde_json::Value =
        serde_json::from_slice(&std::fs::read(nested_input).unwrap()).unwrap();
    let fields = nested_ir["ledger_fields"].as_array().unwrap();
    let plain = fields.iter().find(|field| field["id"] == "plain").unwrap();
    let historic = fields
        .iter()
        .find(|field| field["id"] == "historic")
        .unwrap();
    assert_eq!(plain["path"], serde_json::json!([0, 0]));
    assert_eq!(historic["path"], serde_json::json!([1, 14]));
    let nested =
        compact_rust_backend::render_with_capabilities(&serde_json::from_value(nested_ir).unwrap())
            .unwrap();
    assert_eq!(nested.capabilities.circuits.len(), 1);
    assert!(
        nested.capabilities.circuits[0].recorded && nested.capabilities.circuits[0].observed_call,
        "nested Merkle: {:?}",
        nested.capabilities.circuits[0]
    );
    // This test crate hosts two generated contracts. Rebase only the secondary
    // generated crate's internal references into its dedicated Rust module.
    // Production emission and the retained IR remain unmodified.
    let source = compact_rust_backend::place_generated_source_in_module(&nested.source, "nested")
        .expect("generated nested contract has valid source spans");
    std::fs::write(
        std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap()).join("nested.rs"),
        source,
    )
    .unwrap();
    // Independent source-only regression control; not a new Compact fixture or proof.
    let byte_control = r#"
pub use midnight_compact_runtime as runtime;
pub fn bytes() -> runtime::FixedBytes<7> { runtime::FixedBytes::new(*b"crate::") }
pub fn hash() -> runtime::Field {
    crate::runtime::transient_hash(crate::runtime::FixedBytes::new(*b"crate::"))
}
"#;
    std::fs::write(
        std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap())
            .join("relocation-byte-control.rs"),
        compact_rust_backend::place_generated_source_in_module(byte_control, "nested").unwrap(),
    )
    .unwrap();
}
