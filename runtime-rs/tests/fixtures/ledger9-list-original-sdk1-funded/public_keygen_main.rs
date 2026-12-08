// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
// Root must register the distinct library entry and bin after source review.
fn main() {
    match futures_executor::block_on(ledger9_original_list_sdk1_funded_api::run_public_original_list_keygen()) {
        Ok(bytes) => { use std::io::Write; if std::io::stdout().write_all(&bytes).is_err() { std::process::exit(1); } },
        Err(code) => { eprintln!("{code}"); std::process::exit(1); },
    }
}
