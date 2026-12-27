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

//! Independent source-site authority for a private, test-driver-only lowering.
use crate::ir::ExternalContractDeclaration;

#[cfg(test)]
mod tests;

#[derive(Debug)]
pub(super) struct ExternalSite {
    pub path: String,
    pub declaration: ExternalContractDeclaration,
    pub circuit: String,
    pub receiver: super::model::Value,
    pub arguments: Vec<super::model::Value>,
}

#[cfg(test)]
pub(super) fn provider_trait(sites: &[ExternalSite]) -> Result<syn::Item, super::RecordingGap> {
    let mut methods = Vec::<syn::TraitItem>::new();
    for (index, site) in sites.iter().enumerate() {
        let selected = crate::external_contract_calls::validate_signature(
            &site.declaration,
            &site.circuit,
            site.declaration
                .circuits
                .iter()
                .find(|m| m.name == site.circuit)
                .ok_or_else(|| super::invalid(&site.path, "source external selector missing"))?
                .parameter_types
                .len(),
        )
        .map_err(|error| super::invalid(&site.path, error.to_string()))?;
        let method = quote::format_ident!("call_{index}");
        let receiver = crate::rust_type(&site.declaration.reference_type)
            .map_err(|error| super::invalid(&site.path, error.to_string()))?;
        let result = crate::rust_type(&selected.result_type)
            .map_err(|error| super::invalid(&site.path, error.to_string()))?;
        let mut arguments = Vec::<syn::FnArg>::new();
        for (i, ty) in selected.parameter_types.iter().enumerate() {
            let name = quote::format_ident!("argument_{i}");
            let ty = crate::rust_type(ty)
                .map_err(|error| super::invalid(&site.path, error.to_string()))?;
            arguments.push(syn::parse_quote!(#name: #ty));
        }
        methods.push(syn::parse_quote! {
            fn #method<'call>(&'call self, selector: &str,
                context: &runtime::context::CircuitContext<Private>,
                meter: &runtime::context::WitnessReadMeter<'_>,
                site: runtime::transaction::ExternalCallContext<'_>, receiver: #receiver,
                #(#arguments),*
            ) -> Result<runtime::transaction::ObservedExternalCallOutcome<'call, #result>, runtime::CompactError>;
        });
    }
    Ok(syn::parse_quote! {
        /// Private recording provider. Dispatch the raw selector and return an
        /// outcome checked against the actual staged callee; no expected hash.
        pub trait PrivateExternalCalls<Private> { #(#methods)* }
    })
}
