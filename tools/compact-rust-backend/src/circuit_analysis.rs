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

//! IR-only call dependencies, user-witness requirements and native private outputs.
//!
//! These are separate facts: a native builtin can emit a private transcript
//! value without requiring the user's witness interface. Declaration validation
//! and syntax emission remain with their existing owners.

use crate::RenderError;
use crate::ir::{Expr, ReturnPlan, StateAction, StateReturn, StatefulCircuit};
use crate::source_diagnostics::{Owner, RefusalObserver, RefusalSite};
use std::collections::{HashMap, HashSet};

fn action_call_site<'source>(
    action: &'source StateAction,
    name: &str,
) -> Option<RefusalSite<'source>> {
    match action {
        StateAction::CircuitCall {
            name: callee,
            arguments,
        } => {
            if callee == name {
                Some(RefusalSite::field(Owner::Action(action), "name"))
            } else {
                arguments
                    .iter()
                    .find_map(|argument| expression_call_site(argument, name))
            }
        }
        StateAction::PureCall { arguments, .. } => arguments
            .iter()
            .find_map(|argument| expression_call_site(argument, name)),
        StateAction::Let { bindings, action } => bindings
            .iter()
            .find_map(|binding| expression_call_site(&binding.value, name))
            .or_else(|| action_call_site(action, name)),
        StateAction::Sequence { actions } => actions
            .iter()
            .find_map(|action| action_call_site(action, name)),
        StateAction::If {
            condition,
            then,
            otherwise,
        } => expression_call_site(condition, name)
            .or_else(|| action_call_site(then, name))
            .or_else(|| action_call_site(otherwise, name)),
        StateAction::Expression { value }
        | StateAction::CellWrite { value, .. }
        | StateAction::SetInsert { value, .. }
        | StateAction::SetRemove { value, .. }
        | StateAction::ListPushFront { value, .. }
        | StateAction::MerkleInsert { value, .. }
        | StateAction::MerkleInsertHash { hash: value, .. }
        | StateAction::MerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::HistoricMerkleInsert { value, .. }
        | StateAction::HistoricMerkleInsertHash { hash: value, .. }
        | StateAction::HistoricMerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::MapInsertDefault { key: value, .. }
        | StateAction::MapInitChild { key: value, .. }
        | StateAction::MapRemove { key: value, .. } => expression_call_site(value, name),
        StateAction::Assert { condition, .. } => expression_call_site(condition, name),
        StateAction::NestedMapInsert {
            inner,
            value,
            outer,
            ..
        } => expression_call_site(inner, name)
            .or_else(|| expression_call_site(value, name))
            .or_else(|| expression_call_site(outer, name)),
        StateAction::MapInsert { key, value, .. } => {
            expression_call_site(key, name).or_else(|| expression_call_site(value, name))
        }
        StateAction::SetInsertCoin {
            coin, recipient, ..
        }
        | StateAction::CellWriteCoin {
            coin, recipient, ..
        } => expression_call_site(coin, name).or_else(|| expression_call_site(recipient, name)),
        StateAction::MerkleInsertIndex {
            value, position, ..
        }
        | StateAction::MerkleInsertHashIndex {
            hash: value,
            position,
            ..
        }
        | StateAction::HistoricMerkleInsertIndex {
            value, position, ..
        }
        | StateAction::HistoricMerkleInsertHashIndex {
            hash: value,
            position,
            ..
        } => expression_call_site(value, name).or_else(|| expression_call_site(position, name)),
        StateAction::CounterIncrement { .. }
        | StateAction::NativeWitnessCall { .. }
        | StateAction::CounterDecrement { .. }
        | StateAction::CounterReset { .. }
        | StateAction::SetReset { .. }
        | StateAction::ListPopFront { .. }
        | StateAction::ListReset { .. }
        | StateAction::MapReset { .. }
        | StateAction::HistoricMerkleResetHistory { .. }
        | StateAction::HistoricMerkleResetToDefault { .. }
        | StateAction::MerkleResetToDefault { .. } => None,
    }
}

fn expression_call_site<'source>(
    expression: &'source Expr,
    name: &str,
) -> Option<RefusalSite<'source>> {
    // Reuse the original exhaustive pre-order walker once. The local cell keeps
    // only the occurrence it already discovers; it is not a second source scan.
    let selected = std::cell::Cell::new(None);
    expression_contains_with_actions(
        expression,
        &|value| {
            if matches!(value, Expr::Call { name: callee, .. } if callee == name) {
                selected.set(Some(RefusalSite::field(Owner::Expr(value), "name")));
                true
            } else {
                false
            }
        },
        &|action| {
            if matches!(action, StateAction::CircuitCall { name: callee, .. } if callee == name) {
                selected.set(Some(RefusalSite::field(Owner::Action(action), "name")));
                true
            } else {
                false
            }
        },
    );
    selected.get()
}

#[cfg(test)]
fn expression_calls_named(expression: &Expr, name: &str) -> bool {
    expression_call_site(expression, name).is_some()
}

fn return_call_site<'source>(
    value: &'source StateReturn,
    name: &str,
) -> Option<RefusalSite<'source>> {
    match value {
        StateReturn::Effectful { body } => plan_call_site(body, name),
        StateReturn::Expression { value }
        | StateReturn::SetMember { value, .. }
        | StateReturn::HistoricMerkleCheckRoot { root: value, .. }
        | StateReturn::MerkleCheckRoot { root: value, .. } => expression_call_site(value, name),
        StateReturn::MapMember { key, .. } | StateReturn::MapLookup { key, .. } => {
            expression_call_site(key, name)
        }
        _ => None,
    }
}

fn plan_call_site<'source>(plan: &'source ReturnPlan, name: &str) -> Option<RefusalSite<'source>> {
    match plan {
        ReturnPlan::Value { value } => expression_call_site(value, name),
        ReturnPlan::Sequence { actions, result } => actions
            .iter()
            .find_map(|action| action_call_site(action, name))
            .or_else(|| plan_call_site(result, name)),
        ReturnPlan::Let { bindings, result } => bindings
            .iter()
            .find_map(|binding| expression_call_site(&binding.value, name))
            .or_else(|| plan_call_site(result, name)),
        ReturnPlan::Conditional {
            condition,
            then,
            otherwise,
        } => expression_call_site(condition, name)
            .or_else(|| plan_call_site(then, name))
            .or_else(|| plan_call_site(otherwise, name)),
    }
}

pub(crate) fn circuit_uses_witness(
    circuit: &StatefulCircuit,
    circuits: &HashMap<&str, &StatefulCircuit>,
    visiting: &mut HashSet<String>,
) -> Result<bool, RenderError> {
    circuit_uses_witness_observed(circuit, circuits, visiting, None, None)
}

/// Observe only the actual cycle producer; successful graph discovery is silent.
pub(crate) fn circuit_uses_witness_observed<'source>(
    circuit: &'source StatefulCircuit,
    circuits: &HashMap<&str, &'source StatefulCircuit>,
    visiting: &mut HashSet<String>,
    incoming: Option<RefusalSite<'source>>,
    observer: Option<&dyn RefusalObserver>,
) -> Result<bool, RenderError> {
    if !visiting.insert(circuit.name.clone()) {
        if let Some(observer) = observer {
            observer.refused(incoming.unwrap_or_else(RefusalSite::unavailable));
        }
        return Err(RenderError::UnsupportedStatefulCall(circuit.name.clone()));
    }
    let mut effect = circuit_contains_witness(circuit);
    for (name, callee) in circuits {
        let edge = circuit
            .actions
            .iter()
            .find_map(|action| action_call_site(action, name))
            .or_else(|| return_call_site(&circuit.return_value, name));
        if let Some(edge) = edge {
            effect |=
                circuit_uses_witness_observed(callee, circuits, visiting, Some(edge), observer)?;
        }
    }
    visiting.remove(&circuit.name);
    Ok(effect)
}

fn action_emits_native_private_output(action: &StateAction) -> bool {
    match action {
        StateAction::NativeWitnessCall { .. } => true,
        StateAction::Sequence { actions } => actions.iter().any(action_emits_native_private_output),
        StateAction::If {
            condition,
            then,
            otherwise,
        } => {
            expression_contains_native_witness(condition)
                || action_emits_native_private_output(then)
                || action_emits_native_private_output(otherwise)
        }
        StateAction::Let { bindings, action } => {
            bindings
                .iter()
                .any(|binding| expression_contains_native_witness(&binding.value))
                || action_emits_native_private_output(action)
        }
        StateAction::Expression { value }
        | StateAction::CellWrite { value, .. }
        | StateAction::SetInsert { value, .. }
        | StateAction::SetRemove { value, .. }
        | StateAction::ListPushFront { value, .. }
        | StateAction::MerkleInsert { value, .. }
        | StateAction::MerkleInsertHash { hash: value, .. }
        | StateAction::MerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::HistoricMerkleInsert { value, .. }
        | StateAction::HistoricMerkleInsertHash { hash: value, .. }
        | StateAction::HistoricMerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::MapInsertDefault { key: value, .. }
        | StateAction::MapInitChild { key: value, .. }
        | StateAction::MapRemove { key: value, .. } => expression_contains_native_witness(value),
        StateAction::PureCall { arguments, .. } | StateAction::CircuitCall { arguments, .. } => {
            arguments.iter().any(expression_contains_native_witness)
        }
        StateAction::Assert { condition, .. } => expression_contains_native_witness(condition),
        StateAction::NestedMapInsert {
            inner,
            value,
            outer,
            ..
        } => {
            expression_contains_native_witness(inner)
                || expression_contains_native_witness(value)
                || expression_contains_native_witness(outer)
        }
        StateAction::MapInsert { key, value, .. } => {
            expression_contains_native_witness(key) || expression_contains_native_witness(value)
        }
        StateAction::SetInsertCoin {
            coin, recipient, ..
        }
        | StateAction::CellWriteCoin {
            coin, recipient, ..
        } => {
            expression_contains_native_witness(coin)
                || expression_contains_native_witness(recipient)
        }
        StateAction::MerkleInsertIndex {
            value, position, ..
        }
        | StateAction::MerkleInsertHashIndex {
            hash: value,
            position,
            ..
        }
        | StateAction::HistoricMerkleInsertIndex {
            value, position, ..
        }
        | StateAction::HistoricMerkleInsertHashIndex {
            hash: value,
            position,
            ..
        } => {
            expression_contains_native_witness(value)
                || expression_contains_native_witness(position)
        }
        _ => false,
    }
}

fn expression_contains_native_witness(expression: &Expr) -> bool {
    expression_contains_with_actions(
        expression,
        &|value| {
            matches!(
                value,
                Expr::NativeWitnessCall { .. }
                    | Expr::CreateZswapInput { .. }
                    | Expr::CreateZswapOutput { .. }
            )
        },
        &|action| matches!(action, StateAction::NativeWitnessCall { .. }),
    )
}

fn return_contains_native_witness(value: &StateReturn) -> bool {
    match value {
        StateReturn::Effectful { body } => plan_contains_native_witness(body),
        StateReturn::Expression { value }
        | StateReturn::SetMember { value, .. }
        | StateReturn::HistoricMerkleCheckRoot { root: value, .. }
        | StateReturn::MerkleCheckRoot { root: value, .. } => {
            expression_contains_native_witness(value)
        }
        StateReturn::MapMember { key, .. } | StateReturn::MapLookup { key, .. } => {
            expression_contains_native_witness(key)
        }
        _ => false,
    }
}

fn plan_contains_native_witness(plan: &ReturnPlan) -> bool {
    match plan {
        ReturnPlan::Value { value } => expression_contains_native_witness(value),
        ReturnPlan::Sequence { actions, result } => {
            actions.iter().any(action_emits_native_private_output)
                || plan_contains_native_witness(result)
        }
        ReturnPlan::Let { bindings, result } => {
            bindings
                .iter()
                .any(|binding| expression_contains_native_witness(&binding.value))
                || plan_contains_native_witness(result)
        }
        ReturnPlan::Conditional {
            condition,
            then,
            otherwise,
        } => {
            expression_contains_native_witness(condition)
                || plan_contains_native_witness(then)
                || plan_contains_native_witness(otherwise)
        }
    }
}

#[cfg(test)]
pub(crate) fn circuit_emits_native_private_output(
    circuit: &StatefulCircuit,
    circuits: &HashMap<&str, &StatefulCircuit>,
    visiting: &mut HashSet<String>,
) -> Result<bool, RenderError> {
    circuit_emits_native_private_output_observed(circuit, circuits, visiting, None, None)
}

/// Keep the original output graph and its HashMap discovery order.
pub(crate) fn circuit_emits_native_private_output_observed<'source>(
    circuit: &'source StatefulCircuit,
    circuits: &HashMap<&str, &'source StatefulCircuit>,
    visiting: &mut HashSet<String>,
    incoming: Option<RefusalSite<'source>>,
    observer: Option<&dyn RefusalObserver>,
) -> Result<bool, RenderError> {
    if !visiting.insert(circuit.name.clone()) {
        if let Some(observer) = observer {
            observer.refused(incoming.unwrap_or_else(RefusalSite::unavailable));
        }
        return Err(RenderError::UnsupportedStatefulCall(circuit.name.clone()));
    }
    let mut effect = circuit
        .actions
        .iter()
        .any(action_emits_native_private_output)
        || return_contains_native_witness(&circuit.return_value);
    for (name, callee) in circuits {
        let edge = circuit
            .actions
            .iter()
            .find_map(|action| action_call_site(action, name))
            .or_else(|| return_call_site(&circuit.return_value, name));
        if let Some(edge) = edge {
            effect |= circuit_emits_native_private_output_observed(
                callee,
                circuits,
                visiting,
                Some(edge),
                observer,
            )?;
        }
    }
    visiting.remove(&circuit.name);
    Ok(effect)
}

pub(crate) fn expression_contains<'source>(
    expression: &'source Expr,
    predicate: &impl Fn(&'source Expr) -> bool,
) -> bool {
    expression_contains_with_actions(expression, predicate, &|_| false)
}

fn expression_contains_with_actions<'source>(
    expression: &'source Expr,
    predicate: &impl Fn(&'source Expr) -> bool,
    action_predicate: &impl Fn(&'source StateAction) -> bool,
) -> bool {
    if predicate(expression) {
        return true;
    }
    let visit =
        |child: &'source Expr| expression_contains_with_actions(child, predicate, action_predicate);
    match expression {
        Expr::ExternalContractCall {
            receiver,
            arguments,
            ..
        } => visit(receiver) || arguments.iter().any(visit),
        Expr::WitnessCall { arguments, .. } | Expr::Call { arguments, .. } => {
            arguments.iter().any(visit)
        }
        Expr::Tuple { elements }
        | Expr::Vector { elements, .. }
        | Expr::StructLiteral {
            fields: elements, ..
        } => elements.iter().any(visit),
        Expr::VectorMap { source, body, .. } => visit(source) || visit(body),
        Expr::VectorFold {
            initial,
            sources,
            body,
            ..
        } => {
            visit(initial)
                || sources.iter().any(visit)
                || plan_contains_expressions(body, predicate, action_predicate)
        }
        Expr::VectorFoldCall {
            initial, source, ..
        } => visit(initial) || visit(source),
        Expr::If {
            condition,
            then,
            otherwise,
        } => visit(condition) || visit(then) || visit(otherwise),
        Expr::Let { bindings, body } => {
            bindings.iter().any(|binding| visit(&binding.value)) || visit(body)
        }
        Expr::Sequence { steps, value } => steps.iter().any(visit) || visit(value),
        Expr::NestedMapLookup { inner, outer, .. } => visit(inner) || visit(outer),
        Expr::UnsignedCast { value, .. }
        | Expr::FieldCast { value }
        | Expr::VectorToBytes { value, .. }
        | Expr::BytesToVector { value, .. }
        | Expr::UintToBytes { value, .. }
        | Expr::WideUintToBytes { value, .. }
        | Expr::BytesToField { value }
        | Expr::BytesToUint { value, .. }
        | Expr::BytesZeroPad { value, .. }
        | Expr::BytesFromChunks { value, .. }
        | Expr::BytesSlice { value, .. }
        | Expr::FieldToBytes32 { value }
        | Expr::JubjubCast { value, .. }
        | Expr::Secp256k1BytesCast { value, .. }
        | Expr::EnumCast { value, .. }
        | Expr::Coerce { value, .. }
        | Expr::StructField { value, .. }
        | Expr::TupleIndex { value, .. }
        | Expr::SetMember { value, .. }
        | Expr::MapMember { key: value, .. }
        | Expr::MapLookup { key: value, .. }
        | Expr::MerkleCheckRoot { root: value, .. }
        | Expr::HistoricMerkleCheckRoot { root: value, .. }
        | Expr::Assert {
            condition: value, ..
        }
        | Expr::TransientHash { value }
        | Expr::PersistentHash { value }
        | Expr::Keccak256 { value, .. }
        | Expr::Sha512 { value }
        | Expr::DegradeToTransient { value }
        | Expr::UpgradeFromTransient { value }
        | Expr::HashToCurve { value }
        | Expr::JubjubPointX { value }
        | Expr::JubjubPointY { value }
        | Expr::Secp256k1Neg { value }
        | Expr::Secp256k1Inv { value }
        | Expr::Secp256k1PointX { value }
        | Expr::Secp256k1PointY { value }
        | Expr::EcNeg { value }
        | Expr::EcMulGenerator { scalar: value }
        | Expr::JubjubScalarFromNative { value } => visit(value),
        Expr::Equal { left, right }
        | Expr::NotEqual { left, right }
        | Expr::Compare { left, right, .. }
        | Expr::TransientCommit {
            value: left,
            opening: right,
        }
        | Expr::PersistentCommit {
            value: left,
            opening: right,
        }
        | Expr::EcAdd { left, right }
        | Expr::ConstructJubjubPoint { x: left, y: right }
        | Expr::EcMul {
            point: left,
            scalar: right,
        }
        | Expr::Add { left, right }
        | Expr::Subtract { left, right }
        | Expr::Multiply { left, right }
        | Expr::UnsignedAdd { left, right, .. }
        | Expr::UnsignedSubtract { left, right, .. }
        | Expr::UnsignedMultiply { left, right, .. } => visit(left) || visit(right),
        Expr::CounterLessThan { threshold, .. } => visit(threshold),
        Expr::EmitShieldedSpend { value }
        | Expr::EmitShieldedBurn { value }
        | Expr::EmitShieldedMint { value }
        | Expr::EmitShieldedReceive { value }
        | Expr::EmitUnshieldedSpend { value }
        | Expr::EmitUnshieldedReceive { value }
        | Expr::EmitUnshieldedMint { value }
        | Expr::EmitUnshieldedBurn { value }
        | Expr::EmitMisc { value }
        | Expr::EmitPaused { value }
        | Expr::EmitUnpaused { value }
        | Expr::KernelClaim { value, .. } => visit(value),
        Expr::KernelMintShielded { domain, amount } => visit(domain) || visit(amount),
        Expr::KernelUnshieldedEffect {
            key,
            recipient,
            amount,
            ..
        } => visit(key) || recipient.as_deref().is_some_and(visit) || visit(amount),
        Expr::KernelBalance { token } => visit(token),
        Expr::KernelBalanceLessThan { token, amount }
        | Expr::KernelBalanceGreaterThan { token, amount } => visit(token) || visit(amount),
        Expr::KernelBlockTimeLessThan { bound } | Expr::KernelBlockTimeGreaterThan { bound } => {
            visit(bound)
        }
        Expr::CreateZswapInput { coin } => visit(coin),
        Expr::CreateZswapOutput { coin, recipient } => visit(coin) || visit(recipient),
        Expr::Unit
        | Expr::NativeWitnessCall { .. }
        | Expr::Default { .. }
        | Expr::Boolean { .. }
        | Expr::FieldLiteral { .. }
        | Expr::BytesLiteral { .. }
        | Expr::UnsignedLiteral { .. }
        | Expr::EnumVariant { .. }
        | Expr::Parameter { .. }
        | Expr::CellRead { .. }
        | Expr::CounterRead { .. }
        | Expr::KernelSelf { .. }
        | Expr::SetSize { .. }
        | Expr::SetIsEmpty { .. }
        | Expr::MapSize { .. }
        | Expr::MapIsEmpty { .. }
        | Expr::ListLength { .. }
        | Expr::ListIsEmpty { .. }
        | Expr::ListHead { .. } => false,
    }
}

fn expression_contains_witness(expression: &Expr) -> bool {
    expression_contains(expression, &|value| {
        matches!(value, Expr::WitnessCall { .. })
    })
}

#[cfg(test)]
pub(crate) fn expression_requires_witness(
    expression: &Expr,
    stateful_circuits: &HashMap<&str, &StatefulCircuit>,
) -> Result<bool, RenderError> {
    if expression_contains_witness(expression) {
        return Ok(true);
    }
    for (name, callee) in stateful_circuits {
        if expression_calls_named(expression, name)
            && circuit_uses_witness(callee, stateful_circuits, &mut HashSet::new())?
        {
            return Ok(true);
        }
    }
    Ok(false)
}

/// Retain the first original call occurrence from the same pre-order scan.
pub(crate) fn expression_requires_witness_observed(
    expression: &Expr,
    stateful_circuits: &HashMap<&str, &StatefulCircuit>,
    observer: Option<&dyn RefusalObserver>,
) -> Result<bool, RenderError> {
    if expression_contains_witness(expression) {
        return Ok(true);
    }
    for (name, callee) in stateful_circuits {
        if let Some(edge) = expression_call_site(expression, name)
            && circuit_uses_witness_observed(
                callee,
                stateful_circuits,
                &mut HashSet::new(),
                Some(edge),
                observer,
            )?
        {
            return Ok(true);
        }
    }
    Ok(false)
}

pub(crate) fn expression_contains_stateful_call(
    expression: &Expr,
    stateful_circuits: &HashMap<&str, &StatefulCircuit>,
) -> bool {
    expression_contains_with_actions(
        expression,
        &|value| matches!(value, Expr::Call { name, .. } if stateful_circuits.contains_key(name.as_str())),
        &|action| matches!(action, StateAction::CircuitCall { name, .. } if stateful_circuits.contains_key(name.as_str())),
    )
}

fn action_contains_witness(action: &StateAction) -> bool {
    match action {
        StateAction::Sequence { actions } => actions.iter().any(action_contains_witness),
        StateAction::If {
            condition,
            then,
            otherwise,
        } => {
            expression_contains_witness(condition)
                || action_contains_witness(then)
                || action_contains_witness(otherwise)
        }
        StateAction::Expression { value }
        | StateAction::CellWrite { value, .. }
        | StateAction::SetInsert { value, .. }
        | StateAction::SetRemove { value, .. }
        | StateAction::ListPushFront { value, .. }
        | StateAction::MerkleInsert { value, .. }
        | StateAction::MerkleInsertHash { hash: value, .. }
        | StateAction::MerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::HistoricMerkleInsert { value, .. }
        | StateAction::HistoricMerkleInsertHash { hash: value, .. }
        | StateAction::HistoricMerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::MapInsertDefault { key: value, .. }
        | StateAction::MapInitChild { key: value, .. }
        | StateAction::MapRemove { key: value, .. } => expression_contains_witness(value),
        StateAction::PureCall { arguments, .. } | StateAction::CircuitCall { arguments, .. } => {
            arguments.iter().any(expression_contains_witness)
        }
        StateAction::Assert { condition, .. } => expression_contains_witness(condition),
        StateAction::Let { bindings, action } => {
            bindings
                .iter()
                .any(|binding| expression_contains_witness(&binding.value))
                || action_contains_witness(action)
        }
        StateAction::NestedMapInsert {
            inner,
            value,
            outer,
            ..
        } => {
            expression_contains_witness(inner)
                || expression_contains_witness(value)
                || expression_contains_witness(outer)
        }
        StateAction::MapInsert { key, value, .. } => {
            expression_contains_witness(key) || expression_contains_witness(value)
        }
        StateAction::SetInsertCoin {
            coin, recipient, ..
        }
        | StateAction::CellWriteCoin {
            coin, recipient, ..
        } => expression_contains_witness(coin) || expression_contains_witness(recipient),
        StateAction::MerkleInsertIndex {
            value, position, ..
        }
        | StateAction::MerkleInsertHashIndex {
            hash: value,
            position,
            ..
        }
        | StateAction::HistoricMerkleInsertIndex {
            value, position, ..
        }
        | StateAction::HistoricMerkleInsertHashIndex {
            hash: value,
            position,
            ..
        } => expression_contains_witness(value) || expression_contains_witness(position),
        StateAction::CounterIncrement { .. }
        | StateAction::NativeWitnessCall { .. }
        | StateAction::CounterDecrement { .. }
        | StateAction::CounterReset { .. }
        | StateAction::SetReset { .. }
        | StateAction::ListPopFront { .. }
        | StateAction::ListReset { .. }
        | StateAction::MapReset { .. }
        | StateAction::HistoricMerkleResetHistory { .. }
        | StateAction::HistoricMerkleResetToDefault { .. }
        | StateAction::MerkleResetToDefault { .. } => false,
    }
}

// Shared borrowed traversal of the new Fold body. Older expression order is unchanged.
fn plan_contains_expressions<'source>(
    plan: &'source ReturnPlan,
    predicate: &impl Fn(&'source Expr) -> bool,
    action_predicate: &impl Fn(&'source StateAction) -> bool,
) -> bool {
    let visit = |value| expression_contains_with_actions(value, predicate, action_predicate);
    match plan {
        ReturnPlan::Value { value } => visit(value),
        ReturnPlan::Sequence { actions, result } => {
            actions
                .iter()
                .any(|action| action_contains_expressions(action, predicate, action_predicate))
                || plan_contains_expressions(result, predicate, action_predicate)
        }
        ReturnPlan::Let { bindings, result } => {
            bindings.iter().any(|binding| visit(&binding.value))
                || plan_contains_expressions(result, predicate, action_predicate)
        }
        ReturnPlan::Conditional {
            condition,
            then,
            otherwise,
        } => {
            visit(condition)
                || plan_contains_expressions(then, predicate, action_predicate)
                || plan_contains_expressions(otherwise, predicate, action_predicate)
        }
    }
}
fn action_contains_expressions<'source>(
    action: &'source StateAction,
    predicate: &impl Fn(&'source Expr) -> bool,
    action_predicate: &impl Fn(&'source StateAction) -> bool,
) -> bool {
    if action_predicate(action) {
        return true;
    }
    let visit = |value| expression_contains_with_actions(value, predicate, action_predicate);
    let action_visit = |action| action_contains_expressions(action, predicate, action_predicate);
    match action {
        StateAction::Sequence { actions } => actions.iter().any(action_visit),
        StateAction::If {
            condition,
            then,
            otherwise,
        } => visit(condition) || action_visit(then) || action_visit(otherwise),
        StateAction::Expression { value }
        | StateAction::CellWrite { value, .. }
        | StateAction::SetInsert { value, .. }
        | StateAction::SetRemove { value, .. }
        | StateAction::ListPushFront { value, .. }
        | StateAction::MerkleInsert { value, .. }
        | StateAction::MerkleInsertHash { hash: value, .. }
        | StateAction::MerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::HistoricMerkleInsert { value, .. }
        | StateAction::HistoricMerkleInsertHash { hash: value, .. }
        | StateAction::HistoricMerkleInsertIndexDefault {
            position: value, ..
        }
        | StateAction::MapInsertDefault { key: value, .. }
        | StateAction::MapInitChild { key: value, .. }
        | StateAction::MapRemove { key: value, .. } => visit(value),
        StateAction::PureCall { arguments, .. } | StateAction::CircuitCall { arguments, .. } => {
            arguments.iter().any(visit)
        }
        StateAction::Assert { condition, .. } => visit(condition),
        StateAction::Let { bindings, action } => {
            bindings.iter().any(|binding| visit(&binding.value)) || action_visit(action)
        }
        StateAction::NestedMapInsert {
            inner,
            value,
            outer,
            ..
        } => visit(inner) || visit(value) || visit(outer),
        StateAction::MapInsert { key, value, .. } => visit(key) || visit(value),
        StateAction::SetInsertCoin {
            coin, recipient, ..
        }
        | StateAction::CellWriteCoin {
            coin, recipient, ..
        } => visit(coin) || visit(recipient),
        StateAction::MerkleInsertIndex {
            value, position, ..
        }
        | StateAction::MerkleInsertHashIndex {
            hash: value,
            position,
            ..
        }
        | StateAction::HistoricMerkleInsertIndex {
            value, position, ..
        }
        | StateAction::HistoricMerkleInsertHashIndex {
            hash: value,
            position,
            ..
        } => visit(value) || visit(position),
        StateAction::CounterIncrement { .. }
        | StateAction::NativeWitnessCall { .. }
        | StateAction::CounterDecrement { .. }
        | StateAction::CounterReset { .. }
        | StateAction::SetReset { .. }
        | StateAction::ListPopFront { .. }
        | StateAction::ListReset { .. }
        | StateAction::MapReset { .. }
        | StateAction::HistoricMerkleResetHistory { .. }
        | StateAction::HistoricMerkleResetToDefault { .. }
        | StateAction::MerkleResetToDefault { .. } => false,
    }
}

/// Body callee references which the general native owner may leave unqualified.
/// This is an originless presentation fact: no declaration/name validation or
/// call-graph traversal is added, and all predicates return false to visit the
/// complete body rather than short-circuit on the first discovered call.
pub(crate) fn native_parameter_callees(
    circuit: &StatefulCircuit,
    stateful_circuits: &HashMap<&str, &StatefulCircuit>,
) -> std::collections::BTreeSet<String> {
    let names = std::cell::RefCell::new(std::collections::BTreeSet::new());
    let expression = |value: &Expr| {
        if let Expr::Call { name, .. } = value
            && stateful_circuits.contains_key(name.as_str())
        {
            names.borrow_mut().insert(name.clone());
        }
        false
    };
    let action = |value: &StateAction| {
        if let StateAction::CircuitCall { name, .. } = value {
            names.borrow_mut().insert(name.clone());
        }
        false
    };
    for value in &circuit.actions {
        action_contains_expressions(value, &expression, &action);
    }
    match &circuit.return_value {
        StateReturn::Effectful { body } => {
            plan_contains_expressions(body, &expression, &action);
        }
        StateReturn::Expression { value }
        | StateReturn::SetMember { value, .. }
        | StateReturn::HistoricMerkleCheckRoot { root: value, .. }
        | StateReturn::MerkleCheckRoot { root: value, .. }
        | StateReturn::MapMember { key: value, .. }
        | StateReturn::MapLookup { key: value, .. } => {
            expression_contains_with_actions(value, &expression, &action);
        }
        StateReturn::Unit
        | StateReturn::CellRead { .. }
        | StateReturn::CounterRead { .. }
        | StateReturn::SetSize { .. }
        | StateReturn::SetIsEmpty { .. }
        | StateReturn::MapSize { .. }
        | StateReturn::MapIsEmpty { .. }
        | StateReturn::ListLength { .. }
        | StateReturn::ListIsEmpty { .. }
        | StateReturn::ListHead { .. }
        | StateReturn::HistoricMerkleIsFull { .. }
        | StateReturn::MerkleIsFull { .. } => {}
    }
    names.into_inner()
}

pub(crate) fn circuit_contains_witness(circuit: &StatefulCircuit) -> bool {
    circuit.actions.iter().any(action_contains_witness)
        || match &circuit.return_value {
            StateReturn::Effectful { body } => plan_contains_witness(body),
            StateReturn::Expression { value }
            | StateReturn::SetMember { value, .. }
            | StateReturn::HistoricMerkleCheckRoot { root: value, .. }
            | StateReturn::MerkleCheckRoot { root: value, .. } => {
                expression_contains_witness(value)
            }
            StateReturn::MapMember { key, .. } | StateReturn::MapLookup { key, .. } => {
                expression_contains_witness(key)
            }
            _ => false,
        }
}

fn plan_contains_witness(plan: &ReturnPlan) -> bool {
    match plan {
        ReturnPlan::Value { value } => expression_contains_witness(value),
        ReturnPlan::Sequence { actions, result } => {
            actions.iter().any(action_contains_witness) || plan_contains_witness(result)
        }
        ReturnPlan::Let { bindings, result } => {
            bindings
                .iter()
                .any(|binding| expression_contains_witness(&binding.value))
                || plan_contains_witness(result)
        }
        ReturnPlan::Conditional {
            condition,
            then,
            otherwise,
        } => {
            expression_contains_witness(condition)
                || plan_contains_witness(then)
                || plan_contains_witness(otherwise)
        }
    }
}

#[cfg(test)]
mod tests;

#[cfg(test)]
mod graph_diagnostics;
