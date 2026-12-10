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

//! Bounded straight-line body over an already validated/projected graph.
//!
//! Unsupported shapes select the existing Circuit renderer. This module owns
//! no admission, source authority, capability, runtime or public Program API.
use super::*;

#[derive(Debug)]
pub(super) enum ProbeError {
    Unsupported { path: String, reason: &'static str },
    Render(RecordingGap),
}

pub(super) struct LinearProbe {
    /// Expects E, __compact_executor and ordinal ingress. Returns Result<(E, T)>.
    /// An immediately invoked closure supplies the private ? error boundary.
    /// It never finishes the executor; a separate caller must finish once.
    pub(super) body: syn::Expr,
    pub(super) executor_bounds: Vec<syn::TypeParamBound>,
    pub(super) slots: Vec<FunctionalCellSlot>,
}

fn unsupported(path: &str, reason: &'static str) -> ProbeError {
    ProbeError::Unsupported {
        path: path.into(),
        reason,
    }
}

fn carrier(value: &Value, path: &str) -> Result<(), ProbeError> {
    if !crate::pure_semantics::ownership::copy_type(&value.ty) {
        return Err(unsupported(
            path,
            "owned carriers require cleanup qualification",
        ));
    }
    match &value.ty {
        Type::Unit | Type::Boolean | Type::Field => Ok(()),
        Type::Unsigned { max }
            if matches!(
                crate::unsigned_maximum(max),
                Ok(crate::UnsignedMaximum::Small(_))
            ) =>
        {
            Ok(())
        }
        _ => Err(unsupported(path, "carrier outside the bounded probe")),
    }
}

// Classify the complete already-checked graph before constructing a Renderer
// or lowering any prefix. An unsupported tail must keep the original renderer's
// exact diagnostics and body, even if a future lowering helper could fail early.
fn eligible(program: &FunctionalProgram<'_, '_>) -> Result<(), ProbeError> {
    let plan = program.checked().plan();
    for parameter in &plan.parameters {
        carrier(parameter, "parameters")?;
    }
    for binding in &plan.body.bindings {
        carrier(&binding.value, &binding.path)?;
        match &binding.operation {
            Operation::CellRead(_) => {}
            Operation::CellWrite { value, .. } => carrier(value, &binding.path)?,
            Operation::Literal(
                Literal::Unit | Literal::Boolean(_) | Literal::Field(_) | Literal::Unsigned(_),
            ) => {}
            Operation::Add(left, right) | Operation::Multiply(left, right)
                if binding.value.ty == Type::Field
                    && left.ty == Type::Field
                    && right.ty == Type::Field => {}
            Operation::UnsignedAdd(left, right) => {
                carrier(left, &binding.path)?;
                carrier(right, &binding.path)?;
            }
            Operation::If { .. } => {
                return Err(unsupported(&binding.path, "branches remain nested"));
            }
            Operation::Call { .. } | Operation::PureCall { .. } => {
                return Err(unsupported(&binding.path, "calls remain nested"));
            }
            Operation::VectorFold { .. } | Operation::VectorMap { .. } => {
                return Err(unsupported(&binding.path, "folds and maps remain nested"));
            }
            Operation::Witness { .. } => {
                return Err(unsupported(
                    &binding.path,
                    "witnesses require execution qualification",
                ));
            }
            _ => {
                return Err(unsupported(
                    &binding.path,
                    "operation outside the bounded probe",
                ));
            }
        }
    }
    carrier(&plan.body.result, "result")
}

pub(super) fn render(program: &FunctionalProgram<'_, '_>) -> Result<LinearProbe, ProbeError> {
    eligible(program)?;
    let checked = program.checked();
    let plan = checked.plan();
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
    let mut statements = Vec::<syn::Stmt>::new();
    for (index, parameter) in plan.parameters.iter().enumerate() {
        carrier(parameter, "parameters")?;
        if parameter.ty != Type::Unit {
            let target = name(parameter);
            let input = format_ident!("__compact_param_{index}");
            let ty = rust_type(&parameter.ty)
                .map_err(|error| ProbeError::Render(invalid("parameters", error.to_string())))?;
            statements.push(syn::parse_quote!(let #target: #ty = #input;));
        }
    }
    statements.push(syn::parse_quote!(let __compact_execution = __compact_executor;));
    for binding in &plan.body.bindings {
        carrier(&binding.value, &binding.path)?;
        let output = name(&binding.value);
        let ty = rust_type(&binding.value.ty)
            .map_err(|error| ProbeError::Render(invalid(&binding.path, error.to_string())))?;
        match &binding.operation {
            Operation::CellRead(slot) => {
                let slot = renderer
                    .cell(*slot, &binding.value.ty, false, &binding.path)
                    .map_err(ProbeError::Render)?;
                statements.push(syn::parse_quote! {
                    let (__compact_execution, #output) =
                        <E as crate::runtime::functional::CellRead<#ty>>::read(__compact_execution, #slot)?;
                });
            }
            Operation::CellWrite { slot, value: input } => {
                carrier(input, &binding.path)?;
                let slot = renderer
                    .cell(*slot, &input.ty, true, &binding.path)
                    .map_err(ProbeError::Render)?;
                let input_ty = rust_type(&input.ty).map_err(|error| {
                    ProbeError::Render(invalid(&binding.path, error.to_string()))
                })?;
                let input = value(input);
                statements.push(syn::parse_quote! {
                    let __compact_execution =
                        <E as crate::runtime::functional::CellWrite<#input_ty>>::write(__compact_execution, #slot, #input)?;
                });
            }
            Operation::Literal(
                Literal::Unit | Literal::Boolean(_) | Literal::Field(_) | Literal::Unsigned(_),
            )
            | Operation::UnsignedAdd(..)
            | Operation::Add(..)
            | Operation::Multiply(..) => {
                let expression = pure(binding, &binding.operation).map_err(ProbeError::Render)?;
                statements.push(syn::parse_quote!(let #output: #ty = #expression;));
            }
            Operation::If { .. } => {
                return Err(unsupported(&binding.path, "branches remain nested"));
            }
            Operation::Call { .. } | Operation::PureCall { .. } => {
                return Err(unsupported(&binding.path, "calls remain nested"));
            }
            Operation::VectorFold { .. } | Operation::VectorMap { .. } => {
                return Err(unsupported(&binding.path, "folds and maps remain nested"));
            }
            Operation::Witness { .. } => {
                return Err(unsupported(
                    &binding.path,
                    "witnesses require execution qualification",
                ));
            }
            _ => {
                return Err(unsupported(
                    &binding.path,
                    "operation outside the bounded probe",
                ));
            }
        }
    }
    carrier(&plan.body.result, "result")?;
    let result = value(&plan.body.result);
    let result_ty = rust_type(&plan.result_type)
        .map_err(|error| ProbeError::Render(invalid("result", error.to_string())))?;
    Ok(LinearProbe {
        body: syn::parse_quote!((|__compact_executor: E|
            -> Result<(E, #result_ty), crate::runtime::CompactError> {
            #(#statements)*
            Ok::<_, crate::runtime::CompactError>((__compact_execution, #result))
        })(__compact_executor)),
        executor_bounds: renderer.executor_bounds,
        slots: renderer.slots,
    })
}

#[cfg(test)]
mod tests;
