// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
fn main(){
    std::panic::set_hook(Box::new(|_|eprintln!("REFUSED: ORIGINAL_PROOF_WORKER_PANIC")));
    let r=std::panic::catch_unwind(||ledger9_original_list_sdk1_funded_api::run_closed_original_list_original_proof_worker());
    match r{Ok(Ok(()))=>{},Ok(Err(e))=>{eprintln!("{e}");std::process::exit(1)},Err(_)=>std::process::exit(1)}
}
