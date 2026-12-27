// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
// 	http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Nonrecursive opcode syntax. Large quote temporaries stay off recursive block frames.
use super::*;
use crate::ir::Type;

pub(super) fn render(
    binding: &Binding,
    declarations: &Declarations,
    steps: &mut Vec<syn::Stmt>,
) -> Result<(), RecordingGap> {
    let path = &binding.path;
    let output = name(&binding.value);
    let ty = rust_type(&binding.value.ty).map_err(|e| invalid(path, e.to_string()))?;
    let expression: syn::Expr = match &binding.operation {
        Operation::Literal(literal) => match literal {
            Literal::Unit => syn::parse_quote!(()),
            Literal::Bytes(bytes) => syn::parse_quote!(runtime::FixedBytes::new([#(#bytes),*])),
            Literal::Boolean(b) => syn::parse_quote!(#b),
            Literal::Field(bytes) => {
                syn::parse_quote!(runtime::Field::from_le_bytes(&[#(#bytes),*]).expect("validated Compact Field literal"))
            }
            Literal::WideUnsigned(bytes) => {
                syn::parse_quote!(<#ty>::from_le_bytes(&[#(#bytes),*])?)
            }
            Literal::Unsigned(n) => {
                let n = syn::LitInt::new(&format!("{n}u128"), Span::call_site());
                syn::parse_quote!(<#ty>::new(#n)?)
            }
        },
        Operation::EnumVariant { variant } => {
            let variant = ident(variant).map_err(|e| invalid(path, e.to_string()))?;
            syn::parse_quote!(#ty::#variant)
        }
        Operation::Default => syn::parse_quote!(<#ty as ::core::default::Default>::default()),
        Operation::StructConstruct { .. }
        | Operation::StructProject { .. }
        | Operation::TupleProject { .. }
        | Operation::VectorProject { .. }
        | Operation::Vector { .. }
        | Operation::Tuple { .. }
        | Operation::Add(..)
        | Operation::Subtract(..)
        | Operation::Multiply(..)
        | Operation::Compare { .. }
        | Operation::Equal(..)
        | Operation::NotEqual(..)
        | Operation::UnsignedAdd(..)
        | Operation::UnsignedSubtract(..)
        | Operation::UnsignedMultiply(..)
        | Operation::Secp256k1Unary { .. }
        | Operation::Convert { .. } => pure::expression(binding, &ty, value, |input| {
            let source = name(input);
            syn::parse_quote!(#source)
        })?
        .expect("matched shared checked value expression"),
        Operation::CreateZswapInput { coin } => {
            steps.push(zswap::input(coin));
            syn::parse_quote!(())
        }
        Operation::CreateZswapOutput { coin, recipient } => {
            steps.push(zswap::output(coin, recipient));
            syn::parse_quote!(())
        }
        Operation::EmitShieldedSpend(input) => {
            let nullifier = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_shielded_spend(#nullifier)?;));
            syn::parse_quote!(())
        }
        Operation::EmitShieldedBurn(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_shielded_burn(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitShieldedMint(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_shielded_mint(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitShieldedReceive(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_shielded_receive(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitUnshieldedSpend(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_unshielded_spend(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitUnshieldedReceive(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_unshielded_receive(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitUnshieldedMint(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_unshielded_mint(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitUnshieldedBurn(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_unshielded_burn(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitMisc(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_misc(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitPaused(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_paused(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::EmitUnpaused(input) => {
            let payload = value(input);
            steps.push(syn::parse_quote!(let frame = frame.emit_unpaused(#payload)?;));
            syn::parse_quote!(())
        }
        Operation::KernelClaim { kind, value: input } => {
            let claim = effect_values::claim(*kind, input);
            steps.push(syn::parse_quote!(let frame = frame.kernel_claim(#claim)?;));
            syn::parse_quote!(())
        }
        Operation::KernelMintShielded { domain, amount } => {
            let (domain, amount) = (value(domain), value(amount));
            // The checked exact Uint64 signature proves this conversion fits.
            steps.push(syn::parse_quote!(let frame = frame.kernel_mint_shielded(
                    runtime::ledger::HashOutput((#domain).into_array()), (#amount).value() as u64,
                )?;));
            syn::parse_quote!(())
        }
        Operation::KernelUnshieldedEffect {
            kind,
            key,
            recipient,
            amount,
        } => {
            let amount = value(amount);
            if *kind == crate::ir::KernelUnshieldedEffectKind::Mint {
                let domain = value(key);
                steps.push(syn::parse_quote!(let frame = frame.kernel_mint_unshielded(
                    runtime::ledger::HashOutput((#domain).into_array()), (#amount).value() as u64,
                )?;));
            } else {
                let key = name(key);
                let token: syn::Expr = syn::parse_quote!(runtime::ledger::token_type_from_compact(
                    #key.is_left, #key.left, #key.right,
                ));
                match kind {
                    crate::ir::KernelUnshieldedEffectKind::Inputs => {
                        steps.push(
                            syn::parse_quote!(let frame = frame.kernel_inc_unshielded_inputs(
                            #token, (#amount).value() as u128,
                        )?;),
                        );
                    }
                    crate::ir::KernelUnshieldedEffectKind::Outputs => {
                        steps.push(
                            syn::parse_quote!(let frame = frame.kernel_inc_unshielded_outputs(
                            #token, (#amount).value() as u128,
                        )?;),
                        );
                    }
                    crate::ir::KernelUnshieldedEffectKind::Claim => {
                        let recipient = name(recipient.as_ref().expect("checked claim recipient"));
                        steps.push(
                            syn::parse_quote!(let frame = frame.kernel_claim_unshielded_coin_spend(
                            #token,
                            runtime::ledger::unshielded_recipient_from_compact(
                                #recipient.is_left, #recipient.left.bytes, #recipient.right.bytes,
                            ),
                            (#amount).value() as u128,
                        )?;),
                        );
                    }
                    crate::ir::KernelUnshieldedEffectKind::Mint => unreachable!("handled above"),
                }
            }
            syn::parse_quote!(())
        }
        Operation::OwnPublicKey => {
            let observed = syn::Ident::new(
                &format!("__compact_effect_own_key_{}", binding.value.id),
                Span::call_site(),
            );
            steps.push(syn::parse_quote!(let (frame, #observed) = frame.own_coin_public_key()?;));
            effect_values::identity(&ty, syn::parse_quote!(#observed))
        }
        Operation::KernelBlockTimeLessThan { bound }
        | Operation::KernelBlockTimeGreaterThan { bound } => {
            steps.push(syn::parse_quote!(
                const _: [(); 1] = [(); runtime::BLOCK_TIME_API_VERSION as usize];
            ));
            let bound = value(bound);
            let observed = syn::Ident::new(
                &format!("__compact_effect_block_time_{}", binding.value.id),
                Span::call_site(),
            );
            if matches!(binding.operation, Operation::KernelBlockTimeLessThan { .. }) {
                steps.push(syn::parse_quote!(let (frame, #observed) =
                    frame.kernel_block_time_less_than((#bound).value() as u64)?;));
            } else {
                steps.push(syn::parse_quote!(let (frame, #observed) =
                    frame.kernel_block_time_greater_than((#bound).value() as u64)?;));
            }
            syn::parse_quote!(#observed)
        }
        Operation::KernelSelf => {
            let observed = syn::Ident::new(
                &format!("__compact_effect_address_{}", binding.value.id),
                Span::call_site(),
            );
            steps.push(syn::parse_quote!(let (frame, #observed) = frame.kernel_self()?;));
            effect_values::address(&ty, syn::parse_quote!(#observed))
        }
        Operation::KernelBalance { token }
        | Operation::KernelBalanceLessThan { token, .. }
        | Operation::KernelBalanceGreaterThan { token, .. } => {
            let token = value(token);
            let key: syn::Expr = syn::parse_quote!(runtime::ledger::token_type_from_compact(
                #token.is_left, #token.left, #token.right
            ));
            let observed = syn::Ident::new(
                &format!("__compact_effect_balance_{}", binding.value.id),
                Span::call_site(),
            );
            match &binding.operation {
                Operation::KernelBalance { .. } => steps
                    .push(syn::parse_quote!(let (frame, #observed) = frame.kernel_balance(#key)?;)),
                Operation::KernelBalanceLessThan { amount, .. } => {
                    let amount = value(amount);
                    steps.push(syn::parse_quote!(let (frame, #observed) =
                        frame.kernel_balance_less_than(#key, (#amount).value())?;));
                }
                Operation::KernelBalanceGreaterThan { amount, .. } => {
                    let amount = value(amount);
                    steps.push(syn::parse_quote!(let (frame, #observed) =
                        frame.kernel_balance_greater_than(#key, (#amount).value())?;));
                }
                _ => unreachable!(),
            }
            if matches!(binding.operation, Operation::KernelBalance { .. }) {
                syn::parse_quote!(runtime::BoundedUint::<{u128::MAX}>::new(#observed)
                    .expect("Kernel balance fits Uint<128>"))
            } else {
                syn::parse_quote!(#observed)
            }
        }
        Operation::PersistentCommit { .. }
        | Operation::FieldToBytes32(_)
        | Operation::PersistentHash(_)
        | Operation::HashToCurve(_)
        | Operation::Keccak256(..)
        | Operation::Sha512(_)
        | Operation::JubjubPointX(_)
        | Operation::JubjubPointY(_)
        | Operation::JubjubScalarFromNative(_)
        | Operation::EcMulGenerator(_)
        | Operation::EcNeg(_)
        | Operation::ConstructJubjubPoint { .. }
        | Operation::EcMul { .. }
        | Operation::EcAdd { .. }
        | Operation::DegradeToTransient(_)
        | Operation::UpgradeFromTransient(_)
        | Operation::TransientHash(_)
        | Operation::TransientCommit { .. } => {
            crypto::expression(binding, value)?.expect("matched shared checked crypto expression")
        }
        Operation::Merkle { slot, operation } => {
            return merkle::render(binding, *slot, operation, declarations, steps);
        }
        Operation::List { slot, operation } => {
            return lists::render(binding, *slot, operation, declarations, steps);
        }
        Operation::CellRead(slot) => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            steps.push(syn::parse_quote!(let (frame,#output): (_,#ty) = crate::ledger_slots::#slot.record_read(frame)?;));
            return Ok(());
        }
        Operation::CellWrite { slot, value: input } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            let input = value(input);
            steps.push(syn::parse_quote!(let frame = crate::ledger_slots::#slot.record_write(frame,#input)?;));
            syn::parse_quote!(())
        }
        Operation::CellWriteCoin {
            slot,
            coin,
            recipient,
        } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            steps.push(qualified_coins::write(&slot, coin, recipient));
            syn::parse_quote!(())
        }
        Operation::SetInsertCoin {
            slot,
            coin,
            recipient,
        } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            steps.push(qualified_coins::insert(&slot, coin, recipient));
            syn::parse_quote!(())
        }
        Operation::MapMember { .. }
        | Operation::MapLookup { .. }
        | Operation::NestedMapLookup { .. }
        | Operation::NestedMapInsert { .. }
        | Operation::MapInitChild { .. }
        | Operation::MapInsert { .. }
        | Operation::MapRemove { .. }
        | Operation::MapInsertDefault { .. }
        | Operation::MapReset { .. }
        | Operation::MapSize { .. }
        | Operation::MapIsEmpty { .. } => {
            return maps::render(binding, declarations, steps);
        }
        Operation::SetMember { slot, value: input } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            let input = value(input);
            steps.push(syn::parse_quote!(let (frame, #output): (_, #ty) = crate::ledger_slots::#slot.record_member(frame, #input)?;));
            return Ok(());
        }
        Operation::SetInsert { slot, value: input }
        | Operation::SetRemove { slot, value: input } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            let input = value(input);
            let method = ident(
                if matches!(binding.operation, Operation::SetInsert { .. }) {
                    "record_insert"
                } else {
                    "record_remove"
                },
            )
            .map_err(|e| invalid(path, e.to_string()))?;
            steps.push(
                syn::parse_quote!(let frame = crate::ledger_slots::#slot.#method(frame, #input)?;),
            );
            syn::parse_quote!(())
        }
        Operation::SetReset { slot } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            steps.push(
                syn::parse_quote!(let frame = crate::ledger_slots::#slot.record_reset(frame)?;),
            );
            syn::parse_quote!(())
        }
        Operation::SetIsEmpty { slot } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            steps.push(syn::parse_quote!(let (frame, #output): (_, #ty) = crate::ledger_slots::#slot.record_is_empty(frame)?;));
            return Ok(());
        }
        Operation::SetSize { slot } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            let raw = syn::Ident::new(
                &format!("__compact_effect_set_size_{}", binding.value.id),
                Span::call_site(),
            );
            steps.push(syn::parse_quote!(let (frame, #raw) = crate::ledger_slots::#slot.record_size(frame)?;));
            syn::parse_quote!(<#ty>::new(#raw as u128)?)
        }
        Operation::CounterRead { slot } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            let raw = syn::Ident::new(
                &format!("__compact_effect_raw_{}", binding.value.id),
                Span::call_site(),
            );
            steps.push(syn::parse_quote!(let (frame,#raw) = crate::ledger_slots::#slot.record_read(frame)?;));
            syn::parse_quote!(<#ty>::new(#raw as u128)?)
        }
        Operation::CounterIncrement { slot, amount }
        | Operation::CounterDecrement { slot, amount } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            let amount = value(amount);
            let method = if matches!(&binding.operation, Operation::CounterIncrement { .. }) {
                syn::Ident::new("record_increment", Span::call_site())
            } else {
                syn::Ident::new("record_decrement", Span::call_site())
            };
            steps.push(syn::parse_quote!(let frame = crate::ledger_slots::#slot.#method(frame,(#amount).value() as u16)?;));
            syn::parse_quote!(())
        }
        Operation::CounterReset { slot } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            steps.push(
                syn::parse_quote!(let frame = crate::ledger_slots::#slot.record_reset(frame)?;),
            );
            syn::parse_quote!(())
        }
        Operation::CounterLessThan { slot, threshold } => {
            let slot = slot_name(declarations, slot.declaration, path)?;
            let threshold = value(threshold);
            steps.push(syn::parse_quote!(let (frame,#output): (_,#ty) = crate::ledger_slots::#slot.record_less_than(frame,(#threshold).value() as u64)?;));
            return Ok(());
        }
        Operation::ExternalCall {
            site,
            receiver,
            arguments,
        } => {
            let source = declarations
                .external_site(*site)
                .ok_or_else(|| invalid(path, "private external source site missing"))?;
            let method = quote::format_ident!("call_{}", site);
            let selector = &source.circuit;
            let receiver = value(receiver);
            let arguments: Vec<_> = arguments.iter().map(value).collect();
            steps.push(syn::parse_quote! {
                let (frame, #output): (_, #ty) = frame.try_external_call_metered(|context, meter, site| {
                    external_provider.#method(#selector, context, meter, site, #receiver, #(#arguments),*)
                })?;
            });
            return Ok(());
        }
        Operation::Witness {
            declaration,
            arguments,
        } => {
            let witness = declarations
                .witness(*declaration)
                .ok_or_else(|| invalid(path, "unknown checked witness"))?;
            let method = ident(&witness.name).map_err(|e| invalid(path, e.to_string()))?;
            let args: Vec<_> = arguments.iter().map(value).collect();
            let frame_method = crate::hash_input::witness_method(&witness.result);
            steps.push(syn::parse_quote! {
                let (frame,#output): (_,#ty) = frame.#frame_method(|context,meter| {
                    witnesses.#method(context.witness_context_with(super::LedgerView {
                        state: context.query.state.get_ref(),meter,
                    }),#(#args),*)
                })?;
            });
            return Ok(());
        }
        Operation::Assert { condition, message } => {
            let condition = value(condition);
            steps.push(syn::parse_quote!(if !#condition { return Err(runtime::CompactError::AssertionFailed(#message.to_owned())); }));
            syn::parse_quote!(())
        }
        Operation::PureCall { .. } => pure::certified_call(binding, declarations, value)?,
        Operation::Call { .. }
        | Operation::If { .. }
        | Operation::VectorMap { .. }
        | Operation::VectorFold { .. } => {
            unreachable!("control operations are rendered by block traversal")
        }
    };
    // Every operation above has already emitted its effects/failures. Suppress
    // only a payload-free literal, never a call or fallible Unit expression.
    let literal_unit = binding.value.ty == Type::Unit
        && matches!(&expression, syn::Expr::Tuple(tuple) if tuple.elems.is_empty() && tuple.attrs.is_empty());
    if !literal_unit {
        steps.push(syn::parse_quote!(let #output: #ty = #expression;));
    }
    Ok(())
}
