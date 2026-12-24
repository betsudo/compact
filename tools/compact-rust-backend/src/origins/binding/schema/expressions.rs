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

use super::*;
pub(super) fn expression(value: &Expr) -> Schema<'_> {
    let mut s = Schema::new();
    macro_rules! unary {
        ($tag:literal,$field:literal,$v:expr) => {{
            s.tag($tag);
            s.node($field, Owner::Expr($v));
        }};
    }
    macro_rules! binary {
        ($tag:literal,$a:literal,$l:expr,$b:literal,$r:expr) => {{
            s.tag($tag);
            s.node($a, Owner::Expr($l));
            s.node($b, Owner::Expr($r));
        }};
    }
    macro_rules! slot {
        ($tag:literal,$field:expr,$index:expr) => {{
            s.tag($tag);
            s.text("field", $field);
            s.number("index", *$index);
        }};
    }
    match value {
        Expr::Unit => s.unit("unit"),
        Expr::Default { ty } => {
            s.tag("default");
            s.node("ty", Owner::Type(ty));
        }
        Expr::Boolean { value } => {
            s.tag("boolean");
            s.field("value", Value::Scalar(Scalar::Bool(*value)));
        }
        Expr::FieldLiteral { value } => {
            s.tag("field_literal");
            s.text("value", value);
        }
        Expr::BytesLiteral { bytes } => {
            s.tag("bytes_literal");
            s.array("bytes", Slice::Bytes(bytes));
        }
        Expr::UnsignedLiteral { value, max } => {
            s.tag("unsigned_literal");
            s.text("value", value);
            s.text("max", max);
        }
        Expr::UnsignedCast { max, value } => {
            unary!("unsigned_cast", "value", value);
            s.text("max", max);
        }
        Expr::FieldCast { value } => unary!("field_cast", "value", value),
        Expr::FieldToBytes32 { value } => unary!("field_to_bytes32", "value", value),
        Expr::VectorToBytes { value, length } => {
            unary!("vector_to_bytes", "value", value);
            s.size("length", *length);
        }
        Expr::BytesToVector { value, length } => {
            unary!("bytes_to_vector", "value", value);
            s.size("length", *length);
        }
        Expr::UintToBytes { value, length } => {
            unary!("uint_to_bytes", "value", value);
            s.size("length", *length);
        }
        Expr::WideUintToBytes { value, length } => {
            unary!("wide_uint_to_bytes", "value", value);
            s.size("length", *length);
        }
        Expr::BytesToField { value } => unary!("bytes_to_field", "value", value),
        Expr::BytesToUint { value, max } => {
            unary!("bytes_to_uint", "value", value);
            s.text("max", max);
        }
        Expr::BytesZeroPad { value, length } => {
            unary!("bytes_zero_pad", "value", value);
            s.size("length", *length);
        }
        Expr::BytesFromChunks {
            value,
            length,
            chunk_count,
        } => {
            unary!("bytes_from_chunks", "value", value);
            s.size("length", *length);
            s.size("chunk_count", *chunk_count);
        }
        Expr::BytesSlice {
            value,
            start,
            length,
        } => {
            unary!("bytes_slice", "value", value);
            s.size("start", *start);
            s.size("length", *length);
        }
        Expr::JubjubCast { value, ty } => {
            unary!("jubjub_cast", "value", value);
            s.node("ty", Owner::Type(ty));
        }
        Expr::EnumCast { value, ty } => {
            unary!("enum_cast", "value", value);
            s.node("ty", Owner::Type(ty));
        }
        Expr::Secp256k1BytesCast { value, ty } => {
            unary!("secp256k1_bytes_cast", "value", value);
            s.node("ty", Owner::Type(ty));
        }
        Expr::Coerce { value, ty } => {
            unary!("coerce", "value", value);
            s.node("ty", Owner::Type(ty));
        }
        Expr::Parameter { name } => {
            s.tag("parameter");
            s.text("name", name);
        }
        Expr::EnumVariant { ty, variant } => {
            s.tag("enum_variant");
            s.node("ty", Owner::Type(ty));
            s.text("variant", variant);
        }
        Expr::StructField {
            value,
            field,
            index,
        } => {
            unary!("struct_field", "value", value);
            s.text("field", field);
            s.size("index", *index);
        }
        Expr::TupleIndex { value, index } => {
            unary!("tuple_index", "value", value);
            s.size("index", *index);
        }
        Expr::StructLiteral { ty, fields } => {
            s.tag("struct_literal");
            s.node("ty", Owner::Type(ty));
            s.array("fields", Slice::Expr(fields));
        }
        Expr::SetMember {
            field,
            index,
            value,
        } => {
            slot!("set_member", field, index);
            s.node("value", Owner::Expr(value));
        }
        Expr::MapMember { field, index, key } => {
            slot!("map_member", field, index);
            s.node("key", Owner::Expr(key));
        }
        Expr::MapLookup { field, index, key } => {
            slot!("map_lookup", field, index);
            s.node("key", Owner::Expr(key));
        }
        Expr::NestedMapLookup {
            field,
            index,
            outer,
            inner,
        } => {
            slot!("nested_map_lookup", field, index);
            s.node("outer", Owner::Expr(outer));
            s.node("inner", Owner::Expr(inner));
        }
        Expr::ListLength { field, index } => slot!("list_length", field, index),
        Expr::ListIsEmpty { field, index } => slot!("list_is_empty", field, index),
        Expr::ListHead { field, index, ty } => {
            slot!("list_head", field, index);
            s.node("ty", Owner::Type(ty));
        }
        Expr::MerkleCheckRoot { field, index, root } => {
            slot!("merkle_check_root", field, index);
            s.node("root", Owner::Expr(root));
        }
        Expr::HistoricMerkleCheckRoot { field, index, root } => {
            slot!("historic_merkle_check_root", field, index);
            s.node("root", Owner::Expr(root));
        }
        Expr::CellRead { field, index } => slot!("cell_read", field, index),
        Expr::CounterLessThan {
            field,
            index,
            threshold,
        } => {
            slot!("counter_less_than", field, index);
            s.node("threshold", Owner::Expr(threshold));
        }
        Expr::CounterRead { field, index } => slot!("counter_read", field, index),
        Expr::KernelSelf { ty } => {
            s.tag("kernel_self");
            s.node("ty", Owner::Type(ty));
        }
        Expr::SetSize { field, index } => slot!("set_size", field, index),
        Expr::SetIsEmpty { field, index } => slot!("set_is_empty", field, index),
        Expr::MapIsEmpty { field, index } => slot!("map_is_empty", field, index),
        Expr::MapSize { field, index } => slot!("map_size", field, index),
        Expr::Tuple { elements } => {
            s.tag("tuple");
            s.array("elements", Slice::Expr(elements));
        }
        Expr::Vector { element, elements } => {
            s.tag("vector");
            s.node("element", Owner::Type(element));
            s.array("elements", Slice::Expr(elements));
        }
        Expr::VectorMap {
            parameter,
            source,
            body,
            result,
            length,
        } => {
            s.tag("vector_map");
            s.node("parameter", Owner::Parameter(parameter));
            s.node("source", Owner::Expr(source));
            s.node("body", Owner::Expr(body));
            s.node("result", Owner::Type(result));
            s.size("length", *length);
        }
        Expr::VectorFold {
            accumulator,
            items,
            initial,
            sources,
            body,
            length,
        } => {
            s.tag("vector_fold");
            s.node("accumulator", Owner::Parameter(accumulator));
            s.array("items", Slice::Parameter(items));
            s.node("initial", Owner::Expr(initial));
            s.array("sources", Slice::Expr(sources));
            s.node("body", Owner::ReturnPlan(body));
            s.size("length", *length);
        }
        Expr::VectorFoldCall {
            name,
            initial,
            source,
            accumulator,
            element,
            length,
        } => {
            s.tag("vector_fold_call");
            s.text("name", name);
            s.node("initial", Owner::Expr(initial));
            s.node("source", Owner::Expr(source));
            s.node("accumulator", Owner::Type(accumulator));
            s.node("element", Owner::Type(element));
            s.size("length", *length);
        }
        Expr::If {
            condition,
            then,
            otherwise,
        } => {
            s.tag("if");
            s.node("condition", Owner::Expr(condition));
            s.node("then", Owner::Expr(then));
            s.node("otherwise", Owner::Expr(otherwise));
        }
        Expr::Let { bindings, body } => {
            s.tag("let");
            s.array("bindings", Slice::Binding(bindings));
            s.node("body", Owner::Expr(body));
        }
        Expr::Sequence { steps, value } => {
            s.tag("sequence");
            s.array("steps", Slice::Expr(steps));
            s.node("value", Owner::Expr(value));
        }
        Expr::Assert { condition, message } => {
            s.tag("assert");
            s.node("condition", Owner::Expr(condition));
            s.text("message", message);
        }
        Expr::Equal { left, right } => binary!("equal", "left", left, "right", right),
        Expr::NotEqual { left, right } => binary!("not_equal", "left", left, "right", right),
        Expr::Compare {
            operator,
            left,
            right,
        } => {
            binary!("compare", "left", left, "right", right);
            s.text(
                "operator",
                match operator {
                    ComparisonOperator::Less => "less",
                    ComparisonOperator::LessEqual => "less_equal",
                    ComparisonOperator::Greater => "greater",
                    ComparisonOperator::GreaterEqual => "greater_equal",
                },
            );
        }
        Expr::ExternalContractCall {
            receiver,
            declaration,
            circuit,
            arguments,
        } => {
            s.tag("external_contract_call");
            s.node("receiver", Owner::Expr(receiver));
            s.node(
                "declaration",
                Owner::ExternalContractDeclaration(declaration),
            );
            s.text("circuit", circuit);
            s.array("arguments", Slice::Expr(arguments));
        }
        Expr::Call { name, arguments } => {
            s.tag("call");
            s.text("name", name);
            s.array("arguments", Slice::Expr(arguments));
        }
        Expr::TransientHash { value } => unary!("transient_hash", "value", value),
        Expr::TransientCommit { value, opening } => {
            binary!("transient_commit", "value", value, "opening", opening)
        }
        Expr::PersistentHash { value } => unary!("persistent_hash", "value", value),
        Expr::Keccak256 { value, encoding } => {
            unary!("keccak256", "value", value);
            s.default(
                "encoding",
                Value::Scalar(Scalar::Text(match encoding {
                    crate::ir::KeccakEncoding::NormalizedAtoms => "normalized_atoms",
                    crate::ir::KeccakEncoding::Aligned => "aligned",
                })),
                encoding.is_normalized_atoms(),
            );
        }
        Expr::Sha512 { value } => unary!("sha512", "value", value),
        Expr::PersistentCommit { value, opening } => {
            binary!("persistent_commit", "value", value, "opening", opening)
        }
        Expr::DegradeToTransient { value } => unary!("degrade_to_transient", "value", value),
        Expr::UpgradeFromTransient { value } => unary!("upgrade_from_transient", "value", value),
        Expr::HashToCurve { value } => unary!("hash_to_curve", "value", value),
        Expr::JubjubPointX { value } => unary!("jubjub_point_x", "value", value),
        Expr::JubjubPointY { value } => unary!("jubjub_point_y", "value", value),
        Expr::EcAdd { left, right } => binary!("ec_add", "left", left, "right", right),
        Expr::ConstructJubjubPoint { x, y } => binary!("construct_jubjub_point", "x", x, "y", y),
        Expr::EcNeg { value } => unary!("ec_neg", "value", value),
        Expr::Secp256k1Neg { value } => unary!("secp256k1_neg", "value", value),
        Expr::Secp256k1Inv { value } => unary!("secp256k1_inv", "value", value),
        Expr::Secp256k1PointX { value } => unary!("secp256k1_point_x", "value", value),
        Expr::Secp256k1PointY { value } => unary!("secp256k1_point_y", "value", value),
        Expr::EcMul { point, scalar } => binary!("ec_mul", "point", point, "scalar", scalar),
        Expr::EcMulGenerator { scalar } => unary!("ec_mul_generator", "scalar", scalar),
        Expr::JubjubScalarFromNative { value } => {
            unary!("jubjub_scalar_from_native", "value", value)
        }
        Expr::WitnessCall { name, arguments } => {
            s.tag("witness_call");
            s.text("name", name);
            s.array("arguments", Slice::Expr(arguments));
        }
        Expr::EmitShieldedSpend { value } => unary!("emit_shielded_spend", "value", value),
        Expr::EmitShieldedBurn { value } => unary!("emit_shielded_burn", "value", value),
        Expr::EmitShieldedMint { value } => unary!("emit_shielded_mint", "value", value),
        Expr::EmitShieldedReceive { value } => unary!("emit_shielded_receive", "value", value),
        Expr::EmitUnshieldedSpend { value } => unary!("emit_unshielded_spend", "value", value),
        Expr::EmitUnshieldedReceive { value } => unary!("emit_unshielded_receive", "value", value),
        Expr::EmitUnshieldedMint { value } => unary!("emit_unshielded_mint", "value", value),
        Expr::EmitUnshieldedBurn { value } => unary!("emit_unshielded_burn", "value", value),
        Expr::EmitMisc { value } => unary!("emit_misc", "value", value),
        Expr::EmitPaused { value } => unary!("emit_paused", "value", value),
        Expr::EmitUnpaused { value } => unary!("emit_unpaused", "value", value),
        Expr::KernelClaim { claim, value } => {
            unary!("kernel_claim", "value", value);
            s.text(
                "claim",
                match claim {
                    KernelClaimKind::Nullifier => "nullifier",
                    KernelClaimKind::CoinSpend => "coin_spend",
                    KernelClaimKind::CoinReceive => "coin_receive",
                },
            );
        }
        Expr::KernelMintShielded { domain, amount } => {
            binary!("kernel_mint_shielded", "domain", domain, "amount", amount)
        }
        Expr::KernelUnshieldedEffect {
            effect,
            key,
            recipient,
            amount,
        } => {
            s.tag("kernel_unshielded_effect");
            s.text(
                "effect",
                match effect {
                    KernelUnshieldedEffectKind::Mint => "mint",
                    KernelUnshieldedEffectKind::Inputs => "inputs",
                    KernelUnshieldedEffectKind::Outputs => "outputs",
                    KernelUnshieldedEffectKind::Claim => "claim",
                },
            );
            s.node("key", Owner::Expr(key));
            if let Some(recipient) = recipient {
                s.node("recipient", Owner::Expr(recipient));
            }
            s.node("amount", Owner::Expr(amount));
        }
        Expr::KernelBalance { token } => unary!("kernel_balance", "token", token),
        Expr::KernelBalanceLessThan { token, amount } => {
            binary!("kernel_balance_less_than", "token", token, "amount", amount)
        }
        Expr::KernelBalanceGreaterThan { token, amount } => {
            binary!(
                "kernel_balance_greater_than",
                "token",
                token,
                "amount",
                amount
            )
        }
        Expr::KernelBlockTimeLessThan { bound } => {
            unary!("kernel_block_time_less_than", "bound", bound)
        }
        Expr::KernelBlockTimeGreaterThan { bound } => {
            unary!("kernel_block_time_greater_than", "bound", bound)
        }
        Expr::CreateZswapInput { coin } => unary!("create_zswap_input", "coin", coin),
        Expr::CreateZswapOutput { coin, recipient } => {
            binary!("create_zswap_output", "coin", coin, "recipient", recipient)
        }
        Expr::NativeWitnessCall { builtin } => {
            s.tag("native_witness_call");
            s.text(
                "builtin",
                match builtin {
                    NativeWitnessBuiltin::OwnPublicKey => "own_public_key",
                },
            );
        }
        Expr::Add { left, right } => binary!("add", "left", left, "right", right),
        Expr::Subtract { left, right } => binary!("subtract", "left", left, "right", right),
        Expr::Multiply { left, right } => binary!("multiply", "left", left, "right", right),
        Expr::UnsignedAdd { max, left, right } => {
            binary!("unsigned_add", "left", left, "right", right);
            s.text("max", max);
        }
        Expr::UnsignedSubtract { max, left, right } => {
            binary!("unsigned_subtract", "left", left, "right", right);
            s.text("max", max);
        }
        Expr::UnsignedMultiply { max, left, right } => {
            binary!("unsigned_multiply", "left", left, "right", right);
            s.text("max", max);
        }
    }
    s
}
