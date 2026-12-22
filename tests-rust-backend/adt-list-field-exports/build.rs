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
    let input = "../../tools/compact-rust-backend/tests/adt-list-field-exports-schema20-ir.json";
    let original = "../../tools/compact-rust-backend/fixtures/upstream-672/list-field-exports/list_field.compact";
    println!("cargo:rerun-if-changed={input}");
    println!("cargo:rerun-if-changed={original}");
    let fixture = std::fs::read(original).expect("intact pinned original fixture");
    assert_eq!(fixture.len(), 1130);
    assert_eq!(
        format!("{:x}", Sha256::digest(&fixture)),
        "02284078c3f50d020e1f5081c87e178d7c818494bdc2cd8a3784095325bca899"
    );
    let bytes = std::fs::read(input).expect("fresh whole original IR");
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        "b0924829475503f04dec2ae323e61b431c20e0ee3b7bbecb30cf37633ffe819d"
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
        serde_json::json!({"kind":"list","ty":{"kind":"field"}})
    );
    let names = [
        "reset_to_default",
        "head",
        "is_empty",
        "length",
        "pop_front",
        "push_front",
    ];
    let circuits = metadata["stateful_circuits"].as_array().unwrap();
    assert_eq!(circuits.len(), names.len());
    for (circuit, name) in circuits.iter().zip(names) {
        assert_eq!(circuit["name"], name);
    }
    let contract = serde_json::from_slice(&bytes).unwrap();
    let rendered = compact_rust_backend::render_with_capabilities(&contract).unwrap();
    assert_eq!(rendered.capabilities.circuits.len(), names.len());
    for (circuit, name) in rendered.capabilities.circuits.iter().zip(names) {
        assert_eq!(circuit.name, name);
        assert!(circuit.recorded && circuit.observed_call);
    }
    assert_eq!(
        format!("{:x}", Sha256::digest(rendered.source.as_bytes())),
        "dbdca481bcedd61361cb04295152d80df3326ca87ac08fa3ad6bce89811b8568"
    );
    let output = std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap());
    std::fs::write(output.join("contract.rs"), rendered.source).unwrap();
}
