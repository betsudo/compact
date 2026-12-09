// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! New funded-purpose activation only; no old grant is convertible.
use super::worker_config::{self,Active,PublicInput,PinnedTool,PublicHome};
pub(super)const EXPECTED_TERMS:Option<&[u8]>=None;
pub(super)const GO_BODY:Option<PublicInput>=None;
pub(super)const GO_SIGNATURE:Option<PublicInput>=None;
pub(super)const GPG:Option<PinnedTool>=None;
pub(super)const KEYRING:Option<PinnedTool>=None;
pub(super)const GPG_HOME:Option<PublicHome>=None;
pub(super)const EXPECTED_FIRST_CAPTURE:Option<&[u8]>=None;
pub(super)const EXPECTED_CANONICAL_READ:Option<&[u8]>=None;
pub(super)const EXPECTED_QUALIFIED_GENUINE_PARITY:Option<&[u8]>=None;
pub(super)const EXPECTED_QUALIFIED_REUSE:Option<&[u8]>=None;
// Optional for v1; v2 refuses unless this exact public prerequisite is pinned.
pub(super)const EXPECTED_QUALIFIED_FUNDED:Option<&[u8]>=None;
pub(super)struct ActiveFunded{pub(super)transport:Active,pub(super)first:&'static[u8],
 pub(super)read:&'static[u8],pub(super)parity:&'static[u8],pub(super)reuse_qualification:&'static[u8],pub(super)funded_qualification:Option<&'static[u8]>}
pub(super)fn active()->Option<ActiveFunded>{Some(ActiveFunded{transport:worker_config::Active{
 terms:EXPECTED_TERMS?,body:GO_BODY?,signature:GO_SIGNATURE?,gpg:GPG?,keyring:KEYRING?,home:GPG_HOME?},
 first:EXPECTED_FIRST_CAPTURE?,read:EXPECTED_CANONICAL_READ?,parity:EXPECTED_QUALIFIED_GENUINE_PARITY?,
 reuse_qualification:EXPECTED_QUALIFIED_REUSE?,funded_qualification:EXPECTED_QUALIFIED_FUNDED})}
