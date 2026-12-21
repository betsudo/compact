// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//  	http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
//! A separate immutable current vector-family epoch. Original IR bindings remain owners of legacy mode.
#[cfg(any(
    compact_stateful_product_vector_generated,
    compact_direct_stateful_vector_generated
))]
use std::path::Path;
use std::{
    error::Error,
    ffi::{OsStr, OsString},
    sync::OnceLock,
};
static SELECTED: OnceLock<(Option<OsString>, Result<bool, String>)> = OnceLock::new();
#[cfg(compact_vector_family_current)]
struct Binding {
    family: &'static str,
    name: &'static str,
    ir: &'static [u8],
    library: &'static [u8],
    program_absent: bool,
    programs: &'static [(&'static str, &'static [u8])],
    artifacts: Option<&'static [u8]>,
    sdk: &'static [(&'static str, &'static [u8])],
}
#[cfg(compact_vector_family_current)]
include!(concat!(env!("OUT_DIR"), "/current_vector_family_inputs.rs"));
fn decide(compiled: &str, marker: Option<&OsStr>) -> Result<bool, String> {
    match (compiled.is_empty(), marker) {
        (true, None) => Ok(false),
        (false, Some(value)) if value == OsStr::new(compiled) => Ok(true),
        _ => Err("vector-family epoch differs from immutable compiled SDK selection".into()),
    }
}
pub(super) fn selection() -> Result<bool, Box<dyn Error>> {
    let marker = std::env::var_os("COMPACT_VECTOR_FAMILY_SOURCE_EPOCH");
    let (first, result) = SELECTED.get_or_init(|| {
        let result = decide(
            env!("COMPACT_VECTOR_FAMILY_COMPILED_EPOCH"),
            marker.as_deref(),
        )
        .and_then(|current| {
            if current != cfg!(compact_vector_family_current) {
                return Err("vector-family SDK cfg differs".into());
            }
            #[cfg(compact_vector_family_current)]
            if current
                && (hex::encode(midnight_base_crypto::hash::persistent_hash(FAMILY_TABLE).0)
                    != env!("COMPACT_VECTOR_FAMILY_COMPILED_EPOCH")
                    || FAMILY_BINDINGS.len() != 56
                    || FAMILY_INPUTS.is_empty())
            {
                return Err("compiled complete vector-family dependency table differs".into());
            }
            Ok(current)
        });
        (marker.clone(), result)
    });
    if first != &marker {
        return Err("vector-family selection changed during invocation".into());
    }
    result.clone().map_err(Into::into)
}
#[cfg(compact_vector_family_current)]
fn binding(family: &str, name: &str) -> Result<&'static Binding, Box<dyn Error>> {
    let mut rows = FAMILY_BINDINGS
        .iter()
        .filter(|b| b.family == family && b.name == name);
    let row = rows
        .next()
        .ok_or("source outside fixed vector-family runtime bindings")?;
    if rows.next().is_some() {
        return Err("duplicate vector-family runtime binding".into());
    }
    Ok(row)
}
#[cfg(compact_vector_family_current)]
fn physical(root: &Path, relative: &str, file: bool) -> Result<std::path::PathBuf, Box<dyn Error>> {
    use std::path::Component;
    if !root.is_absolute() || root.canonicalize()? != root {
        return Err("canonical physical vector-family SDK root required".into());
    }
    let parts = Path::new(relative).components().collect::<Vec<_>>();
    if parts.is_empty() || !std::fs::symlink_metadata(root)?.file_type().is_dir() {
        return Err("physical vector-family SDK root required".into());
    }
    let mut path = root.to_path_buf();
    for (i, p) in parts.iter().enumerate() {
        match p {
            Component::Normal(value) => path.push(value),
            _ => return Err("SDK member escaped root".into()),
        }
        let kind = std::fs::symlink_metadata(&path)?.file_type();
        if !(if i + 1 == parts.len() && file {
            kind.is_file()
        } else {
            kind.is_dir()
        }) {
            return Err("aliased or special SDK member".into());
        }
    }
    Ok(path)
}
#[cfg(any(
    compact_stateful_product_vector_generated,
    compact_direct_stateful_vector_generated
))]
pub(super) fn validate(root: &Path, family: &str, name: &str) -> Result<bool, Box<dyn Error>> {
    if !selection()? {
        return Ok(false);
    }
    #[cfg(compact_vector_family_current)]
    {
        let b = binding(family, name)?;
        let prefix = match family {
            "stateful_product_vector_widening" => "stateful-product-vector",
            "direct_stateful_vector_literal_returns" => "direct-stateful-vector",
            _ => return Err("unknown vector-family runtime owner".into()),
        };
        if std::fs::read(physical(root, "contract/compact-rust-ir.json", true)?)? != b.ir {
            return Err(format!("{prefix} complete IR bytes differ").into());
        }
        let directory = root.join("contract/checked-programs");
        if b.program_absent {
            match std::fs::symlink_metadata(&directory) {
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                _ => return Err(format!("{prefix} complete Program membership differs").into()),
            }
            if !b.programs.is_empty() {
                return Err("absent Programs acquired bindings".into());
            }
        } else {
            physical(root, "contract/checked-programs", false)?;
            let actual: std::collections::BTreeSet<_> = std::fs::read_dir(&directory)?
                .map(|e| e.map(|e| e.file_name()))
                .collect::<Result<_, _>>()?;
            let expected: std::collections::BTreeSet<_> =
                b.programs.iter().map(|(n, _)| OsString::from(n)).collect();
            if actual != expected {
                return Err(format!("{prefix} complete Program membership differs").into());
            }
            for (name, bytes) in b.programs {
                if std::fs::read(physical(
                    root,
                    &format!("contract/checked-programs/{name}"),
                    true,
                )?)? != *bytes
                {
                    return Err(format!("{prefix} complete Program bytes differ").into());
                }
            }
        }
        let library = super::current_readable_raw::family_library(family, name, b.library)?;
        if std::fs::read(physical(root, "contract/lib.rs", true)?)? != library {
            return Err("complete current vector-family library bytes differ".into());
        }
        if super::current_readable_raw::selection()? {
            let historical = b
                .sdk
                .iter()
                .find(|(relative, _)| *relative == "compiler/rust-compatibility.json")
                .map(|(_, bytes)| *bytes)
                .ok_or("original whole SDK metadata binding absent")?;
            let metadata = super::current_readable_raw::family_metadata(historical)?;
            if std::fs::read(physical(root, "compiler/rust-compatibility.json", true)?)? != metadata
            {
                return Err("complete current family SDK metadata bytes differ".into());
            }
        }
        // All captured SDK sources are embedded compile-time dependencies. Protocol validates the whole SDK;
        // runtime rechecks contract sources here, while the existing artifact manifest owns ZKIR/BZKIR changes.
        for (relative, bytes) in b
            .sdk
            .iter()
            .filter(|(relative, _)| relative.starts_with("contract/"))
        {
            let expected = if *relative == "contract/lib.rs" {
                library
            } else {
                *bytes
            };
            if std::fs::read(physical(root, relative, true)?)? != expected {
                return Err("complete current vector-family SDK source bytes differ".into());
            }
        }
        fn members(
            root: &Path,
            directory: &Path,
            names: &mut std::collections::BTreeSet<String>,
        ) -> Result<(), Box<dyn Error>> {
            for entry in std::fs::read_dir(directory)? {
                let path = entry?.path();
                let kind = std::fs::symlink_metadata(&path)?.file_type();
                if kind.is_dir() {
                    members(root, &path, names)?;
                } else if kind.is_file() {
                    names.insert(
                        path.strip_prefix(root)?
                            .to_str()
                            .ok_or("nonUnicode SDK member")?
                            .replace('\\', "/"),
                    );
                } else {
                    return Err("aliased or special SDK member".into());
                }
            }
            Ok(())
        }
        let mut actual = std::collections::BTreeSet::new();
        members(root, &root.join("contract"), &mut actual)?;
        let mut expected = b
            .sdk
            .iter()
            .filter(|(n, _)| n.starts_with("contract/"))
            .map(|(n, _)| (*n).to_owned())
            .collect::<std::collections::BTreeSet<_>>();
        // These exact context-bearing files are authenticated per invocation by Python's original manifest/metadata gates.
        expected.insert("contract/Cargo.toml".into());
        expected.insert("contract/index.js.map".into());
        if actual != expected {
            return Err("complete current vector-family SDK contract membership differs".into());
        }
        Ok(true)
    }
    #[cfg(not(compact_vector_family_current))]
    {
        let _ = (root, family, name);
        Err("unavailable vector-family current bindings".into())
    }
}
#[cfg(any(
    compact_stateful_product_vector_generated,
    compact_direct_stateful_vector_generated
))]
pub(super) fn artifacts(family: &str, name: &str) -> Result<&'static str, Box<dyn Error>> {
    if !selection()? {
        return Err("current artifact manifest requires current epoch".into());
    }
    #[cfg(compact_vector_family_current)]
    {
        Ok(std::str::from_utf8(
            binding(family, name)?
                .artifacts
                .ok_or("unbound current artifact manifest")?,
        )?)
    }
    #[cfg(not(compact_vector_family_current))]
    {
        let _ = (family, name);
        Err("unavailable vector-family current artifacts".into())
    }
}
