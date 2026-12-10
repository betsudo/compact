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
// Copyright (C) 2026 contributors to Minokawa Compact

//! Exact test-source presentation predecessor, separate from historical authority.
//! No source normalization or compiler behavior is admitted by this projection.

use super::{Value, digest, legacy_source};

const CHECKPOINT: &[u8] = include_bytes!("byte-literal-test-presentation-v1.json");
const CHECKPOINT_SHA256: &str = "7815f5d44bbb742fe16dc86175d503ab23fe9ac7a5bc73a70ecfb00caf53e761";

fn manifest(bytes: &[u8]) -> Result<Value, String> {
    if digest(bytes) != CHECKPOINT_SHA256 {
        return Err("unreviewed typed-plan byte-literal test presentation checkpoint".into());
    }
    serde_json::from_slice(bytes).map_err(|error| error.to_string())
}

pub(super) fn before(path: &str, current: &str) -> Result<String, String> {
    // The existing primitive requires the exact complete current hash, one
    // occurrence of each edit, and the exact complete predecessor hash.
    legacy_source(path, current, &manifest(CHECKPOINT)?)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    const OWNER: &str = "tools/compact-rust-backend/src/recorded/typed_plan/tests.rs";
    const CURRENT: &str = "4ec711b8f35fe3380205632846f0d95db8958ed33ae447f6a2dd7ab4b1bf0169";
    const PREVIOUS: &str = "a62cf56d3ca3f460272959688df2f6a912800d61a6891c120185c3ca198e0898";

    fn fixture() -> (Value, String) {
        let projection = manifest(CHECKPOINT).unwrap();
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let current = std::fs::read_to_string(root.join(OWNER)).unwrap();
        (projection, current)
    }

    #[test]
    fn byte_literal_test_projection_restores_exact_immutable_owner_before_old_authority() {
        let (projection, current) = fixture();
        assert_eq!(projection["owners"].as_object().unwrap().len(), 1);
        assert_eq!(
            projection["predecessor_git_commit"],
            "0c8075019a21cd08538cdb8d2a4f7aa571cc6e66"
        );
        assert_eq!(
            projection["predecessor_manifest"]["sha256"],
            digest(include_bytes!("legacy-authority.json"))
        );
        assert_eq!(projection["owners"][OWNER]["current_sha256"], CURRENT);
        assert_eq!(projection["owners"][OWNER]["previous_sha256"], PREVIOUS);
        assert_eq!(
            projection["owners"][OWNER]["predecessor_reconstruction"]
                .as_array()
                .unwrap()
                .len(),
            3
        );
        assert_eq!(digest(current.as_bytes()), CURRENT);
        let previous = before(OWNER, &current).unwrap();
        assert_eq!(digest(previous.as_bytes()), PREVIOUS);
        assert_eq!(
            super::super::before_block_time(OWNER, &current).unwrap(),
            previous
        );
        let retirement =
            super::super::retirement_manifest(include_bytes!("legacy-retirement.json")).unwrap();
        let resource =
            super::super::resource_metadata_manifest(super::super::RESOURCE_METADATA).unwrap();
        let terminal =
            super::super::projected_legacy_source(OWNER, &current, &retirement, &resource).unwrap();
        assert_eq!(digest(terminal.as_bytes()), PREVIOUS);
        // Every old row and all other predecessor projections remain mandatory.
        assert_eq!(
            super::super::legacy_authority()["files"]
                .as_array()
                .unwrap()
                .len(),
            49
        );
    }

    #[test]
    fn byte_literal_test_projection_refuses_drift_partial_duplicate_and_old_owner() {
        let (projection, current) = fixture();
        let previous = before(OWNER, &current).unwrap();
        assert!(before(OWNER, &previous).is_err());
        assert!(before(OWNER, &(current.clone() + "\n// drift\n")).is_err());
        for edit in projection["owners"][OWNER]["predecessor_reconstruction"]
            .as_array()
            .unwrap()
        {
            let partial = current.replacen(
                edit["current"].as_str().unwrap(),
                edit["previous"].as_str().unwrap(),
                1,
            );
            assert_ne!(partial, current);
            assert!(before(OWNER, &partial).is_err());
            let duplicate = current.clone() + edit["current"].as_str().unwrap();
            assert!(before(OWNER, &duplicate).is_err());
        }
        // Unlisted paths are untouched, not newly certified as oracle sources.
        assert_eq!(before("unlisted-test-owner.rs", &current).unwrap(), current);
    }

    #[test]
    fn byte_literal_test_projection_keeps_manifest_and_primitive_forgery_guards() {
        let (projection, current) = fixture();
        assert!(manifest(br#"{"owners":{}}"#).is_err());
        let mut forged = projection.clone();
        forged["scope"] = Value::String("unreviewed acceptance".into());
        assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());

        let edit = projection["owners"][OWNER]["predecessor_reconstruction"][0]["current"]
            .as_str()
            .unwrap();
        let duplicate = current.clone() + edit;
        let mut forged = projection.clone();
        // UNAUTHENTICATED primitive data cannot bypass uniqueness by updating
        // only its claimed current hash. It cannot pass the manifest pin either.
        forged["owners"][OWNER]["current_sha256"] = Value::String(digest(duplicate.as_bytes()));
        assert!(
            legacy_source(OWNER, &duplicate, &forged)
                .unwrap_err()
                .contains("nonunique")
        );
        assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());

        let mut forged = projection.clone();
        forged["owners"][OWNER]["current_sha256"] = Value::String("0".repeat(64));
        assert!(
            legacy_source(OWNER, &current, &forged)
                .unwrap_err()
                .contains("owner drift")
        );
        assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());

        let mut forged = projection.clone();
        forged["owners"][OWNER]["previous_sha256"] = Value::String("0".repeat(64));
        assert!(
            legacy_source(OWNER, &current, &forged)
                .unwrap_err()
                .contains("reconstruction differs")
        );
        assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());

        let mut forged = projection;
        forged["owners"][OWNER]["predecessor_reconstruction"][0]["previous"] =
            Value::String("unreviewed acceptance".into());
        assert!(
            legacy_source(OWNER, &current, &forged)
                .unwrap_err()
                .contains("reconstruction differs")
        );
        assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());
    }
}
