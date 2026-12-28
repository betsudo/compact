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

//! Checked observed outcomes for a private generated external-call witness.
//!
//! This does not admit a proof, offer, or transaction. Source-expected selectors
//! belong to the caller circuit, not the observed execution claim here.

use super::*;
use crate::ledger::{HashOutput, QueryContext};
use midnight_coin_structure::coin::PublicAddress;
use midnight_ledger_v9::construct::communication_commitment;
use midnight_onchain_runtime::context::CallContext;

/// Read-only call site supplied by a recording frame, not a caller-built token.
#[doc(hidden)]
pub struct ExternalCallContext<'frame, D: DB = DefaultDB> {
    initial: &'frame QueryContext<D>,
    current: &'frame QueryContext<D>,
    initial_coin_public_key: Option<[u8; 32]>,
}

impl<'frame, D: DB> ExternalCallContext<'frame, D> {
    pub(crate) fn new(
        initial: &'frame QueryContext<D>,
        current: &'frame QueryContext<D>,
        initial_coin_public_key: Option<[u8; 32]>,
    ) -> Self {
        Self {
            initial,
            current,
            initial_coin_public_key,
        }
    }
}

/// A borrowed staged record, checked for this caller's initial recording.
/// Private fields prevent constructing a claim from source expectations. The
/// borrow keeps the staged callee immutable until the witness is consumed.
#[doc(hidden)]
pub struct ObservedExternalCallOutcome<'call, Output, D: DB = DefaultDB> {
    result: &'call Output,
    opening: Fr,
    address: ContractAddress,
    entry_point_hash: HashOutput,
    commitment: Fr,
    caller_initial: QueryContext<D>,
    caller_coin_public_key: Option<[u8; 32]>,
}

/// The selector, receiver and input supplied by the actual runtime dispatch.
/// The staged record must agree with all three before its outcome is observed.
#[doc(hidden)]
pub struct ExternalCallDispatch<'selector> {
    selector: &'selector str,
    receiver_address: ContractAddress,
    input: AlignedValue,
}

impl<'selector> ExternalCallDispatch<'selector> {
    pub fn new(
        selector: &'selector str,
        receiver_address: ContractAddress,
        input: impl Into<AlignedValue>,
    ) -> Self {
        Self {
            selector,
            receiver_address,
            input: input.into(),
        }
    }
}

#[derive(Debug)]
pub enum ExternalCallError {
    SelectorMismatch,
    ReceiverMismatch,
    InputMismatch,
    CallerSnapshotMismatch,
    CalleeSnapshotMismatch,
    CallerContextMismatch,
    CalleeContextMismatch,
    DifferentSnapshots,
    FinalContextMismatch,
    Observed(ObservedCallError),
    Recording(PrepareCallError),
}

impl fmt::Display for ExternalCallError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::SelectorMismatch => {
                f.write_str("external call selector differs from staged record")
            }
            Self::ReceiverMismatch => {
                f.write_str("external call receiver differs from staged record")
            }
            Self::InputMismatch => f.write_str("external call input differs from staged record"),
            Self::CallerSnapshotMismatch => f.write_str("external call caller snapshot mismatch"),
            Self::CalleeSnapshotMismatch => f.write_str("external call callee snapshot mismatch"),
            Self::CallerContextMismatch => f.write_str("external call caller context mismatch"),
            Self::CalleeContextMismatch => f.write_str("external call callee context mismatch"),
            Self::DifferentSnapshots => {
                f.write_str("external call observations use different snapshots")
            }
            Self::FinalContextMismatch => {
                f.write_str("external call final context differs from replay")
            }
            Self::Observed(error) => error.fmt(f),
            Self::Recording(error) => error.fmt(f),
        }
    }
}
impl Error for ExternalCallError {}

impl From<ExternalCallError> for crate::CompactError {
    fn from(error: ExternalCallError) -> Self {
        Self::InvalidLedgerCell(error.to_string())
    }
}

impl<'obs, Private, Output: Clone + Into<AlignedValue>, D: DB>
    RecordedCall<'obs, Private, Output, D>
{
    /// Check runtime dispatch values against the actual staged record before
    /// borrowing its outcome. This does not authenticate proof or finality.
    #[doc(hidden)]
    pub fn checked_external_outcome_for_dispatch<'call>(
        &'call self,
        site: ExternalCallContext<'_, D>,
        caller: &ObservedContractState<D>,
        ledger: &LedgerState<D>,
        verifier: &VerifierKey,
        opening: Fr,
        dispatch: ExternalCallDispatch<'_>,
    ) -> Result<ObservedExternalCallOutcome<'call, Output, D>, ExternalCallError> {
        if dispatch.selector != self.entry_point {
            return Err(ExternalCallError::SelectorMismatch);
        }
        if dispatch.receiver_address != self.observed.address {
            return Err(ExternalCallError::ReceiverMismatch);
        }
        if dispatch.input != self.input {
            return Err(ExternalCallError::InputMismatch);
        }
        self.checked_external_outcome(site, caller, ledger, verifier, opening)
    }

    /// Check actual staged dispatch data without consuming the callee record.
    ///
    /// `caller` and `ledger` are caller-supplied observations, not finality
    /// authentication. The installed operation/verifier and neutral replay are
    /// checked here; offer, proof-transport and transaction admission remain in
    /// final preparation. In particular, an installed sibling is not rejected
    /// because a caller's source circuit expected a different entrypoint.
    #[doc(hidden)]
    pub fn checked_external_outcome<'call>(
        &'call self,
        site: ExternalCallContext<'_, D>,
        caller: &ObservedContractState<D>,
        ledger: &LedgerState<D>,
        verifier: &VerifierKey,
        opening: Fr,
    ) -> Result<ObservedExternalCallOutcome<'call, Output, D>, ExternalCallError> {
        if ledger.contract.get(&caller.address) != Some(&caller.contract) {
            return Err(ExternalCallError::CallerSnapshotMismatch);
        }
        if ledger.contract.get(&self.observed.address) != Some(&self.observed.contract) {
            return Err(ExternalCallError::CalleeSnapshotMismatch);
        }
        let caller_initial = site.initial;
        if caller_initial.address != caller.address
            || caller_initial.call_context.own_address != caller.address
            || caller_initial.state.get_ref() != caller.contract.data.get_ref()
            || caller_initial.effects != Effects::default()
            || caller_initial.call_context.balance != caller.contract.balance
            || caller_initial.call_context.com_indices != caller.com_indices
            || site.initial_coin_public_key != caller.coin_public_key.map(|key| key.0.0)
            || site.current.address != caller_initial.address
            || !same_call_context(&site.current.call_context, &caller_initial.call_context)
        {
            return Err(ExternalCallError::CallerContextMismatch);
        }
        let initial = self.recorded.public.initial();
        if initial.call_context.own_address != self.observed.address
            || initial.call_context.caller != Some(PublicAddress::Contract(caller.address))
            || initial.effects != Effects::default()
            || initial.call_context.balance != self.observed.contract.balance
            || initial.call_context.com_indices != self.observed.com_indices
        {
            return Err(ExternalCallError::CalleeContextMismatch);
        }
        if caller.observation.block_hash != self.observed.observation.block_hash
            || caller.observation.block_height != self.observed.observation.block_height
            || !same_block_context(&caller_initial.call_context, &initial.call_context)
        {
            return Err(ExternalCallError::DifferentSnapshots);
        }
        self.checked_operation(verifier)
            .map_err(ExternalCallError::Observed)?;
        validate_recording_identity(&self.recorded.public, &self.recorded.execution)
            .map_err(ExternalCallError::Recording)?;
        let replay = replay_recording(&self.recorded.public, &self.recorded.execution)
            .map_err(ExternalCallError::Recording)?;
        if !same_replayed_query(&replay, &self.recorded.execution.context.query) {
            return Err(ExternalCallError::FinalContextMismatch);
        }
        // Use the actual staged input/output and actual installed entrypoint.
        // Exact private bytes are encoded separately by the recording frame.
        let commitment = communication_commitment(
            self.input.clone(),
            self.recorded.execution.result.clone().into(),
            opening,
        );
        Ok(ObservedExternalCallOutcome {
            result: &self.recorded.execution.result,
            opening,
            address: self.observed.address,
            entry_point_hash: EntryPointBuf(self.entry_point.as_bytes().to_vec()).ep_hash(),
            commitment,
            caller_initial: caller_initial.clone(),
            caller_coin_public_key: site.initial_coin_public_key,
        })
    }
}

pub(crate) struct ExternalCallRecording<Output> {
    pub(crate) result: Output,
    pub(crate) opening: Fr,
    pub(crate) address: ContractAddress,
    pub(crate) entry_point_hash: HashOutput,
    pub(crate) commitment: Fr,
}

impl<Output: Clone, D: DB> ObservedExternalCallOutcome<'_, Output, D> {
    pub(crate) fn consume(
        self,
        initial: &QueryContext<D>,
        coin_public_key: Option<[u8; 32]>,
    ) -> Result<ExternalCallRecording<Output>, crate::CompactError> {
        if !same_query(&self.caller_initial, initial)
            || self.caller_coin_public_key != coin_public_key
        {
            return Err(ExternalCallError::CallerContextMismatch.into());
        }
        Ok(ExternalCallRecording {
            result: self.result.clone(),
            opening: self.opening,
            address: self.address,
            entry_point_hash: self.entry_point_hash,
            commitment: self.commitment,
        })
    }
}

fn same_query<D: DB>(a: &QueryContext<D>, b: &QueryContext<D>) -> bool {
    let QueryContext {
        state,
        effects,
        address,
        call_context,
    } = a;
    state == &b.state
        && effects == &b.effects
        && address == &b.address
        && same_call_context(call_context, &b.call_context)
}

// Replay concatenates public operations into one QueryContext::query, whereas
// recording updates ChargedState after each operation. Garbage collection can
// leave different unreachable charged keys without changing ledger state.
// Initial frame provenance above still uses the full same_query comparison.
fn same_replayed_query<D: DB>(a: &QueryContext<D>, b: &QueryContext<D>) -> bool {
    a.state.get_ref() == b.state.get_ref()
        && a.effects == b.effects
        && a.address == b.address
        && same_call_context(&a.call_context, &b.call_context)
}

fn same_block_context<D: DB>(a: &CallContext<D>, b: &CallContext<D>) -> bool {
    a.tblock == b.tblock
        && a.tblock_err == b.tblock_err
        && a.parent_block_hash == b.parent_block_hash
        && a.last_block_time == b.last_block_time
}

fn same_call_context<D: DB>(a: &CallContext<D>, b: &CallContext<D>) -> bool {
    let CallContext {
        own_address,
        tblock,
        tblock_err,
        parent_block_hash,
        caller,
        balance,
        com_indices,
        last_block_time,
    } = a;
    own_address == &b.own_address
        && tblock == &b.tblock
        && tblock_err == &b.tblock_err
        && parent_block_hash == &b.parent_block_hash
        && caller == &b.caller
        && balance == &b.balance
        && com_indices == &b.com_indices
        && last_block_time == &b.last_block_time
}
