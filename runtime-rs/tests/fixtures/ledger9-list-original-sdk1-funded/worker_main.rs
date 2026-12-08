// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
fn main() {
    // No SDK panic payload/backtrace or private locals reach the public stream.
    std::panic::set_hook(Box::new(|_| eprintln!("REFUSED: CAPTURE_WORKER_PANIC")));
    let result=std::panic::catch_unwind(|| ledger9_original_list_sdk1_funded_api::run_closed_original_list_capture_worker());
    match result {
        Ok(Ok(())) => {},
        Ok(Err(code)) => { eprintln!("{code}"); std::process::exit(1); },
        Err(_) => std::process::exit(1),
    }
}
