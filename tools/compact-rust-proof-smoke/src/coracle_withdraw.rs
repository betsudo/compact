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
//! Original withdraw from offline seeded game/coin state, not a funded game lifecycle.
// Current CI consumes the declared typed companion. Historical fixture IR and
// original application assertions remain separate; this is a new source epoch.
use super::coracle_withdraw_support as support;
use super::local_v3_application as v3;
use super::positional_transaction::make_deploy;
use super::qualified_coin_funding as funding;
use super::*;
use compact_rust_test_center_coracle_fixture::{ledger_contract as c, ledger_slots as slots};
use midnight_compact_runtime as runtime;
use midnight_ledger::error::MalformedTransaction;
use midnight_zswap::{Input, Offer, Output};
use runtime::transaction::{
    OfferBackedObservedState, OfferBindingOptions, PersistentOutputAllocation, RecordedCall,
};

pub(super) fn run(root: &Path) -> Result<(), Box<dyn Error>> {
    for (red, reversed) in [(true, false), (false, true)] {
        run_order(root, red, reversed)?;
    }
    Ok(())
}
fn run_order(root: &Path, red: bool, reversed: bool) -> Result<(), Box<dyn Error>> {
    // Pair the complete original source before keys, seeded state or funding.
    // Proving-key provenance is qualified separately from source identity.
    counter_scenario::validate_ir(
        &std::fs::read(root.join("contract/compact-rust-ir.json"))?,
        include_str!(
            "../../compact-rust-backend/tests/current-typed-scenarios/coracle/compact-rust-ir.json"
        ),
    )?;
    v3::validate_pinned_artifacts_current(
        root,
        include_str!(
            "../../compact-rust-backend/tests/coracle-withdraw-current-typed-ledger9-artifacts.json"
        ),
        "typed:coracle-withdraw",
    )?;
    const NAME: &str = "withdraw";
    let stem = format!("coracle-withdraw-{}", if red { "red" } else { "blue" });
    let mut rng = StdRng::seed_from_u64(0x0206_0000 + u64::from(red));
    let mut settings = support::Settings {
        red,
        phase: if red {
            compact_rust_test_center_coracle_fixture::types::State::red_wins
        } else {
            compact_rust_test_center_coracle_fixture::types::State::blue_wins
        },
        ..Default::default()
    };
    let seeded = support::seeded(&settings)?;
    let deploy = make_deploy(root, NAME, seeded.query.state.get_ref().clone(), &mut rng)?;
    let address = deploy.address();
    let mut fees = funding::fee_funded_state_with_utxos(&mut rng, 2)?;
    let executor = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    let resolver = funding::fee_resolver(root, NAME)?;
    v3::apply_funded_deployment(
        root, &stem, &deploy, &mut fees, &mut rng, &executor, &resolver,
    )?;
    let coins = [(3, 42), (4, 17), (5, 19)].map(|(n, value)| {
        runtime::ledger::coin_info_from_compact(
            FixedBytes::new([n; 32]),
            FixedBytes::new([2; 32]),
            value,
        )
    });
    let genesis = coins
        .iter()
        .map(|coin| Output::new_contract_owned(&mut rng, coin, None, address))
        .collect::<Result<Vec<_>, _>>()?;
    let genesis: Offer<ProofPreimage, DefaultDB> = Offer::new(vec![], genesis, vec![]).unwrap();
    let (zswap, seed_indices) = fees.ledger.zswap.try_apply(&genesis, None)?;
    fees.ledger.zswap = midnight_storage_core::arena::Sp::new(
        zswap.post_block_update(fees.time, fees.ledger.parameters.global_ttl),
    );
    let qualified = coins.map(|coin| {
        coin.qualify(
            *seed_indices
                .get(&coin.commitment(&runtime::ledger::CoinRecipient::Contract(address)))
                .unwrap(),
        )
    });
    // The prior contract state is explicitly seeded with the authoritative genesis indices.
    let mut ctx = runtime::context::CircuitContext::from_contract_state(
        support::Private::default(),
        address,
        &deploy.initial_state,
    );
    for (slot, coin) in [
        (slots::pot, qualified[0]),
        (slots::red_deposit, qualified[1]),
        (slots::blue_deposit, qualified[2]),
    ] {
        let compact = support::coin(coin.nonce.0.0[0], coin.value, coin.mt_index);
        ctx = slot.write(ctx, compact)?.context;
    }
    let mut prior = deploy.initial_state.clone();
    prior.data = ctx.query.state;
    // The deployment commits to its original state and address. Seed the
    // explicit prior game fixture at that address before proving the call.
    fees.ledger.contract = fees.ledger.contract.insert(address, prior.clone());
    let ledger = fees.ledger.clone();
    let start = ledger.zswap.first_free;
    let selected = if red { 1 } else { 2 };
    let untouched = if red { 2 } else { 1 };
    let input = |rng: &mut StdRng, i: usize| {
        Input::new_contract_owned(
            rng,
            &qualified[i],
            Some(1),
            address,
            &ledger.zswap.coin_coms,
        )
    };
    let input0 = input(&mut rng, 0)?;
    let input1 = input(&mut rng, selected)?;
    let unspent = input(&mut rng, untouched)?.nullifier;
    let spent = [input0.nullifier, input1.nullifier];
    let (key, sent) = (1..=255)
        .find_map(|byte| {
            let key = runtime::ledger::CoinPublicKey(runtime::ledger::HashOutput([byte; 32]));
            let mut ctx = runtime::context::CircuitContext::from_contract_state(
                support::Private::default(),
                address,
                &prior,
            )
            .with_coin_public_key(key);
            ctx.set_zswap_output_start(start).unwrap();
            let out = c::withdraw(ctx, &support::Witness::new(settings.clone())).unwrap();
            let output = out.context.circuit_zswap().outputs();
            let sent = [output[0].coin, output[1].coin];
            let recipient = runtime::ledger::CoinRecipient::User(key);
            ((sent[0].commitment(&recipient) > sent[1].commitment(&recipient)) == reversed)
                .then_some((key, sent))
        })
        .ok_or("no recipient for desired normalized order")?;
    settings.key = Some(key.0.0);
    let outputs = sent
        .iter()
        .map(|coin| Output::new(&mut rng, coin, Some(1), &key, None))
        .collect::<Result<Vec<_>, _>>()?;
    let offer: Offer<ProofPreimage, DefaultDB> =
        Offer::new(vec![input0, input1], outputs, vec![]).unwrap();
    let (_, indices) = ledger.zswap.try_apply(&offer, None)?;
    let observe = || {
        ObservedContractState::new(
            address,
            prior.clone(),
            Observation {
                transaction_hash: [0; 32],
                block_hash: [0; 32],
                block_height: 0,
            },
        )
        .with_coin_public_key(key)
    };
    let bound = OfferBackedObservedState::with_options(
        observe(),
        &ledger,
        offer.clone(),
        OfferBindingOptions::default()
            .with_output_allocation(PersistentOutputAllocation::CanonicalOfferIndices)
            .with_wholly_fallible_offer(std::num::NonZeroU16::MIN),
    )?;
    let native = c::withdraw(
        bound
            .observed()
            .circuit_context(support::Private::default()),
        &support::Witness::new(settings.clone()),
    )?;
    let recorded = c::recorded::withdraw(
        bound
            .observed()
            .circuit_context(support::Private::default()),
        &support::Witness::new(settings.clone()),
    )?;
    assert_eq!(
        native.context.query.state,
        recorded.execution.context.query.state
    );
    assert_eq!(
        native.context.query.effects,
        recorded.execution.context.query.effects
    );
    assert_eq!(
        native.context.circuit_zswap(),
        recorded.execution.context.circuit_zswap()
    );
    assert_eq!(native.gas_cost, recorded.execution.gas_cost);
    assert_eq!(
        native.private_transcript_outputs,
        recorded.execution.private_transcript_outputs
    );
    assert_eq!(native.result, recorded.execution.result);
    assert_eq!(recorded.execution.context.query.state, prior.data);
    assert_eq!(recorded.execution.private_transcript_outputs.len(), 8);
    assert_eq!(recorded.execution.context.private_state.calls, 2);
    let actual = recorded
        .execution
        .context
        .circuit_zswap()
        .outputs()
        .iter()
        .map(|o| o.provisional_index)
        .collect::<Vec<_>>();
    assert_eq!(
        actual,
        if reversed {
            vec![start + 1, start]
        } else {
            vec![start, start + 1]
        }
    );
    assert_eq!(
        recorded.execution.context.circuit_zswap().next_index(),
        start + 2
    );
    assert_eq!(
        recorded.execution.context.query.call_context.com_indices,
        indices
    );
    let verifier = v3::read_verifier(root, NAME)?;
    let call = RecordedCall::new(bound.observed(), recorded, NAME, ());
    let prepared = bound.prepare(call, verifier.clone(), Fr::from(0u64))?;
    assert!(prepared.prototype().guaranteed_public_transcript.is_none());
    assert!(prepared.prototype().fallible_public_transcript.is_some());
    let sealed = v3::prove_funded_offer(
        root,
        (NAME, &stem),
        prepared,
        &mut fees,
        &mut rng,
        &verifier,
        |tx| {
            let Transaction::Standard(structure) = tx else {
                return Err("expected standard Coracle withdraw transaction".into());
            };
            assert!(structure.guaranteed_coins.is_none());
            assert_eq!(structure.fallible_coins.iter().count(), 1);
            assert_eq!(*structure.fallible_coins.get(&1).unwrap(), offer);
            Ok(())
        },
    )?;
    let mut sealed_bytes = Vec::new();
    tagged_serialize(&sealed, &mut sealed_bytes)?;
    v3::write_new(
        root.join(format!("withdraw-{red}-sealed.bin")),
        &sealed_bytes,
    )?;
    let Transaction::Standard(structure) = &sealed else {
        panic!("standard transaction");
    };
    assert!(structure.guaranteed_coins.is_none());
    assert_eq!(structure.fallible_coins.iter().count(), 1);
    assert_eq!(
        structure.fallible_coins.get(&1).unwrap().erase_proofs(),
        offer.erase_proofs()
    );
    assert_eq!(structure.intents.iter().count(), 2);
    let dust_row = structure
        .intents
        .iter()
        .find(|row| *row.0 != 1)
        .expect("separate Dust intent");
    let dust_intent = &dust_row.1;
    assert!(dust_intent.actions.is_empty());
    assert!(dust_intent.dust_actions.is_some());
    assert!(dust_intent.guaranteed_unshielded_offer.is_none());
    assert!(dust_intent.fallible_unshielded_offer.is_none());
    assert!(structure.intents.contains_key(&1));
    // Moving already-proven segment-1 coins to guaranteed placement violates
    // their proof binding. The separate original segment-0 offer failure
    // (NullifiersNEClaimedNullifiers) is retained in the ADR206 evidence.
    let mut misplaced = structure.clone();
    misplaced.guaranteed_coins = Some(midnight_storage_core::arena::Sp::new(
        (*misplaced.fallible_coins.get(&1).unwrap()).clone(),
    ));
    misplaced.fallible_coins = HashMap::new();
    let bad = Transaction::Standard(misplaced)
        .well_formed(&ledger, WellFormedStrictness::default(), fees.time)
        .err()
        .ok_or("misplaced withdrawal unexpectedly valid")?;
    assert!(
        matches!(
            bad,
            MalformedTransaction::Zswap(midnight_zswap::error::MalformedOffer::InvalidProof(_))
        ),
        "{bad:?}"
    );
    println!("wrong guaranteed placement rejected exactly: {bad:?}");
    let verified = sealed.well_formed(&ledger, WellFormedStrictness::default(), fees.time)?;
    let context = TransactionContext {
        ref_state: ledger.clone(),
        block_context: BlockContext {
            tblock: fees.time,
            last_block_time: fees.time,
            ..BlockContext::default()
        },
        whitelist: None,
    };
    // Simulate a concurrent public-state change before application. Guaranteed
    // Dust/replay processing may persist; the whole fallible offer must roll back.
    let mut failed_before = ledger.clone();
    let changed = slots::state
        .write(
            runtime::context::CircuitContext::from_contract_state((), address, &prior),
            compact_rust_test_center_coracle_fixture::types::State::no_game,
        )?
        .context
        .query
        .state;
    let mut changed_contract = prior.clone();
    changed_contract.data = changed.clone();
    failed_before.contract = failed_before.contract.insert(address, changed_contract);
    let (failed_after, failure) = failed_before.apply(&verified, &context);
    if let TransactionResult::PartialSuccess(phases, _) = &failure {
        println!("fallible withdrawal after changed public state: {phases:?}");
    }
    assert!(
        matches!(failure, TransactionResult::PartialSuccess(ref phases, _) if phases.get(&0).is_some_and(Result::is_ok) && matches!(phases.get(&1), Some(Err(midnight_ledger::error::TransactionInvalid::Transcript(
            midnight_onchain_runtime::error::TranscriptRejected::Execution(
                midnight_onchain_runtime::vm_error::OnchainProgramError::ReadMismatch { .. }
            )
        )))))
    );
    assert_eq!(failed_after.zswap, failed_before.zswap);
    assert_eq!(failed_after.contract.get(&address).unwrap().data, changed);
    assert_ne!(failed_after.dust, failed_before.dust);
    assert_ne!(
        failed_after.replay_protection,
        failed_before.replay_protection
    );
    let (updated, outcome) = ledger.apply(&verified, &context);
    assert!(
        matches!(outcome, TransactionResult::Success(_)),
        "{outcome:?}"
    );

    assert_eq!(updated.contract.get(&address).unwrap().data, prior.data);
    assert_eq!(
        updated.contract.get(&address).unwrap().operations,
        prior.operations
    );
    assert_eq!(updated.zswap.first_free, start + 2);
    for (i, coin) in sent.iter().enumerate() {
        let com = coin.commitment(&runtime::ledger::CoinRecipient::User(key));
        assert_eq!(
            updated
                .zswap
                .coin_coms
                .index(actual[i])
                .map(|(hash, owner)| (hash, owner.as_ref().map(|o| **o))),
            Some((com.0, None))
        );
    }
    for nullifier in spent {
        assert!(updated.zswap.nullifiers.contains_key(&nullifier));
    }
    assert!(!updated.zswap.nullifiers.contains_key(&unspent));
    assert!(
        matches!(updated.zswap.try_apply(&offer,None),Err(midnight_zswap::error::TransactionInvalid::NullifierAlreadyPresent(found)) if spent.contains(&found))
    );
    v3::check_offer_replay(root, &stem, &updated, &verified, context)?;
    println!(
        "original Coracle.withdraw red={red}, reversed={reversed}: two full-value inputs/outputs, default strict proof/apply, unchanged Cells and untouched deposit, exact replay nullifier rejection; offline seeded prior game/coins with separate Dust"
    );
    Ok(())
}

#[cfg(test)]
mod source_binding_tests {
    use super::*;

    #[test]
    fn exact_complete_source_ir_is_accepted() {
        let retained = compact_rust_test_center_coracle_fixture::RETAINED_IR;
        counter_scenario::validate_ir(retained.as_bytes(), retained).unwrap();
    }

    #[test]
    fn all_selected_cases_reject_missing_and_changed_ir_before_setup() {
        let root = std::env::temp_dir().join(format!(
            "compact-withdraw-source-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        assert!(!root.exists());
        for red in [true, false] {
            let error = run_order(&root, red, !red).unwrap_err();
            assert_eq!(
                error.downcast_ref::<io::Error>().unwrap().kind(),
                io::ErrorKind::NotFound
            );
            assert!(!root.exists());
        }
        std::fs::create_dir_all(root.join("contract")).unwrap();
        let mut changed: serde_json::Value =
            serde_json::from_str(compact_rust_test_center_coracle_fixture::RETAINED_IR).unwrap();
        let other = changed["stateful_circuits"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .find(|circuit| circuit["name"] != "withdraw")
            .unwrap();
        other["name"] = serde_json::json!("wrong-source");
        let bytes = serde_json::to_vec(&changed).unwrap();
        let path = root.join("contract/compact-rust-ir.json");
        std::fs::write(&path, &bytes).unwrap();
        for red in [true, false] {
            assert_eq!(
                run_order(&root, red, !red).unwrap_err().to_string(),
                "Proof artifact IR differs from the generated source fixture"
            );
            assert!(!root.join("keys").exists());
            assert_eq!(std::fs::read(&path).unwrap(), bytes);
        }
        std::fs::remove_dir_all(root).unwrap();
    }
}
