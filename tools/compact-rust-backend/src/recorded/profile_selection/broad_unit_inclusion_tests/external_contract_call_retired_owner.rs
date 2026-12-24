// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Restore only the new enum arms before the unchanged retired-oracle chain.
//! This test-only inverse grants no external invocation or oracle capability.

use super::{Value, digest, legacy_source};

const CHECKPOINT: &[u8] = include_bytes!("external-contract-call-retired-owner-v1.json");
const CHECKPOINT_SHA256: &str = "18d45c31ae049499d3b6f111c21f66cdd39c457ecd5ba1133fe6de4bc68c9b4d";

fn manifest(bytes: &[u8]) -> Result<Value, String> {
    if digest(bytes) != CHECKPOINT_SHA256 {
        return Err("unreviewed external-call retired-owner checkpoint".into());
    }
    serde_json::from_slice(bytes).map_err(|error| error.to_string())
}

pub(super) fn before(path: &str, current: &str) -> Result<String, String> {
    // Require complete current and predecessor hashes plus unique exact edits.
    legacy_source(path, current, &manifest(CHECKPOINT)?)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    fn fixtures() -> (Value, std::path::PathBuf) {
        (
            manifest(CHECKPOINT).unwrap(),
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../.."),
        )
    }

    #[test]
    fn external_call_projection_restores_all_five_exact_merged_predecessors() {
        let (projection, root) = fixtures();
        assert_eq!(projection["owners"].as_object().unwrap().len(), 5);
        assert_eq!(
            projection["predecessor_git_commit"],
            "85c58641da41b5e7d8485cd7dc415df3bca4c33f"
        );
        assert_eq!(
            projection["predecessor_manifest"]["sha256"],
            digest(super::super::BLOCK_TIME_RETIRED_OWNER)
        );
        for (path, owner) in projection["owners"].as_object().unwrap() {
            let current = std::fs::read_to_string(root.join(path)).unwrap();
            assert_eq!(digest(current.as_bytes()), owner["current_sha256"]);
            assert_eq!(
                owner["predecessor_reconstruction"]
                    .as_array()
                    .unwrap()
                    .len(),
                1
            );
            let previous = before(path, &current).unwrap();
            assert_eq!(digest(previous.as_bytes()), owner["previous_sha256"]);
            let historical = super::super::block_time_retired_owner_manifest(
                super::super::BLOCK_TIME_RETIRED_OWNER,
            )
            .unwrap();
            if let Some(old_owner) = historical["owners"].get(path) {
                assert_eq!(digest(previous.as_bytes()), old_owner["current_sha256"]);
            }
        }
        // Every original terminal source and intermediate pin remains required.
        assert_eq!(
            super::super::legacy_authority()["files"]
                .as_array()
                .unwrap()
                .len(),
            49
        );
    }

    #[test]
    fn external_call_projection_refuses_drift_partial_duplicate_and_old_sources() {
        let (projection, root) = fixtures();
        for (path, owner) in projection["owners"].as_object().unwrap() {
            let current = std::fs::read_to_string(root.join(path)).unwrap();
            let previous = before(path, &current).unwrap();
            assert!(before(path, &previous).is_err());
            assert!(before(path, &(current.clone() + "\n// drift\n")).is_err());
            let edit = &owner["predecessor_reconstruction"][0];
            let needle = edit["current"].as_str().unwrap();
            let partial = current.replacen(needle, "", 1);
            assert_ne!(partial, current);
            assert!(before(path, &partial).is_err());
            assert!(before(path, &(current + needle)).is_err());
        }
        let untouched = "unlisted owner bytes";
        assert_eq!(before("unlisted-owner.rs", untouched).unwrap(), untouched);
    }

    #[test]
    fn external_call_projection_preserves_manifest_and_primitive_forgery_guards() {
        let (projection, root) = fixtures();
        assert!(manifest(br#"{"owners":{}}"#).is_err());
        let mut forged = projection.clone();
        forged["scope"] = Value::String("unreviewed acceptance".into());
        assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());
        for (path, owner) in projection["owners"].as_object().unwrap() {
            let current = std::fs::read_to_string(root.join(path)).unwrap();
            let edit = owner["predecessor_reconstruction"][0]["current"]
                .as_str()
                .unwrap();
            let duplicate = current.clone() + edit;
            let mut forged = projection.clone();
            forged["owners"][path]["current_sha256"] = Value::String(digest(duplicate.as_bytes()));
            assert!(
                legacy_source(path, &duplicate, &forged)
                    .unwrap_err()
                    .contains("nonunique")
            );
            assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());
            let mut forged = projection.clone();
            forged["owners"][path]["previous_sha256"] = Value::String("0".repeat(64));
            assert!(
                legacy_source(path, &current, &forged)
                    .unwrap_err()
                    .contains("reconstruction differs")
            );
            assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());
            let mut forged = projection.clone();
            forged["owners"][path]["predecessor_reconstruction"][0]["previous"] =
                Value::String("unreviewed acceptance".into());
            assert!(
                legacy_source(path, &current, &forged)
                    .unwrap_err()
                    .contains("reconstruction differs")
            );
            assert!(manifest(&serde_json::to_vec(&forged).unwrap()).is_err());
        }
    }
}
