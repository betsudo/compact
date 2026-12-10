// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Sealed private lowering of TWO distinct authenticated parents. No conversion
//! between Go types; purpose/scope/limits never become common execution rights.
use super::{genuine_reuse_admission::{self,AuthenticatedReuseGo,ReuseProducer},
 funded_admission::{self,AuthenticatedFundedGo},worker_admission::Materials,
 public_verify_admission::{Produced,Role}};
// PUBLIC semantic metadata only. The private seal prevents arbitrary literals;
// only the two typed constructors below can create an identity-bound view.
pub(crate)struct ReuseBindingData<'a>{
 pub(crate)producer:&'a ReuseProducer,pub(crate)produced:&'a Produced,
 pub(crate)materials:&'a Materials,pub(crate)parameters:&'a Role,
 pub(crate)sdk_matrix_sha256:String,pub(crate)canonical_read_sha256:String,
 pub(crate)prior_capture_sha256:String,pub(crate)parameter_family_qualification_sha256:String,
 pub(crate)expected_ttl:u64,pub(crate)expected_address:Vec<u8>,
 pub(crate)expected_parent_tagged:Vec<u8>,pub(crate)segment:u16,
 parity:&'a[u8],admission_sha256:&'a str,
}
// The sealed view exposes only shared access. Metadata cannot be replaced or
// mutated through it; no DerefMut, mutable getter or data-taking constructor.
pub(crate)struct ReuseBindingView<'a>{data:ReuseBindingData<'a>,_sealed:()}
impl<'a> std::ops::Deref for ReuseBindingView<'a>{
 type Target=ReuseBindingData<'a>;
 fn deref(&self)->&Self::Target{&self.data}
}
impl<'a> ReuseBindingView<'a>{
 pub(super)fn from_reuse(auth:&'a AuthenticatedReuseGo)->Result<Self,()>{
  // FULL old purpose/scope/limits are validated, including all funded-forbidden
  // flags, BEFORE any semantic lowering. This never creates funded rights.
  genuine_reuse_admission::revalidate_for_view(auth)?;
  let t=auth.terms();
  Ok(Self{data:ReuseBindingData{producer:&t.producer,produced:&t.produced,materials:&t.materials,parameters:&t.parameters,
   sdk_matrix_sha256:t.sdk_matrix_sha256.clone(),canonical_read_sha256:t.canonical_read_sha256.clone(),
   prior_capture_sha256:t.prior_capture_sha256.clone(),parameter_family_qualification_sha256:t.parameter_family_qualification_sha256.clone(),
   expected_ttl:t.expected_ttl,expected_address:t.expected_address.clone(),expected_parent_tagged:t.expected_parent_tagged.clone(),
   segment:t.segment,parity:auth.parity_bytes(),admission_sha256:auth.body_sha256()},_sealed:()})
 }
 pub(super)fn from_funded(auth:&'a AuthenticatedFundedGo)->Result<Self,()>{
  // The separate genuine GPG/image-authenticated funded parent must satisfy its
  // ENTIRE purpose/scope/limits. Public metadata or an old grant cannot lower.
  funded_admission::revalidate_for_view(auth)?;
  let t=auth.terms();
  Ok(Self{data:ReuseBindingData{producer:&t.producer,produced:&t.produced,materials:&t.materials,parameters:&t.parameters,
   sdk_matrix_sha256:t.sdk_matrix_sha256.clone(),canonical_read_sha256:t.canonical_read_sha256.clone(),
   prior_capture_sha256:t.prior_capture_sha256.clone(),parameter_family_qualification_sha256:t.parameter_family_qualification_sha256.clone(),
   expected_ttl:t.expected_ttl,expected_address:t.expected_address.clone(),expected_parent_tagged:t.expected_parent_tagged.clone(),
   segment:t.segment,parity:auth.parity_bytes(),admission_sha256:auth.body_sha256()},_sealed:()})
 }
 pub(crate)fn parity_bytes(&self)->&[u8]{self.parity}
 pub(crate)fn body_sha256(&self)->&str{self.admission_sha256}
}
