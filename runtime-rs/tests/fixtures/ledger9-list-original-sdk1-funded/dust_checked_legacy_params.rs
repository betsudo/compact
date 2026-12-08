// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Fixed-family public parameter codec, not execution or proving authority.
//!
//! Only the separately admitted parameter-only actor calls this module. It must
//! authenticate exact role/source/image/purpose/budgets before supplying material.
//! Successful construction means checked codec/degree compatibility only; it
//! neither authenticates a role nor establishes ceremony trust or native PK.k.

use midnight_curves::bls12_381::Bls12;
use midnight_curves_dust_legacy::bls12_381::Bls12 as LegacyBls12;
use midnight_proofs::{
    poly::{commitment::Params as CurrentParams, kzg::params::ParamsKZG},
    utils::SerdeFormat,
};
use midnight_proofs_dust_legacy::{
    poly::{commitment::Params as LegacyParams, kzg::params::ParamsKZG as LegacyParamsKZG},
    utils::SerdeFormat as LegacyFormat,
};
use midnight_transient_crypto::proofs::{ParamsProver, ParamsProverProvider};
use midnight_zkir_dust_legacy::ir_v1::V1Params;
use sha2::{Digest, Sha256};
use std::{io::{self, Cursor}, sync::Arc};

const PARENT_K: u32 = 14;
const DUST_K: u32 = 13;
const PARENT_BYTES: usize = 3_146_116;
const DUST_BYTES: usize = 1_573_252;
const PARENT_SHA256: &str =
    "fc253016885ec830e97808c9ec920bb5cab5c21af590380a6cb5eb0538e2b244";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Error {
    Length,
    Degree,
    Identity,
    CurrentDecode,
    LegacyDecode,
    Canonical,
    Request,
}

impl Error {
    pub(super) fn code(self) -> &'static str {
        match self {
            Self::Length => "REFUSED: DUST_PARAMETER_LENGTH",
            Self::Degree => "REFUSED: DUST_PARAMETER_DEGREE",
            Self::Identity => "REFUSED: DUST_PARAMETER_PARENT_IDENTITY",
            Self::CurrentDecode => "REFUSED: DUST_PARAMETER_CURRENT_DECODE",
            Self::LegacyDecode => "REFUSED: DUST_PARAMETER_LEGACY_DECODE",
            Self::Canonical => "REFUSED: DUST_PARAMETER_CANONICAL",
            Self::Request => "REFUSED: DUST_K13_PARAMETERS_ONLY",
        }
    }
}

type Current = ParamsKZG<Bls12>;
type Legacy = LegacyParamsKZG<LegacyBls12>;

fn framing(raw: &[u8], bytes: usize, k: u32) -> Result<(), Error> {
    if raw.len() != bytes || bytes > PARENT_BYTES {
        return Err(Error::Length);
    }
    let header: [u8; 4] = raw.get(..4).ok_or(Error::Length)?
        .try_into().map_err(|_| Error::Length)?;
    if u32::from_le_bytes(header) != k {
        return Err(Error::Degree);
    }
    Ok(())
}

fn parent_identity(raw: &[u8]) -> Result<(), Error> {
    framing(raw, PARENT_BYTES, PARENT_K)?;
    if format!("{:x}", Sha256::digest(raw)) != PARENT_SHA256 {
        return Err(Error::Identity);
    }
    Ok(())
}

// Official writers alone determine the bytes. A fixed slice refuses overflow;
// exact final position refuses underfill. This function performs no file I/O.
fn encode_exact(
    bytes: usize,
    write: impl FnOnce(&mut Cursor<&mut [u8]>) -> io::Result<()>,
) -> Result<Vec<u8>, Error> {
    if bytes == 0 || bytes > PARENT_BYTES {
        return Err(Error::Length);
    }
    let mut encoded = vec![0; bytes];
    {
        let mut writer = Cursor::new(encoded.as_mut_slice());
        write(&mut writer).map_err(|_| Error::Canonical)?;
        if writer.position() != bytes as u64 {
            return Err(Error::Canonical);
        }
    }
    Ok(encoded)
}

fn checked_current(raw: &[u8], bytes: usize, k: u32) -> Result<Current, Error> {
    // Degree is refused before read_custom computes 1 << k or allocates points.
    framing(raw, bytes, k)?;
    let mut reader = Cursor::new(raw);
    let checked = Current::read_custom(&mut reader, SerdeFormat::RawBytes)
        .map_err(|_| Error::CurrentDecode)?;
    if reader.position() != raw.len() as u64 || CurrentParams::max_k(&checked) != k {
        return Err(Error::CurrentDecode);
    }
    let canonical = encode_exact(bytes, |out| checked.write_custom(out, SerdeFormat::RawBytes))?;
    if canonical.as_slice() != raw {
        return Err(Error::Canonical);
    }
    Ok(checked)
}

fn checked_legacy_compatibility(raw: &[u8]) -> Result<(), Error> {
    framing(raw, DUST_BYTES, DUST_K)?;
    let mut reader = Cursor::new(raw);
    let checked = Legacy::read_custom(&mut reader, LegacyFormat::RawBytes)
        .map_err(|_| Error::LegacyDecode)?;
    if reader.position() != raw.len() as u64 || LegacyParams::max_k(&checked) != DUST_K {
        return Err(Error::LegacyDecode);
    }
    let canonical = encode_exact(DUST_BYTES, |out| {
        checked.write_custom(out, LegacyFormat::RawBytes)
    })?;
    if canonical.as_slice() != raw {
        return Err(Error::Canonical);
    }
    Ok(())
}

fn request(k: u8) -> Result<(), Error> {
    if u32::from(k) != DUST_K {
        return Err(Error::Request);
    }
    Ok(())
}

// Fields/constructor are private, with no Debug/Clone/serde/raw getter. This is
// an immutable public-parameter provider, never a proof/admission capability.
pub(super) struct K13OnlyProvider {
    params: ParamsProver,
}

// Public codec observations only; never parameters or an execution capability.
// This returned summary is not authentication; the actor never accepts one as input.
pub(super) struct K13ConversionSummary {
    pub(super) derived_sha256: String,
    pub(super) returned_sha256: String,
}

// Comparison is deliberately separate from checked point validation. Call only
// after BOTH immutable encodings passed their checked full canonical decoders.
fn compare_adapter_return(k: u32, current: &[u8], returned: &[u8]) -> Result<(), Error> {
    if k != DUST_K { return Err(Error::Degree); }
    framing(current, DUST_BYTES, DUST_K)?;
    framing(returned, DUST_BYTES, DUST_K)?;
    if current != returned { return Err(Error::Canonical); }
    Ok(())
}

impl K13OnlyProvider {
    /// Call only after a separately reviewed actor's authenticated material gate.
    /// No CLI, path loader or activation route is added by this helper.
    pub(super) fn from_fixed_parent(raw: &[u8]) -> Result<Self, Error> {
        parent_identity(raw)?;
        let parent = checked_current(raw, PARENT_BYTES, PARENT_K)?;
        // Preserve the checked parent: only an owned clone is downsized. This
        // official operation truncates powers/recomputes Lagrange; no setup/RNG.
        let mut smaller = parent.clone();
        if CurrentParams::max_k(&smaller) != PARENT_K || DUST_K >= PARENT_K {
            return Err(Error::Degree);
        }
        smaller.downsize(DUST_K);
        if CurrentParams::max_k(&smaller) != DUST_K {
            return Err(Error::Degree);
        }
        let derived = encode_exact(DUST_BYTES, |out| {
            smaller.write_custom(out, SerdeFormat::RawBytes)
        })?;
        // Re-decode the owned derivation, then validate the SAME immutable full
        // bytes through the legacy checked point decoder and canonical writer.
        let current = checked_current(&derived, DUST_BYTES, DUST_K)?;
        checked_legacy_compatibility(&derived)?;
        Ok(Self { params: ParamsProver(Arc::new(current)) })
    }


    /// Qualifies ONLY the official adapter return over already checked params.
    /// No role authentication, proof permit or parameter object escapes here.
    pub(super) async fn qualify_official_v1_conversion(&self) -> Result<K13ConversionSummary, Error> {
        if CurrentParams::max_k(self.params.as_ref()) != DUST_K {
            return Err(Error::Degree);
        }
        let derived = encode_exact(DUST_BYTES, |out| {
            self.params.as_ref().write_custom(out, SerdeFormat::RawBytes)
        })?;
        // Reconfirm the exact immutable input to the official unchecked bridge.
        checked_current(&derived, DUST_BYTES, DUST_K)?;
        checked_legacy_compatibility(&derived)?;
        let adapter = self.legacy_adapter();
        let returned = midnight_transient_crypto_dust_legacy::proofs::ParamsProverProvider::get_params(
            &adapter, DUST_K as u8,
        ).await.map_err(|_| Error::LegacyDecode)?;
        let returned_k = LegacyParams::max_k(returned.as_ref());
        if returned_k != DUST_K { return Err(Error::Degree); }
        let canonical = encode_exact(DUST_BYTES, |out| {
            returned.as_ref().write_custom(out, LegacyFormat::RawBytes)
        })?;
        checked_legacy_compatibility(&canonical)?;
        compare_adapter_return(returned_k, &derived, &canonical)?;
        Ok(K13ConversionSummary {
            derived_sha256: format!("{:x}", Sha256::digest(&derived)),
            returned_sha256: format!("{:x}", Sha256::digest(&canonical)),
        })
    }

    /// Official SDK conversion. Its internal reader is UNCHECKED: returning this
    /// adapter is safe only because construction already checked both encodings.
    /// qualify_official_v1_conversion checks its old return's complete canonical
    /// bytes and k. Actual proving admission remains a separate future scope.
    pub(super) fn legacy_adapter(&self) -> V1Params<'_, Self> {
        V1Params(self)
    }
}

impl ParamsProverProvider for K13OnlyProvider {
    async fn get_params(&self, k: u8) -> io::Result<ParamsProver> {
        request(k).map_err(|_| io::Error::new(io::ErrorKind::InvalidInput,
            "REFUSED: DUST_K13_PARAMETERS_ONLY"))?;
        Ok(self.params.clone())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;

    #[test]
    fn parent_empty_truncated_and_oversize_refuse_before_decode() {
        for raw in [&[][..], &[14, 0, 0, 0][..]] {
            assert_eq!(K13OnlyProvider::from_fixed_parent(raw).err(), Some(Error::Length));
        }
        let oversized = vec![0; PARENT_BYTES + 1];
        assert_eq!(K13OnlyProvider::from_fixed_parent(&oversized).err(), Some(Error::Length));
    }

    #[test]
    fn hostile_or_wrong_parent_degree_refuses_before_point_allocation() {
        let mut raw = vec![0; PARENT_BYTES];
        for k in [0u32, 10, 13, 15, 31, u32::MAX] {
            raw[..4].copy_from_slice(&k.to_le_bytes());
            assert_eq!(K13OnlyProvider::from_fixed_parent(&raw).err(), Some(Error::Degree));
        }
    }

    #[test]
    fn exact_parent_length_and_header_without_hash_never_reach_sdk() {
        let mut raw = vec![0; PARENT_BYTES];
        raw[..4].copy_from_slice(&PARENT_K.to_le_bytes());
        assert_eq!(K13OnlyProvider::from_fixed_parent(&raw).err(), Some(Error::Identity));
    }

    #[test]
    fn provider_request_policy_is_only_thirteen_without_constructing_parameters() {
        assert_eq!(request(13), Ok(()));
        for k in [0, 8, 10, 12, 14, 15, 255] {
            assert_eq!(request(k), Err(Error::Request));
        }
    }

    #[test]
    fn fixed_writer_refuses_underfill_overflow_and_unbounded_size() {
        assert_eq!(encode_exact(4, |out| out.write_all(b"abc")), Err(Error::Canonical));
        assert_eq!(encode_exact(4, |out| out.write_all(b"abcde")), Err(Error::Canonical));
        assert_eq!(encode_exact(0, |_| Ok(())), Err(Error::Length));
        assert_eq!(encode_exact(PARENT_BYTES + 1, |_| Ok(())), Err(Error::Length));
        assert_eq!(encode_exact(4, |out| out.write_all(b"test")), Ok(b"test".to_vec()));
    }

    #[test]
    fn fixed_raw_sizes_and_derived_header_cannot_be_substituted() {
        assert_eq!(PARENT_BYTES, 4 + 2 * (1usize << PARENT_K) * 96 + 2 * 192);
        assert_eq!(DUST_BYTES, 4 + 2 * (1usize << DUST_K) * 96 + 2 * 192);
        let mut raw = vec![0; DUST_BYTES];
        raw[..4].copy_from_slice(&PARENT_K.to_le_bytes());
        assert_eq!(checked_legacy_compatibility(&raw), Err(Error::Degree));
        raw.push(0);
        assert_eq!(checked_legacy_compatibility(&raw), Err(Error::Length));
    }

    #[test]
    fn adapter_return_degree_and_length_refuse_before_any_codec() {
        assert_eq!(compare_adapter_return(14, &[], &[]), Err(Error::Degree));
        assert_eq!(compare_adapter_return(13, &[], &[]), Err(Error::Length));
        let mut frame = vec![0; DUST_BYTES];
        frame[..4].copy_from_slice(&DUST_K.to_le_bytes());
        assert_eq!(compare_adapter_return(13, &frame, &frame[..DUST_BYTES-1]), Err(Error::Length));
    }

    #[test]
    fn official_return_comparison_checks_full_last_byte_not_digest_or_prefix() {
        // Ordinary synthetic FRAMING only: Ok is comparison, NOT params validity.
        let mut frame = vec![0; DUST_BYTES];
        frame[..4].copy_from_slice(&DUST_K.to_le_bytes());
        assert_eq!(compare_adapter_return(13, &frame, &frame), Ok(()));
        let mut changed = frame.clone();
        changed[DUST_BYTES-1] = 1;
        assert_eq!(compare_adapter_return(13, &frame, &changed), Err(Error::Canonical));
    }

    #[test]
    fn official_return_wrong_header_refuses_even_when_both_inputs_equal() {
        let mut frame = vec![0; DUST_BYTES];
        frame[..4].copy_from_slice(&PARENT_K.to_le_bytes());
        assert_eq!(compare_adapter_return(13, &frame, &frame), Err(Error::Degree));
    }
}
