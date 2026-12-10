// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
// 	http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! One-off CI diagnostic: retain six raw ADT renderings at the exact PR emitter.

use compact_rust_backend::{ir::Contract, render_with_capabilities};
use sha2::{Digest, Sha256};
use std::{env, fs, path::Path};

fn hash(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let output = env::var_os("PR828_ADT_HASH_OUTPUT_DIR").expect("explicit output directory");
    let output = Path::new(&output);
    fs::create_dir_all(output)?;
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let cases = [
        (
            "adt-set-enum",
            "8b9225adb32b965cd95b169b63cf3255d7693721db97cd3997e4ee39d7b2ef0e",
            "../../examples/adt/tests/set_enum.compact",
            "d53014dd2c058a91609e0e9f437b6075b660d722274b56976724bd886b9793ec",
        ),
        (
            "adt-list-enum-original",
            "172fe5906494f027bff8185162cbd7b604030929d34ec1db5c77ff06676807ae",
            "fixtures/upstream-672/list-enum-original/list_enum.compact",
            "f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf",
        ),
        (
            "adt-list-field-exports",
            "b0924829475503f04dec2ae323e61b431c20e0ee3b7bbecb30cf37633ffe819d",
            "fixtures/upstream-672/list-field-exports/list_field.compact",
            "02284078c3f50d020e1f5081c87e178d7c818494bdc2cd8a3784095325bca899",
        ),
        (
            "adt-list-field-original",
            "e1613f82572d0815deb0643d6b970f916ad5af72a530e9861267ae4bd26925a4",
            "fixtures/upstream-672/list-field-original/list_field.compact",
            "46602bb50f2bd9beded8dd438ec7c902482a2959fc07f270f59da575564137a1",
        ),
        (
            "adt-set-field-exports",
            "e46077ef8f56643bd6b3251e62bf67109875450de273e5cd0a545505c358f597",
            "fixtures/upstream-672/set-field-exports/set_field.compact",
            "5f70d7788794b1a35f2539e14622b0002efeffb9f4411fd76b66fc25da2b5f2f",
        ),
        (
            "adt-set-field-original",
            "24df2844220763cd1cbbb8b65e305674102d9b77c0c35d5606f25f6f2bb470e9",
            "fixtures/upstream-672/set-field-original/set_field.compact",
            "07a6b0aae4ce176b55fd33e7004856461dfe0922cc53c799f11bd1e3fb76e673",
        ),
    ];
    let mut manifest = Vec::new();
    for (name, expected_ir, original, expected_original) in cases {
        let ir_path = root.join("tests").join(format!("{name}-schema20-ir.json"));
        let ir = fs::read(&ir_path)?;
        let original = fs::read(root.join(original))?;
        assert_eq!(hash(&ir), expected_ir, "{name} IR changed");
        assert_eq!(
            hash(&original),
            expected_original,
            "{name} original changed"
        );
        let contract: Contract = serde_json::from_slice(&ir)?;
        let rendered = render_with_capabilities(&contract)?;
        let generated = rendered.source.as_bytes();
        fs::write(output.join(format!("{name}.rs")), generated)?;
        manifest.push(serde_json::json!({
            "case": name,
            "original_sha256": expected_original,
            "ir_sha256": expected_ir,
            "generated_sha256": hash(generated),
            "generated_bytes": generated.len(),
            "circuits": rendered.capabilities.circuits.len(),
        }));
    }
    fs::write(
        output.join("manifest.json"),
        serde_json::to_vec_pretty(&manifest)?,
    )?;
    println!("{}", serde_json::to_string_pretty(&manifest)?);
    Ok(())
}
