// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0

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
