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

//! Separate immutable extended source/SDK/IR/Program selection. Primary50 is untouched.
use std::{
    error::Error,
    ffi::{OsStr, OsString},
    path::Path,
    sync::OnceLock,
};
#[cfg(compact_extended_current_api)]
include!(concat!(env!("OUT_DIR"), "/current_extended_inputs.rs"));
static SELECTED: OnceLock<(Option<OsString>, Result<bool, String>)> = OnceLock::new();
fn decide(compiled: &str, marker: Option<&OsStr>) -> Result<bool, String> {
    match (compiled.is_empty(), marker) {
        (true, None) => Ok(false),
        (false, Some(value)) if value == OsStr::new(compiled) => Ok(true),
        _ => Err("extended epoch differs from immutable compiled SDK selection".into()),
    }
}
pub(super) fn selection() -> Result<bool, Box<dyn Error>> {
    let marker = std::env::var_os("COMPACT_EXTENDED_API_SOURCE_EPOCH");
    let (first, result) = SELECTED.get_or_init(|| {
        let result = decide(env!("COMPACT_EXTENDED_COMPILED_EPOCH"), marker.as_deref()).and_then(
            |current| {
                if current != cfg!(compact_extended_current_api) {
                    return Err("extended SDK cfg differs".into());
                }
                #[cfg(compact_extended_current_api)]
                if current
                    && (hex::encode(midnight_base_crypto::hash::persistent_hash(EXTENDED_TABLE).0)
                        != env!("COMPACT_EXTENDED_COMPILED_EPOCH")
                        || EXTENDED_INPUTS.len() < 136)
                {
                    return Err("compiled complete extended dependency table differs".into());
                }
                Ok(current)
            },
        );
        (marker.clone(), result)
    });
    if first != &marker {
        return Err("extended source selection changed during invocation".into());
    }
    result.clone().map_err(Into::into)
}
#[cfg(compact_extended_current_api)]
struct Binding {
    name: &'static str,
    ir: &'static [u8],
    library: &'static [u8],
    programs: &'static [(&'static str, &'static [u8])],
}
#[cfg(compact_extended_current_api)]
const BINDINGS: &[Binding] = &[
    Binding {
        name: "constant-vector-projection-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "constant-valued-vector-indices-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "map-size-expression-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-7.json"
                ),
            ),
        ],
    },
    Binding {
        name: "direct-fold-counter-local-capture-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-counter-capture-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-single-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-empty-ordered-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-captured-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-multiple-inputs-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-effectful-reducer-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-witness-reducer-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-inline-effectful-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-inline-branch-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "field-return-wrappers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "tuple-return-wrappers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-7.json"
                ),
            ),
        ],
    },
    Binding {
        name: "unit-mutation-initializers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-10.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-10.json"
                ),
            ),
            (
                "program-11.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-11.json"
                ),
            ),
            (
                "program-12.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-12.json"
                ),
            ),
            (
                "program-13.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-13.json"
                ),
            ),
            (
                "program-14.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-14.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-7.json"
                ),
            ),
            (
                "program-8.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-8.json"
                ),
            ),
            (
                "program-9.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-9.json"
                ),
            ),
        ],
    },
    Binding {
        name: "vector-component-products-witness-after",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "vector-component-products-witness-before",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "vector-component-products-inner-product-single",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "nested-component-products-family",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-7.json"
                ),
            ),
            (
                "program-8.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-8.json"
                ),
            ),
            (
                "program-9.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-9.json"
                ),
            ),
            (
                "program-10.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-10.json"
                ),
            ),
            (
                "program-11.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-11.json"
                ),
            ),
            (
                "program-12.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-12.json"
                ),
            ),
        ],
    },
];

pub(super) fn validate(root: &Path, name: &str) -> Result<(), Box<dyn Error>> {
    if !selection()? {
        return Ok(());
    }
    #[cfg(compact_extended_current_api)]
    {
        let binding = BINDINGS
            .iter()
            .find(|row| row.name == name)
            .ok_or("unknown extended fixture binding")?;
        let contract = root.join("contract");
        let ir = contract.join("compact-rust-ir.json");
        if !std::fs::symlink_metadata(&ir)?.file_type().is_file() {
            return Err("extended IR is not regular".into());
        }
        if std::fs::read(&ir)? != binding.ir {
            return Err("Proof artifact IR differs from the generated source fixture".into());
        }
        let directory = contract.join("checked-programs");
        if !std::fs::symlink_metadata(&directory)?.file_type().is_dir() {
            return Err("extended Program directory is not physical".into());
        }
        let mut actual = std::collections::BTreeSet::new();
        for entry in std::fs::read_dir(&directory)? {
            let entry = entry?;
            if !entry.file_type()?.is_file() {
                return Err("extended Program member is not regular".into());
            }
            actual.insert(
                entry
                    .file_name()
                    .into_string()
                    .map_err(|_| "nonUnicode extended Program name")?,
            );
        }
        let expected = binding
            .programs
            .iter()
            .map(|(name, _)| (*name).to_owned())
            .collect::<std::collections::BTreeSet<_>>();
        if actual != expected {
            return Err("extended complete Program membership differs".into());
        }
        for (member, bytes) in binding.programs {
            if std::fs::read(directory.join(member))? != *bytes {
                return Err(if name == "unit-mutation-initializers-source" {
                    "Unit initializer checked-program bytes differ"
                } else {
                    "checked program differs from the linked fixture"
                }
                .into());
            }
        }
        let library = contract.join("lib.rs");
        if !std::fs::symlink_metadata(&library)?.file_type().is_file()
            || std::fs::read(library)? != binding.library
        {
            return Err("extended whole SDK library differs".into());
        }
        Ok(())
    }
    #[cfg(not(compact_extended_current_api))]
    {
        let _ = (root, name);
        Err("extended SDK branch was not compiled".into())
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn separate_epoch_keeps_legacy_and_requires_matching_compiled_selection() {
        assert_eq!(decide("", None), Ok(false));
        let epoch = "a".repeat(64);
        assert_eq!(decide(&epoch, Some(OsStr::new(&epoch))), Ok(true));
        assert!(decide(&epoch, None).is_err());
        for bad in ["", "historical", "unknown"] {
            assert!(decide(&epoch, Some(OsStr::new(bad))).is_err());
            assert!(decide("", Some(OsStr::new(bad))).is_err());
        }
        #[cfg(unix)]
        {
            use std::os::unix::ffi::OsStrExt;
            assert!(decide(&epoch, Some(OsStr::from_bytes(b"\xff"))).is_err());
        }
    }
}
