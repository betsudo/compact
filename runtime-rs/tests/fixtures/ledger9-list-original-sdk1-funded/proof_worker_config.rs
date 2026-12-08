// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Distinct proof activation, no argument/env/runtime overrides.
use super::worker_config::{Active,PublicInput,PinnedTool,PublicHome};
pub(super) const EXPECTED_TERMS:Option<&[u8]>=None;
pub(super) const GO_BODY:Option<PublicInput>=None;
pub(super) const GO_SIGNATURE:Option<PublicInput>=None;
pub(super) const GPG:Option<PinnedTool>=None;
pub(super) const KEYRING:Option<PinnedTool>=None;
pub(super) const GPG_HOME:Option<PublicHome>=None;
pub(super) const EXPECTED_CANONICAL_READ:Option<&[u8]>=None;
pub(super) const EXPECTED_PRIOR_CAPTURE:Option<&[u8]>=None;
pub(super) struct ActiveProof {pub(super) transport:Active,pub(super) read:&'static[u8],pub(super) prior:&'static[u8]}
pub(super) fn active()->Option<ActiveProof>{Some(ActiveProof{
    transport:Active{terms:EXPECTED_TERMS?,body:GO_BODY?,signature:GO_SIGNATURE?,gpg:GPG?,keyring:KEYRING?,home:GPG_HOME?},
    read:EXPECTED_CANONICAL_READ?,prior:EXPECTED_PRIOR_CAPTURE?,
})}
