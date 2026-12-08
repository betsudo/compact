// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Public-only authenticated operation. No private role, prover or RNG API.
use super::{Dir,Error,journal_line,sha,ff};
use super::super::{facts,PublicFileExpectation};
use super::super::super::{public_verify_admission::{AuthenticatedVerifyGo,VerifyTerms},
    canonical_original_snapshot::{self,CanonicalOriginalSnapshot,RequiredTranscript},
    checked_original_params::decode_fixed_original_k10};
use midnight_compact_runtime::ledger::{DefaultDB,contract_address_bytes};
use midnight_ledger::structure::{Intent,Signature,ProofMarker,ContractAction,ProofVersioned};
use midnight_serialize::{Tagged,peek_tag,tagged_deserialize,tagged_serialize};
use midnight_transient_crypto::{commitment::Pedersen,curve::Fr,proofs::{ParamsVerifier,VerifierKey}};
use rustix::fs::{openat,fchmod,OFlags,Mode};
use serde::{Serialize,Deserialize};
use std::{fs::File,io::{Cursor,Write}};
type PublicIntent=Intent<Signature,ProofMarker,Pedersen,DefaultDB>;
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct Artifact{basename:String,sha256:String,bytes:u64}
// All47 exact producer fields, including explicitly present null transcripts.
// Deserialize ORIGINAL bytes after duplicate checking: StateValue is tag-first.
#[derive(Serialize,Deserialize)]#[serde(deny_unknown_fields)]
struct ProducerPublic{
    schema:String,status:String,operation_id:String,admission_sha256:String,
    source_head:String,core_sha256:String,full_source_manifest_sha256:String,normal_elf_sha256:String,
    original_fixture_sha256:String,raw_ir_sha256:String,sdk_matrix_sha256:String,
    canonical_read_sha256:String,prior_capture_sha256:String,read_qualification_sha256:String,
    fresh_keygen_qualification_sha256:String,parameter_family_qualification_sha256:String,
    parameter_sha256:String,verifier_sha256:String,before_ledger_root:String,ledger_time:u64,
    sdk_ir_k:u8,model_k:u8,model_rows:usize,generic_proof_policy_cap:u8,
    full_original_match:bool,original_snapshot:CanonicalOriginalSnapshot,
    normalized_fields_le32:Vec<Vec<u8>>,actual_skips:Vec<Option<usize>>,
    normalized_guaranteed_transcript:RequiredTranscript,normalized_fallible_transcript:RequiredTranscript,
    normalized_statement_from_returned_sdk_call:bool,
    original_fields_equal_returned:bool,original_transcripts_equal_returned:bool,
    public_intent_artifact:Artifact,public_binding_marker:String,ledger_ready_intent:bool,
    reported_worker_os_rng_calls:u8,kernel_rng_calls_measured:bool,private_body_hash_log_archive:bool,
    authenticated_proof_admission:bool,context_authenticated:bool,proof_generated:bool,
    independently_vk_verified:bool,dust_proof_generated:bool,funded_original_application:bool,
    replay_qualified:bool,qualified:bool,
}
fn profile(p:&ProducerPublic,t:&VerifyTerms)->Result<(),Error>{
    if p.schema!="original-list-sdk1-original-intent-proof-public/v1"
        ||p.status!="ORIGINAL_PROOF_PUBLIC_COMMITMENT_MARKER_UNSEALED_NOT_INDEPENDENTLY_VERIFIED"
        ||p.operation_id!=t.producer.operation_id||p.admission_sha256!=t.producer.admission_sha256
        ||p.source_head!=t.source_head||p.core_sha256!=t.producer_core_sha256
        ||p.full_source_manifest_sha256!=t.producer.full_source_manifest_sha256||p.normal_elf_sha256!=t.producer.normal_elf_sha256
        ||p.original_fixture_sha256!="f4abf4ac690c8cde0ab283f1d57e5f441f24d3dc5e08d7b165a02bc12d00accf"
        ||p.raw_ir_sha256!="f148e95007fa0f54221d0bfc54f2f5ba74d9505de87e3e2ec9fbad72bfc00381"
        ||p.sdk_matrix_sha256!=t.sdk_matrix_sha256||p.canonical_read_sha256!=t.canonical_read_sha256
        ||p.prior_capture_sha256!=t.prior_capture_sha256||p.read_qualification_sha256!=t.producer.read_qualification_sha256
        ||p.fresh_keygen_qualification_sha256!=t.fresh_keygen_qualification_sha256
        ||p.parameter_family_qualification_sha256!=t.parameter_family_qualification_sha256
        ||p.parameter_sha256!=t.parameters.sha256||p.verifier_sha256!=t.verifier.sha256
        ||p.before_ledger_root!=p.original_snapshot.before_ledger_root||p.ledger_time!=p.original_snapshot.ledger_time
        ||p.sdk_ir_k!=10||p.model_k!=10||p.model_rows!=545||p.generic_proof_policy_cap!=8
        ||!p.full_original_match||!p.normalized_statement_from_returned_sdk_call
        ||p.normalized_fields_le32.len()!=468||p.actual_skips.len()!=160||p.actual_skips.iter().any(Option::is_some)
        ||p.actual_skips!=p.original_snapshot.actual_check_skips
        ||p.public_intent_artifact.basename!=t.produced.intent.basename
        ||p.public_intent_artifact.sha256!=t.produced.intent_sha256||p.public_intent_artifact.bytes!=t.produced.intent.bytes
        ||p.public_binding_marker!="Pedersen"||p.ledger_ready_intent||p.reported_worker_os_rng_calls!=1
        ||p.kernel_rng_calls_measured||p.private_body_hash_log_archive||!p.authenticated_proof_admission
        ||p.context_authenticated||!p.proof_generated||p.independently_vk_verified||p.dust_proof_generated
        ||p.funded_original_application||p.replay_qualified||p.qualified{return Err(Error::Material);}Ok(())
}
fn fields(raw:&[Vec<u8>])->Result<Vec<Fr>,Error>{
    if raw.len()!=468{return Err(Error::Material);}
    raw.iter().map(|b|{if b.len()!=32{return Err(Error::Material);}let f=Fr::from_le_bytes(b).ok_or(Error::Material)?;
        if f.as_le_bytes()!=*b{return Err(Error::Material);}Ok(f)}).collect()
}
fn public_intent(bytes:&[u8])->Result<PublicIntent,Error>{
    let mut c=Cursor::new(bytes);
    if peek_tag(&mut c).map_err(|_|Error::Material)?!=<PublicIntent as Tagged>::tag().as_ref(){return Err(Error::Material);}
    let intent:PublicIntent=tagged_deserialize(&mut c).map_err(|_|Error::Material)?;
    if c.position()!=bytes.len()as u64{return Err(Error::Material);}
    let mut b=vec![0u8;bytes.len()];let n={let mut w=Cursor::new(b.as_mut_slice());tagged_serialize(&intent,&mut w).map_err(|_|Error::Material)?;w.position()};
    if n!=bytes.len()as u64||b!=bytes{return Err(Error::Material);}Ok(intent)
}
fn verifier(bytes:&[u8])->Result<VerifierKey,Error>{
    let mut c=Cursor::new(bytes);
    if peek_tag(&mut c).map_err(|_|Error::Material)?!=<VerifierKey as Tagged>::tag().as_ref(){return Err(Error::Material);}
    let vk:VerifierKey=tagged_deserialize(&mut c).map_err(|_|Error::Material)?;
    if c.position()!=bytes.len()as u64{return Err(Error::Material);}vk.init().map_err(|_|Error::Material)?;
    let mut b=vec![0u8;bytes.len()];let n={let mut w=Cursor::new(b.as_mut_slice());tagged_serialize(&vk,&mut w).map_err(|_|Error::Material)?;w.position()};
    if n!=bytes.len()as u64||b!=bytes{return Err(Error::Material);}Ok(vk)
}
// Only this private helper can wrap the SAME immutable full checked buffer.
// ParamsVerifier::read internally uses RawBytesUnchecked; it never receives
// arbitrary/new bytes or a static/default parameter source in this worker.
fn checked_verifier_params(bytes:&[u8])->Result<ParamsVerifier,Error>{
    let _fully_checked=decode_fixed_original_k10(bytes).map_err(|_|Error::Material)?;
    let mut c=Cursor::new(bytes);let p=ParamsVerifier::read(&mut c).map_err(|_|Error::Material)?;
    if c.position()!=bytes.len()as u64{return Err(Error::Material);}Ok(p)
}
fn named_unchanged(dir:&Dir<'_>,e:&PublicFileExpectation)->Result<(),Error>{
    let f=File::from(openat(&dir.file,e.basename.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_|Error::Metadata)?);
    if !facts(&f).map_err(|_|Error::Metadata)?.file_matches(e){return Err(Error::Metadata);}
    // These input directories are READONLY, so all recorded metadata remains
    // exact; output/journal directories use the existing child-write guard.
    let _=super::super::directory(dir.initial).map_err(|_|Error::Metadata)?;dir.stable()?;Ok(())
}
fn publish(dir:&Dir<'_>,name:&str,bytes:&[u8])->Result<(),Error>{
    if bytes.is_empty()||bytes.len()+1>65536{return Err(Error::Output);}
    let mut f=dir.create(name)?;f.write_all(bytes).map_err(|_|Error::Output)?;f.sync_all().map_err(|_|Error::Output)?;
    fchmod(&f,Mode::from_bits_truncate(0o400)).map_err(|_|Error::Output)?;f.sync_all().map_err(|_|Error::Output)?;dir.file.sync_all().map_err(|_|Error::Output)?;
    let e=ff(name,facts(&f).map_err(|_|Error::Output)?);
    if e.mode!=0o400||e.nlink!=1||e.uid!=1000||e.bytes!=bytes.len()as u64{return Err(Error::Output);}named_unchanged_output(dir,&e)?;Ok(())
}
fn named_unchanged_output(dir:&Dir<'_>,e:&PublicFileExpectation)->Result<(),Error>{
    let f=File::from(openat(&dir.file,e.basename.as_str(),OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_|Error::Output)?);
    if !facts(&f).map_err(|_|Error::Output)?.file_matches(e){return Err(Error::Output);}dir.stable()?;Ok(())
}
fn no_tracing()->bool{tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>())}
pub(super) fn execute(auth:AuthenticatedVerifyGo)->Result<(),Error>{
    if !no_tracing(){return Err(Error::Tracing);}let t=auth.terms();
    let journal=Dir::open(&t.targets.journal)?;
    let mut consumed=journal.create(&format!("original-list-sdk1-public-verify-{}.consumed",t.operation_slot)).map_err(|_|Error::Consumed)?;
    journal_line(&mut consumed,&journal,serde_json::json!({"schema":"original-list-sdk1-public-verification-consumption/v1",
        "operation_id":t.operation_id,"admission_sha256":auth.body_sha256(),"state":"CONSUMED_NO_RETRY","private_read":false}))?;
    let result=(||->Result<(),Error>{
        let produced=Dir::open(&t.produced.directory)?;let vd=Dir::open(&t.verifier.directory)?;let pd=Dir::open(&t.parameters.directory)?;
        let output=Dir::open(&t.targets.output)?;
        let json=produced.material(&t.produced.json,&t.produced.json_sha256,262144)?;
        let producer:ProducerPublic=canonical_original_snapshot::strict_public_json(&json,262144).map_err(|_|Error::Material)?;
        profile(&producer,t)?;
        let ib=produced.material(&t.produced.intent,&t.produced.intent_sha256,1048576)?;
        let intent=public_intent(&ib)?;
        if intent.guaranteed_unshielded_offer.is_some()||intent.fallible_unshielded_offer.is_some()||intent.dust_actions.is_some()
            ||intent.ttl.to_secs()!=t.expected_ttl||producer.original_snapshot.call_ttl!=t.expected_ttl
            ||producer.original_snapshot.segment!=t.segment{return Err(Error::Material);}
        let mut actions=intent.actions.iter_deref();
        let Some(ContractAction::Call(call))=actions.next()else{return Err(Error::Material);};
        if actions.next().is_some()||contract_address_bytes(&call.address).0.as_slice()!=t.expected_address.as_slice()
            ||producer.original_snapshot.address!=t.expected_address||call.entry_point.0.as_slice()!=b"test"{return Err(Error::Material);}
        let mut parent=Vec::new();tagged_serialize(&intent.binding_commitment,&mut parent).map_err(|_|Error::Material)?;
        if parent!=t.expected_parent_tagged{return Err(Error::Material);}
        auth.reference().compare_public_original(&producer.original_snapshot,&intent.binding_commitment).map_err(|_|Error::Material)?;
        let actual=call.public_inputs(intent.binding_commitment).map_err(|_|Error::Material)?;
        let reported=fields(&producer.normalized_fields_le32)?;
        if actual.len()!=468||actual!=reported{return Err(Error::Material);}
        let guaranteed=RequiredTranscript(call.guaranteed_transcript.as_ref().map(|v|(**v).clone()));
        let fallible=RequiredTranscript(call.fallible_transcript.as_ref().map(|v|(**v).clone()));
        if producer.normalized_guaranteed_transcript!=guaranteed||producer.normalized_fallible_transcript!=fallible
            ||producer.original_fields_equal_returned!=(producer.original_snapshot.original_public_fields_le32==producer.normalized_fields_le32)
            ||producer.original_transcripts_equal_returned!=(producer.original_snapshot.guaranteed_original_transcript==guaranteed
                &&producer.original_snapshot.fallible_original_transcript==fallible)
            ||call.communication_commitment.as_le_bytes()!=producer.original_snapshot.communications_commitment_le32{return Err(Error::Material);}
        let vkbytes=vd.material(&t.verifier.file,&t.verifier.sha256,1048576)?;let vk=verifier(&vkbytes)?;
        let srs=pd.material(&t.parameters.file,&t.parameters.sha256,196996)?;let params=checked_verifier_params(&srs)?;
        let ProofVersioned::V3(proof)=&call.proof else{return Err(Error::Material);};
        if proof.0.is_empty()||!no_tracing(){return Err(Error::Material);}
        // Exactly THREE genuine official calls, positive first. Changed payload
        // is internal to cloned opaque Proof, never the outer file framing.
        vk.verify(&params,proof,actual.iter().copied()).map_err(|_|Error::Capture)?;
        let mut changed=actual.clone();changed[0]=changed[0]+Fr::from(1u64);
        if vk.verify(&params,proof,changed.into_iter()).is_ok(){return Err(Error::Capture);}
        let mut corrupt=proof.clone();corrupt.0[0]^=1;
        if vk.verify(&params,&corrupt,actual.iter().copied()).is_ok(){return Err(Error::Capture);}
        named_unchanged(&produced,&t.produced.json)?;named_unchanged(&produced,&t.produced.intent)?;
        named_unchanged(&vd,&t.verifier.file)?;named_unchanged(&pd,&t.parameters.file)?;
        let dto=serde_json::json!({"schema":"original-list-sdk1-public-intent-verification/v1",
            "status":"OFFICIAL_VK_POSITIVE_AND_TWO_OFFICIAL_ERRORS_PUBLIC_MARKER_ONLY",
            "operation_id":t.operation_id,"admission_sha256":auth.body_sha256(),
            "full_source_manifest_sha256":auth.source_manifest_sha256(),"normal_elf_sha256":auth.normal_elf_sha256(),
            "producer_operation_id":t.producer.operation_id,"producer_admission_sha256":t.producer.admission_sha256,
            "producer_qualification_sha256":t.producer.qualification_sha256,"producer_json_sha256":t.produced.json_sha256,
            "public_intent_sha256":t.produced.intent_sha256,"verifier_sha256":t.verifier.sha256,"parameter_sha256":t.parameters.sha256,
            "canonical_read_sha256":t.canonical_read_sha256,"prior_capture_sha256":t.prior_capture_sha256,
            "segment":t.segment,"actual_fields_compared":468,"actual_skips_compared":160,"official_verify_calls":3,
            "positive_verified":true,"changed_field_official_error":true,"changed_payload_official_error":true,
            "algebraic_counterproof_claimed":false,"public_binding_marker":"Pedersen","ledger_ready_intent":false,
            "private_read":false,"entropy":false,"keygen":false,"prove":false,"dust":false,"seal":false,
            "funded_original_application":false,"replay_qualified":false,"native_linux_ci":false,"qualified":false});
        let bytes=serde_json::to_vec(&dto).map_err(|_|Error::Output)?;publish(&output,&t.targets.basename,&bytes)?;
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"PUBLIC_VERIFICATION_AND_TWO_ERRORS_COMPLETE_NO_RETRY",
            "metadata_sha256":sha(&bytes),"official_verify_calls":3,"private_read":false}))?;
        println!("{}",String::from_utf8(bytes).map_err(|_|Error::Output)?);Ok(())
    })();
    if result.is_err(){let _=journal_line(&mut consumed,&journal,serde_json::json!({"state":"FAILED_CONSUMED_NO_RETRY","private_read":false,"official_verify_may_have_occurred":true}));}result
}
#[cfg(test)]mod tests{use super::*;
    #[test]fn canonical_field_boundaries_refuse_wrong_width_or_modulus(){
        let valid=vec![vec![0u8;32];468];assert!(fields(&valid).is_ok());
        let mut b=valid.clone();b[0].pop();assert!(fields(&b).is_err());
        b=valid.clone();b[467].push(0);assert!(fields(&b).is_err());
        b=valid.clone();b[233]=vec![255;32];assert!(fields(&b).is_err());assert!(fields(&valid[..467]).is_err());
    }
    #[test]fn producer_missing_unknown_or_duplicate_fields_refuse_without_proof_or_srs(){
        for raw in [br#"{}"#.as_slice(),br#"{"schema":"x","schema":"x"}"#.as_slice(),br#"{"unexpected":true}"#.as_slice()]{
            assert!(canonical_original_snapshot::strict_public_json::<ProducerPublic>(raw,262144).is_err());
        }
        assert!(canonical_original_snapshot::strict_public_json::<ProducerPublic>(&vec![b' ';262145],262144).is_err());
    }
}
