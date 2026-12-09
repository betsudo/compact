// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Fixed official PUBLIC textual Dust source measurement, never a proof gate.
use midnight_transient_crypto::proofs::Zkir as CurrentZkir;
use midnight_zkir_dust_legacy::{IrMinorVersion,IrSource as LegacyIr};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};
use std::io::Cursor;
const SOURCE:&[u8]=include_bytes!("official-dust-spend-v2-source.zkir");
const SOURCE_BYTES:usize=29018;
const SOURCE_SHA:&str="34a9adee3f20e5042da73432dc081973b53687e7bc30dd9efc046061f3d172cb";
const NATIVE_KEY:&str="midnight/dust/spend";
const SOURCE_CAP:usize=65536;
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(super) enum Error{Arguments,Length,Source,Header,Version,Selector,Parse,Output}
impl Error{pub(super) fn code(self)->&'static str{match self{
    Self::Arguments=>"REFUSED: DUST_PUBLIC_DEGREE_NO_ARGUMENTS",Self::Length=>"REFUSED: DUST_PUBLIC_SOURCE_LENGTH",
    Self::Source=>"REFUSED: DUST_PUBLIC_SOURCE_IDENTITY",Self::Header=>"REFUSED: DUST_PUBLIC_SOURCE_HEADER",
    Self::Version=>"REFUSED: DUST_PUBLIC_SOURCE_VERSION",Self::Selector=>"REFUSED: DUST_PUBLIC_SOURCE_KEY",
    Self::Parse=>"REFUSED: DUST_PUBLIC_SOURCE_PARSE",Self::Output=>"REFUSED: DUST_PUBLIC_DEGREE_OUTPUT"}}}
#[derive(Deserialize)]#[serde(deny_unknown_fields)]
struct Version{major:u64,minor:u64}
// Header-only validation is private. Full source identity binds every byte;
// the official legacy parser below decodes the complete instruction stream.
#[derive(Deserialize)]
struct Header{version:Version,num_inputs:u32,do_communications_commitment:bool}
fn selector(key:&str)->Result<(),Error>{if key!=NATIVE_KEY{return Err(Error::Selector);}Ok(())}
fn bound(raw:&[u8])->Result<(),Error>{
    if raw.is_empty()||raw.len()>SOURCE_CAP{return Err(Error::Length);}Ok(())
}
fn source_identity(raw:&[u8])->Result<(),Error>{
    bound(raw)?;
    if raw.len()!=SOURCE_BYTES||format!("{:x}",Sha256::digest(raw))!=SOURCE_SHA{return Err(Error::Source);}Ok(())
}
fn header(raw:&[u8])->Result<(),Error>{
    bound(raw)?;let h:Header=serde_json::from_slice(raw).map_err(|_|Error::Header)?;
    if h.version.major!=2||h.version.minor!=0{return Err(Error::Version);}
    // These are textual-source header facts, NOT the public input count or k.
    if h.num_inputs!=146||h.do_communications_commitment{return Err(Error::Header);}Ok(())
}
fn dispatch_version(v:&IrMinorVersion)->Result<(),Error>{
    match v{IrMinorVersion::V0=>Ok(()),_=>Err(Error::Version)}
}
// Function-item assertion binds the trait to CURRENT transient3, not the old
// trait or an inherent cost-model method. Actual k is unknown until Root runs.
const _:fn(&LegacyIr)->u8=<LegacyIr as CurrentZkir>::k;
fn parse_fixed(raw:&[u8],key:&str)->Result<LegacyIr,Error>{
    selector(key)?;source_identity(raw)?;header(raw)?;
    let mut c=Cursor::new(raw);let ir=LegacyIr::load(&mut c).map_err(|_|Error::Parse)?;
    if c.position()!=raw.len()as u64{return Err(Error::Parse);}
    dispatch_version(&ir.version)?;Ok(ir)
}
#[derive(Serialize)]
struct PublicDegree{
    schema:&'static str,status:&'static str,key_location:&'static str,
    source_package:&'static str,source_path:&'static str,source_sha256:&'static str,source_bytes:usize,
    declared_major:u8,declared_minor:u8,legacy_parser_package:&'static str,current_trait_package:&'static str,
    version_dispatch:&'static str,version_aware_k:u8,baseline_contract_sdk_matrix_sha256:&'static str,
    generic_proof_policy_cap:u8,additional_legacy_root_edge:bool,new_graph_qualified:bool,parameters_selected:bool,keygen:bool,proof:bool,
    private_context:bool,entropy:bool,funding:bool,new_admission:bool,qualified:bool,
}
pub(super) fn dispatch(arguments:usize)->Result<(),Error>{
    if arguments!=0{return Err(Error::Arguments);}
    let ir=parse_fixed(SOURCE,NATIVE_KEY)?;
    // Official 2.2 implementation dispatches V0 to its old relation k. Do NOT
    // use model().k(), VK max-degree14,138 PIs or2912 proof bytes as a proxy.
    let k=<LegacyIr as CurrentZkir>::k(&ir);
    let dto=PublicDegree{schema:"original-list-sdk1-public-dust-source-degree/v1",
        status:"PUBLIC_TEXT_SOURCE_VERSION_AWARE_DEGREE_ONLY_NO_PROOF_AUTHORITY",key_location:NATIVE_KEY,
        source_package:"midnight-ledger-v9=1.0.1",source_path:"static/dust/spend.zkir",
        source_sha256:SOURCE_SHA,source_bytes:SOURCE_BYTES,declared_major:2,declared_minor:0,
        legacy_parser_package:"midnight-zkir=2.2.0",current_trait_package:"midnight-transient-crypto=3.0.1",
        version_dispatch:"IrMinorVersion::V0 -> old relation k through current transient3 Zkir",
        version_aware_k:k,baseline_contract_sdk_matrix_sha256:"720fe2a8374587131f92d2218faa9737f70174dfb005b2ee94dbbef4857e96c8",
        generic_proof_policy_cap:8,additional_legacy_root_edge:true,new_graph_qualified:false,parameters_selected:false,keygen:false,proof:false,private_context:false,
        entropy:false,funding:false,new_admission:false,qualified:false};
    let b=serde_json::to_vec(&dto).map_err(|_|Error::Output)?;
    if b.len()+1>4096{return Err(Error::Output);}
    println!("{}",String::from_utf8(b).map_err(|_|Error::Output)?);Ok(())
}
#[cfg(test)]mod tests{
    use super::*;
    #[test]fn no_argument_override_before_source_degree_work(){assert_eq!(dispatch(1),Err(Error::Arguments));}
    #[test]fn key_selector_is_only_official_dust_spend(){
        assert_eq!(selector(NATIVE_KEY),Ok(()));
        for k in ["","test","midnight/dust","midnight/dust/spend/../test"]{assert_eq!(selector(k),Err(Error::Selector));}
    }
    #[test]fn empty_oversize_and_wrong_source_identity_refuse(){
        assert_eq!(source_identity(&[]),Err(Error::Length));
        assert_eq!(source_identity(&vec![0;SOURCE_CAP+1]),Err(Error::Length));
        assert_eq!(source_identity(b"{}"),Err(Error::Source));
        let mut changed=SOURCE.to_vec();let n=changed.len();changed[n-1]^=1;
        assert_eq!(source_identity(&changed),Err(Error::Source));
    }
    #[test]fn invalid_or_missing_version_header_refuses(){
        for raw in [br#"{}"#.as_slice(),br#"{"version":{"major":2},"num_inputs":146,"do_communications_commitment":false}"#.as_slice(),
            br#"{"version":{"major":2,"minor":0,"extra":true},"num_inputs":146,"do_communications_commitment":false}"#.as_slice()]{
            assert_eq!(header(raw),Err(Error::Header));
        }
        assert_eq!(header(br#"{"version":{"major":3,"minor":0},"num_inputs":146,"do_communications_commitment":false}"#),Err(Error::Version));
    }
    #[test]fn incorrect_declared_source_shape_refuses(){
        assert_eq!(header(br#"{"version":{"major":2,"minor":0},"num_inputs":138,"do_communications_commitment":false}"#),Err(Error::Header));
        assert_eq!(header(br#"{"version":{"major":2,"minor":0},"num_inputs":146,"do_communications_commitment":true}"#),Err(Error::Header));
    }
    #[test]fn version_dispatch_fences_official_v0_without_measuring_a_toy_degree(){
        assert_eq!(dispatch_version(&IrMinorVersion::V0),Ok(()));
        assert_eq!(dispatch_version(&IrMinorVersion::V1),Err(Error::Version));
        assert_eq!(dispatch_version(&IrMinorVersion::V2),Err(Error::Version));
        // No synthetic circuit, material/provider or degree evaluation here.
    }
}
