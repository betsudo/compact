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

//! Small recursive dispatch; domain owners retain exact checks and child order.
use super::super::validate;
use super::*;
mod assertions;
mod conversions;
mod external;
mod literals;
mod persistent;
mod queries;
mod value;
mod witness;

type OperationLowerer<'env> = fn(
    &mut Lowerer<'env>,
    &Expr,
    &Scope,
    &mut Vec<Binding>,
    &str,
) -> Result<(Operation, Type), RecordingGap>;
type ValueLowerer<'env> =
    fn(&mut Lowerer<'env>, &Expr, &Scope, &mut Vec<Binding>, &str) -> Result<Value, RecordingGap>;
impl Lowerer<'_> {
    pub(super) fn expression(
        &mut self,
        expression: &Expr,
        scope: &Scope,
        bindings: &mut Vec<Binding>,
        path: &str,
    ) -> Result<Value, RecordingGap> {
        self.spend(path)?;
        // Preserve original early returns: no additional validation or emit.
        let direct: Option<ValueLowerer<'_>> = match expression {
            Expr::Parameter { .. } => Some(Self::parameter_value),
            Expr::Let { .. } => Some(Self::control_value),
            Expr::Sequence { .. } => Some(Self::control_value),
            Expr::If { .. } => Some(Self::control_value),
            Expr::Coerce { .. } => Some(Self::conversion_value),
            Expr::FieldCast { .. } => Some(Self::conversion_value),
            Expr::Call { .. } => Some(Self::call_value),
            _ => None,
        };
        if let Some(lower) = direct {
            return lower(self, expression, scope, bindings, path).inspect_err(|_| {
                refused(self.observer, RefusalSite::node(Owner::Expr(expression)))
            });
        }
        // Select before calling; operation families share one Result slot.
        let lower: OperationLowerer<'_> = match expression {
            Expr::Unit => Self::literal_operation,
            Expr::Boolean { .. } => Self::literal_operation,
            Expr::FieldLiteral { .. } => Self::literal_operation,
            Expr::UnsignedLiteral { .. } => Self::literal_operation,
            Expr::BytesLiteral { .. }
            | Expr::EnumVariant { .. }
            | Expr::Default { .. }
            | Expr::StructLiteral { .. }
            | Expr::StructField { .. }
            | Expr::TupleIndex { .. }
            | Expr::Tuple { .. }
            | Expr::Vector { .. } => Self::aggregate,
            Expr::VectorMap { .. } => Self::vector_map,
            Expr::VectorFoldCall { .. } => Self::vector_fold_call,
            Expr::VectorFold { .. } => Self::vector_fold,
            Expr::CreateZswapInput { .. } | Expr::CreateZswapOutput { .. } => Self::zswap,
            Expr::EmitShieldedSpend { .. }
            | Expr::EmitShieldedBurn { .. }
            | Expr::EmitShieldedMint { .. }
            | Expr::EmitShieldedReceive { .. }
            | Expr::EmitUnshieldedSpend { .. }
            | Expr::EmitUnshieldedReceive { .. }
            | Expr::EmitUnshieldedMint { .. }
            | Expr::EmitUnshieldedBurn { .. }
            | Expr::EmitMisc { .. }
            | Expr::EmitPaused { .. }
            | Expr::EmitUnpaused { .. } => Self::emit_event,
            Expr::KernelClaim { .. }
            | Expr::KernelMintShielded { .. }
            | Expr::KernelUnshieldedEffect { .. } => Self::kernel,
            Expr::NativeWitnessCall {
                builtin: NativeWitnessBuiltin::OwnPublicKey,
            } => Self::query_operation,
            Expr::KernelBlockTimeLessThan { .. } | Expr::KernelBlockTimeGreaterThan { .. } => {
                Self::query_operation
            }
            Expr::KernelSelf { .. } => Self::query_operation,
            Expr::KernelBalance { .. }
            | Expr::KernelBalanceLessThan { .. }
            | Expr::KernelBalanceGreaterThan { .. } => Self::query_operation,
            Expr::DegradeToTransient { .. }
            | Expr::UpgradeFromTransient { .. }
            | Expr::TransientHash { .. }
            | Expr::HashToCurve { .. }
            | Expr::TransientCommit { .. } => Self::transient_crypto,
            Expr::MerkleCheckRoot { .. } | Expr::HistoricMerkleCheckRoot { .. } => {
                Self::query_operation
            }
            Expr::FieldToBytes32 { .. } => Self::conversion_operation,
            Expr::VectorToBytes { .. }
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
            | Expr::EnumCast { .. } => Self::conversion_operation,
            Expr::PersistentHash { .. } | Expr::Keccak256 { .. } | Expr::Sha512 { .. } => {
                Self::persistent_operation
            }
            Expr::PersistentCommit { .. } => Self::persistent_operation,
            Expr::MapMember { .. }
            | Expr::MapLookup { .. }
            | Expr::NestedMapLookup { .. }
            | Expr::MapIsEmpty { .. }
            | Expr::MapSize { .. } => Self::map_expression,
            Expr::SetMember { .. } => Self::query_operation,
            Expr::SetSize { .. } => Self::query_operation,
            Expr::SetIsEmpty { .. } => Self::query_operation,
            Expr::ListLength { .. } | Expr::ListIsEmpty { .. } | Expr::ListHead { .. } => {
                Self::query_operation
            }
            Expr::CellRead { .. } => Self::query_operation,
            Expr::CounterLessThan { .. } => Self::query_operation,
            Expr::CounterRead { .. } => Self::query_operation,
            Expr::JubjubPointX { .. }
            | Expr::JubjubPointY { .. }
            | Expr::JubjubScalarFromNative { .. }
            | Expr::EcMulGenerator { .. }
            | Expr::EcNeg { .. }
            | Expr::ConstructJubjubPoint { .. }
            | Expr::EcMul { .. }
            | Expr::EcAdd { .. } => Self::jubjub_selected,
            Expr::Secp256k1Neg { .. }
            | Expr::Secp256k1Inv { .. }
            | Expr::Secp256k1PointX { .. }
            | Expr::Secp256k1PointY { .. } => Self::secp256k1_unary,
            Expr::Add { .. }
            | Expr::Subtract { .. }
            | Expr::Multiply { .. }
            | Expr::Compare { .. }
            | Expr::Equal { .. }
            | Expr::NotEqual { .. }
            | Expr::UnsignedAdd { .. }
            | Expr::UnsignedSubtract { .. }
            | Expr::UnsignedMultiply { .. } => Self::binary,
            Expr::UnsignedCast { .. } => Self::conversion_operation,
            Expr::Assert { .. } => Self::assertion_operation,
            Expr::WitnessCall { .. } => Self::witness_operation,
            Expr::ExternalContractCall { .. } if self.private_external_calls => {
                Self::external_operation
            }
            Expr::ExternalContractCall { .. } => {
                return Err(self.unsupported_expression_reason(
                    expression,
                    path,
                    "external invocation connection is unavailable",
                ));
            }
            _ => return Err(self.unsupported_expression(expression, path)),
        };
        let (operation, ty) = lower(self, expression, scope, bindings, path)
            .inspect_err(|_| refused(self.observer, RefusalSite::node(Owner::Expr(expression))))?;
        // This is an owned inferred output, not an original Type occurrence.
        self.declarations
            .types()
            .validate_at(&ty, path)
            .inspect_err(|_| refused(self.observer, RefusalSite::unavailable()))?;
        Ok(self.emit(operation, ty, bindings, path))
    }
    fn jubjub_selected(
        &mut self,
        expression: &Expr,
        scope: &Scope,
        bindings: &mut Vec<Binding>,
        path: &str,
    ) -> Result<(Operation, Type), RecordingGap> {
        let lower: OperationLowerer<'_> = if matches!(
            expression,
            Expr::JubjubPointX { .. } | Expr::JubjubPointY { .. }
        ) {
            Self::jubjub_coordinate
        } else if matches!(expression, Expr::ConstructJubjubPoint { .. }) {
            Self::jubjub_constructor
        } else {
            Self::jubjub
        };
        lower(self, expression, scope, bindings, path)
    }
}
#[cfg(test)]
mod dispatch_tests;

#[cfg(test)]
mod boundary_tests;
