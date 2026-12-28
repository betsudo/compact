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

//! Private source operation; ordinary entry points never enable this lowerer.
use super::*;

impl Lowerer<'_> {
    pub(super) fn external_operation(
        &mut self,
        expression: &Expr,
        scope: &Scope,
        bindings: &mut Vec<Binding>,
        path: &str,
    ) -> Result<(Operation, Type), RecordingGap> {
        let Expr::ExternalContractCall {
            receiver,
            declaration,
            circuit,
            arguments,
        } = expression
        else {
            unreachable!("external operation dispatcher")
        };
        let member = crate::external_contract_calls::validate_signature(
            declaration,
            circuit,
            arguments.len(),
        )
        .map_err(|error| invalid(path, error.to_string()))?;
        let receiver = self.expression(receiver, scope, bindings, &format!("{path}.receiver"))?;
        if receiver.ty != declaration.reference_type {
            return Err(invalid(
                path,
                "external receiver differs from source reference type",
            ));
        }
        let mut values = Vec::new();
        for (index, (argument, ty)) in arguments.iter().zip(&member.parameter_types).enumerate() {
            let argument_path = format!("{path}.arguments[{index}]");
            let value = self.expression(argument, scope, bindings, &argument_path)?;
            values.push(self.coerce(value, ty, bindings, &argument_path)?);
        }
        let result = member.result_type.clone();
        let site = self.external_sites.len();
        self.external_sites
            .push(super::super::super::private_external::ExternalSite {
                path: path.to_owned(),
                declaration: declaration.clone(),
                circuit: circuit.clone(),
                receiver: receiver.clone(),
                arguments: values.clone(),
            });
        Ok((
            Operation::ExternalCall {
                site,
                receiver,
                arguments: values,
            },
            result,
        ))
    }
}
