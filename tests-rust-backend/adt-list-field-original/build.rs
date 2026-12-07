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
    let input = "../../tools/compact-rust-backend/tests/adt-list-field-original-schema20-ir.json";
    let original = "../../tools/compact-rust-backend/fixtures/upstream-672/list-field-original/list_field.compact";
    println!("cargo:rerun-if-changed={input}");
    println!("cargo:rerun-if-changed={original}");
    let fixture = std::fs::read(original).expect("intact pinned original fixture");
    assert_eq!(fixture.len(), 1613);
    assert_eq!(
        format!("{:x}", Sha256::digest(&fixture)),
        "46602bb50f2bd9beded8dd438ec7c902482a2959fc07f270f59da575564137a1"
    );
    let bytes = std::fs::read(input).expect("fresh whole original IR");
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        "e1613f82572d0815deb0643d6b970f916ad5af72a530e9861267ae4bd26925a4"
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
        "5b409803733953f5ec13f158280be99440900eefdfed6feefa81b77018dce186"
    );
    let output = std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap());
    std::fs::write(output.join("contract.rs"), rendered.source).unwrap();
}
