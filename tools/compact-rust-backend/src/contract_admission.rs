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
//! Ordered public ledger layout admission.

use std::collections::HashMap;

use crate::RenderError;
use crate::ir::{LedgerField, LedgerFieldKind};
use crate::source_diagnostics::{Owner, RefusalObserver, RefusalSite};

/// Mirror the compiler's 15-wide public-ledger batching, including the
/// leading remainder group used when the field count is not divisible by 15.
pub(super) fn expected_ledger_paths(field_count: usize) -> Vec<Vec<u8>> {
    const SEGMENT: usize = 15;
    if field_count <= SEGMENT {
        return (0..field_count).map(|index| vec![index as u8]).collect();
    }
    let remainder = field_count % SEGMENT;
    let mut group_sizes = Vec::new();
    if remainder != 0 {
        group_sizes.push(remainder);
    }
    group_sizes.extend(std::iter::repeat_n(SEGMENT, field_count / SEGMENT));
    expected_ledger_paths(group_sizes.len())
        .into_iter()
        .zip(group_sizes)
        .flat_map(|(prefix, size)| {
            (0..size).map(move |index| {
                let mut path = prefix.clone();
                path.push(index as u8);
                path
            })
        })
        .collect()
}

/// Preserve the original physical-path sort and first-refusal order.
pub(super) fn validate_ledger_layout<'a>(
    fields: &'a [LedgerField],
    observer: Option<&dyn RefusalObserver>,
) -> Result<(Vec<&'a LedgerField>, HashMap<&'a str, &'a LedgerField>), RenderError> {
    let mut ledger_fields = HashMap::new();
    let mut ordered_fields = fields.iter().collect::<Vec<_>>();
    ordered_fields.sort_by_key(|field| field.physical_path());
    for (expected_path, field) in expected_ledger_paths(ordered_fields.len())
        .iter()
        .zip(&ordered_fields)
    {
        let path = field.physical_path();
        if &path != expected_path || path.first() != Some(&field.index) {
            if field.path.is_empty() {
                if let Some(observer) = observer {
                    observer.refused(RefusalSite::field(Owner::Ledger(field), "index"));
                }
                return Err(RenderError::InvalidLedgerIndex(field.index).at(field.source.as_ref()));
            }
            if let Some(observer) = observer {
                observer.refused(RefusalSite::node(Owner::Ledger(field)));
            }
            return Err(RenderError::InvalidLedgerPath(path).at(field.source.as_ref()));
        }
        if path.len() > 2 {
            if let Some(observer) = observer {
                observer.refused(RefusalSite::field(Owner::Ledger(field), "path"));
            }
            return Err(RenderError::UnsupportedLedgerPath(path).at(field.source.as_ref()));
        }
        if let LedgerFieldKind::MerkleTree { depth, .. }
        | LedgerFieldKind::HistoricMerkleTree { depth, .. } = field.declaration
            && !(2..=32).contains(&depth)
        {
            if let Some(observer) = observer {
                observer.refused(RefusalSite::field(
                    Owner::LedgerKind(&field.declaration),
                    "depth",
                ));
            }
            return Err(RenderError::InvalidMerkleTreeDepth(depth).at(field.source.as_ref()));
        }
        if ledger_fields.insert(field.id.as_str(), *field).is_some() {
            if let Some(observer) = observer {
                observer.refused(RefusalSite::field(Owner::Ledger(field), "id"));
            }
            return Err(
                RenderError::DuplicateLedgerField(field.id.clone()).at(field.source.as_ref())
            );
        }
    }
    Ok((ordered_fields, ledger_fields))
}
