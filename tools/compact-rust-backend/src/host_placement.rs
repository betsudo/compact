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

//! Explicit placement of generated source in a multi-contract test host.
//! Keep the original text; the lexer supplies insertion positions only.
use proc_macro2::{Spacing, TokenStream, TokenTree};

pub fn place_generated_source_in_module(source: &str, namespace: &str) -> Result<String, String> {
    // Same single ASCII module-name shape as fixture_inventory; additionally
    // reject spellings which cannot be an ordinary Rust 2024 module name.
    let mut chars = namespace.bytes();
    let first = chars.next().ok_or("empty host namespace")?;
    if !(first.is_ascii_alphabetic() || first == b'_')
        || !chars.all(|c| c.is_ascii_alphanumeric() || c == b'_')
        || namespace == "gen"
        || syn::parse_str::<syn::Ident>(namespace).is_err()
    {
        return Err("invalid host module identifier".into());
    }
    let tokens: TokenStream = source
        .parse()
        .map_err(|e| format!("generated Rust tokens: {e}"))?;
    let mut insertions = Vec::new();
    let mut pending = vec![tokens];
    while let Some(stream) = pending.pop() {
        let tokens: Vec<_> = stream.into_iter().collect();
        for (index, token) in tokens.iter().enumerate() {
            if let TokenTree::Group(group) = token {
                pending.push(group.stream());
            }
            let TokenTree::Ident(ident) = token else {
                continue;
            };
            if ident != "crate"
                // $crate retains its macro-definition crate identity; a
                // lifetime token is not a crate-path root either.
                || index.checked_sub(1).is_some_and(|p| {
                    matches!(&tokens[p], TokenTree::Punct(c) if c.as_char() == '$'
                        || (c.as_char() == '\'' && c.spacing() == Spacing::Joint))
                })
                || !matches!(tokens.get(index + 1), Some(TokenTree::Punct(c))
                    if c.as_char() == ':' && c.spacing() == Spacing::Joint)
                || !matches!(tokens.get(index + 2), Some(TokenTree::Punct(c)) if c.as_char() == ':')
            {
                continue;
            }
            let span = ident.span().byte_range();
            if source.get(span.clone()) != Some("crate") {
                return Err("crate token does not have an exact source span".into());
            }
            insertions.push(span.end);
        }
    }
    insertions.sort_unstable();
    insertions.dedup();
    let mut placed = String::with_capacity(source.len() + insertions.len() * (namespace.len() + 2));
    let mut previous = 0;
    for position in insertions {
        placed.push_str(&source[previous..position]);
        placed.push_str("::");
        placed.push_str(namespace);
        previous = position;
    }
    placed.push_str(&source[previous..]);
    Ok(placed)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn complete_text_matches_independently_written_expected_source() {
        let original = include_str!("../tests/fixtures/host-placement-input.rs");
        let expected = include_str!("../tests/fixtures/host-placement-expected.rs");
        assert_eq!(
            place_generated_source_in_module(original, "nested").unwrap(),
            expected
        );
        for bad in [
            "",
            "nested::other",
            "type",
            "_",
            "gen",
            "é",
            "nested;mod hacked{}",
        ] {
            assert!(
                place_generated_source_in_module(original, bad).is_err(),
                "{bad}"
            );
        }
        // Python-only C0 separators must not turn into accepted Rust trivia.
        for control in ['\u{001c}', '\u{001d}', '\u{001e}', '\u{001f}'] {
            let input = format!("opaque! {{ crate{control}::Thing }}");
            assert!(place_generated_source_in_module(&input, "nested").is_err());
        }
    }

    #[test]
    fn actual_checked_native_leaf_keeps_the_independent_seven_byte_value() {
        use crate::pure_native::leaf::NativeLeafSink;
        use crate::pure_semantics::sink::{CheckedLeaf, LeafSink};
        use quote::ToTokens;
        let numeric = [99_u8, 114, 97, 116, 101, 58, 58];
        let expression = NativeLeafSink::new().leaf(CheckedLeaf::Bytes(&numeric));
        let original = format!(
            "fn value() -> crate::runtime::FixedBytes<7> {{ {} }}",
            expression.to_token_stream()
        );
        let placed = place_generated_source_in_module(&original, "nested").unwrap();
        let mut pending = vec![placed.parse::<TokenStream>().unwrap()];
        let mut values = Vec::new();
        while let Some(tokens) = pending.pop() {
            for token in tokens {
                match token {
                    TokenTree::Group(group) => pending.push(group.stream()),
                    TokenTree::Literal(literal) => {
                        if let Ok(bytes) = syn::parse_str::<syn::LitByteStr>(&literal.to_string()) {
                            values.push(bytes.value());
                        }
                    }
                    _ => {}
                }
            }
        }
        assert_eq!(values, vec![numeric.to_vec()]);
        assert!(placed.contains("crate::nested::runtime::FixedBytes<7>"));
    }
}
