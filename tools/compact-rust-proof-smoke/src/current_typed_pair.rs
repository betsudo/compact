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

fn validate(root: &Path, descriptor: &str, owner: &str) -> Result<(), Box<dyn Error>> {
    let value: serde_json::Value = serde_json::from_str(descriptor)?;
    if value["schema"] != "compact-current-typed-native-pair-artifacts/v1" {
        return Err("current native pair descriptor schema differs".into());
    }
    let artifacts: std::collections::BTreeMap<String, String> =
        serde_json::from_value(value["artifacts"].clone())?;
    for (path, expected) in artifacts {
        let expected = super::current_readable_raw::expected_digest(
            owner,
            descriptor.as_bytes(),
            &path,
            &expected,
        )?;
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
        "typed:call-arg",
    )
}

pub(super) fn witness_vector(root: &Path) -> Result<(), Box<dyn Error>> {
    validate(
        root,
        include_str!(
            "../../compact-rust-backend/tests/witness-vector-action-current-typed-native-artifacts.json"
        ),
        "typed:witness-vector-action",
    )
}

pub(super) fn inline_type_scope(root: &Path) -> Result<(), Box<dyn Error>> {
    validate(
        root,
        include_str!(
            "../../compact-rust-backend/tests/inline-type-scope-current-typed-native-artifacts.json"
        ),
        "typed:inline-type-scope",
    )
}

pub(super) fn ternary(root: &Path) -> Result<(), Box<dyn Error>> {
    validate(
        root,
        include_str!(
            "../../compact-rust-backend/tests/ternary-cond-current-typed-native-artifacts.json"
        ),
        "typed:ternary-cond",
    )
}

#[cfg(any(
    test,
    all(
        feature = "outer-vector-product-proofs",
        compact_outer_vector_product_generated
    ),
    all(
        feature = "component-product-vector-widening",
        compact_component_product_vector_generated
    )
))]
pub(super) fn strict_source_epoch(value: Option<&std::ffi::OsStr>) -> Result<bool, Box<dyn Error>> {
    let Some(value) = value else {
        return Ok(false);
    };
    let expected = "de38bac1095dc61627889a33b8204f4da01eeed9d5b9871832c2a87252b22d0b";
    if value != std::ffi::OsStr::new(expected) {
        return Err("unknown current strict API source epoch".into());
    }
    let source_table = include_bytes!(
        "../../compact-rust-backend/tests/strict-field-successors/api-current/sources.json"
    );
    if hex::encode(midnight_base_crypto::hash::persistent_hash(source_table).0) != expected {
        return Err("current strict API source table changed".into());
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    #[test]
    fn strict_source_epoch_preserves_history_and_refuses_other_selections() {
        use std::ffi::OsStr;
        assert!(!super::strict_source_epoch(None).unwrap());
        assert!(
            super::strict_source_epoch(Some(OsStr::new(
                "de38bac1095dc61627889a33b8204f4da01eeed9d5b9871832c2a87252b22d0b"
            )))
            .unwrap()
        );
        for value in ["", "historical", "unknown"] {
            assert!(super::strict_source_epoch(Some(OsStr::new(value))).is_err());
        }
        #[cfg(unix)]
        {
            use std::os::unix::ffi::OsStrExt;
            assert!(super::strict_source_epoch(Some(OsStr::from_bytes(b"\xff"))).is_err());
        }
    }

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
