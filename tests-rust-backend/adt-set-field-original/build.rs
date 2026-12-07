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

use sha2::{Digest, Sha256};

fn main() {
    let input = "../../tools/compact-rust-backend/tests/adt-set-field-original-schema20-ir.json";
    let original = "../../tools/compact-rust-backend/fixtures/upstream-672/set-field-original/set_field.compact";
    println!("cargo:rerun-if-changed={input}");
    println!("cargo:rerun-if-changed={original}");
    let fixture = std::fs::read(original).expect("intact pinned original fixture");
    assert_eq!(fixture.len(), 1459);
    assert_eq!(
        format!("{:x}", Sha256::digest(&fixture)),
        "07a6b0aae4ce176b55fd33e7004856461dfe0922cc53c799f11bd1e3fb76e673"
    );
    let bytes = std::fs::read(input).expect("fresh whole original IR");
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        "24df2844220763cd1cbbb8b65e305674102d9b77c0c35d5606f25f6f2bb470e9"
    );
    let metadata: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(metadata["schema_version"], 20);
    assert_eq!(metadata["witnesses"], serde_json::json!([]));
    assert_eq!(metadata["circuits"], serde_json::json!([]));
    assert_eq!(metadata["ledger_fields"].as_array().unwrap().len(), 1);
    assert_eq!(metadata["ledger_fields"][0]["id"], "c");
    assert_eq!(metadata["ledger_fields"][0]["path"], serde_json::json!([0]));
    assert_eq!(
        metadata["ledger_fields"][0]["declaration"],
        serde_json::json!({"kind":"set","ty":{"kind":"field"}})
    );
    assert_eq!(metadata["stateful_circuits"].as_array().unwrap().len(), 1);
    assert_eq!(metadata["stateful_circuits"][0]["name"], "test");
    let contract = serde_json::from_slice(&bytes).unwrap();
    let rendered = compact_rust_backend::render_with_capabilities(&contract).unwrap();
    assert_eq!(rendered.capabilities.circuits.len(), 1);
    let circuit = &rendered.capabilities.circuits[0];
    assert_eq!(circuit.name, "test");
    assert!(circuit.recorded && circuit.observed_call);
    assert_eq!(
        format!("{:x}", Sha256::digest(rendered.source.as_bytes())),
        "d82cbc9fa4bf03b2a6e80d5bbff76a540899a34ec5d9ae691d1ccc0657315960"
    );
    let output = std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap());
    std::fs::write(output.join("contract.rs"), rendered.source).unwrap();
}
