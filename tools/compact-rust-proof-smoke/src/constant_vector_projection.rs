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

//! Source-bound literal Vector projection proof qualification.
#[cfg(not(any(compact_extended_current_api, compact_extended_readable_api)))]
use compact_rust_constant_vector_projection_source_fixture as fixture;
#[cfg(compact_extended_current_api)]
use compact_rust_extended_constant_vector_projection_sdk as fixture;
#[cfg(compact_extended_readable_api)]
use compact_rust_readable_extended_constant_vector_projection_sdk as fixture;
const EXTENDED_BINDING: &str = "constant-vector-projection-source";
const SOURCE_LABEL: &str = "literal-vector-projection";
#[cfg(not(any(compact_extended_current_api, compact_extended_readable_api)))]
const IR: &str =
    include_str!("../../../tests-rust-backend/constant-vector-projection-source/original-ir.json");
#[cfg(any(compact_extended_current_api, compact_extended_readable_api))]
const IR: &str = include_str!(
    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/source-ir.json"
);
#[cfg(not(any(compact_extended_current_api, compact_extended_readable_api)))]
const PROGRAMS: [&[u8]; 5] = [
    include_bytes!(
        "../../../tests-rust-backend/constant-vector-projection-source/checked-programs/program-0.json"
    ),
    include_bytes!(
        "../../../tests-rust-backend/constant-vector-projection-source/checked-programs/program-1.json"
    ),
    include_bytes!(
        "../../../tests-rust-backend/constant-vector-projection-source/checked-programs/program-2.json"
    ),
    include_bytes!(
        "../../../tests-rust-backend/constant-vector-projection-source/checked-programs/program-3.json"
    ),
    include_bytes!(
        "../../../tests-rust-backend/constant-vector-projection-source/checked-programs/program-4.json"
    ),
];
#[cfg(any(compact_extended_current_api, compact_extended_readable_api))]
const PROGRAMS: [&[u8]; 5] = [
    include_bytes!(
        "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-0.json"
    ),
    include_bytes!(
        "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-1.json"
    ),
    include_bytes!(
        "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-2.json"
    ),
    include_bytes!(
        "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-3.json"
    ),
    include_bytes!(
        "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-4.json"
    ),
];
include!("vector_projection_protocol.rs");
