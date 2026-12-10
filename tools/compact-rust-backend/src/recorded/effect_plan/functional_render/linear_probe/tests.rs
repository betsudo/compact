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

//! Written AST controls, not compiled generated-consumer or execution evidence.
use super::*;
use crate::ir::{Contract, Expr, Parameter, SourceLocation, StateAction, Type};
use crate::recorded::effect_plan::{
    check_with_calls_observed,
    functional::{Ledger9Target, OriginEvidence, SourceAuthority, SourceSite},
};

// Explicit test double. This is neither frontend issuance nor authenticated
// source evidence for the constructed backend-only canary.
struct Authority(SourceLocation);
impl SourceAuthority for Authority {
    fn origin<'a>(&'a self, _: SourceSite<'_>) -> OriginEvidence<'a> {
        OriginEvidence::BoundOriginalRootFallback(&self.0)
    }
}

fn inspect(contract: &Contract, selected: &str, check: impl FnOnce(&FunctionalProgram<'_, '_>)) {
    let root = contract
        .stateful_circuits
        .iter()
        .find(|c| c.name == selected)
        .unwrap();
    let fields = contract
        .ledger_fields
        .iter()
        .map(|f| (f.id.as_str(), f))
        .collect();
    let witnesses = contract
        .witnesses
        .iter()
        .map(|w| (w.name.as_str(), w))
        .collect();
    let pure = contract
        .circuits
        .iter()
        .map(|c| (c.name.as_str(), c))
        .collect();
    let calls = contract
        .stateful_circuits
        .iter()
        .map(|c| (c.name.as_str(), c))
        .collect();
    let checked =
        check_with_calls_observed(root, &fields, &witnesses, &pure, &calls, None).unwrap();
    let authority = Authority(root.source.clone().unwrap_or(SourceLocation {
        file: "backend-only-linear-probe".into(),
        line: 1,
        column: 1,
    }));
    let program = FunctionalProgram::project(&checked, &authority, Ledger9Target::PINNED).unwrap();
    check(&program);
}

fn probe(program: &FunctionalProgram<'_, '_>) -> LinearProbe {
    match render(program) {
        Ok(probe) => probe,
        Err(ProbeError::Unsupported { path, reason }) => panic!("unsupported {path}: {reason}"),
        Err(ProbeError::Render(error)) => panic!("existing renderer refused: {error:?}"),
    }
}

fn tokens(value: &impl ToTokens) -> String {
    value.to_token_stream().to_string()
}

fn sequence(probe: &LinearProbe) -> &syn::Block {
    let syn::Expr::Call(call) = &probe.body else {
        panic!("private body invocation")
    };
    assert_eq!(call.args.len(), 1);
    assert_eq!(tokens(&call.args[0]), "__compact_executor");
    let syn::Expr::Paren(function) = &*call.func else {
        panic!("parenthesized body")
    };
    let syn::Expr::Closure(function) = &*function.expr else {
        panic!("real Result boundary")
    };
    assert_eq!(function.inputs.len(), 1);
    assert!(matches!(function.output, syn::ReturnType::Type(..)));
    let syn::Expr::Block(block) = &*function.body else {
        panic!("linear sequence")
    };
    &block.block
}

// A typed backend IR control admitted by the authoritative checker below. It
// is not a new Compact frontend/source acceptance or qualification claim.
fn canary() -> Contract {
    serde_json::from_value(serde_json::json!({
        "schema_version":20, "ledger_fields":[{
            "id":"value", "index":0, "path":[0],
            "declaration":{"kind":"cell","ty":{"kind":"unsigned","max":"255"}}
        }], "witnesses":[], "circuits":[], "stateful_circuits":[{
            "name":"canary", "parameters":[{"name":"delta","ty":{"kind":"unsigned","max":"255"}}],
            "result":{"kind":"unit"}, "return_value":{"kind":"unit"},
            "actions":[{"kind":"cell_write","field":"value","index":0,"value":{
                "kind":"unsigned_add","max":"255",
                "left":{"kind":"cell_read","field":"value","index":0},
                "right":{"kind":"unsigned_add","max":"255",
                    "left":{"kind":"parameter","name":"delta"},
                    "right":{"kind":"unsigned_literal","value":"1","max":"1"}}
            }}]
        }]
    }))
    .unwrap()
}

#[test]
fn checked_copy_canary_has_flat_ordered_try_barriers_and_reuses_binding_facts() {
    inspect(&canary(), "canary", |program| {
        let legacy = super::super::render_legacy(program).unwrap();
        let probe = probe(program);
        let block = sequence(&probe);
        // Ordinal ingress, executor ownership, then one ? barrier for each of:
        // read, literal construction, inner add, outer add, write.
        let mut barriers = Vec::new();
        for statement in &block.stmts {
            if let syn::Stmt::Local(local) = statement
                && let Some(init) = &local.init
                && let syn::Expr::Try(step) = &*init.expr
            {
                barriers.push(tokens(&step.expr));
            }
        }
        assert_eq!(barriers.len(), 5);
        assert!(barriers[0].contains("CellRead"));
        assert!(barriers[1].contains("new"));
        assert!(barriers[2].contains("add_unsigned"));
        assert!(barriers[3].contains("add_unsigned"));
        assert!(barriers[4].contains("CellWrite"));
        assert!(tokens(&block.stmts[0]).contains("__compact_param_0"));
        assert!(!tokens(&probe.body).contains("bind"));
        assert!(!tokens(&probe.body).contains("finish"));
        assert!(!tokens(&probe.body).contains("NativeLedger8"));
        assert!(!tokens(&probe.body).contains("RecordedLedger8"));
        assert!(tokens(&probe.body).contains("Ok :: < _ , crate :: runtime :: CompactError >"));
        let legacy_bounds = &legacy.executor_bounds;
        let probe_bounds = &probe.executor_bounds;
        assert_eq!(
            tokens(&quote::quote!(#(#legacy_bounds)*)),
            tokens(&quote::quote!(#(#probe_bounds)*))
        );
        let slots = |slots: &[FunctionalCellSlot]| {
            slots
                .iter()
                .map(|s| (s.id, s.declaration.0))
                .collect::<Vec<_>>()
        };
        assert_eq!(slots(&legacy.slots), slots(&probe.slots));
        assert_eq!(probe.slots.len(), 1);
    });
}

#[test]
fn private_body_and_separate_finisher_have_one_success_finish_contract() {
    inspect(&canary(), "canary", |program| {
        let probe = probe(program);
        sequence(&probe);
        let body = &probe.body;
        let bounds = &probe.executor_bounds;
        let wrapper: syn::ItemFn = syn::parse_quote! {
            fn run<E>(__compact_executor:E, __compact_param_0:crate::runtime::BoundedUint<255>)
                -> Result<E::Outcome<()>, crate::runtime::CompactError>
            where E:crate::runtime::functional::Executor #(+ #bounds)* {
                let (executor, result) = (#body)?;
                Ok::<_, crate::runtime::CompactError>(
                    <E as crate::runtime::functional::Executor>::finish(executor, result)
                )
            }
        };
        assert_eq!(tokens(&wrapper).matches(":: finish").count(), 1);
        // This only checks syntax/ownership shape. Real finish, failure, operand
        // and Drop journals with both target adapters remain unexecuted gates.
    });
}

fn unchanged_unsupported(contract: &Contract, selected: &str, expected: &str) {
    inspect(contract, selected, |program| {
        let before = tokens(&super::super::render(program).unwrap().body);
        match render(program) {
            Err(ProbeError::Unsupported { path, reason }) => {
                assert!(!path.is_empty());
                assert!(reason.contains(expected), "{reason}");
            }
            Err(ProbeError::Render(error)) => panic!("not probe-unsupported: {error:?}"),
            Ok(_) => panic!("unsupported control was flattened"),
        }
        assert_eq!(tokens(&super::super::render(program).unwrap().body), before);
        assert!(before.contains("bind"));
    });
}

#[test]
fn branch_call_witness_fold_and_owned_controls_do_not_select_the_probe() {
    let mut branch = canary();
    branch.stateful_circuits[0].parameters.push(Parameter {
        name: "selected".into(),
        ty: Type::Boolean,
    });
    let action = branch.stateful_circuits[0].actions.remove(0);
    branch.stateful_circuits[0].actions.push(StateAction::If {
        condition: Expr::Parameter {
            name: "selected".into(),
        },
        then: Box::new(action),
        otherwise: Box::new(StateAction::Sequence { actions: vec![] }),
    });
    unchanged_unsupported(&branch, "canary", "branches");
    let mut call = canary();
    let mut helper = call.stateful_circuits[0].clone();
    helper.name = "helper".into();
    helper.internal = true;
    call.stateful_circuits.push(helper);
    call.stateful_circuits[0].actions = vec![StateAction::CircuitCall {
        name: "helper".into(),
        arguments: vec![Expr::Parameter {
            name: "delta".into(),
        }],
    }];
    unchanged_unsupported(&call, "canary", "calls");
    let mut owned = canary();
    owned.stateful_circuits[0].parameters.push(Parameter {
        name: "owned".into(),
        ty: Type::OpaqueString,
    });
    unchanged_unsupported(&owned, "canary", "owned carriers");
    let mut fold = canary();
    fold.stateful_circuits[0].parameters.push(Parameter {
        name: "source".into(),
        ty: Type::Vector {
            element: Box::new(Type::Field),
            length: 1,
        },
    });
    fold.stateful_circuits[0].actions = vec![StateAction::Expression {
        value: Expr::VectorFold {
            accumulator: Parameter {
                name: "acc".into(),
                ty: Type::Field,
            },
            items: vec![Parameter {
                name: "item".into(),
                ty: Type::Field,
            }],
            initial: Box::new(Expr::FieldLiteral { value: "0".into() }),
            sources: vec![Expr::Parameter {
                name: "source".into(),
            }],
            length: 1,
            body: Box::new(crate::ir::ReturnPlan::Value {
                value: Expr::Add {
                    left: Box::new(Expr::Parameter { name: "acc".into() }),
                    right: Box::new(Expr::Parameter {
                        name: "item".into(),
                    }),
                },
            }),
        },
    }];
    // Its vector ingress already crosses the excluded owned-carrier boundary;
    // this does not assert that a fold body or its cleanup has been qualified.
    unchanged_unsupported(&fold, "canary", "owned carriers");
    let witness: Contract = serde_json::from_str(include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/effect-plan-unsigned-arithmetic-schema20-ir.json"
    )))
    .unwrap();
    unchanged_unsupported(&witness, "multiply", "witnesses");
}

#[test]
fn retained_source_ir_read_control_stays_supported_without_new_frontend_claim() {
    let contract: Contract = serde_json::from_str(include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/scope-identity-schema20-ir.json"
    )))
    .unwrap();
    let source = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/scope-identity/scopes.compact"
    ));
    assert!(source.contains("export circuit read_marker(): Field { return marker; }"));
    inspect(&contract, "read_marker", |program| {
        let first = probe(program);
        assert!(tokens(&first.body).contains("CellRead"));
        assert_eq!(first.slots.len(), 1);
        assert_eq!(tokens(&first.body), tokens(&probe(program).body));
    });
}

// Reusable manual exporter for the checked-in functional_linear consumer.
// This is cfg(test), ignored by default, and requires a fresh caller-owned file.
#[test]
#[ignore = "manual fixture/backend-only exporter; requires caller-owned output path"]
fn export_checked_linear_execution_bodies() {
    let output = std::env::var_os("COMPACT_LINEAR_PROBE_OUTPUT")
        .expect("set COMPACT_LINEAR_PROBE_OUTPUT to a fresh caller-owned Rust output file");
    inspect(&canary(), "canary", |program| {
        let legacy = super::super::render_legacy(program).unwrap();
        let selected = super::super::render(program).unwrap();
        assert_eq!(legacy.body_kind, super::super::FunctionalBodyKind::Circuit);
        assert_eq!(
            selected.body_kind,
            super::super::FunctionalBodyKind::LinearResult
        );
        assert_eq!(legacy.slots.len(), 1);
        assert_eq!(selected.slots.len(), 1);
        assert_eq!((legacy.slots[0].id, legacy.slots[0].declaration.0), (0, 0));
        assert_eq!(
            (selected.slots[0].id, selected.slots[0].declaration.0),
            (0, 0)
        );
        let legacy_body = legacy.finished_body();
        let selected_body = selected.finished_body();
        let legacy_bounds = &legacy.executor_bounds;
        let selected_bounds = &selected.executor_bounds;
        assert_eq!(
            tokens(&quote::quote!(#(#legacy_bounds)*)),
            tokens(&quote::quote!(#(#selected_bounds)*))
        );
        // Both actual selected finishers are the same syntax owners used by
        // Program::run. Never fabricate an equivalent handwritten flat body.
        let emitted: syn::File = syn::parse_quote! {
            pub fn run_legacy<E>(
                __compact_executor: E,
                __compact_param_0: crate::runtime::BoundedUint<255>,
            ) -> Result<E::Outcome<()>, crate::runtime::CompactError>
            where E: crate::runtime::functional::Executor #(+ #legacy_bounds)* {
                #legacy_body
            }
            pub fn run_flat<E>(
                __compact_executor: E,
                __compact_param_0: crate::runtime::BoundedUint<255>,
            ) -> Result<E::Outcome<()>, crate::runtime::CompactError>
            where E: crate::runtime::functional::Executor #(+ #selected_bounds)* {
                #selected_body
            }
        };
        let source = format!(
            "// Backend-only constructed IR canary; authoritative checker and test-double source authority.\n\
             // No frontend issuance, transaction, proof, funding, or default-renderer certification.\n{}",
            prettyplease::unparse(&emitted)
        );
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&output)
            .expect("caller-owned output must be a new file in an existing directory");
        std::io::Write::write_all(&mut file, source.as_bytes()).unwrap();
    });
}

#[test]
fn production_selection_uses_a_linear_result_and_one_explicit_finish_boundary() {
    inspect(&canary(), "canary", |program| {
        let selected = super::super::render(program).unwrap();
        let direct = probe(program);
        assert_eq!(
            selected.body_kind,
            super::super::FunctionalBodyKind::LinearResult
        );
        assert_eq!(tokens(&selected.body), tokens(&direct.body));
        assert!(!tokens(&selected.body).contains("finish"));
        let finished = selected.finished_body();
        assert_eq!(tokens(&finished).matches(":: finish").count(), 1);
        let syn::Expr::Block(block) = finished else {
            panic!("linear success boundary")
        };
        let syn::Stmt::Local(local) = &block.block.stmts[0] else {
            panic!("owned pair")
        };
        assert!(matches!(
            local.init.as_ref().map(|value| &*value.expr),
            Some(syn::Expr::Try(_))
        ));
    });
}

#[test]
fn unsupported_tail_is_classified_before_lowering_and_keeps_the_exact_legacy_body() {
    let mut contract = canary();
    contract.stateful_circuits[0].parameters.push(Parameter {
        name: "selected".into(),
        ty: Type::Boolean,
    });
    let action = contract.stateful_circuits[0].actions[0].clone();
    contract.stateful_circuits[0].actions.push(StateAction::If {
        condition: Expr::Parameter {
            name: "selected".into(),
        },
        then: Box::new(action),
        otherwise: Box::new(StateAction::Sequence { actions: vec![] }),
    });
    inspect(&contract, "canary", |program| {
        assert!(matches!(
            &program.checked().plan().body.bindings[0].operation,
            Operation::CellRead(_)
        ));
        assert!(
            program
                .checked()
                .plan()
                .body
                .bindings
                .iter()
                .any(|binding| matches!(&binding.operation, Operation::If { .. }))
        );
        assert!(
            matches!(eligible(program), Err(ProbeError::Unsupported { reason, .. }) if reason.contains("branches"))
        );
        let selected = super::super::render(program).unwrap();
        let legacy = super::super::render_legacy(program).unwrap();
        assert_eq!(
            selected.body_kind,
            super::super::FunctionalBodyKind::Circuit
        );
        assert_eq!(tokens(&selected.body), tokens(&legacy.body));
        assert_eq!(
            tokens(&selected.finished_body()),
            tokens(&legacy.finished_body())
        );
    });
}

#[test]
fn copy_field_add_and_multiply_select_flat_shared_syntax_in_ssa_order() {
    let mut contract = canary();
    contract.ledger_fields.clear();
    let root = &mut contract.stateful_circuits[0];
    root.parameters = ["left", "scale", "right"]
        .map(|name| Parameter {
            name: name.into(),
            ty: Type::Field,
        })
        .into();
    root.actions.clear();
    root.result = Type::Field;
    root.return_value = crate::ir::StateReturn::Expression {
        value: Expr::Add {
            left: Box::new(Expr::Multiply {
                left: Box::new(Expr::Parameter {
                    name: "left".into(),
                }),
                right: Box::new(Expr::Parameter {
                    name: "scale".into(),
                }),
            }),
            right: Box::new(Expr::Parameter {
                name: "right".into(),
            }),
        },
    };
    inspect(&contract, "canary", |program| {
        let selected = super::super::render(program).unwrap();
        assert_eq!(
            selected.body_kind,
            super::super::FunctionalBodyKind::LinearResult
        );
        assert!(selected.slots.is_empty());
        let direct = probe(program);
        assert_eq!(tokens(&selected.body), tokens(&direct.body));
        let operations = sequence(&direct)
            .stmts
            .iter()
            .filter_map(|statement| {
                let syn::Stmt::Local(local) = statement else {
                    return None;
                };
                let syn::Expr::Binary(binary) = &*local.init.as_ref()?.expr else {
                    return None;
                };
                match binary.op {
                    syn::BinOp::Mul(_) => Some("multiply"),
                    syn::BinOp::Add(_) => Some("add"),
                    _ => None,
                }
            })
            .collect::<Vec<_>>();
        assert_eq!(operations, ["multiply", "add"]);
    });
}
