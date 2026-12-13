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

#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_captured_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_counter_capture_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_counter_local_capture_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_effectful_reducer_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_empty_ordered_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_inline_branch_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_inline_effectful_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_multiple_inputs_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_single_source_fixture;
#[cfg(not(compact_extended_current_api))]
pub(super) use compact_rust_direct_fold_witness_reducer_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_captured_sdk as compact_rust_direct_fold_captured_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_counter_capture_sdk as compact_rust_direct_fold_counter_capture_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_counter_local_capture_sdk as compact_rust_direct_fold_counter_local_capture_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_effectful_reducer_sdk as compact_rust_direct_fold_effectful_reducer_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_empty_ordered_sdk as compact_rust_direct_fold_empty_ordered_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_inline_branch_sdk as compact_rust_direct_fold_inline_branch_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_inline_effectful_sdk as compact_rust_direct_fold_inline_effectful_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_multiple_inputs_sdk as compact_rust_direct_fold_multiple_inputs_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_single_sdk as compact_rust_direct_fold_single_source_fixture;
#[cfg(compact_extended_current_api)]
pub(super) use compact_rust_extended_direct_fold_witness_reducer_sdk as compact_rust_direct_fold_witness_reducer_source_fixture;
