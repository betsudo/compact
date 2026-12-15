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

//! One pinned upstream case; installation uses explicitly acquired official 0.36 bytes.
#![cfg(unix)]

mod common;

use common::{ArchiveFixture, get_version, load_and_replace};
use pretty_assertions::assert_eq;
use std::cell::RefCell;
use std::collections::HashMap;
use std::fs;
use std::path::Path;

const LATEST_COMPACTC_VERSION: &str = "0.36.0";

struct IncompleteTransport {
    fixture: ArchiveFixture,
    directory: String,
    calls: usize,
}

thread_local! {
    static TRANSPORT: RefCell<Option<IncompleteTransport>> = const { RefCell::new(None) };
}

// Same signature as the pinned helper; original function below is verbatim.
// Only this case's two explicit-directory commands are admitted.
fn run_command(
    args: &[&str],
    env: Option<HashMap<String, String>>,
    expected_stdout: Option<&str>,
    expected_stderr: Option<&str>,
    replacements: &[(&str, &str)],
    expected_exit_code: Option<i32>,
) {
    assert!(
        env.is_none(),
        "original case has no caller environment override"
    );
    assert_eq!(args.len(), 4);
    assert_eq!(args[0], "--directory");
    assert_eq!(&args[2..], &["update", LATEST_COMPACTC_VERSION]);
    assert!(Path::new(args[1]).is_absolute());
    TRANSPORT.with(|slot| {
        let mut slot = slot.borrow_mut();
        if slot.is_none() {
            let cache = std::env::var_os("COMPACT_TEST_ARCHIVE_CACHE_036")
                .expect("explicitly acquire/verify official 0.36 archives first");
            let manifest = Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("tests/fixtures/compiler-archives-0.36.0.json");
            *slot = Some(IncompleteTransport {
                fixture: ArchiveFixture::from_cache_with_manifest(Path::new(&cache), &manifest)
                    .expect("official 0.36 archive validation failed"),
                directory: args[1].to_owned(),
                calls: 0,
            });
        }
        let state = slot.as_mut().unwrap();
        assert_eq!(args[1], state.directory);
        assert!(state.calls < 2, "unexpected extra original command");
        let output = state.fixture.run_isolated(args);
        let stdout = expected_stdout
            .map(|p| load_and_replace(p, replacements))
            .unwrap_or_default();
        let stderr = expected_stderr
            .map(|p| load_and_replace(p, replacements))
            .unwrap_or_default();
        // Preserve the pinned helper's comparison/default-exit semantics exactly.
        assert_eq!(
            String::from_utf8_lossy(&output.stdout).trim(),
            stdout.trim()
        );
        assert_eq!(
            String::from_utf8_lossy(&output.stderr).trim(),
            stderr.trim()
        );
        assert_eq!(output.status.code(), Some(expected_exit_code.unwrap_or(0)));
        state.calls += 1;
        assert_eq!(
            state.fixture.downloads(),
            1,
            "retry must reuse the genuine surviving ZIP"
        );
        if state.calls == 2 {
            // Both children have exited, and refusal/cache checks passed.
            slot.take();
        }
    });
}

#[test]
fn test_compact_update_repairs_incomplete_installation() {
    let temp_dir = tempfile::tempdir().unwrap();
    let temp_path = temp_dir.path();
    let directory = format!("{}", temp_path.display());

    run_command(
        &["--directory", &directory, "update", LATEST_COMPACTC_VERSION],
        None,
        Some("./output/update/std_update_other.txt"),
        None,
        &[
            ("[COMPACTC_VERSION]", LATEST_COMPACTC_VERSION),
            ("[SYSTEM_VERSION]", get_version()),
        ],
        None,
    );

    // Reproduce what a failed extraction leaves behind: the downloaded archive
    // and nothing else.
    let artifact_dir = temp_path
        .join("versions")
        .join(LATEST_COMPACTC_VERSION)
        .join(get_version());

    for entry in fs::read_dir(&artifact_dir).unwrap() {
        let path = entry.unwrap().path();

        if path.file_name().unwrap() == "artifact.zip" {
            continue;
        }

        if path.is_dir() {
            fs::remove_dir_all(&path).unwrap();
        } else {
            fs::remove_file(&path).unwrap();
        }
    }

    fs::remove_file(temp_path.join("bin").join("compactc")).unwrap();

    assert!(
        artifact_dir.join("artifact.zip").is_file(),
        "the archive should survive a failed extraction"
    );
    assert!(
        !artifact_dir.join("compactc").exists(),
        "a failed extraction leaves no compiler behind"
    );

    run_command(
        &["--directory", &directory, "update", LATEST_COMPACTC_VERSION],
        None,
        Some("./output/update/std_reinstall_incomplete.txt"),
        None,
        &[
            ("[COMPACTC_VERSION]", LATEST_COMPACTC_VERSION),
            ("[SYSTEM_VERSION]", get_version()),
        ],
        None,
    );

    assert!(
        artifact_dir.join("compactc").is_file(),
        "the retry should have re-extracted the compiler"
    );

    // `is_file' follows the link, so this also rules out a dangling symlink.
    assert!(
        temp_path.join("bin").join("compactc").is_file(),
        "the default compiler symlink should resolve to a real file"
    );
}
// End of the byte-preserved pinned original case.
