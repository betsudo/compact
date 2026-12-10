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

//! Expansion-provider boundary for compiler-owned import scopes.

use proc_macro2::{Ident, TokenStream, TokenTree};
use syn::visit_mut::{self, VisitMut};

use super::{Scope, name};

pub(super) fn is_closed(file: &mut syn::File) -> bool {
    let mut providers = WholeFileProviders::default();
    providers.visit_file_mut(file);
    !providers.risky
}

// This guard reuses the bounded scope policy for expansion providers, but
// deliberately descends every module (including function-local modules). It is
// not name resolution: unknown providers retain the whole file unchanged.
#[derive(Default)]
struct WholeFileProviders {
    risky: bool,
    expression_depth: usize,
}

// Presentation is optional. Deep syntax stays qualified before the provider,
// scope and rewrite visitors can compound the renderer's default-worker stack.
const MAX_EXPRESSION_DEPTH: usize = 16;

// Only these two exact lists are emitted for ordinary named source structs
// and unit enums. The project derives were audited to emit trait impls only.
// This exemption belongs to the provider preflight, not Scope: source-owned
// type modules and unfamiliar derives remain opaque to import rewriting.
fn exact_generated_type_derives(attr: &syn::Attribute) -> bool {
    if !attr.path().is_ident("derive") {
        return false;
    }
    let Ok(paths) = attr.parse_args_with(
        syn::punctuated::Punctuated::<syn::Path, syn::Token![,]>::parse_terminated,
    ) else {
        return false;
    };
    const STRUCT: [&str; 8] = [
        "core::clone::Clone",
        "core::fmt::Debug",
        "core::default::Default",
        "core::cmp::PartialEq",
        "core::cmp::Eq",
        "midnight_compact_runtime::CompactCellValue",
        "midnight_compact_runtime::CompactStructRepr",
        "midnight_compact_runtime::CompactHashInput",
    ];
    const ENUM: [&str; 8] = [
        "core::clone::Clone",
        "core::marker::Copy",
        "core::fmt::Debug",
        "core::cmp::PartialEq",
        "core::cmp::Eq",
        "midnight_compact_runtime::CompactCellValue",
        "midnight_compact_runtime::CompactEnum",
        "midnight_compact_runtime::CompactHashInput",
    ];
    [STRUCT, ENUM].iter().any(|expected| {
        paths.len() == expected.len()
            && paths.iter().zip(expected).all(|(path, expected)| {
                let expected = expected.split("::").collect::<Vec<_>>();
                path.leading_colon.is_some()
                    && path.segments.len() == expected.len()
                    && path.segments.iter().zip(expected).all(|(part, expected)| {
                        part.ident.to_string() == expected
                            && matches!(part.arguments, syn::PathArguments::None)
                    })
            })
    })
}

fn provider_root(ident: &Ident) -> bool {
    // Project output also invokes the standard ::std::vec! macro. Do not trust
    // any of these absolute provider paths after a visible alias/rebinding.
    matches!(
        name(ident).as_str(),
        "core" | "std" | "midnight_compact_runtime"
    )
}

fn imports_provider_root(tree: &syn::UseTree, parent: Option<&Ident>) -> bool {
    match tree {
        syn::UseTree::Path(path) => imports_provider_root(&path.tree, Some(&path.ident)),
        syn::UseTree::Name(item) if item.ident == "self" => parent.is_some_and(provider_root),
        syn::UseTree::Name(item) => provider_root(&item.ident),
        syn::UseTree::Rename(item) => provider_root(&item.rename),
        syn::UseTree::Group(group) => group
            .items
            .iter()
            .any(|tree| imports_provider_root(tree, parent)),
        // The existing expansion-risk classification independently blocks globs.
        syn::UseTree::Glob(_) => true,
    }
}

// A known outer expression macro can contain an unknown nested provider in its
// opaque tokens. Inspect groups without expanding or rewriting them. Rejecting
// every nested !/# also conservatively covers unary operators and attributes.
fn contains_nested_provider(tokens: TokenStream) -> bool {
    tokens.into_iter().any(|token| match token {
        TokenTree::Punct(punct) => matches!(punct.as_char(), '!' | '#'),
        TokenTree::Group(group) => contains_nested_provider(group.stream()),
        _ => false,
    })
}

impl VisitMut for WholeFileProviders {
    fn visit_expr_mut(&mut self, expression: &mut syn::Expr) {
        if self.risky {
            return;
        }
        if self.expression_depth >= MAX_EXPRESSION_DEPTH {
            self.risky = true;
            return;
        }
        self.expression_depth += 1;
        visit_mut::visit_expr_mut(self, expression);
        self.expression_depth -= 1;
    }

    fn visit_item_mut(&mut self, item: &mut syn::Item) {
        // Item-position macros may define/export names even when the invocation
        // has a spelling otherwise recognized as a standard expression macro.
        self.risky |= matches!(item, syn::Item::Macro(_) | syn::Item::Verbatim(_));
        self.risky |= match &*item {
            syn::Item::ExternCrate(item) => provider_root(
                item.rename
                    .as_ref()
                    .map_or(&item.ident, |(_, rename)| rename),
            ),
            syn::Item::Mod(item) => provider_root(&item.ident),
            _ => false,
        };
        visit_mut::visit_item_mut(self, item);
    }

    fn visit_item_use_mut(&mut self, item: &mut syn::ItemUse) {
        let mut scope = Scope::new(false, false);
        scope.use_bindings(&item.tree, None);
        self.risky |= scope.expansion_risk || imports_provider_root(&item.tree, None);
        visit_mut::visit_item_use_mut(self, item);
    }

    fn visit_attribute_mut(&mut self, attr: &mut syn::Attribute) {
        if exact_generated_type_derives(attr) {
            return;
        }
        let mut scope = Scope::new(false, false);
        scope.visit_attribute_mut(attr);
        self.risky |= scope.expansion_risk;
    }

    fn visit_macro_mut(&mut self, invocation: &mut syn::Macro) {
        let mut scope = Scope::new(false, false);
        scope.visit_macro_mut(invocation);
        self.risky |= scope.expansion_risk || contains_nested_provider(invocation.tokens.clone());
    }
}
