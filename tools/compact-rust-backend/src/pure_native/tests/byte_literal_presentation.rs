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

//! The one intentional byte-literal presentation successor of the frozen oracle.
//! Only current successful views are translated; raw observations, retained
//! implementations, errors, types and all other syntax stay authoritative.
use super::{RenderError, Type};
use proc_macro2::Span;
use quote::{ToTokens, quote};
use syn::visit_mut::{self, VisitMut};

type Observation = Result<(String, String, Type), RenderError>;

pub(super) fn assert_matches_old(current: &Observation, retained: &Observation, label: &str) {
    let current = current.as_ref().map(|(expression, statements, ty)| {
        (expression_view(expression), statements_view(statements), ty)
    });
    let retained = retained
        .as_ref()
        .map(|(expression, statements, ty)| (expression.clone(), statements.clone(), ty));
    assert_eq!(current, retained, "{label}");
}

fn expression_view(tokens: &str) -> String {
    let mut expression: syn::Expr = syn::parse_str(tokens).expect("current expression syntax");
    let mut presentation = ByteLiteralPresentation::default();
    presentation.visit_expr_mut(&mut expression);
    if presentation.changed {
        expression.to_token_stream().to_string()
    } else {
        tokens.to_owned()
    }
}

fn statements_view(tokens: &str) -> String {
    let mut block: syn::Block =
        syn::parse_str(&format!("{{ {tokens} }}")).expect("current statement syntax");
    let mut presentation = ByteLiteralPresentation::default();
    presentation.visit_block_mut(&mut block);
    if presentation.changed {
        let statements = &block.stmts;
        quote!(#(#statements)*).to_string()
    } else {
        tokens.to_owned()
    }
}

#[derive(Default)]
struct ByteLiteralPresentation {
    changed: bool,
}

impl VisitMut for ByteLiteralPresentation {
    fn visit_expr_mut(&mut self, expression: &mut syn::Expr) {
        visit_mut::visit_expr_mut(self, expression);
        let syn::Expr::Call(call) = expression else {
            return;
        };
        if !call.attrs.is_empty() || call.args.len() != 1 {
            return;
        }
        let syn::Expr::Path(function) = call.func.as_ref() else {
            return;
        };
        if !function.attrs.is_empty()
            || function.qself.is_some()
            || function.to_token_stream().to_string()
                != quote!(runtime::FixedBytes::new).to_string()
        {
            return;
        }
        let syn::Expr::Unary(dereference) = &call.args[0] else {
            return;
        };
        if !dereference.attrs.is_empty() || !matches!(dereference.op, syn::UnOp::Deref(_)) {
            return;
        }
        let syn::Expr::Lit(literal) = dereference.expr.as_ref() else {
            return;
        };
        if !literal.attrs.is_empty() {
            return;
        }
        let syn::Lit::ByteStr(bytes) = &literal.lit else {
            return;
        };
        let bytes = bytes
            .value()
            .iter()
            .map(|byte| syn::LitInt::new(&format!("{byte}u8"), Span::call_site()))
            .collect::<Vec<_>>();
        call.args[0] = syn::parse_quote!([#(#bytes),*]);
        self.changed = true;
    }
}

fn tokens(expression: syn::Expr) -> String {
    expression.to_token_stream().to_string()
}

#[test]
fn byte_presentation_translates_only_the_exact_constructor_shape() {
    for (current, retained) in [
        (
            syn::parse_quote!(runtime::FixedBytes::new(*b"")),
            syn::parse_quote!(runtime::FixedBytes::new([])),
        ),
        (
            syn::parse_quote!(runtime::FixedBytes::new(*b"a\0\n\"\\\xC3\x84\xFF\0")),
            syn::parse_quote!(runtime::FixedBytes::new([
                97u8, 0u8, 10u8, 34u8, 92u8, 195u8, 132u8, 255u8, 0u8
            ])),
        ),
    ] {
        assert_eq!(expression_view(&tokens(current)), tokens(retained));
    }
    for unchanged in [
        syn::parse_quote!(other::FixedBytes::new(*b"a")),
        syn::parse_quote!(runtime::OtherBytes::new(*b"a")),
        syn::parse_quote!(runtime::FixedBytes::other(*b"a")),
        syn::parse_quote!(::runtime::FixedBytes::new(*b"a")),
        syn::parse_quote!(runtime::FixedBytes::<1>::new(*b"a")),
        syn::parse_quote!(runtime::FixedBytes::new::<1>(*b"a")),
        syn::parse_quote!(runtime::FixedBytes::new(*b"a", extra())),
        syn::parse_quote!(runtime::FixedBytes::new(b"a")),
        syn::parse_quote!(runtime::FixedBytes::new(*"a")),
        syn::parse_quote!(runtime::FixedBytes::new(*supplied_bytes())),
        syn::parse_quote!(runtime::FixedBytes::new([97u8])),
        syn::parse_quote!((runtime::FixedBytes::new)(*b"a")),
        syn::parse_quote!(
            #[allow(unused)]
            runtime::FixedBytes::new(*b"a")
        ),
        syn::parse_quote!(runtime::FixedBytes::new(
            #[allow(unused)]
            *b"a"
        )),
        syn::parse_quote!(runtime::FixedBytes::new(
            *(#[allow(unused)]
            b"a")
        )),
    ] {
        let unchanged = tokens(unchanged);
        assert_eq!(expression_view(&unchanged), unchanged);
    }
}

#[test]
fn byte_presentation_preserves_nested_effect_order_and_every_byte() {
    let current = tokens(syn::parse_quote!({
        before()?;
        let value = runtime::FixedBytes::new(*b"a\0");
        after(value)?;
        runtime::FixedBytes::new(*b"\xFF")
    }));
    let retained = tokens(syn::parse_quote!({
        before()?;
        let value = runtime::FixedBytes::new([97u8, 0u8]);
        after(value)?;
        runtime::FixedBytes::new([255u8])
    }));
    assert_eq!(expression_view(&current), retained);
    for changed in [
        current.replace("before", "changed"),
        current.replace("after (value)", "after (other)"),
        tokens(syn::parse_quote!({
            let value = runtime::FixedBytes::new(*b"a\0");
            before()?;
            after(value)?;
            runtime::FixedBytes::new(*b"\xFF")
        })),
    ] {
        assert_ne!(changed, current);
        assert_ne!(expression_view(&changed), retained);
    }
    let expected = tokens(syn::parse_quote!(runtime::FixedBytes::new([97u8, 0u8])));
    for changed in [
        syn::parse_quote!(runtime::FixedBytes::new(*b"b\0")),
        syn::parse_quote!(runtime::FixedBytes::new(*b"a")),
        syn::parse_quote!(runtime::FixedBytes::new(*b"\0a")),
    ] {
        assert_ne!(expression_view(&tokens(changed)), expected);
    }
    let statements = quote! {
        before()?;
        let value = runtime::FixedBytes::new(*b"a\0");
        after(value)?;
    }
    .to_string();
    let expected = quote! {
        before()?;
        let value = runtime::FixedBytes::new([97u8, 0u8]);
        after(value)?;
    }
    .to_string();
    assert_eq!(statements_view(&statements), expected);
}

#[test]
fn byte_presentation_comparison_keeps_full_types_and_refusals() {
    let current = Ok((
        tokens(syn::parse_quote!(runtime::FixedBytes::new(*b"a\0"))),
        String::new(),
        Type::Bytes { length: 2 },
    ));
    let retained = Ok((
        tokens(syn::parse_quote!(runtime::FixedBytes::new([97u8, 0u8]))),
        String::new(),
        Type::Bytes { length: 2 },
    ));
    assert_matches_old(&current, &retained, "same exact bytes and type");
    let different_type = Ok((
        tokens(syn::parse_quote!(runtime::FixedBytes::new([97u8, 0u8]))),
        String::new(),
        Type::Bytes { length: 1 },
    ));
    assert!(
        std::panic::catch_unwind(|| {
            assert_matches_old(&current, &different_type, "changed type");
        })
        .is_err()
    );
    let missing = Err(RenderError::UnknownParameter("missing".into()));
    let other = Err(RenderError::UnknownParameter("other".into()));
    assert_matches_old(&missing, &missing, "same full refusal");
    assert!(
        std::panic::catch_unwind(|| {
            assert_matches_old(&missing, &other, "changed refusal payload");
        })
        .is_err()
    );
}
