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
#[cfg(compact_pr841_raw_selected)]
struct RawSelectedSlice {
    kind: &'static str,
    id: &'static str,
    bytes: &'static [u8],
}
include!(concat!(env!("OUT_DIR"), "/current_readable_raw.rs"));
static SELECTED: OnceLock<(Option<OsString>, Result<bool, String>)> = OnceLock::new();
#[cfg(compact_pr841_raw_selected)]
static PR841_RAW_ADMISSION: OnceLock<Result<(), String>> = OnceLock::new();

// Derived independently from the Root-signed v3 RAW output authority's 82
// currentRaw pins. The PR841 proof-input policy remains a separate, absent
// authorization. This fixed value is runtime data integrity, not code integrity.
#[cfg(compact_pr841_raw_selected)]
const PR841_RAW_ROSTER_SHA256: &str =
    "8b6dec50a3034ea08a2690f019566ee8c30981a520b2f1be1169e31c3cb740fa";

#[cfg(compact_pr841_raw_selected)]
fn roster_field(out: &mut Vec<u8>, bytes: &[u8]) {
    out.extend_from_slice(&(bytes.len() as u64).to_be_bytes());
    out.extend_from_slice(bytes);
}

#[cfg(compact_pr841_raw_selected)]
fn admit_pr841_raw_slices(slices: &[RawSelectedSlice], expected: &str) -> Result<(), String> {
    use sha2::{Digest, Sha256};
    if slices.len() != 82 {
        return Err("incomplete PR841 RAW compiled roster".into());
    }
    let mut roster = Vec::with_capacity(82 * 128);
    roster_field(
        &mut roster,
        b"compact-pr841-runtime120-selected-raw-roster/v1",
    );
    roster.extend_from_slice(&(slices.len() as u64).to_be_bytes());
    let mut seen = std::collections::BTreeSet::new();
    for (index, slice) in slices.iter().enumerate() {
        let kind = match index {
            0..=24 => "owner",
            25..=80 => "family",
            81 => "metadata",
            _ => unreachable!(),
        };
        if slice.kind != kind
            || (index == 81 && slice.id != "shared")
            || !seen.insert((slice.kind, slice.id))
        {
            return Err("PR841 RAW compiled roster identity differs".into());
        }
        roster_field(&mut roster, slice.kind.as_bytes());
        roster_field(&mut roster, slice.id.as_bytes());
        roster.extend_from_slice(&(slice.bytes.len() as u64).to_be_bytes());
        roster_field(&mut roster, &Sha256::digest(slice.bytes));
    }
    if hex::encode(Sha256::digest(&roster)) != expected {
        return Err("PR841 RAW compiled roster digest differs".into());
    }
    if CURRENT_RAW_BINDINGS.len() != 25
        || CURRENT_RAW_BINDINGS
            .iter()
            .zip(slices)
            .any(|(binding, slice)| binding.owner != slice.id || binding.current != slice.bytes)
    {
        return Err("PR841 RAW owner binding differs from admitted bytes".into());
    }
    #[cfg(compact_vector_family_current)]
    if CURRENT_RAW_SDK_BINDINGS.len() != 56
        || CURRENT_RAW_SDK_BINDINGS
            .iter()
            .zip(&slices[25..81])
            .any(|(binding, slice)| binding.owner != slice.id || binding.current != slice.bytes)
        || CURRENT_RAW_SDK_METADATA != slices[81].bytes
    {
        return Err("PR841 RAW family binding differs from admitted bytes".into());
    }
    Ok(())
}

#[cfg(compact_pr841_raw_selected)]
fn admit_pr841_raw() -> Result<(), String> {
    PR841_RAW_ADMISSION
        .get_or_init(|| {
            admit_pr841_raw_slices(CURRENT_RAW_SELECTED_SLICES, PR841_RAW_ROSTER_SHA256)
        })
        .clone()
}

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
    let selected = selected.clone()?;
    #[cfg(compact_pr841_raw_selected)]
    if selected {
        admit_pr841_raw()?;
    }
    Ok(selected)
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
