// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Separate parameter-conversion-only activation. No native/read/proof grant conversion.
use super::worker_config::{Active, PublicHome, PublicInput, PinnedTool};
pub(super) const EXPECTED_TERMS: Option<&[u8]> = None;
pub(super) const GO_BODY: Option<PublicInput> = None;
pub(super) const GO_SIGNATURE: Option<PublicInput> = None;
pub(super) const GPG: Option<PinnedTool> = None;
pub(super) const KEYRING: Option<PinnedTool> = None;
pub(super) const GPG_HOME: Option<PublicHome> = None;
pub(super) fn active() -> Option<Active> {
    Some(Active { terms: EXPECTED_TERMS?, body: GO_BODY?, signature: GO_SIGNATURE?,
        gpg: GPG?, keyring: KEYRING?, home: GPG_HOME? })
}
