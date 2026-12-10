// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! New authenticated proof operation child; private frame never leaves here.
use super::{Dir,Error,load_canonical_materials,closed_resolver,journal_line,sha,read_role32,ff};
use super::super::{hold_metadata,stable_metadata,facts,WorkerRole};
use super::super::super::{proof_worker_admission::AuthenticatedProofGo,
    checked_original_params::decode_fixed_original_k10,capture_core::build_original_test_candidate,
    original_intent_proof::prove_authenticated_matched};
use midnight_ledger::prove::Resolver as LedgerResolver;
use midnight_transient_crypto::{curve::Fr,proofs::ParamsProver};
use rand::{RngCore,SeedableRng,rngs::{OsRng,StdRng}};
use rustix::fs::{openat,fchmod,Mode,OFlags};
use serde::Serialize;
use std::{fs::File,io::{Write,Cursor}};
use midnight_compact_runtime::ledger::DefaultDB;
use midnight_onchain_runtime::transcript::Transcript;
use super::super::super::canonical_original_snapshot::CanonicalOriginalSnapshot;
// Concrete material result only; constructor is private to this authenticated
// operation. No seed/opening/preimage/wallet value is stored or exposed here.
pub(crate) struct BoundProofRoles {raw:Vec<u8>,params:ParamsProver,resolver:LedgerResolver,admission_sha256:String}
impl BoundProofRoles {
    pub(crate) fn consume_bound(self,auth:&AuthenticatedProofGo)->Result<(Vec<u8>,ParamsProver,LedgerResolver),()>{
        if self.admission_sha256!=auth.body_sha256(){return Err(());}Ok((self.raw,self.params,self.resolver))
    }
}
struct Secrets{seed:[u8;32],opening:[u8;32],fresh_proof_seed:[u8;32]}
impl Drop for Secrets{fn drop(&mut self){self.seed.fill(0);self.opening.fill(0);self.fresh_proof_seed.fill(0);}}
#[derive(Serialize)]
struct Artifact{basename:String,sha256:String,bytes:u64}
// Typed direct serialization preserves official StateValue tag-first wire order;
// do not route SDK public transcripts through serde_json::Value normalization.
#[derive(Serialize)]
struct ProofPublic<'a>{
    schema:&'static str,status:&'static str,operation_id:&'a str,admission_sha256:&'a str,
    source_head:&'a str,core_sha256:&'a str,full_source_manifest_sha256:&'a str,normal_elf_sha256:&'a str,
    original_fixture_sha256:&'a str,raw_ir_sha256:&'static str,sdk_matrix_sha256:&'a str,
    canonical_read_sha256:&'a str,prior_capture_sha256:&'a str,read_qualification_sha256:&'a str,
    fresh_keygen_qualification_sha256:&'a str,parameter_family_qualification_sha256:&'a str,
    parameter_sha256:&'a str,verifier_sha256:&'a str,before_ledger_root:String,ledger_time:u64,
    sdk_ir_k:u8,model_k:u8,model_rows:usize,generic_proof_policy_cap:u8,
    full_original_match:bool,original_snapshot:&'a CanonicalOriginalSnapshot,
    normalized_fields_le32:Vec<Vec<u8>>,actual_skips:&'a[Option<usize>],
    normalized_guaranteed_transcript:Option<Transcript<DefaultDB>>,
    normalized_fallible_transcript:Option<Transcript<DefaultDB>>,
    normalized_statement_from_returned_sdk_call:bool,
    original_fields_equal_returned:bool,original_transcripts_equal_returned:bool,
    public_intent_artifact:Artifact,public_binding_marker:&'static str,ledger_ready_intent:bool,
    reported_worker_os_rng_calls:u8,kernel_rng_calls_measured:bool,private_body_hash_log_archive:bool,
    authenticated_proof_admission:bool,context_authenticated:bool,proof_generated:bool,
    independently_vk_verified:bool,dust_proof_generated:bool,funded_original_application:bool,
    replay_qualified:bool,qualified:bool,
}
// All arguments/data are PUBLIC output; never accepts a private-bearing type.
fn publish(dir:&Dir<'_>,name:&str,file:&mut File,body:&[u8],cap:u64)->Result<Artifact,Error>{
    if body.is_empty()||body.len()as u64>cap{return Err(Error::Output);}
    file.write_all(body).map_err(|_|Error::Output)?;file.sync_all().map_err(|_|Error::Output)?;
    fchmod(&*file,Mode::from_bits_truncate(0o400)).map_err(|_|Error::Output)?;
    file.sync_all().map_err(|_|Error::Output)?;dir.file.sync_all().map_err(|_|Error::Output)?;
    let expected=ff(name,facts(file).map_err(|_|Error::Output)?);
    if expected.uid!=1000||expected.mode!=0o400||expected.nlink!=1||expected.bytes!=body.len()as u64{return Err(Error::Output);}
    let named=File::from(openat(&dir.file,name,OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty()).map_err(|_|Error::Output)?);
    if !facts(&named).map_err(|_|Error::Output)?.file_matches(&expected){return Err(Error::Output);}
    // Hash the typed serialized PUBLIC buffer only. No output-body readback:
    // a separately admitted Rust verifier must open/rehash the actual artifact.
    if !facts(file).map_err(|_|Error::Output)?.file_matches(&expected){return Err(Error::Output);}
    dir.stable()?;Ok(Artifact{basename:name.into(),sha256:sha(body),bytes:body.len()as u64})
}
fn no_tracing()->bool{tracing::dispatcher::get_default(|d|d.is::<tracing::subscriber::NoSubscriber>())}
pub(super) fn execute(auth:AuthenticatedProofGo)->Result<(),Error>{
    if !no_tracing(){return Err(Error::Tracing);}let t=auth.terms();
    let journal=Dir::open(&t.targets.journal)?;
    let name=format!("original-list-sdk1-proof-{}.consumed",t.operation_slot);
    let mut consumed=journal.create(&name).map_err(|_|Error::Consumed)?;
    journal_line(&mut consumed,&journal,serde_json::json!({"schema":"original-list-sdk1-original-proof-consumption/v1",
        "operation_id":t.operation_id,"operation_slot":t.operation_slot,"admission_sha256":auth.body_sha256(),
        "state":"CONSUMED_NO_RETRY","private_read_may_have_occurred":false,"fresh_entropy_may_have_occurred":false}))?;
    let result=(||->Result<(),Error>{
        let output=Dir::open(&t.targets.output)?;
        let mut intent_file=output.create(&t.targets.intent_basename)?;
        let mut public_file=output.create(&t.targets.public_basename)?;
        // Both actual initialized canonical key material and checked canonical
        // fixedk10 parameters are admitted/loaded before any secret body READ.
        let material=load_canonical_materials(&t.materials)?;
        let pd=Dir::open(&t.parameters.directory)?;
        let public_params=pd.material(&t.parameters.file,&t.parameters.sha256,196996)?;
        let params=decode_fixed_original_k10(&public_params).map_err(|_|Error::Material)?.into_params();
        let capture_resolver=closed_resolver(material.pk.clone(),material.vk.clone(),material.binary.clone())?;
        let proof_resolver=closed_resolver(material.pk,material.vk,material.binary)?;
        let roles=BoundProofRoles{raw:material.raw.clone(),params,resolver:proof_resolver,admission_sha256:auth.body_sha256().into()};
        let seed=hold_metadata(&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
        let opening=hold_metadata(&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"BEFORE_READ_RECONSTRUCTION_NO_RETRY",
            "private_read_may_have_occurred":true,"fresh_entropy_may_have_occurred":false}))?;
        let mut secrets=Secrets{seed:[0;32],opening:[0;32],fresh_proof_seed:[0;32]};
        read_role32(&seed,&t.store,&t.seed,WorkerRole::Seed,&mut secrets.seed)?;
        read_role32(&opening,&t.store,&t.opening,WorkerRole::Opening,&mut secrets.opening)?;
        let scalar=Fr::from_le_bytes(&secrets.opening).ok_or(Error::Secret)?;
        if scalar.as_le_bytes().as_slice()!=secrets.opening.as_slice()||scalar==Fr::from(0u64)||secrets.seed.iter().all(|b|*b==0){return Err(Error::Secret);}
        let reconstruction_rng=StdRng::from_seed(secrets.seed);secrets.seed.fill(0);secrets.opening.fill(0);
        if !no_tracing(){return Err(Error::Tracing);}
        let candidate=futures_executor::block_on(build_original_test_candidate(reconstruction_rng,scalar,material.verifier,&material.raw,&capture_resolver))
            .map_err(|_|Error::Capture)?;
        // SAME exact opaque candidate is captured, fully compared and consumed.
        // A digest/boolean/public supplied vector cannot manufacture this match.
        let (matched,observation)=futures_executor::block_on(candidate.observe_canonical_match(auth.reference(),&material.raw,capture_resolver))
            .map_err(|_|Error::Capture)?;
        stable_metadata(&seed,&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
        stable_metadata(&opening,&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"FULL_CANONICAL_ORIGINAL_MATCH_BEFORE_FRESH_ENTROPY",
            "canonical_read_sha256":t.canonical_read_sha256,"prior_capture_sha256":t.prior_capture_sha256,
            "fresh_entropy_may_have_occurred":true,"original_proof_max":1,"dust_proof_forbidden":true}))?;
        // ONE explicit new OS RNG API call AFTER complete match; not a claim
        // about kernel syscall counts. Never reuse reconstruction seed/opening.
        OsRng.try_fill_bytes(&mut secrets.fresh_proof_seed).map_err(|_|Error::Entropy)?;
        if secrets.fresh_proof_seed.iter().all(|b|*b==0){return Err(Error::Entropy);}
        let fresh_proof_rng=StdRng::from_seed(secrets.fresh_proof_seed);secrets.fresh_proof_seed.fill(0);
        if !no_tracing(){return Err(Error::Tracing);}
        let (continuation,actual)=futures_executor::block_on(prove_authenticated_matched(matched,&auth,roles,fresh_proof_rng))
            .map_err(|_|Error::Capture)?;
        stable_metadata(&seed,&t.store,&t.seed,WorkerRole::Seed).map_err(|_|Error::Metadata)?;
        stable_metadata(&opening,&t.store,&t.opening,WorkerRole::Opening).map_err(|_|Error::Metadata)?;
        // Strict PUBLIC commitment marker, NOT private PedersenRandomness intent.
        let mut intent=vec![0u8;t.targets.intent_max_bytes as usize];
        let intent_bytes={let mut w=Cursor::new(intent.as_mut_slice());continuation.write_public_commitment_marker(&mut w).map_err(|_|Error::Output)?;w.position()};
        intent.truncate(intent_bytes as usize);
        let intent_artifact=publish(&output,&t.targets.intent_basename,&mut intent_file,&intent,t.targets.intent_max_bytes)?;
        let n=&actual.normalized;
        let dto=ProofPublic {
            schema:"original-list-sdk1-original-intent-proof-public/v1",
            status:"ORIGINAL_PROOF_PUBLIC_COMMITMENT_MARKER_UNSEALED_NOT_INDEPENDENTLY_VERIFIED",
            operation_id:&t.operation_id,admission_sha256:auth.body_sha256(),source_head:&t.source_head,core_sha256:&t.core_sha256,
            full_source_manifest_sha256:auth.source_manifest_sha256(),normal_elf_sha256:auth.normal_elf_sha256(),
            original_fixture_sha256:&t.original_fixture_sha256,raw_ir_sha256:actual.raw_ir_sha256,sdk_matrix_sha256:&t.sdk_matrix_sha256,
            canonical_read_sha256:&t.canonical_read_sha256,prior_capture_sha256:&t.prior_capture_sha256,read_qualification_sha256:&t.read_qualification_sha256,
            fresh_keygen_qualification_sha256:&t.materials.fresh_keygen_evidence_sha256,
            parameter_family_qualification_sha256:&t.parameters.family_qualification_sha256,
            parameter_sha256:&t.parameters.sha256,verifier_sha256:&t.materials.verifier_sha256,
            before_ledger_root:format!("{:?}",actual.before_ledger_root),ledger_time:actual.ledger_time.to_secs(),
            sdk_ir_k:actual.sdk_ir_k,model_k:actual.model_k,model_rows:actual.model_rows_excluding_custom_gates_and_lookups,generic_proof_policy_cap:8,
            full_original_match:true,original_snapshot:&observation.canonical,
            normalized_fields_le32:n.public_fields.iter().map(Fr::as_le_bytes).collect(),actual_skips:&n.actual_skips,
            normalized_guaranteed_transcript:n.call.guaranteed_transcript.as_ref().map(|t|(**t).clone()),
            normalized_fallible_transcript:n.call.fallible_transcript.as_ref().map(|t|(**t).clone()),
            normalized_statement_from_returned_sdk_call:n.normalized_call_from_sdk_proof_result,
            original_fields_equal_returned:n.original_fields_equal_returned,original_transcripts_equal_returned:n.original_transcripts_equal_returned,
            public_intent_artifact:intent_artifact,public_binding_marker:"Pedersen",ledger_ready_intent:false,
            reported_worker_os_rng_calls:1,kernel_rng_calls_measured:false,private_body_hash_log_archive:false,
            authenticated_proof_admission:true,context_authenticated:false,proof_generated:true,
            independently_vk_verified:false,dust_proof_generated:false,funded_original_application:false,replay_qualified:false,qualified:false,
        };
        let bytes=serde_json::to_vec(&dto).map_err(|_|Error::Output)?;
        if bytes.len()as u64+1>t.targets.public_max_bytes{return Err(Error::Output);}
        let public_artifact=publish(&output,&t.targets.public_basename,&mut public_file,&bytes,t.targets.public_max_bytes)?;
        journal_line(&mut consumed,&journal,serde_json::json!({"state":"ORIGINAL_PROOF_COMPLETED_PUBLIC_MARKER_UNSEALED_NO_DUST_NO_APPLY",
            "public_json":public_artifact,"proof_generated":true,"independently_verified":false,"private_body_hash_log_archive":false}))?;
        println!("{}",String::from_utf8(bytes).map_err(|_|Error::Output)?);
        // continuation retains unprovenTx/provedintent/privateSDKstate until
        // this operation ends, without exporting/serializing those internals.
        Ok(())
    })();
    if result.is_err(){let _=journal_line(&mut consumed,&journal,serde_json::json!({"state":"FAILED_CONSUMED_NO_RETRY",
        "private_read_may_have_occurred":true,"fresh_entropy_may_have_occurred":true,"proof_may_have_occurred":true}));}
    result
}
