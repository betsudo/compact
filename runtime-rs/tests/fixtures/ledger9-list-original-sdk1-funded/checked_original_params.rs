// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Fixed baseline-bound canonical parameter codec; not a role or proof permit.
//! No file/provider/network/RNG/key/proof operation is performed here. Root's
//! separately authenticated role and finite proof admission must precede any
//! actual material read. This function never authenticates that external scope.
use midnight_curves::Bls12;
use midnight_proofs::{
    poly::{commitment::Params, kzg::params::ParamsKZG},
    utils::SerdeFormat,
};
use midnight_transient_crypto::proofs::ParamsProver;
use sha2::{Digest, Sha256};
use std::{io::Cursor, sync::Arc};

pub(crate) const ORIGINAL_K10_PARAMETER_BYTES: usize = 196_996;
pub(crate) const ORIGINAL_K10_PARAMETER_SHA256: &str =
    "46b2290933cbed4c378889e4ba971f1a92888331ffb09466acd4ff61a1e2cb42";
const ORIGINAL_PARAMETER_K: u32 = 10;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum CheckedOriginalParamsError {
    Length,
    Header,
    SourceHash,
    Decode,
    Degree,
    Canonical,
}

// A typed codec result only: no authenticated role, grant, proof permission,
// trusted-ceremony assertion, private preimage or scalar-opening capability.
// No Default/Clone/Debug/serde, byte accessor or unvalidated constructor.
pub(crate) struct CheckedOriginalK10Params {
    inner: ParamsProver,
}
impl CheckedOriginalK10Params {
    pub(crate) fn into_params(self) -> ParamsProver {
        self.inner
    }
}

/// The exact public baseline hash is independently expected source data, not a
/// caller-provided digest or path. It authenticates baseline byte identity only;
/// setup/ceremony/family trust and current role provenance remain external.
/// No SDK decode/allocation based on the input header occurs before all three
/// fixed length, degree-header and SHA256 checks succeed.
pub(crate) fn decode_fixed_original_k10(
    body: &[u8],
) -> Result<CheckedOriginalK10Params, CheckedOriginalParamsError> {
    if body.len() != ORIGINAL_K10_PARAMETER_BYTES {
        return Err(CheckedOriginalParamsError::Length);
    }
    let mut header = [0u8; 4];
    header.copy_from_slice(&body[..4]); // exact nonzero fixed length checked above
    if u32::from_le_bytes(header) != ORIGINAL_PARAMETER_K {
        return Err(CheckedOriginalParamsError::Header);
    }
    if format!("{:x}", Sha256::digest(body)) != ORIGINAL_K10_PARAMETER_SHA256 {
        return Err(CheckedOriginalParamsError::SourceHash);
    }
    // Official checked RawBytes branch, NOT either transient unchecked reader.
    let mut reader = Cursor::new(body);
    let checked = ParamsKZG::<Bls12>::read_custom(&mut reader, SerdeFormat::RawBytes)
        .map_err(|_| CheckedOriginalParamsError::Decode)?;
    if reader.position() != body.len() as u64 {
        return Err(CheckedOriginalParamsError::Decode);
    }
    if checked.max_k() != ORIGINAL_PARAMETER_K {
        return Err(CheckedOriginalParamsError::Degree);
    }
    // Fixed-cap official serialization, full position AND entire-byte equality.
    // No unbounded Vec writer or ignored unfilled tail can hide a suffix.
    let mut canonical = vec![0u8; ORIGINAL_K10_PARAMETER_BYTES];
    let written = {
        let mut writer = Cursor::new(canonical.as_mut_slice());
        checked.write_custom(&mut writer, SerdeFormat::RawBytes)
            .map_err(|_| CheckedOriginalParamsError::Canonical)?;
        writer.position()
    };
    if written != body.len() as u64 || canonical.as_slice() != body {
        return Err(CheckedOriginalParamsError::Canonical);
    }
    // Public tuple constructor wraps the already checked object directly.
    // Do not re-read even these accepted bytes through RawBytesUnchecked.
    Ok(CheckedOriginalK10Params {
        inner: ParamsProver(Arc::new(checked)),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn absent_truncated_or_oversized_input_refuses_before_sdk_decode() {
        for size in [0, 3, ORIGINAL_K10_PARAMETER_BYTES - 1, ORIGINAL_K10_PARAMETER_BYTES + 1] {
            // Deliberately invalid ordinary bytes, never a trusted SRS fixture.
            let invalid = vec![0u8; size];
            assert!(matches!(decode_fixed_original_k10(&invalid),
                Err(CheckedOriginalParamsError::Length)));
        }
    }

    #[test]
    fn hostile_degree_header_refuses_before_sdk_allocation() {
        let mut invalid = vec![0u8; ORIGINAL_K10_PARAMETER_BYTES];
        invalid[..4].copy_from_slice(&u32::MAX.to_le_bytes());
        assert!(matches!(decode_fixed_original_k10(&invalid),
            Err(CheckedOriginalParamsError::Header)));
    }

    #[test]
    fn correct_header_without_exact_baseline_hash_is_not_parameters() {
        let mut invalid = vec![0u8; ORIGINAL_K10_PARAMETER_BYTES];
        invalid[..4].copy_from_slice(&ORIGINAL_PARAMETER_K.to_le_bytes());
        assert!(matches!(decode_fixed_original_k10(&invalid),
            Err(CheckedOriginalParamsError::SourceHash)));
    }
}
