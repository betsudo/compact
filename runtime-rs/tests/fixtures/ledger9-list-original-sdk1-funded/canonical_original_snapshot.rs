// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Pure ORIGINAL-public projection/comparison. Parsing/matching is NOT auth.
use super::{capture_core::OriginalReconstructionPublic, read_worker_admission::FirstCapture,
    worker_role_io::WorkerRole};
use midnight_compact_runtime::ledger::DefaultDB;
use midnight_onchain_runtime::{transcript::Transcript, ops::Op};
use midnight_serialize::{tagged_deserialize, tagged_serialize};
use midnight_transient_crypto::{commitment::Pedersen, curve::Fr, repr::FieldRepr};
use serde::{Deserialize, Serialize};
use sha2::{Digest,Sha256};
use std::io::Cursor;
const READ_SHA:&str="ec254a68f32dfd58b071758f6d35731140a774175416f48ce5924f4a509359a6";
const FIRST_SHA:&str="d2f4e2895045921b45827b5edabdc92b1281e03534284e6193df0563a9098c3c";
const READ_CORE:&str="6d429d30c1ca4184cfd04731282e58905e9b5212c12fa3503e231686b8ee8974";
const LEGACY_CORE:&str="d35683e17a082a94d3b1d2ad1e7625e9b0e81fa9e5de7ac5731aef9e922ad6c2";
const RAW:&str="f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381";
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(crate) enum Error { Length, Format, Reference, Provenance, Profile, Parent, Mismatch }
// Transparent public wrapper; strict lossless roundtrip below requires explicit null.
#[derive(Serialize,Deserialize,PartialEq,Eq,Clone)]
#[serde(transparent)]
pub(crate) struct RequiredTranscript(pub(crate) Option<Transcript<DefaultDB>>);
#[derive(Serialize,Deserialize,PartialEq,Eq,Clone)]
#[serde(deny_unknown_fields)]
pub(crate) struct AuxiliaryPublic {
    pub(crate) segment:u16, pub(crate) parent_tagged_bytes:Vec<u8>,
    pub(crate) ttl:u64, pub(crate) ctime:u64,
    pub(crate) spend_public_fields_le32:Vec<Vec<Vec<u8>>>, pub(crate) registrations_absent:bool,
}
// All semantic fields from the actual READ record. No actor/source-core/grant
// metadata is silently included in or removed from this equality domain.
#[derive(Serialize,Deserialize,PartialEq,Eq,Clone)]
#[serde(deny_unknown_fields)]
pub(crate) struct CanonicalOriginalSnapshot {
    pub(crate) before_ledger_root:String, pub(crate) ledger_time:u64,
    pub(crate) raw_ir_sha256:String, pub(crate) sdk_ir_k:u8, pub(crate) model_k:u8,
    pub(crate) model_rows_excluding_custom_gates_and_lookups:usize,
    pub(crate) generic_proof_policy_cap:u8,
    pub(crate) binding_input_le32:Vec<u8>, pub(crate) communications_commitment_le32:Vec<u8>,
    pub(crate) address:Vec<u8>, pub(crate) segment:u16,
    pub(crate) operation_counts:(usize,usize,usize), pub(crate) public_field_count:usize,
    pub(crate) original_public_fields_le32:Vec<Vec<u8>>,
    pub(crate) actual_check_skips:Vec<Option<usize>>,
    pub(crate) guaranteed_original_transcript:RequiredTranscript,
    pub(crate) fallible_original_transcript:RequiredTranscript,
    pub(crate) call_ttl:u64, pub(crate) auxiliary_dust_public:AuxiliaryPublic,
}
// This parent is NOT present in ec254. It is an independent prior d2f4 anchor.
struct OriginalCallParent(Vec<u8>);
pub(crate) struct ProjectedOriginal {
    pub(crate) canonical:CanonicalOriginalSnapshot,
    original_call_parent_tagged:OriginalCallParent,
}
fn sha(b:&[u8])->String { format!("{:x}",Sha256::digest(b)) }
fn digest(s:&str)->bool { s.len()==64&&s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c)) }
fn canonical_fr(b:&[u8])->bool {
    b.len()==32 && Fr::from_le_bytes(b).map(|f|f.as_le_bytes().as_slice()==b).unwrap_or(false)
}
fn parent(b:&[u8])->Result<(),Error> {
    if b.is_empty() || b.len()>1024 { return Err(Error::Parent); }
    let mut c=Cursor::new(b);let p:Pedersen=tagged_deserialize(&mut c).map_err(|_|Error::Parent)?;
    let mut canonical=Vec::new();tagged_serialize(&p,&mut canonical).map_err(|_|Error::Parent)?;
    if c.position()!=b.len() as u64 || canonical!=b { return Err(Error::Parent); } Ok(())
}
impl CanonicalOriginalSnapshot {
    fn validate(&self)->Result<(),Error> {
        if self.raw_ir_sha256!=RAW || self.sdk_ir_k!=10 || self.model_k!=10
            || self.model_rows_excluding_custom_gates_and_lookups!=545 || self.generic_proof_policy_cap!=8
            || self.before_ledger_root.is_empty() || self.before_ledger_root.len()>256
            || self.address.len()!=32 || self.segment!=1 || self.operation_counts.0!=160
            || self.operation_counts.1.checked_add(self.operation_counts.2)!=Some(160)
            || self.public_field_count!=468 || self.original_public_fields_le32.len()!=468
            || self.actual_check_skips.len()!=160 || self.actual_check_skips.iter().any(Option::is_some)
            || self.call_ttl<self.ledger_time || !canonical_fr(&self.binding_input_le32)
            || !canonical_fr(&self.communications_commitment_le32)
            || self.original_public_fields_le32.iter().any(|b|!canonical_fr(b)) {
            return Err(Error::Profile);
        }
        // Official PUBLIC Op codec only; not private binding/preprocess logic.
        let mut fields=vec![Fr::from_le_bytes(&self.binding_input_le32).ok_or(Error::Profile)?,
                            Fr::from_le_bytes(&self.communications_commitment_le32).ok_or(Error::Profile)?];
        let mut counts=[0usize;2];
        for (i,t) in [&self.guaranteed_original_transcript.0,&self.fallible_original_transcript.0]
            .into_iter().enumerate() {
            if let Some(t)=t { for op in t.program.iter_deref() {
                if matches!(op,Op::Noop{..}) || fields.len().checked_add(op.field_size()).filter(|n|*n<=468).is_none() {
                    return Err(Error::Profile);
                }
                counts[i]+=1;if counts[i]>160 { return Err(Error::Profile); } op.field_repr(&mut fields);
            }}
        }
        if counts!=( [self.operation_counts.1,self.operation_counts.2] )
            || fields.iter().map(Fr::as_le_bytes).collect::<Vec<_>>()!=self.original_public_fields_le32 {
            return Err(Error::Profile);
        }
        let a=&self.auxiliary_dust_public;
        parent(&a.parent_tagged_bytes)?;
        if a.segment!=0xFEED || a.ttl!=self.ledger_time || a.ctime!=self.ledger_time
            || !a.registrations_absent || a.spend_public_fields_le32.is_empty()
            || a.spend_public_fields_le32.len()>64 || a.spend_public_fields_le32.iter()
                .any(|s|s.len()!=3||s.iter().any(|f|!canonical_fr(f))) { return Err(Error::Profile); }
        Ok(())
    }
}
/// One public projection for READ publication and future candidate comparison.
/// No witness/private handle, SDK check/prove, I/O, authority or caller vector.
pub(crate) fn project(a:&OriginalReconstructionPublic)->Result<ProjectedOriginal,Error> {
    let mut call_parent=Vec::new();tagged_serialize(&a.binding.parent_binding(),&mut call_parent).map_err(|_|Error::Parent)?;
    let mut dust_parent=Vec::new();tagged_serialize(&a.transcripts.auxiliary.parent_binding,&mut dust_parent).map_err(|_|Error::Parent)?;
    let c=CanonicalOriginalSnapshot {
        before_ledger_root:format!("{:?}",a.before_ledger_root),ledger_time:a.ledger_time.to_secs(),
        raw_ir_sha256:a.raw_ir_sha256.into(),sdk_ir_k:a.sdk_ir_k,model_k:a.model_k,
        model_rows_excluding_custom_gates_and_lookups:a.model_rows_excluding_custom_gates_and_lookups,
        generic_proof_policy_cap:8,binding_input_le32:a.binding.binding_input().as_le_bytes(),
        communications_commitment_le32:a.binding.communications_commitment().as_le_bytes(),
        address:midnight_compact_runtime::ledger::contract_address_bytes(&a.binding.address()).0.to_vec(),
        segment:a.binding.segment(),operation_counts:a.binding.operation_counts(),public_field_count:a.binding.public_field_count(),
        original_public_fields_le32:a.binding.original_public_inputs().iter().map(Fr::as_le_bytes).collect(),
        actual_check_skips:a.binding.actual_check_skips().to_vec(),
        guaranteed_original_transcript:RequiredTranscript(a.transcripts.guaranteed.clone()),
        fallible_original_transcript:RequiredTranscript(a.transcripts.fallible.clone()),
        call_ttl:a.transcripts.call_ttl.to_secs(),auxiliary_dust_public:AuxiliaryPublic {
            segment:a.transcripts.auxiliary.segment,parent_tagged_bytes:dust_parent,
            ttl:a.transcripts.auxiliary.ttl.to_secs(),ctime:a.transcripts.auxiliary.ctime.to_secs(),
            spend_public_fields_le32:a.transcripts.auxiliary.spend_public_fields.iter()
                .map(|s|s.iter().map(Fr::as_le_bytes).collect()).collect(),
            registrations_absent:a.transcripts.auxiliary.registrations_absent,
        },
    };c.validate()?;parent(&call_parent)?;
    Ok(ProjectedOriginal { canonical:c,original_call_parent_tagged:OriginalCallParent(call_parent) })
}

// Full historical envelope, distinct from canonical semantic equality. No
// flattened Deserialize: missing/unknown/duplicate fields must not disappear.
#[derive(Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
struct ReadEnvelope {
    schema:String,status:String,operation_id:String,admission_sha256:String,
    source_head:String,core_sha256:String,origin_legacy_core_sha256:String,
    first_capture_sha256:String,origin_capture_qualification_sha256:String,
    available_first_capture_tuple_matches:bool,
    before_ledger_root:String,ledger_time:u64,raw_ir_sha256:String,sdk_ir_k:u8,model_k:u8,
    model_rows_excluding_custom_gates_and_lookups:usize,generic_proof_policy_cap:u8,
    binding_input_le32:Vec<u8>,communications_commitment_le32:Vec<u8>,address:Vec<u8>,segment:u16,
    operation_counts:(usize,usize,usize),public_field_count:usize,
    original_public_fields_le32:Vec<Vec<u8>>,actual_check_skips:Vec<Option<usize>>,
    guaranteed_original_transcript:RequiredTranscript,fallible_original_transcript:RequiredTranscript,
    call_ttl:u64,auxiliary_dust_public:AuxiliaryPublic,original_public_snapshot_complete:bool,
    sdk_normalized_checked_instance_obtained:bool,whole_tx_equality_to_first_generation:bool,
    reported_worker_os_rng_calls:u8,kernel_rng_calls_measured:bool,private_body_readonly:bool,
    private_body_hash_log_or_archive:bool,context_authenticated:bool,proof_parameters_admitted:bool,
    proof_generated:bool,funded_original_application:bool,replay_qualified:bool,qualified:bool,
}
impl ReadEnvelope {
    fn provenance(&self)->Result<(),Error> {
        if self.first_capture_sha256!=FIRST_SHA
            || self.origin_capture_qualification_sha256!="c6ac3ec98f2e15e543a1825bca13a55202ab64a15ddd017ce935e580d287515e" {
            return Err(Error::Provenance);
        }
        self.provenance_common()
    }
    // PRIVATE format/cohort checks only, no hash parameter, authority or I/O.
    fn provenance_common(&self)->Result<(),Error> {
        if self.schema!="original-list-sdk1-read-original-public-snapshot/v1"
            || self.status!="AVAILABLE_ORIGIN_TUPLE_MATCHED_ORIGINAL_PUBLIC_SNAPSHOT_NO_PROOF"
            || !self.operation_id.starts_with("original-list-sdk1-read-reconstruct-") || !digest(&self.admission_sha256)
            || self.source_head!="f11bf08f4e9de1335616ac9000ae1fd16165546f"
            || self.core_sha256!=READ_CORE || self.origin_legacy_core_sha256!=LEGACY_CORE
            || !self.available_first_capture_tuple_matches || !self.original_public_snapshot_complete
            || self.sdk_normalized_checked_instance_obtained || self.whole_tx_equality_to_first_generation
            || self.reported_worker_os_rng_calls!=0 || self.kernel_rng_calls_measured || !self.private_body_readonly
            || self.private_body_hash_log_or_archive || self.context_authenticated || self.proof_parameters_admitted
            || self.proof_generated || self.funded_original_application || self.replay_qualified || self.qualified {
            return Err(Error::Provenance);
        } Ok(())
    }
    fn semantic(self)->CanonicalOriginalSnapshot { CanonicalOriginalSnapshot {
        before_ledger_root:self.before_ledger_root,ledger_time:self.ledger_time,
        raw_ir_sha256:self.raw_ir_sha256,sdk_ir_k:self.sdk_ir_k,model_k:self.model_k,
        model_rows_excluding_custom_gates_and_lookups:self.model_rows_excluding_custom_gates_and_lookups,
        generic_proof_policy_cap:self.generic_proof_policy_cap,binding_input_le32:self.binding_input_le32,
        communications_commitment_le32:self.communications_commitment_le32,address:self.address,segment:self.segment,
        operation_counts:self.operation_counts,public_field_count:self.public_field_count,
        original_public_fields_le32:self.original_public_fields_le32,actual_check_skips:self.actual_check_skips,
        guaranteed_original_transcript:self.guaranteed_original_transcript,
        fallible_original_transcript:self.fallible_original_transcript,call_ttl:self.call_ttl,
        auxiliary_dust_public:self.auxiliary_dust_public,
    }}
}
// A parsed PUBLIC reference, deliberately not an authenticated proof capability.
pub(crate) struct ParsedCanonicalReference { expected:CanonicalOriginalSnapshot, prior_call_parent:OriginalCallParent }
pub(crate) struct ComparisonObservation { pub(crate) canonical:CanonicalOriginalSnapshot }
fn equal_parts(expected:&CanonicalOriginalSnapshot,actual:&CanonicalOriginalSnapshot,
    prior_call_parent:&OriginalCallParent,actual_call_parent:&OriginalCallParent)->Result<(),Error> {
    if expected!=actual || prior_call_parent.0!=actual_call_parent.0 { return Err(Error::Mismatch); }Ok(())
}
impl ParsedCanonicalReference {
    /// Pure public comparison for the independent verifier; not auth/permission.
    pub(crate) fn compare_public_original(&self,actual:&CanonicalOriginalSnapshot,
        actual_call_parent:&Pedersen)->Result<(),Error>{
        actual.validate()?;let mut p=Vec::new();tagged_serialize(actual_call_parent,&mut p).map_err(|_|Error::Parent)?;
        equal_parts(&self.expected,actual,&self.prior_call_parent,&OriginalCallParent(p))
    }
    pub(crate) fn compare(&self,actual:&OriginalReconstructionPublic)->Result<ComparisonObservation,Error> {
        let projected=project(actual)?;
        equal_parts(&self.expected,&projected.canonical,&self.prior_call_parent,&projected.original_call_parent_tagged)?;
        Ok(ComparisonObservation { canonical:projected.canonical })
    }
}

// Recursive duplicate refusal plus lossless typed roundtrip closes SDK serde
// ignored-field/implicit-null gaps without copying its serialization algorithm.
struct UniqueJson(serde_json::Value);
impl<'de> Deserialize<'de> for UniqueJson {
    fn deserialize<D:serde::Deserializer<'de>>(d:D)->Result<Self,D::Error> {
        struct V;
        impl<'de> serde::de::Visitor<'de> for V {
            type Value=serde_json::Value;
            fn expecting(&self,f:&mut std::fmt::Formatter)->std::fmt::Result { f.write_str("unique public JSON") }
            fn visit_bool<E:serde::de::Error>(self,v:bool)->Result<Self::Value,E>{Ok(v.into())}
            fn visit_u64<E:serde::de::Error>(self,v:u64)->Result<Self::Value,E>{Ok(v.into())}
            fn visit_i64<E:serde::de::Error>(self,v:i64)->Result<Self::Value,E>{Ok(v.into())}
            fn visit_f64<E:serde::de::Error>(self,v:f64)->Result<Self::Value,E>{
                serde_json::Number::from_f64(v).map(serde_json::Value::Number).ok_or_else(||E::custom("public number"))}
            fn visit_str<E:serde::de::Error>(self,v:&str)->Result<Self::Value,E>{Ok(v.into())}
            fn visit_string<E:serde::de::Error>(self,v:String)->Result<Self::Value,E>{Ok(v.into())}
            fn visit_unit<E:serde::de::Error>(self)->Result<Self::Value,E>{Ok(serde_json::Value::Null)}
            fn visit_seq<A:serde::de::SeqAccess<'de>>(self,mut a:A)->Result<Self::Value,A::Error>{
                let mut v=Vec::new();while let Some(x)=a.next_element::<UniqueJson>()?{v.push(x.0);}Ok(v.into())}
            fn visit_map<A:serde::de::MapAccess<'de>>(self,mut a:A)->Result<Self::Value,A::Error>{
                let mut m=serde_json::Map::new();while let Some(k)=a.next_key::<String>()? {
                    if m.contains_key(&k){return Err(serde::de::Error::custom("duplicate public key"));}
                    let v=a.next_value::<UniqueJson>()?;m.insert(k,v.0);
                }Ok(m.into())}
        }
        d.deserialize_any(V).map(UniqueJson)
    }
}
fn strict<T:serde::de::DeserializeOwned+Serialize>(raw:&[u8])->Result<T,Error>{
    strict_public_json(raw,65536)
}
pub(crate) fn strict_public_json<T:serde::de::DeserializeOwned+Serialize>(raw:&[u8],cap:usize)->Result<T,Error>{
    if raw.is_empty() || raw.len()>cap || cap>262144 { return Err(Error::Length); }
    let value=serde_json::from_slice::<UniqueJson>(raw).map_err(|_|Error::Format)?.0;
    // Decode original bytes: official StateValue serde requires tag-first keys.
    // The duplicate-check Value is never used as a reordered SDK decoder input.
    let typed:T=serde_json::from_slice(raw).map_err(|_|Error::Format)?;
    if serde_json::to_value(&typed).map_err(|_|Error::Format)?!=value {return Err(Error::Format);}Ok(typed)
}
fn prior_matches(p:&FirstCapture,c:&CanonicalOriginalSnapshot)->Result<(),Error> {
    let provenance=&p.authenticated_admission_provenance;
    if p.schema!="original-list-sdk1-generated-public-capture/v1"
        || !p.operation_id.starts_with("original-list-sdk1-funded-capture-") || !digest(&p.admission_sha256)
        || p.status!="UNSIGNED_SDK_PUBLIC_BINDING_CAPTURE_PROOF_NOT_ADMITTED"
        || provenance.source_head!="f11bf08f4e9de1335616ac9000ae1fd16165546f" || provenance.core_sha256!=LEGACY_CORE
        || provenance.original_fixture_sha256!="f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
        || provenance.sdk_matrix_sha256!="720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8"
        || !p.local_bootstrap_observation_not_chain_attestation || p.reported_os_rng_api_calls!=2
        || p.kernel_rng_call_count_measured || p.private_body_hash_or_log || p.context_authenticated
        || p.proof_parameters_admitted || p.proof_generated || p.funded_original_application || p.qualified {
        return Err(Error::Provenance);
    }
    p.protected_directory_post_generation_metadata.validate().map_err(|_|Error::Provenance)?;
    p.seed_post_generation_metadata.validate(WorkerRole::Seed).map_err(|_|Error::Provenance)?;
    p.opening_post_generation_metadata.validate(WorkerRole::Opening).map_err(|_|Error::Provenance)?;
    if p.before_ledger_root!=c.before_ledger_root || p.ledger_time!=c.ledger_time || p.raw_ir_sha256!=c.raw_ir_sha256
        || p.sdk_ir_k!=c.sdk_ir_k || p.model_k!=c.model_k
        || p.model_rows_excluding_custom_gates_and_lookups!=c.model_rows_excluding_custom_gates_and_lookups
        || p.generic_proof_policy_cap!=c.generic_proof_policy_cap || p.binding_input_le32!=c.binding_input_le32
        || p.communications_commitment_le32!=c.communications_commitment_le32 || p.address!=c.address
        || p.segment!=c.segment || p.operation_counts!=c.operation_counts || p.public_field_count!=c.public_field_count {
        return Err(Error::Mismatch);
    }parent(&p.public_intent_parent_tagged_bytes)
}
/// Exact PUBLIC artifacts only. Hash identity is not signature authentication.
/// Future proof actor must authenticate this reference through its NEW Go.
pub(crate) fn parse_reference(read:&[u8],prior:&[u8])->Result<ParsedCanonicalReference,Error>{
    if read.is_empty()||prior.is_empty()||read.len()>65536||prior.len()>65536{return Err(Error::Length);}
    if sha(read)!=READ_SHA||sha(prior)!=FIRST_SHA{return Err(Error::Reference);}
    let envelope:ReadEnvelope=strict(read)?;envelope.provenance()?;
    finish_reference(envelope,prior)
}
// Pure, PRIVATE post-provenance decoder. Cannot authenticate/mint a Go, permit
// or candidate. Production parse_reference above keeps its exact fixed hashes.
fn finish_reference(envelope:ReadEnvelope,prior:&[u8])->Result<ParsedCanonicalReference,Error>{
    let canonical=envelope.semantic();canonical.validate()?;
    let prior:FirstCapture=strict(prior)?;
    prior_matches(&prior,&canonical)?;
    Ok(ParsedCanonicalReference { expected:canonical,
        prior_call_parent:OriginalCallParent(prior.public_intent_parent_tagged_bytes) })
}
#[cfg(test)] mod tests {
    use super::*;
    // Explicitly transformed non-authoritative PUBLIC TEST profiles. No Root
    // admission, actual machine metadata or production-reference hash transfer.
    const READ:&[u8]=include_bytes!("canonical-original-publication-test-read.json");
    const PRIOR:&[u8]=include_bytes!("canonical-original-publication-test-prior.json");
    const TEST_READ_SHA:&str="12d8e98258e96bb26edbb70c1aab5f4dfacdd9cd3e38aef1c06842f7212e1fee";
    const TEST_PRIOR_SHA:&str="c52ced5e40251e3f8b5dfd1bf8b0505de045ee64bef5dd47cfd25cf352bdb7c7";
    impl ReadEnvelope {
        fn publication_test_provenance(&self)->Result<(),Error>{
            if self.operation_id!="original-list-sdk1-read-reconstruct-publication-synthetic-profile"
                || self.admission_sha256!="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                || self.first_capture_sha256!=TEST_PRIOR_SHA
                || self.origin_capture_qualification_sha256!="eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee" {
                return Err(Error::Provenance);
            }
            self.provenance_common()
        }
    }
    // PRIVATE test-module shadow only. No caller-supplied hash/profile, public
    // success factory or production switch exists. Normal workers cannot link it.
    fn parse_reference(read:&[u8],prior:&[u8])->Result<ParsedCanonicalReference,Error>{
        if read.is_empty()||prior.is_empty()||read.len()>65536||prior.len()>65536{return Err(Error::Length);}
        if sha(read)!=TEST_READ_SHA||sha(prior)!=TEST_PRIOR_SHA{return Err(Error::Reference);}
        let envelope:ReadEnvelope=strict(read)?;envelope.publication_test_provenance()?;
        let p:FirstCapture=strict(prior)?;
        if p.operation_id!="original-list-sdk1-funded-capture-publication-synthetic-profile"
            || p.admission_sha256!="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb" {return Err(Error::Provenance);}
        finish_reference(envelope,prior)
    }
    // Test-only object-key ordering required by the official SDK StateValue
    // decoder. Arrays/values/flags are untouched; this is never authentication.
    fn wire(v:&serde_json::Value)->Vec<u8> {
        fn text(v:&serde_json::Value)->String { match v {
            serde_json::Value::Object(m)=>{
                let mut keys=m.keys().collect::<Vec<_>>();
                keys.sort_by_key(|k|(if k.as_str()=="tag"{0}else if k.as_str()=="content"{1}else{2},k.as_str()));
                format!("{{{}}}",keys.into_iter().map(|k|format!("{}:{}",serde_json::to_string(k).unwrap(),text(&m[k]))).collect::<Vec<_>>().join(","))
            },
            serde_json::Value::Array(a)=>format!("[{}]",a.iter().map(text).collect::<Vec<_>>().join(",")),
            _=>serde_json::to_string(v).unwrap(),
        }}
        let b=text(v).into_bytes();assert!(serde_json::from_slice::<serde_json::Value>(&b).unwrap()==*v);b
    }
    #[test] fn exact_public_reference_is_data_not_authenticated_capability() {
        let reference=parse_reference(READ,PRIOR).unwrap();assert_eq!(reference.expected.public_field_count,468);
        assert_eq!(reference.expected.actual_check_skips.len(),160);
        // No auth/permit/candidate constructor is available from this parser.
    }
    #[test] fn historical_42_key_wire_roundtrips_without_rewriting_reference() {
        let envelope:ReadEnvelope=strict(READ).unwrap();
        assert_eq!(serde_json::to_vec(&envelope).unwrap().as_slice(),READ);
    }
    #[test] fn size_empty_and_changed_reference_refuse() {
        assert!(matches!(parse_reference(&[],PRIOR),Err(Error::Length)));
        assert!(matches!(parse_reference(&vec![0;65537],PRIOR),Err(Error::Length)));
        let mut changed=READ.to_vec();changed.push(b' ');assert!(matches!(parse_reference(&changed,PRIOR),Err(Error::Reference)));
    }
    #[test] fn field_words_require_exact_canonical_le32() {
        assert!(canonical_fr(&[0;32]));assert!(!canonical_fr(&[0;31]));assert!(!canonical_fr(&[0;33]));
        assert!(!canonical_fr(&[255;32]));
    }
    #[test] fn missing_unknown_duplicate_and_nested_ignored_fields_refuse() {
        let value:serde_json::Value=serde_json::from_slice(READ).unwrap();
        assert!(strict::<ReadEnvelope>(&wire(&value)).is_ok());
        // Every semantic field is required, including explicit null transcript.
        let canonical=strict::<ReadEnvelope>(READ).unwrap().semantic();
        for key in serde_json::to_value(canonical).unwrap().as_object().unwrap().keys() {
            let mut missing=value.clone();missing.as_object_mut().unwrap().remove(key);
            assert!(strict::<ReadEnvelope>(&wire(&missing)).is_err(),"{key}");
        }
        let mut unknown=value.clone();unknown["unbound"]=true.into();
        assert!(strict::<ReadEnvelope>(&wire(&unknown)).is_err());
        let mut nested=value.clone();nested["fallible_original_transcript"]["unbound"]=true.into();
        assert!(strict::<ReadEnvelope>(&wire(&nested)).is_err());
        let text=std::str::from_utf8(READ).unwrap();
        let duplicate=format!("{},\"ledger_time\":0}}",&text[..text.len()-1]);
        assert!(strict::<ReadEnvelope>(duplicate.as_bytes()).is_err());
    }
    #[test] fn provenance_is_checked_separately_from_semantic_equality() {
        let mut envelope:ReadEnvelope=strict(READ).unwrap();envelope.publication_test_provenance().unwrap();
        let expected:ReadEnvelope=strict(READ).unwrap();
        envelope.core_sha256="c1b6782c7c04e70d5128b66a2c4461cecb149fe7cd180abd6a81b18aceda8424".into();
        assert!(matches!(envelope.publication_test_provenance(),Err(Error::Provenance)));
        // Core metadata is not inside CanonicalOriginalSnapshot; a future
        // proof Go validates its own legitimate new core separately.
        assert!(envelope.semantic()==expected.semantic());
    }
    #[test] fn typed_equality_covers_every_semantic_member() {
        let r=parse_reference(READ,PRIOR).unwrap();
        fn change(v:&mut serde_json::Value) { match v {
            serde_json::Value::Bool(b)=>*b=!*b,
            serde_json::Value::Number(n)=>*n=(n.as_u64().unwrap_or(0)+1).into(),
            serde_json::Value::String(s)=>s.push('x'),
            serde_json::Value::Array(a)=>a.push(serde_json::Value::Null),
            serde_json::Value::Object(m)=>change(m.values_mut().next().unwrap()),
            serde_json::Value::Null=>*v=true.into(),
        }}
        let value=serde_json::to_value(&r.expected).unwrap();
        for key in value.as_object().unwrap().keys() {
            let mut changed=value.clone();change(&mut changed[key]);
            if let Ok(actual)=strict::<CanonicalOriginalSnapshot>(&wire(&changed)) {
                assert!(equal_parts(&r.expected,&actual,&r.prior_call_parent,&r.prior_call_parent).is_err(),"{key}");
            }
        }
    }
    #[test] fn full_semantic_and_distinct_call_parent_comparisons_refuse_changes() {
        let r=parse_reference(READ,PRIOR).unwrap();
        let mut changed=r.expected.clone();changed.auxiliary_dust_public.ctime+=1;
        assert!(matches!(equal_parts(&r.expected,&changed,&r.prior_call_parent,&r.prior_call_parent),Err(Error::Mismatch)));
        let mut changed=r.expected.clone();changed.call_ttl+=1;
        assert!(equal_parts(&r.expected,&changed,&r.prior_call_parent,&r.prior_call_parent).is_err());
        let changed_parent=OriginalCallParent(vec![0]);
        assert!(equal_parts(&r.expected,&r.expected,&r.prior_call_parent,&changed_parent).is_err());
    }
    #[test] fn publication_profile_is_rejected_by_production_reference_gate() {
        assert_ne!(TEST_READ_SHA,READ_SHA);assert_ne!(TEST_PRIOR_SHA,FIRST_SHA);
        assert!(matches!(super::parse_reference(READ,PRIOR),Err(Error::Reference)));
        let e:ReadEnvelope=strict(READ).unwrap();
        assert!(matches!(e.provenance(),Err(Error::Provenance)));
    }

}
