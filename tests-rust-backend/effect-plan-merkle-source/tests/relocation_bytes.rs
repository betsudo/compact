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

mod nested {
    include!(concat!(env!("OUT_DIR"), "/relocation-byte-control.rs"));
}

#[test]
fn host_placement_preserves_independent_bytes_value_and_hash_input() {
    use midnight_compact_runtime as runtime;
    // Independently supplied numeric oracle. Neither relocation implementation
    // constructs this expected value or the expected hash input.
    let numeric = [99_u8, 114, 97, 116, 101, 58, 58];
    let expected = runtime::FixedBytes::<7>::new(numeric);
    let actual = nested::bytes();
    assert_eq!(actual.0, numeric);
    assert_eq!(
        runtime::fab::Value::from(actual),
        runtime::fab::Value::from(expected)
    );
    assert_eq!(nested::hash(), runtime::transient_hash(expected));
}
