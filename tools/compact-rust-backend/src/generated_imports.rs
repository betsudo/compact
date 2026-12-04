// This file is part of Compact.
// Copyright (C) 2026 contributors to Minokawa Compact
// SPDX-License-Identifier: Apache-2.0

//! Test-only presentation prototype over compiler-owned module syntax.
//!
//! This module is not part of default rendering. Source and consumer validation
//! must precede any later integration with the final generated-file pipeline.
//!
//! Imports never admit a source name or change a carrier. On uncertain scopes,
//! collisions, conditional uses or unfamiliar paths, retain the original syntax.
//! Run after passes which recognize canonical type paths, notably signature lint
//! metadata. Macro expansions and the source-owned `types` module stay qualified.

use std::collections::{BTreeMap, BTreeSet};

use proc_macro2::{Ident, TokenStream, TokenTree};
use syn::ext::IdentExt;
use syn::visit_mut::{self, VisitMut};

/// Shorten repeated, unambiguous type paths inside generated modules only.
pub(crate) fn shorten(file: &mut syn::File) {
    if file.attrs.iter().any(|attr| !plain_attribute(attr)) {
        return;
    }
    let has_root_runtime = file.items.iter().any(runtime_alias);
    let mut root_names = Scope::new(false, false);
    for item in &mut file.items {
        root_names.visit_item_mut(item);
    }
    // Unknown root expansion can introduce invocation-site lookup into every
    // descendant. Clearing only runtime alias evidence would not protect source
    // type imports from capturing an inherited macro's unqualified types.
    if root_names.opaque {
        return;
    }
    let root_runtime = has_root_runtime;
    for item in &mut file.items {
        if let syn::Item::Mod(module) = item {
            module_scope(module, root_runtime);
        }
    }
}

fn module_scope(module: &mut syn::ItemMod, root_runtime: bool) {
    if module.ident.unraw() == "types" || module.attrs.iter().any(|attr| !plain_attribute(attr)) {
        return;
    }
    let Some((_, items)) = &mut module.content else {
        return;
    };
    let own_runtime = items.iter().any(runtime_alias);
    let mut scope = Scope::new(own_runtime, root_runtime);
    for item in &mut *items {
        scope.visit_item_mut(item);
    }
    if scope.opaque {
        return;
    }
    if !scope.has_nested_modules {
        let mut leaves = BTreeMap::<String, usize>::new();
        for candidate in scope.candidates.values() {
            *leaves.entry(name(&candidate.leaf)).or_default() += 1;
        }
        let selected = scope
            .candidates
            .into_iter()
            .filter(|(_, candidate)| {
                candidate.count >= 2
                    && leaves[&name(&candidate.leaf)] == 1
                    && !scope.occupied.contains(&name(&candidate.leaf))
            })
            .collect::<BTreeMap<_, _>>();
        let mut rewrite = Rewrite {
            selected: &selected,
            own_runtime,
            root_runtime,
        };
        for item in &mut *items {
            rewrite.visit_item_mut(item);
        }
        // Imports use the existing alias when present, keeping it used even if
        // shortening removed that module's final runtime type reference.
        let imports = selected.keys().map(|origin| {
            let path = origin.import_path(own_runtime);
            syn::parse_quote!(use #path;)
        });
        items.splice(0..0, imports);
    }
    // A plain non-leaf parent adds no imports and permits independent children.
    // Opaque parents returned above: inherited macros may resolve types at a
    // child's invocation site even when that child has its own runtime alias.
    for item in items {
        if let syn::Item::Mod(child) = item {
            module_scope(child, root_runtime);
        }
    }
}

fn name(ident: &Ident) -> String {
    ident.unraw().to_string()
}

fn runtime_alias(item: &syn::Item) -> bool {
    matches!(item, syn::Item::Use(item)
        if matches!(&item.tree, syn::UseTree::Rename(rename)
            if rename.ident == "midnight_compact_runtime" && rename.rename == "runtime"))
}

fn conditional(attrs: &[syn::Attribute]) -> bool {
    attrs.iter().any(|attr| attr.path().is_ident("cfg"))
}

fn plain_attribute(attr: &syn::Attribute) -> bool {
    ["allow", "warn", "deny", "forbid", "expect", "doc", "cfg"]
        .iter()
        .any(|allowed| attr.path().is_ident(allowed))
}

fn known_macro_name(name: &str) -> bool {
    matches!(
        name,
        "assert"
            | "assert_eq"
            | "assert_ne"
            | "debug_assert"
            | "debug_assert_eq"
            | "debug_assert_ne"
            | "vec"
            | "format"
            | "matches"
            | "include_str"
            | "include_bytes"
            | "panic"
            | "unreachable"
            | "todo"
            | "compile_error"
    )
}

fn witness_bridge(attr: &syn::Attribute) -> bool {
    let path = attr.path();
    let parts = path
        .segments
        .iter()
        .map(|part| name(&part.ident))
        .collect::<Vec<_>>();
    parts == ["runtime", "compact_witness_bridge"]
        || parts == ["midnight_compact_runtime", "compact_witness_bridge"]
}

#[derive(Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Origin {
    Runtime(Vec<String>),
    Source(String),
}

impl Origin {
    fn import_path(&self, own_runtime: bool) -> syn::Path {
        let text = match self {
            Self::Runtime(parts) => format!(
                "{}::{}",
                if own_runtime {
                    "self::runtime"
                } else {
                    "crate::runtime"
                },
                parts.join("::")
            ),
            Self::Source(ident) => format!("crate::types::{ident}"),
        };
        syn::parse_str(&text).expect("import consists of checked path identifiers")
    }
}

fn origin(path: &syn::TypePath, own_runtime: bool, root_runtime: bool) -> Option<Origin> {
    if path.qself.is_some() || path.path.leading_colon.is_some() {
        return None;
    }
    let parts = path.path.segments.iter().collect::<Vec<_>>();
    if parts.len() < 2
        || parts[..parts.len() - 1]
            .iter()
            .any(|part| !matches!(part.arguments, syn::PathArguments::None))
    {
        return None;
    }
    let names = parts
        .iter()
        .map(|part| name(&part.ident))
        .collect::<Vec<_>>();
    if names.len() == 3 && names[..2] == ["crate", "types"] {
        // A later Unicode naming policy may supply NFC-aware collision keys.
        // This bounded prototype retains those source paths without guessing.
        if !names[2].is_ascii() {
            return None;
        }
        // Keep the checked raw spelling when constructing a later use item.
        return Some(Origin::Source(parts[2].ident.to_string()));
    }
    let runtime = if own_runtime && names[0] == "runtime" {
        &names[1..]
    } else if root_runtime && names.len() >= 3 && names[..2] == ["crate", "runtime"] {
        &names[2..]
    } else {
        return None;
    };
    known_runtime_type(runtime).then(|| Origin::Runtime(runtime.to_vec()))
}

fn known_runtime_type(parts: &[String]) -> bool {
    match parts {
        [leaf] => matches!(
            leaf.as_str(),
            "Field"
                | "Fr"
                | "CompactError"
                | "BoundedUint"
                | "WideUint"
                | "FixedBytes"
                | "FixedVector"
                | "OpaqueString"
                | "OpaqueBytes"
                | "JubjubPoint"
                | "JubjubScalar"
                | "Secp256k1Base"
                | "Secp256k1Scalar"
                | "Secp256k1Point"
                | "Secp256r1Base"
                | "Secp256r1Scalar"
                | "Secp256r1Point"
                | "Curve25519Base"
                | "Curve25519Scalar"
                | "Curve25519Point"
        ),
        [module, leaf] => match module.as_str() {
            "context" => matches!(
                leaf.as_str(),
                "CircuitContext"
                    | "CircuitResult"
                    | "ConstructorContext"
                    | "ConstructorResult"
                    | "CircuitFrame"
                    | "WitnessContext"
                    | "WitnessReadMeter"
                    | "RunningCost"
            ),
            "recording" => matches!(
                leaf.as_str(),
                "RecordingFrame" | "RecordedCircuitResult" | "PublicTrace"
            ),
            "proof_data" => matches!(leaf.as_str(), "RecordedProofData" | "ProofDataError"),
            _ => false,
        },
        _ => false,
    }
}

struct Candidate {
    leaf: Ident,
    count: usize,
}

struct Scope {
    own_runtime: bool,
    root_runtime: bool,
    occupied: BTreeSet<String>,
    candidates: BTreeMap<Origin, Candidate>,
    opaque: bool,
    has_nested_modules: bool,
    collect_candidates: bool,
    conditional_depth: usize,
}

impl Scope {
    fn new(own_runtime: bool, root_runtime: bool) -> Self {
        Self {
            own_runtime,
            root_runtime,
            occupied: BTreeSet::new(),
            candidates: BTreeMap::new(),
            opaque: false,
            has_nested_modules: false,
            collect_candidates: true,
            conditional_depth: 0,
        }
    }

    fn reserve(&mut self, ident: &Ident) {
        let name = name(ident);
        // Rust resolves normalized Unicode identifiers. Without an explicit
        // normalization owner, preserve this scope rather than risk capture.
        self.opaque |= !name.is_ascii();
        self.occupied.insert(name);
    }

    fn reserve_binding(&mut self, ident: &Ident) {
        // A lexical `runtime` type parameter, type/module declaration or local
        // import can reinterpret runtime::Field as an associated/custom type.
        // The exact canonical runtime use is handled separately below.
        self.opaque |= matches!(name(ident).as_str(), "runtime" | "midnight_compact_runtime");
        self.reserve(ident);
    }

    fn reserve_import_binding(&mut self, ident: &Ident) {
        // A named import may bind a macro as well as a type or value. Spelling
        // alone cannot establish that vec!/assert!/etc. are the known builtins.
        self.opaque |= known_macro_name(&name(ident));
        self.reserve_binding(ident);
    }

    fn path_head(&mut self, path: &syn::Path) {
        if path.leading_colon.is_none()
            && let Some(first) = path.segments.first()
        {
            self.reserve(&first.ident);
        }
    }

    fn use_bindings(&mut self, tree: &syn::UseTree, parent: Option<&Ident>) {
        match tree {
            syn::UseTree::Path(path) => {
                if parent.is_none() {
                    self.reserve(&path.ident);
                }
                self.use_bindings(&path.tree, Some(&path.ident));
            }
            syn::UseTree::Name(item) if item.ident == "self" => {
                if let Some(parent) = parent {
                    self.reserve_import_binding(parent);
                }
            }
            syn::UseTree::Name(item) => self.reserve_import_binding(&item.ident),
            syn::UseTree::Rename(item) => {
                if parent.is_none() {
                    self.reserve(&item.ident);
                }
                self.reserve_import_binding(&item.rename);
            }
            syn::UseTree::Group(group) => {
                for tree in &group.items {
                    self.use_bindings(tree, parent);
                }
            }
            syn::UseTree::Glob(_) => self.opaque = true,
        }
    }

    fn macro_names(&mut self, tokens: TokenStream) {
        for token in tokens {
            match token {
                TokenTree::Ident(ident) => self.reserve(&ident),
                TokenTree::Group(group) => self.macro_names(group.stream()),
                _ => {}
            }
        }
    }
}

impl VisitMut for Scope {
    fn visit_item_mut(&mut self, item: &mut syn::Item) {
        if runtime_alias(item) {
            // Reserve both the binding and its relative source head without
            // mistaking this one known provider for a lexical shadow.
            self.occupied
                .extend(["runtime", "midnight_compact_runtime"].map(str::to_owned));
            let syn::Item::Use(item) = item else {
                unreachable!("checked runtime use")
            };
            for attr in &mut item.attrs {
                self.visit_attribute_mut(attr);
            }
            return;
        }
        let attrs = match item {
            syn::Item::Const(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::Enum(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::ExternCrate(item) => {
                self.reserve_binding(
                    item.rename
                        .as_ref()
                        .map_or(&item.ident, |(_, rename)| rename),
                );
                &item.attrs
            }
            syn::Item::Fn(item) => {
                self.reserve_binding(&item.sig.ident);
                &item.attrs
            }
            syn::Item::Mod(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::Static(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::Struct(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::Trait(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::TraitAlias(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::Type(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::Union(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::Item::Use(item) => {
                self.use_bindings(&item.tree, None);
                for attr in &mut item.attrs {
                    self.visit_attribute_mut(attr);
                }
                return;
            }
            syn::Item::Macro(_) | syn::Item::Verbatim(_) => {
                self.opaque = true;
                return;
            }
            syn::Item::Impl(item) => &item.attrs,
            syn::Item::ForeignMod(item) => &item.attrs,
            _ => {
                self.opaque = true;
                return;
            }
        };
        let conditional = conditional(attrs);
        let previous = self.collect_candidates;
        self.collect_candidates &= !conditional;
        self.conditional_depth += usize::from(conditional);
        visit_mut::visit_item_mut(self, item);
        self.conditional_depth -= usize::from(conditional);
        self.collect_candidates = previous;
    }

    fn visit_item_mod_mut(&mut self, module: &mut syn::ItemMod) {
        // A new parent import can flow through a child's `use super::*` and
        // capture that child's prelude names. Only closed leaf scopes qualify.
        // This also catches function-local modules, which have separate lookup.
        self.has_nested_modules = true;
        for attr in &mut module.attrs {
            self.visit_attribute_mut(attr);
        }
    }

    fn visit_impl_item_mut(&mut self, item: &mut syn::ImplItem) {
        let attrs = match item {
            syn::ImplItem::Const(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::ImplItem::Fn(item) => {
                self.reserve_binding(&item.sig.ident);
                &item.attrs
            }
            syn::ImplItem::Type(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            _ => {
                self.opaque = true;
                return;
            }
        };
        let conditional = conditional(attrs);
        let previous = self.collect_candidates;
        self.collect_candidates &= !conditional;
        self.conditional_depth += usize::from(conditional);
        visit_mut::visit_impl_item_mut(self, item);
        self.conditional_depth -= usize::from(conditional);
        self.collect_candidates = previous;
    }

    fn visit_trait_item_mut(&mut self, item: &mut syn::TraitItem) {
        let attrs = match item {
            syn::TraitItem::Const(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            syn::TraitItem::Fn(item) => {
                self.reserve_binding(&item.sig.ident);
                &item.attrs
            }
            syn::TraitItem::Type(item) => {
                self.reserve_binding(&item.ident);
                &item.attrs
            }
            _ => {
                self.opaque = true;
                return;
            }
        };
        let conditional = conditional(attrs);
        let previous = self.collect_candidates;
        self.collect_candidates &= !conditional;
        self.conditional_depth += usize::from(conditional);
        visit_mut::visit_trait_item_mut(self, item);
        self.conditional_depth -= usize::from(conditional);
        self.collect_candidates = previous;
    }

    fn visit_foreign_item_mut(&mut self, item: &mut syn::ForeignItem) {
        match item {
            syn::ForeignItem::Fn(item) => self.reserve_binding(&item.sig.ident),
            syn::ForeignItem::Static(item) => self.reserve_binding(&item.ident),
            syn::ForeignItem::Type(item) => self.reserve_binding(&item.ident),
            _ => self.opaque = true,
        }
        visit_mut::visit_foreign_item_mut(self, item);
    }

    fn visit_generic_param_mut(&mut self, parameter: &mut syn::GenericParam) {
        match parameter {
            syn::GenericParam::Type(parameter) => self.reserve_binding(&parameter.ident),
            syn::GenericParam::Const(parameter) => self.reserve_binding(&parameter.ident),
            syn::GenericParam::Lifetime(_) => {}
        }
        visit_mut::visit_generic_param_mut(self, parameter);
    }

    fn visit_pat_ident_mut(&mut self, pattern: &mut syn::PatIdent) {
        self.reserve_binding(&pattern.ident);
        visit_mut::visit_pat_ident_mut(self, pattern);
    }

    fn visit_variant_mut(&mut self, variant: &mut syn::Variant) {
        self.reserve_binding(&variant.ident);
        visit_mut::visit_variant_mut(self, variant);
    }

    fn visit_attribute_mut(&mut self, attr: &mut syn::Attribute) {
        if witness_bridge(attr) {
            // This project-owned attribute introduces TryWitnesses and a blanket
            // impl with W/Private. Its copied signatures must not capture imports.
            self.occupied
                .extend(["TryWitnesses", "W", "Private"].map(str::to_owned));
        } else if !plain_attribute(attr)
            || (attr.path().is_ident("cfg") && self.conditional_depth == 0)
        {
            self.opaque = true;
        }
    }

    fn visit_macro_mut(&mut self, invocation: &mut syn::Macro) {
        self.path_head(&invocation.path);
        if invocation
            .path
            .get_ident()
            .is_some_and(|ident| known_macro_name(&name(ident)))
        {
            // Tokens are never rewritten. Reserve their identifiers rather than
            // introducing an import that could capture an existing macro operand.
            self.macro_names(invocation.tokens.clone());
        } else {
            self.opaque = true;
        }
    }

    fn visit_type_path_mut(&mut self, path: &mut syn::TypePath) {
        let previous = self.collect_candidates;
        self.collect_candidates &= path.qself.is_none();
        if self.collect_candidates
            && let Some(origin) = origin(path, self.own_runtime, self.root_runtime)
        {
            let leaf = path
                .path
                .segments
                .last()
                .expect("candidate has a leaf")
                .ident
                .clone();
            self.candidates
                .entry(origin)
                .or_insert(Candidate { leaf, count: 0 })
                .count += 1;
        }
        visit_mut::visit_type_path_mut(self, path);
        self.collect_candidates = previous;
    }

    fn visit_expr_path_mut(&mut self, path: &mut syn::ExprPath) {
        let previous = self.collect_candidates;
        self.collect_candidates = false;
        visit_mut::visit_expr_path_mut(self, path);
        self.collect_candidates = previous;
    }

    fn visit_trait_bound_mut(&mut self, bound: &mut syn::TraitBound) {
        let previous = self.collect_candidates;
        self.collect_candidates = false;
        visit_mut::visit_trait_bound_mut(self, bound);
        self.collect_candidates = previous;
    }

    fn visit_path_mut(&mut self, path: &mut syn::Path) {
        self.path_head(path);
        visit_mut::visit_path_mut(self, path);
    }
}

struct Rewrite<'a> {
    selected: &'a BTreeMap<Origin, Candidate>,
    own_runtime: bool,
    root_runtime: bool,
}

impl VisitMut for Rewrite<'_> {
    fn visit_item_mut(&mut self, item: &mut syn::Item) {
        let attrs = match &*item {
            syn::Item::Fn(item) => &item.attrs,
            syn::Item::Const(item) => &item.attrs,
            syn::Item::Enum(item) => &item.attrs,
            syn::Item::Struct(item) => &item.attrs,
            syn::Item::Static(item) => &item.attrs,
            syn::Item::Trait(item) => &item.attrs,
            syn::Item::TraitAlias(item) => &item.attrs,
            syn::Item::Type(item) => &item.attrs,
            syn::Item::Union(item) => &item.attrs,
            syn::Item::Impl(item) => &item.attrs,
            syn::Item::ForeignMod(item) => &item.attrs,
            _ => return,
        };
        if !conditional(attrs) {
            visit_mut::visit_item_mut(self, item);
        }
    }
    fn visit_impl_item_mut(&mut self, item: &mut syn::ImplItem) {
        let attrs = match &*item {
            syn::ImplItem::Const(item) => &item.attrs,
            syn::ImplItem::Fn(item) => &item.attrs,
            syn::ImplItem::Type(item) => &item.attrs,
            _ => return,
        };
        if !conditional(attrs) {
            visit_mut::visit_impl_item_mut(self, item);
        }
    }
    fn visit_trait_item_mut(&mut self, item: &mut syn::TraitItem) {
        let attrs = match &*item {
            syn::TraitItem::Const(item) => &item.attrs,
            syn::TraitItem::Fn(item) => &item.attrs,
            syn::TraitItem::Type(item) => &item.attrs,
            _ => return,
        };
        if !conditional(attrs) {
            visit_mut::visit_trait_item_mut(self, item);
        }
    }
    fn visit_type_path_mut(&mut self, path: &mut syn::TypePath) {
        if path.qself.is_some() {
            return;
        }
        visit_mut::visit_type_path_mut(self, path);
        if origin(path, self.own_runtime, self.root_runtime)
            .is_some_and(|origin| self.selected.contains_key(&origin))
        {
            let leaf = path
                .path
                .segments
                .last()
                .expect("candidate has a leaf")
                .clone();
            path.path = syn::Path {
                leading_colon: None,
                segments: [leaf].into_iter().collect(),
            };
        }
    }
    fn visit_expr_path_mut(&mut self, _: &mut syn::ExprPath) {}
    fn visit_trait_bound_mut(&mut self, _: &mut syn::TraitBound) {}
    fn visit_attribute_mut(&mut self, _: &mut syn::Attribute) {}
    fn visit_macro_mut(&mut self, _: &mut syn::Macro) {}
}

#[cfg(test)]
mod tests;
