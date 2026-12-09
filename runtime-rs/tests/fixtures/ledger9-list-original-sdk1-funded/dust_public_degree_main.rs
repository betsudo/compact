// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
fn main(){
    std::panic::set_hook(Box::new(|_|eprintln!("REFUSED: DUST_PUBLIC_DEGREE_PANIC")));
    match std::panic::catch_unwind(ledger9_original_list_sdk1_funded_api::run_original_list_public_dust_degree){
        Ok(Ok(()))=>{},Ok(Err(e))=>{eprintln!("{e}");std::process::exit(1)},
        Err(_)=>std::process::exit(1),
    }
}
