// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Explicit SDK1 single-fee-token setup, ported from released test_utilities.rs
//! dust_generation_register/reward_night/give_fee_token. No default resolver.
use midnight_base_crypto::rng::SplittableRng;
use midnight_compact_runtime::ledger::DefaultDB;
use midnight_ledger::{
    dust::{DustActions, DustPublicKey, DustRegistration},
    prove::Resolver as LedgerResolver,
    semantics::TransactionResult,
    structure::{ClaimKind, ClaimRewardsTransaction, Intent, OutputInstructionUnshielded,
                ProofPreimageMarker, SystemTransaction, Transaction, STARS_PER_NIGHT},
    test_utilities::TestState,
    verify::WellFormedStrictness,
};
use midnight_onchain_runtime::cost_model::INITIAL_COST_MODEL;
use midnight_storage::{arena::Sp, storage::HashMap};
use midnight_transient_crypto::{
    commitment::PedersenRandomness,
    curve::Fr,
    proofs::{Proof, ProofPreimage, ProvingProvider, Resolver},
};
use rand::CryptoRng;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum FeeSetupError { ExistingFunds, DebugOutput, Registration, Reserve, Reward, Claim, Funding }

// ClaimRewards has no circuit. Even accidental dispatch to a circuit refuses
// before check/prove; no RNG, params or network/default provider is constructed.
struct RefuseCircuitProofs<'a> { resolver: &'a LedgerResolver }
impl ProvingProvider for RefuseCircuitProofs<'_> {
    async fn check(&self, _preimage: &ProofPreimage) -> Result<Vec<Option<usize>>, anyhow::Error> {
        Err(anyhow::anyhow!("FEE_SETUP_CIRCUIT_CHECK_FORBIDDEN"))
    }
    async fn prove(self, _preimage: &ProofPreimage, _binding: Option<Fr>)
        -> Result<Proof, anyhow::Error>
    {
        Err(anyhow::anyhow!("FEE_SETUP_CIRCUIT_PROOF_FORBIDDEN"))
    }
    fn split(&mut self) -> Self { Self { resolver: self.resolver } }
    fn resolver(&self) -> &impl Resolver { self.resolver }
}

#[derive(Clone, PartialEq, Eq, serde::Serialize)]
pub(crate) struct BootstrapStage {
    pub(crate) phase: &'static str, pub(crate) ledger_root:String, pub(crate) time:u64,
    pub(crate) night_utxos:usize, pub(crate) dust_utxos:usize, pub(crate) dust_balance:u128,
}
pub(crate) fn public_stage(state:&TestState<DefaultDB>, phase:&'static str)->BootstrapStage {
    BootstrapStage { phase,ledger_root:format!("{:?}",state.ledger.state_hash()),time:state.time.to_secs(),
        night_utxos:state.utxos.size(),dust_utxos:state.dust.utxos().count(),
        dust_balance:state.dust.wallet_balance(state.time) }
}
// Exact five public observations only, never a private state/RNG callback.
pub(crate) fn stages_match(a:&[BootstrapStage],b:&[BootstrapStage])->bool {
    let phases=["initial","registration","distribution","claim","mature"];
    a.len()==5 && b.len()==5 && a.iter().zip(phases).all(|(s,p)|s.phase==p) && a==b
}

/// Root supplies a fresh TestState, source-owned RNG and explicit closed
/// resolver under NEW finite generation/funding/capture authority. This is
/// genuine local SDK fee setup, not mainnet funding or the later application
/// of the original contract transaction. No generic count/amount/path override.
/// Partial failure may mutate state/consume randomness: retain it; never retry.
pub(crate) async fn fund_one_fee_token<R: CryptoRng + SplittableRng>(
    state: &mut TestState<DefaultDB>, rng: &mut R, resolver: &LedgerResolver,
) -> Result<(), FeeSetupError> {
    fund_one_fee_token_observed(state,rng,resolver).await.map(|_|())
}
// Same original operations and RNG draw order; PUBLIC root observations only.
pub(crate) async fn fund_one_fee_token_observed<R: CryptoRng + SplittableRng>(
    state: &mut TestState<DefaultDB>, rng: &mut R, resolver: &LedgerResolver,
) -> Result<Vec<BootstrapStage>, FeeSetupError> {
    if state.debug_print { return Err(FeeSetupError::DebugOutput); }
    if !state.utxos.is_empty() || state.dust.utxos().next().is_some() {
        return Err(FeeSetupError::ExistingFunds);
    }
    let mut stages=vec![public_stage(state,"initial")];
    // Same public registration as SDK dust_generation_register. Its bootstrap
    // relaxations are explicit and NEVER claimed as default-strict contract
    // application credit. No signing/private key bytes leave the supplied state.
    let registration: DustRegistration<(), DefaultDB> = DustRegistration {
        allow_fee_payment: 0,
        dust_address: Some(Sp::new(DustPublicKey::from(state.dust_key.clone()))),
        night_key: state.night_key.verifying_key(), signature: None,
    };
    let actions = DustActions {
        spends: vec![].into(), registrations: vec![registration].into(), ctime: state.time,
    };
    let mut intent: Intent<(), ProofPreimageMarker, PedersenRandomness, DefaultDB> =
        Intent::empty(rng, state.time);
    intent.dust_actions = Some(Sp::new(actions));
    let registration_tx = Transaction::from_intents("local-test", HashMap::new().insert(1, intent));
    let mut registration_strictness = WellFormedStrictness::default();
    registration_strictness.enforce_balancing = false;
    registration_strictness.verify_signatures = false;
    let registration_result = state.apply(&registration_tx, registration_strictness)
        .map_err(|_| FeeSetupError::Registration)?;
    if !matches!(registration_result, TransactionResult::Success(..)) {
        return Err(FeeSetupError::Registration);
    }

    stages.push(public_stage(state,"registration"));
    // SDK reward_night's real reserve/distribution sequence, exactly one output.
    let amount = u128::max(5 * STARS_PER_NIGHT, state.ledger.parameters.min_claimable_rewards());
    let owner = state.night_key.verifying_key();
    let reserve = SystemTransaction::DistributeReserve { amount };
    state.ledger = state.ledger.apply_system_tx(&reserve, state.time)
        .map_err(|_| FeeSetupError::Reserve)?.0;
    let reward = SystemTransaction::DistributeNight(ClaimKind::Reward,
        vec![OutputInstructionUnshielded {
            amount, target_address: owner.clone().into(), nonce: rng.r#gen(),
        }]);
    state.ledger = state.ledger.apply_system_tx(&reward, state.time)
        .map_err(|_| FeeSetupError::Reward)?.0;

    stages.push(public_stage(state,"distribution"));
    let claim: Transaction<(), ProofPreimageMarker, PedersenRandomness, DefaultDB> =
        Transaction::ClaimRewards(ClaimRewardsTransaction {
            network_id: "local-test".into(), value: amount, owner,
            nonce: rng.r#gen(), signature: (), kind: ClaimKind::Reward,
        });
    // Official Transaction::prove's ClaimRewards branch simply clones this
    // public claim into the proven marker. No Proof exists or is manufactured;
    // unlike tx_prove, there is no environment selection or mock_prove sidepath.
    let claim = claim.prove(RefuseCircuitProofs { resolver }, &INITIAL_COST_MODEL).await
        .map_err(|_| FeeSetupError::Claim)?;
    // SDK bootstrap uses SignatureKind<()> above: its verifier always returns
    // true. Default strictness here therefore DOES NOT authenticate a genuine
    // reward signature. Admit this unit-signature bootstrap and registration
    // exceptions separately; no mainnet/reward-signature/default-strict-original
    // transaction credit follows. The original contract transaction must use
    // proper Signature, real contract/Dust proofs and default strictness.
    let claim_result = state.apply(&claim, WellFormedStrictness::default())
        .map_err(|_| FeeSetupError::Claim)?;
    if !matches!(claim_result, TransactionResult::Success(..)) {
        return Err(FeeSetupError::Claim);
    }
    stages.push(public_stage(state,"claim"));
    // Same SDK time-to-cap progression as give_fee_token(1). TestState.apply
    // already performs its normal ten-second step after each successful apply.
    state.fast_forward(state.ledger.parameters.dust.time_to_cap());
    if state.utxos.size() != 1 || state.dust.utxos().count() != 1
        || state.dust.wallet_balance(state.time) == 0 {
        return Err(FeeSetupError::Funding);
    }
    stages.push(public_stage(state,"mature"));
    Ok(stages)
}
