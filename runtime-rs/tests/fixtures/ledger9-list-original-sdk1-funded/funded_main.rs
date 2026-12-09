// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
fn main(){std::panic::set_hook(Box::new(|_|eprintln!("REFUSED: FUNDED_ORIGINAL_PANIC")));
 if let Err(code)=ledger9_original_list_sdk1_funded_api::run_closed_funded_original(){eprintln!("{code}");std::process::exit(1);}}
