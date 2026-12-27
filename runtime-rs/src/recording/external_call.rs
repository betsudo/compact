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

//! Private observed external-call witness and its canonical Kernel claim.

use super::*;
use crate::transaction::{ExternalCallContext, ObservedExternalCallOutcome};

impl<Private, D: DB> RecordingFrame<Private, D> {
    /// Stage the callee before this call and borrow it from the once-only
    /// callback. The callback cannot replace caller private state. A successful
    /// callback records one exact `(result, opening)` value, then the actual
    /// observed claim. Final proof/offer/transaction admission is separate.
    #[doc(hidden)]
    pub fn try_external_call_metered<'call, Output, F>(
        mut self,
        call: F,
    ) -> Result<(Self, Output), CompactError>
    where
        Output: Clone + crate::HashInputValue + Into<AlignedValue> + 'call,
        F: FnOnce(
            &CircuitContext<Private, D>,
            &WitnessReadMeter<'_, D>,
            ExternalCallContext<'_, D>,
        ) -> Result<ObservedExternalCallOutcome<'call, Output, D>, CompactError>,
    {
        let meter = WitnessReadMeter::new(&self.state.context);
        let outcome = call(
            &self.state.context,
            &meter,
            ExternalCallContext::new(
                &self.state.initial,
                &self.state.context.query,
                self.state.initial_coin_public_key,
            ),
        )?;
        let recorded = outcome.consume(&self.state.initial, self.state.initial_coin_public_key)?;
        self.state.observed_gas += meter.gas_cost();
        self.state
            .private_outputs
            .push(crate::exact_private_output((
                recorded.result.clone(),
                recorded.opening,
            )));
        let frame = self.kernel_claim_contract_call(
            recorded.address,
            recorded.entry_point_hash,
            recorded.commitment,
        )?;
        Ok((frame, recorded.result))
    }
}
