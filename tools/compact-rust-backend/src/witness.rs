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

//! Typed witness declarations and contract ledger projection syntax.

use std::collections::{HashMap, HashSet};

use proc_macro2::Span;

use crate::ir::{LedgerField, LedgerFieldKind, WitnessDeclaration};
use crate::{RenderError, located};
use crate::{
    native_header,
    source_diagnostics::{Owner, RefusalObserver, RefusalSite},
};

pub(crate) struct WitnessSyntax<'a> {
    pub declarations: HashMap<&'a str, &'a WitnessDeclaration>,
    pub trait_methods: Vec<syn::TraitItemFn>,
    pub ledger_view_methods: Vec<syn::ImplItemFn>,
}

pub(crate) fn build<'a>(
    witnesses: &'a [WitnessDeclaration],
    ledger_fields: &[&LedgerField],
    observer: Option<&dyn RefusalObserver>,
) -> Result<WitnessSyntax<'a>, RenderError> {
    let mut declarations = HashMap::new();
    let mut trait_methods = Vec::new();
    for witness in witnesses {
        located(witness.source.as_ref(), || {
            let name = native_header::identifier(
                &witness.name,
                RefusalSite::field(Owner::Witness(witness), "name"),
                observer,
            )?;
            if declarations
                .insert(witness.name.as_str(), witness)
                .is_some()
            {
                if let Some(observer) = observer {
                    observer.refused(RefusalSite::field(Owner::Witness(witness), "name"));
                }
                return Err(RenderError::DuplicateWitness(witness.name.clone()));
            }
            let mut parameter_types = Vec::<syn::Type>::new();
            let mut parameter_names = HashSet::new();
            for parameter in &witness.parameters {
                native_header::identifier(
                    &parameter.name,
                    RefusalSite::field(Owner::Parameter(parameter), "name"),
                    observer,
                )?;
                if !parameter_names.insert(parameter.name.as_str()) {
                    if let Some(observer) = observer {
                        observer.refused(RefusalSite::field(Owner::Parameter(parameter), "name"));
                    }
                    return Err(RenderError::DuplicateParameter(parameter.name.clone()));
                }
                let ty = native_header::carrier(&parameter.ty, observer)?;
                parameter_types.push(ty);
            }
            // These are presentation reservations, not new header admission.
            // Keep the receiver/fixed context and bridge/type providers distinct.
            let names = crate::naming::parameter_idents(
                &witness.parameters,
                &[
                    "self",
                    "Self",
                    "super",
                    "crate",
                    "context",
                    "Private",
                    "W",
                    "Witnesses",
                    "TryWitnesses",
                    "LedgerView",
                    "runtime",
                    "midnight_compact_runtime",
                    "core",
                    "std",
                ],
            );
            let args = names
                .into_iter()
                .zip(parameter_types)
                .map(|(name, ty)| syn::parse_quote!(#name: #ty))
                .collect::<Vec<syn::FnArg>>();
            let result = native_header::carrier(&witness.result, observer)?;
            trait_methods.push(syn::parse_quote! {
                fn #name(
                    &self,
                    context: runtime::context::WitnessContext<'_, Private, LedgerView<'_>>,
                    #(#args),*
                ) -> (Private, #result);
            });
            Ok(())
        })?;
    }

    let mut ledger_view_methods = Vec::new();
    if !witnesses.is_empty() {
        for field in ledger_fields {
            located(field.source.as_ref(), || {
                let name = native_header::identifier(
                    &field.id,
                    RefusalSite::field(Owner::Ledger(field), "id"),
                    observer,
                )?;
                match &field.declaration {
                    LedgerFieldKind::Cell { ty } => {
                        let ty = native_header::carrier(ty, observer)?;
                        ledger_view_methods.push(syn::parse_quote! {
                            pub fn #name(&self) -> Result<#ty, runtime::CompactError> {
                                crate::ledger_slots::#name.witness_read(self.meter)
                            }
                        });
                    }
                    LedgerFieldKind::Counter => {
                        let max = syn::LitInt::new(&u64::MAX.to_string(), Span::call_site());
                        ledger_view_methods.push(syn::parse_quote! {
                        pub fn #name(&self) -> Result<runtime::BoundedUint<#max>, runtime::CompactError> {
                            let value = crate::ledger_slots::#name.witness_read(self.meter)?;
                            runtime::BoundedUint::<#max>::new(value as u128)
                        }
                    });
                    }
                    LedgerFieldKind::Set { ty } => {
                        let ty = native_header::carrier(ty, observer)?;
                        ledger_view_methods.push(syn::parse_quote! {
                        pub fn #name(&self) -> Result<runtime::ledger::MeteredSetView<'a, #ty, runtime::ledger::DefaultDB>, runtime::CompactError> {
                            crate::ledger_slots::#name.witness_view(self.meter)
                        }
                    });
                    }
                    LedgerFieldKind::Map { key, value } => {
                        // Keys remain checked even when the scalar view is omitted.
                        let key = native_header::carrier(key, observer)?;
                        // Structural Map values have no CellValue codec. As with
                        // PublicState, omit their scalar-only witness view;
                        // key-only circuit operations still use the typed slot.
                        if value.is_ledger_adt() {
                            return Ok(());
                        }
                        let value = native_header::carrier(value, observer)?;
                        ledger_view_methods.push(syn::parse_quote! {
                        pub fn #name(&self) -> Result<runtime::ledger::MeteredMapView<'a, #key, #value, runtime::ledger::DefaultDB>, runtime::CompactError> {
                            crate::ledger_slots::#name.witness_view(self.meter)
                        }
                    });
                    }
                    LedgerFieldKind::List { ty } => {
                        let ty = native_header::carrier(ty, observer)?;
                        ledger_view_methods.push(syn::parse_quote! {
                        pub fn #name(&self) -> Result<runtime::ledger::MeteredListView<'a, #ty, runtime::ledger::DefaultDB>, runtime::CompactError> {
                            crate::ledger_slots::#name.witness_view(self.meter)
                        }
                    });
                    }
                    LedgerFieldKind::HistoricMerkleTree { .. } => {
                        ledger_view_methods.push(syn::parse_quote! {
                        pub fn #name(&self) -> Result<runtime::ledger::MeteredHistoricMerkleTreeView<'a, crate::types::MerkleTreeDigest, runtime::ledger::DefaultDB>, runtime::CompactError> {
                            crate::ledger_slots::#name.witness_view(self.meter)
                        }
                    });
                    }
                    LedgerFieldKind::MerkleTree { .. } => {
                        ledger_view_methods.push(syn::parse_quote! {
                        pub fn #name(&self) -> Result<runtime::ledger::MeteredMerkleTreeView<'a, crate::types::MerkleTreeDigest, runtime::ledger::DefaultDB>, runtime::CompactError> {
                            crate::ledger_slots::#name.witness_view(self.meter)
                        }
                    });
                    }
                }
                Ok(())
            })?;
        }
    }

    Ok(WitnessSyntax {
        declarations,
        trait_methods,
        ledger_view_methods,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ir::Type;

    #[test]
    fn nested_map_does_not_hide_supported_witness_ledger_views() {
        let field = |id: &str, index, declaration| LedgerField {
            id: id.into(),
            index,
            path: vec![1, index],
            source: None,
            declaration,
        };
        let nested = field(
            "outer",
            0,
            LedgerFieldKind::Map {
                key: Type::Boolean,
                value: Type::LedgerMap {
                    key: Box::new(Type::Field),
                    value: Box::new(Type::Field),
                },
            },
        );
        let scalar = field(
            "scalar",
            1,
            LedgerFieldKind::Map {
                key: Type::Boolean,
                value: Type::Field,
            },
        );
        let cell = field("stored", 2, LedgerFieldKind::Cell { ty: Type::Field });
        let witness = WitnessDeclaration {
            source: None,
            name: "mark".into(),
            parameters: vec![],
            result: Type::Field,
        };
        let witnesses = [witness];
        let syntax = build(&witnesses, &[&nested, &scalar, &cell], None).unwrap();
        assert_eq!(syntax.declarations.len(), 1);
        assert_eq!(syntax.trait_methods.len(), 1);
        let names: Vec<_> = syntax
            .ledger_view_methods
            .iter()
            .map(|method| method.sig.ident.to_string())
            .collect();
        assert_eq!(names, ["scalar", "stored"]);
        let methods = syntax.ledger_view_methods;
        let output = quote::quote!(#(#methods)*).to_string();
        assert!(output.contains("MeteredMapView"));
        assert!(output.contains("scalar . witness_view (self . meter)"));
        assert!(output.contains("stored . witness_read (self . meter)"));
        assert!(!output.contains("MapNode"));
    }

    #[test]
    fn scalar_and_structural_map_views_refuse_non_value_key() {
        let invalid_key = Type::LedgerMap {
            key: Box::new(Type::Field),
            value: Box::new(Type::Field),
        };
        let witnesses = [WitnessDeclaration {
            source: None,
            name: "mark".into(),
            parameters: vec![],
            result: Type::Field,
        }];
        for value in [Type::Field, invalid_key.clone()] {
            let field = LedgerField {
                id: "invalid".into(),
                index: 0,
                path: vec![],
                source: None,
                declaration: LedgerFieldKind::Map {
                    key: invalid_key.clone(),
                    value,
                },
            };
            let error = match build(&witnesses, &[&field], None) {
                Ok(_) => panic!("invalid Map key was accepted"),
                Err(error) => error,
            };
            assert!(
                matches!(error, RenderError::UnsupportedLedgerValueType(ty) if ty == invalid_key)
            );
        }
    }

    mod parameter_readability {
        use super::*;
        use crate::ir::{Parameter, SourceLocation};
        use quote::ToTokens;
        use std::cell::Cell;

        fn declaration(names: &[&str]) -> WitnessDeclaration {
            WitnessDeclaration {
                source: None,
                name: "read".into(),
                parameters: names
                    .iter()
                    .map(|name| Parameter {
                        name: (*name).into(),
                        ty: Type::Field,
                    })
                    .collect(),
                result: Type::OpaqueString,
            }
        }

        fn method(witness: &WitnessDeclaration) -> syn::TraitItemFn {
            build(std::slice::from_ref(witness), &[], None)
                .unwrap()
                .trait_methods
                .into_iter()
                .next()
                .unwrap()
        }

        fn names(method: &syn::TraitItemFn) -> Vec<String> {
            method
                .sig
                .inputs
                .iter()
                .filter_map(|input| {
                    let syn::FnArg::Typed(argument) = input else {
                        return None;
                    };
                    let syn::Pat::Ident(name) = argument.pat.as_ref() else {
                        panic!("plain generated argument")
                    };
                    Some(name.ident.to_string())
                })
                .collect()
        }

        fn refusal(witness: &WitnessDeclaration) -> RenderError {
            match build(std::slice::from_ref(witness), &[], None) {
                Ok(_) => panic!("invalid original header accepted"),
                Err(error) => error,
            }
        }

        #[test]
        fn retained_name_is_presented_without_changing_original_parameter_keys_or_types() {
            // SOURCE expectation for the proposed binder, not a regenerated DID.
            let mut witness = declaration(&["challengeHash", "message", "payload"]);
            witness.parameters[1].ty = Type::OpaqueString;
            witness.parameters[2].ty = Type::OpaqueBytes;
            let original = witness.clone();
            let rendered = method(&witness);
            assert_eq!(
                names(&rendered),
                ["context", "challengeHash", "message", "payload"]
            );
            assert_eq!(witness, original);
            let input_types = rendered
                .sig
                .inputs
                .iter()
                .filter_map(|input| {
                    if let syn::FnArg::Typed(input) = input {
                        Some(input.ty.to_token_stream().to_string())
                    } else {
                        None
                    }
                })
                .skip(1)
                .collect::<Vec<_>>();
            let expected = witness
                .parameters
                .iter()
                .map(|parameter| {
                    native_header::carrier(&parameter.ty, None)
                        .unwrap()
                        .to_token_stream()
                        .to_string()
                })
                .collect::<Vec<_>>();
            assert_eq!(input_types, expected);
            assert!(
                matches!(rendered.sig.inputs.first(), Some(syn::FnArg::Receiver(receiver))
                if receiver.reference.is_some() && receiver.mutability.is_none())
            );
            assert_eq!(
                rendered.sig.output.to_token_stream().to_string(),
                "-> (Private , runtime :: OpaqueString)"
            );
        }

        #[test]
        fn fixed_context_private_and_bridge_providers_use_ordered_fallbacks() {
            let source = [
                "context",
                "r#context",
                "Private",
                "W",
                "Witnesses",
                "TryWitnesses",
                "LedgerView",
                "runtime",
                "midnight_compact_runtime",
                "core",
                "std",
            ];
            let witness = declaration(&source);
            let expected = std::iter::once("context".to_owned())
                .chain((0..source.len()).map(|index| format!("__compact_param_{index}")))
                .collect::<Vec<_>>();
            assert_eq!(names(&method(&witness)), expected);
            assert_eq!(names(&method(&witness)), names(&method(&witness)));
        }

        #[test]
        fn raw_keywords_and_normalized_aliases_share_one_binding_namespace() {
            let witness = declaration(&[
                "a$b", "a_b", "foo", "r#foo", "type", "r#type", "gen", "r#gen",
            ]);
            assert_eq!(
                names(&method(&witness)),
                [
                    "context",
                    "a_b",
                    "__compact_param_1",
                    "foo",
                    "__compact_param_3",
                    "r#type",
                    "__compact_param_5",
                    "r#gen",
                    "__compact_param_7"
                ]
            );
        }

        #[test]
        fn generated_prefix_prelude_and_unicode_fallbacks_stay_unique() {
            let witness = declaration(&[
                "__compact_param_1",
                "context",
                "Ok",
                "Err",
                "Some",
                "None",
                "é",
                "e\u{301}",
            ]);
            assert_eq!(
                names(&method(&witness)),
                [
                    "context",
                    "__compact_param_1",
                    "__compact_param_1_1",
                    "__compact_param_2",
                    "__compact_param_3",
                    "__compact_param_4",
                    "__compact_param_5",
                    "__compact_param_6",
                    "__compact_param_7"
                ]
            );
            let allocated = names(&method(&witness));
            let semantic = allocated
                .iter()
                .map(|name| crate::naming::semantic_identifier(name).unwrap())
                .collect::<std::collections::HashSet<_>>();
            assert_eq!(semantic.len(), allocated.len());
        }

        #[test]
        fn missing_name_stays_a_deserialization_error_and_invalid_names_still_refuse() {
            let missing = serde_json::json!({"name":"read", "parameters":[{"ty":{"kind":"field"}}],
                "result":{"kind":"field"}});
            assert!(serde_json::from_value::<WitnessDeclaration>(missing).is_err());
            for name in [
                "",
                "_",
                "not a name",
                "self",
                "r#self",
                "Self",
                "super",
                "crate",
                "r#crate",
            ] {
                let witness = declaration(&[name]);
                assert_eq!(
                    refusal(&witness),
                    RenderError::InvalidIdentifier(name.into())
                );
            }
        }

        struct Observe<'a> {
            expected: &'a Parameter,
            correct: Cell<usize>,
            other: Cell<usize>,
        }
        impl RefusalObserver for Observe<'_> {
            fn refused(&self, site: RefusalSite<'_>) {
                if site.owner == Some(Owner::Parameter(self.expected))
                    && site.slot == crate::source_diagnostics::Slot::Field("name")
                {
                    self.correct.set(self.correct.get() + 1);
                } else {
                    self.other.set(self.other.get() + 1);
                }
            }
        }

        #[test]
        fn duplicate_refusal_keeps_original_owner_location_and_precedes_later_carrier_error() {
            let mut witness = declaration(&["same", "same", "later"]);
            witness.source = Some(SourceLocation {
                file: "witness.compact".into(),
                line: 12,
                column: 7,
            });
            witness.parameters[2].ty = Type::Unsigned {
                max: "not-a-number".into(),
            };
            let observer = Observe {
                expected: &witness.parameters[1],
                correct: Cell::new(0),
                other: Cell::new(0),
            };
            let error = match build(std::slice::from_ref(&witness), &[], Some(&observer)) {
                Ok(_) => panic!("duplicate hidden by allocator fallback"),
                Err(error) => error,
            };
            let expected =
                RenderError::DuplicateParameter("same".into()).at(witness.source.as_ref());
            assert_eq!(error.to_string(), expected.to_string());
            assert_eq!(error, expected);
            assert_eq!(observer.correct.get(), 1);
            assert_eq!(observer.other.get(), 0);
        }

        #[test]
        fn earlier_identifier_and_carrier_errors_keep_their_original_priority() {
            let mut witness = declaration(&["not a name", "same", "same"]);
            witness.parameters[1].ty = Type::Unsigned { max: "bad".into() };
            assert_eq!(
                refusal(&witness),
                RenderError::InvalidIdentifier("not a name".into())
            );
            witness.parameters[0].name = "first".into();
            let expected = match native_header::carrier(&witness.parameters[1].ty, None) {
                Ok(_) => panic!("invalid carrier accepted"),
                Err(error) => error,
            };
            assert_eq!(refusal(&witness), expected);
            witness.parameters[1].name = "first".into();
            assert_eq!(
                refusal(&witness),
                RenderError::DuplicateParameter("first".into())
            );
        }

        #[test]
        fn empty_parameters_keep_the_fixed_context_and_result_type() {
            let witness = declaration(&[]);
            let rendered = method(&witness);
            assert_eq!(names(&rendered), ["context"]);
            assert_eq!(rendered.sig.inputs.len(), 2);
            assert_eq!(rendered.sig.ident, "read");
        }
    }
}
