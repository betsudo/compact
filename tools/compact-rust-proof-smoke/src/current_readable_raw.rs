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

//! Finite current RAW expectation selection; feature availability alone is historical.
use std::{
    error::Error,
    ffi::{OsStr, OsString},
    sync::OnceLock,
};

struct RawBinding {
    owner: &'static str,
    baseline: &'static str,
    historical: &'static str,
    current: &'static [u8],
}
#[cfg(compact_vector_family_current)]
struct RawSdkBinding {
    owner: &'static str,
    historical: &'static str,
    current: &'static [u8],
}
include!(concat!(env!("OUT_DIR"), "/current_readable_raw.rs"));
static SELECTED: OnceLock<(Option<OsString>, Result<bool, String>)> = OnceLock::new();

fn decide(compiled: &str, marker: Option<&OsStr>, available: bool) -> Result<bool, String> {
    match (compiled.is_empty(), marker) {
        (true, None) => Ok(false),
        (false, Some(value)) if available && value == OsStr::new(compiled) => Ok(true),
        _ => Err("current RAW epoch differs from immutable compiled selection".into()),
    }
}

pub(super) fn selection() -> Result<bool, Box<dyn Error>> {
    let marker = std::env::var_os("COMPACT_CURRENT_READABLE_RAW_EPOCH");
    let (first, selected) = SELECTED.get_or_init(|| {
        (
            marker.clone(),
            decide(
                env!("COMPACT_CURRENT_READABLE_RAW_COMPILED_EPOCH"),
                marker.as_deref(),
                cfg!(feature = "current-readable-raw"),
            ),
        )
    });
    if first != &marker {
        return Err("current RAW marker changed during execution".into());
    }
    selected.clone().map_err(Into::into)
}

fn digest(bytes: &[u8]) -> String {
    hex::encode(midnight_base_crypto::hash::persistent_hash(bytes).0)
}

fn owner(name: &str, baseline: &[u8]) -> Result<&'static RawBinding, Box<dyn Error>> {
    let binding = CURRENT_RAW_BINDINGS
        .iter()
        .find(|row| row.owner == name)
        .ok_or("unknown current RAW owner")?;
    if digest(baseline) != binding.baseline {
        return Err("original current RAW descriptor or body changed".into());
    }
    // Nested owners still require the original extended source/IR/Program domain.
    if name.starts_with("nested:") && !super::current_extended::selection()? {
        return Err("current RAW nested owner requires original extended source epoch".into());
    }
    if name.starts_with("family:") && !super::current_vector_family::selection()? {
        return Err("current RAW family owner requires original vector-family source epoch".into());
    }
    Ok(binding)
}

pub(super) fn expected_digest(
    name: &str,
    baseline: &[u8],
    path: &str,
    historical: &str,
) -> Result<String, Box<dyn Error>> {
    if !selection()? {
        return Ok(historical.to_owned());
    }
    let binding = owner(name, baseline)?;
    if path != "contract/lib.rs" {
        return Ok(historical.to_owned());
    }
    if historical != binding.historical {
        return Err("original current RAW library hash changed".into());
    }
    Ok(digest(binding.current))
}

#[cfg(any(compact_extended_current_api, compact_extended_readable_api))]
pub(super) fn library<'a>(name: &str, historical: &'a [u8]) -> Result<&'a [u8], Box<dyn Error>> {
    if !selection()? {
        return Ok(historical);
    }
    let binding = owner(name, historical)?;
    if digest(historical) != binding.historical {
        return Err("original current RAW whole library changed".into());
    }
    Ok(binding.current)
}

/// Existing complete-source model inventory retains every family library predicate.
#[cfg(compact_vector_family_current)]
pub(super) fn family_library<'a>(
    family: &str,
    name: &str,
    historical: &'a [u8],
) -> Result<&'a [u8], Box<dyn Error>> {
    if !selection()? {
        return Ok(historical);
    }
    if !super::current_vector_family::selection()? {
        return Err("current RAW SDK requires original vector-family source epoch".into());
    }
    let key = format!("{family}/{name}");
    let binding = CURRENT_RAW_SDK_BINDINGS
        .iter()
        .find(|row| row.owner == key)
        .ok_or("unknown current family SDK owner")?;
    if digest(historical) != binding.historical {
        return Err("original whole family SDK library changed".into());
    }
    Ok(binding.current)
}

#[cfg(compact_vector_family_current)]
pub(super) fn family_metadata(historical: &[u8]) -> Result<&'static [u8], Box<dyn Error>> {
    if !selection()? || !super::current_vector_family::selection()? {
        return Err("current SDK metadata requires both immutable epochs".into());
    }
    if digest(historical) != CURRENT_RAW_SDK_METADATA_OLD {
        return Err("original whole SDK metadata changed".into());
    }
    Ok(CURRENT_RAW_SDK_METADATA)
}

#[cfg(test)]
mod tests {
    use super::decide;
    use std::ffi::OsStr;
    #[test]
    fn feature_availability_does_not_select_current_bytes() {
        assert!(!decide("", None, false).unwrap());
        assert!(!decide("", None, true).unwrap());
    }
    #[test]
    fn current_epoch_requires_both_compiled_material_and_exact_marker() {
        let epoch = "a".repeat(64);
        assert!(decide(&epoch, Some(OsStr::new(&epoch)), true).unwrap());
        assert!(decide(&epoch, None, true).is_err());
        assert!(decide("", Some(OsStr::new(&epoch)), true).is_err());
        assert!(decide(&epoch, Some(OsStr::new("wrong")), true).is_err());
        assert!(decide(&epoch, Some(OsStr::new(&epoch)), false).is_err());
    }
}
