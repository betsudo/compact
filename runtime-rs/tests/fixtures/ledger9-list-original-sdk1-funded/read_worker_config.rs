// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Distinct READ-only reconstruction activation. No runtime override.
use super::worker_config::{self, Active, PublicInput, PinnedTool, PublicHome};
pub(super) const EXPECTED_TERMS: Option<&[u8]> = None;
pub(super) const GO_BODY: Option<PublicInput> = None;
pub(super) const GO_SIGNATURE: Option<PublicInput> = None;
pub(super) const GPG: Option<PinnedTool> = None;
pub(super) const KEYRING: Option<PinnedTool> = None;
pub(super) const GPG_HOME: Option<PublicHome> = None;
pub(super) const EXPECTED_FIRST_CAPTURE: Option<&[u8]> = None;
pub(super) struct ActiveRead {
    pub(super) transport: Active,
    pub(super) first_capture: &'static [u8],
}
pub(super) fn active() -> Option<ActiveRead> {
    Some(ActiveRead { transport: worker_config::Active {
        terms: EXPECTED_TERMS?, body: GO_BODY?, signature: GO_SIGNATURE?,
        gpg: GPG?, keyring: KEYRING?, home: GPG_HOME?,
    }, first_capture: EXPECTED_FIRST_CAPTURE? })
}
