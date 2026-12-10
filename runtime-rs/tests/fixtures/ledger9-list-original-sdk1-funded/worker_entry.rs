// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
use super::{worker_admission::{self, AdmissionError}, worker_config};
pub(crate) fn dispatch(argument_count: usize) -> Result<(), AdmissionError> {
    if argument_count != 0 { return Err(AdmissionError::Arguments); }
    // Dominates even public file/GPG work, every RNG/private/material/SDK path.
    let pins = worker_config::active().ok_or(AdmissionError::Unarmed)?;
    let authenticated = worker_admission::authenticate_fixed(pins)?;
    sdk_boundary(authenticated)
}
fn sdk_boundary(_authenticated: worker_admission::AuthenticatedGo) -> Result<(), AdmissionError> {
    // All protected work accepts only the unforgeable actual-GPG result.
    super::worker_role_io::execute_authenticated(_authenticated)
        .map_err(|_| AdmissionError::Execution)
}
#[cfg(test)] mod tests {
    use super::*;
    #[test] fn closed_dispatch_refuses_before_public_or_private_io() {
        assert!(worker_config::active().is_none());
        assert!(matches!(dispatch(0),Err(AdmissionError::Unarmed)));
    }
    #[test] fn extra_argument_refuses_before_activation() {
        assert!(matches!(dispatch(1),Err(AdmissionError::Arguments)));
    }
}
