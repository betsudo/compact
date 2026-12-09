// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Root-owned activation only. No runtime override or caller authentication flag.
#[derive(Clone, Copy)]
pub(crate) struct PublicInput { pub(crate) path: &'static str, pub(crate) cap: u64 }
#[derive(Clone, Copy)]
pub(crate) struct PinnedTool { pub(crate) path: &'static str, pub(crate) sha256: &'static str, pub(crate) cap: u64 }
#[derive(Clone, Copy)]
pub(crate) struct PublicHome { pub(crate) path: &'static str, pub(crate) dev: u64, pub(crate) ino: u64, pub(crate) uid: u32, pub(crate) mode: u32 }
pub(crate) const ROOT_PRIMARY: &str = "F8851C118C66BF98DB9B1B5DB75A9FB8C6327844";
pub(crate) const EXPECTED_TERMS: Option<&[u8]> = None;
pub(crate) const GO_BODY: Option<PublicInput> = None;
pub(crate) const GO_SIGNATURE: Option<PublicInput> = None;
pub(crate) const GPG: Option<PinnedTool> = None;
pub(crate) const KEYRING: Option<PinnedTool> = None;
pub(crate) const GPG_HOME: Option<PublicHome> = None;
pub(crate) struct Active {
    pub(crate) terms: &'static [u8], pub(crate) body: PublicInput,
    pub(crate) signature: PublicInput, pub(crate) gpg: PinnedTool,
    pub(crate) keyring: PinnedTool, pub(crate) home: PublicHome,
}
pub(crate) fn active() -> Option<Active> {
    Some(Active { terms: EXPECTED_TERMS?, body: GO_BODY?, signature: GO_SIGNATURE?,
                  gpg: GPG?, keyring: KEYRING?, home: GPG_HOME? })
}
