// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Actual signed local bootstrap. Separate private signing lane; no circuit proof.
use super::fee_setup::{BootstrapStage,public_stage};
use midnight_base_crypto::rng::SplittableRng;
use midnight_compact_runtime::ledger::DefaultDB;
use midnight_ledger::{dust::{DustActions,DustRegistration,DustPublicKey},error::MalformedTransaction,
    semantics::TransactionResult,structure::{ClaimKind,ClaimRewardsTransaction,Intent,
    OutputInstructionUnshielded,ProofMarker,ProofPreimageMarker,Signature,SystemTransaction,
    Transaction,SigningKey,STARS_PER_NIGHT},test_utilities::TestState,verify::WellFormedStrictness};
use midnight_storage::{arena::Sp,storage::HashMap};
use midnight_transient_crypto::commitment::{PedersenRandomness,PureGeneratorPedersen};
use rand::CryptoRng;
#[derive(Clone,Copy,PartialEq,Eq)]
pub(crate) enum Error { Tracing,Existing,Shape,Registration,WrongMessage,Reserve,Reward,Claim,Funding }
fn registration_policy()->WellFormedStrictness {
    let mut strict=WellFormedStrictness::default();strict.enforce_balancing=false;strict
}
fn registration_shape(i:&Intent<Signature,ProofPreimageMarker,PedersenRandomness,DefaultDB>,
    guaranteed_keys:usize,fallible_keys:usize,registration_keys:usize)->bool {
    guaranteed_keys==0 && fallible_keys==0 && registration_keys==1 &&
    i.guaranteed_unshielded_offer.is_none() && i.fallible_unshielded_offer.is_none()
    && i.actions.iter_deref().next().is_none() && i.dust_actions.as_ref().map(|d|
       d.registrations.iter().count()==1 && d.spends.iter().count()==0).unwrap_or(false)
}
pub(crate) async fn fund_one_fee_token_genuine<R:CryptoRng+SplittableRng,S:CryptoRng+SplittableRng>(
    state:&mut TestState<DefaultDB>,base:&mut R,signing:&mut S,
)->Result<Vec<BootstrapStage>,Error>{
    if !tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>()) {
        return Err(Error::Tracing);
    }
    if state.debug_print || !state.utxos.is_empty() || state.dust.utxos().next().is_some() {
        return Err(Error::Existing);
    }
    let mut stages=vec![public_stage(state,"initial")];
    let registration:DustRegistration<Signature,DefaultDB>=DustRegistration {allow_fee_payment:0,
        dust_address:Some(Sp::new(DustPublicKey::from(state.dust_key.clone()))),
        night_key:state.night_key.verifying_key(),signature:None};
    let mut intent:Intent<Signature,ProofPreimageMarker,PedersenRandomness,DefaultDB>=Intent::empty(base,state.time);
    intent.dust_actions=Some(Sp::new(DustActions {spends:vec![].into(),registrations:vec![registration].into(),ctime:state.time}));
    // Exact absent offers and ONE registration precede SDK zip-with-key-array.
    let guaranteed_keys:&[SigningKey]=&[];let fallible_keys:&[SigningKey]=&[];
    let registration_keys=std::slice::from_ref(&state.night_key);
    if !registration_shape(&intent,guaranteed_keys.len(),fallible_keys.len(),registration_keys.len()){
        return Err(Error::Shape);
    }
    let signed=intent.sign(signing,1,guaranteed_keys,fallible_keys,registration_keys)
        .map_err(|_|Error::Registration)?;
    let tx=Transaction::from_intents("local-test",HashMap::new().insert(1,signed));
    let sealed=tx.seal(signing.split());
    // SDK-owned local copy ONLY for the fixed wrong-message check. No opaque
    // context Clone, private raw serialization/hash/output or caller callback.
    let Transaction::Standard(mut bad_standard)=sealed.clone() else {return Err(Error::Shape);};
    if bad_standard.intents.size()!=1{return Err(Error::Shape);}
    let mut wrong=bad_standard.intents.get(&1).map(|p|(*p).clone()).ok_or(Error::Shape)?;
    let da=wrong.dust_actions.as_ref().ok_or(Error::Shape)?;
    let mut reg=da.registrations.iter().next().map(|r|(*r).clone()).ok_or(Error::Shape)?;
    reg.signature=Some(Sp::new(state.night_key.sign(signing,b"wrong saved parity registration message")));
    wrong.dust_actions=Some(Sp::new(DustActions {spends:da.spends.clone(),registrations:vec![reg].into(),ctime:da.ctime}));
    bad_standard.intents=bad_standard.intents.insert(1,wrong);
    let bad=Transaction::Standard(bad_standard);
    if !matches!(bad.well_formed(&state.ledger,registration_policy(),state.time),
        Err(MalformedTransaction::InvalidDustRegistrationSignature{..})) {return Err(Error::WrongMessage);}
    let applied=state.apply(&sealed,registration_policy()).map_err(|_|Error::Registration)?;
    if !matches!(applied,TransactionResult::Success(..)){return Err(Error::Registration);}
    stages.push(public_stage(state,"registration"));
    let amount=u128::max(5*STARS_PER_NIGHT,state.ledger.parameters.min_claimable_rewards());
    let owner=state.night_key.verifying_key();
    state.ledger=state.ledger.apply_system_tx(&SystemTransaction::DistributeReserve{amount},state.time)
        .map_err(|_|Error::Reserve)?.0;
    state.ledger=state.ledger.apply_system_tx(&SystemTransaction::DistributeNight(ClaimKind::Reward,
        vec![OutputInstructionUnshielded {amount,target_address:owner.clone().into(),nonce:base.r#gen()}]),state.time)
        .map_err(|_|Error::Reward)?.0;
    stages.push(public_stage(state,"distribution"));
    let claim:ClaimRewardsTransaction<(),DefaultDB>=ClaimRewardsTransaction {network_id:"local-test".into(),
        value:amount,owner,nonce:base.r#gen(),signature:(),kind:ClaimKind::Reward};
    let message=claim.erase_signatures().data_to_sign();
    let wrong=claim.add_signature(state.night_key.sign(signing,b"wrong saved parity reward message"));
    let bad:Transaction<Signature,ProofMarker,PureGeneratorPedersen,DefaultDB>=Transaction::ClaimRewards(wrong);
    if !matches!(bad.well_formed(&state.ledger,WellFormedStrictness::default(),state.time),
        Err(MalformedTransaction::IntentSignatureVerificationFailure)){return Err(Error::WrongMessage);}
    let signed=claim.add_signature(state.night_key.sign(signing,&message));
    let reward:Transaction<Signature,ProofMarker,PureGeneratorPedersen,DefaultDB>=Transaction::ClaimRewards(signed);
    let applied=state.apply(&reward,WellFormedStrictness::default()).map_err(|_|Error::Claim)?;
    if !matches!(applied,TransactionResult::Success(..)){return Err(Error::Claim);}
    stages.push(public_stage(state,"claim"));
    state.fast_forward(state.ledger.parameters.dust.time_to_cap());
    if state.utxos.size()!=1 || state.dust.utxos().count()!=1 || state.dust.wallet_balance(state.time)==0 {
        return Err(Error::Funding);
    }
    stages.push(public_stage(state,"mature"));Ok(stages)
}

#[cfg(test)]mod tests{
    use super::*;
    use rand::{SeedableRng,rngs::StdRng};
    #[test]fn genuine_public_bootstrap_has_exact_policy_and_wrong_message_checks(){
        let mut base=StdRng::seed_from_u64(0x47454e55494e4553);
        let mut signing=StdRng::seed_from_u64(0x5349474e50415249);
        let mut state:TestState<DefaultDB>=TestState::new(&mut base);
        let result=tracing::subscriber::with_default(tracing::subscriber::NoSubscriber::default(),||
            futures_executor::block_on(fund_one_fee_token_genuine(&mut state,&mut base,&mut signing)));
        let stages=result.map_err(|_|()).expect("PUBLIC_GENUINE_BOOTSTRAP");
        assert_eq!(stages.len(),5);assert!(super::super::fee_setup::stages_match(&stages,&stages));
        assert_eq!(stages[4].night_utxos,1);assert_eq!(stages[4].dust_utxos,1);assert!(stages[4].dust_balance>0);
        let mut expected=WellFormedStrictness::default();expected.enforce_balancing=false;
        assert_eq!(registration_policy(),expected);
    }
    #[test]fn signing_zip_shapes_reject_empty_and_extra_registration_before_sign(){
        let mut base=StdRng::seed_from_u64(0x5348415045474154);
        let state:TestState<DefaultDB>=TestState::new(&mut base);
        let mut intent:Intent<Signature,ProofPreimageMarker,PedersenRandomness,DefaultDB>=Intent::empty(&mut base,state.time);
        assert!(!registration_shape(&intent,0,0,1));
        let reg=||DustRegistration::<Signature,DefaultDB>{allow_fee_payment:0,
            dust_address:Some(Sp::new(DustPublicKey::from(state.dust_key.clone()))),
            night_key:state.night_key.verifying_key(),signature:None};
        intent.dust_actions=Some(Sp::new(DustActions{spends:vec![].into(),registrations:vec![reg(),reg()].into(),ctime:state.time}));
        assert!(!registration_shape(&intent,0,0,1));
        intent.dust_actions=Some(Sp::new(DustActions{spends:vec![].into(),registrations:vec![reg()].into(),ctime:state.time}));
        assert!(registration_shape(&intent,0,0,1));
        for (g,f,r) in [(1,0,1),(0,1,1),(0,0,0),(0,0,2)]{
            assert!(!registration_shape(&intent,g,f,r));
        }
    }
    #[test]fn public_stage_mutation_and_wrong_order_refuse(){
        let mk=|phase|BootstrapStage{phase,ledger_root:"PUBLIC_SYNTHETIC".into(),time:1,night_utxos:1,dust_utxos:1,dust_balance:1};
        let a=vec![mk("initial"),mk("registration"),mk("distribution"),mk("claim"),mk("mature")];
        for field in 0..5{
            let mut b=a.clone();match field{0=>b[4].ledger_root.push('x'),1=>b[4].time+=1,
                2=>b[4].night_utxos+=1,3=>b[4].dust_utxos+=1,_=>b[4].dust_balance+=1};
            assert!(!super::super::fee_setup::stages_match(&a,&b));
        }
        let mut b=a.clone();b.swap(1,2);assert!(!super::super::fee_setup::stages_match(&a,&b));
    }
}
