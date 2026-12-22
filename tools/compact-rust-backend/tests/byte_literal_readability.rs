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
// Copyright (C) 2026 contributors to Minokawa Compact

//! Exact fixed-byte presentation through the public renderer and Rust compiler.
//! This language-level probe does not qualify SDK execution or proof behavior.

use compact_rust_backend::ir::{Contract, Expr, PureCircuit, SCHEMA_VERSION, Type};
use compact_rust_backend::{RenderError, render};
use quote::ToTokens;
use std::io::Write;
use std::process::{Command, Stdio};
use syn::visit_mut::{self, VisitMut};

fn cases() -> Vec<Vec<u8>> {
    let mut padded = b"no-args".to_vec();
    padded.resize(32, 0);
    vec![
        vec![],
        b"midnight-did-ctrl-sig:v1".to_vec(),
        padded,
        "\nÄ".as_bytes().to_vec(),
        "ÿ".as_bytes().to_vec(),
        vec![255],
        b"\"\\\r\n\t\x08\x0c\x0b".to_vec(),
        b"a\0b\0\0".to_vec(),
        vec![0; 32],
        (0..=255).collect(),
    ]
}

fn contract(cases: &[Vec<u8>]) -> Contract {
    Contract {
        schema_version: SCHEMA_VERSION,
        type_aliases: vec![],
        constructor: None,
        witnesses: vec![],
        ledger_fields: vec![],
        circuits: cases
            .iter()
            .enumerate()
            .map(|(index, bytes)| PureCircuit {
                source: None,
                internal: false,
                name: format!("bytes_{index}"),
                parameters: vec![],
                result: Type::Bytes {
                    length: bytes.len(),
                },
                body: Expr::BytesLiteral {
                    bytes: bytes.clone(),
                },
            })
            .collect(),
        stateful_circuits: vec![],
    }
}

#[derive(Default)]
struct FixedByteArguments(Vec<syn::Expr>);

impl VisitMut for FixedByteArguments {
    fn visit_expr_call_mut(&mut self, call: &mut syn::ExprCall) {
        if let syn::Expr::Path(path) = &*call.func
            && path.path.to_token_stream().to_string() == "runtime :: FixedBytes :: new"
        {
            assert_eq!(call.args.len(), 1);
            self.0.push(call.args[0].clone());
        }
        visit_mut::visit_expr_call_mut(self, call);
    }
}

#[test]
fn readable_byte_literals_preserve_exact_arrays_in_rust() {
    let expected = cases();
    let rendered = render(&contract(&expected)).unwrap();
    assert!(rendered.contains("b\"midnight-did-ctrl-sig:v1\""));
    assert!(rendered.contains("b\"no-args\\0"));
    let mut file = syn::parse_file(&rendered).unwrap();
    let mut arguments = FixedByteArguments::default();
    arguments.visit_file_mut(&mut file);
    assert_eq!(arguments.0.len(), expected.len());

    // Compile the actual emitted argument expressions as fixed Rust arrays.
    // Expectations use independent decimal arrays from the original IR inputs.
    let mut source = String::from("fn main() {\n");
    for (argument, bytes) in arguments.0.iter().zip(&expected) {
        let syn::Expr::Unary(deref) = argument else {
            panic!(
                "expected a dereferenced byte literal: {}",
                argument.to_token_stream()
            );
        };
        assert!(matches!(deref.op, syn::UnOp::Deref(_)));
        let syn::Expr::Lit(literal) = &*deref.expr else {
            panic!("unexpected fixed-byte argument");
        };
        let syn::Lit::ByteStr(literal) = &literal.lit else {
            panic!("expected a byte string");
        };
        assert_eq!(literal.value(), *bytes);
        source.push_str(&format!(
            "let actual: [u8; {}] = {}; assert_eq!(actual, {:?});\n",
            bytes.len(),
            argument.to_token_stream(),
            bytes,
        ));
    }
    source.push_str("}\n");
    let output = std::path::Path::new(env!("CARGO_TARGET_TMPDIR"))
        .join(format!("fixed-byte-literal-{}", std::process::id()));
    let mut compiler = Command::new(std::env::var_os("RUSTC").unwrap_or("rustc".into()))
        .args([
            "--edition=2024",
            "--crate-name=fixed_byte_literal_probe",
            "-",
        ])
        .arg("-o")
        .arg(&output)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    compiler
        .stdin
        .take()
        .unwrap()
        .write_all(source.as_bytes())
        .unwrap();
    let result = compiler.wait_with_output().unwrap();
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    let result = Command::new(&output).output().unwrap();
    std::fs::remove_file(output).unwrap();
    assert!(result.status.success(), "{result:?}");
}

#[test]
fn literal_presentation_preserves_declared_length_refusal() {
    let mut input = contract(&[vec![1, 2, 0]]);
    input.circuits[0].result = Type::Bytes { length: 2 };
    assert_eq!(
        render(&input),
        Err(RenderError::TypeMismatch {
            expected: Type::Bytes { length: 2 },
            actual: Type::Bytes { length: 3 },
        })
    );
}
