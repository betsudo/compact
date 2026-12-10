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

//! One interpreter-polymorphic body over the original checked graph.
//!
//! Circuit success binds or bounded linear Result barriers delimit operands.
//! Neither a later clone/default nor an inactive branch is evaluated after a
//! preceding operation fails; unsupported graphs retain the existing carrier.
use super::functional_lists::FunctionalListSlot;
use super::functional_maps::FunctionalMapSlot;
use super::functional_merkle::FunctionalMerkleSlot;
use super::functional_paths::rust_type;
use super::functional_sets::FunctionalSetSlot;
use super::{
    RecordingGap, declarations::Declarations, functional::FunctionalProgram, invalid, model::*,
};
use crate::{ident, ir::Type};
use quote::{ToTokens, format_ident};

// Bounded body representation after existing graph validation/projection.
mod linear_probe;

/// A logical Cell identity and its authoritative physical declaration.
pub(super) struct FunctionalCellSlot {
    pub id: u32,
    pub declaration: LedgerId,
}

pub(super) struct FunctionalCounterSlot {
    pub id: u32,
    pub declaration: LedgerId,
}

pub(super) struct FunctionalWitness {
    pub id: u32,
    pub declaration: WitnessId,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum FunctionalBodyKind {
    /// Existing consuming Circuit<E, T>; the caller must finish that carrier.
    Circuit,
    /// An actual Result<(E, T)> error boundary; it is never a Circuit.
    LinearResult,
}

pub(super) struct RenderedFunctional {
    pub body_kind: FunctionalBodyKind,
    /// Expects `__compact_executor` and the ordinary `__compact_param_i` inputs.
    /// Its explicit body_kind determines the private success/finish boundary.
    pub body: syn::Expr,
    pub executor_bounds: Vec<syn::TypeParamBound>,
    pub slots: Vec<FunctionalCellSlot>,
    pub counters: Vec<FunctionalCounterSlot>,
    pub maps: Vec<FunctionalMapSlot>,
    pub sets: Vec<FunctionalSetSlot>,
    pub lists: Vec<FunctionalListSlot>,
    pub merkle: Vec<FunctionalMerkleSlot>,
    pub witnesses: Vec<FunctionalWitness>,
}

impl RenderedFunctional {
    /// Exactly one success-only finish, preserving the selected representation.
    /// No public Program, runtime Executor or outcome API changes are required.
    pub(super) fn finished_body(&self) -> syn::Expr {
        let body = &self.body;
        match self.body_kind {
            FunctionalBodyKind::Circuit => syn::parse_quote!((#body).finish()),
            FunctionalBodyKind::LinearResult => syn::parse_quote!({
                let (__compact_finished_executor, __compact_finished_value) = (#body)?;
                Ok::<_, crate::runtime::CompactError>(
                    <E as crate::runtime::functional::Executor>::finish(
                        __compact_finished_executor, __compact_finished_value
                    )
                )
            }),
        }
    }
}

pub(super) fn render(
    program: &FunctionalProgram<'_, '_>,
) -> Result<RenderedFunctional, RecordingGap> {
    match linear_probe::render(program) {
        Ok(linear) => Ok(RenderedFunctional {
            body_kind: FunctionalBodyKind::LinearResult,
            body: linear.body,
            executor_bounds: linear.executor_bounds,
            slots: linear.slots,
            counters: Vec::new(),
            maps: Vec::new(),
            sets: Vec::new(),
            lists: Vec::new(),
            merkle: Vec::new(),
            witnesses: Vec::new(),
        }),
        // Presentation selection never changes the already admitted graph.
        Err(linear_probe::ProbeError::Unsupported { path, reason }) => {
            // Shape diagnostics belong to selection, not the public refusal API.
            // Discard them explicitly before preserving the legacy renderer.
            drop((path, reason));
            render_legacy(program)
        }
        // Preserve genuine shared-renderer failures instead of hiding them.
        Err(linear_probe::ProbeError::Render(error)) => Err(error),
    }
}

pub(super) fn render_legacy(
    program: &FunctionalProgram<'_, '_>,
) -> Result<RenderedFunctional, RecordingGap> {
    let checked = program.checked();
    let mut renderer = Renderer {
        declarations: checked.declarations(),
        slots: Vec::new(),
        counters: Vec::new(),
        maps: Vec::new(),
        sets: Vec::new(),
        lists: Vec::new(),
        merkle: Vec::new(),
        witnesses: Vec::new(),
        executor_bounds: Vec::new(),
    };
    let mut parameters = Vec::<syn::Stmt>::new();
    for (index, parameter) in checked.plan().parameters.iter().enumerate() {
        if parameter.ty != Type::Unit {
            let target = name(parameter);
            let input = format_ident!("__compact_param_{index}");
            let ty = rust_type(&parameter.ty)
                .map_err(|error| invalid("functional.parameters", error.to_string()))?;
            parameters.push(syn::parse_quote!(let #target: #ty = #input;));
        }
    }
    let execution = syn::parse_quote!(crate::runtime::functional::Circuit::begin(
        __compact_executor
    ));
    let body = renderer.block(&checked.plan().body, execution)?;
    Ok(RenderedFunctional {
        body_kind: FunctionalBodyKind::Circuit,
        body: syn::parse_quote!({ #(#parameters)* #body }),
        executor_bounds: renderer.executor_bounds,
        slots: renderer.slots,
        counters: renderer.counters,
        maps: renderer.maps,
        sets: renderer.sets,
        lists: renderer.lists,
        merkle: renderer.merkle,
        witnesses: renderer.witnesses,
    })
}

pub(super) fn name(value: &Value) -> syn::Ident {
    format_ident!("__compact_effect_{}", value.id)
}

pub(super) fn value(value: &Value) -> syn::Expr {
    if value.ty == Type::Unit {
        syn::parse_quote!(())
    } else {
        let name = name(value);
        crate::retained_value(syn::parse_quote!(#name), &value.ty)
    }
}

// Evaluate the native expression once, retaining its original `?` conversion.
// A local also avoids emitting the redundant `Ok(fallible()?)` closure shape.
fn returning(execution: &syn::Expr, expression: syn::Expr) -> syn::Expr {
    syn::parse_quote!((#execution).try_returning(|| {
        let __compact_functional_result = #expression;
        Ok(__compact_functional_result)
    }))
}

struct Renderer<'a> {
    declarations: &'a Declarations,
    slots: Vec<FunctionalCellSlot>,
    counters: Vec<FunctionalCounterSlot>,
    maps: Vec<FunctionalMapSlot>,
    sets: Vec<FunctionalSetSlot>,
    lists: Vec<FunctionalListSlot>,
    merkle: Vec<FunctionalMerkleSlot>,
    witnesses: Vec<FunctionalWitness>,
    executor_bounds: Vec<syn::TypeParamBound>,
}

impl Renderer<'_> {
    fn block(&mut self, block: &Block, execution: syn::Expr) -> Result<syn::Expr, RecordingGap> {
        self.sequence(&block.bindings, &block.result, execution)
    }

    fn sequence(
        &mut self,
        bindings: &[Binding],
        result: &Value,
        execution: syn::Expr,
    ) -> Result<syn::Expr, RecordingGap> {
        let Some((binding, remaining)) = bindings.split_first() else {
            let result = value(result);
            return Ok(returning(&execution, result));
        };
        let step = self.step(binding, execution)?;
        let continuation =
            self.sequence(remaining, result, syn::parse_quote!(__compact_execution))?;
        // Keep the expanded step out of the next call's receiver. Besides
        // making the sequence legible, this avoids repeated formatting of
        // nested call/closure receivers. The local consumes the same Circuit
        // once; all operand evaluation stays inside its success boundary.
        if binding.value.ty == Type::Unit {
            Ok(syn::parse_quote!({
                let __compact_functional_step = #step;
                __compact_functional_step.bind(|(), __compact_execution| #continuation)
            }))
        } else {
            let output = name(&binding.value);
            let ty = rust_type(&binding.value.ty)
                .map_err(|error| invalid(&binding.path, error.to_string()))?;
            Ok(syn::parse_quote!({
                let __compact_functional_step = #step;
                __compact_functional_step.bind(|#output: #ty, __compact_execution| #continuation)
            }))
        }
    }

    fn step(&mut self, binding: &Binding, execution: syn::Expr) -> Result<syn::Expr, RecordingGap> {
        // This outer success boundary also protects operand clones on writes,
        // conditions and rule arguments. Carrier methods cannot make eager Rust
        // method arguments lazy on their own.
        let current: syn::Expr = syn::parse_quote!(__compact_execution);
        let step: syn::Expr = match &binding.operation {
            Operation::CounterRead { slot } => {
                let counter = self.counter(*slot, &binding.path)?;
                self.bound(syn::parse_quote!(crate::runtime::functional::CounterRead));
                let ty = rust_type(&binding.value.ty)
                    .map_err(|error| invalid(&binding.path, error.to_string()))?;
                syn::parse_quote! {
                    #current.read_counter(#counter).bind(|__compact_counter_value, __compact_execution| {
                        __compact_execution.try_returning(|| <#ty>::new(__compact_counter_value as u128))
                    })
                }
            }
            Operation::CounterIncrement { slot, amount } => {
                let counter = self.counter(*slot, &binding.path)?;
                self.bound(syn::parse_quote!(
                    crate::runtime::functional::CounterIncrement
                ));
                let amount = value(amount);
                syn::parse_quote!(#current.increment(#counter, (#amount).value() as u16))
            }
            Operation::CounterDecrement { slot, amount } => {
                let counter = self.counter(*slot, &binding.path)?;
                self.bound(syn::parse_quote!(
                    crate::runtime::functional::CounterDecrement
                ));
                // Checked validation requires exactly Uint16, so no truncation.
                let amount = value(amount);
                syn::parse_quote!(#current.decrement(#counter, (#amount).value() as u16))
            }
            Operation::CounterReset { slot } => {
                let counter = self.counter(*slot, &binding.path)?;
                self.bound(syn::parse_quote!(crate::runtime::functional::CounterReset));
                syn::parse_quote!(#current.reset_counter(#counter))
            }
            Operation::CounterLessThan { slot, threshold } => {
                let counter = self.counter(*slot, &binding.path)?;
                self.bound(syn::parse_quote!(
                    crate::runtime::functional::CounterCompare
                ));
                // Checked validation requires exactly Uint64, including u64::MAX.
                let threshold = value(threshold);
                syn::parse_quote!(#current.counter_less_than(#counter, (#threshold).value() as u64))
            }
            Operation::Witness {
                declaration,
                arguments,
            } => {
                let witness = self.declarations.witness(*declaration).ok_or_else(|| {
                    invalid(&binding.path, "functional witness declaration missing")
                })?;
                if !super::functional_witnesses::supported(
                    Some(witness),
                    arguments,
                    &binding.value.ty,
                ) {
                    return Err(invalid(
                        &binding.path,
                        "functional witness signature mismatch",
                    ));
                }
                let argument_types = witness
                    .parameters
                    .iter()
                    .map(|parameter| parameter.ty.clone())
                    .collect::<Vec<_>>();
                let argument_type = super::functional_witnesses::argument_type(&argument_types)
                    .map_err(|error| invalid(&binding.path, error.to_string()))?;
                let result_type = rust_type(&witness.result)
                    .map_err(|error| invalid(&binding.path, error.to_string()))?;
                let id = u32::try_from(declaration.0).map_err(|_| {
                    invalid(&binding.path, "functional witness identity exceeds u32")
                })?;
                if !self.witnesses.iter().any(|present| present.id == id) {
                    self.witnesses.push(FunctionalWitness {
                        id,
                        declaration: *declaration,
                    });
                }
                let argument = super::functional_witnesses::argument_value(
                    arguments.iter().map(value).collect(),
                );
                if crate::pure_semantics::hash_encoding::contains_opaque(&witness.result) {
                    let mode: syn::Type =
                        syn::parse_quote!(crate::runtime::functional::ledger8::ExactWitnessOutput);
                    self.bound(syn::parse_quote!(crate::runtime::functional::WitnessCall<#argument_type, #result_type, #mode>));
                    syn::parse_quote! {
                        #current.witness_in(
                            crate::runtime::functional::Witness::<#argument_type, #result_type, #mode>::with_mode(crate::runtime::functional::WitnessId::new(#id)),
                            #argument,
                        )
                    }
                } else {
                    self.bound(syn::parse_quote!(crate::runtime::functional::WitnessCall<#argument_type, #result_type>));
                    syn::parse_quote! {
                        #current.witness(
                            crate::runtime::functional::Witness::<#argument_type, #result_type>::new(crate::runtime::functional::WitnessId::new(#id)),
                            #argument,
                        )
                    }
                }
            }
            Operation::CellRead(slot) => {
                let cell = self.cell(*slot, &binding.value.ty, false, &binding.path)?;
                syn::parse_quote!(#current.read(#cell))
            }
            Operation::CellWrite { slot, value: input } => {
                let cell = self.cell(*slot, &input.ty, true, &binding.path)?;
                let input = value(input);
                syn::parse_quote!(#current.write(#cell, #input))
            }
            Operation::Assert { condition, message } => {
                let condition = value(condition);
                syn::parse_quote!(#current.require(crate::runtime::functional::Rule::new(#condition, #message)))
            }
            Operation::Call {
                arguments,
                parameters,
                body,
                ..
            } => {
                let mut formals = Vec::<syn::Stmt>::new();
                for (parameter, argument) in parameters.iter().zip(arguments) {
                    if parameter.ty == Type::Unit {
                        continue;
                    }
                    let formal = name(parameter);
                    let argument = value(argument);
                    let ty = rust_type(&parameter.ty)
                        .map_err(|error| invalid(&binding.path, error.to_string()))?;
                    formals.push(syn::parse_quote!(let #formal: #ty = #argument;));
                }
                let body = self.block(body, current.clone())?;
                syn::parse_quote!({ #(#formals)* #body })
            }
            Operation::PureCall { .. } => {
                let expression =
                    super::render::pure::certified_call(binding, self.declarations, value)?;
                let expression = super::functional_paths::expression(expression);
                if binding.value.ty == Type::Unit
                    || matches!(&binding.value.ty, Type::Tuple { elements } if elements.is_empty())
                {
                    // The checked signature has no value to retain. Keep the
                    // fallible call inside the same lazy success boundary.
                    syn::parse_quote!((#current).try_returning(|| {
                        #expression;
                        Ok(())
                    }))
                } else {
                    returning(&current, expression)
                }
            }
            Operation::VectorFold {
                initial,
                sources,
                accumulator,
                items,
                body,
            } => {
                let initial = value(initial);
                let formal = super::vector_fold_syntax::formal(accumulator);
                let ty = rust_type(&accumulator.ty)
                    .map_err(|e| invalid(&binding.path, e.to_string()))?;
                let (pattern, iterator) =
                    super::vector_fold_syntax::iteration(sources, items, value, &binding.path)?;
                let body = self.block(body, syn::parse_quote!(__compact_execution))?;
                syn::parse_quote!({
                    let mut __compact_fold_execution = #current.returning(#initial);
                    for #pattern in #iterator {
                        __compact_fold_execution = __compact_fold_execution.bind(|#formal: #ty, __compact_execution| #body);
                    }
                    __compact_fold_execution
                })
            }
            Operation::VectorMap { .. } => {
                let expression =
                    super::functional_pure_blocks::vector_map(binding, self.declarations)?;
                returning(&current, expression)
            }
            Operation::If {
                condition,
                then,
                otherwise,
            } => {
                let condition = value(condition);
                let then = self.block(then, syn::parse_quote!(__compact_execution))?;
                let otherwise = self.block(otherwise, syn::parse_quote!(__compact_execution))?;
                syn::parse_quote!(if #condition { #then } else { #otherwise })
            }
            Operation::CellWriteCoin { .. } | Operation::SetInsertCoin { .. } => {
                let step = super::functional_qualified_storage::render(
                    binding,
                    self.declarations,
                    current.clone(),
                )?
                .expect("matched checked qualified storage operation");
                match step.slot {
                    super::functional_qualified_storage::QualifiedSlot::Cell(slot) => {
                        if !self.slots.iter().any(|present| present.id == slot.id) {
                            self.slots.push(slot);
                        }
                    }
                    super::functional_qualified_storage::QualifiedSlot::Set(slot) => {
                        if !self.sets.iter().any(|present| present.id == slot.id) {
                            self.sets.push(slot);
                        }
                    }
                }
                self.bound(step.bound);
                step.expression
            }
            Operation::OwnPublicKey
            | Operation::KernelSelf
            | Operation::KernelClaim { .. }
            | Operation::KernelMintShielded { .. }
            | Operation::CreateZswapInput { .. }
            | Operation::CreateZswapOutput { .. } => {
                let kernel =
                    super::functional_kernel::render(binding, self.declarations, current.clone())?
                        .expect("matched checked circuit Kernel operation");
                self.bound(kernel.bound);
                kernel.expression
            }
            operation => {
                if let Some(map) = super::functional_maps::render(
                    binding,
                    self.declarations,
                    current.clone(),
                    value,
                )? {
                    if !self.maps.iter().any(|present| present.id == map.slot.id) {
                        self.maps.push(map.slot);
                    }
                    self.bound(map.bound);
                    map.expression
                } else if let Some(set) = super::functional_sets::render(
                    binding,
                    self.declarations,
                    current.clone(),
                    value,
                )? {
                    if !self.sets.iter().any(|present| present.id == set.slot.id) {
                        self.sets.push(set.slot);
                    }
                    self.bound(set.bound);
                    set.expression
                } else if let Some(list) = super::functional_lists::render(
                    binding,
                    self.declarations,
                    current.clone(),
                    value,
                )? {
                    if !self.lists.iter().any(|present| present.id == list.slot.id) {
                        self.lists.push(list.slot);
                    }
                    self.bound(list.bound);
                    list.expression
                } else if let Some(tree) = super::functional_merkle::render(
                    binding,
                    self.declarations,
                    current.clone(),
                    value,
                )? {
                    if !self.merkle.iter().any(|present| present.id == tree.slot.id) {
                        self.merkle.push(tree.slot);
                    }
                    self.bound(tree.bound);
                    tree.expression
                } else {
                    let expression = pure(binding, operation)?;
                    returning(&current, expression)
                }
            }
        };
        Ok(syn::parse_quote!((#execution).bind(|(), __compact_execution| #step)))
    }

    fn cell(
        &mut self,
        slot: CellSlot,
        ty: &Type,
        write: bool,
        path: &str,
    ) -> Result<syn::Expr, RecordingGap> {
        let id = u32::try_from(slot.declaration.0)
            .map_err(|_| invalid(path, "functional Cell identity exceeds u32"))?;
        if !self.slots.iter().any(|present| present.id == id) {
            self.slots.push(FunctionalCellSlot {
                id,
                declaration: slot.declaration,
            });
        }
        let ty = rust_type(ty).map_err(|error| invalid(path, error.to_string()))?;
        let bound: syn::TypeParamBound = if write {
            syn::parse_quote!(crate::runtime::functional::CellWrite<#ty>)
        } else {
            syn::parse_quote!(crate::runtime::functional::CellRead<#ty>)
        };
        self.bound(bound);
        Ok(
            syn::parse_quote!(crate::runtime::functional::Cell::<#ty>::new(crate::runtime::functional::SlotId::new(#id))),
        )
    }

    fn counter(&mut self, slot: CounterSlot, path: &str) -> Result<syn::Expr, RecordingGap> {
        let id = u32::try_from(slot.declaration.0)
            .map_err(|_| invalid(path, "functional Counter identity exceeds u32"))?;
        if !self.counters.iter().any(|present| present.id == id) {
            self.counters.push(FunctionalCounterSlot {
                id,
                declaration: slot.declaration,
            });
        }
        Ok(
            syn::parse_quote!(crate::runtime::functional::Counter::new(crate::runtime::functional::SlotId::new(#id))),
        )
    }

    fn bound(&mut self, bound: syn::TypeParamBound) {
        if !self.executor_bounds.iter().any(|present| {
            present.to_token_stream().to_string() == bound.to_token_stream().to_string()
        }) {
            self.executor_bounds.push(bound);
        }
    }
}

pub(super) fn pure(binding: &Binding, operation: &Operation) -> Result<syn::Expr, RecordingGap> {
    let ty =
        rust_type(&binding.value.ty).map_err(|error| invalid(&binding.path, error.to_string()))?;
    if let Some(expression) = super::render::pure::expression(binding, &ty, value, |input| {
        let name = name(input);
        syn::parse_quote!(#name)
    })? {
        return Ok(super::functional_paths::expression(expression));
    }
    if let Some(expression) = super::render::crypto::expression(binding, value)? {
        return Ok(super::functional_paths::expression(expression));
    }
    Ok(match operation {
        Operation::Literal(literal) => match literal {
            Literal::Unit => syn::parse_quote!(()),
            Literal::Boolean(boolean) => syn::parse_quote!(#boolean),
            Literal::Bytes(bytes) => {
                syn::parse_quote!(crate::runtime::FixedBytes::new([#(#bytes),*]))
            }
            Literal::Field(bytes) => {
                syn::parse_quote!(crate::runtime::Field::from_le_bytes(&[#(#bytes),*]).ok_or(crate::runtime::CompactError::InvalidUnsignedValue)?)
            }
            Literal::Unsigned(number) => {
                let number =
                    syn::LitInt::new(&format!("{number}u128"), proc_macro2::Span::call_site());
                syn::parse_quote!(<#ty>::new(#number)?)
            }
            Literal::WideUnsigned(bytes) => {
                syn::parse_quote!(<#ty>::from_le_bytes(&[#(#bytes),*])?)
            }
        },
        Operation::EnumVariant { variant } => {
            let variant =
                ident(variant).map_err(|error| invalid(&binding.path, error.to_string()))?;
            syn::parse_quote!(#ty::#variant)
        }
        Operation::Default => syn::parse_quote!(<#ty as ::core::default::Default>::default()),
        _ => {
            return Err(invalid(
                &binding.path,
                "operation outside functional rendering subset",
            ));
        }
    })
}
