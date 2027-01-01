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

// Default/all-features checks need no generated SDK. The explicit gate selects
// an absolute current bundle; Cargo tracks this env and every actual include.
const RUNTIME120_MAP_PROOF_LOCATORS: [&str; 5] = [
    "RUNTIME120_MAP_PROOF_AUTHORITY",
    "RUNTIME120_MAP_PROOF_PREFLIGHT",
    "RUNTIME120_MAP_PROOF_GO",
    "RUNTIME120_MAP_PROOF_CLAIM",
    "RUNTIME120_MAP_PROOF_CAP_FD",
];
const RUNTIME120_LITERAL_VECTOR_PROOF_LOCATORS: [&str; 5] = [
    "RUNTIME120_LITERAL_VECTOR_PROOF_AUTHORITY",
    "RUNTIME120_LITERAL_VECTOR_PROOF_PREFLIGHT",
    "RUNTIME120_LITERAL_VECTOR_PROOF_GO",
    "RUNTIME120_LITERAL_VECTOR_PROOF_CLAIM",
    "RUNTIME120_LITERAL_VECTOR_PROOF_CAP_FD",
];
const RUNTIME120_VALUED_VECTOR_PROOF_LOCATORS: [&str; 5] = [
    "RUNTIME120_VALUED_VECTOR_PROOF_AUTHORITY",
    "RUNTIME120_VALUED_VECTOR_PROOF_PREFLIGHT",
    "RUNTIME120_VALUED_VECTOR_PROOF_GO",
    "RUNTIME120_VALUED_VECTOR_PROOF_CLAIM",
    "RUNTIME120_VALUED_VECTOR_PROOF_CAP_FD",
];
const RUNTIME120_DIRECT_FOLD_PROOF_LOCATORS: [&str; 5] = [
    "RUNTIME120_DIRECT_FOLD_PROOF_AUTHORITY",
    "RUNTIME120_DIRECT_FOLD_PROOF_PREFLIGHT",
    "RUNTIME120_DIRECT_FOLD_PROOF_GO",
    "RUNTIME120_DIRECT_FOLD_PROOF_CLAIM",
    "RUNTIME120_DIRECT_FOLD_PROOF_CAP_FD",
];
const RUNTIME120_FIELD_PROOF_LOCATORS: [&str; 5] = [
    "RUNTIME120_FIELD_PROOF_AUTHORITY",
    "RUNTIME120_FIELD_PROOF_PREFLIGHT",
    "RUNTIME120_FIELD_PROOF_GO",
    "RUNTIME120_FIELD_PROOF_CLAIM",
    "RUNTIME120_FIELD_PROOF_CAP_FD",
];
const RUNTIME120_TUPLE_PROOF_LOCATORS: [&str; 5] = [
    "RUNTIME120_TUPLE_PROOF_AUTHORITY",
    "RUNTIME120_TUPLE_PROOF_PREFLIGHT",
    "RUNTIME120_TUPLE_PROOF_GO",
    "RUNTIME120_TUPLE_PROOF_CLAIM",
    "RUNTIME120_TUPLE_PROOF_CAP_FD",
];
const RUNTIME120_UNIT_PROOF_LOCATORS: [&str; 5] = [
    "RUNTIME120_UNIT_PROOF_AUTHORITY",
    "RUNTIME120_UNIT_PROOF_PREFLIGHT",
    "RUNTIME120_UNIT_PROOF_GO",
    "RUNTIME120_UNIT_PROOF_CLAIM",
    "RUNTIME120_UNIT_PROOF_CAP_FD",
];

fn main() {
    configure_current_readable_raw();
    configure_vector_family_epoch();
    configure_current_extended_epoch();
    println!("cargo::rustc-check-cfg=cfg(compact_unshielded_original_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_UNSHIELDED_ORIGINAL_GENERATED");
    if std::env::var_os("CARGO_FEATURE_UNSHIELDED_ORIGINAL_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_UNSHIELDED_ORIGINAL_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute original unshielded root required"
        );
        for member in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "zkir/mintUnshieldedToSelfTest.zkir",
            "zkir/getUnshieldedBalanceTest.zkir",
            "zkir/getUnshieldedBalanceGtTest.zkir",
            "zkir/getUnshieldedBalanceLtTest.zkir",
            "zkir/sendUnshieldedToContractTest.zkir",
            "zkir/receiveUnshieldedTest.zkir",
            "zkir/sendUnshieldedToSelfTest.zkir",
            "zkir/mintUnshieldedToContractTest.zkir",
            "zkir/mintUnshieldedToUserTest.zkir",
            "zkir/sendUnshieldedToUserTest.zkir",
            "zkir/mintShieldedToSelfTest.zkir",
            "zkir/mintShieldedToContractTest.zkir",
            "zkir/mintShieldedToUserTest.zkir",
            "zkir/sendShieldedToSelfTest.zkir",
            "zkir/sendShieldedToContractTest.zkir",
            "zkir/sendShieldedToUserTest.zkir",
            "zkir/sendImmediateShieldedToSelfTest.zkir",
            "zkir/sendImmediateShieldedToContractTest.zkir",
            "zkir/sendImmediateShieldedToUserTest.zkir",
            "zkir/mintUnshieldedToSelfTest.bzkir",
            "zkir/getUnshieldedBalanceTest.bzkir",
            "zkir/getUnshieldedBalanceGtTest.bzkir",
            "zkir/getUnshieldedBalanceLtTest.bzkir",
            "zkir/sendUnshieldedToContractTest.bzkir",
            "zkir/receiveUnshieldedTest.bzkir",
            "zkir/sendUnshieldedToSelfTest.bzkir",
            "zkir/mintUnshieldedToContractTest.bzkir",
            "zkir/mintUnshieldedToUserTest.bzkir",
            "zkir/sendUnshieldedToUserTest.bzkir",
            "zkir/mintShieldedToSelfTest.bzkir",
            "zkir/mintShieldedToContractTest.bzkir",
            "zkir/mintShieldedToUserTest.bzkir",
            "zkir/sendShieldedToSelfTest.bzkir",
            "zkir/sendShieldedToContractTest.bzkir",
            "zkir/sendShieldedToUserTest.bzkir",
            "zkir/sendImmediateShieldedToSelfTest.bzkir",
            "zkir/sendImmediateShieldedToContractTest.bzkir",
            "zkir/sendImmediateShieldedToUserTest.bzkir",
            "keys/mintUnshieldedToSelfTest.prover",
            "keys/mintUnshieldedToSelfTest.verifier",
            "keys/getUnshieldedBalanceTest.prover",
            "keys/getUnshieldedBalanceTest.verifier",
            "keys/getUnshieldedBalanceGtTest.prover",
            "keys/getUnshieldedBalanceGtTest.verifier",
            "keys/getUnshieldedBalanceLtTest.prover",
            "keys/getUnshieldedBalanceLtTest.verifier",
            "keys/sendUnshieldedToContractTest.prover",
            "keys/sendUnshieldedToContractTest.verifier",
            "keys/receiveUnshieldedTest.prover",
            "keys/receiveUnshieldedTest.verifier",
            "keys/sendUnshieldedToSelfTest.prover",
            "keys/sendUnshieldedToSelfTest.verifier",
            "keys/mintUnshieldedToContractTest.prover",
            "keys/mintUnshieldedToContractTest.verifier",
            "keys/mintUnshieldedToUserTest.prover",
            "keys/mintUnshieldedToUserTest.verifier",
            "keys/sendUnshieldedToUserTest.prover",
            "keys/sendUnshieldedToUserTest.verifier",
            "keys/mintShieldedToSelfTest.prover",
            "keys/mintShieldedToSelfTest.verifier",
            "keys/mintShieldedToContractTest.prover",
            "keys/mintShieldedToContractTest.verifier",
            "keys/mintShieldedToUserTest.prover",
            "keys/mintShieldedToUserTest.verifier",
            "keys/sendShieldedToSelfTest.prover",
            "keys/sendShieldedToSelfTest.verifier",
            "keys/sendShieldedToContractTest.prover",
            "keys/sendShieldedToContractTest.verifier",
            "keys/sendShieldedToUserTest.prover",
            "keys/sendShieldedToUserTest.verifier",
            "keys/sendImmediateShieldedToSelfTest.prover",
            "keys/sendImmediateShieldedToSelfTest.verifier",
            "keys/sendImmediateShieldedToContractTest.prover",
            "keys/sendImmediateShieldedToContractTest.verifier",
            "keys/sendImmediateShieldedToUserTest.prover",
            "keys/sendImmediateShieldedToUserTest.verifier",
        ] {
            let path = root.join(member);
            assert!(
                path.is_file(),
                "original unshielded member missing: {}",
                path.display()
            );
            println!("cargo::rerun-if-changed={}", path.display());
        }
        println!("cargo::rustc-cfg=compact_unshielded_original_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_outer_vector_product_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_OUTER_VECTOR_PRODUCT_GENERATED");
    if std::env::var_os("CARGO_FEATURE_OUTER_VECTOR_PRODUCT_PROOFS").is_some()
        && let Some(pool) = std::env::var_os("COMPACT_OUTER_VECTOR_PRODUCT_GENERATED")
        && !pool.is_empty()
    {
        let pool = std::path::PathBuf::from(pool);
        assert!(
            pool.is_absolute(),
            "absolute complete outer Vector SDK pool required"
        );
        for (source, count) in [("family", 15), ("original", 1)] {
            let root = pool.join(source).join("contract");
            for name in ["lib.rs", "compact-rust-ir.json", "rust-capabilities.json"] {
                assert!(
                    root.join(name).is_file(),
                    "complete generated SDK member required"
                );
                println!("cargo::rerun-if-changed={}", root.join(name).display());
            }
            for index in 0..count {
                let path = root.join(format!("checked-programs/program-{index}.json"));
                assert!(path.is_file(), "complete Program inventory required");
                println!("cargo::rerun-if-changed={}", path.display());
            }
        }
        println!("cargo::rustc-cfg=compact_outer_vector_product_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_component_product_vector_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_COMPONENT_PRODUCT_VECTOR_GENERATED");
    if std::env::var_os("CARGO_FEATURE_COMPONENT_PRODUCT_VECTOR_WIDENING").is_some()
        && let Some(pool) = std::env::var_os("COMPACT_COMPONENT_PRODUCT_VECTOR_GENERATED")
        && !pool.is_empty()
    {
        let pool = std::path::PathBuf::from(pool);
        assert!(
            pool.is_absolute(),
            "absolute complete component Vector SDK pool required"
        );
        for (source, count) in [("family", 14), ("original_nested", 1)] {
            let root = pool.join(source).join("contract");
            for name in ["lib.rs", "compact-rust-ir.json", "rust-capabilities.json"] {
                assert!(
                    root.join(name).is_file(),
                    "complete generated SDK member required"
                );
                println!("cargo::rerun-if-changed={}", root.join(name).display());
            }
            for index in 0..count {
                let path = root.join(format!("checked-programs/program-{index}.json"));
                assert!(path.is_file(), "complete Program inventory required");
                println!("cargo::rerun-if-changed={}", path.display());
            }
        }
        println!("cargo::rustc-cfg=compact_component_product_vector_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_fold_vector_result_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_FOLD_VECTOR_RESULT_GENERATED");
    if std::env::var_os("CARGO_FEATURE_FOLD_VECTOR_RESULT_WIDENING").is_some()
        && let Some(root) = std::env::var_os("COMPACT_FOLD_VECTOR_RESULT_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_FOLD_VECTOR_RESULT_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_fold_vector_result_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_vector_alias_source_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_ALIAS_SOURCE_GENERATED");
    if std::env::var_os("CARGO_FEATURE_VECTOR_ALIAS_SOURCE_WIDENING").is_some()
        && let Some(root) = std::env::var_os("COMPACT_VECTOR_ALIAS_SOURCE_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_VECTOR_ALIAS_SOURCE_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_vector_alias_source_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_aggregate_literal_projection_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_AGGREGATE_LITERAL_PROJECTION_GENERATED");
    if std::env::var_os("CARGO_FEATURE_AGGREGATE_LITERAL_PROJECTION_WIDENING").is_some()
        && let Some(root) = std::env::var_os("COMPACT_AGGREGATE_LITERAL_PROJECTION_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_AGGREGATE_LITERAL_PROJECTION_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_aggregate_literal_projection_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_struct_member_literal_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_STRUCT_MEMBER_LITERAL_GENERATED");
    if std::env::var_os("CARGO_FEATURE_STRUCT_MEMBER_LITERAL_WIDENING").is_some()
        && let Some(root) = std::env::var_os("COMPACT_STRUCT_MEMBER_LITERAL_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_STRUCT_MEMBER_LITERAL_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_struct_member_literal_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_direct_stateful_vector_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_DIRECT_STATEFUL_VECTOR_GENERATED");
    if std::env::var_os("CARGO_FEATURE_DIRECT_STATEFUL_VECTOR_LITERAL_RETURNS").is_some()
        && let Some(root) = std::env::var_os("COMPACT_DIRECT_STATEFUL_VECTOR_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_DIRECT_STATEFUL_VECTOR_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_direct_stateful_vector_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_stateful_vector_value_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_STATEFUL_VECTOR_VALUE_GENERATED");
    if std::env::var_os("CARGO_FEATURE_STATEFUL_VECTOR_VALUE_WIDENING").is_some()
        && let Some(root) = std::env::var_os("COMPACT_STATEFUL_VECTOR_VALUE_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_STATEFUL_VECTOR_VALUE_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_stateful_vector_value_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_stateful_local_vector_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_STATEFUL_LOCAL_VECTOR_GENERATED");
    if std::env::var_os("CARGO_FEATURE_STATEFUL_LOCAL_VECTOR_WIDENING").is_some()
        && let Some(root) = std::env::var_os("COMPACT_STATEFUL_LOCAL_VECTOR_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_STATEFUL_LOCAL_VECTOR_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_stateful_local_vector_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_bytes_remaining_proof_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_BYTES_REMAINING_GENERATED");
    let equality = std::env::var_os("CARGO_FEATURE_BYTES_EQUALITY_PROOF").is_some();
    let slice = std::env::var_os("CARGO_FEATURE_BYTES_SLICE_PROOF").is_some();
    // Workspace --all-features checks select both feature flags without a
    // generated crate. A proof run selects exactly one and supplies its root.
    if equality && slice {
        assert!(
            std::env::var_os("COMPACT_BYTES_REMAINING_GENERATED").is_none(),
            "one generated Bytes proof crate per runner"
        );
    }
    if equality ^ slice {
        let root = std::path::PathBuf::from(
            std::env::var_os("COMPACT_BYTES_REMAINING_GENERATED")
                .expect("complete Bytes generated root required"),
        );
        assert!(root.is_absolute(), "absolute Bytes generated root required");
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
        ] {
            let member = root.join(relative);
            assert!(member.is_file(), "complete Bytes generated member required");
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_bytes_remaining_proof_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_bytes_next_proof_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_BYTES_NEXT_GENERATED");
    let fold = std::env::var_os("CARGO_FEATURE_BYTES_FOLD_BOOLEAN_PROOF").is_some();
    let empty_loop = std::env::var_os("CARGO_FEATURE_BYTES_LOOP_EMPTY_PROOF").is_some();
    let next_root = std::env::var_os("COMPACT_BYTES_NEXT_GENERATED");
    // Workspace --all-features checks select both flags without a generated
    // crate. A proof run selects one flag and supplies its exact root.
    if fold && empty_loop {
        assert!(next_root.is_none(), "one next Bytes proof crate per runner");
    }
    if fold ^ empty_loop {
        let root = std::path::PathBuf::from(
            next_root.expect("complete next Bytes generated root required"),
        );
        assert!(
            root.is_absolute(),
            "absolute next Bytes generated root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete next Bytes generated member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_bytes_next_proof_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_bytes_next_remaining_proof_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_BYTES_NEXT_REMAINING_GENERATED");
    let remaining = [
        "CARGO_FEATURE_BYTES_FOLD_CONDITIONAL_PROOF",
        "CARGO_FEATURE_BYTES_FOLD_SUMMATION_PROOF",
        "CARGO_FEATURE_BYTES_LOOP_SPREAD_PROOF",
        "CARGO_FEATURE_BYTES_LOOP_ITERATION_PROOF",
        "CARGO_FEATURE_BYTES_MANUAL_UPDATE_PROOF",
    ]
    .iter()
    .filter(|name| std::env::var_os(name).is_some())
    .count();
    let remaining_root = std::env::var_os("COMPACT_BYTES_NEXT_REMAINING_GENERATED");
    assert!(
        remaining <= 1 || remaining_root.is_none(),
        "one remaining Bytes proof crate per generated runner"
    );
    if remaining == 1 {
        let root = std::path::PathBuf::from(
            remaining_root.expect("complete remaining Bytes generated root required"),
        );
        assert!(
            root.is_absolute(),
            "absolute remaining Bytes generated root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete remaining Bytes generated member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_bytes_next_remaining_proof_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_for_generic_bound_generated)");
    println!("cargo::rustc-check-cfg=cfg(compact_import_ledger_field_generated)");
    println!("cargo::rustc-check-cfg=cfg(compact_bytes_indexed_access_generated)");
    println!("cargo::rustc-check-cfg=cfg(compact_bytes_large_reconstruction_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_BYTES_LARGE_RECONSTRUCTION_GENERATED");
    println!("cargo::rerun-if-env-changed=COMPACT_BYTES_LARGE_RECONSTRUCTION_GATE");
    if std::env::var_os("CARGO_FEATURE_BYTES_LARGE_RECONSTRUCTION_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_BYTES_LARGE_RECONSTRUCTION_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute slow Bytes generated root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
            "zkir/bytes_manual_update_large_reconstruction.zkir",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete slow Bytes generated member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_bytes_large_reconstruction_generated");
    }
    if std::env::var_os("CARGO_FEATURE_BYTES_LARGE_RECONSTRUCTION_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_BYTES_LARGE_RECONSTRUCTION_GATE")
    {
        let root = std::path::PathBuf::from(root);
        let transcript = root.join("typescript-transcript.json");
        assert!(
            root.is_absolute() && transcript.is_file(),
            "exact semantic transcript required"
        );
        println!("cargo::rerun-if-changed={}", transcript.display());
    }
    println!("cargo::rerun-if-env-changed=COMPACT_BYTES_INDEXED_ACCESS_GENERATED");
    if std::env::var_os("CARGO_FEATURE_BYTES_INDEXED_ACCESS_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_BYTES_INDEXED_ACCESS_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute Bytes indexed access root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
            "zkir/bytes_loop_indexed_access.zkir",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete Bytes indexed access member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_bytes_indexed_access_generated");
    }
    println!("cargo::rerun-if-env-changed=COMPACT_IMPORT_LEDGER_FIELD_GENERATED");
    if std::env::var_os("CARGO_FEATURE_IMPORT_LEDGER_FIELD_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_IMPORT_LEDGER_FIELD_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute import/ledger_field root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
            "zkir/import_ledger_field.zkir",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete import/ledger_field member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_import_ledger_field_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_keyword_constructor_parameters_generated)");
    println!("cargo::rustc-check-cfg=cfg(compact_if_empty_else_generated)");
    println!("cargo::rustc-check-cfg=cfg(compact_if_branches_set_insert_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_IF_BRANCHES_SET_INSERT_GENERATED");
    if std::env::var_os("CARGO_FEATURE_IF_BRANCHES_SET_INSERT_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_IF_BRANCHES_SET_INSERT_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute if/branches_write_ledger root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
            "zkir/if_branches_write_ledger.zkir",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete if/branches_write_ledger member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_if_branches_set_insert_generated");
    }
    println!("cargo::rerun-if-env-changed=COMPACT_IF_EMPTY_ELSE_GENERATED");
    if std::env::var_os("CARGO_FEATURE_IF_EMPTY_ELSE_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_IF_EMPTY_ELSE_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute if/empty_else_branch root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
            "zkir/if_empty_else_branch.zkir",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete if/empty_else_branch member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_if_empty_else_generated");
    }
    println!("cargo::rerun-if-env-changed=COMPACT_FOR_GENERIC_BOUND_GENERATED");
    if std::env::var_os("CARGO_FEATURE_FOR_GENERIC_BOUND_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_FOR_GENERIC_BOUND_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute for/generic_bound root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
            "zkir/for_generic_bound.zkir",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete for/generic_bound member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_for_generic_bound_generated");
    }
    println!("cargo::rerun-if-env-changed=COMPACT_KEYWORD_CONSTRUCTOR_PARAMETERS_GENERATED");
    if std::env::var_os("CARGO_FEATURE_KEYWORD_CONSTRUCTOR_PARAMETERS_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_KEYWORD_CONSTRUCTOR_PARAMETERS_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute(),
            "absolute constructor/parameters root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
            "zkir/constructor_parameters.zkir",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete constructor/parameters member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        println!("cargo::rustc-cfg=compact_keyword_constructor_parameters_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_keyword_disclose_generated)");
    println!("cargo::rustc-check-cfg=cfg(compact_keyword_disclose_branch)");
    println!("cargo::rustc-check-cfg=cfg(compact_keyword_disclose_constructor)");
    println!("cargo::rerun-if-env-changed=COMPACT_KEYWORD_DISCLOSE_GENERATED");
    println!("cargo::rerun-if-env-changed=COMPACT_KEYWORD_DISCLOSE_CASE");
    println!("cargo::rerun-if-env-changed=COMPACT_KEYWORD_DISCLOSE_CIRCUIT");
    println!("cargo::rerun-if-env-changed=COMPACT_KEYWORD_DISCLOSE_WRONG");
    if std::env::var_os("CARGO_FEATURE_KEYWORD_DISCLOSE_PROOF").is_some()
        && let Some(root) = std::env::var_os("COMPACT_KEYWORD_DISCLOSE_GENERATED")
    {
        let root = std::path::PathBuf::from(root);
        let case =
            std::env::var("COMPACT_KEYWORD_DISCLOSE_CASE").expect("pinned disclose case required");
        let cfg = match case.as_str() {
            "branch_conditions" => "compact_keyword_disclose_branch",
            "branch_conditions_in_constructor" => "compact_keyword_disclose_constructor",
            _ => panic!("unsupported pinned disclose proof case"),
        };
        assert_eq!(
            std::env::var("COMPACT_KEYWORD_DISCLOSE_CIRCUIT").as_deref(),
            Ok(format!("disclose_{case}").as_str()),
            "disclose circuit must match the selected case"
        );
        let wrong = match case.as_str() {
            "branch_conditions" => "if_empty_else_branch",
            "branch_conditions_in_constructor" => "type_new_type_of_adt",
            _ => unreachable!(),
        };
        assert_eq!(
            std::env::var("COMPACT_KEYWORD_DISCLOSE_WRONG").as_deref(),
            Ok(wrong),
            "disclose independent wrong-verifier circuit changed"
        );
        assert!(
            root.is_absolute(),
            "absolute disclose generated root required"
        );
        for relative in [
            "contract/lib.rs",
            "contract/compact-rust-ir.json",
            "contract/rust-capabilities.json",
        ] {
            let member = root.join(relative);
            assert!(
                member.is_file(),
                "complete disclose generated member required"
            );
            println!("cargo::rerun-if-changed={}", member.display());
        }
        let circuit = format!("zkir/disclose_{case}.zkir");
        let member = root.join(circuit);
        assert!(member.is_file(), "complete disclose raw ZKIR required");
        println!("cargo::rerun-if-changed={}", member.display());
        println!("cargo::rustc-cfg=compact_keyword_disclose_generated");
        println!("cargo::rustc-cfg={cfg}");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_stateful_product_vector_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_STATEFUL_PRODUCT_VECTOR_GENERATED");
    if std::env::var_os("CARGO_FEATURE_STATEFUL_PRODUCT_VECTOR_WIDENING").is_some()
        && let Some(root) = std::env::var_os("COMPACT_STATEFUL_PRODUCT_VECTOR_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_STATEFUL_PRODUCT_VECTOR_GENERATED must name the complete generated SDK"
        );
        println!("cargo::rustc-cfg=compact_stateful_product_vector_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_vector_product_elements_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_PRODUCT_ELEMENTS_GENERATED");
    println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_PRODUCT_ELEMENTS_HELPER_GENERATED");
    println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_PRODUCT_ELEMENTS_CHECKED_GENERATED");
    if std::env::var_os("CARGO_FEATURE_VECTOR_PRODUCT_ELEMENTS").is_some()
        && let Some(root) = std::env::var_os("COMPACT_VECTOR_PRODUCT_ELEMENTS_GENERATED")
        && !root.is_empty()
    {
        let root = std::path::PathBuf::from(root);
        assert!(
            root.is_absolute() && root.join("contract/lib.rs").is_file(),
            "COMPACT_VECTOR_PRODUCT_ELEMENTS_GENERATED must name the complete generated SDK"
        );
        let helper = std::path::PathBuf::from(
            std::env::var_os("COMPACT_VECTOR_PRODUCT_ELEMENTS_HELPER_GENERATED")
                .expect("paired complete helper SDK is required"),
        );
        assert!(
            helper.is_absolute() && helper.join("contract/lib.rs").is_file(),
            "COMPACT_VECTOR_PRODUCT_ELEMENTS_HELPER_GENERATED must name the complete helper SDK"
        );
        let expected_helper = root
            .parent()
            .expect("candidate SDK pool required")
            .join("helper");
        assert_eq!(
            helper.canonicalize().expect("helper SDK must exist"),
            expected_helper
                .canonicalize()
                .expect("paired sibling helper SDK must exist"),
            "helper SDK must be the candidate pool's complete helper sibling"
        );
        let checked = std::path::PathBuf::from(
            std::env::var_os("COMPACT_VECTOR_PRODUCT_ELEMENTS_CHECKED_GENERATED")
                .expect("complete checked-helper SDK is required"),
        );
        assert!(
            checked.is_absolute() && checked.join("contract/lib.rs").is_file(),
            "COMPACT_VECTOR_PRODUCT_ELEMENTS_CHECKED_GENERATED must name the complete checked-helper SDK"
        );
        let expected_checked = root
            .parent()
            .expect("candidate SDK pool required")
            .join("checked_helper");
        assert_eq!(
            checked
                .canonicalize()
                .expect("checked-helper SDK must exist"),
            expected_checked
                .canonicalize()
                .expect("checked-helper sibling SDK must exist"),
            "checked-helper SDK must be the candidate pool's complete checked_helper sibling"
        );
        println!("cargo::rustc-cfg=compact_vector_product_elements_generated");
    }

    println!("cargo::rustc-check-cfg=cfg(compact_vector_component_products_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_COMPONENT_PRODUCTS_GENERATED");
    if std::env::var_os("CARGO_FEATURE_VECTOR_COMPONENT_PRODUCTS").is_some()
        && let Some(pool) = std::env::var_os("COMPACT_VECTOR_COMPONENT_PRODUCTS_GENERATED")
        && !pool.is_empty()
    {
        let pool = std::path::PathBuf::from(pool);
        assert!(pool.is_absolute(), "absolute complete SDK pool required");
        for name in ["witness_before", "witness_after", "inner_product_single"] {
            for relative in [
                "lib.rs",
                "compact-rust-ir.json",
                "rust-capabilities.json",
                "checked-programs/program-0.json",
            ] {
                let path = pool.join(name).join("contract").join(relative);
                assert!(path.is_file(), "complete selected SDK member required");
                println!("cargo::rerun-if-changed={}", path.display());
            }
        }
        println!("cargo::rustc-cfg=compact_vector_component_products_generated");
    }
    println!("cargo::rustc-check-cfg=cfg(compact_nested_component_products_generated)");
    println!("cargo::rerun-if-env-changed=COMPACT_NESTED_COMPONENT_PRODUCTS_GENERATED");
    if std::env::var_os("CARGO_FEATURE_NESTED_COMPONENT_PRODUCTS").is_some()
        && let Some(pool) = std::env::var_os("COMPACT_NESTED_COMPONENT_PRODUCTS_GENERATED")
        && !pool.is_empty()
    {
        let pool = std::path::PathBuf::from(pool);
        assert!(pool.is_absolute(), "absolute complete SDK pool required");
        let root = pool.join("family/contract");
        for relative in ["lib.rs", "compact-rust-ir.json", "rust-capabilities.json"] {
            let path = root.join(relative);
            assert!(path.is_file(), "complete family SDK member required");
            println!("cargo::rerun-if-changed={}", path.display());
        }
        for index in 0..13 {
            let path = root.join(format!("checked-programs/program-{index}.json"));
            assert!(path.is_file(), "complete family Program member required");
            println!("cargo::rerun-if-changed={}", path.display());
        }
        println!("cargo::rustc-cfg=compact_nested_component_products_generated");
    }
}

// Both consumers authenticate the same fixed reader before executing it. A
// returned hash is a premise only after that reader and wrapper are bound.
#[cfg(any(
    feature = "current-readable-raw",
    feature = "extended-current-api",
    feature = "extended-readable-api"
))]
fn current_raw_fixed_pins() -> [serde_json::Value; 2] {
    [
        serde_json::json!({
            "path": "tools/compact-rust-backend/current_readable_raw.py",
            "bytes": 26937, "mode": "100644",
            "sha256": "b0ced0859143d4e1f77948b852a0aa248b1865eb11788e991246cff490897928"
        }),
        serde_json::json!({
            "path": "tools/compact-rust-backend/tests/current-readable-raw-v2/manifest.json",
            "bytes": 1501, "mode": "100644",
            "sha256": "9786b595e1372e9606d3febfb044c1a5626785842ba212e201199ce49a42662b"
        }),
    ]
}

#[cfg(any(
    feature = "current-readable-raw",
    feature = "extended-current-api",
    feature = "extended-readable-api"
))]
fn read_current_raw_pin(
    root: &std::path::Path,
    pin: &serde_json::Value,
) -> (std::path::PathBuf, Vec<u8>) {
    use sha2::{Digest, Sha256};
    use std::{io::Read as _, path::Component};
    fn same_file(a: &std::fs::Metadata, b: &std::fs::Metadata) -> bool {
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            (
                a.dev(),
                a.ino(),
                a.mode(),
                a.nlink(),
                a.size(),
                a.mtime(),
                a.mtime_nsec(),
                a.ctime(),
                a.ctime_nsec(),
            ) == (
                b.dev(),
                b.ino(),
                b.mode(),
                b.nlink(),
                b.size(),
                b.mtime(),
                b.mtime_nsec(),
                b.ctime(),
                b.ctime_nsec(),
            )
        }
        #[cfg(not(unix))]
        {
            a.is_file() == b.is_file()
                && a.len() == b.len()
                && a.modified().ok() == b.modified().ok()
                && a.permissions().readonly() == b.permissions().readonly()
        }
    }
    assert_eq!(
        pin.as_object()
            .expect("ordinary RAW input pin")
            .keys()
            .map(String::as_str)
            .collect::<std::collections::BTreeSet<_>>(),
        std::collections::BTreeSet::from(["path", "bytes", "sha256", "mode"])
    );
    let name = pin["path"].as_str().expect("RAW input path");
    let relative = std::path::Path::new(name);
    let parts = relative.components().collect::<Vec<_>>();
    assert!(!parts.is_empty(), "empty RAW input path");
    let mut path = root.to_path_buf();
    for (index, part) in parts.iter().enumerate() {
        match part {
            Component::Normal(value) => path.push(value),
            _ => panic!("RAW input escaped physical source"),
        }
        let kind = std::fs::symlink_metadata(&path)
            .expect("physical RAW input")
            .file_type();
        assert!(
            if index + 1 == parts.len() {
                kind.is_file()
            } else {
                kind.is_dir()
            },
            "aliased or special RAW input"
        );
    }
    let before = std::fs::symlink_metadata(&path).expect("RAW input metadata");
    assert!(
        before.is_file() && before.len() <= 32 * 1024 * 1024,
        "bounded ordinary RAW input"
    );
    let mut file = std::fs::File::open(&path).expect("open RAW input");
    assert!(
        same_file(&before, &file.metadata().unwrap()),
        "RAW input rebound before read"
    );
    let mut bytes = Vec::new();
    (&mut file)
        .take(before.len() + 1)
        .read_to_end(&mut bytes)
        .expect("read RAW input");
    assert!(
        same_file(&before, &file.metadata().unwrap())
            && same_file(&before, &std::fs::symlink_metadata(&path).unwrap()),
        "RAW input changed during read"
    );
    assert_eq!(
        bytes.len() as u64,
        pin["bytes"].as_u64().expect("RAW input bytes")
    );
    assert_eq!(
        format!("{:x}", Sha256::digest(&bytes)),
        pin["sha256"].as_str().expect("RAW input SHA256")
    );
    let mode = pin["mode"].as_str().expect("RAW input mode");
    assert!(matches!(mode, "100644" | "100755"), "ordinary RAW Git mode");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(
            before.permissions().mode() & 0o111,
            u32::from_str_radix(mode, 8).unwrap() & 0o111
        );
    }
    println!("cargo::rerun-if-changed={}", path.display());
    (path, bytes)
}

#[cfg(any(
    feature = "current-readable-raw",
    feature = "extended-current-api",
    feature = "extended-readable-api"
))]
fn bind_current_raw_pin(root: &std::path::Path, pin: &serde_json::Value) -> std::path::PathBuf {
    read_current_raw_pin(root, pin).0
}

// These are the complete local import graph of the PR841 selector. The RAW v3
// output policy does not authorize their bytes; Rust binds the fixed source
// pins before either selected child is launched.
#[cfg(feature = "current-readable-raw")]
fn pr841_raw_sibling_pins() -> [serde_json::Value; 5] {
    [
        serde_json::json!({
            "path": "tools/compact-rust-backend/current_readable_raw.py",
            "bytes": 26937, "mode": "100644",
            "sha256": "b0ced0859143d4e1f77948b852a0aa248b1865eb11788e991246cff490897928"
        }),
        serde_json::json!({
            "path": "tools/compact-rust-backend/current_readable_raw_v3_selector.py",
            "bytes": 13446, "mode": "100644",
            "sha256": "3a47072b07f2a5692afad2f64a074496a330473101ea6d5a54a2d0439061c2bd"
        }),
        serde_json::json!({
            "path": "tools/compact-rust-backend/current_readable_raw_runtime_view.py",
            "bytes": 10285, "mode": "100644",
            "sha256": "8b4ccf52e080a47294c19de8af762ffedc1303bcbb1d4b3d034cf4677a5b4b92"
        }),
        serde_json::json!({
            "path": "tools/compact-rust-backend/current_readable_raw_runtime_data.py",
            "bytes": 11095, "mode": "100644",
            "sha256": "6707bbc2ebe9d1e49db7cac9b23a07f2938499f72e0f3de95989e08f998ddf87"
        }),
        serde_json::json!({
            "path": "tools/compact-rust-backend/current_readable_raw_runtime_successor.py",
            "bytes": 7419, "mode": "100644",
            "sha256": "64889ea348cea9de26ff3e405b7439b90e2081b04806d2ad29db492b185b0670"
        }),
    ]
}

// Execute the six retained source bodies through a closed in-memory importer.
// __file__ preserves the reviewed source's repository-root convention, while
// the importer never reads a sibling Python source from that path.
#[cfg(feature = "current-readable-raw")]
fn run_pr841_raw_selector(
    root: &std::path::Path,
    path: &std::path::Path,
    bytes: &[u8],
    siblings: &[(std::path::PathBuf, Vec<u8>)],
    action: &str,
    stage_root: Option<&std::path::Path>,
) -> std::process::Output {
    use std::io::Write as _;
    use std::process::{Command, Stdio};
    const ENTRY: &str = r#"
import importlib.abc
import importlib.util
import sys
from pathlib import Path

# -I -S starts with interpreter-only paths. The retained selector calls
# sys.path.insert for its own directory; ignore exactly that insertion so
# unlisted local names cannot shadow the standard library during an import.
p = sys.argv[1]
source_dir = str(Path(p).resolve().parent)
if any(not entry or not Path(entry).is_absolute() or
       str(Path(entry).resolve()) == source_dir for entry in sys.path):
    raise ImportError('PR841 RAW interpreter path is not isolated')

class ClosedPath(tuple):
    def insert(self, index, entry):
        if entry != source_dir:
            raise ImportError('PR841 RAW attempted to add an unlisted import path')

sys.path = ClosedPath(sys.path)

names = ('current_readable_raw', 'current_readable_raw_v3_selector',
         'current_readable_raw_runtime_view', 'current_readable_raw_runtime_data',
         'current_readable_raw_runtime_successor')
if any(name in sys.modules for name in names):
    raise ImportError('PR841 RAW sibling preloaded before closed importer')

def read_exact(length):
    body = sys.stdin.buffer.read(length)
    if len(body) != length:
        raise ValueError('truncated retained PR841 RAW source')
    return body

def read_frame():
    length = int.from_bytes(read_exact(8), 'big')
    if length > 32 * 1024 * 1024:
        raise ValueError('unbounded retained PR841 RAW source')
    return read_exact(length)

sources = dict(zip(names, ((str(Path(p).with_name(name + '.py')), read_frame())
                           for name in names), strict=True))
selector = read_frame()
if sys.stdin.buffer.read(1):
    raise ValueError('trailing retained PR841 RAW source')

class Held(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in sources:
            return importlib.util.spec_from_loader(fullname, self,
                                                   origin=sources[fullname][0])
        if fullname.startswith('current_readable_raw'):
            raise ImportError('unlisted PR841 RAW sibling: ' + fullname)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        origin, body = sources[module.__name__]
        module.__file__ = origin
        exec(compile(body, origin, 'exec', dont_inherit=True), module.__dict__)

sys.meta_path.insert(0, Held())
sys.argv = sys.argv[1:]
exec(compile(selector, p, 'exec', dont_inherit=True),
     {'__name__': '__main__', '__file__': p, '__package__': None})
"#;
    assert_eq!(siblings.len(), 5, "complete PR841 RAW sibling import graph");
    let mut command = Command::new("python3");
    command
        .args(["-I", "-S", "-B", "-c", ENTRY])
        .arg(path)
        .arg(action);
    if let Some(stage) = stage_root {
        command.arg("--stage-root").arg(stage);
    }
    let mut child = command
        .current_dir(root)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("start retained-byte PR841 RAW selector");
    let mut stdin = child.stdin.take().expect("PR841 RAW selector stdin");
    for (index, (sibling_path, body)) in siblings.iter().enumerate() {
        assert_eq!(
            sibling_path,
            &path.with_file_name(format!(
                "{}.py",
                [
                    "current_readable_raw",
                    "current_readable_raw_v3_selector",
                    "current_readable_raw_runtime_view",
                    "current_readable_raw_runtime_data",
                    "current_readable_raw_runtime_successor",
                ][index]
            )),
            "PR841 RAW sibling path changed before launch"
        );
        stdin.write_all(&(body.len() as u64).to_be_bytes()).unwrap();
        stdin.write_all(body).unwrap();
    }
    stdin
        .write_all(&(bytes.len() as u64).to_be_bytes())
        .unwrap();
    stdin.write_all(bytes).unwrap();
    drop(stdin);
    child.wait_with_output().expect("finish PR841 RAW selector")
}

#[cfg(any(
    feature = "current-readable-raw",
    feature = "extended-current-api",
    feature = "extended-readable-api"
))]
fn bind_current_raw_inspection(
    root: &std::path::Path,
    inspected: &serde_json::Value,
) -> std::collections::BTreeMap<String, std::path::PathBuf> {
    use std::collections::{BTreeMap, BTreeSet};
    assert_eq!(
        inspected
            .as_object()
            .expect("closed RAW inspection")
            .keys()
            .map(String::as_str)
            .collect::<BTreeSet<_>>(),
        BTreeSet::from(["schema", "table", "inputs"])
    );
    assert_eq!(
        inspected["schema"],
        "compact-current-raw-authority-inspection/v1"
    );
    assert!(
        inspected["table"].is_object(),
        "complete validated RAW table view required"
    );
    let premises = inspected["inputs"]
        .as_array()
        .expect("physical RAW premise pins");
    assert_eq!(
        premises.len(),
        1053,
        "complete sealed source-bridge premises required"
    );
    let mut inputs = BTreeMap::new();
    for pin in premises {
        let path = bind_current_raw_pin(root, pin);
        assert!(
            inputs
                .insert(pin["path"].as_str().unwrap().to_owned(), path)
                .is_none(),
            "duplicate current RAW premise"
        );
    }
    for fixed in current_raw_fixed_pins() {
        assert!(
            premises.iter().any(|pin| pin == &fixed),
            "external fixed RAW identity absent from inspection"
        );
    }
    inputs
}

#[cfg(any(
    feature = "current-readable-raw",
    feature = "extended-current-api",
    feature = "extended-readable-api"
))]
fn inspect_current_raw_authority(
    root: &std::path::Path,
) -> (
    serde_json::Value,
    std::collections::BTreeMap<String, std::path::PathBuf>,
) {
    for fixed in current_raw_fixed_pins() {
        bind_current_raw_pin(root, &fixed);
    }
    let output = std::process::Command::new("python3")
        .args(["-I", "-B"])
        .arg(root.join("tools/compact-rust-backend/current_readable_raw.py"))
        .arg("--inspect-authority-json")
        .current_dir(root)
        .output()
        .expect("inspect current RAW source bridge");
    assert!(
        output.status.success(),
        "current RAW inspection refused: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let inspected = serde_json::from_slice(&output.stdout).expect("current RAW inspection JSON");
    let inputs = bind_current_raw_inspection(root, &inspected);
    (inspected, inputs)
}

#[cfg(not(any(feature = "extended-current-api", feature = "extended-readable-api")))]
fn configure_current_extended_epoch() {
    println!("cargo::rustc-check-cfg=cfg(compact_extended_current_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_readable_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_pr831_readable_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_literal_vector_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_valued_vector_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_direct_fold_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_field_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_tuple_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_unit_proof_api)");
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_READABLE_SDK_PROFILE");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_UNIT_PROOF_EPOCH");
    for name in RUNTIME120_MAP_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        assert!(
            std::env::var_os(name).is_none(),
            "Map proof grant requires explicit extended-readable-api feature"
        );
    }
    for name in RUNTIME120_LITERAL_VECTOR_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        assert!(
            std::env::var_os(name).is_none(),
            "literal Vector proof grant is not admitted by this source-only profile"
        );
    }
    for name in RUNTIME120_VALUED_VECTOR_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        assert!(
            std::env::var_os(name).is_none(),
            "valued Vector proof grant requires explicit extended-readable-api feature"
        );
    }
    for name in RUNTIME120_DIRECT_FOLD_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        assert!(
            std::env::var_os(name).is_none(),
            "direct Fold proof grant requires explicit extended-readable-api feature"
        );
    }
    for name in RUNTIME120_FIELD_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        assert!(
            std::env::var_os(name).is_none(),
            "Field proof grant requires explicit extended-readable-api feature"
        );
    }
    for name in RUNTIME120_TUPLE_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        assert!(
            std::env::var_os(name).is_none(),
            "Tuple proof grant requires explicit extended-readable-api feature"
        );
    }
    for name in RUNTIME120_UNIT_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        assert!(
            std::env::var_os(name).is_none(),
            "Unit proof grant requires explicit extended-readable-api feature"
        );
    }
    println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_PROFILE=");
    println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_AUTHORITY=");
    println!("cargo::rustc-env=COMPACT_RUNTIME120_READABLE_COMPILED_PROOF_EPOCH=");
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_READABLE_SDK_EPOCH");
    println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_EPOCH=");
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_API_SOURCE_EPOCH");
    println!("cargo::rustc-env=COMPACT_EXTENDED_COMPILED_EPOCH=");
    assert!(
        std::env::var_os("COMPACT_EXTENDED_API_SOURCE_EPOCH").is_none()
            && std::env::var_os("COMPACT_EXTENDED_READABLE_SDK_EPOCH").is_none()
            && std::env::var_os("COMPACT_EXTENDED_READABLE_SDK_PROFILE").is_none()
            && std::env::var_os("COMPACT_RUNTIME120_READABLE_PROOF_EPOCH").is_none()
            && std::env::var_os("COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH").is_none()
            && std::env::var_os("COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH").is_none()
            && std::env::var_os("COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH").is_none()
            && std::env::var_os("COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH").is_none()
            && std::env::var_os("COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH").is_none()
            && std::env::var_os("COMPACT_RUNTIME120_READABLE_UNIT_PROOF_EPOCH").is_none(),
        "extended epoch requires compile-time extended-current-api SDK feature"
    );
    // Cargo needs the disabled includes; standalone std-only admission has no OUT_DIR.
    if let Some(out) = std::env::var_os("OUT_DIR") {
        std::fs::write(
            std::path::PathBuf::from(out).join("current_extended_inputs.rs"),
            "const EXTENDED_TABLE: &[u8] = &[];\nconst EXTENDED_INPUTS: &[(&str, &[u8])] = &[];\n",
        )
        .unwrap();
    }
}

#[cfg(any(feature = "extended-current-api", feature = "extended-readable-api"))]
fn configure_current_extended_epoch() {
    use sha2::{Digest, Sha256};
    use std::{
        collections::BTreeMap,
        fmt::Write as _,
        path::{Component, Path, PathBuf},
    };
    fn digest(bytes: &[u8]) -> String {
        format!("{:x}", Sha256::digest(bytes))
    }
    fn bind(root: &Path, pin: &serde_json::Value, inputs: &mut BTreeMap<String, PathBuf>) {
        let name = pin["path"].as_str().expect("extended input path");
        let parts = Path::new(name).components().collect::<Vec<_>>();
        assert!(!parts.is_empty(), "empty extended input path");
        let mut path = root.to_path_buf();
        for (index, part) in parts.iter().enumerate() {
            match part {
                Component::Normal(value) => path.push(value),
                _ => panic!("extended input escaped source"),
            }
            let kind = std::fs::symlink_metadata(&path)
                .expect("physical extended input")
                .file_type();
            assert!(
                if index + 1 == parts.len() {
                    kind.is_file()
                } else {
                    kind.is_dir()
                },
                "aliased or special extended input"
            );
        }
        let bytes = std::fs::read(&path).expect("extended input bytes");
        assert_eq!(
            bytes.len() as u64,
            pin["bytes"].as_u64().expect("extended input size")
        );
        assert_eq!(
            digest(&bytes),
            pin["sha256"].as_str().expect("extended input SHA256")
        );
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if let Some(mode) = pin["mode"].as_str() {
                assert_eq!(
                    std::fs::symlink_metadata(&path)
                        .unwrap()
                        .permissions()
                        .mode()
                        & 0o111,
                    u32::from_str_radix(mode, 8).expect("extended input mode") & 0o111
                );
            }
        }
        println!("cargo::rerun-if-changed={}", path.display());
        inputs.insert(name.to_owned(), path);
    }
    println!("cargo::rustc-check-cfg=cfg(compact_extended_current_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_readable_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_pr831_readable_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_literal_vector_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_valued_vector_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_direct_fold_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_field_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_tuple_proof_api)");
    println!("cargo::rustc-check-cfg=cfg(compact_extended_runtime120_unit_proof_api)");
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_READABLE_SDK_PROFILE");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH");
    println!("cargo::rerun-if-env-changed=COMPACT_RUNTIME120_READABLE_UNIT_PROOF_EPOCH");
    println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_PROFILE=");
    println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_AUTHORITY=");
    println!("cargo::rustc-env=COMPACT_RUNTIME120_READABLE_COMPILED_PROOF_EPOCH=");
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_READABLE_SDK_EPOCH");
    println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_EPOCH=");
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_API_SOURCE_EPOCH");
    println!("cargo::rustc-env=COMPACT_EXTENDED_COMPILED_EPOCH=");
    let out = PathBuf::from(std::env::var_os("OUT_DIR").expect("Cargo OUT_DIR"));
    let output = out.join("current_extended_inputs.rs");
    std::fs::write(
        &output,
        "const EXTENDED_TABLE: &[u8] = &[];\nconst EXTENDED_INPUTS: &[(&str, &[u8])] = &[];\n",
    )
    .unwrap();
    let readable_marker = std::env::var_os("COMPACT_EXTENDED_READABLE_SDK_EPOCH");
    let profile_marker = std::env::var_os("COMPACT_EXTENDED_READABLE_SDK_PROFILE");
    let proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_PROOF_EPOCH");
    let literal_proof_marker =
        std::env::var_os("COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH");
    let valued_proof_marker =
        std::env::var_os("COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH");
    let fold_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH");
    let field_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH");
    let tuple_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH");
    let unit_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_UNIT_PROOF_EPOCH");
    let (
        pr831,
        runtime120_map_proof,
        runtime120_literal_vector_proof,
        runtime120_valued_vector_proof,
        runtime120_direct_fold_proof,
        runtime120_field_proof,
        runtime120_tuple_proof,
        runtime120_unit_proof,
    ) = match profile_marker.as_deref() {
        None => (false, false, false, false, false, false, false, false),
        Some(value) if value == std::ffi::OsStr::new("pr831-cohort-v1") => {
            assert!(
                readable_marker.is_some()
                    && proof_marker.is_none()
                    && literal_proof_marker.is_none()
                    && valued_proof_marker.is_none()
                    && fold_proof_marker.is_none()
                    && field_proof_marker.is_none()
                    && tuple_proof_marker.is_none()
                    && unit_proof_marker.is_none(),
                "profile requires explicit readable SDK epoch"
            );
            (true, false, false, false, false, false, false, false)
        }
        Some(value) if value == std::ffi::OsStr::new("runtime120-readable16-proof-v1") => {
            assert_eq!(
                proof_marker.as_deref(),
                Some(std::ffi::OsStr::new(
                    "0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0"
                )),
                "runtime120 proof requires the exact reviewed input epoch"
            );
            assert!(
                readable_marker.is_some()
                    && literal_proof_marker.is_none()
                    && valued_proof_marker.is_none()
                    && fold_proof_marker.is_none()
                    && field_proof_marker.is_none()
                    && tuple_proof_marker.is_none()
                    && unit_proof_marker.is_none(),
                "runtime120 proof requires readable SDK epoch"
            );
            (false, true, false, false, false, false, false, false)
        }
        Some(value)
            if value == std::ffi::OsStr::new("runtime120-readable16-literal-vector-proof-v1") =>
        {
            assert_eq!(
                literal_proof_marker.as_deref(),
                Some(std::ffi::OsStr::new(
                    "0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0"
                )),
                "literal Vector proof requires the exact reviewed input epoch"
            );
            assert!(
                readable_marker.is_some()
                    && proof_marker.is_none()
                    && valued_proof_marker.is_none()
                    && fold_proof_marker.is_none()
                    && field_proof_marker.is_none()
                    && tuple_proof_marker.is_none()
                    && unit_proof_marker.is_none(),
                "literal Vector proof requires readable SDK epoch"
            );
            (false, false, true, false, false, false, false, false)
        }
        Some(value)
            if value == std::ffi::OsStr::new("runtime120-readable16-valued-vector-proof-v1") =>
        {
            assert_eq!(
                valued_proof_marker.as_deref(),
                Some(std::ffi::OsStr::new(
                    "7205e89bf8c4546bc3eb44fa3070cecb6ced9dd0aeba0110ca2d26a67e99cb28"
                )),
                "valued Vector proof requires its exact reviewed owner epoch"
            );
            assert!(
                readable_marker.is_some()
                    && proof_marker.is_none()
                    && literal_proof_marker.is_none()
                    && fold_proof_marker.is_none()
                    && field_proof_marker.is_none()
                    && tuple_proof_marker.is_none()
                    && unit_proof_marker.is_none(),
                "valued Vector proof requires separate readable SDK epoch"
            );
            (false, false, false, true, false, false, false, false)
        }
        Some(value)
            if value == std::ffi::OsStr::new("runtime120-readable16-direct-fold-proof-v1") =>
        {
            assert_eq!(
                fold_proof_marker.as_deref(),
                Some(std::ffi::OsStr::new(
                    "6a8ec23ab42746e54febb8a67c54040a43aa7e37c0460f7190f0974b8bd4f7e5"
                )),
                "direct Fold proof requires its exact reviewed owner epoch"
            );
            assert!(
                readable_marker.is_some()
                    && proof_marker.is_none()
                    && literal_proof_marker.is_none()
                    && valued_proof_marker.is_none()
                    && field_proof_marker.is_none()
                    && tuple_proof_marker.is_none()
                    && unit_proof_marker.is_none(),
                "direct Fold proof requires separate readable SDK epoch"
            );
            (false, false, false, false, true, false, false, false)
        }
        Some(value) if value == std::ffi::OsStr::new("runtime120-readable16-field-proof-v1") => {
            assert_eq!(
                field_proof_marker.as_deref(),
                Some(std::ffi::OsStr::new(
                    "8e967b89cbfe4bc988e9e65bbb0e05ff92a2f5f64ba62bd9510e07dc6b075e17"
                )),
                "Field proof requires its exact reviewed owner epoch"
            );
            assert!(
                readable_marker.is_some()
                    && proof_marker.is_none()
                    && literal_proof_marker.is_none()
                    && valued_proof_marker.is_none()
                    && fold_proof_marker.is_none()
                    && tuple_proof_marker.is_none()
                    && unit_proof_marker.is_none(),
                "Field proof requires separate readable SDK epoch"
            );
            (false, false, false, false, false, true, false, false)
        }
        Some(value) if value == std::ffi::OsStr::new("runtime120-readable16-tuple-proof-v1") => {
            assert_eq!(
                tuple_proof_marker.as_deref(),
                Some(std::ffi::OsStr::new(
                    "6451982716fcee0390d2a85e69531b6c22d59a4b3e8c9cd0fa374988415c5c5c"
                )),
                "Tuple proof requires its exact reviewed owner epoch"
            );
            assert!(
                readable_marker.is_some()
                    && proof_marker.is_none()
                    && literal_proof_marker.is_none()
                    && valued_proof_marker.is_none()
                    && fold_proof_marker.is_none()
                    && field_proof_marker.is_none()
                    && unit_proof_marker.is_none(),
                "Tuple proof requires separate readable SDK epoch"
            );
            (false, false, false, false, false, false, true, false)
        }
        Some(value) if value == std::ffi::OsStr::new("runtime120-readable16-unit-proof-v1") => {
            assert_eq!(
                unit_proof_marker.as_deref(),
                Some(std::ffi::OsStr::new(
                    "a1987035c698f56a0b4235911d0f182b385ddb8ea8002f758ffe51ccd56b41ac"
                )),
                "Unit proof requires its exact reviewed owner epoch"
            );
            assert!(
                readable_marker.is_some()
                    && proof_marker.is_none()
                    && literal_proof_marker.is_none()
                    && valued_proof_marker.is_none()
                    && fold_proof_marker.is_none()
                    && field_proof_marker.is_none()
                    && tuple_proof_marker.is_none(),
                "Unit proof requires separate readable SDK epoch"
            );
            (false, false, false, false, false, false, false, true)
        }
        _ => panic!("unknown/empty/nonUnicode readable SDK profile"),
    };
    let runtime120_proof = runtime120_map_proof
        || runtime120_literal_vector_proof
        || runtime120_valued_vector_proof
        || runtime120_direct_fold_proof
        || runtime120_field_proof
        || runtime120_tuple_proof
        || runtime120_unit_proof;
    assert!(
        (runtime120_map_proof || proof_marker.is_none())
            && (runtime120_literal_vector_proof || literal_proof_marker.is_none())
            && (runtime120_valued_vector_proof || valued_proof_marker.is_none())
            && (runtime120_direct_fold_proof || fold_proof_marker.is_none())
            && (runtime120_field_proof || field_proof_marker.is_none())
            && (runtime120_tuple_proof || tuple_proof_marker.is_none())
            && (runtime120_unit_proof || unit_proof_marker.is_none()),
        "proof epoch requires runtime120 proof profile"
    );
    for name in RUNTIME120_MAP_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        if !runtime120_map_proof {
            assert!(
                std::env::var_os(name).is_none(),
                "Map proof grant requires distinct runtime120 proof profile"
            );
        }
    }
    if runtime120_map_proof {
        assert!(
            std::env::var_os(RUNTIME120_MAP_PROOF_LOCATORS[4]).is_none(),
            "Map proof child token must be consumed before Cargo build"
        );
    }
    for name in RUNTIME120_LITERAL_VECTOR_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        if !runtime120_literal_vector_proof {
            assert!(
                std::env::var_os(name).is_none(),
                "literal Vector proof grant requires distinct runtime120 proof profile"
            );
        }
    }
    if runtime120_literal_vector_proof {
        assert!(
            std::env::var_os(RUNTIME120_LITERAL_VECTOR_PROOF_LOCATORS[4]).is_none(),
            "literal Vector proof child token must be consumed before Cargo build"
        );
    }
    for name in RUNTIME120_VALUED_VECTOR_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        if !runtime120_valued_vector_proof {
            assert!(
                std::env::var_os(name).is_none(),
                "valued Vector proof grant requires distinct runtime120 proof profile"
            );
        }
    }
    if runtime120_valued_vector_proof {
        assert!(
            std::env::var_os(RUNTIME120_VALUED_VECTOR_PROOF_LOCATORS[4]).is_none(),
            "valued Vector proof child token must be consumed before Cargo build"
        );
    }
    for name in RUNTIME120_DIRECT_FOLD_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        if !runtime120_direct_fold_proof {
            assert!(
                std::env::var_os(name).is_none(),
                "direct Fold proof grant requires distinct runtime120 proof profile"
            );
        }
    }
    if runtime120_direct_fold_proof {
        assert!(
            std::env::var_os(RUNTIME120_DIRECT_FOLD_PROOF_LOCATORS[4]).is_none(),
            "direct Fold proof child token must be consumed before Cargo build"
        );
        assert!(
            RUNTIME120_DIRECT_FOLD_PROOF_LOCATORS[..4]
                .iter()
                .all(|name| std::env::var_os(name).is_some()),
            "distinct signed direct Fold proof grant required before runner build"
        );
    }
    for name in RUNTIME120_FIELD_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        if !runtime120_field_proof {
            assert!(
                std::env::var_os(name).is_none(),
                "Field proof grant requires distinct runtime120 proof profile"
            );
        }
    }
    if runtime120_field_proof {
        assert!(
            std::env::var_os(RUNTIME120_FIELD_PROOF_LOCATORS[4]).is_none(),
            "Field proof child token must be consumed before Cargo build"
        );
        assert!(
            RUNTIME120_FIELD_PROOF_LOCATORS[..4]
                .iter()
                .all(|name| std::env::var_os(name).is_some()),
            "distinct signed Field proof grant required before runner build"
        );
    }
    for name in RUNTIME120_TUPLE_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        if !runtime120_tuple_proof {
            assert!(
                std::env::var_os(name).is_none(),
                "Tuple proof grant requires distinct runtime120 proof profile"
            );
        }
    }
    if runtime120_tuple_proof {
        assert!(
            std::env::var_os(RUNTIME120_TUPLE_PROOF_LOCATORS[4]).is_none(),
            "Tuple proof child token must be consumed before Cargo build"
        );
        assert!(
            RUNTIME120_TUPLE_PROOF_LOCATORS[..4]
                .iter()
                .all(|name| std::env::var_os(name).is_some()),
            "distinct signed Tuple proof grant required before runner build"
        );
    }
    for name in RUNTIME120_UNIT_PROOF_LOCATORS {
        println!("cargo::rerun-if-env-changed={name}");
        if !runtime120_unit_proof {
            assert!(
                std::env::var_os(name).is_none(),
                "Unit proof grant requires distinct runtime120 proof profile"
            );
        }
    }
    if runtime120_unit_proof {
        assert!(
            std::env::var_os(RUNTIME120_UNIT_PROOF_LOCATORS[4]).is_none(),
            "Unit proof child token must be consumed before Cargo build"
        );
        assert!(
            RUNTIME120_UNIT_PROOF_LOCATORS[..4]
                .iter()
                .all(|name| std::env::var_os(name).is_some()),
            "distinct signed Unit proof grant required before runner build"
        );
    }
    let Some(marker) = std::env::var_os("COMPACT_EXTENDED_API_SOURCE_EPOCH") else {
        assert!(
            readable_marker.is_none() && profile_marker.is_none(),
            "readable SDK epoch requires retained extended source epoch"
        );
        return; // Feature availability alone preserves historical selection, including --all-features.
    };
    let readable = readable_marker.is_some();
    assert!(
        if readable {
            std::env::var_os("CARGO_FEATURE_EXTENDED_READABLE_API").is_some()
        } else {
            std::env::var_os("CARGO_FEATURE_EXTENDED_CURRENT_API").is_some()
        },
        "extended epoch requires corresponding explicit SDK feature"
    );
    let root = PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").unwrap())
        .join("../..")
        .canonicalize()
        .unwrap();
    let table_parts = Path::new(
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/sources.json",
    )
    .components()
    .collect::<Vec<_>>();
    let mut table = root.clone();
    for (index, part) in table_parts.iter().enumerate() {
        match part {
            Component::Normal(value) => table.push(value),
            _ => panic!("extended table escaped source"),
        }
        let kind = std::fs::symlink_metadata(&table)
            .expect("physical extended table")
            .file_type();
        assert!(
            if index + 1 == table_parts.len() {
                kind.is_file()
            } else {
                kind.is_dir()
            },
            "aliased or special extended table"
        );
    }
    println!("cargo::rerun-if-changed={}", table.display());
    let bytes = std::fs::read(&table).expect("final68 extended input table required");
    let expected = digest(&bytes);
    assert_eq!(
        marker.as_os_str(),
        std::ffi::OsStr::new(&expected),
        "unknown/empty/nonUnicode extended source epoch"
    );
    let value: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(value["schema"], "finite-current-extended-api-sources/v1");
    let entries = value["entries"].as_array().expect("extended entries");
    let groups = value["goldens"].as_array().expect("extended golden groups");
    assert_eq!(entries.len(), 68, "final complete68 source cohort required");
    assert_eq!(
        groups.len(),
        20,
        "final16later+4nested golden groups required"
    );
    let mut inputs = BTreeMap::new();
    let mut declarations = BTreeMap::new();
    let mut current_names = std::collections::BTreeSet::new();
    for row in entries {
        bind(&root, &row["original"], &mut inputs);
        bind(&root, &row["current"], &mut inputs);
        let original = row["original"]["path"].as_str().unwrap();
        let current = row["current"]["path"].as_str().unwrap();
        assert_eq!(
            Path::new(original).file_name(),
            Path::new(current).file_name(),
            "extended canonical basename changed"
        );
        assert!(
            declarations.insert(original, current).is_none() && current_names.insert(current),
            "duplicate extended source"
        );
    }
    let mut golden_names = std::collections::BTreeSet::new();
    for group in groups {
        let original = group["originalSource"]["path"].as_str().unwrap();
        let current = group["currentSource"]["path"].as_str().unwrap();
        assert_eq!(
            declarations.get(original).copied(),
            Some(current),
            "golden/source cohort differs"
        );
        assert!(
            golden_names.insert(current),
            "duplicate current golden group"
        );
        bind(&root, &group["originalSource"], &mut inputs);
        bind(&root, &group["currentSource"], &mut inputs);
        if let Some(raw) = group.get("rawRust") {
            assert_eq!(
                Path::new(raw["path"].as_str().expect("current raw Rust path")).file_name(),
                Some(std::ffi::OsStr::new("lib.raw.rs"))
            );
            bind(&root, raw, &mut inputs);
        }
        for pair in group["artifacts"]
            .as_array()
            .expect("complete golden assets")
        {
            bind(&root, &pair["original"], &mut inputs);
            bind(&root, &pair["current"], &mut inputs);
        }
    }
    // Every fixed executable SDK/IR/Program include must be authenticated by the final table.
    for name in [
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-1.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-2.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-3.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-4.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-1.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-2.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-3.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-4.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-1.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-2.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-3.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-4.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-1.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-2.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-3.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-4.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-5.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-6.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-7.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-1.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-2.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-3.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-4.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-5.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-6.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-7.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-1.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-10.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-11.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-12.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-13.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-14.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-2.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-3.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-4.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-5.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-6.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-7.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-8.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-9.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-1.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-10.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-11.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-12.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-2.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-3.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-4.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-5.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-6.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-7.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-8.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-9.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/source-ir.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/checked-programs/program-0.json",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/lib.raw.rs",
        "tools/compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/source-ir.json",
    ] {
        assert!(
            inputs.contains_key(name),
            "fixed extended asset absent from table: {name}"
        );
    }
    const READABLE_PATH: &str = "tools/compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/sources.json";
    const READABLE_SHA: &str = "58a875e7345bcf995ce42365523e3c7c9c7dcda85765849e60421142edd07a99";
    const READABLE_OWNERS: &[&str] = &[
        "constant-valued-vector-indices-source",
        "constant-vector-projection-source",
        "direct-fold-captured-source",
        "direct-fold-counter-capture-source",
        "direct-fold-counter-local-capture-source",
        "direct-fold-effectful-reducer-source",
        "direct-fold-empty-ordered-source",
        "direct-fold-inline-branch-source",
        "direct-fold-inline-effectful-source",
        "direct-fold-multiple-inputs-source",
        "direct-fold-single-source",
        "direct-fold-witness-reducer-source",
        "field-return-wrappers-source",
        "map-size-expression-source",
        "tuple-return-wrappers-source",
        "unit-mutation-initializers-source",
    ];
    fn pr831_runtime(
        root: &Path,
        historical: &serde_json::Value,
        inputs: &mut BTreeMap<String, PathBuf>,
    ) -> BTreeMap<String, serde_json::Value> {
        let (inspected, raw_inputs) = inspect_current_raw_authority(root);
        inputs.extend(raw_inputs);
        let authority = &inspected["table"];
        let old_rows = historical["runtime"]
            .as_array()
            .expect("historical runtime836");
        let current_rows = authority["familySDK"]["sharedMetadata"]["runtimePins"]
            .as_array()
            .expect("current runtime118");
        let old = old_rows
            .iter()
            .map(|pin| (pin["path"].as_str().unwrap(), pin))
            .collect::<BTreeMap<_, _>>();
        let current = current_rows
            .iter()
            .map(|pin| (pin["path"].as_str().unwrap().to_owned(), pin.clone()))
            .collect::<BTreeMap<_, _>>();
        assert_eq!(
            (old_rows.len(), old.len(), current_rows.len(), current.len()),
            (836, 836, 118, 118)
        );
        let changed = current
            .iter()
            .filter_map(|(name, pin)| {
                let previous = old
                    .get(name.as_str())
                    .expect("current runtime outside historical836");
                (*previous != pin).then_some(name.as_str())
            })
            .collect::<std::collections::BTreeSet<_>>();
        assert_eq!(
            changed,
            std::collections::BTreeSet::from([
                "runtime-rs/Cargo.toml",
                "runtime-rs/compatibility.json",
                "runtime-rs/src/secp256r1_recovery.rs",
            ]),
            "only exact three pr831 runtime successors permitted"
        );
        current
    }
    fn runtime120_proof_runtime(
        root: &Path,
        historical: &serde_json::Value,
        inputs: &mut BTreeMap<String, PathBuf>,
    ) -> BTreeMap<String, serde_json::Value> {
        // Bind the reviewed source view, not an environment-supplied pin table.
        const VIEW: &str =
            "tools/compact-rust-backend/tests/current-readable-raw-v3/runtime-view.json";
        const CANDIDATE: &str =
            "tools/compact-rust-backend/tests/current-readable-raw-v3/source-candidate.json";
        let view_pin = serde_json::json!({"path":VIEW,"bytes":2667,"sha256":"f867eccf1db577bd753670267a8f2586f0ccf8ef71d3bcfef014ac06ca4dcbfa","mode":"100644"});
        bind(root, &view_pin, inputs);
        let view: serde_json::Value =
            serde_json::from_slice(&std::fs::read(root.join(VIEW)).unwrap()).unwrap();
        assert_eq!(
            view["schema"],
            "compact-current-readable-raw-runtime-projected-view/v1"
        );
        assert_eq!(view["status"], "UNARMED_DATA_REVIEWED");
        assert_eq!(view["qualified"], false);
        assert_eq!(view["proofExecuted"], false);
        assert_eq!(view["sourceCandidate"]["path"], CANDIDATE);
        bind(root, &view["sourceCandidate"], inputs);
        bind(root, &view["runtimeData"], inputs);
        let data: serde_json::Value = serde_json::from_slice(
            &std::fs::read(root.join(view["runtimeData"]["path"].as_str().unwrap())).unwrap(),
        )
        .unwrap();
        assert_eq!(data["runtimeSourceCandidate"], view["sourceCandidate"]);
        let candidate: serde_json::Value =
            serde_json::from_slice(&std::fs::read(root.join(CANDIDATE)).unwrap()).unwrap();
        assert_eq!(
            candidate["schema"],
            "compact-current-readable-raw-runtime-source-candidate/v1"
        );
        assert_eq!(candidate["status"], "SOURCE_ONLY_UNQUALIFIED");
        assert_eq!(candidate["predecessor"], view["predecessor"]);
        // Read the old 118 pins as sealed data. Calling its old live selector
        // here would (correctly) refuse the two changed runtime120 files.
        bind(root, &view["predecessor"], inputs);
        let predecessor: serde_json::Value = serde_json::from_slice(
            &std::fs::read(root.join(view["predecessor"]["path"].as_str().unwrap())).unwrap(),
        )
        .unwrap();
        assert_eq!(predecessor["schema"], "current-readable-raw-byte-reuse/v2");
        bind(root, &predecessor["baseTable"], inputs);
        let base: serde_json::Value = serde_json::from_slice(
            &std::fs::read(root.join(predecessor["baseTable"]["path"].as_str().unwrap())).unwrap(),
        )
        .unwrap();
        let previous_rows = base["familySDK"]["sharedMetadata"]["runtimePins"]
            .as_array()
            .expect("historical PR831 runtime pins");
        let previous = previous_rows
            .iter()
            .map(|pin| (pin["path"].as_str().unwrap().to_owned(), pin.clone()))
            .collect::<BTreeMap<_, _>>();
        assert_eq!((previous_rows.len(), previous.len()), (118, 118));
        assert_eq!(candidate["runtimeSourceCount"], 120);
        assert_eq!(candidate["contextSourceCount"], 189);
        assert_eq!(
            candidate["addedRuntimePaths"],
            serde_json::json!([
                "runtime-rs/src/recording/external_call.rs",
                "runtime-rs/src/transaction/external_call.rs"
            ])
        );
        assert_eq!(
            candidate["changedRuntimePaths"],
            serde_json::json!([
                "runtime-rs/src/recording.rs",
                "runtime-rs/src/transaction.rs"
            ])
        );
        let old = historical["runtime"]
            .as_array()
            .unwrap()
            .iter()
            .map(|pin| (pin["path"].as_str().unwrap().to_owned(), pin))
            .collect::<BTreeMap<_, _>>();
        assert_eq!(old.len(), 836);
        let rows = candidate["runtimePins"]
            .as_array()
            .expect("runtime120 pins");
        let current = rows
            .iter()
            .map(|pin| (pin["path"].as_str().unwrap().to_owned(), pin.clone()))
            .collect::<BTreeMap<_, _>>();
        assert_eq!((rows.len(), current.len(), previous.len()), (120, 120, 118));
        let added = current
            .keys()
            .filter(|name| !previous.contains_key(*name))
            .map(String::as_str)
            .collect::<std::collections::BTreeSet<_>>();
        assert_eq!(
            added,
            std::collections::BTreeSet::from([
                "runtime-rs/src/recording/external_call.rs",
                "runtime-rs/src/transaction/external_call.rs"
            ])
        );
        let changed = current
            .iter()
            .filter_map(|(name, pin)| (previous.get(name) != Some(pin)).then_some(name.as_str()))
            .filter(|name| !added.contains(name))
            .collect::<std::collections::BTreeSet<_>>();
        assert_eq!(
            changed,
            std::collections::BTreeSet::from([
                "runtime-rs/src/recording.rs",
                "runtime-rs/src/transaction.rs"
            ])
        );
        assert!(
            current
                .keys()
                .all(|name| old.contains_key(name) || added.contains(name.as_str()))
        );
        let mut projection = old
            .iter()
            .map(|(name, pin)| (name.clone(), (*pin).clone()))
            .collect::<BTreeMap<_, _>>();
        projection.extend(current.clone());
        assert_eq!(projection.len(), 838);
        let sorted = projection.values().collect::<Vec<_>>();
        assert_eq!(
            digest(&serde_json::to_vec(&sorted).unwrap()),
            "0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0"
        );
        for name in &added {
            bind(root, &current[*name], inputs);
        }
        current
    }
    let mut profile_authority = None;
    let mut profile_signature = None;
    let mut readable_table = None;
    if readable {
        assert_eq!(
            expected, "50e486a07fbd0a05a361fddbf7212cda1e352b2046824ec36b65cdda64fd30e4",
            "retained extended source table changed"
        );
        let readable_path = root.join(READABLE_PATH);
        let readable_bytes = std::fs::read(&readable_path).expect("readable SDK selection table");
        assert_eq!(
            digest(&readable_bytes),
            READABLE_SHA,
            "readable SDK table changed"
        );
        assert_eq!(
            readable_marker.as_deref(),
            Some(std::ffi::OsStr::new(READABLE_SHA)),
            "unknown/empty/nonUnicode readable SDK epoch"
        );
        let value: serde_json::Value = serde_json::from_slice(&readable_bytes).unwrap();
        assert_eq!(value["schema"], "finite-readable-extended-sdk/v1");
        assert_eq!(
            value["oldTable"]["path"],
            "tools/compact-rust-backend/tests/strict-field-successors/api-followup/sources.json"
        );
        assert_eq!(value["oldTable"]["sha256"], expected);
        bind(&root, &value["oldTable"], &mut inputs);
        // The table itself is a fixed authenticated input, not an environment path override.
        bind(
            &root,
            &serde_json::json!({"path": READABLE_PATH, "bytes": readable_bytes.len(), "sha256": READABLE_SHA, "mode":"100644"}),
            &mut inputs,
        );
        let selected = value["entries"].as_array().expect("readable SDK entries");
        assert_eq!(
            selected.len(),
            16,
            "complete readable16 SDK cohort required"
        );
        let names = selected
            .iter()
            .map(|r| r["owner"].as_str().expect("readable owner"))
            .collect::<Vec<_>>();
        assert_eq!(
            names, READABLE_OWNERS,
            "fixed readable SDK owner membership differs"
        );
        for row in selected {
            let group = groups
                .iter()
                .find(|g| g["currentSource"] == row["currentSource"])
                .expect("readable SDK source outside old cohort");
            assert_eq!(group["originalSource"], row["originalSource"]);
            assert_eq!(
                row["captureSource"]["sha256"],
                row["currentSource"]["sha256"]
            );
            bind(&root, &row["originalSource"], &mut inputs);
            bind(&root, &row["currentSource"], &mut inputs);
            let artifacts = row["artifacts"]
                .as_array()
                .expect("readable golden artifacts");
            assert_eq!(
                artifacts.len(),
                group["artifacts"].as_array().unwrap().len()
            );
            let mut members = std::collections::BTreeSet::new();
            for pair in artifacts {
                let old = &pair["original"];
                assert!(
                    group["artifacts"]
                        .as_array()
                        .unwrap()
                        .iter()
                        .any(|p| p["current"] == *old),
                    "readable companion outside old cohort"
                );
                let name = old["path"].as_str().unwrap();
                assert!(members.insert(name), "duplicate readable artifact");
                let new = &pair["readable"];
                let relative = Path::new(new["path"].as_str().unwrap())
                    .strip_prefix(row["root"].as_str().unwrap())
                    .expect("readable artifact root");
                let old_root =
                    Path::new(group["artifacts"][0]["current"]["path"].as_str().unwrap())
                        .parent()
                        .unwrap();
                assert_eq!(relative, Path::new(name).strip_prefix(old_root).unwrap());
                let changed = relative == Path::new("lib.raw.rs");
                assert_eq!(pair["changed"], changed);
                if !changed {
                    for key in ["bytes", "sha256", "mode"] {
                        assert_eq!(new[key], old[key], "nonRust readable golden changed");
                    }
                }
                bind(&root, old, &mut inputs);
                bind(&root, new, &mut inputs);
            }
            bind(&root, &row["sdkManifest"], &mut inputs);
            bind(&root, &row["sdkLibrary"], &mut inputs);
        }
        let previous_runtime = pr831.then(|| pr831_runtime(&root, &value, &mut inputs));
        let current_runtime = if runtime120_proof {
            Some(runtime120_proof_runtime(&root, &value, &mut inputs))
        } else {
            previous_runtime
        };
        for key in ["runtime", "provenance"] {
            for pin in value[key].as_array().expect("complete readable input pins") {
                let name = pin["path"].as_str().expect("readable runtime path");
                let selected = if key == "runtime"
                    && runtime120_proof
                    && current_runtime.as_ref().unwrap().contains_key(name)
                {
                    current_runtime.as_ref().unwrap().get(name).unwrap()
                } else if key == "runtime"
                    && pr831
                    && matches!(
                        name,
                        "runtime-rs/Cargo.toml"
                            | "runtime-rs/compatibility.json"
                            | "runtime-rs/src/secp256r1_recovery.rs"
                    )
                {
                    current_runtime
                        .as_ref()
                        .unwrap()
                        .get(name)
                        .expect("fixed runtime successor")
                } else {
                    pin
                };
                bind(&root, selected, &mut inputs);
            }
        }
        if pr831 {
            profile_authority = Some(
                root.join("tools/compact-rust-backend/tests/current-readable-raw-v2/manifest.json"),
            );
            println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_PROFILE=pr831-cohort-v1");
            println!(
                "cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_AUTHORITY=9786b595e1372e9606d3febfb044c1a5626785842ba212e201199ce49a42662b"
            );
            println!("cargo::rustc-cfg=compact_extended_pr831_readable_api");
        }
        if runtime120_proof {
            const AUTHORITY: &str = "tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json";
            const SIGNATURE: &str = "tools/compact-rust-backend/tests/current-readable-sdk-runtime120/output-authority.json.asc";
            let subject_pin = serde_json::json!({"path":AUTHORITY,"bytes":3803,"sha256":"cea3c87cc9f04ca0b7771560fcd9876f9f964cfad925970a19f55ed4e33f7e3d","mode":"100644"});
            let signature_pin = serde_json::json!({"path":SIGNATURE,"bytes":870,"sha256":"054dd939bf65c2c4f32a3408cc11f0ea3ef194b352db46f232bfd86781c4c9cb","mode":"100644"});
            bind(&root, &subject_pin, &mut inputs);
            bind(&root, &signature_pin, &mut inputs);
            let subject: serde_json::Value =
                serde_json::from_slice(&std::fs::read(root.join(AUTHORITY)).unwrap()).unwrap();
            assert_eq!(
                subject["schema"],
                "compact-readable-sdk-runtime120-output-authority/v1"
            );
            assert_eq!(
                subject["grant"],
                "READABLE16_ORIGINAL_GOLDEN_EXPECTATIONS_ONLY"
            );
            assert_eq!(subject["counts"]["runtimeSources"], 120);
            assert_eq!(subject["counts"]["originalGoldens"], 108);
            assert_eq!(
                subject["auditedGoldenAggregateSHA256"],
                "1be6d0e850910a9e03e31f6de881c3e0273ca8fe7c551a4a05768717c9078d98"
            );
            assert_eq!(subject["proofExecuted"], false);
            assert_eq!(
                subject["sourceView"]["sha256"],
                "f867eccf1db577bd753670267a8f2586f0ccf8ef71d3bcfef014ac06ca4dcbfa"
            );
            profile_authority = Some(root.join(AUTHORITY));
            profile_signature = Some(root.join(SIGNATURE));
            println!(
                "cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_PROFILE={}",
                if runtime120_literal_vector_proof {
                    "runtime120-readable16-literal-vector-proof-v1"
                } else if runtime120_valued_vector_proof {
                    "runtime120-readable16-valued-vector-proof-v1"
                } else if runtime120_direct_fold_proof {
                    "runtime120-readable16-direct-fold-proof-v1"
                } else if runtime120_field_proof {
                    "runtime120-readable16-field-proof-v1"
                } else if runtime120_tuple_proof {
                    "runtime120-readable16-tuple-proof-v1"
                } else if runtime120_unit_proof {
                    "runtime120-readable16-unit-proof-v1"
                } else {
                    "runtime120-readable16-proof-v1"
                }
            );
            println!(
                "cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_AUTHORITY=cea3c87cc9f04ca0b7771560fcd9876f9f964cfad925970a19f55ed4e33f7e3d"
            );
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_READABLE_COMPILED_PROOF_EPOCH={}",
                if runtime120_valued_vector_proof {
                    "7205e89bf8c4546bc3eb44fa3070cecb6ced9dd0aeba0110ca2d26a67e99cb28"
                } else if runtime120_direct_fold_proof {
                    "6a8ec23ab42746e54febb8a67c54040a43aa7e37c0460f7190f0974b8bd4f7e5"
                } else if runtime120_field_proof {
                    "8e967b89cbfe4bc988e9e65bbb0e05ff92a2f5f64ba62bd9510e07dc6b075e17"
                } else if runtime120_tuple_proof {
                    "6451982716fcee0390d2a85e69531b6c22d59a4b3e8c9cd0fa374988415c5c5c"
                } else if runtime120_unit_proof {
                    "a1987035c698f56a0b4235911d0f182b385ddb8ea8002f758ffe51ccd56b41ac"
                } else {
                    "0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0"
                }
            );
            if runtime120_map_proof {
                println!("cargo::rustc-cfg=compact_extended_runtime120_proof_api");
            } else if runtime120_literal_vector_proof {
                println!("cargo::rustc-cfg=compact_extended_runtime120_literal_vector_proof_api");
            } else if runtime120_valued_vector_proof {
                println!("cargo::rustc-cfg=compact_extended_runtime120_valued_vector_proof_api");
            } else if runtime120_direct_fold_proof {
                println!("cargo::rustc-cfg=compact_extended_runtime120_direct_fold_proof_api");
            } else if runtime120_field_proof {
                println!("cargo::rustc-cfg=compact_extended_runtime120_field_proof_api");
            } else if runtime120_tuple_proof {
                println!("cargo::rustc-cfg=compact_extended_runtime120_tuple_proof_api");
            } else if runtime120_unit_proof {
                println!("cargo::rustc-cfg=compact_extended_runtime120_unit_proof_api");
            }
        }
        println!("cargo::rustc-env=COMPACT_EXTENDED_READABLE_COMPILED_EPOCH={READABLE_SHA}");
        readable_table = Some(readable_path);
    }
    let mut code = format!(
        "const EXTENDED_TABLE: &[u8] = include_bytes!({:?});\nconst EXTENDED_INPUTS: &[(&str, &[u8])] = &[\n",
        table
    );
    for (name, path) in &inputs {
        writeln!(&mut code, "    ({:?}, include_bytes!({:?})),", name, path).unwrap();
    }
    code.push_str("];\n");
    if let Some(path) = readable_table {
        writeln!(
            &mut code,
            "const EXTENDED_READABLE_TABLE: &[u8] = include_bytes!({path:?});"
        )
        .unwrap();
    }
    if let Some(path) = profile_authority {
        writeln!(
            &mut code,
            "const EXTENDED_READABLE_PROFILE_AUTHORITY: &[u8] = include_bytes!({path:?});"
        )
        .unwrap();
    }
    if let Some(path) = profile_signature {
        writeln!(
            &mut code,
            "const EXTENDED_READABLE_PROFILE_SIGNATURE: &[u8] = include_bytes!({path:?});"
        )
        .unwrap();
    }
    const LITERAL_GATE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_literal_vector_proof_gate.py";
    const LITERAL_CORE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py";
    // Freeze the independently reviewed physical gate and imported core.
    const LITERAL_GATE_BYTES: u64 = 16012;
    const LITERAL_GATE_SHA256: &str =
        "6a4f1a4f2adde9dee542885217918fcda688c7315e09d17d50f139baf8e10fc6";
    const LITERAL_CORE_BYTES: u64 = 18520;
    const LITERAL_CORE_SHA256: &str =
        "9e5dde16357eada1c83590e7694262ebf7bd3fdca756f7e8fc77514cf94de57f";
    let literal_proof_gate = if runtime120_literal_vector_proof {
        let gate_pin = serde_json::json!({
            "path": LITERAL_GATE, "bytes": LITERAL_GATE_BYTES, "sha256": LITERAL_GATE_SHA256, "mode": "100644"
        });
        let core_pin = serde_json::json!({
            "path": LITERAL_CORE, "bytes": LITERAL_CORE_BYTES, "sha256": LITERAL_CORE_SHA256, "mode": "100644"
        });
        bind(&root, &gate_pin, &mut inputs);
        bind(&root, &core_pin, &mut inputs);
        let core_path = root.join(LITERAL_CORE);
        let core_text = core_path
            .to_str()
            .expect("UTF-8 literal Vector proof core path");
        assert!(
            !core_text.chars().any(char::is_control),
            "control-free literal Vector proof core path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_CORE={core_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_GATE_BYTES={LITERAL_GATE_BYTES}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_GATE_SHA256={LITERAL_GATE_SHA256}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_CORE_BYTES={LITERAL_CORE_BYTES}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_CORE_SHA256={LITERAL_CORE_SHA256}"
        );
        Some(root.join(LITERAL_GATE))
    } else {
        None
    };
    const VALUED_GATE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_valued_vector_proof_gate.py";
    const VALUED_CORE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py";
    // Freeze the independently reviewed physical gate and imported core.
    const VALUED_GATE_BYTES: u64 = 16189;
    const VALUED_GATE_SHA256: &str =
        "e38dffc2d9a4e4771c56f9bfd77277e23fdf94ec2986255715aa7c6d7aad5859";
    const VALUED_CORE_BYTES: u64 = 18520;
    const VALUED_CORE_SHA256: &str =
        "9e5dde16357eada1c83590e7694262ebf7bd3fdca756f7e8fc77514cf94de57f";
    let valued_proof_gate = if runtime120_valued_vector_proof {
        let gate_pin = serde_json::json!({
            "path": VALUED_GATE, "bytes": VALUED_GATE_BYTES, "sha256": VALUED_GATE_SHA256, "mode": "100644"
        });
        let core_pin = serde_json::json!({
            "path": VALUED_CORE, "bytes": VALUED_CORE_BYTES, "sha256": VALUED_CORE_SHA256, "mode": "100644"
        });
        bind(&root, &gate_pin, &mut inputs);
        bind(&root, &core_pin, &mut inputs);
        let core_path = root.join(VALUED_CORE);
        let core_text = core_path
            .to_str()
            .expect("UTF-8 valued Vector proof core path");
        assert!(
            !core_text.chars().any(char::is_control),
            "control-free valued Vector proof core path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_CORE={core_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_GATE_BYTES={VALUED_GATE_BYTES}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_GATE_SHA256={VALUED_GATE_SHA256}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_CORE_BYTES={VALUED_CORE_BYTES}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_CORE_SHA256={VALUED_CORE_SHA256}"
        );
        Some(root.join(VALUED_GATE))
    } else {
        None
    };
    const FOLD_GATE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_direct_fold_proof_gate.py";
    const FOLD_CORE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py";
    // Freeze the independently reviewed physical gate and imported core.
    const FOLD_GATE_BYTES: u64 = 17199;
    const FOLD_GATE_SHA256: &str =
        "f5ffb7bcbf87a6a17e9d91c610b392e492aeac47195a4e8a242388667386e50f";
    const FOLD_CORE_BYTES: u64 = 18520;
    const FOLD_CORE_SHA256: &str =
        "9e5dde16357eada1c83590e7694262ebf7bd3fdca756f7e8fc77514cf94de57f";
    let fold_proof_gate = if runtime120_direct_fold_proof {
        let gate_pin = serde_json::json!({
            "path": FOLD_GATE, "bytes": FOLD_GATE_BYTES, "sha256": FOLD_GATE_SHA256, "mode": "100644"
        });
        let core_pin = serde_json::json!({
            "path": FOLD_CORE, "bytes": FOLD_CORE_BYTES, "sha256": FOLD_CORE_SHA256, "mode": "100644"
        });
        bind(&root, &gate_pin, &mut inputs);
        bind(&root, &core_pin, &mut inputs);
        let core_path = root.join(FOLD_CORE);
        let core_text = core_path
            .to_str()
            .expect("UTF-8 direct Fold proof core path");
        assert!(
            !core_text.chars().any(char::is_control),
            "control-free direct Fold proof core path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_CORE={core_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_GATE_BYTES={FOLD_GATE_BYTES}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_GATE_SHA256={FOLD_GATE_SHA256}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_CORE_BYTES={FOLD_CORE_BYTES}"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_CORE_SHA256={FOLD_CORE_SHA256}"
        );
        Some(root.join(FOLD_GATE))
    } else {
        None
    };
    const FIELD_GATE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_field_proof_gate.py";
    const FIELD_CORE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py";
    // Freeze the independently reviewed physical gate and imported core.
    const FIELD_GATE_BYTES: u64 = 18266;
    const FIELD_GATE_SHA256: &str =
        "76a9c7cfe6aa5a4640da648ffa31732f58552f6299243c0c3b5b32e44d619573";
    const FIELD_CORE_BYTES: u64 = 18520;
    const FIELD_CORE_SHA256: &str =
        "9e5dde16357eada1c83590e7694262ebf7bd3fdca756f7e8fc77514cf94de57f";
    let field_proof_gate = if runtime120_field_proof {
        let gate_pin = serde_json::json!({
            "path": FIELD_GATE, "bytes": FIELD_GATE_BYTES, "sha256": FIELD_GATE_SHA256, "mode": "100644"
        });
        let core_pin = serde_json::json!({
            "path": FIELD_CORE, "bytes": FIELD_CORE_BYTES, "sha256": FIELD_CORE_SHA256, "mode": "100644"
        });
        bind(&root, &gate_pin, &mut inputs);
        bind(&root, &core_pin, &mut inputs);
        let core_path = root.join(FIELD_CORE);
        let core_text = core_path.to_str().expect("UTF-8 Field proof core path");
        assert!(
            !core_text.chars().any(char::is_control),
            "control-free Field proof core path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_CORE={core_text}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_GATE_BYTES={FIELD_GATE_BYTES}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_GATE_SHA256={FIELD_GATE_SHA256}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_CORE_BYTES={FIELD_CORE_BYTES}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_CORE_SHA256={FIELD_CORE_SHA256}");
        Some(root.join(FIELD_GATE))
    } else {
        None
    };
    const TUPLE_GATE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_tuple_proof_gate.py";
    const TUPLE_CORE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py";
    // Freeze the independently reviewed physical gate and imported core.
    const TUPLE_GATE_BYTES: u64 = 19468;
    const TUPLE_GATE_SHA256: &str =
        "62ea5440e9042cd30126cd41b4510518795e2bf19aa260c34293aaedf195686a";
    const TUPLE_CORE_BYTES: u64 = 18520;
    const TUPLE_CORE_SHA256: &str =
        "9e5dde16357eada1c83590e7694262ebf7bd3fdca756f7e8fc77514cf94de57f";
    let tuple_proof_gate = if runtime120_tuple_proof {
        let gate_pin = serde_json::json!({
            "path": TUPLE_GATE, "bytes": TUPLE_GATE_BYTES, "sha256": TUPLE_GATE_SHA256, "mode": "100644"
        });
        let core_pin = serde_json::json!({
            "path": TUPLE_CORE, "bytes": TUPLE_CORE_BYTES, "sha256": TUPLE_CORE_SHA256, "mode": "100644"
        });
        bind(&root, &gate_pin, &mut inputs);
        bind(&root, &core_pin, &mut inputs);
        let core_path = root.join(TUPLE_CORE);
        let core_text = core_path.to_str().expect("UTF-8 Tuple proof core path");
        assert!(
            !core_text.chars().any(char::is_control),
            "control-free Tuple proof core path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_CORE={core_text}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_GATE_BYTES={TUPLE_GATE_BYTES}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_GATE_SHA256={TUPLE_GATE_SHA256}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_CORE_BYTES={TUPLE_CORE_BYTES}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_CORE_SHA256={TUPLE_CORE_SHA256}");
        Some(root.join(TUPLE_GATE))
    } else {
        None
    };
    const UNIT_GATE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_unit_proof_gate.py";
    const UNIT_CORE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_proof_grant_core.py";
    // Freeze the independently reviewed physical gate and imported core.
    const UNIT_GATE_BYTES: u64 = 19481;
    const UNIT_GATE_SHA256: &str =
        "4b641fc40ecc6b411a6f8ca14b22e5434e48993a4a2a2b004acb539724b1b83a";
    const UNIT_CORE_BYTES: u64 = 18520;
    const UNIT_CORE_SHA256: &str =
        "9e5dde16357eada1c83590e7694262ebf7bd3fdca756f7e8fc77514cf94de57f";
    let unit_proof_gate = if runtime120_unit_proof {
        let gate_pin = serde_json::json!({
            "path": UNIT_GATE, "bytes": UNIT_GATE_BYTES, "sha256": UNIT_GATE_SHA256, "mode": "100644"
        });
        let core_pin = serde_json::json!({
            "path": UNIT_CORE, "bytes": UNIT_CORE_BYTES, "sha256": UNIT_CORE_SHA256, "mode": "100644"
        });
        bind(&root, &gate_pin, &mut inputs);
        bind(&root, &core_pin, &mut inputs);
        let core_path = root.join(UNIT_CORE);
        let core_text = core_path.to_str().expect("UTF-8 Unit proof core path");
        assert!(
            !core_text.chars().any(char::is_control),
            "control-free Unit proof core path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_CORE={core_text}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_GATE_BYTES={UNIT_GATE_BYTES}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_GATE_SHA256={UNIT_GATE_SHA256}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_CORE_BYTES={UNIT_CORE_BYTES}");
        println!("cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_CORE_SHA256={UNIT_CORE_SHA256}");
        Some(root.join(UNIT_GATE))
    } else {
        None
    };
    const MAP_PROOF_GATE: &str =
        "tools/compact-rust-backend/current_readable_sdk_runtime120_map_proof_gate.py";
    const MAP_PROOF_GATE_BYTES: u64 = 31211;
    const MAP_PROOF_GATE_SHA256: &str =
        "597e07c89591149c29837b156be255e7ba764e311c1f4a6c9396a9dcd8db13fc";
    let proof_gate = if runtime120_map_proof {
        // Bind the physical proof verifier before recording build dependencies.
        let gate_pin = serde_json::json!({
            "path": MAP_PROOF_GATE, "bytes": MAP_PROOF_GATE_BYTES,
            "sha256": MAP_PROOF_GATE_SHA256, "mode": "100644"
        });
        bind(&root, &gate_pin, &mut inputs);
        Some(root.join(MAP_PROOF_GATE))
    } else {
        None
    };
    std::fs::write(&output, code).unwrap();
    std::fs::write(
        out.join("current-extended-dependency-inputs.json"),
        serde_json::to_vec_pretty(&inputs.keys().collect::<Vec<_>>()).unwrap(),
    )
    .unwrap();
    if let Some(gate_path) = proof_gate {
        // The proof-only gate validates the separate Root-signed authority and
        // GO, clean-head preflight, persistent claim, and consumed child token.
        // Rehash its reviewed physical bytes after binding and before admission.
        assert!(
            std::fs::symlink_metadata(&gate_path)
                .expect("live Map proof gate metadata")
                .file_type()
                .is_file(),
            "live Map proof gate must be physical"
        );
        let live_gate = std::fs::read(&gate_path).expect("live Map proof gate bytes");
        assert_eq!(
            live_gate.len() as u64,
            MAP_PROOF_GATE_BYTES,
            "live Map proof gate length changed"
        );
        assert_eq!(
            digest(&live_gate),
            MAP_PROOF_GATE_SHA256,
            "live Map proof gate bytes changed"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_MAP_PROOF_GATE_BYTES={MAP_PROOF_GATE_BYTES}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_MAP_PROOF_GATE_SHA256={MAP_PROOF_GATE_SHA256}"
        );
        let locators = RUNTIME120_MAP_PROOF_LOCATORS[..4]
            .iter()
            .map(|name| {
                let value =
                    std::env::var_os(name).expect("signed Map proof grant locator required");
                assert!(
                    Path::new(&value).is_absolute(),
                    "absolute Map proof grant locator required"
                );
                value
            })
            .collect::<Vec<_>>();
        let admitted = std::process::Command::new("python3")
            .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
            .arg(&gate_path)
            .arg("verify-build-grant")
            .arg("--authority")
            .arg(&locators[0])
            .arg("--preflight")
            .arg(&locators[1])
            .arg("--go")
            .arg(&locators[2])
            .arg("--claim")
            .arg(&locators[3])
            .current_dir(&root)
            .output()
            .expect("signed Map proof build admission must execute");
        assert!(
            admitted.status.success()
                && admitted.stdout.len() <= 4096
                && admitted.stderr.len() <= 4096,
            "signed Map proof build admission refused: {}",
            String::from_utf8_lossy(&admitted.stderr)
        );
        let admission: serde_json::Value = serde_json::from_slice(&admitted.stdout)
            .expect("signed Map proof build admission JSON");
        let exact_fields = std::collections::BTreeSet::from([
            "schema",
            "status",
            "sourceHead",
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
            "proofExecutionGranted",
            "proofExecuted",
        ]);
        assert_eq!(
            admission
                .as_object()
                .expect("Map proof build admission object")
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            exact_fields,
            "Map proof build admission fields differ"
        );
        assert_eq!(
            admission["schema"],
            "compact-runtime120-map-size-build-admission/v1"
        );
        assert_eq!(admission["status"], "SIGNED_CLAIMED_BUILD_ADMITTED");
        assert_eq!(admission["proofExecutionGranted"], true);
        assert_eq!(admission["proofExecuted"], false);
        for key in [
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
        ] {
            let value = admission[key].as_str().expect("Map proof admission SHA256");
            assert!(
                value.len() == 64
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase()),
                "Map proof admission digest differs"
            );
        }
        let head = std::process::Command::new("git")
            .args(["rev-parse", "HEAD"])
            .current_dir(&root)
            .output()
            .expect("Map proof build source head must resolve");
        assert!(head.status.success(), "Map proof build source head differs");
        assert_eq!(
            admission["sourceHead"].as_str(),
            Some(String::from_utf8_lossy(&head.stdout).trim()),
            "Map proof build admission source head differs"
        );
        let gate_text = gate_path.to_str().expect("UTF-8 Map proof gate path");
        assert!(
            !gate_text.chars().any(char::is_control),
            "control-free Map proof gate path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_MAP_PROOF_GATE={gate_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_MAP_PROOF_SOURCE_HEAD={}",
            admission["sourceHead"].as_str().unwrap()
        );
        for (name, key) in [
            ("AUTHORITY_SHA256", "authoritySHA256"),
            ("PREFLIGHT_SHA256", "preflightSHA256"),
            ("GO_SHA256", "goSHA256"),
            ("CLAIM_SHA256", "claimSHA256"),
        ] {
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_MAP_PROOF_{name}={}",
                admission[key].as_str().unwrap()
            );
        }
        // The admission authenticates the external authority. Rehash the same
        // bytes before compiling its exact generated root into the runner.
        let authority_bytes = std::fs::read(&locators[0]).expect("Map proof authority bytes");
        assert_eq!(
            digest(&authority_bytes),
            admission["authoritySHA256"].as_str().unwrap(),
            "Map proof authority changed after admission"
        );
        let authority: serde_json::Value =
            serde_json::from_slice(&authority_bytes).expect("Map proof authority JSON");
        let expected_output = authority["output"]
            .as_str()
            .expect("signed Map proof output path");
        assert!(
            Path::new(expected_output).is_absolute()
                && !expected_output.chars().any(char::is_control),
            "absolute control-free Map proof output required"
        );
        let generated = Path::new(expected_output).join("generated");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_MAP_PROOF_GENERATED={}",
            generated.display()
        );
    }
    if let Some(gate_path) = literal_proof_gate {
        let core_path = root.join(LITERAL_CORE);
        for (path, bytes, sha) in [
            (&gate_path, LITERAL_GATE_BYTES, LITERAL_GATE_SHA256),
            (&core_path, LITERAL_CORE_BYTES, LITERAL_CORE_SHA256),
        ] {
            assert!(
                std::fs::symlink_metadata(path)
                    .expect("live literal Vector proof source metadata")
                    .file_type()
                    .is_file(),
                "live literal Vector proof source must be physical"
            );
            let body = std::fs::read(path).expect("live literal Vector proof source bytes");
            assert_eq!(
                body.len() as u64,
                bytes,
                "literal Vector proof source length changed"
            );
            assert_eq!(
                digest(&body),
                sha,
                "literal Vector proof source bytes changed"
            );
        }
        let locators = RUNTIME120_LITERAL_VECTOR_PROOF_LOCATORS[..4]
            .iter()
            .map(|name| {
                let value = std::env::var_os(name)
                    .expect("signed literal Vector proof grant locator required");
                assert!(
                    Path::new(&value).is_absolute(),
                    "absolute literal Vector proof grant locator required"
                );
                value
            })
            .collect::<Vec<_>>();
        let admitted = std::process::Command::new("python3")
            .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
            .arg(&gate_path)
            .arg("verify-build-grant")
            .arg("--authority")
            .arg(&locators[0])
            .arg("--preflight")
            .arg(&locators[1])
            .arg("--go")
            .arg(&locators[2])
            .arg("--claim")
            .arg(&locators[3])
            .current_dir(&root)
            .output()
            .expect("signed literal Vector proof build admission must execute");
        assert!(
            admitted.status.success()
                && admitted.stdout.len() <= 4096
                && admitted.stderr.len() <= 4096,
            "signed literal Vector proof build admission refused: {}",
            String::from_utf8_lossy(&admitted.stderr)
        );
        let admission: serde_json::Value = serde_json::from_slice(&admitted.stdout)
            .expect("signed literal Vector proof build admission JSON");
        let exact_fields = std::collections::BTreeSet::from([
            "schema",
            "status",
            "sourceHead",
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
            "proofExecutionGranted",
            "proofExecuted",
        ]);
        assert_eq!(
            admission
                .as_object()
                .expect("literal Vector proof build admission object")
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            exact_fields,
            "literal Vector proof build admission fields differ"
        );
        assert_eq!(
            admission["schema"],
            "compact-runtime120-literal-vector-build-admission/v1"
        );
        assert_eq!(admission["status"], "SIGNED_CLAIMED_BUILD_ADMITTED");
        assert_eq!(admission["proofExecutionGranted"], true);
        assert_eq!(admission["proofExecuted"], false);
        for key in [
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
        ] {
            let value = admission[key]
                .as_str()
                .expect("literal Vector proof admission SHA256");
            assert!(
                value.len() == 64
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase()),
                "literal Vector proof admission digest differs"
            );
        }
        let head = std::process::Command::new("git")
            .args(["rev-parse", "HEAD"])
            .current_dir(&root)
            .output()
            .expect("literal Vector proof build source head must resolve");
        assert!(
            head.status.success(),
            "literal Vector proof build source head differs"
        );
        assert_eq!(
            admission["sourceHead"].as_str(),
            Some(String::from_utf8_lossy(&head.stdout).trim()),
            "literal Vector proof build admission source head differs"
        );
        let gate_text = gate_path
            .to_str()
            .expect("UTF-8 literal Vector proof gate path");
        assert!(
            !gate_text.chars().any(char::is_control),
            "control-free literal Vector proof gate path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_GATE={gate_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_SOURCE_HEAD={}",
            admission["sourceHead"].as_str().unwrap()
        );
        for (name, key) in [
            ("AUTHORITY_SHA256", "authoritySHA256"),
            ("PREFLIGHT_SHA256", "preflightSHA256"),
            ("GO_SHA256", "goSHA256"),
            ("CLAIM_SHA256", "claimSHA256"),
        ] {
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_{name}={}",
                admission[key].as_str().unwrap()
            );
        }
        let authority_bytes =
            std::fs::read(&locators[0]).expect("literal Vector proof authority bytes");
        assert_eq!(
            digest(&authority_bytes),
            admission["authoritySHA256"].as_str().unwrap(),
            "literal Vector proof authority changed after admission"
        );
        let authority: serde_json::Value =
            serde_json::from_slice(&authority_bytes).expect("literal Vector proof authority JSON");
        let expected_output = authority["output"]
            .as_str()
            .expect("signed literal Vector proof output path");
        assert!(
            Path::new(expected_output).is_absolute()
                && !expected_output.chars().any(char::is_control),
            "absolute control-free literal Vector proof output required"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_OUTPUT={expected_output}"
        );
    }
    if let Some(gate_path) = valued_proof_gate {
        let core_path = root.join(VALUED_CORE);
        for (path, bytes, sha) in [
            (&gate_path, VALUED_GATE_BYTES, VALUED_GATE_SHA256),
            (&core_path, VALUED_CORE_BYTES, VALUED_CORE_SHA256),
        ] {
            assert!(
                std::fs::symlink_metadata(path)
                    .expect("live valued Vector proof source metadata")
                    .file_type()
                    .is_file(),
                "live valued Vector proof source must be physical"
            );
            let body = std::fs::read(path).expect("live valued Vector proof source bytes");
            assert_eq!(
                body.len() as u64,
                bytes,
                "valued Vector proof source length changed"
            );
            assert_eq!(
                digest(&body),
                sha,
                "valued Vector proof source bytes changed"
            );
        }
        let locators = RUNTIME120_VALUED_VECTOR_PROOF_LOCATORS[..4]
            .iter()
            .map(|name| {
                let value = std::env::var_os(name)
                    .expect("signed valued Vector proof grant locator required");
                assert!(
                    Path::new(&value).is_absolute(),
                    "absolute valued Vector proof grant locator required"
                );
                value
            })
            .collect::<Vec<_>>();
        let admitted = std::process::Command::new("python3")
            .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
            .arg(&gate_path)
            .arg("verify-build-grant")
            .arg("--authority")
            .arg(&locators[0])
            .arg("--preflight")
            .arg(&locators[1])
            .arg("--go")
            .arg(&locators[2])
            .arg("--claim")
            .arg(&locators[3])
            .current_dir(&root)
            .output()
            .expect("signed valued Vector proof build admission must execute");
        assert!(
            admitted.status.success()
                && admitted.stdout.len() <= 4096
                && admitted.stderr.len() <= 4096,
            "signed valued Vector proof build admission refused: {}",
            String::from_utf8_lossy(&admitted.stderr)
        );
        let admission: serde_json::Value = serde_json::from_slice(&admitted.stdout)
            .expect("signed valued Vector proof build admission JSON");
        let exact_fields = std::collections::BTreeSet::from([
            "schema",
            "status",
            "sourceHead",
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
            "proofExecutionGranted",
            "proofExecuted",
        ]);
        assert_eq!(
            admission
                .as_object()
                .expect("valued Vector proof build admission object")
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            exact_fields,
            "valued Vector proof build admission fields differ"
        );
        assert_eq!(
            admission["schema"],
            "compact-runtime120-valued-vector-build-admission/v1"
        );
        assert_eq!(admission["status"], "SIGNED_CLAIMED_BUILD_ADMITTED");
        assert_eq!(admission["proofExecutionGranted"], true);
        assert_eq!(admission["proofExecuted"], false);
        for key in [
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
        ] {
            let value = admission[key]
                .as_str()
                .expect("valued Vector proof admission SHA256");
            assert!(
                value.len() == 64
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase()),
                "valued Vector proof admission digest differs"
            );
        }
        let head = std::process::Command::new("git")
            .args(["rev-parse", "HEAD"])
            .current_dir(&root)
            .output()
            .expect("valued Vector proof build source head must resolve");
        assert!(
            head.status.success(),
            "valued Vector proof build source head differs"
        );
        assert_eq!(
            admission["sourceHead"].as_str(),
            Some(String::from_utf8_lossy(&head.stdout).trim()),
            "valued Vector proof build admission source head differs"
        );
        let gate_text = gate_path
            .to_str()
            .expect("UTF-8 valued Vector proof gate path");
        assert!(
            !gate_text.chars().any(char::is_control),
            "control-free valued Vector proof gate path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_GATE={gate_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_SOURCE_HEAD={}",
            admission["sourceHead"].as_str().unwrap()
        );
        for (name, key) in [
            ("AUTHORITY_SHA256", "authoritySHA256"),
            ("PREFLIGHT_SHA256", "preflightSHA256"),
            ("GO_SHA256", "goSHA256"),
            ("CLAIM_SHA256", "claimSHA256"),
        ] {
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_{name}={}",
                admission[key].as_str().unwrap()
            );
        }
        let authority_bytes =
            std::fs::read(&locators[0]).expect("valued Vector proof authority bytes");
        assert_eq!(
            digest(&authority_bytes),
            admission["authoritySHA256"].as_str().unwrap(),
            "valued Vector proof authority changed after admission"
        );
        let authority: serde_json::Value =
            serde_json::from_slice(&authority_bytes).expect("valued Vector proof authority JSON");
        let expected_output = authority["output"]
            .as_str()
            .expect("signed valued Vector proof output path");
        assert!(
            Path::new(expected_output).is_absolute()
                && !expected_output.chars().any(char::is_control),
            "absolute control-free valued Vector proof output required"
        );
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_OUTPUT={expected_output}"
        );
    }
    if let Some(gate_path) = fold_proof_gate {
        let core_path = root.join(FOLD_CORE);
        for (path, bytes, sha) in [
            (&gate_path, FOLD_GATE_BYTES, FOLD_GATE_SHA256),
            (&core_path, FOLD_CORE_BYTES, FOLD_CORE_SHA256),
        ] {
            assert!(
                std::fs::symlink_metadata(path)
                    .expect("live direct Fold proof source metadata")
                    .file_type()
                    .is_file(),
                "live direct Fold proof source must be physical"
            );
            let body = std::fs::read(path).expect("live direct Fold proof source bytes");
            assert_eq!(
                body.len() as u64,
                bytes,
                "direct Fold proof source length changed"
            );
            assert_eq!(digest(&body), sha, "direct Fold proof source bytes changed");
        }
        let locators = RUNTIME120_DIRECT_FOLD_PROOF_LOCATORS[..4]
            .iter()
            .map(|name| {
                let value = std::env::var_os(name)
                    .expect("signed direct Fold proof grant locator required");
                assert!(
                    Path::new(&value).is_absolute(),
                    "absolute direct Fold proof grant locator required"
                );
                value
            })
            .collect::<Vec<_>>();
        let admitted = std::process::Command::new("python3")
            .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
            .arg(&gate_path)
            .arg("verify-build-grant")
            .arg("--authority")
            .arg(&locators[0])
            .arg("--preflight")
            .arg(&locators[1])
            .arg("--go")
            .arg(&locators[2])
            .arg("--claim")
            .arg(&locators[3])
            .current_dir(&root)
            .output()
            .expect("signed direct Fold proof build admission must execute");
        assert!(
            admitted.status.success()
                && admitted.stdout.len() <= 4096
                && admitted.stderr.len() <= 4096,
            "signed direct Fold proof build admission refused: {}",
            String::from_utf8_lossy(&admitted.stderr)
        );
        let admission: serde_json::Value = serde_json::from_slice(&admitted.stdout)
            .expect("signed direct Fold proof build admission JSON");
        let exact_fields = std::collections::BTreeSet::from([
            "schema",
            "status",
            "sourceHead",
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
            "proofExecutionGranted",
            "proofExecuted",
        ]);
        assert_eq!(
            admission
                .as_object()
                .expect("direct Fold proof build admission object")
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            exact_fields,
            "direct Fold proof build admission fields differ"
        );
        assert_eq!(
            admission["schema"],
            "compact-runtime120-direct-fold-build-admission/v1"
        );
        assert_eq!(admission["status"], "SIGNED_CLAIMED_BUILD_ADMITTED");
        assert_eq!(admission["proofExecutionGranted"], true);
        assert_eq!(admission["proofExecuted"], false);
        for key in [
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
        ] {
            let value = admission[key]
                .as_str()
                .expect("direct Fold proof admission SHA256");
            assert!(
                value.len() == 64
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase()),
                "direct Fold proof admission digest differs"
            );
        }
        let head = std::process::Command::new("git")
            .args(["rev-parse", "HEAD"])
            .current_dir(&root)
            .output()
            .expect("direct Fold proof build source head must resolve");
        assert!(
            head.status.success(),
            "direct Fold proof build source head differs"
        );
        assert_eq!(
            admission["sourceHead"].as_str(),
            Some(String::from_utf8_lossy(&head.stdout).trim()),
            "direct Fold proof build admission source head differs"
        );
        let gate_text = gate_path
            .to_str()
            .expect("UTF-8 direct Fold proof gate path");
        assert!(
            !gate_text.chars().any(char::is_control),
            "control-free direct Fold proof gate path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_GATE={gate_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_SOURCE_HEAD={}",
            admission["sourceHead"].as_str().unwrap()
        );
        for (name, key) in [
            ("AUTHORITY_SHA256", "authoritySHA256"),
            ("PREFLIGHT_SHA256", "preflightSHA256"),
            ("GO_SHA256", "goSHA256"),
            ("CLAIM_SHA256", "claimSHA256"),
        ] {
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_{name}={}",
                admission[key].as_str().unwrap()
            );
        }
        let authority_bytes =
            std::fs::read(&locators[0]).expect("direct Fold proof authority bytes");
        assert_eq!(
            digest(&authority_bytes),
            admission["authoritySHA256"].as_str().unwrap(),
            "direct Fold proof authority changed after admission"
        );
        let authority: serde_json::Value =
            serde_json::from_slice(&authority_bytes).expect("direct Fold proof authority JSON");
        let expected_output = authority["output"]
            .as_str()
            .expect("signed direct Fold proof output path");
        assert!(
            Path::new(expected_output).is_absolute()
                && !expected_output.chars().any(char::is_control),
            "absolute control-free direct Fold proof output required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_OUTPUT={expected_output}");
    }
    if let Some(gate_path) = field_proof_gate {
        let core_path = root.join(FIELD_CORE);
        for (path, bytes, sha) in [
            (&gate_path, FIELD_GATE_BYTES, FIELD_GATE_SHA256),
            (&core_path, FIELD_CORE_BYTES, FIELD_CORE_SHA256),
        ] {
            assert!(
                std::fs::symlink_metadata(path)
                    .expect("live Field proof source metadata")
                    .file_type()
                    .is_file(),
                "live Field proof source must be physical"
            );
            let body = std::fs::read(path).expect("live Field proof source bytes");
            assert_eq!(
                body.len() as u64,
                bytes,
                "Field proof source length changed"
            );
            assert_eq!(digest(&body), sha, "Field proof source bytes changed");
        }
        let locators = RUNTIME120_FIELD_PROOF_LOCATORS[..4]
            .iter()
            .map(|name| {
                let value =
                    std::env::var_os(name).expect("signed Field proof grant locator required");
                assert!(
                    Path::new(&value).is_absolute(),
                    "absolute Field proof grant locator required"
                );
                value
            })
            .collect::<Vec<_>>();
        let admitted = std::process::Command::new("python3")
            .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
            .arg(&gate_path)
            .arg("verify-build-grant")
            .arg("--authority")
            .arg(&locators[0])
            .arg("--preflight")
            .arg(&locators[1])
            .arg("--go")
            .arg(&locators[2])
            .arg("--claim")
            .arg(&locators[3])
            .current_dir(&root)
            .output()
            .expect("signed Field proof build admission must execute");
        assert!(
            admitted.status.success()
                && admitted.stdout.len() <= 4096
                && admitted.stderr.len() <= 4096,
            "signed Field proof build admission refused: {}",
            String::from_utf8_lossy(&admitted.stderr)
        );
        let admission: serde_json::Value = serde_json::from_slice(&admitted.stdout)
            .expect("signed Field proof build admission JSON");
        let exact_fields = std::collections::BTreeSet::from([
            "schema",
            "status",
            "sourceHead",
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
            "proofExecutionGranted",
            "proofExecuted",
        ]);
        assert_eq!(
            admission
                .as_object()
                .expect("Field proof build admission object")
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            exact_fields,
            "Field proof build admission fields differ"
        );
        assert_eq!(
            admission["schema"],
            "compact-runtime120-field-return-wrappers-build-admission/v1"
        );
        assert_eq!(admission["status"], "SIGNED_CLAIMED_BUILD_ADMITTED");
        assert_eq!(admission["proofExecutionGranted"], true);
        assert_eq!(admission["proofExecuted"], false);
        for key in [
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
        ] {
            let value = admission[key]
                .as_str()
                .expect("Field proof admission SHA256");
            assert!(
                value.len() == 64
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase()),
                "Field proof admission digest differs"
            );
        }
        let head = std::process::Command::new("git")
            .args(["rev-parse", "HEAD"])
            .current_dir(&root)
            .output()
            .expect("Field proof build source head must resolve");
        assert!(
            head.status.success(),
            "Field proof build source head differs"
        );
        assert_eq!(
            admission["sourceHead"].as_str(),
            Some(String::from_utf8_lossy(&head.stdout).trim()),
            "Field proof build admission source head differs"
        );
        let gate_text = gate_path.to_str().expect("UTF-8 Field proof gate path");
        assert!(
            !gate_text.chars().any(char::is_control),
            "control-free Field proof gate path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_GATE={gate_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_SOURCE_HEAD={}",
            admission["sourceHead"].as_str().unwrap()
        );
        for (name, key) in [
            ("AUTHORITY_SHA256", "authoritySHA256"),
            ("PREFLIGHT_SHA256", "preflightSHA256"),
            ("GO_SHA256", "goSHA256"),
            ("CLAIM_SHA256", "claimSHA256"),
        ] {
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_{name}={}",
                admission[key].as_str().unwrap()
            );
        }
        let authority_bytes = std::fs::read(&locators[0]).expect("Field proof authority bytes");
        assert_eq!(
            digest(&authority_bytes),
            admission["authoritySHA256"].as_str().unwrap(),
            "Field proof authority changed after admission"
        );
        let authority: serde_json::Value =
            serde_json::from_slice(&authority_bytes).expect("Field proof authority JSON");
        let expected_output = authority["output"]
            .as_str()
            .expect("signed Field proof output path");
        assert!(
            Path::new(expected_output).is_absolute()
                && !expected_output.chars().any(char::is_control),
            "absolute control-free Field proof output required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_FIELD_PROOF_OUTPUT={expected_output}");
    }
    if let Some(gate_path) = tuple_proof_gate {
        let core_path = root.join(TUPLE_CORE);
        for (path, bytes, sha) in [
            (&gate_path, TUPLE_GATE_BYTES, TUPLE_GATE_SHA256),
            (&core_path, TUPLE_CORE_BYTES, TUPLE_CORE_SHA256),
        ] {
            assert!(
                std::fs::symlink_metadata(path)
                    .expect("live Tuple proof source metadata")
                    .file_type()
                    .is_file(),
                "live Tuple proof source must be physical"
            );
            let body = std::fs::read(path).expect("live Tuple proof source bytes");
            assert_eq!(
                body.len() as u64,
                bytes,
                "Tuple proof source length changed"
            );
            assert_eq!(digest(&body), sha, "Tuple proof source bytes changed");
        }
        let locators = RUNTIME120_TUPLE_PROOF_LOCATORS[..4]
            .iter()
            .map(|name| {
                let value =
                    std::env::var_os(name).expect("signed Tuple proof grant locator required");
                assert!(
                    Path::new(&value).is_absolute(),
                    "absolute Tuple proof grant locator required"
                );
                value
            })
            .collect::<Vec<_>>();
        let admitted = std::process::Command::new("python3")
            .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
            .arg(&gate_path)
            .arg("verify-build-grant")
            .arg("--authority")
            .arg(&locators[0])
            .arg("--preflight")
            .arg(&locators[1])
            .arg("--go")
            .arg(&locators[2])
            .arg("--claim")
            .arg(&locators[3])
            .current_dir(&root)
            .output()
            .expect("signed Tuple proof build admission must execute");
        assert!(
            admitted.status.success()
                && admitted.stdout.len() <= 4096
                && admitted.stderr.len() <= 4096,
            "signed Tuple proof build admission refused: {}",
            String::from_utf8_lossy(&admitted.stderr)
        );
        let admission: serde_json::Value = serde_json::from_slice(&admitted.stdout)
            .expect("signed Tuple proof build admission JSON");
        let exact_fields = std::collections::BTreeSet::from([
            "schema",
            "status",
            "sourceHead",
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
            "proofExecutionGranted",
            "proofExecuted",
        ]);
        assert_eq!(
            admission
                .as_object()
                .expect("Tuple proof build admission object")
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            exact_fields,
            "Tuple proof build admission fields differ"
        );
        assert_eq!(
            admission["schema"],
            "compact-runtime120-tuple-return-wrappers-build-admission/v1"
        );
        assert_eq!(admission["status"], "SIGNED_CLAIMED_BUILD_ADMITTED");
        assert_eq!(admission["proofExecutionGranted"], true);
        assert_eq!(admission["proofExecuted"], false);
        for key in [
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
        ] {
            let value = admission[key]
                .as_str()
                .expect("Tuple proof admission SHA256");
            assert!(
                value.len() == 64
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase()),
                "Tuple proof admission digest differs"
            );
        }
        let head = std::process::Command::new("git")
            .args(["rev-parse", "HEAD"])
            .current_dir(&root)
            .output()
            .expect("Tuple proof build source head must resolve");
        assert!(
            head.status.success(),
            "Tuple proof build source head differs"
        );
        assert_eq!(
            admission["sourceHead"].as_str(),
            Some(String::from_utf8_lossy(&head.stdout).trim()),
            "Tuple proof build admission source head differs"
        );
        let gate_text = gate_path.to_str().expect("UTF-8 Tuple proof gate path");
        assert!(
            !gate_text.chars().any(char::is_control),
            "control-free Tuple proof gate path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_GATE={gate_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_SOURCE_HEAD={}",
            admission["sourceHead"].as_str().unwrap()
        );
        for (name, key) in [
            ("AUTHORITY_SHA256", "authoritySHA256"),
            ("PREFLIGHT_SHA256", "preflightSHA256"),
            ("GO_SHA256", "goSHA256"),
            ("CLAIM_SHA256", "claimSHA256"),
        ] {
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_{name}={}",
                admission[key].as_str().unwrap()
            );
        }
        let authority_bytes = std::fs::read(&locators[0]).expect("Tuple proof authority bytes");
        assert_eq!(
            digest(&authority_bytes),
            admission["authoritySHA256"].as_str().unwrap(),
            "Tuple proof authority changed after admission"
        );
        let authority: serde_json::Value =
            serde_json::from_slice(&authority_bytes).expect("Tuple proof authority JSON");
        let expected_output = authority["output"]
            .as_str()
            .expect("signed Tuple proof output path");
        assert!(
            Path::new(expected_output).is_absolute()
                && !expected_output.chars().any(char::is_control),
            "absolute control-free Tuple proof output required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_TUPLE_PROOF_OUTPUT={expected_output}");
    }
    if let Some(gate_path) = unit_proof_gate {
        let core_path = root.join(UNIT_CORE);
        for (path, bytes, sha) in [
            (&gate_path, UNIT_GATE_BYTES, UNIT_GATE_SHA256),
            (&core_path, UNIT_CORE_BYTES, UNIT_CORE_SHA256),
        ] {
            assert!(
                std::fs::symlink_metadata(path)
                    .expect("live Unit proof source metadata")
                    .file_type()
                    .is_file(),
                "live Unit proof source must be physical"
            );
            let body = std::fs::read(path).expect("live Unit proof source bytes");
            assert_eq!(body.len() as u64, bytes, "Unit proof source length changed");
            assert_eq!(digest(&body), sha, "Unit proof source bytes changed");
        }
        let locators = RUNTIME120_UNIT_PROOF_LOCATORS[..4]
            .iter()
            .map(|name| {
                let value =
                    std::env::var_os(name).expect("signed Unit proof grant locator required");
                assert!(
                    Path::new(&value).is_absolute(),
                    "absolute Unit proof grant locator required"
                );
                value
            })
            .collect::<Vec<_>>();
        let admitted = std::process::Command::new("python3")
            .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
            .arg(&gate_path)
            .arg("verify-build-grant")
            .arg("--authority")
            .arg(&locators[0])
            .arg("--preflight")
            .arg(&locators[1])
            .arg("--go")
            .arg(&locators[2])
            .arg("--claim")
            .arg(&locators[3])
            .current_dir(&root)
            .output()
            .expect("signed Unit proof build admission must execute");
        assert!(
            admitted.status.success()
                && admitted.stdout.len() <= 4096
                && admitted.stderr.len() <= 4096,
            "signed Unit proof build admission refused: {}",
            String::from_utf8_lossy(&admitted.stderr)
        );
        let admission: serde_json::Value = serde_json::from_slice(&admitted.stdout)
            .expect("signed Unit proof build admission JSON");
        let exact_fields = std::collections::BTreeSet::from([
            "schema",
            "status",
            "sourceHead",
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
            "proofExecutionGranted",
            "proofExecuted",
        ]);
        assert_eq!(
            admission
                .as_object()
                .expect("Unit proof build admission object")
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            exact_fields,
            "Unit proof build admission fields differ"
        );
        assert_eq!(
            admission["schema"],
            "compact-runtime120-unit-mutation-initializers-build-admission/v1"
        );
        assert_eq!(admission["status"], "SIGNED_CLAIMED_BUILD_ADMITTED");
        assert_eq!(admission["proofExecutionGranted"], true);
        assert_eq!(admission["proofExecuted"], false);
        for key in [
            "authoritySHA256",
            "preflightSHA256",
            "goSHA256",
            "claimSHA256",
        ] {
            let value = admission[key]
                .as_str()
                .expect("Unit proof admission SHA256");
            assert!(
                value.len() == 64
                    && value
                        .bytes()
                        .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase()),
                "Unit proof admission digest differs"
            );
        }
        let head = std::process::Command::new("git")
            .args(["rev-parse", "HEAD"])
            .current_dir(&root)
            .output()
            .expect("Unit proof build source head must resolve");
        assert!(
            head.status.success(),
            "Unit proof build source head differs"
        );
        assert_eq!(
            admission["sourceHead"].as_str(),
            Some(String::from_utf8_lossy(&head.stdout).trim()),
            "Unit proof build admission source head differs"
        );
        let gate_text = gate_path.to_str().expect("UTF-8 Unit proof gate path");
        assert!(
            !gate_text.chars().any(char::is_control),
            "control-free Unit proof gate path required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_GATE={gate_text}");
        println!(
            "cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_SOURCE_HEAD={}",
            admission["sourceHead"].as_str().unwrap()
        );
        for (name, key) in [
            ("AUTHORITY_SHA256", "authoritySHA256"),
            ("PREFLIGHT_SHA256", "preflightSHA256"),
            ("GO_SHA256", "goSHA256"),
            ("CLAIM_SHA256", "claimSHA256"),
        ] {
            println!(
                "cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_{name}={}",
                admission[key].as_str().unwrap()
            );
        }
        let authority_bytes = std::fs::read(&locators[0]).expect("Unit proof authority bytes");
        assert_eq!(
            digest(&authority_bytes),
            admission["authoritySHA256"].as_str().unwrap(),
            "Unit proof authority changed after admission"
        );
        let authority: serde_json::Value =
            serde_json::from_slice(&authority_bytes).expect("Unit proof authority JSON");
        let expected_output = authority["output"]
            .as_str()
            .expect("signed Unit proof output path");
        assert!(
            Path::new(expected_output).is_absolute()
                && !expected_output.chars().any(char::is_control),
            "absolute control-free Unit proof output required"
        );
        println!("cargo::rustc-env=COMPACT_RUNTIME120_UNIT_PROOF_OUTPUT={expected_output}");
    }
    println!("cargo::rustc-env=COMPACT_EXTENDED_COMPILED_EPOCH={expected}");
    if readable {
        println!("cargo::rustc-cfg=compact_extended_readable_api");
    } else {
        println!("cargo::rustc-cfg=compact_extended_current_api");
    }
}

#[cfg(not(feature = "vector-family-current-api"))]
fn configure_vector_family_epoch() {
    println!("cargo::rustc-check-cfg=cfg(compact_vector_family_current)");
    println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_FAMILY_SOURCE_EPOCH");
    println!("cargo::rustc-env=COMPACT_VECTOR_FAMILY_COMPILED_EPOCH=");
    assert!(
        std::env::var_os("COMPACT_VECTOR_FAMILY_SOURCE_EPOCH").is_none(),
        "vector-family epoch requires explicit compile-time feature"
    );
}

#[cfg(feature = "vector-family-current-api")]
mod vector_refusal_bridge {
    use sha2::{Digest, Sha256};
    use std::{
        collections::{BTreeMap, BTreeSet},
        ffi::OsStr,
        path::{Component, Path, PathBuf},
    };
    pub(super) fn sha(bytes: &[u8]) -> String {
        format!("{:x}", Sha256::digest(bytes))
    }
    pub(super) fn physical(root: &Path, relative: &str, leaf_file: bool) -> PathBuf {
        let parts: Vec<_> = Path::new(relative).components().collect();
        assert!(!parts.is_empty(), "empty vector-family path");
        let mut path = root.to_path_buf();
        for (i, part) in parts.iter().enumerate() {
            match part {
                Component::Normal(value) => path.push(value),
                _ => panic!("escaped vector-family path"),
            }
            let kind = std::fs::symlink_metadata(&path)
                .expect("physical vector-family input")
                .file_type();
            assert!(
                if i + 1 == parts.len() && leaf_file {
                    kind.is_file()
                } else {
                    kind.is_dir()
                },
                "aliased or special vector-family input"
            );
        }
        path
    }
    pub(super) fn bind(
        root: &Path,
        pin: &serde_json::Value,
        inputs: &mut BTreeMap<String, PathBuf>,
    ) -> PathBuf {
        let name = pin["path"]
            .as_str()
            .expect("bound vector-family input path");
        let path = physical(root, name, true);
        let bytes = std::fs::read(&path).unwrap();
        assert_eq!(
            bytes.len() as u64,
            pin["bytes"].as_u64().expect("bound size")
        );
        assert_eq!(sha(&bytes), pin["sha256"].as_str().expect("bound SHA256"));
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            assert_eq!(
                std::fs::metadata(&path).unwrap().permissions().mode() & 0o111,
                u32::from_str_radix(pin["mode"].as_str().expect("bound mode"), 8).unwrap() & 0o111
            );
        }
        println!("cargo::rerun-if-changed={}", path.display());
        if let Some(old) = inputs.insert(name.to_owned(), path.clone()) {
            assert_eq!(old, path);
        }
        path
    }

    const PREFIX: &str = "tools/compact-rust-backend/tests/vector-family-current/refusals/";
    const OLD_SOURCE: &str = "352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc";
    const CURRENT_SOURCE: &str = "8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c";
    const CLI: &str = "98ecbb8ba2e13d5d630aa5a525c77439c14a1b2464432b9da02f9611df180d42";
    const BASE_SHA: &str = "efcd8edaffd69998e34316aca9f4a1784b26bbb4ad849f2cf4fd648dc3a83066";
    const DATA_SHA: &str = "27535bac1797e58f527e805d7d7437347a16abb16bd99507777c04885eabd569";
    const REVIEW_SHA: &str = "92c925718ea628dfae7e3adde6c1ad7ddfb09eb280cfb2dec14e3d17e4cc1acc";
    fn role(name: &str, bytes: u64, digest: &str) -> serde_json::Value {
        serde_json::json!({"path": format!("{PREFIX}{name}"), "bytes": bytes, "sha256": digest})
    }
    fn file_pin(mut role: serde_json::Value) -> serde_json::Value {
        role["mode"] = serde_json::json!("100644");
        role
    }
    fn exact_keys(value: &serde_json::Value, keys: &[&str]) {
        assert_eq!(
            value
                .as_object()
                .expect("refusal object")
                .keys()
                .map(String::as_str)
                .collect::<BTreeSet<_>>(),
            keys.iter().copied().collect()
        );
    }
    pub(super) fn table_path(profile: Option<&OsStr>, source: &str) -> String {
        let name = match profile {
            None => {
                assert_ne!(
                    source, CURRENT_SOURCE,
                    "current refusal bridge requires explicit pr831 profile"
                );
                "refusals.json"
            }
            Some(value) if value == OsStr::new("pr831-cohort-v1") => match source {
                OLD_SOURCE => "refusals-current-v2.json",
                CURRENT_SOURCE => "refusals-current-v3.json",
                _ => panic!("unknown current vector refusal source epoch"),
            },
            Some(_) => panic!("unknown/empty/nonUnicode vector qualification profile"),
        };
        format!("{PREFIX}{name}")
    }
    pub(super) fn read(
        root: &Path,
        profile: Option<&OsStr>,
        source: &str,
        selected: &serde_json::Value,
        inputs: &mut BTreeMap<String, PathBuf>,
    ) -> serde_json::Value {
        assert_eq!(
            selected["path"],
            table_path(profile, source),
            "mixed refusal selection"
        );
        let path = bind(root, selected, inputs);
        let mut value: serde_json::Value =
            serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap();
        if source == CURRENT_SOURCE {
            assert_eq!(
                selected,
                &file_pin(role(
                    "refusals-current-v3.json",
                    1354,
                    "f0ee8b1f1dca6ac6704ebfd3d0d8daeea8d61e85ede00008e05c98a6e4684559"
                ))
            );
            exact_keys(
                &value,
                &[
                    "schema",
                    "state",
                    "baseTable",
                    "captureData",
                    "independentDataReview",
                    "qualification",
                    "scope",
                ],
            );
            assert_eq!(value["schema"], "current-vector-refusal-epoch-bridge/v1");
            assert_eq!(value["state"], "BOUND");
            assert_eq!(
                value["scope"],
                "Fresh current14 typed diagnostics only; no complete owner, native, SDK or proof admission."
            );
            let roles = [
                (
                    "baseTable",
                    role("refusals-current-v2.json", 41303, BASE_SHA),
                ),
                (
                    "captureData",
                    role("refusals-current-v3.data.json", 19701, DATA_SHA),
                ),
                (
                    "independentDataReview",
                    role("refusals-current-v3.review.json", 1067, REVIEW_SHA),
                ),
            ];
            let mut bound = Vec::new();
            for (key, pin) in roles {
                assert_eq!(value[key], pin, "fixed refusal bridge role differs");
                let path = bind(root, &file_pin(pin), inputs);
                bound.push(
                    serde_json::from_slice::<serde_json::Value>(&std::fs::read(path).unwrap())
                        .unwrap(),
                );
            }
            let [base, data, review]: [serde_json::Value; 3] = bound.try_into().unwrap();
            let qualification = serde_json::json!({"status":"BOUND", "profile":"public-rust-forced-zkir-v3", "source69SHA256":CURRENT_SOURCE, "publicCLISHA256":CLI, "captureDataSHA256":DATA_SHA, "independentReviewSHA256":REVIEW_SHA});
            assert_eq!(
                value["qualification"], qualification,
                "refusal qualification join differs"
            );
            assert_eq!(base["schema"], "finite-current-vector-refusals/v1");
            assert_eq!(base["qualification"]["source69SHA256"], OLD_SOURCE);
            assert_eq!(data["schema"], "current-vector-refusal-observations/v1");
            assert_eq!(data["status"], "COMPLETE_FRESH14_DATA_ONLY");
            assert_eq!(data["source69SHA256"], CURRENT_SOURCE);
            assert_eq!(data["publicCLISHA256"], CLI);
            assert_eq!(data["baseTableSHA256"], BASE_SHA);
            assert_eq!(data["qualified"], false);
            assert_eq!(data["sourceInstallCacheUnchanged"], true);
            assert_eq!(data["allClientsReapedAndContainerStopped"], true);
            assert_eq!(
                data["architecture"],
                serde_json::json!({"CLI":"native-linux-aarch64", "Scheme":"linux-x86_64-emulated"})
            );
            let rows = base["rows"].as_array().unwrap();
            let observations = data["observations"].as_array().unwrap();
            assert_eq!(rows.len(), 14);
            assert_eq!(observations.len(), 14);
            for (row, observation) in rows.iter().zip(observations) {
                let diagnostic = &row["typedDiagnostic"];
                assert_eq!(
                    *observation,
                    serde_json::json!({"id":row["id"], "current":row["current"], "sourceSHA256":row["currentSHA256"], "profileFlags":["--target","rust","--skip-zk","--rust-runtime-root","SOURCE_ROOT"], "exit":diagnostic["exit"], "stdoutSHA256":sha(diagnostic["stdout"].as_str().unwrap().as_bytes()), "stderrSHA256":sha(diagnostic["stderr"].as_str().unwrap().as_bytes()), "originalPurposePassed":true, "outputDestinationAbsent":true})
                );
            }
            assert_eq!(review["schema"], "current-vector-refusal-data-review/v1");
            assert_eq!(review["status"], "ACCEPT_FRESH14_TYPED_DATA_ONLY");
            assert_eq!(review["qualified"], false);
            assert_eq!(review["actual14DiagnosticsVerified"], true);
            assert_eq!(review["producerDataSHA256"], DATA_SHA);
            assert_eq!(review["source69SHA256"], CURRENT_SOURCE);
            assert_eq!(review["publicCLISHA256"], CLI);
            assert_eq!(
                review["producerExecutionReceiptSHA256"],
                data["captureIdentities"]["executionReceiptSHA256"]
            );
            assert_eq!(
                review["typedObservationsSHA256"],
                data["captureIdentities"]["typedObservationsSHA256"]
            );
            value = base; // Keep every original row/diagnostic; replace only current qualification.
            value["qualification"] = qualification;
        } else if profile.is_some() {
            assert_eq!(
                selected,
                &file_pin(role("refusals-current-v2.json", 41303, BASE_SHA))
            );
        }
        assert_eq!(value["schema"], "finite-current-vector-refusals/v1");
        assert_eq!(value["qualification"]["status"], "BOUND");
        assert_eq!(value["qualification"]["source69SHA256"], source);
        value
    }
    #[cfg(test)]
    mod tests {
        use super::*;
        fn root() -> PathBuf {
            PathBuf::from(
                std::env::var_os("COMPACT_REFUSAL_TEST_ROOT").expect("actual fixture root"),
            )
            .canonicalize()
            .unwrap()
        }
        fn selected(name: &str) -> serde_json::Value {
            match name {
                "refusals-current-v3.json" => file_pin(role(
                    name,
                    1354,
                    "f0ee8b1f1dca6ac6704ebfd3d0d8daeea8d61e85ede00008e05c98a6e4684559",
                )),
                "refusals-current-v2.json" => file_pin(role(name, 41303, BASE_SHA)),
                _ => {
                    let body = std::fs::read(root().join(format!("{PREFIX}{name}"))).unwrap();
                    file_pin(role(name, body.len() as u64, &sha(&body)))
                }
            }
        }
        fn current(root: &Path, inputs: &mut BTreeMap<String, PathBuf>) -> serde_json::Value {
            read(
                root,
                Some(OsStr::new("pr831-cohort-v1")),
                CURRENT_SOURCE,
                &selected("refusals-current-v3.json"),
                inputs,
            )
        }
        #[test]
        fn actual_current_bridge_keeps_all_original_rows_and_binds_dependencies() {
            let root = root();
            let mut inputs = BTreeMap::new();
            let view = current(&root, &mut inputs);
            assert_eq!(inputs.len(), 4);
            let base: serde_json::Value = serde_json::from_slice(
                &std::fs::read(root.join(format!("{PREFIX}refusals-current-v2.json"))).unwrap(),
            )
            .unwrap();
            assert_eq!(view["rows"], base["rows"]);
            assert_eq!(view["qualification"]["source69SHA256"], CURRENT_SOURCE);
            for row in view["rows"].as_array().unwrap() {
                for (path, bytes, hash) in [
                    ("original", "originalBytes", "originalSHA256"),
                    ("current", "currentBytes", "currentSHA256"),
                ] {
                    bind(
                        &root,
                        &file_pin(
                            serde_json::json!({"path":row[path], "bytes":row[bytes], "sha256":row[hash]}),
                        ),
                        &mut inputs,
                    );
                }
            }
            assert_eq!(inputs.len(), 32);
        }
        #[test]
        fn actual_old_pr831_and_default_tables_remain_direct_views() {
            for (profile, source, name) in [
                (
                    Some(OsStr::new("pr831-cohort-v1")),
                    OLD_SOURCE,
                    "refusals-current-v2.json",
                ),
                (
                    None,
                    "d2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f",
                    "refusals.json",
                ),
            ] {
                let mut inputs = BTreeMap::new();
                let view = read(&root(), profile, source, &selected(name), &mut inputs);
                let original: serde_json::Value = serde_json::from_slice(
                    &std::fs::read(root().join(format!("{PREFIX}{name}"))).unwrap(),
                )
                .unwrap();
                assert_eq!(view, original);
                assert_eq!(inputs.len(), 1);
            }
        }
        #[test]
        fn mixed_profile_epoch_and_table_selections_refuse() {
            for (profile, source, name) in [
                (None, CURRENT_SOURCE, "refusals-current-v3.json"),
                (
                    Some(OsStr::new("")),
                    CURRENT_SOURCE,
                    "refusals-current-v3.json",
                ),
                (
                    Some(OsStr::new("other")),
                    CURRENT_SOURCE,
                    "refusals-current-v3.json",
                ),
                (
                    Some(OsStr::new("pr831-cohort-v1")),
                    "unknown",
                    "refusals-current-v3.json",
                ),
                (
                    Some(OsStr::new("pr831-cohort-v1")),
                    OLD_SOURCE,
                    "refusals-current-v3.json",
                ),
                (
                    Some(OsStr::new("pr831-cohort-v1")),
                    CURRENT_SOURCE,
                    "refusals-current-v2.json",
                ),
            ] {
                assert!(
                    std::panic::catch_unwind(|| read(
                        &root(),
                        profile,
                        source,
                        &selected(name),
                        &mut BTreeMap::new()
                    ))
                    .is_err()
                );
            }
        }
        #[test]
        fn current_selected_pin_bytes_hash_and_mode_refuse() {
            for (key, value) in [
                ("bytes", serde_json::json!(1353)),
                ("sha256", serde_json::json!("0".repeat(64))),
                ("mode", serde_json::json!("100755")),
            ] {
                let mut pin = selected("refusals-current-v3.json");
                pin[key] = value;
                assert!(
                    std::panic::catch_unwind(|| read(
                        &root(),
                        Some(OsStr::new("pr831-cohort-v1")),
                        CURRENT_SOURCE,
                        &pin,
                        &mut BTreeMap::new()
                    ))
                    .is_err()
                );
            }
        }
        struct Fixtures(PathBuf);
        impl Fixtures {
            fn new() -> Self {
                static NEXT: std::sync::atomic::AtomicUsize =
                    std::sync::atomic::AtomicUsize::new(0);
                let path = std::env::temp_dir().join(format!(
                    "compact-refusal-bridge-{}-{}",
                    std::process::id(),
                    NEXT.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
                ));
                let folder = path.join(PREFIX);
                std::fs::create_dir_all(&folder).unwrap();
                for name in [
                    "refusals-current-v3.json",
                    "refusals-current-v2.json",
                    "refusals-current-v3.data.json",
                    "refusals-current-v3.review.json",
                ] {
                    std::fs::copy(root().join(PREFIX).join(name), folder.join(name)).unwrap();
                }
                Self(path)
            }
        }
        impl Drop for Fixtures {
            fn drop(&mut self) {
                std::fs::remove_dir_all(&self.0).unwrap();
            }
        }
        #[test]
        fn each_actual_bridge_dependency_body_refuses_mutation() {
            for name in [
                "refusals-current-v3.json",
                "refusals-current-v2.json",
                "refusals-current-v3.data.json",
                "refusals-current-v3.review.json",
            ] {
                let fixture = Fixtures::new();
                let path = fixture.0.join(PREFIX).join(name);
                let mut body = std::fs::read(&path).unwrap();
                body.push(b'\n');
                std::fs::write(path, body).unwrap();
                assert!(
                    std::panic::catch_unwind(|| current(&fixture.0, &mut BTreeMap::new())).is_err()
                );
            }
        }
        #[cfg(unix)]
        #[test]
        fn aliased_actual_base_and_nonunicode_profile_refuse() {
            use std::{
                ffi::OsStr,
                os::unix::{ffi::OsStrExt, fs::symlink},
            };
            let fixture = Fixtures::new();
            let path = fixture.0.join(PREFIX).join("refusals-current-v2.json");
            std::fs::remove_file(&path).unwrap();
            symlink(root().join(PREFIX).join("refusals-current-v2.json"), path).unwrap();
            assert!(
                std::panic::catch_unwind(|| current(&fixture.0, &mut BTreeMap::new())).is_err()
            );
            assert!(
                std::panic::catch_unwind(|| table_path(
                    Some(OsStr::from_bytes(b"\xff")),
                    CURRENT_SOURCE
                ))
                .is_err()
            );
        }
    }
}

#[cfg(feature = "vector-family-current-api")]
fn configure_vector_family_epoch() {
    use std::{
        collections::{BTreeMap, BTreeSet},
        fmt::Write as _,
        path::{Component, Path, PathBuf},
    };
    use vector_refusal_bridge::{bind, physical, sha};
    fn collect(root: &Path, value: &serde_json::Value, inputs: &mut BTreeMap<String, PathBuf>) {
        match value {
            serde_json::Value::Object(map)
                if map.contains_key("path")
                    && map.contains_key("sha256")
                    && map.contains_key("bytes") =>
            {
                bind(root, value, inputs);
            }
            serde_json::Value::Object(map) => {
                for value in map.values() {
                    collect(root, value, inputs);
                }
            }
            serde_json::Value::Array(rows) => {
                for value in rows {
                    collect(root, value, inputs);
                }
            }
            _ => {}
        }
    }
    fn include(path: &Path) -> String {
        format!(
            "include_bytes!({:?})",
            path.to_str().expect("Unicode source path")
        )
    }
    println!("cargo::rustc-check-cfg=cfg(compact_vector_family_current)");
    println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_FAMILY_SOURCE_EPOCH");
    println!("cargo::rustc-env=COMPACT_VECTOR_FAMILY_COMPILED_EPOCH=");
    let Some(marker) = std::env::var_os("COMPACT_VECTOR_FAMILY_SOURCE_EPOCH") else {
        return;
    };
    assert!(
        std::env::var_os("COMPACT_STATEFUL_PRODUCT_VECTOR_GENERATED").is_some()
            || std::env::var_os("COMPACT_DIRECT_STATEFUL_VECTOR_GENERATED").is_some(),
        "current vector epoch requires an actual generated SDK owner"
    );
    let root = PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").unwrap())
        .join("../..")
        .canonicalize()
        .unwrap();
    let table = physical(
        &root,
        "tools/compact-rust-backend/tests/vector-family-current/sources.json",
        true,
    );
    println!("cargo::rerun-if-changed={}", table.display());
    let bytes = std::fs::read(&table).unwrap();
    let base_epoch = sha(&bytes);
    // One finite Python contract validates producer/native-legacy semantics for
    // both consumers. Default and feature-without-epoch paths return above.
    let validator = physical(
        &root,
        "tools/compact-rust-backend/current_vector_qualification.py",
        true,
    );
    println!("cargo::rerun-if-changed={}", validator.display());
    for key in [
        "COMPACT_VECTOR_QUALIFICATION_CONTEXT",
        "COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256",
        "COMPACT_VECTOR_QUALIFICATION_VIEW",
        "COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256",
    ] {
        println!("cargo::rerun-if-env-changed={key}");
    }
    let context = std::env::var_os("COMPACT_VECTOR_QUALIFICATION_CONTEXT")
        .expect("independent pinned native qualification context required");
    let context_sha = std::env::var_os("COMPACT_VECTOR_QUALIFICATION_CONTEXT_SHA256")
        .expect("independent native context digest required");
    let view = std::env::var_os("COMPACT_VECTOR_QUALIFICATION_VIEW")
        .expect("explicit pinned activation view required");
    let view_sha = std::env::var_os("COMPACT_VECTOR_QUALIFICATION_VIEW_SHA256")
        .expect("activation view digest required");
    // Cargo must rebuild when the explicit delegated cohort changes.
    fn vector_qualification_command(
        validator: &std::path::Path,
        profile: Option<&std::ffi::OsStr>,
    ) -> std::process::Command {
        println!("cargo::rerun-if-env-changed=COMPACT_VECTOR_QUALIFICATION_PROFILE");
        let mut command = std::process::Command::new("python3");
        command.args(["-E", "-s", "-B"]).arg(validator).arg("check");
        match profile {
            None => {}
            Some(value) if value == std::ffi::OsStr::new("pr831-cohort-v1") => {
                command.args(["--fixed-profile", "pr831-cohort-v1"]);
            }
            Some(_) => panic!("unknown/empty/nonUnicode vector qualification profile"),
        }
        command
    }
    let profile = std::env::var_os("COMPACT_VECTOR_QUALIFICATION_PROFILE");
    let result = vector_qualification_command(&validator, profile.as_deref())
        .arg("--context")
        .arg(context)
        .arg("--context-sha256")
        .arg(context_sha)
        .arg("--table-sha256")
        .arg(&base_epoch)
        .arg("--view")
        .arg(view)
        .arg("--view-sha256")
        .arg(view_sha)
        .current_dir(&root)
        .output()
        .expect("finite vector qualification validator must execute");
    assert!(
        result.status.success(),
        "native vector producer/legacy qualification refused: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    let effective: serde_json::Value =
        serde_json::from_slice(&result.stdout).expect("finite vector qualification effective view");
    let epoch = effective["epoch"]
        .as_str()
        .expect("effective epoch")
        .to_owned();
    assert_eq!(
        marker.as_os_str(),
        std::ffi::OsStr::new(&epoch),
        "unknown/empty/nonUnicode vector-family epoch"
    );
    let data = &effective["data"];
    // The activated selection, rather than the unarmed source table, owns this
    // epoch. Prove agreement with the validator's exact byte domain before
    // embedding it; serialization differences must fail at compile time.
    let mut epoch_data = data.clone();
    epoch_data.sort_all_objects();
    let epoch_bytes =
        serde_json::to_vec(&epoch_data).expect("serialize effective vector-family table");
    assert_eq!(
        sha(&epoch_bytes),
        epoch,
        "effective vector-family table bytes differ from validated epoch"
    );
    let epoch_table = PathBuf::from(std::env::var_os("OUT_DIR").unwrap())
        .join("current_vector_family_epoch.json");
    std::fs::write(&epoch_table, epoch_bytes).unwrap();
    assert_eq!(data["schema"], "finite-current-vector-family-sources/v2");
    assert_eq!(
        data["armState"],
        "BOUND_FRESH_PRODUCER_CAPTURES_RUST_AND_NATIVE_LEGACY_BINDINGS"
    );
    let activation = &data["activation"];
    let dependencies: Vec<String> = serde_json::from_value(effective["dependencies"].clone())
        .expect("finite vector qualification dependency paths");
    assert!(!dependencies.is_empty() && dependencies.len() <= 20000);
    for name in dependencies {
        let path = PathBuf::from(&name);
        assert!(path.is_absolute() && !name.contains('\n') && !name.contains('\r'));
        println!("cargo::rerun-if-changed={}", path.display());
    }
    assert_ne!(
        activation["freshSource69Epoch"],
        "f70b2ce4652196a824c1e552147b02a7e99ba84631dd85d5a38323c5b00c3c7c"
    );
    let producer_epoch = activation["freshSource69Epoch"]
        .as_str()
        .expect("fresh Scheme producer epoch");
    assert!(
        producer_epoch.len() == 64
            && producer_epoch
                .bytes()
                .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
    );
    let entries = data["entries"].as_array().unwrap();
    let retained = data["retained"].as_array().unwrap();
    let groups = data["goldens"].as_array().unwrap();
    assert_eq!(
        (
            entries.len(),
            retained.len(),
            groups.len(),
            data["mutations"].as_array().unwrap().len()
        ),
        (52, 4, 56, 6)
    );
    let mut inputs = BTreeMap::new();
    collect(&root, data, &mut inputs);
    let refusal = vector_refusal_bridge::read(
        &root,
        profile.as_deref(),
        producer_epoch,
        &activation["currentRefusalTable"],
        &mut inputs,
    );
    assert_eq!(refusal["schema"], "finite-current-vector-refusals/v1");
    let context = &refusal["qualification"];
    assert_eq!(
        context["status"], "BOUND",
        "UNBOUND fresh refusal diagnostic context"
    );
    assert_eq!(context["profile"], "public-rust-forced-zkir-v3");
    assert_eq!(context["source69SHA256"], producer_epoch);
    for key in [
        "publicCLISHA256",
        "captureDataSHA256",
        "independentReviewSHA256",
    ] {
        let value = context[key].as_str().expect("fresh refusal context hash");
        assert!(
            value.len() == 64
                && value
                    .bytes()
                    .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
        );
    }
    let mut actual_dependency = |name: &str, digest: Option<&str>| {
        let path = physical(&root, name, true);
        let body = std::fs::read(&path).unwrap();
        if let Some(expected) = digest {
            assert_eq!(sha(&body), expected, "refusal dependency body differs");
        }
        println!("cargo::rerun-if-changed={}", path.display());
        inputs.insert(name.to_owned(), path);
        body
    };
    let recipe_body = actual_dependency(".github/scheme-ci/current.json", None);
    let recipe: serde_json::Value = serde_json::from_slice(&recipe_body).unwrap();
    let mut source69 = Vec::new();
    for row in recipe["source69"]
        .as_array()
        .expect("complete frontend source roster")
    {
        let name = row["path"].as_str().unwrap();
        let body = actual_dependency(name, None);
        let canonical = BTreeMap::from([
            ("bytes", serde_json::json!(body.len())),
            ("path", serde_json::json!(name)),
            ("sha256", serde_json::json!(sha(&body))),
        ]);
        source69.push(canonical);
    }
    assert_eq!(source69.len(), 69);
    // BTreeMap serialization supplies canonical sorted keys independent of serde_json feature unification.
    assert_eq!(sha(&serde_json::to_vec(&source69).unwrap()), producer_epoch);
    actual_dependency(
        "tools/compact-rust-backend/src/bin/compactc.rs",
        Some(context["publicCLISHA256"].as_str().unwrap()),
    );
    actual_dependency(
        "tools/compact-rust-backend/current_vector_refusals.py",
        None,
    );
    let rows = refusal["rows"].as_array().unwrap();
    assert_eq!(rows.len(), 14);
    let mut originals = BTreeSet::new();
    let mut currents = BTreeSet::new();
    for row in rows {
        let original = row["original"].as_str().unwrap();
        let current = row["current"].as_str().unwrap();
        assert!(originals.insert(original) && currents.insert(current));
        for (name, hash_key, size_key) in [
            (original, "originalSHA256", "originalBytes"),
            (current, "currentSHA256", "currentBytes"),
        ] {
            let body = actual_dependency(name, Some(row[hash_key].as_str().unwrap()));
            assert_eq!(body.len() as u64, row[size_key].as_u64().unwrap());
        }
        if let Some(license) = row.get("historicalLicense") {
            for (path_key, hash_key) in [
                ("rawPath", "historicalSHA256"),
                ("manifestPath", "manifestSHA256"),
                ("helperPath", "helperSHA256"),
            ] {
                actual_dependency(
                    license[path_key].as_str().unwrap(),
                    Some(license[hash_key].as_str().unwrap()),
                );
            }
        }
        let diagnostic = &row["typedDiagnostic"];
        assert_eq!(diagnostic["sourceSHA256"], row["currentSHA256"]);
        assert_eq!(
            diagnostic["profileFlags"],
            serde_json::json!([
                "--target",
                "rust",
                "--skip-zk",
                "--rust-runtime-root",
                "SOURCE_ROOT"
            ])
        );
        assert!(matches!(diagnostic["exit"].as_i64(), Some(1 | 255)));
        let stderr = diagnostic["stderr"]
            .as_str()
            .expect("fresh exact refusal stderr");
        assert!(!stderr.is_empty());
        let tokens = row["purposeSubstrings"].as_array().unwrap();
        assert!(
            !tokens.is_empty()
                && tokens.iter().all(|token| stderr
                    .to_ascii_lowercase()
                    .contains(&token.as_str().unwrap().to_ascii_lowercase())),
            "fresh refusal diagnostic purpose differs"
        );
        let stdout = diagnostic["stdout"]
            .as_str()
            .expect("fresh exact refusal stdout");
        if row["family"] == "stateful_product_vector_widening" {
            assert_eq!(stdout, row["originalOwnerLaw"]["stdout"].as_str().unwrap());
        }
    }
    for name in [
        "tools/compact-rust-backend/historical_source_licenses.py",
        "tools/compact-rust-backend/tests/historical-source-licenses.json",
        "tools/compact-rust-backend/tests/stateful_product_vector_widening/frontend-refusals.json",
    ] {
        actual_dependency(name, None);
    }
    drop(actual_dependency);
    // Python guard Source is a compile-time dependency without a recursive table/helper self hash.
    // Exact clean Source admission and proof-wrapper prebuild hashes bind these actual whole files.
    for name in [
        "tools/compact-rust-backend/current_vector_family_sources.py",
        "tools/compact-rust-backend/current_strict_sources.py",
    ] {
        let path = physical(&root, name, true);
        println!("cargo::rerun-if-changed={}", path.display());
        inputs.insert(name.to_owned(), path);
    }

    let donor_table = bind(&root, &activation["diagnosticDonorTable"], &mut inputs);
    let donors: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&donor_table).unwrap()).unwrap();
    assert_eq!(donors["schema"], "finite-fold-vector-diagnostic-donor/v1");
    let donors = donors["entries"].as_array().unwrap();
    assert_eq!(donors.len(), 1);
    collect(&root, &donors[0], &mut inputs);
    let observation = bind(&root, &donors[0]["freshModelObservation"], &mut inputs);
    let model: serde_json::Value =
        serde_json::from_slice(&std::fs::read(observation).unwrap()).unwrap();
    assert_eq!(
        model["schema"],
        "fold-length16-diagnostic-model-observation/v1"
    );
    assert_eq!(model["sourceSHA256"], donors[0]["current"]["sha256"]);
    assert_eq!(
        model["mutantSHA256"],
        donors[0]["mutation"]["currentMutantSHA256"]
    );
    assert_eq!(model["profileFlags"], donors[0]["profileFlags"]);
    assert_eq!(model["circuit"], "run_field");
    assert!(model["k"].as_u64().unwrap() > 8 && model["rows"].as_u64().unwrap() > 0);
    assert_eq!(model["keysCreated"], false);
    assert_eq!(model["proofsCreated"], false);
    let generated = model["generatedInputs"].as_array().unwrap();
    assert!(!generated.is_empty());
    let names: BTreeSet<_> = generated
        .iter()
        .map(|pin| pin["path"].as_str().unwrap())
        .collect();
    assert_eq!(names.len(), generated.len());
    collect(&root, &model["generatedInputs"], &mut inputs);
    let donor_helper = "tools/compact-rust-backend/current_vector_diagnostic_sources.py";
    let path = physical(&root, donor_helper, true);
    println!("cargo::rerun-if-changed={}", path.display());
    inputs.insert(donor_helper.to_owned(), path);

    for key in [
        "freshProducerDescriptor",
        "nativeLegacyWorkflowBinding",
        "currentRefusalTable",
    ] {
        bind(&root, &activation[key], &mut inputs);
    }
    let declarations: BTreeSet<_> = entries
        .iter()
        .chain(retained)
        .map(|row| {
            (
                row["family"].as_str().unwrap(),
                row["name"].as_str().unwrap(),
            )
        })
        .collect();
    assert_eq!(
        declarations.len(),
        56,
        "duplicate vector-family source group"
    );
    let actual_groups: BTreeSet<_> = groups
        .iter()
        .map(|g| (g["family"].as_str().unwrap(), g["name"].as_str().unwrap()))
        .collect();
    assert_eq!(
        declarations, actual_groups,
        "exact vector-family source/golden bijection"
    );
    let mut generated = String::new();
    writeln!(
        generated,
        "const FAMILY_TABLE: &[u8] = {};",
        include(&epoch_table)
    )
    .unwrap();
    writeln!(generated, "const FAMILY_INPUTS: &[(&str, &[u8])] = &[").unwrap();
    for (name, path) in &inputs {
        writeln!(generated, "({name:?}, {}),", include(path)).unwrap();
    }
    writeln!(generated, "];\nconst FAMILY_BINDINGS: &[Binding] = &[").unwrap();
    for group in groups {
        let family = group["family"].as_str().unwrap();
        let name = group["name"].as_str().unwrap();
        let ir = bind(&root, &group["currentIR"], &mut inputs);
        let library = bind(&root, &group["currentGeneratedRust"], &mut inputs);
        let programs = group["currentPrograms"]
            .as_array()
            .expect("captured complete Programs");
        let dir_name = group["currentProgramDirectory"].as_str().unwrap();
        let directory = root.join(dir_name);
        let state = group["currentProgramDirectoryState"]
            .as_str()
            .expect("captured presence");
        if state == "absent" {
            assert!(programs.is_empty());
            let parent = physical(
                &root,
                Path::new(dir_name).parent().unwrap().to_str().unwrap(),
                false,
            );
            // Watch the existing physical parent for absence changes. The maintained
            // dependency qualifier requires every emitted rerun path to exist.
            println!("cargo::rerun-if-changed={}", parent.display());
            match std::fs::symlink_metadata(&directory) {
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                _ => panic!("captured absent Program directory changed"),
            }
        } else {
            assert_eq!(state, "present");
            physical(&root, dir_name, false);
            println!("cargo::rerun-if-changed={}", directory.display());
            let actual: BTreeSet<_> = std::fs::read_dir(&directory)
                .unwrap()
                .map(|p| p.unwrap().file_name())
                .collect();
            let expected: BTreeSet<_> = programs
                .iter()
                .map(|p| {
                    Path::new(p["path"].as_str().unwrap())
                        .file_name()
                        .unwrap()
                        .to_owned()
                })
                .collect();
            assert_eq!(actual, expected, "complete captured Program membership");
        }
        writeln!(generated, "Binding {{ family: {family:?}, name: {name:?}, ir: {}, library: {}, program_absent: {}, programs: &[", include(&ir), include(&library),state=="absent").unwrap();
        for pin in programs {
            let path = bind(&root, pin, &mut inputs);
            assert_eq!(path.parent(), Some(directory.as_path()));
            writeln!(
                generated,
                "({:?}, {}),",
                path.file_name().unwrap().to_str().unwrap(),
                include(&path)
            )
            .unwrap();
        }
        writeln!(
            generated,
            "], artifacts: {}, sdk: &[",
            if group["currentArtifacts"].is_null() {
                "None".to_owned()
            } else {
                format!(
                    "Some({})",
                    include(&bind(&root, &group["currentArtifacts"], &mut inputs))
                )
            }
        )
        .unwrap();
        let sdk = group["currentSdkFiles"]
            .as_array()
            .expect("complete captured SDK source pins");
        assert!(!sdk.is_empty());
        let mut sdk_names = BTreeSet::new();
        for row in sdk {
            let name = row["relative"].as_str().unwrap();
            assert!(
                Path::new(name)
                    .components()
                    .all(|p| matches!(p, Component::Normal(_)))
                    && !name.is_empty()
                    && sdk_names.insert(name)
            );
            let path = bind(&root, &row["pin"], &mut inputs);
            writeln!(generated, "({name:?}, {}),", include(&path)).unwrap();
        }
        writeln!(generated, "] }},").unwrap();
    }
    writeln!(generated, "];").unwrap();
    std::fs::write(
        PathBuf::from(std::env::var_os("OUT_DIR").unwrap()).join("current_vector_family_inputs.rs"),
        generated,
    )
    .unwrap();
    println!("cargo::rerun-if-changed={}", table.display());
    println!("cargo::rustc-env=COMPACT_VECTOR_FAMILY_COMPILED_EPOCH={epoch}");
    println!("cargo::rustc-cfg=compact_vector_family_current");
}

// A feature is availability only. Without an explicit epoch retain historical defaults.
#[cfg(feature = "current-readable-raw")]
fn stage_pr841_raw_members(
    root: &std::path::Path,
    out: &std::path::Path,
    roles: &[serde_json::Value],
    members: &[serde_json::Value],
) -> std::path::PathBuf {
    use sha2::{Digest, Sha256};
    use std::io::Write;
    assert_eq!(members.len(), 82, "complete PR841 RAW include roster");
    let mut kinds = [0usize; 3];
    let mut ids = std::collections::BTreeSet::new();
    let by_path: std::collections::BTreeMap<_, _> = roles
        .iter()
        .map(|role| (role["path"].as_str().expect("RAW role path"), role))
        .collect();
    assert_eq!(by_path.len(), roles.len(), "distinct PR841 RAW roles");
    let parent = out.join("current_raw");
    if let Err(error) = std::fs::create_dir(&parent) {
        assert_eq!(error.kind(), std::io::ErrorKind::AlreadyExists);
    }
    assert!(
        std::fs::symlink_metadata(&parent)
            .expect("RAW cache parent")
            .file_type()
            .is_dir(),
        "ordinary RAW cache parent required"
    );
    let stage = (0..16)
        .find_map(|counter| {
            let nonce = std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos();
            let path = parent.join(format!("{}-{nonce}-{counter}", std::process::id()));
            match std::fs::create_dir(&path) {
                Ok(()) => Some(path),
                Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => None,
                Err(error) => panic!("create exclusive RAW cache: {error}"),
            }
        })
        .expect("exclusive PR841 RAW cache directory");
    assert!(stage.is_absolute(), "absolute PR841 RAW cache required");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&stage, std::fs::Permissions::from_mode(0o700))
            .expect("private PR841 RAW cache directory");
    }
    let mut cached = std::collections::BTreeSet::new();
    for member in members {
        let object = member.as_object().expect("structured PR841 RAW member");
        assert_eq!(
            object
                .keys()
                .map(String::as_str)
                .collect::<std::collections::BTreeSet<_>>(),
            std::collections::BTreeSet::from(["id", "kind", "pin"]),
            "exact PR841 RAW member fields"
        );
        let kind = member["kind"].as_str().expect("RAW member kind");
        let index = match kind {
            "owner" => 0,
            "family" => 1,
            "metadata" => 2,
            _ => panic!("unknown PR841 RAW member kind"),
        };
        kinds[index] += 1;
        let id = member["id"].as_str().expect("RAW member ID");
        assert!(ids.insert((kind, id)), "duplicate PR841 RAW member ID");
        assert!(index != 2 || id == "shared", "unknown PR841 RAW metadata");
        let pin = &member["pin"];
        let name = pin["path"].as_str().expect("RAW member path");
        assert_eq!(
            by_path.get(name),
            Some(&pin),
            "RAW member differs from signed role"
        );
        let (_, bytes) = read_current_raw_pin(root, pin);
        let digest = pin["sha256"].as_str().expect("RAW member digest");
        assert_eq!(digest.len(), 64, "bounded RAW cache name");
        assert!(
            digest
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        );
        let staged = stage.join(digest);
        if cached.insert(digest) {
            let mut file = std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&staged)
                .expect("create new PR841 RAW cache member");
            file.write_all(&bytes)
                .expect("write PR841 RAW cache member");
            file.sync_all().expect("sync PR841 RAW cache member");
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                file.set_permissions(std::fs::Permissions::from_mode(0o444))
                    .expect("seal PR841 RAW cache member");
            }
        }
        let meta = std::fs::symlink_metadata(&staged).expect("staged RAW member metadata");
        assert!(
            meta.file_type().is_file(),
            "ordinary staged RAW member required"
        );
        let held = std::fs::read(&staged).expect("read staged RAW member");
        assert_eq!(held, bytes, "staged PR841 RAW bytes differ");
        assert_eq!(format!("{:x}", Sha256::digest(&held)), digest);
    }
    assert_eq!(kinds, [25, 56, 1], "complete PR841 RAW include families");
    stage
}

// A feature is availability only. Without an explicit epoch retain historical defaults.
fn configure_current_readable_raw() {
    use std::path::PathBuf;
    println!("cargo::rustc-check-cfg=cfg(compact_pr841_raw_selected)");
    println!("cargo::rerun-if-env-changed=COMPACT_CURRENT_READABLE_RAW_EPOCH");
    let marker = std::env::var_os("COMPACT_CURRENT_READABLE_RAW_EPOCH");
    if marker.is_none() {
        // Cargo supplies OUT_DIR. Original stdlib-only admission controls may
        // execute this build script directly and need no generated include.
        if let Some(out) = std::env::var_os("OUT_DIR") {
            let destination = PathBuf::from(out).join("current_readable_raw.rs");
            std::fs::write(destination, "const CURRENT_RAW_BINDINGS: &[RawBinding] = &[];\n#[cfg(compact_vector_family_current)]\nconst CURRENT_RAW_SDK_BINDINGS: &[RawSdkBinding] = &[];\n#[cfg(compact_vector_family_current)]\nconst CURRENT_RAW_SDK_METADATA_OLD: &str = \"\";\n#[cfg(compact_vector_family_current)]\nconst CURRENT_RAW_SDK_METADATA: &[u8] = b\"\";\n").unwrap();
        }
        println!("cargo::rustc-env=COMPACT_CURRENT_READABLE_RAW_COMPILED_EPOCH=");
        return;
    }
    // Keep direct rustc compilation dependency-free unless the Cargo feature
    // was genuinely compiled. An environment marker cannot enable this code.
    #[cfg(not(feature = "current-readable-raw"))]
    panic!("current RAW marker requires compiled feature availability");
    #[cfg(feature = "current-readable-raw")]
    {
        use sha2::{Digest, Sha256};
        use std::process::Command;
        let destination = PathBuf::from(
            std::env::var_os("OUT_DIR").expect("current RAW selected build requires OUT_DIR"),
        )
        .join("current_readable_raw.rs");
        assert!(
            std::env::var_os("CARGO_FEATURE_CURRENT_READABLE_RAW").is_some(),
            "current RAW marker requires explicit feature availability"
        );
        let marker = marker
            .unwrap()
            .into_string()
            .expect("Unicode current RAW epoch required");
        let root = PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").unwrap())
            .parent()
            .unwrap()
            .parent()
            .unwrap()
            .to_owned();
        if marker.starts_with("pr841-runtime120-v1:") {
            // This branch has a distinct Root-signed input selector. A bare
            // marker or the RAW v3 output-only signature cannot reach Rust.
            let helper_pin = serde_json::json!({
                "path": "tools/compact-rust-backend/current_readable_raw_proof_runtime120.py",
                "bytes": 23720, "mode": "100644",
                "sha256": "7f211e561e9992b9d7023a66b4391b8638f770c5af6e90e89c692da43589a661"
            });
            let sibling_pins = pr841_raw_sibling_pins();
            let held_siblings: Vec<_> = sibling_pins
                .iter()
                .map(|pin| read_current_raw_pin(&root, pin))
                .collect();
            let (helper, held_inspect) = read_current_raw_pin(&root, &helper_pin);
            let inspect = run_pr841_raw_selector(
                &root,
                &helper,
                &held_inspect,
                &held_siblings,
                "--inspect-authority-json",
                None,
            );
            for pin in &sibling_pins {
                bind_current_raw_pin(&root, pin);
            }
            assert!(
                inspect.status.success(),
                "PR841 RAW proof-input authority refused: {}",
                String::from_utf8_lossy(&inspect.stderr)
            );
            let report: serde_json::Value =
                serde_json::from_slice(&inspect.stdout).expect("PR841 RAW inspection JSON");
            assert_eq!(
                report["schema"],
                "compact-pr841-runtime120-raw-proof-inspection/v1"
            );
            assert_eq!(
                report["grant"],
                "RAW_PROOF_AND_FORMATTED_COMPARISON_INPUT_SELECTION_ONLY"
            );
            let members = report["members"]
                .as_array()
                .expect("structured PR841 RAW include members");
            let roles = report["inputs"]
                .as_array()
                .expect("complete PR841 RAW roles");
            assert!(
                roles.len() >= 1055 && roles.len() <= 1200,
                "bounded PR841 RAW roles"
            );
            let mut seen = std::collections::BTreeSet::new();
            for role in roles {
                assert!(
                    seen.insert(role["path"].as_str().expect("PR841 RAW role path")),
                    "duplicate PR841 RAW role"
                );
                bind_current_raw_pin(&root, role);
            }
            assert!(
                roles.iter().any(|role| role == &helper_pin),
                "pinned PR841 reader missing"
            );
            let stage = stage_pr841_raw_members(
                &root,
                destination.parent().expect("RAW OUT_DIR"),
                roles,
                members,
            );
            let (emitter, held_emit) = read_current_raw_pin(&root, &helper_pin);
            assert_eq!(
                emitter, helper,
                "PR841 RAW selector path changed before emission"
            );
            for (pin, (path, body)) in sibling_pins.iter().zip(&held_siblings) {
                let (current, bytes) = read_current_raw_pin(&root, pin);
                assert_eq!(
                    (&current, &bytes),
                    (path, body),
                    "PR841 RAW sibling changed before emission"
                );
            }
            let emitted = run_pr841_raw_selector(
                &root,
                &emitter,
                &held_emit,
                &held_siblings,
                "--emit-rust",
                Some(&stage),
            );
            assert!(
                emitted.status.success(),
                "PR841 RAW bindings refused: {}",
                String::from_utf8_lossy(&emitted.stderr)
            );
            for pin in &sibling_pins {
                bind_current_raw_pin(&root, pin);
            }
            for role in roles {
                bind_current_raw_pin(&root, role);
            }
            let code = std::str::from_utf8(&emitted.stdout).expect("UTF-8 RAW bindings");
            assert_eq!(
                code.matches("include_bytes!(").count(),
                82,
                "complete staged PR841 RAW includes"
            );
            for member in members {
                let digest = member["pin"]["sha256"].as_str().unwrap();
                let staged = stage.join(digest);
                let quoted = serde_json::to_string(&staged.to_string_lossy().as_ref()).unwrap();
                assert!(
                    code.contains(&format!("include_bytes!({quoted})")),
                    "PR841 RAW include escaped staged bytes"
                );
                let actual = std::fs::read(&staged).expect("recheck staged PR841 RAW bytes");
                assert_eq!(
                    format!("{:x}", Sha256::digest(&actual)),
                    digest,
                    "staged PR841 RAW bytes changed before rustc"
                );
            }
            std::fs::write(destination, &emitted.stdout).unwrap();
            println!("cargo::rustc-cfg=compact_pr841_raw_selected");
            println!("cargo::rustc-env=COMPACT_CURRENT_READABLE_RAW_COMPILED_EPOCH={marker}");
            return;
        }
        // This caller runs first. Authenticate the fixed reader/wrapper and
        // every returned pin before invoking emission or accepting its bytes.
        let (inspection, _) = inspect_current_raw_authority(&root);
        for fixed in current_raw_fixed_pins() {
            bind_current_raw_pin(&root, &fixed);
        }
        let helper = root.join("tools/compact-rust-backend/current_readable_raw.py");
        let output = Command::new("python3")
            .arg("-I")
            .arg("-B")
            .arg(&helper)
            .arg("--emit-rust")
            .current_dir(&root)
            .output()
            .expect("run current RAW authority loader");
        assert!(
            output.status.success(),
            "current RAW authority refused: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        // Rebind all premises after the child and before accepting emitted
        // includes; watch declarations cover the same complete physical set.
        let _ = bind_current_raw_inspection(&root, &inspection);
        std::fs::write(destination, &output.stdout).unwrap();
        println!("cargo::rustc-env=COMPACT_CURRENT_READABLE_RAW_COMPILED_EPOCH={marker}");
    }
}
