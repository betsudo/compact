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
fn main() {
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

#[cfg(not(feature = "extended-current-api"))]
fn configure_current_extended_epoch() {
    println!("cargo::rustc-check-cfg=cfg(compact_extended_current_api)");
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_API_SOURCE_EPOCH");
    println!("cargo::rustc-env=COMPACT_EXTENDED_COMPILED_EPOCH=");
    assert!(
        std::env::var_os("COMPACT_EXTENDED_API_SOURCE_EPOCH").is_none(),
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

#[cfg(feature = "extended-current-api")]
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
    println!("cargo::rerun-if-env-changed=COMPACT_EXTENDED_API_SOURCE_EPOCH");
    println!("cargo::rustc-env=COMPACT_EXTENDED_COMPILED_EPOCH=");
    let out = PathBuf::from(std::env::var_os("OUT_DIR").expect("Cargo OUT_DIR"));
    let output = out.join("current_extended_inputs.rs");
    std::fs::write(
        &output,
        "const EXTENDED_TABLE: &[u8] = &[];\nconst EXTENDED_INPUTS: &[(&str, &[u8])] = &[];\n",
    )
    .unwrap();
    let Some(marker) = std::env::var_os("COMPACT_EXTENDED_API_SOURCE_EPOCH") else {
        return;
    };
    assert!(
        std::env::var_os("CARGO_FEATURE_EXTENDED_CURRENT_API").is_some(),
        "extended epoch requires explicit extended-current-api SDK feature"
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
    let mut code = format!(
        "const EXTENDED_TABLE: &[u8] = include_bytes!({:?});\nconst EXTENDED_INPUTS: &[(&str, &[u8])] = &[\n",
        table
    );
    for (name, path) in &inputs {
        writeln!(&mut code, "    ({:?}, include_bytes!({:?})),", name, path).unwrap();
    }
    code.push_str("];\n");
    std::fs::write(&output, code).unwrap();
    std::fs::write(
        out.join("current-extended-dependency-inputs.json"),
        serde_json::to_vec_pretty(&inputs.keys().collect::<Vec<_>>()).unwrap(),
    )
    .unwrap();
    println!("cargo::rustc-env=COMPACT_EXTENDED_COMPILED_EPOCH={expected}");
    println!("cargo::rustc-cfg=compact_extended_current_api");
}
