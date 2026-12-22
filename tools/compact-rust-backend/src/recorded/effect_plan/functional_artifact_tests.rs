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

//! Asset ownership controls use an authority double, not frontend issuance.
use super::*;
use crate::ir::{Contract, SourceLocation, StatefulCircuit};
use quote::ToTokens;

struct BoundRoot(SourceLocation);
impl FunctionalSources for BoundRoot {
    fn root<'a>(&'a self, _: &StatefulCircuit) -> Option<&'a SourceLocation> {
        Some(&self.0)
    }
}

fn contract(names: &[&str]) -> Contract {
    serde_json::from_value(serde_json::json!({
        "schema_version": crate::SCHEMA_VERSION,
        "ledger_fields": [],
        "witnesses": [],
        "circuits": [],
        "stateful_circuits": names.iter().map(|name| serde_json::json!({
            "name": name, "actions": [], "result": {"kind": "unit"}
        })).collect::<Vec<_>>()
    }))
    .unwrap()
}

fn sources() -> BoundRoot {
    BoundRoot(SourceLocation {
        file: "fixture.compact".into(),
        line: 1,
        column: 1,
    })
}

#[test]
fn review_constants_reference_their_own_relative_assets_and_keep_str_api() {
    // Locator isolation only: these normalized collisions bypass the real
    // frontend namespace check, so this synthetic module is not a valid crate.
    let contract = contract(&["runtime", "functional", "a$b", "a_b", "match"]);
    let sources = sources();
    let rendered = render_contract(&contract, &sources).unwrap();
    let modules = &rendered.module.content.as_ref().unwrap().1;
    assert_eq!(modules.len(), contract.stateful_circuits.len());
    assert_eq!(rendered.assets.len(), modules.len());
    for (index, (item, original)) in modules.iter().zip(&contract.stateful_circuits).enumerate() {
        let syn::Item::Mod(module) = item else {
            panic!("expected generated entry module");
        };
        let constant = module
            .content
            .as_ref()
            .unwrap()
            .1
            .iter()
            .find_map(|item| match item {
                syn::Item::Const(item) if item.ident == "CHECKED_PROGRAM" => Some(item),
                _ => None,
            })
            .unwrap();
        assert_eq!(constant.ty.to_token_stream().to_string(), "& str");
        let syn::Expr::Macro(inclusion) = constant.expr.as_ref() else {
            panic!("review data must be included, not embedded in Rust syntax");
        };
        assert!(inclusion.mac.path.is_ident("include_str"));
        let path = syn::parse2::<syn::LitStr>(inclusion.mac.tokens.clone())
            .unwrap()
            .value();
        assert_eq!(path, format!("checked-programs/program-{index}.json"));
        let metadata: serde_json::Value =
            serde_json::from_str(rendered.assets.get(&path).unwrap()).unwrap();
        assert_eq!(metadata["root"], original.name);
        assert_eq!(metadata["purpose"], "review_only_not_execution_authority");
        assert_eq!(metadata["root_origin"]["consumed_source_bytes"], "unknown");
    }
    assert_eq!(
        rendered.assets,
        render_contract(&contract, &sources).unwrap().assets
    );
}

#[test]
fn internal_entries_do_not_allocate_unreferenced_assets() {
    let mut contract = contract(&["helper", "visible", "another"]);
    contract.stateful_circuits[0].internal = true;
    let rendered = render_contract(&contract, &sources()).unwrap();
    assert_eq!(
        rendered
            .assets
            .keys()
            .map(String::as_str)
            .collect::<Vec<_>>(),
        [
            "checked-programs/program-0.json",
            "checked-programs/program-1.json"
        ]
    );
    let roots: Vec<serde_json::Value> = rendered
        .assets
        .values()
        .map(|text| serde_json::from_str::<serde_json::Value>(text).unwrap()["root"].clone())
        .collect();
    assert_eq!(roots, vec!["visible", "another"]);
}

// Backend-constructed scalar control, using retained parameter declarations.
// BoundRoot above is an explicit test double; no consumed source is certified.
#[test]
#[ignore = "manual actual Program exporter; requires fresh caller-owned output directory"]
fn export_checked_functional_ingress_program() {
    use crate::ir::{Expr, StateReturn, Type};
    use std::{fs, io::Write, path::PathBuf};
    let input = PathBuf::from(
        std::env::var_os("COMPACT_FUNCTIONAL_INGRESS_FIXTURE")
            .expect("set COMPACT_FUNCTIONAL_INGRESS_FIXTURE to retained-input.json"),
    );
    let original_bytes = fs::read(&input).unwrap();
    let retained: Contract = serde_json::from_slice(&original_bytes).unwrap();
    assert_eq!(retained.schema_version, crate::SCHEMA_VERSION);
    let original = retained
        .circuits
        .iter()
        .find(|c| c.name == "pure_pack")
        .unwrap();
    assert!(
        original
            .parameters
            .iter()
            .all(|parameter| parameter.ty == Type::Field)
    );
    let source_keys = original
        .parameters
        .iter()
        .map(|p| p.name.as_str())
        .collect::<Vec<_>>();
    assert_eq!(
        source_keys,
        [
            "Ok",
            "r#Err",
            "Some",
            "None",
            "é",
            "e\u{301}",
            "type",
            "r#type",
            "$value",
            "_value",
            "__compact_param_0",
            "readable"
        ]
    );
    // Base16 positional encoding has independent literal consumer oracles;
    // distinct values below16 cannot silently swap source-key positions.
    let scalar = original.parameters.iter().enumerate().fold(
        Expr::FieldLiteral { value: "0".into() },
        |left, (index, parameter)| Expr::Add {
            left: Box::new(left),
            right: Box::new(Expr::Multiply {
                left: Box::new(Expr::Parameter {
                    name: parameter.name.clone(),
                }),
                right: Box::new(Expr::FieldLiteral {
                    value: (1_u64 << (4 * index)).to_string(),
                }),
            }),
        },
    );
    let mut control = contract(&["functional_names"]);
    control.stateful_circuits[0].parameters = original.parameters.clone();
    control.stateful_circuits[0].result = Type::Field;
    control.stateful_circuits[0].return_value = StateReturn::Expression { value: scalar };
    let double = BoundRoot(SourceLocation {
        file: "backend-only-functional-ingress-control".into(),
        line: 1,
        column: 1,
    });
    // This actual owner invokes check_with_calls_observed, then
    // FunctionalProgram::project, then the full private Program renderer.
    let rendered = render_contract(&control, &double).unwrap();
    let entry = match &rendered.module.content.as_ref().unwrap().1[0] {
        syn::Item::Mod(entry) => entry,
        _ => panic!("actual generated entry module"),
    };
    let fields = entry
        .content
        .as_ref()
        .unwrap()
        .1
        .iter()
        .find_map(|item| match item {
            syn::Item::Struct(item) if item.ident == "Program" => Some(&item.fields),
            _ => None,
        })
        .unwrap();
    assert!(
        fields
            .iter()
            .all(|f| matches!(f.vis, syn::Visibility::Inherited))
    );
    assert_eq!(
        fields
            .iter()
            .map(|f| f.ident.as_ref().unwrap().to_string())
            .collect::<Vec<_>>(),
        [
            "__compact_param_0",
            "__compact_param_1",
            "__compact_param_2",
            "__compact_param_3",
            "__compact_param_4",
            "__compact_param_5",
            "r#type",
            "__compact_param_7",
            "_value",
            "__compact_param_9",
            "__compact_param_10",
            "readable"
        ]
    );
    let module = &rendered.module;
    let file: syn::File = syn::parse_quote!(#module);
    let output = PathBuf::from(
        std::env::var_os("COMPACT_FUNCTIONAL_INGRESS_OUTPUT")
            .expect("set COMPACT_FUNCTIONAL_INGRESS_OUTPUT to an absent owned directory"),
    );
    fs::create_dir(&output).expect("output directory must be fresh; parent must exist");
    let write_new = |relative: &str, bytes: &[u8]| {
        let mut file = fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(output.join(relative))
            .unwrap();
        file.write_all(bytes).unwrap();
    };
    write_new(
        "programs.rs",
        format!(
            "// Actual generated Program; backend-only IR and labelled authority double.\n\
         // Checked review metadata is not frontend/source/proof authority.\n{}",
            prettyplease::unparse(&file)
        )
        .as_bytes(),
    );
    fs::create_dir(output.join("checked-programs")).unwrap();
    assert_eq!(rendered.assets.len(), 1);
    for (name, contents) in &rendered.assets {
        assert_eq!(name, "checked-programs/program-0.json");
        let metadata: serde_json::Value = serde_json::from_str(contents).unwrap();
        assert_eq!(metadata["purpose"], "review_only_not_execution_authority");
        assert_eq!(metadata["root_origin"]["consumed_source_bytes"], "unknown");
        write_new(name, contents.as_bytes());
    }
    write_new(
        "control-ir.json",
        serde_json::to_string_pretty(&control).unwrap().as_bytes(),
    );
    write_new("retained-input.json", &original_bytes);
    assert_eq!(fs::read(input).unwrap(), original_bytes);
}
