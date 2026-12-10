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

//! Native free-function binding presentation, after no new admission decision.
//!
//! Both native layouts retain the original source keys and pass these selected
//! identifiers directly to their existing lexical binding maps. Header guards
//! still validate/refuse each original parameter at their original call sites.

use std::collections::{BTreeSet, HashMap};

use syn::ext::IdentExt;

use crate::ir::StatefulCircuit;

pub(crate) fn idents(
    circuit: &StatefulCircuit,
    stateful_circuits: &HashMap<&str, &StatefulCircuit>,
) -> Vec<syn::Ident> {
    if circuit.parameters.is_empty() {
        return Vec::new();
    }
    // These are the shared native owners' fixed bindings and unqualified
    // constructors/providers. Keep one policy across general/selective routes.
    let mut reserved = [
        "context",
        "witnesses",
        "frame",
        "meter",
        "result",
        "read_value",
        "total_cost",
        "private_transcript_outputs",
        "read_step",
        "step",
        "call_step",
        "Private",
        "W",
        "TryWitnesses",
        "LedgerView",
        "runtime",
        "midnight_compact_runtime",
        "core",
        "std",
        "Vec",
    ]
    .map(str::to_owned)
    .into_iter()
    .collect::<BTreeSet<_>>();
    for parameter in &circuit.parameters {
        if let Ok(ident) = super::ident(&parameter.name) {
            let name = ident.unraw().to_string();
            // The native owners reserve their generated SSA namespace here.
            // Shared ingress hygiene handles prelude variants and Unicode.
            if name.starts_with("__compact_") {
                reserved.insert(name);
            }
        }
    }
    // Pure calls and typed constructors already use qualified paths. Stateful
    // calls emitted by the general native owner may be unqualified. First
    // allocate with the fixed namespace: if none of those bindings can shadow
    // a stateful declaration, no body inspection is needed. Otherwise inspect
    // the body so an unused declaration cannot rename a source parameter.
    // Deep bodies without a possible collision avoid this extra recursive walk.
    let provisional_reserved = reserved.iter().map(String::as_str).collect::<Vec<_>>();
    let provisional = super::parameter_idents(&circuit.parameters, &provisional_reserved);
    let callee_names = stateful_circuits
        .keys()
        .filter_map(|name| super::ident(name).ok())
        .map(|ident| ident.unraw().to_string())
        .collect::<BTreeSet<_>>();
    if !provisional
        .iter()
        .any(|ident| callee_names.contains(&ident.unraw().to_string()))
    {
        return provisional;
    }
    for name in crate::circuit_analysis::native_parameter_callees(circuit, stateful_circuits) {
        if let Ok(ident) = super::ident(&name) {
            reserved.insert(ident.unraw().to_string());
        }
    }
    let reserved = reserved.iter().map(String::as_str).collect::<Vec<_>>();
    super::parameter_idents(&circuit.parameters, &reserved)
}
