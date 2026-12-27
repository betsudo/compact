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

//! Syntax-independent recording plans with staged admission (ADR-0355).
//! Checking promises this bounded fragment can render, not transaction readiness
//! or proof validity. Replay, transcript partitioning and proof remain runtime gates.

mod context_free;
mod declarations;
pub(crate) mod functional;
pub(super) mod functional_items;
mod functional_kernel;
mod functional_lists;
mod functional_maps;
mod functional_merkle;
mod functional_metadata;
mod functional_paths;
mod functional_pure_blocks;
mod functional_qualified_storage;
mod functional_render;
mod functional_sets;
mod functional_witnesses;
mod kernel_shapes;
mod lower;
mod vector_fold_syntax;
use crate::source_diagnostics::RefusalObserver;
mod model;
mod private_external;
#[cfg(all(test, feature = "experimental-recording-plan"))]
mod property_tests;
#[cfg(test)]
mod public_effects;
mod pure_certification;
mod rejection;
mod render;
#[cfg(all(test, feature = "experimental-recording-plan"))]
mod resource_tests;
#[cfg(test)]
mod tests;
mod type_environment;
mod validate;
pub(crate) use validate::map_cell_type;
#[cfg(test)]
mod vector_fold_ingress_tests;
#[cfg(test)]
mod vector_fold_tests;

/// Current typed graph paths for explicit historical-to-Fold admission tests.
#[cfg(test)]
pub(super) fn fold_paths(checked: &CheckedPlan) -> Vec<String> {
    let mut paths = Vec::new();
    let mut blocks = vec![&checked.plan().body];
    while let Some(block) = blocks.pop() {
        for binding in &block.bindings {
            match &binding.operation {
                model::Operation::VectorFold { body, .. } => {
                    paths.push(binding.path.clone());
                    blocks.push(body);
                }
                model::Operation::VectorMap { body, .. } | model::Operation::Call { body, .. } => {
                    blocks.push(body)
                }
                model::Operation::If {
                    then, otherwise, ..
                } => {
                    blocks.push(then);
                    blocks.push(otherwise);
                }
                _ => {}
            }
        }
    }
    paths
}

use super::{RecordingGap, RecordingGapCode, recording_plan::TypedPlan};
use crate::ir::{LedgerField, PureCircuit, StatefulCircuit, WitnessDeclaration};
pub(super) use model::CheckedPlan;
#[cfg(test)]
pub(super) use public_effects::has_public_program;
pub(super) use rejection::{DiagnosticPlanError, LoweringRejection};
use std::collections::HashMap;

/// Historical gap-only adapter used by test oracles. Production retains typed
/// refusal provenance; Invalid always aborts generation.
#[cfg(test)]
#[derive(Debug)]
pub(super) enum PlanError {
    Unsupported(RecordingGap),
    Invalid(RecordingGap),
}

#[cfg(test)]
pub(super) fn check(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
) -> Result<CheckedPlan, PlanError> {
    check_with_calls(circuit, ledger, witnesses, &HashMap::new(), &HashMap::new())
}

#[cfg(test)]
pub(super) fn check_with_calls(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
) -> Result<CheckedPlan, PlanError> {
    check_with_calls_diagnostic(circuit, ledger, witnesses, pure, circuits).map_err(Into::into)
}

#[cfg(test)]
pub(super) fn check_with_calls_diagnostic(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
) -> Result<CheckedPlan, DiagnosticPlanError> {
    check_with_calls_observed(circuit, ledger, witnesses, pure, circuits, None)
}
pub(super) fn check_with_calls_observed(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
    observer: Option<&dyn RefusalObserver>,
) -> Result<CheckedPlan, DiagnosticPlanError> {
    let types = type_environment::TypeEnvironment::from_sources_observed(
        circuit, ledger, witnesses, pure, circuits, observer,
    )
    .map_err(|gap| DiagnosticPlanError::Unsupported(gap.into()))?;
    let declarations = declarations::Declarations::with_calls(ledger, witnesses, pure, circuits)
        .with_type_environment(types)
        .with_root(circuit);
    let lowered = if observer.is_some() {
        lower::lower_with_pure_calls_observed(circuit, &declarations, pure, circuits, observer)
    } else {
        lower::lower_with_pure_calls(circuit, &declarations, pure, circuits)
    }
    .map_err(DiagnosticPlanError::Unsupported)?;
    let declarations = declarations
        .with_certificates(lowered.certificates, pure)
        .map_err(DiagnosticPlanError::Invalid)?
        .with_vector_projections(lowered.vector_projections)
        .with_external_sites(lowered.external_sites);
    validate::check(lowered.plan, declarations).map_err(DiagnosticPlanError::Invalid)
}

#[cfg(test)]
pub(super) fn lower_with_calls(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
) -> Result<TypedPlan, PlanError> {
    lower_with_calls_diagnostic(circuit, ledger, witnesses, pure, circuits).map_err(Into::into)
}

#[cfg(test)]
pub(super) fn lower_with_calls_diagnostic(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
) -> Result<TypedPlan, DiagnosticPlanError> {
    lower_with_calls_observed(circuit, ledger, witnesses, pure, circuits, None)
}
pub(super) fn lower_with_calls_observed(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
    observer: Option<&dyn RefusalObserver>,
) -> Result<TypedPlan, DiagnosticPlanError> {
    render(&check_with_calls_observed(
        circuit, ledger, witnesses, pure, circuits, observer,
    )?)
    .map_err(DiagnosticPlanError::Invalid)
}

pub(super) fn render(plan: &CheckedPlan) -> Result<TypedPlan, RecordingGap> {
    render::render(plan)
}

/// Private test driver, deliberately outside ordinary recording admission.
/// It retains the same declaration, type, resource and independent SSA checks.
#[cfg(test)]
pub(super) fn private_external_plan(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
) -> Result<(TypedPlan, syn::Item), crate::RenderError> {
    let failure = |gap: RecordingGap| crate::RenderError::RecordingPlanInvariant {
        path: gap.path,
        detail: gap.detail,
    };
    let types = type_environment::TypeEnvironment::from_sources_observed(
        circuit, ledger, witnesses, pure, circuits, None,
    )
    .map_err(failure)?;
    let declarations = declarations::Declarations::with_calls(ledger, witnesses, pure, circuits)
        .with_type_environment(types)
        .with_root(circuit);
    let lowered = lower::lower_private_external(circuit, &declarations, pure, circuits)
        .map_err(|rejection| failure(rejection.into_parts().0))?;
    let declarations = declarations
        .with_certificates(lowered.certificates, pure)
        .map_err(failure)?
        .with_vector_projections(lowered.vector_projections)
        .with_external_sites(lowered.external_sites);
    let checked = validate::check(lowered.plan, declarations).map_err(failure)?;
    let provider = private_external::provider_trait(checked.declarations().external_sites())
        .map_err(failure)?;
    Ok((render(&checked).map_err(failure)?, provider))
}

#[cfg(test)]
pub(super) fn lower(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
) -> Result<TypedPlan, PlanError> {
    render(&check(circuit, ledger, witnesses)?).map_err(PlanError::Invalid)
}

fn invalid(path: &str, detail: impl Into<String>) -> RecordingGap {
    RecordingGap {
        resource: None,
        code: RecordingGapCode::UnsupportedExpression,
        ir_node: "RecordedPlan".into(),
        path: path.into(),
        detail: detail.into(),
    }
}
