// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Private generated test driver; never entered by a public render API.
use super::*;

pub(crate) fn render_items(
    circuit: &StatefulCircuit,
    ledger: &HashMap<&str, &LedgerField>,
    witnesses: &HashMap<&str, &WitnessDeclaration>,
    pure: &HashMap<&str, &PureCircuit>,
    circuits: &HashMap<&str, &StatefulCircuit>,
) -> Result<Vec<syn::Item>, RenderError> {
    let (plan, provider) =
        effect_plan::private_external_plan(circuit, ledger, witnesses, pure, circuits)?;
    let mut args = Vec::<syn::FnArg>::new();
    for (index, parameter) in circuit.parameters.iter().enumerate() {
        ident(&parameter.name)?;
        let name = quote::format_ident!("__compact_param_{index}");
        let ty = rust_type(&parameter.ty)?;
        args.push(syn::parse_quote!(#name: #ty));
    }
    let name = ident(&format!("{}_private_recorded", circuit.name))?;
    let result_ty = rust_type(&circuit.result)?;
    let uses_witness = circuit_uses_witness(circuit, circuits, &mut HashSet::new())?;
    let mut item = item::assemble(
        circuit,
        circuits,
        &HashSet::new(),
        false,
        uses_witness,
        &name,
        &args,
        &plan.steps,
        &[],
        &plan.result,
        &result_ty,
    )?;
    let syn::Item::Fn(function) = &mut item else {
        unreachable!("recorded item assembler produces a function")
    };
    // The provider is borrowed for the invocation. It may return an immutable
    // borrow of a previously staged callee, never a temporary or caller state.
    function
        .sig
        .generics
        .params
        .insert(0, syn::parse_quote!('call));
    function.sig.generics.params.push(syn::parse_quote!(
        ExternalProvider: PrivateExternalCalls<Private>
    ));
    function.sig.inputs.push(syn::parse_quote!(
        external_provider: &'call ExternalProvider
    ));
    function.attrs.push(syn::parse_quote!(#[doc(hidden)]));
    let source_name = &circuit.name;
    let source_name: syn::Item = syn::parse_quote! {
        /// Actual Compact source entry point, independent of the private Rust name.
        pub const PRIVATE_SOURCE_CIRCUIT: &str = #source_name;
    };
    Ok(vec![provider, source_name, item])
}
