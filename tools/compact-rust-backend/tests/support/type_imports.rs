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

//! Independent syntax assertions for deliberately shortened generated types.
//!
//! This helper does not normalize generated source or reuse the import pass.
//! It proves explicit import/provider syntax, not general Rust name resolution.

use syn::ext::IdentExt;
use syn::{Ident, Item, ItemUse, UseTree, Visibility};

pub(super) fn assert_type_import(source: &str, module_path: &[&str], leaf: &str, origin: &str) {
    if let Err(reason) = check_type_import(source, module_path, leaf, origin) {
        panic!(
            "type import {leaf} from {origin} in {}: {reason}",
            module_path.join("::"),
        );
    }
}

fn semantic_name(ident: &Ident) -> String {
    ident.unraw().to_string()
}

fn module_items<'a>(mut items: &'a [Item], path: &[&str]) -> Result<&'a [Item], String> {
    for component in path {
        let ident = syn::parse_str::<Ident>(component)
            .map_err(|error| format!("invalid module component {component}: {error}"))?;
        let expected = semantic_name(&ident);
        let modules = items
            .iter()
            .filter_map(|item| match item {
                Item::Mod(module) if semantic_name(&module.ident) == expected => Some(module),
                _ => None,
            })
            .collect::<Vec<_>>();
        if modules.len() != 1 {
            return Err(format!(
                "expected one inline module {component}, found {}",
                modules.len()
            ));
        }
        items = &modules[0]
            .content
            .as_ref()
            .ok_or_else(|| format!("module {component} is not inline"))?
            .1;
    }
    Ok(items)
}

fn imported_names(
    tree: &UseTree,
    parent: Option<&Ident>,
    names: &mut Vec<String>,
) -> Result<(), String> {
    match tree {
        UseTree::Path(path) => imported_names(&path.tree, Some(&path.ident), names)?,
        UseTree::Name(item) if item.ident == "self" => {
            let parent = parent.ok_or("unqualified self import has no explicit binding")?;
            names.push(semantic_name(parent));
        }
        UseTree::Name(item) => names.push(semantic_name(&item.ident)),
        UseTree::Rename(item) => names.push(semantic_name(&item.rename)),
        UseTree::Group(group) => {
            for tree in &group.items {
                imported_names(tree, parent, names)?;
            }
        }
        UseTree::Glob(_) => return Err("glob import prevents an explicit binding assertion".into()),
    }
    Ok(())
}

fn declared_name(item: &Item) -> Option<&Ident> {
    match item {
        Item::Const(item) => Some(&item.ident),
        Item::Enum(item) => Some(&item.ident),
        Item::ExternCrate(item) => Some(
            item.rename
                .as_ref()
                .map_or(&item.ident, |(_, rename)| rename),
        ),
        Item::Fn(item) => Some(&item.sig.ident),
        Item::Macro(item) => item.ident.as_ref(),
        Item::Mod(item) => Some(&item.ident),
        Item::Static(item) => Some(&item.ident),
        Item::Struct(item) => Some(&item.ident),
        Item::Trait(item) => Some(&item.ident),
        Item::TraitAlias(item) => Some(&item.ident),
        Item::Type(item) => Some(&item.ident),
        Item::Union(item) => Some(&item.ident),
        _ => None,
    }
}

fn bindings(items: &[Item], expected: &str) -> Result<(usize, usize), String> {
    let mut imports = 0;
    let mut declarations = 0;
    for item in items {
        if let Item::Use(item) = item {
            let mut names = Vec::new();
            imported_names(&item.tree, None, &mut names)?;
            imports += names
                .iter()
                .filter(|name| name.as_str() == expected)
                .count();
        }
        declarations +=
            usize::from(declared_name(item).is_some_and(|ident| semantic_name(ident) == expected));
    }
    Ok((imports, declarations))
}

// A production import is one standalone, unrenamed path. Grouped/aliased uses
// are inspected for collisions, but cannot satisfy this exact-origin check.
fn explicit_path(item: &ItemUse) -> Option<Vec<String>> {
    if item.leading_colon.is_some() {
        return None;
    }
    let mut result = Vec::new();
    let mut tree = &item.tree;
    loop {
        match tree {
            UseTree::Path(path) => {
                result.push(path.ident.to_string());
                tree = &path.tree;
            }
            UseTree::Name(item) => {
                result.push(item.ident.to_string());
                return Some(result);
            }
            _ => return None,
        }
    }
}

fn runtime_provider(items: &[Item], public: bool) -> Result<(), String> {
    if bindings(items, "runtime")? != (1, 0) {
        return Err("runtime must have exactly one import binding and no declaration".into());
    }
    if bindings(items, "midnight_compact_runtime")? != (0, 0) {
        return Err("the runtime provider crate name is rebound".into());
    }
    let providers = items
        .iter()
        .filter(|item| {
            let Item::Use(item) = item else {
                return false;
            };
            item.attrs.is_empty()
                && item.leading_colon.is_none()
                && (if public {
                    matches!(item.vis, Visibility::Public(_))
                } else {
                    matches!(item.vis, Visibility::Inherited)
                })
                && matches!(&item.tree, UseTree::Rename(rename)
                if rename.ident == "midnight_compact_runtime" && rename.rename == "runtime")
        })
        .count();
    if providers != 1 {
        return Err(
            "missing exact unconditional midnight_compact_runtime as runtime provider".into(),
        );
    }
    Ok(())
}

fn check_type_import(
    source: &str,
    module_path: &[&str],
    leaf: &str,
    origin: &str,
) -> Result<(), String> {
    let file =
        syn::parse_file(source).map_err(|error| format!("source does not parse: {error}"))?;
    let leaf_ident =
        syn::parse_str::<Ident>(leaf).map_err(|error| format!("invalid leaf: {error}"))?;
    let leaf_name = semantic_name(&leaf_ident);
    let expected =
        syn::parse_str::<syn::Path>(origin).map_err(|error| format!("invalid origin: {error}"))?;
    if expected.leading_colon.is_some()
        || expected
            .segments
            .iter()
            .any(|part| !matches!(part.arguments, syn::PathArguments::None))
    {
        return Err(
            "origin must be an explicit generated path without arguments or a leading colon".into(),
        );
    }
    let parts = expected
        .segments
        .iter()
        .map(|part| part.ident.to_string())
        .collect::<Vec<_>>();
    if expected
        .segments
        .last()
        .is_none_or(|part| semantic_name(&part.ident) != leaf_name)
    {
        return Err("origin leaf differs from the requested binding".into());
    }
    let items = module_items(&file.items, module_path)?;
    match parts
        .iter()
        .map(String::as_str)
        .collect::<Vec<_>>()
        .as_slice()
    {
        ["self", "runtime", ..] if parts.len() >= 3 => {
            runtime_provider(items, false)?;
            if bindings(&file.items, "midnight_compact_runtime")? != (0, 0) {
                return Err("the root runtime provider crate name is rebound".into());
            }
        }
        ["crate", "runtime", ..] if parts.len() >= 3 => runtime_provider(&file.items, true)?,
        ["crate", "types", _] => {
            if bindings(&file.items, "types")? != (0, 1) {
                return Err("crate::types must name one module declaration and no import".into());
            }
            let types = module_items(&file.items, &["types"])?;
            if bindings(types, &leaf_name)? != (0, 1)
                || !types.iter().any(|item| match item {
                    Item::Struct(item) => semantic_name(&item.ident) == leaf_name,
                    Item::Enum(item) => semantic_name(&item.ident) == leaf_name,
                    Item::Type(item) => semantic_name(&item.ident) == leaf_name,
                    _ => false,
                })
            {
                return Err(
                    "source origin must name one declared nominal type in crate::types".into(),
                );
            }
        }
        _ => return Err("unknown generated type-import origin".into()),
    }
    if bindings(items, &leaf_name)? != (1, 0) {
        return Err("expected one same-leaf import and no conflicting module declaration".into());
    }
    let exact = items
        .iter()
        .filter(|item| {
            let Item::Use(item) = item else {
                return false;
            };
            matches!(item.vis, Visibility::Inherited)
                && item.attrs.is_empty()
                && explicit_path(item).is_some_and(|path| path == parts)
        })
        .count();
    if exact != 1 {
        return Err("missing single exact private type import from the expected origin".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{assert_type_import, check_type_import};

    #[test]
    fn accepts_explicit_own_root_and_nominal_source_origins() {
        let source = r#"
            pub use midnight_compact_runtime as runtime;
            mod types { pub struct Row { pub value: u8 } }
            mod api {
                use midnight_compact_runtime as runtime;
                use self::runtime::Field;
                use crate::runtime::context::CircuitResult;
                use crate::types::Row;
            }
        "#;
        assert_type_import(source, &["api"], "Field", "self::runtime::Field");
        assert_type_import(
            source,
            &["api"],
            "CircuitResult",
            "crate::runtime::context::CircuitResult",
        );
        assert_type_import(source, &["api"], "Row", "crate::types::Row");
    }

    #[test]
    fn a_same_leaf_from_a_different_origin_does_not_satisfy_the_assertion() {
        let source = r#"
            pub use midnight_compact_runtime as runtime;
            mod types { pub struct Field { pub value: u8 } }
            mod api {
                use midnight_compact_runtime as runtime;
                use crate::types::Field;
            }
        "#;
        assert!(check_type_import(source, &["api"], "Field", "self::runtime::Field").is_err());
        let runtime = source.replace("use crate::types::Field;", "use self::runtime::Field;");
        assert!(check_type_import(&runtime, &["api"], "Field", "crate::types::Field").is_err());
    }

    #[test]
    fn ambiguous_public_conditional_grouped_or_glob_imports_are_refused() {
        for imported in [
            "use self::runtime::Field; use other::Field;",
            "use self::runtime::Field; use other::{Other as Field};",
            "use self::runtime::Field; struct Field;",
            "pub use self::runtime::Field;",
            "#[cfg(feature = \"optional\")] use self::runtime::Field;",
            "use self::runtime::{Field};",
            "use self::runtime::Field; use other::*;",
        ] {
            let source =
                format!("mod api {{ use midnight_compact_runtime as runtime; {imported} }}");
            syn::parse_file(&source).expect("negative import fixture parses");
            assert!(
                check_type_import(&source, &["api"], "Field", "self::runtime::Field").is_err(),
                "{source}"
            );
        }
    }

    #[test]
    fn crate_runtime_requires_the_exact_public_root_export() {
        for provider in [
            "pub use other as runtime;",
            "use midnight_compact_runtime as runtime;",
            "pub(crate) use midnight_compact_runtime as runtime;",
            "pub use midnight_compact_runtime as runtime; extern crate other as midnight_compact_runtime;",
        ] {
            let source = format!("{provider} mod api {{ use crate::runtime::Field; }}");
            syn::parse_file(&source).expect("negative root provider fixture parses");
            assert!(
                check_type_import(&source, &["api"], "Field", "crate::runtime::Field").is_err(),
                "{source}"
            );
        }
    }

    #[test]
    fn provider_and_exact_inline_module_path_are_required() {
        for provider in [
            "use other as runtime;",
            "pub use midnight_compact_runtime as runtime;",
            "use midnight_compact_runtime as runtime; use other as runtime;",
            "use midnight_compact_runtime as runtime; mod midnight_compact_runtime {}",
        ] {
            let source = format!("mod api {{ {provider} use self::runtime::Field; }}");
            syn::parse_file(&source).expect("negative provider fixture parses");
            assert!(
                check_type_import(&source, &["api"], "Field", "self::runtime::Field").is_err(),
                "{source}"
            );
        }
        let source = "mod outer { mod api { use midnight_compact_runtime as runtime; use self::runtime::Field; } }";
        assert!(check_type_import(source, &["api"], "Field", "self::runtime::Field").is_err());
        assert_type_import(source, &["outer", "api"], "Field", "self::runtime::Field");
        assert!(check_type_import(source, &["outer", "api"], "Field", "other::Field").is_err());
    }
}
