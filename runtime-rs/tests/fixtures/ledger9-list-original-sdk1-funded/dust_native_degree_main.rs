// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
fn main() {
    std::panic::set_hook(Box::new(|_| eprintln!("REFUSED: DUST_NATIVE_DEGREE_PANIC")));
    if let Err(code)=ledger9_original_list_sdk1_funded_api::run_closed_dust_native_degree() {
        eprintln!("{code}");std::process::exit(1);
    }
}
