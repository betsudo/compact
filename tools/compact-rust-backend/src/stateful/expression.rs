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

//! Native typed expression lowering with ordered query and witness effects.
//!
//! This component emits the existing expression language. Circuit action/return
//! assembly belongs to the parent; public convenience methods belong to facade.

use crate::circuit_analysis::{
    circuit_emits_native_private_output_observed, circuit_uses_witness_observed,
};
use crate::coin_shapes::{
    qualified_coin_type, same_either_instantiation, shielded_coin_type, shielded_recipient_type,
    token_type, unshielded_recipient_type,
};
use crate::ir::{
    ComparisonOperator, Expr, KernelUnshieldedEffectKind, LedgerField, LedgerFieldKind,
    NativeWitnessBuiltin, PureCircuit, StatefulCircuit, StructField, Type, WitnessDeclaration,
};
use crate::native_representation;
use crate::pure_semantics::arithmetic::{
    Secp256k1Unary, check_field_arithmetic_operand, check_field_arithmetic_pair,
};
use crate::pure_semantics::conversion::{FixedBytesConversion, JubjubCast, Secp256k1BytesCast};
use crate::pure_semantics::jubjub::Curve;
use crate::source_diagnostics::{Owner, RefusalSite};
use crate::value_lowering::{secp256k1_bytes_cast_syntax, secp256k1_unary_syntax};
use crate::{
    RenderError, UnsignedMaximum, coerce_expression, condition_needs_statement, discard_expression,
    expression_with_calls, field_to_bytes_32_syntax, ident, ledger_path_expr,
    list_head_result_type, map_slot_types, retained_value, rust_type, unsigned_arithmetic_syntax,
    unsigned_cast_syntax, unsigned_maximum,
};
use proc_macro2::Span;
use std::collections::{HashMap, HashSet};
use syn::visit_mut::{self, VisitMut};

mod fold;
mod fold_body;
mod observer;
use observer::StateExpressionContext;
pub(crate) use observer::StateExpressionContext as NativeExpressionContext;

/// Originless compatibility entry; recursive children use the observed dispatcher.
#[cfg(test)]
#[expect(
    clippy::too_many_arguments,
    reason = "state expression lowering threads typed declarations and ordered query effects explicitly"
)]
pub(crate) fn render_state_expression(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    circuits: &HashMap<&str, &PureCircuit>,
    stateful_circuits: &HashMap<&str, &StatefulCircuit>,
    ledger_fields: &HashMap<&str, &LedgerField>,
    query_effect: &mut bool,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let environment = StateExpressionContext {
        witnesses,
        circuits,
        stateful_circuits,
        ledger_fields,
        observer: None,
    };
    render_state_expression_observed(
        value,
        parameters,
        statements,
        next_temp,
        query_effect,
        &environment,
    )
}

/// Dispatch structural recursion before allocating operation-specific syntax temporaries.
/// The small dispatcher keeps nested source expressions off the large operation frame.
pub(crate) fn render_state_expression_observed(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::If { .. } => render_if_expression(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::Let { .. } | Expr::Sequence { .. } => render_control_expression(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::VectorFold { .. } => fold::render(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::StructLiteral { .. }
        | Expr::StructField { .. }
        | Expr::Tuple { .. }
        | Expr::Vector { .. }
        | Expr::TupleIndex { .. } => render_aggregate_expression(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        _ => render_operation_expression(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
    }
}

/// Lower a conditional without carrying the Let/Sequence or syntax-assembly frames
/// through each nested branch on the ordinary Rust worker stack.
#[inline(never)]
fn render_if_expression(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let Expr::If {
        condition,
        then,
        otherwise,
    } = value
    else {
        unreachable!("If expression selected by dispatcher")
    };
    let evaluate_condition = condition_needs_statement(condition);
    let (condition, condition_ty, condition_effect) = render_state_expression_observed(
        condition,
        parameters,
        statements,
        next_temp,
        query_effect,
        environment,
    )?;
    if condition_ty != Type::Boolean {
        return Err(RenderError::TypeMismatch {
            expected: Type::Boolean,
            actual: condition_ty,
        });
    }
    if then == otherwise {
        if evaluate_condition {
            statements.push(syn::parse_quote!(let _ = #condition;));
        }
        let (value, ty, effect) = render_state_expression_observed(
            then,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        )?;
        return Ok((value, ty, condition_effect || effect));
    }
    let mut then_statements = Vec::new();
    let mut then_query = false;
    let (then_value, then_ty, then_effect) = if matches!(then.as_ref(), Expr::If { .. }) {
        render_then_if_chain(
            then,
            parameters,
            &mut then_statements,
            next_temp,
            &mut then_query,
            environment,
        )?
    } else {
        render_state_expression_observed(
            then,
            parameters,
            &mut then_statements,
            next_temp,
            &mut then_query,
            environment,
        )?
    };
    let mut else_statements = Vec::new();
    let mut else_query = false;
    let (else_value, else_ty, else_effect) = render_state_expression_observed(
        otherwise,
        parameters,
        &mut else_statements,
        next_temp,
        &mut else_query,
        environment,
    )?;
    finish_if(
        condition,
        condition_effect,
        IfArm {
            value: then_value,
            ty: then_ty,
            effect: then_effect,
            statements: then_statements,
            query: then_query,
        },
        IfArm {
            value: else_value,
            ty: else_ty,
            effect: else_effect,
            statements: else_statements,
            query: else_query,
        },
        query_effect,
    )
}

struct IfArm {
    value: syn::Expr,
    ty: Type,
    effect: bool,
    statements: Vec<syn::Stmt>,
    query: bool,
}

/// Share the original type, Unit-tail, and query-effect decisions between the
/// recursive terminal branch and deferred branches on the explicit work stack.
#[inline(never)]
fn finish_if(
    condition: syn::Expr,
    condition_effect: bool,
    then: IfArm,
    otherwise: IfArm,
    query_effect: &mut bool,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let IfArm {
        value: then_value,
        ty: then_ty,
        effect: then_effect,
        statements: then_statements,
        query: then_query,
    } = then;
    let IfArm {
        value: else_value,
        ty: else_ty,
        effect: else_effect,
        statements: else_statements,
        query: else_query,
    } = otherwise;
    if then_ty != else_ty {
        return Err(RenderError::TypeMismatch {
            expected: then_ty,
            actual: else_ty,
        });
    }
    // A block already evaluates to Unit without an explicit `()` tail.
    // Remove only that syntax; effectful Unit-valued expressions remain.
    let then_value =
        (!matches!(&then_value, syn::Expr::Tuple(t) if t.elems.is_empty())).then_some(then_value);
    let else_value =
        (!matches!(&else_value, syn::Expr::Tuple(t) if t.elems.is_empty())).then_some(else_value);
    *query_effect |= then_query || else_query;
    let branches = IfBranches {
        condition,
        then_statements,
        then_value,
        else_statements,
        else_value,
    };
    let rendered = if then_query || else_query {
        finish_query_if(branches, &then_ty)
    } else {
        finish_pure_if(branches)
    };
    Ok((
        rendered,
        then_ty,
        condition_effect || then_effect || else_effect,
    ))
}

struct DeferredThenIf<'a> {
    condition: syn::Expr,
    condition_effect: bool,
    otherwise: &'a Expr,
    prefix_statements: Vec<syn::Stmt>,
    prefix_query: bool,
}

/// Descend through non-equal `then: If` branches without retaining one Rust
/// call frame per source conditional. The deferred else arms are rendered in
/// reverse order, exactly when each corresponding then arm has completed.
#[inline(never)]
fn render_then_if_chain(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let mut pending = Vec::<DeferredThenIf<'_>>::new();
    let mut current = value;
    let mut current_statements = Vec::new();
    let mut current_query = false;
    loop {
        let Expr::If {
            condition,
            then,
            otherwise,
        } = current
        else {
            unreachable!("then If chain selected by dispatcher")
        };
        // Equality is a source-only shape check. Equal branches retain the
        // existing condition-evaluation and single-arm lowering path.
        if !matches!(then.as_ref(), Expr::If { .. }) || then == otherwise {
            break;
        }
        let (condition, condition_ty, condition_effect) = render_state_expression_observed(
            condition,
            parameters,
            &mut current_statements,
            next_temp,
            &mut current_query,
            environment,
        )?;
        if condition_ty != Type::Boolean {
            return Err(RenderError::TypeMismatch {
                expected: Type::Boolean,
                actual: condition_ty,
            });
        }
        pending.push(DeferredThenIf {
            condition,
            condition_effect,
            otherwise,
            prefix_statements: std::mem::take(&mut current_statements),
            prefix_query: current_query,
        });
        current = then;
        current_query = false;
    }
    let mut rendered = render_if_expression(
        current,
        parameters,
        &mut current_statements,
        next_temp,
        &mut current_query,
        environment,
    )?;
    while let Some(frame) = pending.pop() {
        let then_arm = IfArm {
            value: rendered.0,
            ty: rendered.1,
            effect: rendered.2,
            statements: std::mem::take(&mut current_statements),
            query: current_query,
        };
        let mut else_statements = Vec::new();
        let mut else_query = false;
        let (else_value, else_ty, else_effect) = render_state_expression_observed(
            frame.otherwise,
            parameters,
            &mut else_statements,
            next_temp,
            &mut else_query,
            environment,
        )?;
        current_query = frame.prefix_query;
        rendered = finish_if(
            frame.condition,
            frame.condition_effect,
            then_arm,
            IfArm {
                value: else_value,
                ty: else_ty,
                effect: else_effect,
                statements: else_statements,
                query: else_query,
            },
            &mut current_query,
        )?;
        current_statements = frame.prefix_statements;
    }
    statements.extend(current_statements);
    *query_effect |= current_query;
    Ok(rendered)
}

struct IfBranches {
    condition: syn::Expr,
    then_statements: Vec<syn::Stmt>,
    then_value: Option<syn::Expr>,
    else_statements: Vec<syn::Stmt>,
    else_value: Option<syn::Expr>,
}

/// Assemble a query branch after both recursive arms have returned. Each
/// selected arm owns its context; the emitted frame keeps the original gas and
/// transcript order without growing the recursive lowering frame.
#[inline(never)]
fn finish_query_if(branches: IfBranches, result_ty: &Type) -> syn::Expr {
    let IfBranches {
        condition,
        then_statements,
        then_value,
        else_statements,
        else_value,
    } = branches;
    let then_value = then_value.unwrap_or_else(|| syn::parse_quote!(()));
    let else_value = else_value.unwrap_or_else(|| syn::parse_quote!(()));
    let mut then_body = then_statements;
    then_body.extend(query_branch_tail(then_value, result_ty));
    let mut else_body = else_statements;
    else_body.extend(query_branch_tail(else_value, result_ty));
    // A nested query conditional can itself be a block. Bind it before the
    // outer `if` to satisfy Clippy's blocks_in_conditions lint without reevaluation.
    let mut block_condition = None;
    let branch_condition: syn::Expr = if matches!(&condition, syn::Expr::Block(_)) {
        block_condition = Some(condition);
        syn::parse_quote!(__compact_branch_condition)
    } else {
        condition
    };
    // Parse only the shallow fixed syntax. Interpolating a completed branch
    // here recursively tokenizes its entire nested AST on every enclosing If.
    let mut rendered: syn::Expr = syn::parse_quote!({
        #[inline(never)]
        fn __compact_query_branch<C, T>(
            context: C,
            body: impl FnOnce(C) -> Result<(C, T), runtime::CompactError>,
        ) -> Result<(C, T), runtime::CompactError> {
            body(context)
        }
        let (__compact_next_context, __compact_branch_value) = if __compact_condition_placeholder {
            __compact_query_branch(
                context,
                |mut context| -> Result<_, runtime::CompactError> {},
            )?
        } else {
            __compact_query_branch(
                context,
                |mut context| -> Result<_, runtime::CompactError> {},
            )?
        };
        context = __compact_next_context;
        __compact_branch_value
    });
    let mut graft = QueryBranchGraft {
        condition: Some(branch_condition),
        then_body: Some(then_body),
        else_body: Some(else_body),
        closures: 0,
    };
    graft.visit_expr_mut(&mut rendered);
    assert!(graft.condition.is_none() && graft.then_body.is_none() && graft.else_body.is_none());
    assert_eq!(graft.closures, 2);
    if let Some(condition) = block_condition {
        let mut binding: syn::Stmt = syn::parse_quote!(let __compact_branch_condition = (););
        let syn::Stmt::Local(local) = &mut binding else {
            unreachable!("query condition binding is a local")
        };
        *local
            .init
            .as_mut()
            .expect("query condition binding has initializer")
            .expr = condition;
        let syn::Expr::Block(block) = &mut rendered else {
            unreachable!("query branch template is a block")
        };
        block.block.stmts.insert(1, binding);
    }
    rendered
}

/// A Unit tail still runs unless it is inert, while non-Unit tails bind the
/// result before returning context. Move the owned child expression directly
/// into the parsed statement so no deep ToTokens pass is needed.
fn query_branch_tail(value: syn::Expr, result_ty: &Type) -> Vec<syn::Stmt> {
    if result_ty == &Type::Unit {
        let inert_unit_value = match &value {
            syn::Expr::Tuple(tuple) => tuple.elems.is_empty(),
            syn::Expr::Path(_) => true,
            syn::Expr::Field(field) => matches!(&*field.base, syn::Expr::Path(_)),
            _ => false,
        };
        let mut tail = Vec::new();
        if !inert_unit_value {
            tail.push(syn::Stmt::Expr(value, Some(Default::default())));
        }
        tail.push(syn::Stmt::Expr(syn::parse_quote!(Ok((context, ()))), None));
        tail
    } else {
        let mut binding: syn::Stmt = syn::parse_quote!(let __compact_branch_value = (););
        let syn::Stmt::Local(local) = &mut binding else {
            unreachable!("query branch value binding is a local")
        };
        *local
            .init
            .as_mut()
            .expect("query branch value binding has initializer")
            .expr = value;
        vec![
            binding,
            syn::Stmt::Expr(
                syn::parse_quote!(Ok((context, __compact_branch_value))),
                None,
            ),
        ]
    }
}

struct QueryBranchGraft {
    condition: Option<syn::Expr>,
    then_body: Option<Vec<syn::Stmt>>,
    else_body: Option<Vec<syn::Stmt>>,
    closures: usize,
}

impl VisitMut for QueryBranchGraft {
    fn visit_expr_mut(&mut self, value: &mut syn::Expr) {
        if matches!(value, syn::Expr::Path(path) if path.path.is_ident("__compact_condition_placeholder"))
        {
            *value = self
                .condition
                .take()
                .expect("one query condition placeholder");
            return;
        }
        visit_mut::visit_expr_mut(self, value);
    }

    fn visit_expr_closure_mut(&mut self, value: &mut syn::ExprClosure) {
        let body = match self.closures {
            0 => self.then_body.take(),
            1 => self.else_body.take(),
            _ => None,
        }
        .expect("two query branch closures");
        self.closures += 1;
        let syn::Expr::Block(block) = value.body.as_mut() else {
            unreachable!("query branch closure has a block body")
        };
        assert!(block.block.stmts.is_empty());
        block.block.stmts = body;
        // The inserted body may be deeply nested; it is already complete.
    }
}

#[inline(never)]
fn finish_pure_if(branches: IfBranches) -> syn::Expr {
    let IfBranches {
        condition,
        then_statements,
        then_value,
        else_statements,
        else_value,
    } = branches;
    let otherwise = (!else_statements.is_empty() || else_value.is_some())
        .then(|| quote::quote!(else { #(#else_statements)* #else_value }));
    if matches!(&condition, syn::Expr::Block(_)) {
        // A pure arm can be the condition of a later query branch. Keep its
        // complex condition outside that inner `if`.
        syn::parse_quote!({
            let __compact_pure_branch_condition = #condition;
            if __compact_pure_branch_condition {
                #(#then_statements)*
                #then_value
            } #otherwise
        })
    } else {
        syn::parse_quote!(if #condition {
            #(#then_statements)*
            #then_value
        } #otherwise)
    }
}

/// Lower lexical control flow, preserving branch-local statements and binding scopes.
fn render_control_expression(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::Sequence { steps, value } => {
            let mut witness_effect = false;
            for step in steps {
                let (rendered, ty, effect) = render_state_expression_observed(
                    step,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                statements.extend(discard_expression(rendered, &ty));
                witness_effect |= effect;
            }
            let (rendered, ty, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            Ok((rendered, ty, witness_effect || effect))
        }
        Expr::Let { bindings, body } => {
            let mut locals = parameters.clone();
            let mut effect = false;
            for binding in bindings {
                crate::pure_semantics::identifier::check_local_name(&binding.name)?;
                let (rendered, actual, binding_effect) = render_state_expression_observed(
                    &binding.value,
                    &locals,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                if actual != binding.ty {
                    return Err(RenderError::TypeMismatch {
                        expected: binding.ty.clone(),
                        actual,
                    });
                }
                let local_name = syn::Ident::new(
                    &format!("__compact_expression_local_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                let ty = rust_type(&binding.ty)?;
                statements.push(syn::parse_quote!(let #local_name: #ty = #rendered;));
                locals.insert(binding.name.as_str(), (&binding.ty, local_name));
                effect |= binding_effect;
            }
            let (rendered, ty, body_effect) = render_state_expression_observed(
                body,
                &locals,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            Ok((rendered, ty, effect || body_effect))
        }
        _ => unreachable!("structural expression selected by dispatcher"),
    }
}

/// Lower ordered aggregate construction and projections using the shared dispatcher.
fn render_aggregate_expression(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let source = value;
    match value {
        Expr::StructLiteral { ty, fields } => {
            let Type::Struct {
                name,
                fields: declarations,
            } = ty
            else {
                environment.refused(source);
                return Err(RenderError::InvalidStructField("<literal>".into()));
            };
            if fields.len() != declarations.len() {
                environment.refused(source);
                return Err(RenderError::InvalidStructField(name.clone()));
            }
            let mut members = Vec::<syn::FieldValue>::with_capacity(fields.len());
            let mut witness_effect = false;
            for (value, declaration) in fields.iter().zip(declarations) {
                let (rendered, actual, effect) = render_state_expression_observed(
                    value,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                if actual != declaration.ty {
                    environment.refused(value);
                    return Err(RenderError::TypeMismatch {
                        expected: declaration.ty.clone(),
                        actual,
                    });
                }
                let temporary = syn::Ident::new(
                    &format!("__compact_struct_member_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                let member_ty = rust_type(&declaration.ty)?;
                statements.push(syn::parse_quote!(let #temporary: #member_ty = #rendered;));
                let member = ident(&declaration.name)?;
                members.push(syn::parse_quote!(#member: #temporary));
                witness_effect |= effect;
            }
            let name = ident(name)?;
            Ok((
                syn::parse_quote!(crate::types::#name {#(#members),*}),
                ty.clone(),
                witness_effect,
            ))
        }
        Expr::StructField {
            value,
            field,
            index,
        } => {
            let (value, ty, witness_effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let Type::Struct { fields, .. } = ty else {
                environment.refused(source);
                return Err(RenderError::InvalidStructField(field.clone()));
            };
            let declaration = fields
                .get(*index)
                .filter(|declaration| declaration.name == *field)
                .ok_or_else(|| {
                    environment.refused(source);
                    RenderError::InvalidStructField(field.clone())
                })?;
            let name = ident(field)?;
            let field_value = retained_value(syn::parse_quote!((#value).#name), &declaration.ty);
            Ok((field_value, declaration.ty.clone(), witness_effect))
        }
        Expr::TupleIndex {
            value: operand,
            index,
        } => {
            let (value, ty, witness_effect) = render_state_expression_observed(
                operand,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            use crate::pure_semantics::aggregate::projection::{IndexFacts, check_index};
            let (facts, result) =
                check_index(ty, *index).inspect_err(|_| environment.refused(source))?;
            let expression = match facts {
                IndexFacts::Tuple => {
                    let index = syn::Index::from(*index);
                    syn::parse_quote!((#value).#index)
                }
                IndexFacts::Vector(ownership) => {
                    // The child was checked/lowered once above. A bound parameter
                    // is already an addressable place; do not clone its vector.
                    let place = match operand.as_ref() {
                        Expr::Parameter { name } => {
                            let (_, binding) = parameters
                                .get(name.as_str())
                                .expect("checked projection operand binding");
                            syn::parse_quote!(#binding)
                        }
                        _ => value,
                    };
                    crate::pure_native::aggregate::projection::vector(place, *index, ownership)
                }
            };
            Ok((expression, result, witness_effect))
        }
        Expr::Vector { element, elements } => {
            // Preserve the established pure Vector AST byte-for-byte. Only the
            // pure owner's explicit effect refusal selects ordered child lowering;
            // every other rejection retains its observed diagnostic owner.
            match expression_with_calls(source, parameters, environment.circuits) {
                Ok((value, ty)) => return Ok((value, ty, false)),
                Err(RenderError::EffectfulExpression) => {}
                Err(_) => {
                    return environment
                        .pure_expression(source, parameters)
                        .map(|(value, ty)| (value, ty, false));
                }
            }
            let mut values = Vec::<syn::Expr>::with_capacity(elements.len());
            let mut effect = false;
            for value in elements {
                let (rendered, actual, child_effect) = render_state_expression_observed(
                    value,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                if actual != *element {
                    environment.refused(value);
                    return Err(RenderError::TypeMismatch {
                        expected: element.clone(),
                        actual,
                    });
                }
                let name = syn::Ident::new(
                    &format!("__compact_vector_element_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                statements.push(syn::parse_quote!(let #name = #rendered;));
                values.push(syn::parse_quote!(#name));
                effect |= child_effect;
            }
            Ok((
                syn::parse_quote!(runtime::FixedVector::new([#(#values),*])),
                Type::Vector {
                    element: Box::new(element.clone()),
                    length: elements.len(),
                },
                effect,
            ))
        }
        Expr::Tuple { elements } => {
            let mut rendered_elements = Vec::<syn::Expr>::new();
            let mut types = Vec::new();
            let mut effect = false;
            for element in elements {
                let (rendered, ty, element_effect) = render_state_expression_observed(
                    element,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                let element_name = syn::Ident::new(
                    &format!("__compact_element_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                statements.push(syn::parse_quote!(let #element_name = #rendered;));
                rendered_elements.push(syn::parse_quote!(#element_name));
                types.push(ty);
                effect |= element_effect;
            }
            Ok((
                syn::parse_quote!((#(#rendered_elements,)*)),
                Type::Tuple { elements: types },
                effect,
            ))
        }
        _ => unreachable!("structural expression selected by dispatcher"),
    }
}

/// Lower calls, queries, crypto and scalar operations; structural recursion is dispatched above.
fn render_operation_expression(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::MapMember { .. } | Expr::MapLookup { .. } => render_map_observation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::CellRead { .. }
        | Expr::CounterLessThan { .. }
        | Expr::CounterRead { .. }
        | Expr::SetMember { .. }
        | Expr::NestedMapLookup { .. }
        | Expr::MerkleCheckRoot { .. }
        | Expr::HistoricMerkleCheckRoot { .. }
        | Expr::ListLength { .. }
        | Expr::ListIsEmpty { .. }
        | Expr::ListHead { .. }
        | Expr::SetSize { .. }
        | Expr::MapSize { .. }
        | Expr::SetIsEmpty { .. }
        | Expr::MapIsEmpty { .. } => render_observation_operation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::ExternalContractCall {
            receiver,
            declaration,
            circuit,
            arguments,
        } => {
            crate::external_contract_calls::validate_call(
                declaration,
                receiver,
                circuit,
                arguments,
                |child| {
                    render_state_expression_observed(
                        child,
                        parameters,
                        statements,
                        next_temp,
                        query_effect,
                        environment,
                    )
                    .map(|(_, ty, _)| ty)
                },
            )?;
            environment.refused(value);
            Err(RenderError::UnsupportedExternalInvocation {
                contract: declaration.name.clone(),
                circuit: circuit.clone(),
            })
        }
        Expr::Call { .. } | Expr::WitnessCall { .. } => render_call_operation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::KernelSelf { .. }
        | Expr::KernelClaim { .. }
        | Expr::EmitShieldedSpend { .. }
        | Expr::EmitShieldedBurn { .. }
        | Expr::EmitShieldedMint { .. }
        | Expr::EmitShieldedReceive { .. }
        | Expr::EmitUnshieldedSpend { .. }
        | Expr::EmitUnshieldedReceive { .. }
        | Expr::EmitUnshieldedMint { .. }
        | Expr::EmitUnshieldedBurn { .. }
        | Expr::EmitMisc { .. }
        | Expr::EmitPaused { .. }
        | Expr::EmitUnpaused { .. }
        | Expr::KernelMintShielded { .. }
        | Expr::KernelUnshieldedEffect { .. }
        | Expr::KernelBalance { .. }
        | Expr::KernelBalanceLessThan { .. }
        | Expr::KernelBalanceGreaterThan { .. }
        | Expr::KernelBlockTimeLessThan { .. }
        | Expr::KernelBlockTimeGreaterThan { .. }
        | Expr::CreateZswapInput { .. }
        | Expr::CreateZswapOutput { .. }
        | Expr::NativeWitnessCall { .. } => render_effect_operation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::Coerce { .. }
        | Expr::FieldCast { .. }
        | Expr::FieldToBytes32 { .. }
        | Expr::VectorToBytes { .. }
        | Expr::BytesToVector { .. }
        | Expr::UintToBytes { .. }
        | Expr::WideUintToBytes { .. }
        | Expr::BytesToField { .. }
        | Expr::BytesToUint { .. }
        | Expr::BytesZeroPad { .. }
        | Expr::BytesFromChunks { .. }
        | Expr::BytesSlice { .. }
        | Expr::JubjubCast { .. }
        | Expr::Secp256k1BytesCast { .. }
        | Expr::EnumCast { .. }
        | Expr::UnsignedCast { .. } => render_conversion_operation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::UnsignedAdd { .. }
        | Expr::UnsignedSubtract { .. }
        | Expr::UnsignedMultiply { .. }
        | Expr::Add { .. }
        | Expr::Subtract { .. }
        | Expr::Multiply { .. }
        | Expr::Equal { .. }
        | Expr::NotEqual { .. }
        | Expr::Compare { .. }
        | Expr::Secp256k1Neg { .. }
        | Expr::Secp256k1Inv { .. }
        | Expr::Secp256k1PointX { .. }
        | Expr::Secp256k1PointY { .. } => render_arithmetic_operation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::Assert { .. } => render_assertion_operation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        Expr::TransientHash { .. }
        | Expr::PersistentHash { .. }
        | Expr::Keccak256 { .. }
        | Expr::Sha512 { .. }
        | Expr::DegradeToTransient { .. }
        | Expr::UpgradeFromTransient { .. }
        | Expr::HashToCurve { .. }
        | Expr::JubjubPointX { .. }
        | Expr::JubjubPointY { .. }
        | Expr::EcNeg { .. }
        | Expr::JubjubScalarFromNative { .. }
        | Expr::TransientCommit { .. }
        | Expr::PersistentCommit { .. }
        | Expr::EcMulGenerator { .. }
        | Expr::ConstructJubjubPoint { .. }
        | Expr::EcAdd { .. }
        | Expr::EcMul { .. } => render_crypto_operation(
            value,
            parameters,
            statements,
            next_temp,
            query_effect,
            environment,
        ),
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

// Keep recursive map keys off the larger observation-operation stack frame.
fn render_map_observation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let (field, index, key) = match value {
        Expr::MapMember { field, index, key } | Expr::MapLookup { field, index, key } => {
            (field, index, key)
        }
        _ => unreachable!("map observation selected by dispatcher"),
    };
    let declaration = environment
        .ledger_fields
        .get(field.as_str())
        .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
    if declaration.index != *index {
        return Err(RenderError::InvalidLedgerIndex(*index));
    }
    let LedgerFieldKind::Map {
        key: key_ty,
        value: value_ty,
    } = &declaration.declaration
    else {
        return Err(RenderError::UnknownLedgerField(field.clone()));
    };
    let (key, actual, witness_effect) = render_state_expression_observed(
        key,
        parameters,
        statements,
        next_temp,
        query_effect,
        environment,
    )?;
    if actual != *key_ty {
        return Err(RenderError::TypeMismatch {
            expected: key_ty.clone(),
            actual,
        });
    }
    let step = syn::Ident::new(
        &format!("__compact_query_{}", *next_temp),
        Span::call_site(),
    );
    *next_temp += 1;
    let slot = ident(&declaration.id)?;
    let key = retained_value(key, key_ty);
    let result_ty = if matches!(value, Expr::MapMember { .. }) {
        statements.push(syn::parse_quote!(
            let #step = crate::ledger_slots::#slot.member(context, #key)?;
        ));
        Type::Boolean
    } else {
        statements.push(syn::parse_quote!(
            let #step = crate::ledger_slots::#slot.lookup(context, #key)?;
        ));
        value_ty.clone()
    };
    statements.push(syn::parse_quote!(context = #step.context;));
    statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
    *query_effect = true;
    Ok((syn::parse_quote!(#step.result), result_ty, witness_effect))
}

// Same-owner operation family; recursive operands return through the small dispatcher.
fn render_observation_operation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let ledger_fields = environment.ledger_fields;
    match value {
        Expr::CellRead { field, index } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            if declaration.index != *index {
                return Err(RenderError::InvalidLedgerIndex(*index));
            }
            let LedgerFieldKind::Cell { ty } = &declaration.declaration else {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            };
            let _value_ty = rust_type(ty)?;
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.read(context)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((syn::parse_quote!(#step.result), ty.clone(), false))
        }
        Expr::CounterLessThan {
            field,
            index,
            threshold,
        } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            if declaration.declaration != LedgerFieldKind::Counter || declaration.index != *index {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            }
            let (threshold, actual, _) = render_state_expression_observed(
                threshold,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let expected = Type::Unsigned {
                max: u64::MAX.to_string(),
            };
            if actual != expected {
                return Err(RenderError::TypeMismatch { expected, actual });
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            statements.push(syn::parse_quote!(let #step = crate::ledger_slots::#slot.less_than(context, (#threshold).value() as u64)?;));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((syn::parse_quote!(#step.result), Type::Boolean, false))
        }
        Expr::CounterRead { field, index } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            if declaration.declaration != LedgerFieldKind::Counter || declaration.index != *index {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.read(context)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            let max = syn::LitInt::new(&u64::MAX.to_string(), Span::call_site());
            Ok((
                syn::parse_quote!(runtime::BoundedUint::<#max>::new(#step.result as u128)
                    .expect("ledger Counter fits Uint<64>")),
                Type::Unsigned {
                    max: u64::MAX.to_string(),
                },
                false,
            ))
        }
        Expr::SetMember {
            field,
            index,
            value,
        } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            if declaration.index != *index {
                return Err(RenderError::InvalidLedgerIndex(*index));
            }
            let LedgerFieldKind::Set { ty } = &declaration.declaration else {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            };
            let (item, actual, witness_effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            if actual != *ty {
                return Err(RenderError::TypeMismatch {
                    expected: ty.clone(),
                    actual,
                });
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            let item = retained_value(item, ty);
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.member(context, #item)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((
                syn::parse_quote!(#step.result),
                Type::Boolean,
                witness_effect,
            ))
        }
        Expr::NestedMapLookup {
            field,
            index,
            outer,
            inner,
        } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            if declaration.index != *index {
                return Err(RenderError::InvalidLedgerIndex(*index));
            }
            let LedgerFieldKind::Map {
                key: outer_ty,
                value: child,
            } = &declaration.declaration
            else {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            };
            let Type::LedgerMap {
                key: inner_ty,
                value: leaf,
            } = child
            else {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            };
            for ty in [outer_ty, inner_ty, leaf] {
                if !crate::recorded::map_cell_type(ty) {
                    environment.refused(value);
                    return Err(RenderError::UnsupportedLedgerValueType(ty.clone()));
                }
            }
            // Lnodisclose binds complex terminal arguments before path
            // arguments. Keep that order if an IR caller supplies effects.
            let mut render_key = |source, expected: &Type| {
                let (key, actual, witness) = render_state_expression_observed(
                    source,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                if actual != *expected {
                    environment.refused(source);
                    return Err(RenderError::TypeMismatch {
                        expected: expected.clone(),
                        actual,
                    });
                }
                let name =
                    syn::Ident::new(&format!("__compact_key_{}", *next_temp), Span::call_site());
                *next_temp += 1;
                let key = retained_value(key, expected);
                statements.push(syn::parse_quote!(let #name = #key;));
                Ok((name, witness))
            };
            let (inner, inner_witness) = render_key(inner, inner_ty)?;
            let (outer, outer_witness) = render_key(outer, outer_ty)?;
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.lookup_child(context, #outer, #inner)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((
                syn::parse_quote!(#step.result),
                leaf.as_ref().clone(),
                inner_witness || outer_witness,
            ))
        }
        Expr::MerkleCheckRoot { field, index, root }
        | Expr::HistoricMerkleCheckRoot { field, index, root } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            let historic = match declaration.declaration {
                LedgerFieldKind::MerkleTree { .. } => false,
                LedgerFieldKind::HistoricMerkleTree { .. } => true,
                _ => return Err(RenderError::UnknownLedgerField(field.clone())),
            };
            if declaration.index != *index
                || historic != matches!(value, Expr::HistoricMerkleCheckRoot { .. })
            {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            }
            let (root, actual, witness_effect) = render_state_expression_observed(
                root,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let expected = Type::Struct {
                name: "MerkleTreeDigest".into(),
                fields: vec![StructField {
                    name: "field".into(),
                    ty: Type::Field,
                }],
            };
            if actual != expected {
                return Err(RenderError::TypeMismatch { expected, actual });
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.check_root(context, #root)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((
                syn::parse_quote!(#step.result),
                Type::Boolean,
                witness_effect,
            ))
        }
        Expr::ListLength { field, index } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            if !matches!(declaration.declaration, LedgerFieldKind::List { .. })
                || declaration.index != *index
            {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.length(context)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((
                syn::parse_quote!(
                    runtime::BoundedUint::<18446744073709551615>::new(#step.result as u128)
                        .expect("ledger List length fits Uint<64>")
                ),
                Type::Unsigned {
                    max: u64::MAX.to_string(),
                },
                false,
            ))
        }
        Expr::ListIsEmpty { field, index } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            if !matches!(declaration.declaration, LedgerFieldKind::List { .. })
                || declaration.index != *index
            {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.is_empty(context)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((syn::parse_quote!(#step.result), Type::Boolean, false))
        }
        Expr::ListHead { field, index, ty } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            let LedgerFieldKind::List { ty: element } = &declaration.declaration else {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            };
            if declaration.index != *index || *ty != list_head_result_type(element, ty) {
                return Err(RenderError::TypeMismatch {
                    expected: list_head_result_type(element, ty),
                    actual: ty.clone(),
                });
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let slot = ident(&declaration.id)?;
            let result_ty = rust_type(ty)?;
            statements.push(syn::parse_quote!(
                let #step = crate::ledger_slots::#slot.head::<#result_ty, _, _>(context)?;
            ));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((syn::parse_quote!(#step.result), ty.clone(), false))
        }
        Expr::SetSize { field, index } | Expr::MapSize { field, index } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            let (valid_kind, use_slot) = match (value, &declaration.declaration) {
                (Expr::SetSize { .. }, LedgerFieldKind::Set { .. }) => (true, true),
                (Expr::MapSize { .. }, LedgerFieldKind::Map { key, value }) => {
                    (true, map_slot_types(key, value)?.is_some())
                }
                _ => (false, false),
            };
            if !valid_kind || declaration.index != *index {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            if use_slot {
                let slot = ident(&declaration.id)?;
                statements.push(syn::parse_quote!(
                    let #step = crate::ledger_slots::#slot.size(context)?;
                ));
            } else {
                let path = ledger_path_expr(declaration);
                statements.push(syn::parse_quote!(
                    let #step = context.size_map(#path)?;
                ));
            }
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            let message = if matches!(value, Expr::SetSize { .. }) {
                "ledger Set size fits Uint<64>"
            } else {
                "ledger Map size fits Uint<64>"
            };
            Ok((
                syn::parse_quote!(
                    runtime::BoundedUint::<18446744073709551615>::new(#step.result as u128)
                        .expect(#message)
                ),
                Type::Unsigned {
                    max: u64::MAX.to_string(),
                },
                false,
            ))
        }
        Expr::SetIsEmpty { field, index } | Expr::MapIsEmpty { field, index } => {
            let declaration = ledger_fields
                .get(field.as_str())
                .ok_or_else(|| RenderError::UnknownLedgerField(field.clone()))?;
            let (valid_kind, use_slot) = match (value, &declaration.declaration) {
                (Expr::SetIsEmpty { .. }, LedgerFieldKind::Set { .. }) => (true, true),
                (Expr::MapIsEmpty { .. }, LedgerFieldKind::Map { key, value }) => {
                    (true, map_slot_types(key, value)?.is_some())
                }
                _ => (false, false),
            };
            if !valid_kind || declaration.index != *index {
                return Err(RenderError::UnknownLedgerField(field.clone()));
            }
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            if use_slot {
                let slot = ident(&declaration.id)?;
                statements.push(syn::parse_quote!(
                    let #step = crate::ledger_slots::#slot.is_empty(context)?;
                ));
            } else {
                let path = ledger_path_expr(declaration);
                statements.push(syn::parse_quote!(
                    let #step = context.is_empty_map(#path)?;
                ));
            }
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((syn::parse_quote!(#step.result), Type::Boolean, false))
        }
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

// Same-owner operation family; recursive operands return through the small dispatcher.
fn render_call_operation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    let source = value;
    let witnesses = environment.witnesses;
    let circuits = environment.circuits;
    let stateful_circuits = environment.stateful_circuits;
    match value {
        Expr::Call { name, arguments } => {
            let (formal_parameters, result, stateful, callee_uses_witness, callee_emits_native) =
                if let Some(callee) = stateful_circuits.get(name.as_str()) {
                    let effect = circuit_uses_witness_observed(
                        callee,
                        stateful_circuits,
                        &mut HashSet::new(),
                        Some(RefusalSite::field(Owner::Expr(source), "name")),
                        environment.observer,
                    )?;
                    let native = circuit_emits_native_private_output_observed(
                        callee,
                        stateful_circuits,
                        &mut HashSet::new(),
                        Some(RefusalSite::field(Owner::Expr(source), "name")),
                        environment.observer,
                    )?;
                    (&callee.parameters, &callee.result, true, effect, native)
                } else {
                    let callee = circuits.get(name.as_str()).ok_or_else(|| {
                        environment.refused(source);
                        RenderError::UnknownCircuit(name.clone())
                    })?;
                    (&callee.parameters, &callee.result, false, false, false)
                };
            if arguments.len() != formal_parameters.len() {
                environment.refused(source);
                return Err(RenderError::ArgumentCount {
                    circuit: name.clone(),
                    expected: formal_parameters.len(),
                    actual: arguments.len(),
                });
            }
            let mut rendered_arguments = Vec::<syn::Expr>::with_capacity(arguments.len());
            let mut witness_effect = false;
            for (argument, parameter) in arguments.iter().zip(formal_parameters) {
                let (rendered, actual, effect) = render_state_expression_observed(
                    argument,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                if actual != parameter.ty {
                    environment.refused(argument);
                    return Err(RenderError::TypeMismatch {
                        expected: parameter.ty.clone(),
                        actual,
                    });
                }
                let argument_name = syn::Ident::new(
                    &format!("__compact_call_argument_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                statements.push(syn::parse_quote!(let #argument_name = #rendered;));
                rendered_arguments.push(syn::parse_quote!(#argument_name));
                witness_effect |= effect;
            }
            let name = ident(name)?;
            if stateful {
                let step =
                    syn::Ident::new(&format!("__compact_call_{}", *next_temp), Span::call_site());
                *next_temp += 1;
                if callee_uses_witness {
                    statements.push(syn::parse_quote!(
                        let #step = #name(context, witnesses, #(#rendered_arguments),*)?;
                    ));
                } else {
                    statements.push(syn::parse_quote!(
                        let #step = #name(context, #(#rendered_arguments),*)?;
                    ));
                }
                if callee_uses_witness || callee_emits_native {
                    statements.push(syn::parse_quote!(
                        private_transcript_outputs.extend(#step.private_transcript_outputs);
                    ));
                }
                statements.push(syn::parse_quote!(context = #step.context;));
                statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
                *query_effect = true;
                Ok((
                    syn::parse_quote!(#step.result),
                    result.clone(),
                    witness_effect || callee_uses_witness,
                ))
            } else {
                Ok((
                    syn::parse_quote!(crate::pure_circuits::#name(#(#rendered_arguments),*)?),
                    result.clone(),
                    witness_effect,
                ))
            }
        }
        Expr::WitnessCall { name, arguments } => {
            let declaration = witnesses.get(name.as_str()).ok_or_else(|| {
                environment.refused(source);
                RenderError::UnknownWitness(name.clone())
            })?;
            if arguments.len() != declaration.parameters.len() {
                environment.refused(source);
                return Err(RenderError::ArgumentCount {
                    circuit: name.clone(),
                    expected: declaration.parameters.len(),
                    actual: arguments.len(),
                });
            }
            let mut rendered_arguments = Vec::<syn::Expr>::with_capacity(arguments.len());
            for (argument, parameter) in arguments.iter().zip(&declaration.parameters) {
                let (rendered, actual, _) = render_state_expression_observed(
                    argument,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                if actual != parameter.ty {
                    environment.refused(argument);
                    return Err(RenderError::TypeMismatch {
                        expected: parameter.ty.clone(),
                        actual,
                    });
                }
                let argument_name = syn::Ident::new(
                    &format!("__compact_argument_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                statements.push(syn::parse_quote!(let #argument_name = #rendered;));
                rendered_arguments.push(syn::parse_quote!(#argument_name));
            }
            let index = *next_temp;
            *next_temp += 1;
            let witness_name = ident(name)?;
            let private_name = syn::Ident::new(
                &format!("__compact_next_private_{index}"),
                Span::call_site(),
            );
            let value_name =
                syn::Ident::new(&format!("__compact_witness_{index}"), Span::call_site());
            let meter_name = syn::Ident::new(
                &format!("__compact_witness_meter_{index}"),
                Span::call_site(),
            );
            statements.push(syn::parse_quote! {
                let #meter_name = runtime::context::WitnessReadMeter::new(&context);
            });
            statements.push(syn::parse_quote! {
                let (#private_name, #value_name) = witnesses.#witness_name(
                    context.witness_context_with(LedgerView {
                        state: context.query.state.get_ref(),
                        meter: &#meter_name,
                    }),
                    #(#rendered_arguments),*
                )?;
            });
            statements.push(syn::parse_quote!(total_cost += #meter_name.gas_cost();));
            statements.push(syn::parse_quote!(context.private_state = #private_name;));
            let transcript_value =
                retained_value(syn::parse_quote!(#value_name), &declaration.result);
            let transcript_value =
                crate::hash_input::private_output(transcript_value, &declaration.result);
            statements.push(syn::parse_quote! {
                private_transcript_outputs.push(#transcript_value);
            });
            Ok((
                syn::parse_quote!(#value_name),
                declaration.result.clone(),
                true,
            ))
        }
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

// Same-owner operation family; recursive operands return through the small dispatcher.
fn render_effect_operation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::KernelBalance { token }
        | Expr::KernelBalanceLessThan { token, .. }
        | Expr::KernelBalanceGreaterThan { token, .. } => {
            let (rendered, actual, mut witness_effect) = render_state_expression_observed(
                token,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let expected = token_type();
            if !same_either_instantiation(&actual, &expected) {
                return Err(RenderError::TypeMismatch { expected, actual });
            }
            let token_name = syn::Ident::new(
                &format!("__compact_balance_token_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #token_name = #rendered;));
            let key: syn::Expr = syn::parse_quote!(runtime::ledger::token_type_from_compact(
                #token_name.is_left, #token_name.left, #token_name.right
            ));
            let step = syn::Ident::new(
                &format!("__compact_balance_step_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let call: syn::Expr = match value {
                Expr::KernelBalance { .. } => syn::parse_quote!(context.kernel_balance(#key)?),
                Expr::KernelBalanceLessThan { amount, .. }
                | Expr::KernelBalanceGreaterThan { amount, .. } => {
                    let (amount_expr, actual, effect) = render_state_expression_observed(
                        amount,
                        parameters,
                        statements,
                        next_temp,
                        query_effect,
                        environment,
                    )?;
                    let expected = Type::Unsigned {
                        max: u128::MAX.to_string(),
                    };
                    if actual != expected {
                        return Err(RenderError::TypeMismatch { expected, actual });
                    }
                    witness_effect |= effect;
                    if matches!(value, Expr::KernelBalanceLessThan { .. }) {
                        syn::parse_quote!(context.kernel_balance_less_than(#key, (#amount_expr).value())?)
                    } else {
                        syn::parse_quote!(context.kernel_balance_greater_than(#key, (#amount_expr).value())?)
                    }
                }
                _ => unreachable!(),
            };
            statements.push(syn::parse_quote!(let #step = #call;));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            if matches!(value, Expr::KernelBalance { .. }) {
                let max = syn::LitInt::new(&u128::MAX.to_string(), Span::call_site());
                Ok((
                    syn::parse_quote!(runtime::BoundedUint::<#max>::new(#step.result)
                    .expect("Kernel balance fits Uint<128>")),
                    Type::Unsigned {
                        max: u128::MAX.to_string(),
                    },
                    witness_effect,
                ))
            } else {
                Ok((
                    syn::parse_quote!(#step.result),
                    Type::Boolean,
                    witness_effect,
                ))
            }
        }
        Expr::KernelBlockTimeLessThan { bound } | Expr::KernelBlockTimeGreaterThan { bound } => {
            statements.push(syn::parse_quote!(
                const _: [(); 1] = [(); runtime::BLOCK_TIME_API_VERSION as usize];
            ));
            let (bound_expr, actual, witness_effect) = render_state_expression_observed(
                bound,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let expected = Type::Unsigned {
                max: u64::MAX.to_string(),
            };
            if actual != expected {
                return Err(RenderError::TypeMismatch { expected, actual });
            }
            let step = syn::Ident::new(
                &format!("__compact_block_time_step_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            let call: syn::Expr = if matches!(value, Expr::KernelBlockTimeLessThan { .. }) {
                syn::parse_quote!(context.kernel_block_time_less_than((#bound_expr).value() as u64)?)
            } else {
                syn::parse_quote!(context.kernel_block_time_greater_than((#bound_expr).value() as u64)?)
            };
            statements.push(syn::parse_quote!(let #step = #call;));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((
                syn::parse_quote!(#step.result),
                Type::Boolean,
                witness_effect,
            ))
        }
        Expr::KernelSelf { ty } => {
            let expected = crate::ir::contract_address_type();
            if *ty != expected {
                return Err(RenderError::TypeMismatch {
                    expected,
                    actual: ty.clone(),
                });
            }
            let ty_syntax = rust_type(ty)?;
            let step = syn::Ident::new(
                &format!("__compact_query_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #step = context.kernel_self()?;));
            statements.push(syn::parse_quote!(context = #step.context;));
            statements.push(syn::parse_quote!(total_cost += #step.gas_cost;));
            *query_effect = true;
            Ok((
                syn::parse_quote!(#ty_syntax {
                    bytes: runtime::ledger::contract_address_bytes(&#step.result),
                }),
                ty.clone(),
                false,
            ))
        }
        Expr::KernelUnshieldedEffect {
            effect,
            key,
            recipient,
            amount,
        } => {
            let expected_key = if *effect == KernelUnshieldedEffectKind::Mint {
                Type::Bytes { length: 32 }
            } else {
                token_type()
            };
            let expected_amount = Type::Unsigned {
                max: if *effect == KernelUnshieldedEffectKind::Mint {
                    u64::MAX.to_string()
                } else {
                    u128::MAX.to_string()
                },
            };
            if recipient.is_some() != (*effect == KernelUnshieldedEffectKind::Claim) {
                return Err(RenderError::UnsupportedStatefulCall(
                    "unshielded claim requires exactly one recipient".into(),
                ));
            }
            let mut operands: Vec<(&Expr, Type)> = vec![(key, expected_key)];
            if let Some(recipient) = recipient {
                operands.push((recipient, unshielded_recipient_type()));
            }
            operands.push((amount, expected_amount));
            let mut names = Vec::with_capacity(operands.len());
            let mut witness_effect = false;
            for (index, (operand, expected)) in operands.into_iter().enumerate() {
                let (rendered, actual, observed_effect) = render_state_expression_observed(
                    operand,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                let either = (index == 0 && *effect != KernelUnshieldedEffectKind::Mint)
                    || (index == 1 && *effect == KernelUnshieldedEffectKind::Claim);
                if !(actual == expected
                    || (either && same_either_instantiation(&actual, &expected)))
                {
                    return Err(RenderError::TypeMismatch { expected, actual });
                }
                witness_effect |= observed_effect;
                let name = syn::Ident::new(
                    &format!("__compact_kernel_arg_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                statements.push(syn::parse_quote!(let #name = #rendered;));
                names.push(name);
            }
            let key = &names[0];
            let amount = names.last().expect("validated kernel argument arity");
            let token: syn::Expr = syn::parse_quote!(runtime::ledger::token_type_from_compact(
                #key.is_left, #key.left, #key.right
            ));
            let call: syn::Expr = match effect {
                KernelUnshieldedEffectKind::Mint => syn::parse_quote!(
                    context.kernel_mint_unshielded(
                        runtime::ledger::HashOutput(#key.into_array()), (#amount).value() as u64
                    )?
                ),
                KernelUnshieldedEffectKind::Inputs => syn::parse_quote!(
                    context.kernel_inc_unshielded_inputs(#token, (#amount).value() as u128)?
                ),
                KernelUnshieldedEffectKind::Outputs => syn::parse_quote!(
                    context.kernel_inc_unshielded_outputs(#token, (#amount).value() as u128)?
                ),
                KernelUnshieldedEffectKind::Claim => {
                    let address = &names[1];
                    syn::parse_quote!(context.kernel_claim_unshielded_coin_spend(
                        #token,
                        runtime::ledger::unshielded_recipient_from_compact(
                            #address.is_left, #address.left.bytes, #address.right.bytes
                        ),
                        (#amount).value() as u128
                    )?)
                }
            };
            statements.push(syn::parse_quote!(let step = #call;));
            statements.push(syn::parse_quote!(context = step.context;));
            statements.push(syn::parse_quote!(total_cost += step.gas_cost;));
            *query_effect = true;
            Ok((syn::parse_quote!(()), Type::Unit, witness_effect))
        }
        Expr::EmitShieldedSpend { value: argument }
        | Expr::EmitShieldedBurn { value: argument }
        | Expr::EmitShieldedMint { value: argument }
        | Expr::EmitShieldedReceive { value: argument }
        | Expr::EmitUnshieldedSpend { value: argument }
        | Expr::EmitUnshieldedReceive { value: argument }
        | Expr::EmitUnshieldedMint { value: argument }
        | Expr::EmitUnshieldedBurn { value: argument }
        | Expr::EmitMisc { value: argument }
        | Expr::EmitPaused { value: argument }
        | Expr::EmitUnpaused { value: argument }
        | Expr::KernelClaim {
            value: argument, ..
        }
        | Expr::KernelMintShielded {
            domain: argument, ..
        } => {
            let (rendered, actual, mut witness_effect) = render_state_expression_observed(
                argument,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let length = match value {
                Expr::EmitShieldedBurn { .. } => 49,
                Expr::EmitShieldedMint { .. } => 81,
                Expr::EmitShieldedReceive { .. } => 578,
                Expr::EmitUnshieldedSpend { .. } => 145,
                Expr::EmitUnshieldedReceive { .. } => 145,
                Expr::EmitUnshieldedMint { .. } => 80,
                Expr::EmitUnshieldedBurn { .. } => 113,
                Expr::EmitMisc { .. } => 288,
                Expr::EmitPaused { .. } | Expr::EmitUnpaused { .. } => 0,
                _ => 32,
            };
            let expected = Type::Bytes { length };
            if actual != expected {
                return Err(RenderError::TypeMismatch { expected, actual });
            }
            let name = syn::Ident::new(
                &format!("__compact_kernel_arg_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #name = #rendered;));
            let call: syn::Expr = match value {
                Expr::EmitShieldedSpend { .. } => {
                    syn::parse_quote!(context.emit_shielded_spend(#name)?)
                }
                Expr::EmitShieldedBurn { .. } => {
                    syn::parse_quote!(context.emit_shielded_burn(#name)?)
                }
                Expr::EmitShieldedMint { .. } => {
                    syn::parse_quote!(context.emit_shielded_mint(#name)?)
                }
                Expr::EmitShieldedReceive { .. } => {
                    syn::parse_quote!(context.emit_shielded_receive(#name)?)
                }
                Expr::EmitUnshieldedSpend { .. } => {
                    syn::parse_quote!(context.emit_unshielded_spend(#name)?)
                }
                Expr::EmitUnshieldedReceive { .. } => {
                    syn::parse_quote!(context.emit_unshielded_receive(#name)?)
                }
                Expr::EmitUnshieldedMint { .. } => {
                    syn::parse_quote!(context.emit_unshielded_mint(#name)?)
                }
                Expr::EmitUnshieldedBurn { .. } => {
                    syn::parse_quote!(context.emit_unshielded_burn(#name)?)
                }
                Expr::EmitMisc { .. } => {
                    syn::parse_quote!(context.emit_misc(#name)?)
                }
                Expr::EmitPaused { .. } => {
                    syn::parse_quote!(context.emit_paused(#name)?)
                }
                Expr::EmitUnpaused { .. } => {
                    syn::parse_quote!(context.emit_unpaused(#name)?)
                }
                Expr::KernelClaim { claim, .. } => {
                    use crate::ir::KernelClaimKind;
                    let (method, carrier) = match claim {
                        KernelClaimKind::Nullifier => {
                            ("kernel_claim_zswap_nullifier", "CoinNullifier")
                        }
                        KernelClaimKind::CoinSpend => {
                            ("kernel_claim_zswap_coin_spend", "CoinCommitment")
                        }
                        KernelClaimKind::CoinReceive => {
                            ("kernel_claim_zswap_coin_receive", "CoinCommitment")
                        }
                    };
                    let method = ident(method)?;
                    let carrier = ident(carrier)?;
                    syn::parse_quote!(context.#method(runtime::ledger::#carrier(runtime::ledger::HashOutput(#name.into_array())))?)
                }
                Expr::KernelMintShielded { amount, .. } => {
                    let (rendered, actual, effect) = render_state_expression_observed(
                        amount,
                        parameters,
                        statements,
                        next_temp,
                        query_effect,
                        environment,
                    )?;
                    let expected = Type::Unsigned {
                        max: u64::MAX.to_string(),
                    };
                    if actual != expected {
                        return Err(RenderError::TypeMismatch { expected, actual });
                    }
                    witness_effect |= effect;
                    syn::parse_quote!(context.kernel_mint_shielded(runtime::ledger::HashOutput(#name.into_array()),(#rendered).value() as u64)?)
                }
                _ => unreachable!(),
            };
            statements.push(syn::parse_quote!(let step = #call;));
            statements.push(syn::parse_quote!(context = step.context;));
            statements.push(syn::parse_quote!(total_cost += step.gas_cost;));
            *query_effect = true;
            Ok((syn::parse_quote!(()), Type::Unit, witness_effect))
        }
        Expr::CreateZswapInput { coin } | Expr::CreateZswapOutput { coin, .. } => {
            let is_input = matches!(value, Expr::CreateZswapInput { .. });
            let (rendered, actual, mut witness_effect) = render_state_expression_observed(
                coin,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let expected = if is_input {
                qualified_coin_type()
            } else {
                shielded_coin_type()
            };
            if actual != expected {
                return Err(RenderError::TypeMismatch { expected, actual });
            }
            let coin_name = syn::Ident::new(
                &format!("__compact_zswap_coin_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #coin_name = #rendered;));
            let info: syn::Expr = syn::parse_quote!(runtime::ledger::coin_info_from_compact(#coin_name.nonce,#coin_name.color,#coin_name.value.value()));
            if let Expr::CreateZswapOutput { recipient, .. } = value {
                let (rendered, actual, effect) = render_state_expression_observed(
                    recipient,
                    parameters,
                    statements,
                    next_temp,
                    query_effect,
                    environment,
                )?;
                let expected = shielded_recipient_type();
                if actual != expected {
                    return Err(RenderError::TypeMismatch { expected, actual });
                }
                witness_effect |= effect;
                let recipient_name = syn::Ident::new(
                    &format!("__compact_zswap_recipient_{}", *next_temp),
                    Span::call_site(),
                );
                *next_temp += 1;
                statements.push(syn::parse_quote!(let #recipient_name = #rendered;));
                statements.push(syn::parse_quote!(context.create_zswap_output(#info, runtime::ledger::coin_recipient_from_compact(#recipient_name.is_left,#recipient_name.left.bytes,#recipient_name.right.bytes))?;));
            } else {
                statements.push(syn::parse_quote!(context.create_zswap_input((#info).qualify(#coin_name.mt_index.value() as u64));));
            }
            statements.push(syn::parse_quote!(private_transcript_outputs.push(runtime::fab::AlignedValue::from(()));));
            *query_effect = true;
            Ok((syn::parse_quote!(()), Type::Unit, witness_effect))
        }
        Expr::NativeWitnessCall {
            builtin: NativeWitnessBuiltin::OwnPublicKey,
        } => {
            let value_name = syn::Ident::new(
                &format!("__compact_native_key_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote! {
                let #value_name = context.own_coin_public_key()?;
            });
            statements.push(syn::parse_quote! {
                private_transcript_outputs.extend([runtime::fab::AlignedValue::from(#value_name)]);
            });
            Ok((
                syn::parse_quote!(crate::types::ZswapCoinPublicKey { bytes: runtime::FixedBytes::new(#value_name) }),
                NativeWitnessBuiltin::OwnPublicKey.result_type(),
                false,
            ))
        }
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

// Same-owner operation family; recursive operands return through the small dispatcher.
fn render_conversion_operation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::Coerce { value, ty } => {
            let (rendered, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            Ok((
                coerce_expression(rendered, &actual, ty, 0)?,
                ty.clone(),
                effect,
            ))
        }
        Expr::FieldCast { value } => {
            let (value, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let Type::Unsigned { max } = &actual else {
                return Err(RenderError::ExpectedUnsigned(actual));
            };
            let rendered = match unsigned_maximum(max)? {
                UnsignedMaximum::Small(_) => {
                    syn::parse_quote!(runtime::Field::from((#value).value()))
                }
                UnsignedMaximum::Wide { .. } => syn::parse_quote!((#value).as_field()),
            };
            Ok((rendered, Type::Field, effect))
        }
        Expr::FieldToBytes32 { value } => {
            let (rendered, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            if actual != Type::Field {
                return Err(RenderError::TypeMismatch {
                    expected: Type::Field,
                    actual,
                });
            }
            Ok((
                field_to_bytes_32_syntax(rendered),
                Type::Bytes { length: 32 },
                effect,
            ))
        }
        Expr::VectorToBytes { .. }
        | Expr::BytesToVector { .. }
        | Expr::UintToBytes { .. }
        | Expr::WideUintToBytes { .. }
        | Expr::BytesToField { .. }
        | Expr::BytesToUint { .. }
        | Expr::BytesZeroPad { .. }
        | Expr::BytesFromChunks { .. }
        | Expr::BytesSlice { .. } => {
            let (value, operation) = FixedBytesConversion::from_expression(value);
            let operation = operation?;
            let (rendered, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let ty = operation.result_type(&actual)?;
            Ok((
                crate::value_lowering::fixed_bytes_conversion_syntax(rendered, &operation),
                ty,
                effect,
            ))
        }
        Expr::JubjubCast { value, ty } => {
            let (rendered, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let cast = JubjubCast::check(&actual, ty)?;
            Ok((
                crate::value_lowering::jubjub_cast_syntax(rendered, cast),
                ty.clone(),
                effect,
            ))
        }
        Expr::EnumCast { value, ty } => {
            let (rendered, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let cast = crate::pure_semantics::conversion::EnumCast::check(&actual, ty)?;
            Ok((
                crate::value_lowering::enum_cast_syntax(rendered, cast),
                ty.clone(),
                effect,
            ))
        }
        Expr::Secp256k1BytesCast { value, ty } => {
            let (rendered, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let cast = Secp256k1BytesCast::check(&actual, ty)?;
            Ok((
                secp256k1_bytes_cast_syntax(rendered, cast),
                ty.clone(),
                effect,
            ))
        }
        Expr::UnsignedCast { max, value } => {
            unsigned_maximum(max)?;
            let (rendered, actual, effect) = render_state_expression_observed(
                value,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let Type::Unsigned { max: source_max } = actual else {
                return Err(RenderError::TypeMismatch {
                    expected: Type::Unsigned { max: max.clone() },
                    actual,
                });
            };
            Ok((
                unsigned_cast_syntax(rendered, &source_max, max)?,
                Type::Unsigned { max: max.clone() },
                effect,
            ))
        }
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

// Same-owner operation family; recursive operands return through the small dispatcher.
fn render_arithmetic_operation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::Secp256k1Neg { .. }
        | Expr::Secp256k1Inv { .. }
        | Expr::Secp256k1PointX { .. }
        | Expr::Secp256k1PointY { .. } => {
            let (kind, input) = Secp256k1Unary::from_expression(value).unwrap();
            let (rendered, ty, effect) = render_state_expression_observed(
                input,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            Ok((
                secp256k1_unary_syntax(kind, rendered),
                kind.result_type(&ty)?,
                effect,
            ))
        }
        Expr::UnsignedAdd { max, left, right }
        | Expr::UnsignedSubtract { max, left, right }
        | Expr::UnsignedMultiply { max, left, right } => {
            let (left, left_ty, left_effect) = render_state_expression_observed(
                left,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let Type::Unsigned { max: left_max } = left_ty else {
                return Err(RenderError::TypeMismatch {
                    expected: Type::Unsigned { max: max.clone() },
                    actual: left_ty,
                });
            };
            let left_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #left_name = #left;));
            let (right, right_ty, right_effect) = render_state_expression_observed(
                right,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let Type::Unsigned { max: right_max } = right_ty else {
                return Err(RenderError::TypeMismatch {
                    expected: Type::Unsigned { max: max.clone() },
                    actual: right_ty,
                });
            };
            let right_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #right_name = #right;));
            Ok((
                unsigned_arithmetic_syntax(
                    value,
                    syn::parse_quote!(#left_name),
                    syn::parse_quote!(#right_name),
                    &left_max,
                    &right_max,
                    max,
                )?,
                Type::Unsigned { max: max.clone() },
                left_effect || right_effect,
            ))
        }
        Expr::Add { left, right }
        | Expr::Subtract { left, right }
        | Expr::Multiply { left, right } => {
            let (left, left_ty, left_effect) = render_state_expression_observed(
                left,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            check_field_arithmetic_operand(&left_ty)?;
            let left_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #left_name = #left;));
            let (right, right_ty, right_effect) = render_state_expression_observed(
                right,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            check_field_arithmetic_pair(&left_ty, &right_ty)?;
            let right_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #right_name = #right;));
            let rendered = match value {
                Expr::Add { .. } => syn::parse_quote!(#left_name + #right_name),
                Expr::Subtract { .. } => syn::parse_quote!(#left_name - #right_name),
                Expr::Multiply { .. } => syn::parse_quote!(#left_name * #right_name),
                _ => unreachable!(),
            };
            Ok((rendered, left_ty, left_effect || right_effect))
        }
        Expr::Equal { left, right } | Expr::NotEqual { left, right } => {
            let (left, mut left_ty, left_effect) = render_state_expression_observed(
                left,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let left_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            if left_ty == Type::Unit {
                statements.push(syn::parse_quote!(let _: () = #left;));
            } else {
                statements.push(syn::parse_quote!(let #left_name = #left;));
            }
            let (mut right, mut right_ty, right_effect) = render_state_expression_observed(
                right,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            // The left operand is already evaluated and bound before the right
            // operand's statements. Normalize only the outer aggregate carrier;
            // checked coercion consumes that binding (or the lowered right
            // expression) without visiting either source child again.
            let mut left = syn::parse_quote!(#left_name);
            if crate::pure_semantics::coercion::exact_tuple_vector_carrier(&left_ty, &right_ty)? {
                left = coerce_expression(left, &left_ty, &right_ty, 0)?;
                left_ty = right_ty.clone();
            } else if crate::pure_semantics::coercion::exact_tuple_vector_carrier(
                &right_ty, &left_ty,
            )? {
                right = coerce_expression(right, &right_ty, &left_ty, 0)?;
                right_ty = left_ty.clone();
            }
            if right_ty != left_ty {
                return Err(RenderError::TypeMismatch {
                    expected: left_ty,
                    actual: right_ty,
                });
            }
            let operation = if matches!(value, Expr::Equal { .. }) {
                native_representation::Operation::Equal
            } else {
                native_representation::Operation::NotEqual
            };
            native_representation::check_tuple_traits(operation, &left_ty)?;
            let negated = matches!(value, Expr::NotEqual { .. });
            let rendered = if let Some(result) =
                crate::pure_semantics::arithmetic::unit_equality_result(&left_ty, negated)
            {
                // Both operands have the single Unit value, but their native
                // evaluations still precede the constant comparison result.
                statements.push(syn::parse_quote!(let _: () = #right;));
                syn::parse_quote!(#result)
            } else {
                // A nested comparison is a valid Boolean operand, but parsing
                // interpolated tokens as a new expression treats it as a
                // chained comparison. Keep the child's syntax tree intact.
                syn::Expr::Binary(syn::ExprBinary {
                    attrs: vec![],
                    left: Box::new(left),
                    op: if negated {
                        syn::BinOp::Ne(syn::token::Ne::default())
                    } else {
                        syn::BinOp::Eq(syn::token::EqEq::default())
                    },
                    right: Box::new(right),
                })
            };
            Ok((rendered, Type::Boolean, left_effect || right_effect))
        }
        Expr::Compare {
            operator,
            left,
            right,
        } => {
            let (left, left_ty, left_effect) = render_state_expression_observed(
                left,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let Type::Unsigned { max } = &left_ty else {
                return Err(RenderError::ExpectedUnsigned(left_ty));
            };
            if matches!(unsigned_maximum(max)?, UnsignedMaximum::Wide { .. }) {
                return Err(RenderError::UnsupportedWideUnsignedOperation {
                    operation: "ordered comparison",
                    max: max.clone(),
                });
            }
            let left_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #left_name = #left;));
            let (right, right_ty, right_effect) = render_state_expression_observed(
                right,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let Type::Unsigned { max } = &right_ty else {
                return Err(RenderError::ExpectedUnsigned(right_ty));
            };
            if matches!(unsigned_maximum(max)?, UnsignedMaximum::Wide { .. }) {
                return Err(RenderError::UnsupportedWideUnsignedOperation {
                    operation: "ordered comparison",
                    max: max.clone(),
                });
            }
            let rendered = match operator {
                ComparisonOperator::Less => syn::parse_quote!(#left_name.value() < #right.value()),
                ComparisonOperator::LessEqual => {
                    syn::parse_quote!(#left_name.value() <= #right.value())
                }
                ComparisonOperator::Greater => {
                    syn::parse_quote!(#left_name.value() > #right.value())
                }
                ComparisonOperator::GreaterEqual => {
                    syn::parse_quote!(#left_name.value() >= #right.value())
                }
            };
            Ok((rendered, Type::Boolean, left_effect || right_effect))
        }
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

// Same-owner operation family; recursive operands return through the small dispatcher.
fn render_assertion_operation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::Assert { condition, message } => {
            let (condition, actual, effect) = render_state_expression_observed(
                condition,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            if actual != Type::Boolean {
                return Err(RenderError::TypeMismatch {
                    expected: Type::Boolean,
                    actual,
                });
            }
            // Parse the fixed wrapper before grafting the completed condition.
            // Quoting a deeply nested query expression here traverses it again
            // on the ordinary Rust worker stack.
            let mut rendered: syn::Expr = syn::parse_quote!({
                if !(__compact_assertion_condition_placeholder) {
                    return Err(runtime::CompactError::AssertionFailed(#message.to_owned()));
                }
            });
            let syn::Expr::Block(block) = &mut rendered else {
                unreachable!("assertion wrapper is a block")
            };
            let Some(syn::Stmt::Expr(syn::Expr::If(assertion), _)) = block.block.stmts.first_mut()
            else {
                unreachable!("assertion wrapper starts with an if")
            };
            let syn::Expr::Unary(negated) = assertion.cond.as_mut() else {
                unreachable!("assertion condition is negated")
            };
            let syn::Expr::Paren(grouped) = negated.expr.as_mut() else {
                unreachable!("assertion condition is parenthesized")
            };
            *grouped.expr = condition;
            Ok((rendered, Type::Unit, effect))
        }
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

// Same-owner operation family; recursive operands return through the small dispatcher.
fn render_crypto_operation(
    value: &Expr,
    parameters: &HashMap<&str, (&Type, syn::Ident)>,
    statements: &mut Vec<syn::Stmt>,
    next_temp: &mut usize,
    query_effect: &mut bool,
    environment: &StateExpressionContext<'_, '_>,
) -> Result<(syn::Expr, Type, bool), RenderError> {
    match value {
        Expr::TransientHash { value: input }
        | Expr::PersistentHash { value: input }
        | Expr::Keccak256 { value: input, .. }
        | Expr::Sha512 { value: input }
        | Expr::DegradeToTransient { value: input }
        | Expr::UpgradeFromTransient { value: input }
        | Expr::HashToCurve { value: input }
        | Expr::JubjubPointX { value: input }
        | Expr::JubjubPointY { value: input }
        | Expr::EcNeg { value: input }
        | Expr::JubjubScalarFromNative { value: input } => {
            let (rendered, actual, effect) = render_state_expression_observed(
                input,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let (operation, result): (syn::Path, Type) = match value {
                Expr::TransientHash { .. } => {
                    native_representation::check_tuple_traits(
                        native_representation::Operation::TransientHash,
                        &actual,
                    )?;
                    (syn::parse_quote!(runtime::transient_hash), Type::Field)
                }
                Expr::PersistentHash { .. } => {
                    native_representation::check_tuple_traits(
                        native_representation::Operation::PersistentHash,
                        &actual,
                    )?;
                    (
                        syn::parse_quote!(runtime::persistent_hash),
                        Type::Bytes { length: 32 },
                    )
                }
                Expr::Keccak256 { encoding, .. } => {
                    native_representation::check_tuple_traits(
                        native_representation::Operation::Keccak256(*encoding),
                        &actual,
                    )?;
                    return Ok((
                        crate::pure_native::crypto::render_keccak(rendered, *encoding),
                        Type::Bytes { length: 32 },
                        effect,
                    ));
                }
                Expr::Sha512 { .. } => {
                    native_representation::check_tuple_traits(
                        native_representation::Operation::Sha512,
                        &actual,
                    )?;
                    return Ok((
                        syn::parse_quote!(runtime::sha512(#rendered)?),
                        Type::Bytes { length: 64 },
                        effect,
                    ));
                }
                Expr::DegradeToTransient { .. } => {
                    if actual != (Type::Bytes { length: 32 }) {
                        return Err(RenderError::TypeMismatch {
                            expected: Type::Bytes { length: 32 },
                            actual,
                        });
                    }
                    (
                        syn::parse_quote!(runtime::degrade_to_transient),
                        Type::Field,
                    )
                }
                Expr::UpgradeFromTransient { .. } => {
                    if actual != Type::Field {
                        return Err(RenderError::TypeMismatch {
                            expected: Type::Field,
                            actual,
                        });
                    }
                    (
                        syn::parse_quote!(runtime::upgrade_from_transient),
                        Type::Bytes { length: 32 },
                    )
                }
                Expr::HashToCurve { .. } => {
                    native_representation::check_tuple_traits(
                        native_representation::Operation::HashToCurve,
                        &actual,
                    )?;
                    (syn::parse_quote!(runtime::hash_to_curve), Type::JubjubPoint)
                }
                Expr::JubjubPointX { .. } | Expr::JubjubPointY { .. } | Expr::EcNeg { .. } => {
                    if actual != Type::JubjubPoint {
                        return Err(RenderError::TypeMismatch {
                            expected: Type::JubjubPoint,
                            actual,
                        });
                    }
                    match value {
                        Expr::JubjubPointX { .. } => {
                            (syn::parse_quote!(runtime::jubjub_point_x), Type::Field)
                        }
                        Expr::JubjubPointY { .. } => {
                            (syn::parse_quote!(runtime::jubjub_point_y), Type::Field)
                        }
                        _ => (syn::parse_quote!(runtime::ec_neg), Type::JubjubPoint),
                    }
                }
                Expr::JubjubScalarFromNative { .. } => {
                    if actual != Type::Field {
                        return Err(RenderError::TypeMismatch {
                            expected: Type::Field,
                            actual,
                        });
                    }
                    (
                        syn::parse_quote!(runtime::jubjub_scalar_from_native),
                        Type::Field,
                    )
                }
                _ => unreachable!(),
            };
            let rendered = if matches!(value, Expr::TransientHash { .. } | Expr::HashToCurve { .. })
            {
                crate::hash_input::syntax(rendered, &actual)
            } else {
                rendered
            };
            Ok((syn::parse_quote!(#operation(#rendered)), result, effect))
        }
        Expr::TransientCommit {
            value: input,
            opening,
        }
        | Expr::PersistentCommit {
            value: input,
            opening,
        } => {
            let (input, input_type, input_effect) = render_state_expression_observed(
                input,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let input_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #input_name = #input;));
            let (opening, actual, opening_effect) = render_state_expression_observed(
                opening,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let (expected, operation, result): (Type, syn::Path, Type) = match value {
                Expr::TransientCommit { .. } => (
                    Type::Field,
                    syn::parse_quote!(runtime::transient_commit),
                    Type::Field,
                ),
                Expr::PersistentCommit { .. } => (
                    Type::Bytes { length: 32 },
                    syn::parse_quote!(runtime::persistent_commit),
                    Type::Bytes { length: 32 },
                ),
                _ => unreachable!(),
            };
            if actual != expected {
                return Err(RenderError::TypeMismatch { expected, actual });
            }
            let tuple_operation = if matches!(value, Expr::TransientCommit { .. }) {
                native_representation::Operation::TransientCommit
            } else {
                native_representation::Operation::PersistentCommit
            };
            native_representation::check_tuple_traits(tuple_operation, &input_type)?;
            let input = if matches!(value, Expr::TransientCommit { .. }) {
                crate::hash_input::syntax(syn::parse_quote!(#input_name), &input_type)
            } else {
                syn::parse_quote!(#input_name)
            };
            Ok((
                syn::parse_quote!(#operation(#input, #opening)),
                result,
                input_effect || opening_effect,
            ))
        }
        Expr::EcMulGenerator { scalar } => {
            let (scalar, actual, effect) = render_state_expression_observed(
                scalar,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let (scalar, ty) =
                crate::jubjub_value::Operation::Generator((scalar, actual)).lower()?;
            Ok((scalar, ty, effect))
        }
        Expr::ConstructJubjubPoint { x: left, y: right }
        | Expr::EcAdd { left, right }
        | Expr::EcMul {
            point: left,
            scalar: right,
        } => {
            let (left, actual, left_effect) = render_state_expression_observed(
                left,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let curve = Curve::for_point(&actual);
            let expected_left = if matches!(value, Expr::ConstructJubjubPoint { .. }) {
                Type::Field
            } else {
                curve.point()
            };
            if actual != expected_left {
                return Err(RenderError::TypeMismatch {
                    expected: expected_left,
                    actual,
                });
            }
            let left_name = syn::Ident::new(
                &format!("__compact_value_{}", *next_temp),
                Span::call_site(),
            );
            *next_temp += 1;
            statements.push(syn::parse_quote!(let #left_name = #left;));
            let (right, actual, right_effect) = render_state_expression_observed(
                right,
                parameters,
                statements,
                next_temp,
                query_effect,
                environment,
            )?;
            let (rendered, ty) = match value {
                Expr::ConstructJubjubPoint { .. } => {
                    if actual != Type::Field {
                        return Err(RenderError::TypeMismatch {
                            expected: Type::Field,
                            actual,
                        });
                    }
                    (
                        syn::parse_quote!(runtime::construct_jubjub_point(#left_name, #right)?),
                        Type::JubjubPoint,
                    )
                }
                Expr::EcAdd { .. } => crate::jubjub_value::Operation::Add(
                    (syn::parse_quote!(#left_name), curve.point()),
                    (right, actual),
                )
                .lower()?,
                Expr::EcMul { .. } => crate::jubjub_value::Operation::Multiply(
                    (syn::parse_quote!(#left_name), curve.point()),
                    (right, actual),
                )
                .lower()?,
                _ => unreachable!(),
            };
            Ok((rendered, ty, left_effect || right_effect))
        }
        _ => environment
            .pure_expression(value, parameters)
            .map(|(rendered, ty)| (rendered, ty, false)),
    }
}

#[cfg(test)]
mod tests;

#[cfg(test)]
mod tuple_capabilities;
