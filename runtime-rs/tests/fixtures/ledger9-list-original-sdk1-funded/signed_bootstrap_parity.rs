// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Synthetic PUBLIC-input SDK signature/prefix tests, not an activated actor.
//! No saved-role/material I/O, circuit provider/check/prove or application call.
use midnight_base_crypto::rng::SplittableRng;
use midnight_compact_runtime::ledger::DefaultDB;
use midnight_ledger::{dust::{DustActions,DustRegistration,DustPublicKey},
    error::MalformedTransaction,semantics::TransactionResult,
    structure::{ClaimKind,ClaimRewardsTransaction,Intent,OutputInstructionUnshielded,
        ProofMarker,ProofPreimageMarker,Signature,SystemTransaction,Transaction,STARS_PER_NIGHT},
    test_utilities::TestState,verify::WellFormedStrictness};
use midnight_storage::{arena::Sp,storage::HashMap};
use midnight_transient_crypto::commitment::{PedersenRandomness,PureGeneratorPedersen};
use rand::{SeedableRng,Rng,RngCore,rngs::StdRng};
use serde::Serialize;
#[derive(Clone,Copy)]enum Lane{UnitBaseline,RealSignatures}
#[derive(Debug,PartialEq,Eq,Serialize)]
struct PublicStage{phase:&'static str,ledger_root:String,time:u64,night_utxos:usize,dust_utxos:usize,dust_balance:u128}
fn observe(s:&TestState<DefaultDB>,phase:&'static str)->PublicStage{
    PublicStage{phase,ledger_root:format!("{:?}",s.ledger.state_hash()),time:s.time.to_secs(),
        night_utxos:s.utxos.size(),dust_utxos:s.dust.utxos().count(),dust_balance:s.dust.wallet_balance(s.time)}
}
fn strict_registration()->WellFormedStrictness{
    let mut s=WellFormedStrictness::default();s.enforce_balancing=false;s
}
fn quiet(){assert!(tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>()),"SYNTHETIC_LANE_NO_TRACING");}
fn apply_success<S,P,B>(state:&mut TestState<DefaultDB>,tx:&Transaction<S,P,B,DefaultDB>,strictness:WellFormedStrictness)
where S:midnight_ledger::structure::SignatureKind<DefaultDB>,P:midnight_ledger::structure::ProofKind<DefaultDB>,
 B:midnight_storage::Storable<DefaultDB>+midnight_serialize::Serializable+
   midnight_ledger::structure::PedersenDowngradeable<DefaultDB>+
   midnight_ledger::structure::BindingKind<S,P,DefaultDB>+midnight_serialize::Tagged {
    // Fixed nondata failure; never format an SDK transaction/error/private key.
    let r=state.apply(tx,strictness).map_err(|_|()).expect("SYNTHETIC_BOOTSTRAP_APPLY");
    assert!(matches!(r,TransactionResult::Success(..)),"SYNTHETIC_BOOTSTRAP_NOT_SUCCESS");
}
fn prefix(lane:Lane,base:&mut StdRng,signing:&mut StdRng)->Vec<PublicStage>{
    quiet();let mut state:TestState<DefaultDB>=TestState::new(base);
    let mut out=vec![observe(&state,"initial")];
    match lane{
        Lane::UnitBaseline=>{
            let reg:DustRegistration<(),DefaultDB>=DustRegistration{allow_fee_payment:0,
                dust_address:Some(Sp::new(DustPublicKey::from(state.dust_key.clone()))),
                night_key:state.night_key.verifying_key(),signature:None};
            let mut intent:Intent<(),ProofPreimageMarker,PedersenRandomness,DefaultDB>=Intent::empty(base,state.time);
            intent.dust_actions=Some(Sp::new(DustActions{spends:vec![].into(),registrations:vec![reg].into(),ctime:state.time}));
            let tx=Transaction::from_intents("local-test",HashMap::new().insert(1,intent));
            let mut s=strict_registration();s.verify_signatures=false;apply_success(&mut state,&tx,s);
        }
        Lane::RealSignatures=>{
            let reg:DustRegistration<Signature,DefaultDB>=DustRegistration{allow_fee_payment:0,
                dust_address:Some(Sp::new(DustPublicKey::from(state.dust_key.clone()))),
                night_key:state.night_key.verifying_key(),signature:None};
            let mut intent:Intent<Signature,ProofPreimageMarker,PedersenRandomness,DefaultDB>=Intent::empty(base,state.time);
            intent.dust_actions=Some(Sp::new(DustActions{spends:vec![].into(),registrations:vec![reg].into(),ctime:state.time}));
            assert!(intent.guaranteed_unshielded_offer.is_none()&&intent.fallible_unshielded_offer.is_none());
            assert_eq!(intent.dust_actions.as_ref().unwrap().registrations.iter().count(),1);
            let intent=intent.sign(signing,1,&[],&[],std::slice::from_ref(&state.night_key))
                .map_err(|_|()).expect("SYNTHETIC_REGISTRATION_SIGN");
            // from_intents accepts only the genuine unsealed SDK type. Seal
            // the complete transaction through the official API, signing lane only.
            let tx=Transaction::from_intents("local-test",HashMap::new().insert(1,intent));
            let sealed=tx.seal(signing.split());
            // COPY ONLY in this PUBLIC-known synthetic test-input lane. Sealed
            // StandardTransaction still carries aggregate binding_randomness;
            // Fixture adds no explicit raw transaction/private-field serialization,
            // hash or output; ordinary SDK internal serialization/hashing remains.
            let Transaction::Standard(mut bad_standard)=sealed.clone() else { panic!("SYNTHETIC_STANDARD_REQUIRED"); };
            assert_eq!(bad_standard.intents.size(),1);
            let mut wrong=bad_standard.intents.get(&1).map(|p|(*p).clone()).expect("SYNTHETIC_ORIGINAL_INTENT");
            let da=wrong.dust_actions.as_ref().expect("SYNTHETIC_REGISTRATION");
            let mut reg=da.registrations.iter().next().map(|r|(*r).clone()).expect("SYNTHETIC_REGISTRATION");
            reg.signature=Some(Sp::new(state.night_key.sign(signing,b"wrong synthetic registration message")));
            wrong.dust_actions=Some(Sp::new(DustActions{spends:da.spends.clone(),registrations:vec![reg].into(),ctime:da.ctime}));
            bad_standard.intents=bad_standard.intents.insert(1,wrong);
            let bad=Transaction::Standard(bad_standard);
            assert!(matches!(bad.well_formed(&state.ledger,strict_registration(),state.time),
                Err(MalformedTransaction::InvalidDustRegistrationSignature{..})),"SYNTHETIC_REGISTRATION_MUST_VERIFY");
            apply_success(&mut state,&sealed,strict_registration());
        }
    }
    out.push(observe(&state,"registration"));
    // Same exact base draw order as fee_setup: one reward nonce, one claim nonce.
    let amount=u128::max(5*STARS_PER_NIGHT,state.ledger.parameters.min_claimable_rewards());
    let owner=state.night_key.verifying_key();
    state.ledger=state.ledger.apply_system_tx(&SystemTransaction::DistributeReserve{amount},state.time)
        .map_err(|_|()).expect("SYNTHETIC_RESERVE").0;
    state.ledger=state.ledger.apply_system_tx(&SystemTransaction::DistributeNight(ClaimKind::Reward,
        vec![OutputInstructionUnshielded{amount,target_address:owner.clone().into(),nonce:base.r#gen()}]),state.time)
        .map_err(|_|()).expect("SYNTHETIC_REWARD").0;
    out.push(observe(&state,"distribution"));
    let claim:ClaimRewardsTransaction<(),DefaultDB>=ClaimRewardsTransaction{network_id:"local-test".into(),value:amount,
        owner,nonce:base.r#gen(),signature:(),kind:ClaimKind::Reward};
    match lane{
        Lane::UnitBaseline=>{
            // ClaimRewards has NO proof field. This exact official public variant
            // is the unchanged data returned by the old claim.prove clone branch;
            // no Proof value or proving call/provider is constructed here.
            let tx:Transaction<(),ProofMarker,PedersenRandomness,DefaultDB>=Transaction::ClaimRewards(claim);
            apply_success(&mut state,&tx,WellFormedStrictness::default());
        }
        Lane::RealSignatures=>{
            let message=claim.erase_signatures().data_to_sign();
            let wrong=claim.add_signature(state.night_key.sign(signing,b"wrong synthetic reward message"));
            let bad:Transaction<Signature,ProofMarker,PureGeneratorPedersen,DefaultDB>=Transaction::ClaimRewards(wrong);
            assert!(matches!(bad.well_formed(&state.ledger,WellFormedStrictness::default(),state.time),
                Err(MalformedTransaction::IntentSignatureVerificationFailure)),"SYNTHETIC_REWARD_MUST_VERIFY");
            let signed=claim.add_signature(state.night_key.sign(signing,&message));
            // Binding TYPE PureGeneratorPedersen executes the actual reward
            // signature closure. Claim variant itself contains no intent seal.
            let tx:Transaction<Signature,ProofMarker,PureGeneratorPedersen,DefaultDB>=Transaction::ClaimRewards(signed);
            apply_success(&mut state,&tx,WellFormedStrictness::default());
        }
    }
    out.push(observe(&state,"claim"));
    state.fast_forward(state.ledger.parameters.dust.time_to_cap());
    out.push(observe(&state,"mature"));out
}
#[test]fn genuine_signature_bootstrap_matches_synthetic_unit_prefix_or_refuses(){
    // PUBLIC synthetic test inputs only; no actual saved seed/opening, signing
    // role, material, VK, circuit, provider or private application frame is read.
    let mut a=StdRng::seed_from_u64(0x5349475052454649);
    let mut b=StdRng::seed_from_u64(0x5349475052454649);
    let mut unused=StdRng::seed_from_u64(0x424153454c494e45);
    let mut signatures=StdRng::seed_from_u64(0x5349474e4c414e45);
    let old=prefix(Lane::UnitBaseline,&mut a,&mut unused);
    let new=prefix(Lane::RealSignatures,&mut b,&mut signatures);
    assert_eq!(old,new,"SYNTHETIC_PREFIX_PARITY_FAILED_NO_AUTOFIX");
    let mut old_next=[0u8;32];let mut new_next=[0u8;32];a.fill_bytes(&mut old_next);b.fill_bytes(&mut new_next);
    assert!(old_next==new_next,"SYNTHETIC_NEXT_BASE_RNG_MISMATCH");old_next.fill(0);new_next.fill(0);
    // No RNG samples, signing keys, bindings, wallet or intent are output.
    println!("{}",serde_json::to_string(&serde_json::json!({"schema":"synthetic-signed-bootstrap-prefix-parity/v1",
        "public_stages":new,"next_32_test_rng_bytes_equal":true,"genuine_registration_and_reward_signature_refusals":true,
        "registration_balancing_exception":true,"actual_original_19_or_468_parity":false,
        "protected_read":false,"circuit_proof":false,"funded_original_application":false})).expect("SYNTHETIC_PUBLIC_OUTPUT"));
}
