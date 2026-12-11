// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//   http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Exact current-pair artifact binding before any constructor or key use.
//! This grants no authenticated key/prover or execution qualification.
use std::{error::Error, path::Path};

fn validate(root: &Path, descriptor: &str) -> Result<(), Box<dyn Error>> {
    let value: serde_json::Value = serde_json::from_str(descriptor)?;
    if value["schema"] != "compact-current-typed-native-pair-artifacts/v1" {
        return Err("current native pair descriptor schema differs".into());
    }
    let artifacts: std::collections::BTreeMap<String, String> =
        serde_json::from_value(value["artifacts"].clone())?;
    for (path, expected) in artifacts {
        let bytes = std::fs::read(root.join(&path))?;
        if hex::encode(midnight_base_crypto::hash::persistent_hash(&bytes).0) != expected {
            return Err(format!("current native pair artifact differs: {path}").into());
        }
    }
    Ok(())
}

pub(super) fn call_arg(root: &Path) -> Result<(), Box<dyn Error>> {
    validate(
        root,
        include_str!(
            "../../compact-rust-backend/tests/call-arg-current-typed-native-artifacts.json"
        ),
    )
}

pub(super) fn witness_vector(root: &Path) -> Result<(), Box<dyn Error>> {
    validate(
        root,
        include_str!(
            "../../compact-rust-backend/tests/witness-vector-action-current-typed-native-artifacts.json"
        ),
    )
}

pub(super) fn inline_type_scope(root: &Path) -> Result<(), Box<dyn Error>> {
    validate(
        root,
        include_str!(
            "../../compact-rust-backend/tests/inline-type-scope-current-typed-native-artifacts.json"
        ),
    )
}

pub(super) fn ternary(root: &Path) -> Result<(), Box<dyn Error>> {
    validate(
        root,
        include_str!(
            "../../compact-rust-backend/tests/ternary-cond-current-typed-native-artifacts.json"
        ),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn current_ir_cannot_be_substituted_by_same_json_with_different_bytes() {
        let expected = include_str!(
            "../../compact-rust-backend/tests/call-arg-current-typed-native-artifacts.json"
        );
        let value: serde_json::Value = serde_json::from_str(expected).unwrap();
        let raw = include_bytes!(
            "../../compact-rust-backend/tests/current-typed-scenarios/call-arg/compact-rust-ir.json"
        );
        assert_eq!(
            hex::encode(midnight_base_crypto::hash::persistent_hash(raw).0),
            value["artifacts"]["contract/compact-rust-ir.json"]
                .as_str()
                .unwrap()
        );
        let changed = [raw.as_slice(), b"\n"].concat();
        assert_eq!(
            serde_json::from_slice::<serde_json::Value>(raw).unwrap(),
            serde_json::from_slice::<serde_json::Value>(&changed).unwrap()
        );
        assert_ne!(
            hex::encode(midnight_base_crypto::hash::persistent_hash(&changed).0),
            value["artifacts"]["contract/compact-rust-ir.json"]
                .as_str()
                .unwrap()
        );
    }
}
