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
    let input = "../../tools/compact-rust-backend/tests/adt-list-enum-original-schema20-ir.json";
    let original = "../../tools/compact-rust-backend/fixtures/upstream-672/list-enum-original/list_enum.compact";
    println!("cargo:rerun-if-changed={input}");
    println!("cargo:rerun-if-changed={original}");
    let fixture = std::fs::read(original).expect("intact pinned original fixture");
    assert_eq!(fixture.len(), 1618);
    assert_eq!(
        format!("{:x}", Sha256::digest(&fixture)),
        "f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
    );
    let bytes = std::fs::read(input).expect("fresh whole original IR");
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        "172fe5906494f027bff8185162cbd7b604030929d34ec1db5c77ff06676807ae"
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
        serde_json::json!({"kind":"list","ty":{"kind":"enum","name":"Names","variants":["bill","sally","fred","george"]}})
    );
    assert_eq!(metadata["stateful_circuits"].as_array().unwrap().len(), 1);
    assert_eq!(metadata["stateful_circuits"][0]["name"], "test");
    assert_eq!(
        metadata["stateful_circuits"][0]["parameters"],
        serde_json::json!([])
    );
    let contract = serde_json::from_slice(&bytes).unwrap();
    let rendered = compact_rust_backend::render_with_capabilities(&contract).unwrap();
    assert_eq!(rendered.capabilities.circuits.len(), 1);
    let circuit = &rendered.capabilities.circuits[0];
    assert_eq!(circuit.name, "test");
    assert!(circuit.recorded && circuit.observed_call);
    assert_eq!(
        format!("{:x}", Sha256::digest(rendered.source.as_bytes())),
        "03d6362d720bc4a65875d1615a9b238ece06ca0e355fe51df4ae0f24b0be81da"
    );
    let output = std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap());
    std::fs::write(output.join("contract.rs"), rendered.source).unwrap();
}
