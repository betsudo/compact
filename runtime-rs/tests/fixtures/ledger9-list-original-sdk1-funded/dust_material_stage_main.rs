// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
fn main(){
    std::panic::set_hook(Box::new(|_|eprintln!("REFUSED: DUST_MATERIAL_STAGE_PANIC")));
    if let Err(code)=ledger9_original_list_sdk1_funded_api::run_closed_dust_material_staging(){
        eprintln!("{code}");std::process::exit(1);
    }
}
