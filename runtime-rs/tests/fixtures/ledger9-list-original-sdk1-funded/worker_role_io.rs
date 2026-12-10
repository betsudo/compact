// This file is part of Compact. Copyright (C) 2026 Midnight Foundation.
// SPDX-License-Identifier: Apache-2.0
//! Public metadata expectations are NOT authenticated grants. All Files/body
//! operations remain private; the child executor accepts only AuthenticatedGo.
//! No secret reader/accessor, caller callback or unauthenticated IO API.
use rustix::fs::{open, openat, Mode, OFlags};
use serde::{Deserialize, Serialize};
use std::{fs::{File, Metadata}, os::unix::fs::MetadataExt, path::{Component, Path}};

pub(crate) const SEED_BASENAME: &str = "original-list-worker-seed-v1.seed32";
pub(crate) const OPENING_BASENAME: &str = "original-list-worker-opening-v1.fr32";
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum WorkerRole { Seed, Opening }
impl WorkerRole {
    fn basename(self) -> &'static str { match self {
        Self::Seed => SEED_BASENAME, Self::Opening => OPENING_BASENAME,
    }}
}
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum RoleMetadataError { Expectation, Metadata, PathBinding }

#[derive(Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct PublicDirectoryExpectation {
    pub(crate) path: String,
    pub(crate) dev: u64, pub(crate) ino: u64, pub(crate) uid: u32,
    pub(crate) mode: u32, pub(crate) nlink: u64, pub(crate) bytes: u64,
    pub(crate) mtime: i64, pub(crate) mtime_nsec: i64,
    pub(crate) ctime: i64, pub(crate) ctime_nsec: i64,
}
#[derive(Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct PublicFileExpectation {
    pub(crate) basename: String,
    pub(crate) dev: u64, pub(crate) ino: u64, pub(crate) uid: u32,
    pub(crate) mode: u32, pub(crate) nlink: u64, pub(crate) bytes: u64,
    pub(crate) mtime: i64, pub(crate) mtime_nsec: i64,
    pub(crate) ctime: i64, pub(crate) ctime_nsec: i64,
}
fn nanos(n: i64) -> bool { (0..1_000_000_000).contains(&n) }
fn canonical_directory(s: &str) -> bool {
    if s.len() > 4096 || s.contains('\0') || !s.starts_with('/') || s == "/"
        || s.ends_with('/') || s.contains("//") { return false; }
    let mut count = 0;
    for c in Path::new(s).components() { match c {
        Component::RootDir => {},
        Component::Normal(_) => count += 1,
        _ => return false,
    }}
    // Path::components normalizes interior dots: reject them explicitly too.
    count > 0 && count <= 64 && s.split('/').skip(1).all(|c| c != "." && c != "..")
}
impl PublicDirectoryExpectation {
    /// Pure syntax/metadata policy only; never authenticates its source.
    pub(crate) fn validate(&self) -> Result<(), RoleMetadataError> {
        if !canonical_directory(&self.path) || self.ino == 0 || self.uid != 1000
            || self.mode != 0o700 || self.nlink == 0
            || !nanos(self.mtime_nsec) || !nanos(self.ctime_nsec) {
            return Err(RoleMetadataError::Expectation);
        }
        Ok(())
    }
}
impl PublicFileExpectation {
    /// Roles are exactly two distinct fresh 32-byte names, never old openings
    /// or arbitrary material paths. Policy validation grants no IO permission.
    pub(crate) fn validate(&self, role: WorkerRole) -> Result<(), RoleMetadataError> {
        if self.basename != role.basename() || self.ino == 0 || self.uid != 1000
            || self.mode != 0o600 || self.nlink != 1 || self.bytes != 32
            || !nanos(self.mtime_nsec) || !nanos(self.ctime_nsec) {
            return Err(RoleMetadataError::Expectation);
        }
        Ok(())
    }
}
struct Facts {
    regular: bool, directory: bool, dev: u64, ino: u64, uid: u32, mode: u32,
    nlink: u64, bytes: u64, mtime: i64, mtime_nsec: i64, ctime: i64, ctime_nsec: i64,
}
impl Facts {
    fn of(m: Metadata) -> Self { Self {
        regular: m.is_file(), directory: m.is_dir(), dev: m.dev(), ino: m.ino(),
        uid: m.uid(), mode: m.mode() & 0o7777, nlink: m.nlink(), bytes: m.len(),
        mtime: m.mtime(), mtime_nsec: m.mtime_nsec(), ctime: m.ctime(), ctime_nsec: m.ctime_nsec(),
    }}
    fn directory_matches(&self, e: &PublicDirectoryExpectation) -> bool {
        self.directory && !self.regular && self.dev == e.dev && self.ino == e.ino
            && self.uid == e.uid && self.mode == e.mode && self.nlink == e.nlink
            && self.bytes == e.bytes && self.mtime == e.mtime && self.mtime_nsec == e.mtime_nsec
            && self.ctime == e.ctime && self.ctime_nsec == e.ctime_nsec
    }
    fn file_matches(&self, e: &PublicFileExpectation) -> bool {
        self.regular && !self.directory && self.dev == e.dev && self.ino == e.ino
            && self.uid == e.uid && self.mode == e.mode && self.nlink == e.nlink
            && self.bytes == e.bytes && self.mtime == e.mtime && self.mtime_nsec == e.mtime_nsec
            && self.ctime == e.ctime && self.ctime_nsec == e.ctime_nsec
    }
}
fn facts(file: &File) -> Result<Facts, RoleMetadataError> {
    Ok(Facts::of(file.metadata().map_err(|_| RoleMetadataError::Metadata)?))
}
// Deliberately private: future authenticated admission must dominate any caller.
// No body API is implemented. Keeping these Files never exposes a reader.
struct HeldRoleMetadata { directory: File, file: File, ancestors: Vec<(u64, u64)> }
fn directory(e: &PublicDirectoryExpectation) -> Result<(File, Vec<(u64, u64)>), RoleMetadataError> {
    e.validate()?;
    let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let mut at = File::from(open("/", flags, Mode::empty()).map_err(|_| RoleMetadataError::Metadata)?);
    let root = facts(&at)?;
    let mut ancestors = vec![(root.dev, root.ino)];
    for component in Path::new(&e.path).components() { match component {
        Component::RootDir => {},
        Component::Normal(name) => {
            at = File::from(openat(&at, name, flags, Mode::empty()).map_err(|_| RoleMetadataError::Metadata)?);
            let f = facts(&at)?; ancestors.push((f.dev, f.ino));
        },
        _ => return Err(RoleMetadataError::Expectation),
    }}
    if !facts(&at)?.directory_matches(e) { return Err(RoleMetadataError::Metadata); }
    Ok((at, ancestors))
}
fn role(at: &File, e: &PublicFileExpectation, kind: WorkerRole) -> Result<File, RoleMetadataError> {
    e.validate(kind)?;
    // NONBLOCK avoids an unexpected FIFO blocking before its kind is refused.
    let flags = OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK;
    let file = File::from(openat(at, e.basename.as_str(), flags, Mode::empty())
        .map_err(|_| RoleMetadataError::Metadata)?);
    if !facts(&file)?.file_matches(e) { return Err(RoleMetadataError::Metadata); }
    Ok(file)
}
fn hold_metadata(e: &PublicDirectoryExpectation, f: &PublicFileExpectation, kind: WorkerRole)
    -> Result<HeldRoleMetadata, RoleMetadataError>
{
    e.validate()?; f.validate(kind)?; // Both policies refuse BEFORE filesystem IO.
    let (directory, ancestors) = directory(e)?;
    let file = role(&directory, f, kind)?;
    let held = HeldRoleMetadata { directory, file, ancestors };
    stable_metadata(&held, e, f, kind)?;
    Ok(held)
}
fn same_ancestors(before: &[(u64, u64)], after: &[(u64, u64)]) -> bool { before == after }
fn stable_metadata(held: &HeldRoleMetadata, e: &PublicDirectoryExpectation,
    f: &PublicFileExpectation, kind: WorkerRole) -> Result<(), RoleMetadataError>
{
    e.validate()?; f.validate(kind)?;
    if !facts(&held.directory)?.directory_matches(e) || !facts(&held.file)?.file_matches(f) {
        return Err(RoleMetadataError::Metadata);
    }
    let (at, ancestors) = directory(e)?;
    // Pin every traversed ancestor dev/ino, not just the leaf directory: refuse
    // parent replacement even when a leaf was moved under the replacement.
    if !same_ancestors(&held.ancestors, &ancestors) { return Err(RoleMetadataError::PathBinding); }
    let reopened = role(&at, f, kind)?;
    if !facts(&reopened)?.file_matches(f) { return Err(RoleMetadataError::PathBinding); }
    Ok(())
}

#[cfg(test)] mod tests {
    use super::*;
    fn directory_fixture() -> PublicDirectoryExpectation { PublicDirectoryExpectation {
        path: "/declared-nonsecret-not-created/worker".into(), dev: 1, ino: 2, uid: 1000,
        mode: 0o700, nlink: 2, bytes: 64, mtime: 3, mtime_nsec: 4, ctime: 5, ctime_nsec: 6,
    }}
    fn file_fixture() -> PublicFileExpectation { PublicFileExpectation {
        basename: SEED_BASENAME.into(), dev: 1, ino: 7, uid: 1000, mode: 0o600,
        nlink: 1, bytes: 32, mtime: 3, mtime_nsec: 4, ctime: 5, ctime_nsec: 6,
    }}
    fn facts_fixture() -> Facts { Facts { regular: true, directory: false, dev: 1,
        ino: 7, uid: 1000, mode: 0o600, nlink: 1, bytes: 32,
        mtime: 3, mtime_nsec: 4, ctime: 5, ctime_nsec: 6,
    }}
    #[test] fn exact_distinct_roles_and_bad_basename_refusals() {
        let mut f = file_fixture(); assert!(f.validate(WorkerRole::Seed).is_ok());
        assert!(f.validate(WorkerRole::Opening).is_err());
        f.basename = OPENING_BASENAME.into(); assert!(f.validate(WorkerRole::Opening).is_ok());
        for name in ["../seed", "seed/x", "", "producer-private-opening.fr32", ".", ".."] {
            f.basename = name.into(); assert!(f.validate(WorkerRole::Seed).is_err());
        }
    }
    #[test] fn canonical_absolute_directory_only() {
        let mut d = directory_fixture(); assert!(d.validate().is_ok());
        for p in ["/", "relative", "/a/../b", "/a/./b", "/a//b", "/a/", "/a\0b"] {
            d.path = p.into(); assert!(d.validate().is_err());
        }
    }
    #[test] fn exact_regular_file_metadata_no_link_or_fifo() {
        let e = file_fixture(); assert!(facts_fixture().file_matches(&e));
        for field in 0..12 {
            let mut f = facts_fixture(); match field {
                0 => f.regular = false, 1 => f.directory = true, 2 => f.dev += 1,
                3 => f.ino += 1, 4 => f.uid = 0, 5 => f.mode = 0o644,
                6 => f.nlink = 2, 7 => f.bytes = 33, 8 => f.mtime += 1,
                9 => f.mtime_nsec += 1, 10 => f.ctime += 1, _ => f.ctime_nsec += 1,
            }; assert!(!f.file_matches(&e));
        }
    }
    #[test] fn directory_all_facts_and_parent_identity_are_bound() {
        let d = directory_fixture(); let mut f = facts_fixture(); f.regular = false;
        f.directory = true; f.ino = 2; f.mode = 0o700; f.nlink = 2; f.bytes = 64;
        assert!(f.directory_matches(&d)); f.ino += 1; assert!(!f.directory_matches(&d));
        // Pure public ancestor vectors; no directory or role is opened.
        let held = [(1u64, 2u64), (1, 3)];
        assert!(same_ancestors(&held, &held));
        assert!(!same_ancestors(&held, &[(1, 9), (1, 3)]));
        assert!(!same_ancestors(&held, &[(1, 3)]));
    }
    #[test] fn metadata_policy_rejects_bad_owner_modes_links_lengths_and_nanos() {
        for field in 0..7 {
            let mut f = file_fixture(); match field {
                0 => f.uid = 0, 1 => f.mode = 0o400, 2 => f.nlink = 2,
                3 => f.bytes = 31, 4 => f.ino = 0, 5 => f.mtime_nsec = -1,
                _ => f.ctime_nsec = 1_000_000_000,
            }; assert!(f.validate(WorkerRole::Seed).is_err());
        }
    }
    #[test] fn duplicate_unknown_fields_refuse_public_metadata_wire() {
        let f = file_fixture(); let wire = serde_json::to_string(&f).unwrap();
        assert!(serde_json::from_str::<PublicFileExpectation>(&wire).unwrap() == f);
        for suffix in [",\"uid\":1000}", ",\"unbound\":true}"] {
            let bad = format!("{}{}", &wire[..wire.len()-1], suffix);
            assert!(serde_json::from_str::<PublicFileExpectation>(&bad).is_err());
        }
    }
}

// Authenticated operational linkage only; Files/body buffers stay private in
// this child module. Public metadata schemas alone never grant these operations.
#[path = "worker_execution.rs"]
mod execution;
pub(crate) fn execute_authenticated(auth: super::worker_admission::AuthenticatedGo)
    -> Result<(), ()>
{
    execution::execute(auth).map_err(|_| ())
}

// Distinct authenticated READ capability; it cannot substitute for generation.
pub(crate) fn execute_authenticated_read(auth: super::read_worker_admission::AuthenticatedReadGo)
    -> Result<(), ()>
{ execution::execute_read(auth).map_err(|_| ()) }

// Concrete role bundle has no public constructor or private-frame accessor.
pub(crate) use execution::BoundProofRoles;
pub(crate) fn execute_authenticated_proof(auth:super::proof_worker_admission::AuthenticatedProofGo)
    ->Result<(),()>{execution::execute_proof(auth).map_err(|_|())}

pub(crate) fn execute_authenticated_public_verify(auth:super::public_verify_admission::AuthenticatedVerifyGo)
    ->Result<(),()>{execution::execute_public_verify(auth).map_err(|_|())}

pub(crate)fn execute_authenticated_genuine_parity(auth:super::genuine_parity_admission::AuthenticatedParityGo)
    ->Result<(),()>{execution::execute_genuine_parity(auth).map_err(|_|())}

// This new real-GPG capability is deliberately not convertible from old grants.
pub(crate)use execution::BoundReuseRoles;
pub(crate)fn execute_authenticated_genuine_reuse(auth:super::genuine_reuse_admission::AuthenticatedReuseGo)
    ->Result<(),()>{execution::execute_genuine_reuse(auth).map_err(|_|())}

pub(crate)use execution::{BoundFundedReuseRoles,BoundFundedDustRoles};
pub(crate)fn execute_authenticated_funded(auth:super::funded_admission::AuthenticatedFundedGo)
 ->Result<(),()>{execution::execute_funded(auth).map_err(|_|())}
