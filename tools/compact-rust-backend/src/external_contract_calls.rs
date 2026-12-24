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

//! Experimental source interface checks. No installed operation or invocation admission.
use crate::ir::{Expr, ExternalContractCircuit, ExternalContractDeclaration, Type};
use crate::{RenderError, collect_named_types, rust_type};
use std::collections::{BTreeMap, HashSet};

fn invalid(detail: impl Into<String>) -> RenderError {
    RenderError::InvalidExternalContractCall(detail.into())
}

/// Validate all source members, including unselected siblings. Raw selectors stay raw.
pub(crate) fn validate_declaration(
    declaration: &ExternalContractDeclaration,
) -> Result<(), RenderError> {
    // These metadata strings never become Rust identifiers. Preserve raw bytes;
    // source lexical legality and installed-interface authority are separate gates.
    if declaration.name.is_empty() {
        return Err(invalid("empty raw contract declaration name"));
    }
    let Type::Struct { fields, .. } = &declaration.reference_type else {
        return Err(invalid(
            "reference_type must retain its nominal contract address struct",
        ));
    };
    if !matches!(fields.as_slice(), [field] if field.name == "bytes" && field.ty == (Type::Bytes { length: 32 }))
    {
        return Err(invalid("reference_type must have exactly bytes: Bytes<32>"));
    }
    let mut structs = BTreeMap::new();
    let mut enums = BTreeMap::new();
    collect_named_types(&declaration.reference_type, &mut structs, &mut enums)?;
    rust_type(&declaration.reference_type)?;
    let mut names = HashSet::new();
    for member in &declaration.circuits {
        if member.name.is_empty() {
            return Err(invalid("empty raw interface circuit name"));
        }
        if !names.insert(member.name.as_str()) {
            return Err(invalid(format!(
                "duplicate interface circuit {}",
                member.name
            )));
        }
        for ty in member
            .parameter_types
            .iter()
            .chain(std::iter::once(&member.result_type))
        {
            collect_named_types(ty, &mut structs, &mut enums)?;
            rust_type(ty)?;
        }
        // declared_pure is a source fact. Proof applicability is intentionally absent.
    }
    Ok(())
}

pub(crate) fn validate_signature<'a>(
    declaration: &'a ExternalContractDeclaration,
    circuit: &str,
    argument_count: usize,
) -> Result<&'a ExternalContractCircuit, RenderError> {
    validate_declaration(declaration)?;
    let member = declaration
        .circuits
        .iter()
        .find(|member| member.name == circuit)
        .ok_or_else(|| invalid(format!("unknown interface circuit {circuit}")))?;
    if member.parameter_types.len() != argument_count {
        return Err(invalid(format!(
            "interface circuit {circuit} expects {} arguments, got {}",
            member.parameter_types.len(),
            argument_count
        )));
    }
    Ok(member)
}

/// Existing expression/type owners check each child exactly once, receiver first.
/// The returned signature type never confers execution or installed-key authority.
pub(crate) fn validate_call<'a>(
    declaration: &'a ExternalContractDeclaration,
    receiver: &Expr,
    circuit: &str,
    arguments: &[Expr],
    mut type_of: impl FnMut(&Expr) -> Result<Type, RenderError>,
) -> Result<&'a Type, RenderError> {
    let member = validate_signature(declaration, circuit, arguments.len())?;
    if type_of(receiver)? != declaration.reference_type {
        return Err(invalid(
            "receiver type differs from the exact declared reference_type",
        ));
    }
    for (argument, expected) in arguments.iter().zip(&member.parameter_types) {
        let actual = type_of(argument)?;
        // Reuse the ordinary typed argument conversion rules without publishing syntax.
        crate::pure_semantics::coercion::plan_coercion(&actual, expected)?;
    }
    Ok(&member.result_type)
}

#[cfg(test)]
pub(crate) mod tests;
