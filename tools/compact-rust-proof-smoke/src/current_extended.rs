// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//   http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Separate immutable extended source/SDK/IR/Program selection. Primary50 is untouched.
#[cfg(any(
    test,
    compact_extended_runtime120_proof_api,
    compact_extended_runtime120_literal_vector_proof_api,
    compact_extended_runtime120_valued_vector_proof_api,
    compact_extended_runtime120_direct_fold_proof_api,
    compact_extended_runtime120_field_proof_api,
    compact_extended_runtime120_tuple_proof_api,
    compact_extended_runtime120_unit_proof_api
))]
use sha2::{Digest, Sha256};
#[cfg(any(
    test,
    compact_extended_runtime120_direct_fold_proof_api,
    compact_extended_runtime120_field_proof_api,
    compact_extended_runtime120_tuple_proof_api,
    compact_extended_runtime120_unit_proof_api
))]
use std::path::PathBuf;
use std::{
    error::Error,
    ffi::{OsStr, OsString},
    path::Path,
    sync::OnceLock,
};
#[cfg(any(compact_extended_current_api, compact_extended_readable_api))]
include!(concat!(env!("OUT_DIR"), "/current_extended_inputs.rs"));
type Selection = (
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Option<OsString>,
    Result<bool, String>,
);
static SELECTED: OnceLock<Selection> = OnceLock::new();
fn decide(compiled: &str, marker: Option<&OsStr>) -> Result<bool, String> {
    match (compiled.is_empty(), marker) {
        (true, None) => Ok(false),
        (false, Some(value)) if value == OsStr::new(compiled) => Ok(true),
        _ => Err("extended epoch differs from immutable compiled SDK selection".into()),
    }
}
fn decide_pair(
    compiled: &str,
    readable_compiled: &str,
    marker: Option<&OsStr>,
    readable_marker: Option<&OsStr>,
) -> Result<(bool, bool), String> {
    let active = decide(compiled, marker)?;
    let readable = decide(readable_compiled, readable_marker)?;
    if readable && !active {
        return Err("readable SDK requires retained extended source epoch".into());
    }
    Ok((active, readable))
}
const PR831_PROFILE: &str = "pr831-cohort-v1";
const PR831_AUTHORITY_SHA: &str =
    "9786b595e1372e9606d3febfb044c1a5626785842ba212e201199ce49a42662b";
const RUNTIME120_PROOF_PROFILE: &str = "runtime120-readable16-proof-v1";
const RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE: &str =
    "runtime120-readable16-literal-vector-proof-v1";
const RUNTIME120_VALUED_VECTOR_PROOF_PROFILE: &str = "runtime120-readable16-valued-vector-proof-v1";
const RUNTIME120_DIRECT_FOLD_PROOF_PROFILE: &str = "runtime120-readable16-direct-fold-proof-v1";
const RUNTIME120_FIELD_PROOF_PROFILE: &str = "runtime120-readable16-field-proof-v1";
const RUNTIME120_TUPLE_PROOF_PROFILE: &str = "runtime120-readable16-tuple-proof-v1";
const RUNTIME120_UNIT_PROOF_PROFILE: &str = "runtime120-readable16-unit-proof-v1";
const RUNTIME120_GOLDEN_AUTHORITY_SHA: &str =
    "cea3c87cc9f04ca0b7771560fcd9876f9f964cfad925970a19f55ed4e33f7e3d";
const RUNTIME120_PROOF_EPOCH: &str =
    "0186983ca84f803c6f54fe2cbd73fcc1e874901bdb0f21c5a0d926758d4d9ad0";
const RUNTIME120_VALUED_VECTOR_PROOF_EPOCH: &str =
    "7205e89bf8c4546bc3eb44fa3070cecb6ced9dd0aeba0110ca2d26a67e99cb28";
const RUNTIME120_DIRECT_FOLD_PROOF_EPOCH: &str =
    "6a8ec23ab42746e54febb8a67c54040a43aa7e37c0460f7190f0974b8bd4f7e5";
const RUNTIME120_FIELD_PROOF_EPOCH: &str =
    "8e967b89cbfe4bc988e9e65bbb0e05ff92a2f5f64ba62bd9510e07dc6b075e17";
const RUNTIME120_TUPLE_PROOF_EPOCH: &str =
    "6451982716fcee0390d2a85e69531b6c22d59a4b3e8c9cd0fa374988415c5c5c";
const RUNTIME120_UNIT_PROOF_EPOCH: &str =
    "a1987035c698f56a0b4235911d0f182b385ddb8ea8002f758ffe51ccd56b41ac";
fn decide_profile(
    compiled: &str,
    authority: &str,
    active: bool,
    readable: bool,
    marker: Option<&OsStr>,
) -> Result<bool, String> {
    match (compiled, authority, marker) {
        ("", "", None) => Ok(false),
        (PR831_PROFILE, PR831_AUTHORITY_SHA, Some(value))
            if active && readable && value == OsStr::new(PR831_PROFILE) =>
        {
            Ok(true)
        }
        (RUNTIME120_PROOF_PROFILE, RUNTIME120_GOLDEN_AUTHORITY_SHA, Some(value))
            if active && readable && value == OsStr::new(RUNTIME120_PROOF_PROFILE) =>
        {
            Ok(false)
        }
        (RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE, RUNTIME120_GOLDEN_AUTHORITY_SHA, Some(value))
            if active
                && readable
                && value == OsStr::new(RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE) =>
        {
            Ok(false)
        }
        (RUNTIME120_VALUED_VECTOR_PROOF_PROFILE, RUNTIME120_GOLDEN_AUTHORITY_SHA, Some(value))
            if active
                && readable
                && value == OsStr::new(RUNTIME120_VALUED_VECTOR_PROOF_PROFILE) =>
        {
            Ok(false)
        }
        (RUNTIME120_DIRECT_FOLD_PROOF_PROFILE, RUNTIME120_GOLDEN_AUTHORITY_SHA, Some(value))
            if active && readable && value == OsStr::new(RUNTIME120_DIRECT_FOLD_PROOF_PROFILE) =>
        {
            Ok(false)
        }
        (RUNTIME120_FIELD_PROOF_PROFILE, RUNTIME120_GOLDEN_AUTHORITY_SHA, Some(value))
            if active && readable && value == OsStr::new(RUNTIME120_FIELD_PROOF_PROFILE) =>
        {
            Ok(false)
        }
        (RUNTIME120_TUPLE_PROOF_PROFILE, RUNTIME120_GOLDEN_AUTHORITY_SHA, Some(value))
            if active && readable && value == OsStr::new(RUNTIME120_TUPLE_PROOF_PROFILE) =>
        {
            Ok(false)
        }
        (RUNTIME120_UNIT_PROOF_PROFILE, RUNTIME120_GOLDEN_AUTHORITY_SHA, Some(value))
            if active && readable && value == OsStr::new(RUNTIME120_UNIT_PROOF_PROFILE) =>
        {
            Ok(false)
        }
        _ => Err("readable SDK profile differs from immutable compiled authority".into()),
    }
}
#[cfg(any(test, compact_extended_runtime120_proof_api))]
fn map_proof_mode(arguments: &[OsString], generated: &Path) -> Option<&'static str> {
    match arguments {
        [mode, root]
            if mode.as_os_str() == OsStr::new("--map-size-expression")
                && (root.as_os_str() == generated.as_os_str()
                    || generated.parent().is_some_and(|parent| {
                        root.as_os_str() == parent.join("changed-ir").as_os_str()
                            || root.as_os_str() == parent.join("changed-program").as_os_str()
                    })) =>
        {
            Some("map")
        }
        [mode, root]
            if mode.as_os_str() == OsStr::new("--map-size-expression-verify")
                && root.as_os_str() == generated.as_os_str() =>
        {
            Some("verify")
        }
        [mode, verify, parameter, k]
            if mode.as_os_str() == OsStr::new("--prepare-proof-material")
                && verify.as_os_str() == OsStr::new("--verify-only")
                && parameter.as_os_str() == OsStr::new("--parameter-k")
                && k.as_os_str() == OsStr::new("7") =>
        {
            Some("material")
        }
        _ => None,
    }
}
#[cfg(any(test, compact_extended_runtime120_literal_vector_proof_api))]
fn literal_vector_proof_mode(arguments: &[OsString], generated: &Path) -> Option<&'static str> {
    match arguments {
        [mode, root]
            if mode.as_os_str() == OsStr::new("--constant-vector-projection")
                && (root.as_os_str() == generated.as_os_str()
                    || generated.parent().is_some_and(|parent| {
                        ["changed-ir", "changed-index", "changed-program"]
                            .iter()
                            .any(|name| root.as_os_str() == parent.join(name).as_os_str())
                    })) =>
        {
            Some("literal-vector")
        }
        [mode, root]
            if mode.as_os_str() == OsStr::new("--vector-projection-verify")
                && root.as_os_str() == generated.as_os_str() =>
        {
            Some("verify")
        }
        [mode, verify, parameter, k]
            if mode.as_os_str() == OsStr::new("--prepare-proof-material")
                && verify.as_os_str() == OsStr::new("--verify-only")
                && parameter.as_os_str() == OsStr::new("--parameter-k")
                && k.as_os_str() == OsStr::new("7") =>
        {
            Some("material")
        }
        _ => None,
    }
}
#[cfg(any(test, compact_extended_runtime120_valued_vector_proof_api))]
fn valued_vector_proof_mode(arguments: &[OsString], generated: &Path) -> Option<&'static str> {
    match arguments {
        [mode, root]
            if mode.as_os_str() == OsStr::new("--constant-valued-vector-indices")
                && (root.as_os_str() == generated.as_os_str()
                    || generated.parent().is_some_and(|parent| {
                        ["changed-ir", "changed-index", "changed-program"]
                            .iter()
                            .any(|name| root.as_os_str() == parent.join(name).as_os_str())
                    })) =>
        {
            Some("valued-vector")
        }
        [mode, root]
            if mode.as_os_str() == OsStr::new("--vector-projection-verify")
                && root.as_os_str() == generated.as_os_str() =>
        {
            Some("verify")
        }
        [mode, verify, parameter, k]
            if mode.as_os_str() == OsStr::new("--prepare-proof-material")
                && verify.as_os_str() == OsStr::new("--verify-only")
                && parameter.as_os_str() == OsStr::new("--parameter-k")
                && k.as_os_str() == OsStr::new("7") =>
        {
            Some("material")
        }
        _ => None,
    }
}
#[cfg(any(test, compact_extended_runtime120_direct_fold_proof_api))]
const DIRECT_FOLD_CASES: [&str; 10] = [
    "counter-local-capture",
    "counter-capture",
    "single",
    "empty-ordered",
    "captured",
    "multiple-inputs",
    "effectful-reducer",
    "witness-reducer",
    "inline-effectful",
    "inline-branch",
];
#[cfg(any(test, compact_extended_runtime120_direct_fold_proof_api))]
fn direct_fold_proof_mode(arguments: &[OsString], output: &Path) -> Option<(String, PathBuf)> {
    let generated = output.join("generated");
    match arguments {
        [mode, case, root]
            if mode.as_os_str() == OsStr::new("--direct-fold")
                || mode.as_os_str() == OsStr::new("--direct-fold-verify") =>
        {
            let case = case.to_str()?;
            if !DIRECT_FOLD_CASES.contains(&case) {
                return None;
            }
            let positive = generated.join(case);
            let changed = output.join(format!("changed-ir-{case}"));
            if mode.as_os_str() == OsStr::new("--direct-fold")
                && (root.as_os_str() == positive.as_os_str()
                    || root.as_os_str() == changed.as_os_str())
            {
                Some((format!("fold-{case}"), PathBuf::from(root)))
            } else if mode.as_os_str() == OsStr::new("--direct-fold-verify")
                && root.as_os_str() == positive.as_os_str()
            {
                Some((format!("verify-{case}"), positive))
            } else {
                None
            }
        }
        [mode, verify, p6, k6, p7, k7, p8, k8]
            if mode.as_os_str() == OsStr::new("--prepare-proof-material")
                && verify.as_os_str() == OsStr::new("--verify-only")
                && p6.as_os_str() == OsStr::new("--parameter-k")
                && k6.as_os_str() == OsStr::new("6")
                && p7.as_os_str() == OsStr::new("--parameter-k")
                && k7.as_os_str() == OsStr::new("7")
                && p8.as_os_str() == OsStr::new("--parameter-k")
                && k8.as_os_str() == OsStr::new("8") =>
        {
            Some(("material".to_owned(), generated))
        }
        _ => None,
    }
}
#[cfg(any(test, compact_extended_runtime120_field_proof_api))]
fn field_proof_mode(arguments: &[OsString], output: &Path) -> Option<(String, PathBuf)> {
    let generated = output.join("generated");
    match arguments {
        [mode, root]
            if mode.as_os_str() == OsStr::new("--field-return-wrappers")
                && (root.as_os_str() == generated.as_os_str()
                    || root.as_os_str() == output.join("changed-ir").as_os_str()) =>
        {
            Some(("field".to_owned(), PathBuf::from(root)))
        }
        [mode, root]
            if mode.as_os_str() == OsStr::new("--field-return-wrappers-verify")
                && root.as_os_str() == generated.as_os_str() =>
        {
            Some(("verify".to_owned(), generated))
        }
        [mode, verify, parameter, k]
            if mode.as_os_str() == OsStr::new("--prepare-proof-material")
                && verify.as_os_str() == OsStr::new("--verify-only")
                && parameter.as_os_str() == OsStr::new("--parameter-k")
                && k.as_os_str() == OsStr::new("7") =>
        {
            Some(("material".to_owned(), generated))
        }
        _ => None,
    }
}
#[cfg(any(test, compact_extended_runtime120_tuple_proof_api))]
fn tuple_proof_mode(arguments: &[OsString], output: &Path) -> Option<(String, PathBuf)> {
    let generated = output.join("generated");
    match arguments {
        [mode, root]
            if mode.as_os_str() == OsStr::new("--tuple-return-wrappers")
                && (root.as_os_str() == generated.as_os_str()
                    || root.as_os_str() == output.join("changed-ir").as_os_str()) =>
        {
            Some(("tuple".to_owned(), PathBuf::from(root)))
        }
        [mode, root]
            if mode.as_os_str() == OsStr::new("--tuple-return-wrappers-verify")
                && root.as_os_str() == generated.as_os_str() =>
        {
            Some(("verify".to_owned(), generated))
        }
        [mode, verify, parameter, k]
            if mode.as_os_str() == OsStr::new("--prepare-proof-material")
                && verify.as_os_str() == OsStr::new("--verify-only")
                && parameter.as_os_str() == OsStr::new("--parameter-k")
                && k.as_os_str() == OsStr::new("7") =>
        {
            Some(("material".to_owned(), generated))
        }
        _ => None,
    }
}
#[cfg(any(test, compact_extended_runtime120_unit_proof_api))]
fn unit_proof_mode(arguments: &[OsString], output: &Path) -> Option<(String, PathBuf)> {
    let generated = output.join("generated");
    match arguments {
        [mode, root]
            if mode.as_os_str() == OsStr::new("--unit-mutation-initializers")
                && (root.as_os_str() == generated.as_os_str()
                    || root.as_os_str() == output.join("changed-ir").as_os_str()
                    || root.as_os_str() == output.join("changed-program").as_os_str()) =>
        {
            Some(("unit".to_owned(), PathBuf::from(root)))
        }
        [mode, root]
            if mode.as_os_str() == OsStr::new("--unit-mutation-initializers-verify")
                && root.as_os_str() == generated.as_os_str() =>
        {
            Some(("verify".to_owned(), generated))
        }
        [mode, verify, parameter, k]
            if mode.as_os_str() == OsStr::new("--prepare-proof-material")
                && verify.as_os_str() == OsStr::new("--verify-only")
                && parameter.as_os_str() == OsStr::new("--parameter-k")
                && k.as_os_str() == OsStr::new("7") =>
        {
            Some(("material".to_owned(), generated))
        }
        _ => None,
    }
}
#[cfg(any(test, compact_extended_runtime120_literal_vector_proof_api))]
fn verify_literal_vector_live_source(
    path: &Path,
    expected_bytes: usize,
    expected_sha256: &str,
) -> Result<(), Box<dyn Error>> {
    if !path.is_absolute() || !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("physical absolute literal Vector proof source required".into());
    }
    let bytes = std::fs::read(path)?;
    if bytes.len() != expected_bytes || format!("{:x}", Sha256::digest(&bytes)) != expected_sha256 {
        return Err("live literal Vector proof source differs from compiled pin".into());
    }
    Ok(())
}
#[cfg(any(test, compact_extended_runtime120_valued_vector_proof_api))]
fn verify_valued_vector_live_source(
    path: &Path,
    expected_bytes: usize,
    expected_sha256: &str,
) -> Result<(), Box<dyn Error>> {
    if !path.is_absolute() || !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("physical absolute valued Vector proof source required".into());
    }
    let bytes = std::fs::read(path)?;
    if bytes.len() != expected_bytes || format!("{:x}", Sha256::digest(&bytes)) != expected_sha256 {
        return Err("live valued Vector proof source differs from compiled pin".into());
    }
    Ok(())
}
#[cfg(any(test, compact_extended_runtime120_direct_fold_proof_api))]
fn verify_direct_fold_live_source(
    path: &Path,
    expected_bytes: usize,
    expected_sha256: &str,
) -> Result<(), Box<dyn Error>> {
    if !path.is_absolute() || !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("physical absolute direct Fold proof source required".into());
    }
    let bytes = std::fs::read(path)?;
    if bytes.len() != expected_bytes || format!("{:x}", Sha256::digest(&bytes)) != expected_sha256 {
        return Err("live direct Fold proof source differs from compiled pin".into());
    }
    Ok(())
}
#[cfg(any(test, compact_extended_runtime120_proof_api))]
fn verify_map_proof_live_gate(
    path: &Path,
    expected_bytes: usize,
    expected_sha256: &str,
) -> Result<(), Box<dyn Error>> {
    if !path.is_absolute() || !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("physical absolute Map proof gate required".into());
    }
    let bytes = std::fs::read(path)?;
    if bytes.len() != expected_bytes || format!("{:x}", Sha256::digest(&bytes)) != expected_sha256 {
        return Err("live Map proof gate differs from compiled pin".into());
    }
    Ok(())
}
#[cfg(compact_extended_runtime120_proof_api)]
fn verify_map_proof_runner_grant(
    mode: &str,
    requested_root: &Path,
    generated: &Path,
) -> Result<(), Box<dyn Error>> {
    let gate = option_env!("COMPACT_RUNTIME120_MAP_PROOF_GATE")
        .ok_or("compiled Map proof gate required")?;
    let locator_names = [
        "RUNTIME120_MAP_PROOF_AUTHORITY",
        "RUNTIME120_MAP_PROOF_PREFLIGHT",
        "RUNTIME120_MAP_PROOF_GO",
        "RUNTIME120_MAP_PROOF_CLAIM",
    ];
    let locators = locator_names
        .iter()
        .map(|name| std::env::var_os(name).ok_or("Map proof grant locator required"))
        .collect::<Result<Vec<_>, _>>()?;
    if locators.iter().any(|path| !Path::new(path).is_absolute())
        || std::env::var_os("RUNTIME120_MAP_PROOF_CAP_FD").is_some()
    {
        return Err("absolute Map proof locators and consumed child token required".into());
    }
    let requested_text = requested_root
        .to_str()
        .ok_or("UTF-8 signed Map proof requested root required")?;
    verify_map_proof_live_gate(
        Path::new(gate),
        env!("COMPACT_RUNTIME120_MAP_PROOF_GATE_BYTES").parse::<usize>()?,
        env!("COMPACT_RUNTIME120_MAP_PROOF_GATE_SHA256"),
    )?;
    let admitted = std::process::Command::new("python3")
        .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
        .arg(gate)
        .arg("verify-runner-grant")
        .arg("--authority")
        .arg(&locators[0])
        .arg("--preflight")
        .arg(&locators[1])
        .arg("--go")
        .arg(&locators[2])
        .arg("--claim")
        .arg(&locators[3])
        .arg("--mode")
        .arg(mode)
        .arg("--generated")
        .arg(requested_text)
        .output()?;
    if !admitted.status.success() || admitted.stdout.len() > 4096 || admitted.stderr.len() > 4096 {
        return Err("signed live Map proof runner admission refused".into());
    }
    let value: serde_json::Value = serde_json::from_slice(&admitted.stdout)?;
    let fields = std::collections::BTreeSet::from([
        "schema",
        "status",
        "sourceHead",
        "authoritySHA256",
        "preflightSHA256",
        "goSHA256",
        "claimSHA256",
        "output",
        "generated",
        "mode",
        "proofExecutionGranted",
        "proofExecuted",
    ]);
    if value
        .as_object()
        .ok_or("Map proof runner admission object required")?
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>()
        != fields
        || value["schema"] != "compact-runtime120-map-size-runner-admission/v1"
        || value["status"] != "SIGNED_CLAIMED_RUNNER_ADMITTED"
        || value["proofExecutionGranted"] != true
        || value["proofExecuted"] != false
        || value["generated"].as_str() != Some(requested_text)
        || value["output"].as_str() != generated.parent().and_then(Path::to_str)
        || value["mode"].as_str() != Some(mode)
        || value["sourceHead"].as_str() != option_env!("COMPACT_RUNTIME120_MAP_PROOF_SOURCE_HEAD")
        || value["authoritySHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_MAP_PROOF_AUTHORITY_SHA256")
        || value["preflightSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_MAP_PROOF_PREFLIGHT_SHA256")
        || value["goSHA256"].as_str() != option_env!("COMPACT_RUNTIME120_MAP_PROOF_GO_SHA256")
        || value["claimSHA256"].as_str() != option_env!("COMPACT_RUNTIME120_MAP_PROOF_CLAIM_SHA256")
    {
        return Err("runtime120 Map proof runner admission differs from compiled grant".into());
    }
    Ok(())
}
#[cfg(compact_extended_runtime120_literal_vector_proof_api)]
fn verify_literal_vector_proof_runner_grant(
    mode: &str,
    requested_root: &Path,
    generated: &Path,
) -> Result<(), Box<dyn Error>> {
    let gate = option_env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_GATE")
        .ok_or("compiled literal Vector proof gate required")?;
    let locator_names = [
        "RUNTIME120_LITERAL_VECTOR_PROOF_AUTHORITY",
        "RUNTIME120_LITERAL_VECTOR_PROOF_PREFLIGHT",
        "RUNTIME120_LITERAL_VECTOR_PROOF_GO",
        "RUNTIME120_LITERAL_VECTOR_PROOF_CLAIM",
    ];
    let locators = locator_names
        .iter()
        .map(|name| std::env::var_os(name).ok_or("literal Vector proof grant locator required"))
        .collect::<Result<Vec<_>, _>>()?;
    if locators.iter().any(|path| !Path::new(path).is_absolute())
        || std::env::var_os("RUNTIME120_LITERAL_VECTOR_PROOF_CAP_FD").is_some()
    {
        return Err(
            "absolute literal Vector proof locators and consumed child token required".into(),
        );
    }
    let requested_text = requested_root
        .to_str()
        .ok_or("UTF-8 signed literal Vector proof requested root required")?;
    for (path, bytes, sha256) in [
        (
            Path::new(gate),
            env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_GATE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_GATE_SHA256"),
        ),
        (
            Path::new(env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_CORE")),
            env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_CORE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_CORE_SHA256"),
        ),
    ] {
        verify_literal_vector_live_source(path, bytes, sha256)?;
    }
    let admitted = std::process::Command::new("python3")
        .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
        .arg(gate)
        .arg("verify-runner-grant")
        .arg("--authority")
        .arg(&locators[0])
        .arg("--preflight")
        .arg(&locators[1])
        .arg("--go")
        .arg(&locators[2])
        .arg("--claim")
        .arg(&locators[3])
        .arg("--mode")
        .arg(mode)
        .arg("--generated")
        .arg(requested_text)
        .output()?;
    if !admitted.status.success() || admitted.stdout.len() > 4096 || admitted.stderr.len() > 4096 {
        return Err("signed live literal Vector proof runner admission refused".into());
    }
    let value: serde_json::Value = serde_json::from_slice(&admitted.stdout)?;
    let fields = std::collections::BTreeSet::from([
        "schema",
        "status",
        "sourceHead",
        "authoritySHA256",
        "preflightSHA256",
        "goSHA256",
        "claimSHA256",
        "output",
        "generated",
        "mode",
        "proofExecutionGranted",
        "proofExecuted",
    ]);
    if value
        .as_object()
        .ok_or("literal Vector proof runner admission object required")?
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>()
        != fields
        || value["schema"] != "compact-runtime120-literal-vector-runner-admission/v1"
        || value["status"] != "SIGNED_CLAIMED_RUNNER_ADMITTED"
        || value["proofExecutionGranted"] != true
        || value["proofExecuted"] != false
        || value["generated"].as_str() != Some(requested_text)
        || value["output"].as_str() != Some(env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_OUTPUT"))
        || value["output"].as_str() != generated.parent().and_then(Path::to_str)
        || value["mode"].as_str() != Some(mode)
        || value["sourceHead"].as_str()
            != option_env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_SOURCE_HEAD")
        || value["authoritySHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_AUTHORITY_SHA256")
        || value["preflightSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_PREFLIGHT_SHA256")
        || value["goSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_GO_SHA256")
        || value["claimSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_CLAIM_SHA256")
    {
        return Err(
            "runtime120 literal Vector proof runner admission differs from compiled grant".into(),
        );
    }
    Ok(())
}
#[cfg(compact_extended_runtime120_valued_vector_proof_api)]
fn verify_valued_vector_proof_runner_grant(
    mode: &str,
    requested_root: &Path,
    generated: &Path,
) -> Result<(), Box<dyn Error>> {
    let gate = option_env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_GATE")
        .ok_or("compiled valued Vector proof gate required")?;
    let locator_names = [
        "RUNTIME120_VALUED_VECTOR_PROOF_AUTHORITY",
        "RUNTIME120_VALUED_VECTOR_PROOF_PREFLIGHT",
        "RUNTIME120_VALUED_VECTOR_PROOF_GO",
        "RUNTIME120_VALUED_VECTOR_PROOF_CLAIM",
    ];
    let locators = locator_names
        .iter()
        .map(|name| std::env::var_os(name).ok_or("valued Vector proof grant locator required"))
        .collect::<Result<Vec<_>, _>>()?;
    if locators.iter().any(|path| !Path::new(path).is_absolute())
        || std::env::var_os("RUNTIME120_VALUED_VECTOR_PROOF_CAP_FD").is_some()
    {
        return Err(
            "absolute valued Vector proof locators and consumed child token required".into(),
        );
    }
    let requested_text = requested_root
        .to_str()
        .ok_or("UTF-8 signed valued Vector proof requested root required")?;
    for (path, bytes, sha256) in [
        (
            Path::new(gate),
            env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_GATE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_GATE_SHA256"),
        ),
        (
            Path::new(env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_CORE")),
            env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_CORE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_CORE_SHA256"),
        ),
    ] {
        verify_valued_vector_live_source(path, bytes, sha256)?;
    }
    let admitted = std::process::Command::new("python3")
        .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
        .arg(gate)
        .arg("verify-runner-grant")
        .arg("--authority")
        .arg(&locators[0])
        .arg("--preflight")
        .arg(&locators[1])
        .arg("--go")
        .arg(&locators[2])
        .arg("--claim")
        .arg(&locators[3])
        .arg("--mode")
        .arg(mode)
        .arg("--generated")
        .arg(requested_text)
        .output()?;
    if !admitted.status.success() || admitted.stdout.len() > 4096 || admitted.stderr.len() > 4096 {
        return Err("signed live valued Vector proof runner admission refused".into());
    }
    let value: serde_json::Value = serde_json::from_slice(&admitted.stdout)?;
    let fields = std::collections::BTreeSet::from([
        "schema",
        "status",
        "sourceHead",
        "authoritySHA256",
        "preflightSHA256",
        "goSHA256",
        "claimSHA256",
        "output",
        "generated",
        "mode",
        "proofExecutionGranted",
        "proofExecuted",
    ]);
    if value
        .as_object()
        .ok_or("valued Vector proof runner admission object required")?
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>()
        != fields
        || value["schema"] != "compact-runtime120-valued-vector-runner-admission/v1"
        || value["status"] != "SIGNED_CLAIMED_RUNNER_ADMITTED"
        || value["proofExecutionGranted"] != true
        || value["proofExecuted"] != false
        || value["generated"].as_str() != Some(requested_text)
        || value["output"].as_str() != Some(env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_OUTPUT"))
        || value["output"].as_str() != generated.parent().and_then(Path::to_str)
        || value["mode"].as_str() != Some(mode)
        || value["sourceHead"].as_str()
            != option_env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_SOURCE_HEAD")
        || value["authoritySHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_AUTHORITY_SHA256")
        || value["preflightSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_PREFLIGHT_SHA256")
        || value["goSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_GO_SHA256")
        || value["claimSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_CLAIM_SHA256")
    {
        return Err(
            "runtime120 valued Vector proof runner admission differs from compiled grant".into(),
        );
    }
    Ok(())
}
#[cfg(compact_extended_runtime120_direct_fold_proof_api)]
fn verify_direct_fold_proof_runner_grant(
    mode: &str,
    requested_root: &Path,
    generated: &Path,
) -> Result<(), Box<dyn Error>> {
    let gate = option_env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_GATE")
        .ok_or("compiled direct Fold proof gate required")?;
    let locator_names = [
        "RUNTIME120_DIRECT_FOLD_PROOF_AUTHORITY",
        "RUNTIME120_DIRECT_FOLD_PROOF_PREFLIGHT",
        "RUNTIME120_DIRECT_FOLD_PROOF_GO",
        "RUNTIME120_DIRECT_FOLD_PROOF_CLAIM",
    ];
    let locators = locator_names
        .iter()
        .map(|name| std::env::var_os(name).ok_or("direct Fold proof grant locator required"))
        .collect::<Result<Vec<_>, _>>()?;
    if locators.iter().any(|path| !Path::new(path).is_absolute())
        || std::env::var_os("RUNTIME120_DIRECT_FOLD_PROOF_CAP_FD").is_some()
    {
        return Err("absolute direct Fold proof locators and consumed child token required".into());
    }
    let requested_text = requested_root
        .to_str()
        .ok_or("UTF-8 signed direct Fold proof requested root required")?;
    for (path, bytes, sha256) in [
        (
            Path::new(gate),
            env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_GATE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_GATE_SHA256"),
        ),
        (
            Path::new(env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_CORE")),
            env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_CORE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_CORE_SHA256"),
        ),
    ] {
        verify_direct_fold_live_source(path, bytes, sha256)?;
    }
    let admitted = std::process::Command::new("python3")
        .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
        .arg(gate)
        .arg("verify-runner-grant")
        .arg("--authority")
        .arg(&locators[0])
        .arg("--preflight")
        .arg(&locators[1])
        .arg("--go")
        .arg(&locators[2])
        .arg("--claim")
        .arg(&locators[3])
        .arg("--mode")
        .arg(mode)
        .arg("--generated")
        .arg(requested_text)
        .output()?;
    if !admitted.status.success() || admitted.stdout.len() > 4096 || admitted.stderr.len() > 4096 {
        return Err("signed live direct Fold proof runner admission refused".into());
    }
    let value: serde_json::Value = serde_json::from_slice(&admitted.stdout)?;
    let fields = std::collections::BTreeSet::from([
        "schema",
        "status",
        "sourceHead",
        "authoritySHA256",
        "preflightSHA256",
        "goSHA256",
        "claimSHA256",
        "output",
        "generated",
        "mode",
        "proofExecutionGranted",
        "proofExecuted",
    ]);
    if value
        .as_object()
        .ok_or("direct Fold proof runner admission object required")?
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>()
        != fields
        || value["schema"] != "compact-runtime120-direct-fold-runner-admission/v1"
        || value["status"] != "SIGNED_CLAIMED_RUNNER_ADMITTED"
        || value["proofExecutionGranted"] != true
        || value["proofExecuted"] != false
        || value["generated"].as_str() != Some(requested_text)
        || value["output"].as_str() != Some(env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_OUTPUT"))
        || value["output"].as_str() != generated.parent().and_then(Path::to_str)
        || value["mode"].as_str() != Some(mode)
        || value["sourceHead"].as_str()
            != option_env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_SOURCE_HEAD")
        || value["authoritySHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_AUTHORITY_SHA256")
        || value["preflightSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_PREFLIGHT_SHA256")
        || value["goSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_GO_SHA256")
        || value["claimSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_CLAIM_SHA256")
    {
        return Err(
            "runtime120 direct Fold proof runner admission differs from compiled grant".into(),
        );
    }
    Ok(())
}
#[cfg(any(test, compact_extended_runtime120_field_proof_api))]
fn verify_field_live_source(
    path: &Path,
    expected_bytes: usize,
    expected_sha256: &str,
) -> Result<(), Box<dyn Error>> {
    if !path.is_absolute() || !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("physical absolute Field proof source required".into());
    }
    let bytes = std::fs::read(path)?;
    if bytes.len() != expected_bytes || format!("{:x}", Sha256::digest(&bytes)) != expected_sha256 {
        return Err("live Field proof source differs from compiled pin".into());
    }
    Ok(())
}
#[cfg(compact_extended_runtime120_field_proof_api)]
fn verify_field_proof_runner_grant(
    mode: &str,
    requested_root: &Path,
    generated: &Path,
) -> Result<(), Box<dyn Error>> {
    let gate = option_env!("COMPACT_RUNTIME120_FIELD_PROOF_GATE")
        .ok_or("compiled Field proof gate required")?;
    let locator_names = [
        "RUNTIME120_FIELD_PROOF_AUTHORITY",
        "RUNTIME120_FIELD_PROOF_PREFLIGHT",
        "RUNTIME120_FIELD_PROOF_GO",
        "RUNTIME120_FIELD_PROOF_CLAIM",
    ];
    let locators = locator_names
        .iter()
        .map(|name| std::env::var_os(name).ok_or("Field proof grant locator required"))
        .collect::<Result<Vec<_>, _>>()?;
    if locators.iter().any(|path| !Path::new(path).is_absolute())
        || std::env::var_os("RUNTIME120_FIELD_PROOF_CAP_FD").is_some()
    {
        return Err("absolute Field proof locators and consumed child token required".into());
    }
    let requested_text = requested_root
        .to_str()
        .ok_or("UTF-8 signed Field proof requested root required")?;
    for (path, bytes, sha256) in [
        (
            Path::new(gate),
            env!("COMPACT_RUNTIME120_FIELD_PROOF_GATE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_FIELD_PROOF_GATE_SHA256"),
        ),
        (
            Path::new(env!("COMPACT_RUNTIME120_FIELD_PROOF_CORE")),
            env!("COMPACT_RUNTIME120_FIELD_PROOF_CORE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_FIELD_PROOF_CORE_SHA256"),
        ),
    ] {
        verify_field_live_source(path, bytes, sha256)?;
    }
    let admitted = std::process::Command::new("python3")
        .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
        .arg(gate)
        .arg("verify-runner-grant")
        .arg("--authority")
        .arg(&locators[0])
        .arg("--preflight")
        .arg(&locators[1])
        .arg("--go")
        .arg(&locators[2])
        .arg("--claim")
        .arg(&locators[3])
        .arg("--mode")
        .arg(mode)
        .arg("--generated")
        .arg(requested_text)
        .output()?;
    if !admitted.status.success() || admitted.stdout.len() > 4096 || admitted.stderr.len() > 4096 {
        return Err("signed live Field proof runner admission refused".into());
    }
    let value: serde_json::Value = serde_json::from_slice(&admitted.stdout)?;
    let fields = std::collections::BTreeSet::from([
        "schema",
        "status",
        "sourceHead",
        "authoritySHA256",
        "preflightSHA256",
        "goSHA256",
        "claimSHA256",
        "output",
        "generated",
        "mode",
        "proofExecutionGranted",
        "proofExecuted",
    ]);
    if value
        .as_object()
        .ok_or("Field proof runner admission object required")?
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>()
        != fields
        || value["schema"] != "compact-runtime120-field-return-wrappers-runner-admission/v1"
        || value["status"] != "SIGNED_CLAIMED_RUNNER_ADMITTED"
        || value["proofExecutionGranted"] != true
        || value["proofExecuted"] != false
        || value["generated"].as_str() != Some(requested_text)
        || value["output"].as_str() != Some(env!("COMPACT_RUNTIME120_FIELD_PROOF_OUTPUT"))
        || value["output"].as_str() != generated.parent().and_then(Path::to_str)
        || value["mode"].as_str() != Some(mode)
        || value["sourceHead"].as_str() != option_env!("COMPACT_RUNTIME120_FIELD_PROOF_SOURCE_HEAD")
        || value["authoritySHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_FIELD_PROOF_AUTHORITY_SHA256")
        || value["preflightSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_FIELD_PROOF_PREFLIGHT_SHA256")
        || value["goSHA256"].as_str() != option_env!("COMPACT_RUNTIME120_FIELD_PROOF_GO_SHA256")
        || value["claimSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_FIELD_PROOF_CLAIM_SHA256")
    {
        return Err("runtime120 Field proof runner admission differs from compiled grant".into());
    }
    Ok(())
}
#[cfg(any(test, compact_extended_runtime120_tuple_proof_api))]
fn verify_tuple_live_source(
    path: &Path,
    expected_bytes: usize,
    expected_sha256: &str,
) -> Result<(), Box<dyn Error>> {
    if !path.is_absolute() || !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("physical absolute Tuple proof source required".into());
    }
    let bytes = std::fs::read(path)?;
    if bytes.len() != expected_bytes || format!("{:x}", Sha256::digest(&bytes)) != expected_sha256 {
        return Err("live Tuple proof source differs from compiled pin".into());
    }
    Ok(())
}
#[cfg(compact_extended_runtime120_tuple_proof_api)]
fn verify_tuple_proof_runner_grant(
    mode: &str,
    requested_root: &Path,
    generated: &Path,
) -> Result<(), Box<dyn Error>> {
    let gate = option_env!("COMPACT_RUNTIME120_TUPLE_PROOF_GATE")
        .ok_or("compiled Tuple proof gate required")?;
    let locator_names = [
        "RUNTIME120_TUPLE_PROOF_AUTHORITY",
        "RUNTIME120_TUPLE_PROOF_PREFLIGHT",
        "RUNTIME120_TUPLE_PROOF_GO",
        "RUNTIME120_TUPLE_PROOF_CLAIM",
    ];
    let locators = locator_names
        .iter()
        .map(|name| std::env::var_os(name).ok_or("Tuple proof grant locator required"))
        .collect::<Result<Vec<_>, _>>()?;
    if locators.iter().any(|path| !Path::new(path).is_absolute())
        || std::env::var_os("RUNTIME120_TUPLE_PROOF_CAP_FD").is_some()
    {
        return Err("absolute Tuple proof locators and consumed child token required".into());
    }
    let requested_text = requested_root
        .to_str()
        .ok_or("UTF-8 signed Tuple proof requested root required")?;
    for (path, bytes, sha256) in [
        (
            Path::new(gate),
            env!("COMPACT_RUNTIME120_TUPLE_PROOF_GATE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_TUPLE_PROOF_GATE_SHA256"),
        ),
        (
            Path::new(env!("COMPACT_RUNTIME120_TUPLE_PROOF_CORE")),
            env!("COMPACT_RUNTIME120_TUPLE_PROOF_CORE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_TUPLE_PROOF_CORE_SHA256"),
        ),
    ] {
        verify_tuple_live_source(path, bytes, sha256)?;
    }
    let admitted = std::process::Command::new("python3")
        .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
        .arg(gate)
        .arg("verify-runner-grant")
        .arg("--authority")
        .arg(&locators[0])
        .arg("--preflight")
        .arg(&locators[1])
        .arg("--go")
        .arg(&locators[2])
        .arg("--claim")
        .arg(&locators[3])
        .arg("--mode")
        .arg(mode)
        .arg("--generated")
        .arg(requested_text)
        .output()?;
    if !admitted.status.success() || admitted.stdout.len() > 4096 || admitted.stderr.len() > 4096 {
        return Err("signed live Tuple proof runner admission refused".into());
    }
    let value: serde_json::Value = serde_json::from_slice(&admitted.stdout)?;
    let tuples = std::collections::BTreeSet::from([
        "schema",
        "status",
        "sourceHead",
        "authoritySHA256",
        "preflightSHA256",
        "goSHA256",
        "claimSHA256",
        "output",
        "generated",
        "mode",
        "proofExecutionGranted",
        "proofExecuted",
    ]);
    if value
        .as_object()
        .ok_or("Tuple proof runner admission object required")?
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>()
        != tuples
        || value["schema"] != "compact-runtime120-tuple-return-wrappers-runner-admission/v1"
        || value["status"] != "SIGNED_CLAIMED_RUNNER_ADMITTED"
        || value["proofExecutionGranted"] != true
        || value["proofExecuted"] != false
        || value["generated"].as_str() != Some(requested_text)
        || value["output"].as_str() != Some(env!("COMPACT_RUNTIME120_TUPLE_PROOF_OUTPUT"))
        || value["output"].as_str() != generated.parent().and_then(Path::to_str)
        || value["mode"].as_str() != Some(mode)
        || value["sourceHead"].as_str() != option_env!("COMPACT_RUNTIME120_TUPLE_PROOF_SOURCE_HEAD")
        || value["authoritySHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_TUPLE_PROOF_AUTHORITY_SHA256")
        || value["preflightSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_TUPLE_PROOF_PREFLIGHT_SHA256")
        || value["goSHA256"].as_str() != option_env!("COMPACT_RUNTIME120_TUPLE_PROOF_GO_SHA256")
        || value["claimSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_TUPLE_PROOF_CLAIM_SHA256")
    {
        return Err("runtime120 Tuple proof runner admission differs from compiled grant".into());
    }
    Ok(())
}
#[cfg(any(test, compact_extended_runtime120_unit_proof_api))]
fn verify_unit_live_source(
    path: &Path,
    expected_bytes: usize,
    expected_sha256: &str,
) -> Result<(), Box<dyn Error>> {
    if !path.is_absolute() || !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("physical absolute Unit proof source required".into());
    }
    let bytes = std::fs::read(path)?;
    if bytes.len() != expected_bytes || format!("{:x}", Sha256::digest(&bytes)) != expected_sha256 {
        return Err("live Unit proof source differs from compiled pin".into());
    }
    Ok(())
}
#[cfg(compact_extended_runtime120_unit_proof_api)]
fn verify_unit_proof_runner_grant(
    mode: &str,
    requested_root: &Path,
    generated: &Path,
) -> Result<(), Box<dyn Error>> {
    let gate = option_env!("COMPACT_RUNTIME120_UNIT_PROOF_GATE")
        .ok_or("compiled Unit proof gate required")?;
    let locator_names = [
        "RUNTIME120_UNIT_PROOF_AUTHORITY",
        "RUNTIME120_UNIT_PROOF_PREFLIGHT",
        "RUNTIME120_UNIT_PROOF_GO",
        "RUNTIME120_UNIT_PROOF_CLAIM",
    ];
    let locators = locator_names
        .iter()
        .map(|name| std::env::var_os(name).ok_or("Unit proof grant locator required"))
        .collect::<Result<Vec<_>, _>>()?;
    if locators.iter().any(|path| !Path::new(path).is_absolute())
        || std::env::var_os("RUNTIME120_UNIT_PROOF_CAP_FD").is_some()
    {
        return Err("absolute Unit proof locators and consumed child token required".into());
    }
    let requested_text = requested_root
        .to_str()
        .ok_or("UTF-8 signed Unit proof requested root required")?;
    for (path, bytes, sha256) in [
        (
            Path::new(gate),
            env!("COMPACT_RUNTIME120_UNIT_PROOF_GATE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_UNIT_PROOF_GATE_SHA256"),
        ),
        (
            Path::new(env!("COMPACT_RUNTIME120_UNIT_PROOF_CORE")),
            env!("COMPACT_RUNTIME120_UNIT_PROOF_CORE_BYTES").parse::<usize>()?,
            env!("COMPACT_RUNTIME120_UNIT_PROOF_CORE_SHA256"),
        ),
    ] {
        verify_unit_live_source(path, bytes, sha256)?;
    }
    let admitted = std::process::Command::new("python3")
        .args(["-E", "-s", "-S", "-B", "-X", "pycache_prefix=/dev/null"])
        .arg(gate)
        .arg("verify-runner-grant")
        .arg("--authority")
        .arg(&locators[0])
        .arg("--preflight")
        .arg(&locators[1])
        .arg("--go")
        .arg(&locators[2])
        .arg("--claim")
        .arg(&locators[3])
        .arg("--mode")
        .arg(mode)
        .arg("--generated")
        .arg(requested_text)
        .output()?;
    if !admitted.status.success() || admitted.stdout.len() > 4096 || admitted.stderr.len() > 4096 {
        return Err("signed live Unit proof runner admission refused".into());
    }
    let value: serde_json::Value = serde_json::from_slice(&admitted.stdout)?;
    let units = std::collections::BTreeSet::from([
        "schema",
        "status",
        "sourceHead",
        "authoritySHA256",
        "preflightSHA256",
        "goSHA256",
        "claimSHA256",
        "output",
        "generated",
        "mode",
        "proofExecutionGranted",
        "proofExecuted",
    ]);
    if value
        .as_object()
        .ok_or("Unit proof runner admission object required")?
        .keys()
        .map(String::as_str)
        .collect::<std::collections::BTreeSet<_>>()
        != units
        || value["schema"] != "compact-runtime120-unit-mutation-initializers-runner-admission/v1"
        || value["status"] != "SIGNED_CLAIMED_RUNNER_ADMITTED"
        || value["proofExecutionGranted"] != true
        || value["proofExecuted"] != false
        || value["generated"].as_str() != Some(requested_text)
        || value["output"].as_str() != Some(env!("COMPACT_RUNTIME120_UNIT_PROOF_OUTPUT"))
        || value["output"].as_str() != generated.parent().and_then(Path::to_str)
        || value["mode"].as_str() != Some(mode)
        || value["sourceHead"].as_str() != option_env!("COMPACT_RUNTIME120_UNIT_PROOF_SOURCE_HEAD")
        || value["authoritySHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_UNIT_PROOF_AUTHORITY_SHA256")
        || value["preflightSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_UNIT_PROOF_PREFLIGHT_SHA256")
        || value["goSHA256"].as_str() != option_env!("COMPACT_RUNTIME120_UNIT_PROOF_GO_SHA256")
        || value["claimSHA256"].as_str()
            != option_env!("COMPACT_RUNTIME120_UNIT_PROOF_CLAIM_SHA256")
    {
        return Err("runtime120 Unit proof runner admission differs from compiled grant".into());
    }
    Ok(())
}
pub(super) fn selection() -> Result<bool, Box<dyn Error>> {
    let marker = std::env::var_os("COMPACT_EXTENDED_API_SOURCE_EPOCH");
    let readable_marker = std::env::var_os("COMPACT_EXTENDED_READABLE_SDK_EPOCH");
    let profile_marker = std::env::var_os("COMPACT_EXTENDED_READABLE_SDK_PROFILE");
    let valued_proof_marker =
        std::env::var_os("COMPACT_RUNTIME120_READABLE_VALUED_VECTOR_PROOF_EPOCH");
    let fold_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_DIRECT_FOLD_PROOF_EPOCH");
    let field_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_FIELD_PROOF_EPOCH");
    let tuple_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_TUPLE_PROOF_EPOCH");
    let unit_proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_UNIT_PROOF_EPOCH");
    let proof_marker = std::env::var_os("COMPACT_RUNTIME120_READABLE_PROOF_EPOCH");
    let literal_proof_marker =
        std::env::var_os("COMPACT_RUNTIME120_READABLE_LITERAL_VECTOR_PROOF_EPOCH");
    let (
        first,
        first_readable,
        first_profile,
        first_proof,
        first_literal_proof,
        first_valued_proof,
        first_fold_proof,
        first_field_proof,
        first_tuple_proof,
        first_unit_proof,
        result,
    ) = SELECTED.get_or_init(|| {
        let result = decide_pair(
            env!("COMPACT_EXTENDED_COMPILED_EPOCH"),
            env!("COMPACT_EXTENDED_READABLE_COMPILED_EPOCH"),
            marker.as_deref(),
            readable_marker.as_deref(),
        )
        .and_then(|(active, readable)| {
            let profile = decide_profile(
                option_env!("COMPACT_EXTENDED_READABLE_COMPILED_PROFILE").unwrap_or(""),
                option_env!("COMPACT_EXTENDED_READABLE_COMPILED_AUTHORITY").unwrap_or(""),
                active,
                readable,
                profile_marker.as_deref(),
            )?;
            if profile != cfg!(compact_extended_pr831_readable_api) {
                return Err("readable SDK profile cfg differs".into());
            }
            let compiled_proof_epoch =
                option_env!("COMPACT_RUNTIME120_READABLE_COMPILED_PROOF_EPOCH").unwrap_or("");
            let literal_profile = profile_marker.as_deref()
                == Some(OsStr::new(RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE));
            let valued_profile = profile_marker.as_deref()
                == Some(OsStr::new(RUNTIME120_VALUED_VECTOR_PROOF_PROFILE));
            let fold_profile =
                profile_marker.as_deref() == Some(OsStr::new(RUNTIME120_DIRECT_FOLD_PROOF_PROFILE));
            let field_profile =
                profile_marker.as_deref() == Some(OsStr::new(RUNTIME120_FIELD_PROOF_PROFILE));
            let tuple_profile =
                profile_marker.as_deref() == Some(OsStr::new(RUNTIME120_TUPLE_PROOF_PROFILE));
            let unit_profile =
                profile_marker.as_deref() == Some(OsStr::new(RUNTIME120_UNIT_PROOF_PROFILE));
            let map_profile =
                profile_marker.as_deref() == Some(OsStr::new(RUNTIME120_PROOF_PROFILE));
            let expected_proof_epoch = if valued_profile {
                RUNTIME120_VALUED_VECTOR_PROOF_EPOCH
            } else if fold_profile {
                RUNTIME120_DIRECT_FOLD_PROOF_EPOCH
            } else if field_profile {
                RUNTIME120_FIELD_PROOF_EPOCH
            } else if tuple_profile {
                RUNTIME120_TUPLE_PROOF_EPOCH
            } else if unit_profile {
                RUNTIME120_UNIT_PROOF_EPOCH
            } else {
                RUNTIME120_PROOF_EPOCH
            };
            if !compiled_proof_epoch.is_empty() && compiled_proof_epoch != expected_proof_epoch {
                return Err("unknown compiled runtime120 proof epoch".into());
            }
            if (!map_profile && proof_marker.is_some())
                || (!literal_profile && literal_proof_marker.is_some())
                || (!valued_profile && valued_proof_marker.is_some())
                || (!fold_profile && fold_proof_marker.is_some())
                || (!field_profile && field_proof_marker.is_some())
                || (!tuple_profile && tuple_proof_marker.is_some())
                || (!unit_profile && unit_proof_marker.is_some())
            {
                return Err("cross-case runtime120 proof marker refused".into());
            }
            let selected_proof_marker = if valued_profile {
                valued_proof_marker.as_deref()
            } else if fold_profile {
                fold_proof_marker.as_deref()
            } else if field_profile {
                field_proof_marker.as_deref()
            } else if tuple_profile {
                tuple_proof_marker.as_deref()
            } else if unit_profile {
                unit_proof_marker.as_deref()
            } else if literal_profile {
                literal_proof_marker.as_deref()
            } else {
                proof_marker.as_deref()
            };
            let proof = decide(compiled_proof_epoch, selected_proof_marker)?;
            if proof
                != (cfg!(compact_extended_runtime120_proof_api)
                    || cfg!(compact_extended_runtime120_literal_vector_proof_api)
                    || cfg!(compact_extended_runtime120_valued_vector_proof_api)
                    || cfg!(compact_extended_runtime120_direct_fold_proof_api)
                    || cfg!(compact_extended_runtime120_field_proof_api)
                    || cfg!(compact_extended_runtime120_tuple_proof_api)
                    || cfg!(compact_extended_runtime120_unit_proof_api))
                || (proof
                    && (map_profile != cfg!(compact_extended_runtime120_proof_api)
                        || literal_profile
                            != cfg!(compact_extended_runtime120_literal_vector_proof_api)
                        || valued_profile
                            != cfg!(compact_extended_runtime120_valued_vector_proof_api)
                        || fold_profile != cfg!(compact_extended_runtime120_direct_fold_proof_api)
                        || field_profile != cfg!(compact_extended_runtime120_field_proof_api)
                        || tuple_profile != cfg!(compact_extended_runtime120_tuple_proof_api)
                        || unit_profile != cfg!(compact_extended_runtime120_unit_proof_api)))
            {
                return Err("runtime120 proof profile and epoch differ".into());
            }
            #[cfg(compact_extended_pr831_readable_api)]
            if hex::encode(
                midnight_base_crypto::hash::persistent_hash(EXTENDED_READABLE_PROFILE_AUTHORITY).0,
            ) != PR831_AUTHORITY_SHA
            {
                return Err("compiled pr831 readable authority differs".into());
            }
            #[cfg(any(
                compact_extended_runtime120_proof_api,
                compact_extended_runtime120_literal_vector_proof_api,
                compact_extended_runtime120_valued_vector_proof_api,
                compact_extended_runtime120_direct_fold_proof_api,
                compact_extended_runtime120_field_proof_api,
                compact_extended_runtime120_tuple_proof_api,
                compact_extended_runtime120_unit_proof_api
            ))]
            if hex::encode(
                midnight_base_crypto::hash::persistent_hash(EXTENDED_READABLE_PROFILE_AUTHORITY).0,
            ) != RUNTIME120_GOLDEN_AUTHORITY_SHA
                || hex::encode(
                    midnight_base_crypto::hash::persistent_hash(
                        EXTENDED_READABLE_PROFILE_SIGNATURE,
                    )
                    .0,
                ) != "054dd939bf65c2c4f32a3408cc11f0ea3ef194b352db46f232bfd86781c4c9cb"
                || env!("COMPACT_RUNTIME120_READABLE_COMPILED_PROOF_EPOCH") != expected_proof_epoch
            {
                return Err("compiled runtime120 proof source authority differs".into());
            }
            if active
                != cfg!(any(
                    compact_extended_current_api,
                    compact_extended_readable_api
                ))
                || readable != cfg!(compact_extended_readable_api)
                || (cfg!(compact_extended_current_api) && cfg!(compact_extended_readable_api))
            {
                return Err("extended SDK cfg differs".into());
            }
            #[cfg(any(compact_extended_current_api, compact_extended_readable_api))]
            if active
                && (hex::encode(midnight_base_crypto::hash::persistent_hash(EXTENDED_TABLE).0)
                    != env!("COMPACT_EXTENDED_COMPILED_EPOCH")
                    || EXTENDED_INPUTS.len() < 136)
            {
                return Err("compiled complete extended dependency table differs".into());
            }
            #[cfg(compact_extended_readable_api)]
            if readable
                && hex::encode(
                    midnight_base_crypto::hash::persistent_hash(EXTENDED_READABLE_TABLE).0,
                ) != env!("COMPACT_EXTENDED_READABLE_COMPILED_EPOCH")
            {
                return Err("compiled readable SDK table differs".into());
            }
            Ok(active)
        });
        (
            marker.clone(),
            readable_marker.clone(),
            profile_marker.clone(),
            proof_marker.clone(),
            literal_proof_marker.clone(),
            valued_proof_marker.clone(),
            fold_proof_marker.clone(),
            field_proof_marker.clone(),
            tuple_proof_marker.clone(),
            unit_proof_marker.clone(),
            result,
        )
    });
    if first != &marker
        || first_readable != &readable_marker
        || first_profile != &profile_marker
        || first_proof != &proof_marker
        || first_literal_proof != &literal_proof_marker
        || first_valued_proof != &valued_proof_marker
        || first_fold_proof != &fold_proof_marker
        || first_field_proof != &field_proof_marker
        || first_tuple_proof != &tuple_proof_marker
        || first_unit_proof != &unit_proof_marker
    {
        return Err("extended source selection changed during invocation".into());
    }
    #[cfg(compact_extended_runtime120_proof_api)]
    if result.is_ok() {
        let generated = Path::new(env!("COMPACT_RUNTIME120_MAP_PROOF_GENERATED"));
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let mode = map_proof_mode(&arguments, generated)
            .ok_or("runtime120 Map proof runner accepts only the signed Map calls")?;
        for name in [
            "RUNTIME120_MAP_PROOF_AUTHORITY",
            "RUNTIME120_MAP_PROOF_PREFLIGHT",
            "RUNTIME120_MAP_PROOF_GO",
            "RUNTIME120_MAP_PROOF_CLAIM",
        ] {
            if !std::env::var_os(name).is_some_and(|value| Path::new(&value).is_absolute()) {
                return Err("runtime120 Map proof runner requires grant locators".into());
            }
        }
        if std::env::var_os("RUNTIME120_MAP_PROOF_CAP_FD").is_some() {
            return Err("runtime120 Map proof child token was not consumed".into());
        }
        let requested_root = if mode == "material" {
            generated
        } else {
            Path::new(&arguments[1])
        };
        // Recheck the signed GO, claim, and live checker ancestry before each
        // runner process reaches direct dispatch, including refusal fixtures.
        verify_map_proof_runner_grant(mode, requested_root, generated)?;
    }
    #[cfg(compact_extended_runtime120_literal_vector_proof_api)]
    if result.is_ok() {
        let output = Path::new(env!("COMPACT_RUNTIME120_LITERAL_VECTOR_PROOF_OUTPUT"));
        let generated_path = output.join("generated");
        let generated = generated_path.as_path();
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let mode = literal_vector_proof_mode(&arguments, generated)
            .ok_or("runtime120 literal Vector proof runner accepts only signed literal calls")?;
        for name in [
            "RUNTIME120_LITERAL_VECTOR_PROOF_AUTHORITY",
            "RUNTIME120_LITERAL_VECTOR_PROOF_PREFLIGHT",
            "RUNTIME120_LITERAL_VECTOR_PROOF_GO",
            "RUNTIME120_LITERAL_VECTOR_PROOF_CLAIM",
        ] {
            if !std::env::var_os(name).is_some_and(|value| Path::new(&value).is_absolute()) {
                return Err(
                    "runtime120 literal Vector proof runner requires grant locators".into(),
                );
            }
        }
        if std::env::var_os("RUNTIME120_LITERAL_VECTOR_PROOF_CAP_FD").is_some() {
            return Err("runtime120 literal Vector proof child token was not consumed".into());
        }
        let requested_root = if mode == "material" {
            generated
        } else {
            Path::new(&arguments[1])
        };
        verify_literal_vector_proof_runner_grant(mode, requested_root, generated)?;
    }
    #[cfg(compact_extended_runtime120_valued_vector_proof_api)]
    if result.is_ok() {
        let output = Path::new(env!("COMPACT_RUNTIME120_VALUED_VECTOR_PROOF_OUTPUT"));
        let generated_path = output.join("generated");
        let generated = generated_path.as_path();
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let mode = valued_vector_proof_mode(&arguments, generated)
            .ok_or("runtime120 valued Vector proof runner accepts only signed valued calls")?;
        for name in [
            "RUNTIME120_VALUED_VECTOR_PROOF_AUTHORITY",
            "RUNTIME120_VALUED_VECTOR_PROOF_PREFLIGHT",
            "RUNTIME120_VALUED_VECTOR_PROOF_GO",
            "RUNTIME120_VALUED_VECTOR_PROOF_CLAIM",
        ] {
            if !std::env::var_os(name).is_some_and(|value| Path::new(&value).is_absolute()) {
                return Err("runtime120 valued Vector proof runner requires grant locators".into());
            }
        }
        if std::env::var_os("RUNTIME120_VALUED_VECTOR_PROOF_CAP_FD").is_some() {
            return Err("runtime120 valued Vector proof child token was not consumed".into());
        }
        let requested_root = if mode == "material" {
            generated
        } else {
            Path::new(&arguments[1])
        };
        verify_valued_vector_proof_runner_grant(mode, requested_root, generated)?;
    }
    #[cfg(compact_extended_runtime120_direct_fold_proof_api)]
    if result.is_ok() {
        let output = Path::new(env!("COMPACT_RUNTIME120_DIRECT_FOLD_PROOF_OUTPUT"));
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let (mode, requested_root) = direct_fold_proof_mode(&arguments, output)
            .ok_or("runtime120 direct Fold proof runner accepts only signed ten-case calls")?;
        for name in [
            "RUNTIME120_DIRECT_FOLD_PROOF_AUTHORITY",
            "RUNTIME120_DIRECT_FOLD_PROOF_PREFLIGHT",
            "RUNTIME120_DIRECT_FOLD_PROOF_GO",
            "RUNTIME120_DIRECT_FOLD_PROOF_CLAIM",
        ] {
            if !std::env::var_os(name).is_some_and(|value| Path::new(&value).is_absolute()) {
                return Err("runtime120 direct Fold proof runner requires grant locators".into());
            }
        }
        if std::env::var_os("RUNTIME120_DIRECT_FOLD_PROOF_CAP_FD").is_some() {
            return Err("runtime120 direct Fold proof child token was not consumed".into());
        }
        let generated = output.join("generated");
        verify_direct_fold_proof_runner_grant(&mode, &requested_root, &generated)?;
    }
    #[cfg(compact_extended_runtime120_field_proof_api)]
    if result.is_ok() {
        let output = Path::new(env!("COMPACT_RUNTIME120_FIELD_PROOF_OUTPUT"));
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let (mode, requested_root) = field_proof_mode(&arguments, output)
            .ok_or("runtime120 Field proof runner accepts only signed original Field calls")?;
        for name in [
            "RUNTIME120_FIELD_PROOF_AUTHORITY",
            "RUNTIME120_FIELD_PROOF_PREFLIGHT",
            "RUNTIME120_FIELD_PROOF_GO",
            "RUNTIME120_FIELD_PROOF_CLAIM",
        ] {
            if !std::env::var_os(name).is_some_and(|value| Path::new(&value).is_absolute()) {
                return Err("runtime120 Field proof runner requires grant locators".into());
            }
        }
        if std::env::var_os("RUNTIME120_FIELD_PROOF_CAP_FD").is_some() {
            return Err("runtime120 Field proof child token was not consumed".into());
        }
        let generated = output.join("generated");
        verify_field_proof_runner_grant(&mode, &requested_root, &generated)?;
    }
    #[cfg(compact_extended_runtime120_tuple_proof_api)]
    if result.is_ok() {
        let output = Path::new(env!("COMPACT_RUNTIME120_TUPLE_PROOF_OUTPUT"));
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let (mode, requested_root) = tuple_proof_mode(&arguments, output)
            .ok_or("runtime120 Tuple proof runner accepts only signed original Tuple calls")?;
        for name in [
            "RUNTIME120_TUPLE_PROOF_AUTHORITY",
            "RUNTIME120_TUPLE_PROOF_PREFLIGHT",
            "RUNTIME120_TUPLE_PROOF_GO",
            "RUNTIME120_TUPLE_PROOF_CLAIM",
        ] {
            if !std::env::var_os(name).is_some_and(|value| Path::new(&value).is_absolute()) {
                return Err("runtime120 Tuple proof runner requires grant locators".into());
            }
        }
        if std::env::var_os("RUNTIME120_TUPLE_PROOF_CAP_FD").is_some() {
            return Err("runtime120 Tuple proof child token was not consumed".into());
        }
        let generated = output.join("generated");
        verify_tuple_proof_runner_grant(&mode, &requested_root, &generated)?;
    }
    #[cfg(compact_extended_runtime120_unit_proof_api)]
    if result.is_ok() {
        let output = Path::new(env!("COMPACT_RUNTIME120_UNIT_PROOF_OUTPUT"));
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let (mode, requested_root) = unit_proof_mode(&arguments, output)
            .ok_or("runtime120 Unit proof runner accepts only signed original Unit calls")?;
        for name in [
            "RUNTIME120_UNIT_PROOF_AUTHORITY",
            "RUNTIME120_UNIT_PROOF_PREFLIGHT",
            "RUNTIME120_UNIT_PROOF_GO",
            "RUNTIME120_UNIT_PROOF_CLAIM",
        ] {
            if !std::env::var_os(name).is_some_and(|value| Path::new(&value).is_absolute()) {
                return Err("runtime120 Unit proof runner requires grant locators".into());
            }
        }
        if std::env::var_os("RUNTIME120_UNIT_PROOF_CAP_FD").is_some() {
            return Err("runtime120 Unit proof child token was not consumed".into());
        }
        let generated = output.join("generated");
        verify_unit_proof_runner_grant(&mode, &requested_root, &generated)?;
    }
    result.clone().map_err(Into::into)
}
#[cfg(any(compact_extended_current_api, compact_extended_readable_api))]
struct Binding {
    name: &'static str,
    ir: &'static [u8],
    library: &'static [u8],
    programs: &'static [(&'static str, &'static [u8])],
}
#[cfg(compact_extended_current_api)]
const BINDINGS: &[Binding] = &[
    Binding {
        name: "constant-vector-projection-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-vector-projection-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "constant-valued-vector-indices-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/constant-valued-vector-indices-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "map-size-expression-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/map-size-expression-source/checked-programs/program-7.json"
                ),
            ),
        ],
    },
    Binding {
        name: "direct-fold-counter-local-capture-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-local-capture-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-counter-capture-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-counter-capture-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-single-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-single-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-empty-ordered-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-empty-ordered-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-captured-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-captured-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-multiple-inputs-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-multiple-inputs-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-effectful-reducer-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-effectful-reducer-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-witness-reducer-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-witness-reducer-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-inline-effectful-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-effectful-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-inline-branch-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/direct-fold-inline-branch-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "field-return-wrappers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/field-return-wrappers-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "tuple-return-wrappers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/tuple-return-wrappers-source/checked-programs/program-7.json"
                ),
            ),
        ],
    },
    Binding {
        name: "unit-mutation-initializers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-10.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-10.json"
                ),
            ),
            (
                "program-11.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-11.json"
                ),
            ),
            (
                "program-12.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-12.json"
                ),
            ),
            (
                "program-13.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-13.json"
                ),
            ),
            (
                "program-14.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-14.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-7.json"
                ),
            ),
            (
                "program-8.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-8.json"
                ),
            ),
            (
                "program-9.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/later/unit-mutation-initializers-source/checked-programs/program-9.json"
                ),
            ),
        ],
    },
    Binding {
        name: "vector-component-products-witness-after",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_after/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "vector-component-products-witness-before",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/witness_before/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "vector-component-products-inner-product-single",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/vector_component_products/inner_product_single/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "nested-component-products-family",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-7.json"
                ),
            ),
            (
                "program-8.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-8.json"
                ),
            ),
            (
                "program-9.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-9.json"
                ),
            ),
            (
                "program-10.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-10.json"
                ),
            ),
            (
                "program-11.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-11.json"
                ),
            ),
            (
                "program-12.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/goldens/nested/nested_component_products/family/checked-programs/program-12.json"
                ),
            ),
        ],
    },
];

#[cfg(compact_extended_readable_api)]
const BINDINGS: &[Binding] = &[
    Binding {
        name: "constant-valued-vector-indices-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-valued-vector-indices-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-valued-vector-indices-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-valued-vector-indices-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-valued-vector-indices-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-valued-vector-indices-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-valued-vector-indices-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-valued-vector-indices-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "constant-vector-projection-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-vector-projection-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-vector-projection-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-vector-projection-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-vector-projection-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-vector-projection-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-vector-projection-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/constant-vector-projection-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "direct-fold-captured-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-captured-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-captured-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-captured-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-counter-capture-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-counter-capture-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-counter-capture-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-counter-capture-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-counter-local-capture-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-counter-local-capture-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-counter-local-capture-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-counter-local-capture-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-effectful-reducer-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-effectful-reducer-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-effectful-reducer-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-effectful-reducer-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-empty-ordered-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-empty-ordered-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-empty-ordered-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-empty-ordered-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-inline-branch-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-inline-branch-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-inline-branch-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-inline-branch-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-inline-effectful-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-inline-effectful-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-inline-effectful-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-inline-effectful-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-multiple-inputs-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-multiple-inputs-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-multiple-inputs-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-multiple-inputs-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-single-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-single-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-single-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-single-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "direct-fold-witness-reducer-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-witness-reducer-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-witness-reducer-source/lib.raw.rs"
        ),
        programs: &[(
            "program-0.json",
            include_bytes!(
                "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/direct-fold-witness-reducer-source/checked-programs/program-0.json"
            ),
        )],
    },
    Binding {
        name: "field-return-wrappers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/field-return-wrappers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/field-return-wrappers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/field-return-wrappers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/field-return-wrappers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/field-return-wrappers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/field-return-wrappers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/field-return-wrappers-source/checked-programs/program-4.json"
                ),
            ),
        ],
    },
    Binding {
        name: "map-size-expression-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/map-size-expression-source/checked-programs/program-7.json"
                ),
            ),
        ],
    },
    Binding {
        name: "tuple-return-wrappers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/tuple-return-wrappers-source/checked-programs/program-7.json"
                ),
            ),
        ],
    },
    Binding {
        name: "unit-mutation-initializers-source",
        ir: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/source-ir.json"
        ),
        library: include_bytes!(
            "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/lib.raw.rs"
        ),
        programs: &[
            (
                "program-0.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-0.json"
                ),
            ),
            (
                "program-1.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-1.json"
                ),
            ),
            (
                "program-10.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-10.json"
                ),
            ),
            (
                "program-11.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-11.json"
                ),
            ),
            (
                "program-12.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-12.json"
                ),
            ),
            (
                "program-13.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-13.json"
                ),
            ),
            (
                "program-14.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-14.json"
                ),
            ),
            (
                "program-2.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-2.json"
                ),
            ),
            (
                "program-3.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-3.json"
                ),
            ),
            (
                "program-4.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-4.json"
                ),
            ),
            (
                "program-5.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-5.json"
                ),
            ),
            (
                "program-6.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-6.json"
                ),
            ),
            (
                "program-7.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-7.json"
                ),
            ),
            (
                "program-8.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-8.json"
                ),
            ),
            (
                "program-9.json",
                include_bytes!(
                    "../../compact-rust-backend/tests/strict-field-successors/api-followup/readable-sdk-v1/goldens/unit-mutation-initializers-source/checked-programs/program-9.json"
                ),
            ),
        ],
    },
];

pub(super) fn validate(root: &Path, name: &str) -> Result<(), Box<dyn Error>> {
    if !selection()? {
        return Ok(());
    }
    #[cfg(any(compact_extended_current_api, compact_extended_readable_api))]
    {
        let binding = BINDINGS
            .iter()
            .find(|row| row.name == name)
            .ok_or("unknown extended fixture binding")?;
        let contract = root.join("contract");
        let ir = contract.join("compact-rust-ir.json");
        if !std::fs::symlink_metadata(&ir)?.file_type().is_file() {
            return Err("extended IR is not regular".into());
        }
        if std::fs::read(&ir)? != binding.ir {
            return Err("Proof artifact IR differs from the generated source fixture".into());
        }
        let directory = contract.join("checked-programs");
        if !std::fs::symlink_metadata(&directory)?.file_type().is_dir() {
            return Err("extended Program directory is not physical".into());
        }
        let mut actual = std::collections::BTreeSet::new();
        for entry in std::fs::read_dir(&directory)? {
            let entry = entry?;
            if !entry.file_type()?.is_file() {
                return Err("extended Program member is not regular".into());
            }
            actual.insert(
                entry
                    .file_name()
                    .into_string()
                    .map_err(|_| "nonUnicode extended Program name")?,
            );
        }
        let expected = binding
            .programs
            .iter()
            .map(|(name, _)| (*name).to_owned())
            .collect::<std::collections::BTreeSet<_>>();
        if actual != expected {
            return Err("extended complete Program membership differs".into());
        }
        for (member, bytes) in binding.programs {
            if std::fs::read(directory.join(member))? != *bytes {
                return Err(if name == "unit-mutation-initializers-source" {
                    "Unit initializer checked-program bytes differ"
                } else {
                    "checked program differs from the linked fixture"
                }
                .into());
            }
        }
        let library = contract.join("lib.rs");
        // The finite RAW extension is only for the four historical nested owners.
        // Other sixteen readable bindings keep their separate immutable table.
        let expected_library = if matches!(
            name,
            "vector-component-products-witness-before"
                | "vector-component-products-witness-after"
                | "vector-component-products-inner-product-single"
                | "nested-component-products-family"
        ) {
            super::current_readable_raw::library(&format!("nested:{name}"), binding.library)?
        } else {
            binding.library
        };
        if !std::fs::symlink_metadata(&library)?.file_type().is_file()
            || std::fs::read(library)? != expected_library
        {
            return Err("extended whole SDK library differs".into());
        }
        Ok(())
    }
    #[cfg(not(any(compact_extended_current_api, compact_extended_readable_api)))]
    {
        let _ = (root, name);
        Err("extended SDK branch was not compiled".into())
    }
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn field_proof_profile_and_runner_modes_are_distinct() {
        assert_eq!(
            decide_profile(
                RUNTIME120_FIELD_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                Some(OsStr::new(RUNTIME120_FIELD_PROOF_PROFILE))
            ),
            Ok(false)
        );
        assert_eq!(
            decide(
                RUNTIME120_FIELD_PROOF_EPOCH,
                Some(OsStr::new(RUNTIME120_FIELD_PROOF_EPOCH))
            ),
            Ok(true)
        );
        assert!(decide(RUNTIME120_FIELD_PROOF_EPOCH, None).is_err());
        let output = Path::new("/private/field-proof");
        let args = |row: &[&str]| row.iter().map(OsString::from).collect::<Vec<_>>();
        let positive = "/private/field-proof/generated";
        let changed = "/private/field-proof/changed-ir";
        assert_eq!(
            field_proof_mode(&args(&["--field-return-wrappers", positive]), output),
            Some(("field".to_owned(), PathBuf::from(positive)))
        );
        assert_eq!(
            field_proof_mode(&args(&["--field-return-wrappers", changed]), output),
            Some(("field".to_owned(), PathBuf::from(changed)))
        );
        assert_eq!(
            field_proof_mode(&args(&["--field-return-wrappers-verify", positive]), output),
            Some(("verify".to_owned(), PathBuf::from(positive)))
        );
        assert_eq!(
            field_proof_mode(
                &args(&[
                    "--prepare-proof-material",
                    "--verify-only",
                    "--parameter-k",
                    "7"
                ]),
                output
            ),
            Some(("material".to_owned(), PathBuf::from(positive)))
        );
        for row in [
            vec![
                "--field-return-wrappers",
                "/private/field-proof/generated/other",
            ],
            vec!["--field-return-wrappers-verify", changed],
            vec![
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "8",
            ],
            vec!["--direct-fold", positive],
        ] {
            assert_eq!(field_proof_mode(&args(&row), output), None);
        }
    }
    #[test]
    fn tuple_proof_profile_and_runner_modes_are_distinct() {
        assert_eq!(
            decide_profile(
                RUNTIME120_TUPLE_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                Some(OsStr::new(RUNTIME120_TUPLE_PROOF_PROFILE))
            ),
            Ok(false)
        );
        assert_eq!(
            decide(
                RUNTIME120_TUPLE_PROOF_EPOCH,
                Some(OsStr::new(RUNTIME120_TUPLE_PROOF_EPOCH))
            ),
            Ok(true)
        );
        assert!(decide(RUNTIME120_TUPLE_PROOF_EPOCH, None).is_err());
        let output = Path::new("/private/tuple-proof");
        let args = |row: &[&str]| row.iter().map(OsString::from).collect::<Vec<_>>();
        let positive = "/private/tuple-proof/generated";
        let changed = "/private/tuple-proof/changed-ir";
        assert_eq!(
            tuple_proof_mode(&args(&["--tuple-return-wrappers", positive]), output),
            Some(("tuple".to_owned(), PathBuf::from(positive)))
        );
        assert_eq!(
            tuple_proof_mode(&args(&["--tuple-return-wrappers", changed]), output),
            Some(("tuple".to_owned(), PathBuf::from(changed)))
        );
        assert_eq!(
            tuple_proof_mode(&args(&["--tuple-return-wrappers-verify", positive]), output),
            Some(("verify".to_owned(), PathBuf::from(positive)))
        );
        assert_eq!(
            tuple_proof_mode(
                &args(&[
                    "--prepare-proof-material",
                    "--verify-only",
                    "--parameter-k",
                    "7"
                ]),
                output
            ),
            Some(("material".to_owned(), PathBuf::from(positive)))
        );
        for row in [
            vec![
                "--tuple-return-wrappers",
                "/private/tuple-proof/generated/other",
            ],
            vec!["--tuple-return-wrappers-verify", changed],
            vec![
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "8",
            ],
            vec!["--direct-fold", positive],
        ] {
            assert_eq!(tuple_proof_mode(&args(&row), output), None);
        }
    }
    #[test]
    fn unit_proof_profile_and_runner_modes_are_distinct() {
        assert_eq!(
            decide_profile(
                RUNTIME120_UNIT_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                Some(OsStr::new(RUNTIME120_UNIT_PROOF_PROFILE))
            ),
            Ok(false)
        );
        assert_eq!(
            decide(
                RUNTIME120_UNIT_PROOF_EPOCH,
                Some(OsStr::new(RUNTIME120_UNIT_PROOF_EPOCH))
            ),
            Ok(true)
        );
        assert!(decide(RUNTIME120_UNIT_PROOF_EPOCH, None).is_err());
        let output = Path::new("/private/unit-proof");
        let args = |row: &[&str]| row.iter().map(OsString::from).collect::<Vec<_>>();
        let positive = "/private/unit-proof/generated";
        let changed = "/private/unit-proof/changed-ir";
        assert_eq!(
            unit_proof_mode(&args(&["--unit-mutation-initializers", positive]), output),
            Some(("unit".to_owned(), PathBuf::from(positive)))
        );
        assert_eq!(
            unit_proof_mode(&args(&["--unit-mutation-initializers", changed]), output),
            Some(("unit".to_owned(), PathBuf::from(changed)))
        );
        assert_eq!(
            unit_proof_mode(
                &args(&[
                    "--unit-mutation-initializers",
                    "/private/unit-proof/changed-program"
                ]),
                output
            ),
            Some((
                "unit".to_owned(),
                PathBuf::from("/private/unit-proof/changed-program")
            ))
        );
        assert_eq!(
            unit_proof_mode(
                &args(&["--unit-mutation-initializers-verify", positive]),
                output
            ),
            Some(("verify".to_owned(), PathBuf::from(positive)))
        );
        assert_eq!(
            unit_proof_mode(
                &args(&[
                    "--prepare-proof-material",
                    "--verify-only",
                    "--parameter-k",
                    "7"
                ]),
                output
            ),
            Some(("material".to_owned(), PathBuf::from(positive)))
        );
        for row in [
            vec![
                "--unit-mutation-initializers",
                "/private/unit-proof/generated/other",
            ],
            vec!["--unit-mutation-initializers-verify", changed],
            vec![
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "8",
            ],
            vec!["--direct-fold", positive],
        ] {
            assert_eq!(unit_proof_mode(&args(&row), output), None);
        }
    }
    #[test]
    fn current_readable_profile_requires_exact_compiled_authority_and_both_epochs() {
        let selected = Some(OsStr::new(PR831_PROFILE));
        assert_eq!(decide_profile("", "", false, false, None), Ok(false));
        assert_eq!(decide_profile("", "", true, true, None), Ok(false));
        assert_eq!(
            decide_profile(PR831_PROFILE, PR831_AUTHORITY_SHA, true, true, selected),
            Ok(true)
        );
        assert!(decide_profile("", "", true, true, selected).is_err());
        assert!(decide_profile(PR831_PROFILE, PR831_AUTHORITY_SHA, true, true, None).is_err());
        assert!(decide_profile(PR831_PROFILE, "", true, true, selected).is_err());
        assert!(decide_profile("", PR831_AUTHORITY_SHA, true, true, None).is_err());
        for (active, readable) in [(false, false), (true, false), (false, true)] {
            assert!(
                decide_profile(
                    PR831_PROFILE,
                    PR831_AUTHORITY_SHA,
                    active,
                    readable,
                    selected
                )
                .is_err()
            );
        }
        for bad in ["", "historical", "unknown"] {
            assert!(
                decide_profile(
                    PR831_PROFILE,
                    PR831_AUTHORITY_SHA,
                    true,
                    true,
                    Some(OsStr::new(bad))
                )
                .is_err()
            );
            assert!(decide_profile(bad, PR831_AUTHORITY_SHA, true, true, selected).is_err());
        }
        #[cfg(unix)]
        {
            use std::os::unix::ffi::OsStrExt;
            assert!(
                decide_profile(
                    PR831_PROFILE,
                    PR831_AUTHORITY_SHA,
                    true,
                    true,
                    Some(OsStr::from_bytes(b"\xff"))
                )
                .is_err()
            );
        }
    }
    #[test]
    fn runtime120_proof_profile_requires_distinct_authority_and_epoch() {
        let selected = Some(OsStr::new(RUNTIME120_PROOF_PROFILE));
        let epoch = Some(OsStr::new(RUNTIME120_PROOF_EPOCH));
        assert_eq!(
            decide_profile(
                RUNTIME120_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                selected
            ),
            Ok(false)
        );
        assert_eq!(decide(RUNTIME120_PROOF_EPOCH, epoch), Ok(true));
        assert!(decide(RUNTIME120_PROOF_EPOCH, None).is_err());
        assert!(decide("", epoch).is_err());
        assert!(decide(RUNTIME120_PROOF_EPOCH, Some(OsStr::new("unknown"))).is_err());
        assert!(decide_profile(PR831_PROFILE, PR831_AUTHORITY_SHA, true, true, selected).is_err());
        assert!(
            decide_profile(
                RUNTIME120_PROOF_PROFILE,
                PR831_AUTHORITY_SHA,
                true,
                true,
                selected
            )
            .is_err()
        );
        assert!(
            decide_profile(
                RUNTIME120_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                Some(OsStr::new(PR831_PROFILE))
            )
            .is_err()
        );
        for (active, readable) in [(false, false), (true, false), (false, true)] {
            assert!(
                decide_profile(
                    RUNTIME120_PROOF_PROFILE,
                    RUNTIME120_GOLDEN_AUTHORITY_SHA,
                    active,
                    readable,
                    selected
                )
                .is_err()
            );
        }
    }
    #[test]
    fn literal_vector_proof_profile_is_distinct_and_unarmed() {
        let selected = Some(OsStr::new(RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE));
        let epoch = Some(OsStr::new(RUNTIME120_PROOF_EPOCH));
        assert_eq!(
            decide_profile(
                RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                selected
            ),
            Ok(false)
        );
        assert_eq!(decide(RUNTIME120_PROOF_EPOCH, epoch), Ok(true));
        assert!(decide(RUNTIME120_PROOF_EPOCH, None).is_err());
        assert!(
            decide_profile(
                RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE,
                PR831_AUTHORITY_SHA,
                true,
                true,
                selected
            )
            .is_err()
        );
        for old in [PR831_PROFILE, RUNTIME120_PROOF_PROFILE] {
            assert!(
                decide_profile(
                    old,
                    if old == PR831_PROFILE {
                        PR831_AUTHORITY_SHA
                    } else {
                        RUNTIME120_GOLDEN_AUTHORITY_SHA
                    },
                    true,
                    true,
                    selected
                )
                .is_err()
            );
        }
        for (active, readable) in [(false, false), (true, false), (false, true)] {
            assert!(
                decide_profile(
                    RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE,
                    RUNTIME120_GOLDEN_AUTHORITY_SHA,
                    active,
                    readable,
                    selected
                )
                .is_err()
            );
        }
    }
    #[test]
    fn valued_vector_proof_profile_requires_its_own_epoch_and_authority() {
        let valued = Some(OsStr::new(RUNTIME120_VALUED_VECTOR_PROOF_PROFILE));
        let epoch = Some(OsStr::new(RUNTIME120_VALUED_VECTOR_PROOF_EPOCH));
        assert_eq!(
            decide_profile(
                RUNTIME120_VALUED_VECTOR_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                valued,
            ),
            Ok(false)
        );
        assert_eq!(
            decide(RUNTIME120_VALUED_VECTOR_PROOF_EPOCH, epoch),
            Ok(true)
        );
        assert!(decide(RUNTIME120_VALUED_VECTOR_PROOF_EPOCH, None).is_err());
        assert!(decide(RUNTIME120_PROOF_EPOCH, epoch).is_err());
        for authority in [PR831_AUTHORITY_SHA, ""] {
            assert!(
                decide_profile(
                    RUNTIME120_VALUED_VECTOR_PROOF_PROFILE,
                    authority,
                    true,
                    true,
                    valued,
                )
                .is_err()
            );
        }
        for old in [
            PR831_PROFILE,
            RUNTIME120_PROOF_PROFILE,
            RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE,
        ] {
            assert!(
                decide_profile(
                    old,
                    if old == PR831_PROFILE {
                        PR831_AUTHORITY_SHA
                    } else {
                        RUNTIME120_GOLDEN_AUTHORITY_SHA
                    },
                    true,
                    true,
                    valued,
                )
                .is_err()
            );
        }
        for (active, readable) in [(false, false), (true, false), (false, true)] {
            assert!(
                decide_profile(
                    RUNTIME120_VALUED_VECTOR_PROOF_PROFILE,
                    RUNTIME120_GOLDEN_AUTHORITY_SHA,
                    active,
                    readable,
                    valued,
                )
                .is_err()
            );
        }
    }
    #[test]
    fn runtime120_map_proof_runner_accepts_only_signed_modes_and_roots() {
        let generated = Path::new("/private/map-proof/generated");
        let from = |items: &[&str]| items.iter().map(OsString::from).collect::<Vec<_>>();
        for (arguments, mode) in [
            (
                from(&[
                    "--prepare-proof-material",
                    "--verify-only",
                    "--parameter-k",
                    "7",
                ]),
                "material",
            ),
            (
                from(&["--map-size-expression", "/private/map-proof/generated"]),
                "map",
            ),
            (
                from(&["--map-size-expression", "/private/map-proof/changed-ir"]),
                "map",
            ),
            (
                from(&[
                    "--map-size-expression",
                    "/private/map-proof/changed-program",
                ]),
                "map",
            ),
            (
                from(&[
                    "--map-size-expression-verify",
                    "/private/map-proof/generated",
                ]),
                "verify",
            ),
        ] {
            assert_eq!(map_proof_mode(&arguments, generated), Some(mode));
        }
        for arguments in [
            from(&[]),
            from(&["--prepare-proof-material", "--parameter-k", "7"]),
            from(&[
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "8",
            ]),
            from(&["--map-size-expression", "/private/other/generated"]),
            from(&["--map-size-expression", "/private/map-proof/changed-other"]),
            from(&[
                "--map-size-expression-verify",
                "/private/map-proof/changed-ir",
            ]),
            from(&[
                "--map-size-expression-verify",
                "/private/map-proof/generated",
                "extra",
            ]),
            from(&["--direct-fold", "/private/map-proof/generated"]),
        ] {
            assert_eq!(map_proof_mode(&arguments, generated), None);
        }
    }
    #[test]
    fn runtime120_map_live_gate_mutation_is_refused() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "compact-map-live-gate-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let gate = root.join("gate.py");
        std::fs::write(&gate, b"gate-v1").unwrap();
        let gate_sha = "5c0fe497d56573b004e8f074af2857a7bf5b659e388a266e00608616332b47a5";
        assert!(verify_map_proof_live_gate(&gate, 7, gate_sha).is_ok());
        std::fs::write(&gate, b"gate-v2").unwrap();
        assert!(verify_map_proof_live_gate(&gate, 7, gate_sha).is_err());
        std::fs::write(&gate, b"gate-v1").unwrap();
        assert!(verify_map_proof_live_gate(&gate, 6, gate_sha).is_err());
        std::fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn runtime120_literal_vector_runner_accepts_only_signed_modes_and_roots() {
        let generated = Path::new("/private/literal-vector-proof/generated");
        let from = |items: &[&str]| items.iter().map(OsString::from).collect::<Vec<_>>();
        for (arguments, mode) in [
            (
                from(&[
                    "--prepare-proof-material",
                    "--verify-only",
                    "--parameter-k",
                    "7",
                ]),
                "material",
            ),
            (
                from(&[
                    "--constant-vector-projection",
                    "/private/literal-vector-proof/generated",
                ]),
                "literal-vector",
            ),
            (
                from(&[
                    "--constant-vector-projection",
                    "/private/literal-vector-proof/changed-ir",
                ]),
                "literal-vector",
            ),
            (
                from(&[
                    "--constant-vector-projection",
                    "/private/literal-vector-proof/changed-index",
                ]),
                "literal-vector",
            ),
            (
                from(&[
                    "--constant-vector-projection",
                    "/private/literal-vector-proof/changed-program",
                ]),
                "literal-vector",
            ),
            (
                from(&[
                    "--vector-projection-verify",
                    "/private/literal-vector-proof/generated",
                ]),
                "verify",
            ),
        ] {
            assert_eq!(literal_vector_proof_mode(&arguments, generated), Some(mode));
        }
        for arguments in [
            from(&[]),
            from(&["--prepare-proof-material", "--parameter-k", "7"]),
            from(&[
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "8",
            ]),
            from(&[
                "--constant-valued-vector-indices",
                "/private/literal-vector-proof/generated",
            ]),
            from(&[
                "--constant-vector-projection",
                "/private/literal-vector-proof/changed-other",
            ]),
            from(&[
                "--vector-projection-verify",
                "/private/literal-vector-proof/changed-ir",
            ]),
            from(&[
                "--map-size-expression",
                "/private/literal-vector-proof/generated",
            ]),
            from(&[
                "--vector-projection-verify",
                "/private/literal-vector-proof/generated",
                "extra",
            ]),
        ] {
            assert_eq!(literal_vector_proof_mode(&arguments, generated), None);
        }
    }
    #[test]
    fn runtime120_literal_vector_live_gate_and_core_mutations_are_refused() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "compact-literal-vector-live-pins-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let gate = root.join("gate.py");
        let core = root.join("core.py");
        std::fs::write(&gate, b"gate-v1").unwrap();
        std::fs::write(&core, b"core-v1").unwrap();
        let gate_sha = "5c0fe497d56573b004e8f074af2857a7bf5b659e388a266e00608616332b47a5";
        let core_sha = "135b1786af6a09669facc81373456b31bf3eef75140229ceae44fa49348e70d4";
        assert!(verify_literal_vector_live_source(&gate, 7, gate_sha).is_ok());
        assert!(verify_literal_vector_live_source(&core, 7, core_sha).is_ok());
        std::fs::write(&gate, b"gate-v2").unwrap();
        assert!(verify_literal_vector_live_source(&gate, 7, gate_sha).is_err());
        std::fs::write(&gate, b"gate-v1").unwrap();
        std::fs::write(&core, b"core-v2").unwrap();
        assert!(verify_literal_vector_live_source(&core, 7, core_sha).is_err());
        assert!(verify_literal_vector_live_source(&gate, 7, gate_sha).is_ok());
        std::fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn runtime120_valued_vector_runner_accepts_only_signed_modes_and_roots() {
        let generated = Path::new("/private/valued-vector-proof/generated");
        let from = |items: &[&str]| items.iter().map(OsString::from).collect::<Vec<_>>();
        for (arguments, mode) in [
            (
                from(&[
                    "--prepare-proof-material",
                    "--verify-only",
                    "--parameter-k",
                    "7",
                ]),
                "material",
            ),
            (
                from(&[
                    "--constant-valued-vector-indices",
                    "/private/valued-vector-proof/generated",
                ]),
                "valued-vector",
            ),
            (
                from(&[
                    "--constant-valued-vector-indices",
                    "/private/valued-vector-proof/changed-ir",
                ]),
                "valued-vector",
            ),
            (
                from(&[
                    "--constant-valued-vector-indices",
                    "/private/valued-vector-proof/changed-index",
                ]),
                "valued-vector",
            ),
            (
                from(&[
                    "--constant-valued-vector-indices",
                    "/private/valued-vector-proof/changed-program",
                ]),
                "valued-vector",
            ),
            (
                from(&[
                    "--vector-projection-verify",
                    "/private/valued-vector-proof/generated",
                ]),
                "verify",
            ),
        ] {
            assert_eq!(valued_vector_proof_mode(&arguments, generated), Some(mode));
        }
        for arguments in [
            from(&[]),
            from(&["--prepare-proof-material", "--parameter-k", "7"]),
            from(&[
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "8",
            ]),
            from(&[
                "--constant-vector-projection",
                "/private/valued-vector-proof/generated",
            ]),
            from(&[
                "--constant-valued-vector-indices",
                "/private/valued-vector-proof/changed-other",
            ]),
            from(&[
                "--vector-projection-verify",
                "/private/valued-vector-proof/changed-ir",
            ]),
            from(&[
                "--map-size-expression",
                "/private/valued-vector-proof/generated",
            ]),
            from(&[
                "--vector-projection-verify",
                "/private/valued-vector-proof/generated",
                "extra",
            ]),
        ] {
            assert_eq!(valued_vector_proof_mode(&arguments, generated), None);
        }
    }
    #[test]
    fn runtime120_valued_vector_live_gate_and_core_mutations_are_refused() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "compact-valued-vector-live-pins-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let gate = root.join("gate.py");
        let core = root.join("core.py");
        std::fs::write(&gate, b"gate-v1").unwrap();
        std::fs::write(&core, b"core-v1").unwrap();
        let gate_sha = "5c0fe497d56573b004e8f074af2857a7bf5b659e388a266e00608616332b47a5";
        let core_sha = "135b1786af6a09669facc81373456b31bf3eef75140229ceae44fa49348e70d4";
        assert!(verify_valued_vector_live_source(&gate, 7, gate_sha).is_ok());
        assert!(verify_valued_vector_live_source(&core, 7, core_sha).is_ok());
        std::fs::write(&gate, b"gate-v2").unwrap();
        assert!(verify_valued_vector_live_source(&gate, 7, gate_sha).is_err());
        std::fs::write(&gate, b"gate-v1").unwrap();
        std::fs::write(&core, b"core-v2").unwrap();
        assert!(verify_valued_vector_live_source(&core, 7, core_sha).is_err());
        assert!(verify_valued_vector_live_source(&gate, 7, gate_sha).is_ok());
        std::fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn separate_epoch_keeps_legacy_and_requires_matching_compiled_selection() {
        assert_eq!(decide("", None), Ok(false));
        let epoch = "a".repeat(64);
        assert_eq!(decide(&epoch, Some(OsStr::new(&epoch))), Ok(true));
        assert!(decide(&epoch, None).is_err());
        for bad in ["", "historical", "unknown"] {
            assert!(decide(&epoch, Some(OsStr::new(bad))).is_err());
            assert!(decide("", Some(OsStr::new(bad))).is_err());
        }
        #[cfg(unix)]
        {
            use std::os::unix::ffi::OsStrExt;
            assert!(decide(&epoch, Some(OsStr::from_bytes(b"\xff"))).is_err());
        }
    }
    #[test]
    fn readable_epoch_requires_exact_retained_source_and_compiled_pair() {
        let source = "a".repeat(64);
        let readable = "b".repeat(64);
        let s = Some(OsStr::new(&source));
        let r = Some(OsStr::new(&readable));
        assert_eq!(decide_pair("", "", None, None), Ok((false, false)));
        assert_eq!(decide_pair(&source, "", s, None), Ok((true, false)));
        assert_eq!(decide_pair(&source, &readable, s, r), Ok((true, true)));
        assert!(decide_pair(&source, &readable, s, None).is_err());
        assert!(decide_pair(&source, &readable, None, r).is_err());
        assert!(decide_pair(&source, "", s, r).is_err());
        assert!(decide_pair("", "", None, r).is_err());
        assert!(decide_pair(&source, &readable, s, Some(OsStr::new(&source))).is_err());
    }
    #[test]
    fn direct_fold_proof_profile_requires_its_distinct_epoch() {
        let selected = Some(OsStr::new(RUNTIME120_DIRECT_FOLD_PROOF_PROFILE));
        assert_eq!(
            decide_profile(
                RUNTIME120_DIRECT_FOLD_PROOF_PROFILE,
                RUNTIME120_GOLDEN_AUTHORITY_SHA,
                true,
                true,
                selected
            ),
            Ok(false)
        );
        assert_eq!(
            decide(
                RUNTIME120_DIRECT_FOLD_PROOF_EPOCH,
                Some(OsStr::new(RUNTIME120_DIRECT_FOLD_PROOF_EPOCH))
            ),
            Ok(true)
        );
        assert!(decide(RUNTIME120_DIRECT_FOLD_PROOF_EPOCH, None).is_err());
        for other in [
            PR831_PROFILE,
            RUNTIME120_PROOF_PROFILE,
            RUNTIME120_LITERAL_VECTOR_PROOF_PROFILE,
            RUNTIME120_VALUED_VECTOR_PROOF_PROFILE,
        ] {
            assert!(
                decide_profile(
                    RUNTIME120_DIRECT_FOLD_PROOF_PROFILE,
                    RUNTIME120_GOLDEN_AUTHORITY_SHA,
                    true,
                    true,
                    Some(OsStr::new(other))
                )
                .is_err()
            );
        }
    }
    #[test]
    fn direct_fold_runner_accepts_only_ten_signed_case_roots_and_ordered_material() {
        let output = Path::new("/private/direct-fold-proof");
        let arguments = |items: &[&str]| items.iter().map(OsString::from).collect::<Vec<_>>();
        let material = arguments(&[
            "--prepare-proof-material",
            "--verify-only",
            "--parameter-k",
            "6",
            "--parameter-k",
            "7",
            "--parameter-k",
            "8",
        ]);
        assert_eq!(
            direct_fold_proof_mode(&material, output),
            Some(("material".to_owned(), output.join("generated")))
        );
        for case in DIRECT_FOLD_CASES {
            let generated = output.join("generated").join(case);
            let changed = output.join(format!("changed-ir-{case}"));
            let generated_text = generated.to_str().unwrap();
            let changed_text = changed.to_str().unwrap();
            assert_eq!(
                direct_fold_proof_mode(
                    &arguments(&["--direct-fold", case, generated_text]),
                    output
                ),
                Some((format!("fold-{case}"), generated.clone()))
            );
            assert_eq!(
                direct_fold_proof_mode(&arguments(&["--direct-fold", case, changed_text]), output),
                Some((format!("fold-{case}"), changed.clone()))
            );
            assert_eq!(
                direct_fold_proof_mode(
                    &arguments(&["--direct-fold-verify", case, generated_text]),
                    output
                ),
                Some((format!("verify-{case}"), generated))
            );
            assert_eq!(
                direct_fold_proof_mode(
                    &arguments(&["--direct-fold-verify", case, changed_text]),
                    output
                ),
                None
            );
        }
        for wrong in [
            arguments(&[
                "--direct-fold",
                "unknown",
                "/private/direct-fold-proof/generated/unknown",
            ]),
            arguments(&[
                "--direct-fold",
                "captured",
                "/private/direct-fold-proof/generated/single",
            ]),
            arguments(&[
                "--direct-fold",
                "captured",
                "/private/direct-fold-proof/changed-ir-single",
            ]),
            arguments(&[
                "--direct-fold",
                "captured",
                "/private/direct-fold-proof/generated/captured/extra",
            ]),
            arguments(&[
                "--direct-fold-verify",
                "captured",
                "/private/direct-fold-proof/changed-ir-captured",
            ]),
            arguments(&[
                "--direct-fold",
                "captured",
                "/private/direct-fold-proof/generated/captured",
                "--only",
            ]),
            arguments(&[
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "8",
                "--parameter-k",
                "7",
                "--parameter-k",
                "6",
            ]),
            arguments(&[
                "--prepare-proof-material",
                "--verify-only",
                "--parameter-k",
                "6",
                "--parameter-k",
                "7",
            ]),
        ] {
            assert_eq!(direct_fold_proof_mode(&wrong, output), None);
        }
    }
    #[test]
    fn direct_fold_live_gate_and_core_mutations_refuse() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "compact-direct-fold-live-pins-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let gate = root.join("gate.py");
        let core = root.join("core.py");
        std::fs::write(&gate, b"gate-v1").unwrap();
        std::fs::write(&core, b"core-v1").unwrap();
        let gate_sha = "5c0fe497d56573b004e8f074af2857a7bf5b659e388a266e00608616332b47a5";
        let core_sha = "135b1786af6a09669facc81373456b31bf3eef75140229ceae44fa49348e70d4";
        assert!(verify_direct_fold_live_source(&gate, 7, gate_sha).is_ok());
        assert!(verify_direct_fold_live_source(&core, 7, core_sha).is_ok());
        std::fs::write(&gate, b"gate-v2").unwrap();
        assert!(verify_direct_fold_live_source(&gate, 7, gate_sha).is_err());
        std::fs::write(&gate, b"gate-v1").unwrap();
        std::fs::write(&core, b"core-v2").unwrap();
        assert!(verify_direct_fold_live_source(&core, 7, core_sha).is_err());
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn runtime120_field_tuple_unit_live_sources_refuse_mutations() {
        type SourceCheck = fn(&Path, usize, &str) -> Result<(), Box<dyn Error>>;
        let checks: [SourceCheck; 3] = [
            verify_field_live_source,
            verify_tuple_live_source,
            verify_unit_live_source,
        ];
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "compact-field-tuple-unit-live-pins-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let source = root.join("source.py");
        std::fs::write(&source, b"gate-v1").unwrap();
        let sha = "5c0fe497d56573b004e8f074af2857a7bf5b659e388a266e00608616332b47a5";
        for check in checks {
            assert!(check(&source, 7, sha).is_ok());
            assert!(check(Path::new("relative.py"), 7, sha).is_err());
            assert!(check(&source, 8, sha).is_err());
        }
        #[cfg(unix)]
        {
            let link = root.join("link.py");
            std::os::unix::fs::symlink(&source, &link).unwrap();
            for check in checks {
                assert!(check(&link, 7, sha).is_err());
            }
        }
        std::fs::write(&source, b"gate-v2").unwrap();
        for check in checks {
            assert!(check(&source, 7, sha).is_err());
        }
        std::fs::remove_dir_all(root).unwrap();
    }
}
