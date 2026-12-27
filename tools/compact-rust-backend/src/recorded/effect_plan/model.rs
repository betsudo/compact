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

//! Typed SSA values and ordered blocks. No Rust syntax or profile counters.
use super::declarations::Declarations;
use crate::ir::{KeccakEncoding, Type};
use crate::pure_semantics::arithmetic::Secp256k1Unary;

#[derive(Clone, Debug, PartialEq, Eq)]
pub(super) struct Value {
    pub id: usize,
    pub ty: Type,
}
/// References are local to the immutable declaration environment of one plan.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct LedgerId(pub usize);
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct WitnessId(pub usize);
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct CallId(pub usize);
#[derive(Clone, Copy, Debug)]
pub(super) struct CellSlot {
    pub declaration: LedgerId,
    pub index: u8,
}
#[derive(Clone, Copy, Debug)]
pub(super) struct SetSlot {
    pub declaration: LedgerId,
    pub index: u8,
}
#[derive(Clone, Copy, Debug)]
pub(super) struct MapSlot {
    pub declaration: LedgerId,
    pub index: u8,
}
#[derive(Clone, Copy, Debug)]
pub(super) struct CounterSlot {
    pub declaration: LedgerId,
    pub index: u8,
}
#[derive(Clone, Copy, Debug)]
pub(super) struct ListSlot {
    pub declaration: LedgerId,
    pub index: u8,
}
/// Ordered List effects share declaration authority and existing runtime codecs.
#[derive(Clone, Debug)]
pub(super) enum ListOperation {
    PushFront(Value),
    PopFront,
    Reset,
    Length,
    IsEmpty,
    Head,
}
/// Tree identity is checked against the immutable declaration registry.
#[derive(Clone, Copy, Debug)]
pub(super) struct MerkleSlot {
    pub declaration: LedgerId,
    pub index: u8,
    pub depth: u8,
    pub historic: bool,
}
/// Small tree vocabulary; an optional position distinguishes append from indexed insert.
#[derive(Clone, Debug)]
pub(super) enum MerkleOperation {
    Insert {
        value: Value,
        position: Option<Value>,
    },
    InsertDefault {
        position: Value,
    },
    InsertHash {
        hash: Value,
        position: Option<Value>,
    },
    ResetDefault,
    ResetHistory,
    CheckRoot {
        root: Value,
    },
    IsFull,
}
#[derive(Clone, Debug)]
pub(super) enum Literal {
    Unit,
    Boolean(bool),
    Field([u8; 32]),
    Unsigned(u128),
    /// Canonical little-endian value; declared bound remains on the binding type.
    WideUnsigned([u8; 32]),
    Bytes(Vec<u8>),
}
#[derive(Clone, Debug)]
pub(super) enum Conversion {
    Coerce,
    UnsignedCast,
    JubjubCast,
    EnumCast,
    Secp256k1BytesCast,
    FixedBytes(crate::pure_semantics::conversion::FixedBytesConversion),
}
#[derive(Clone, Debug)]
pub(super) enum Operation {
    /// Private test-driver operation, never admitted by ordinary lowering.
    ExternalCall {
        site: usize,
        receiver: Value,
        arguments: Vec<Value>,
    },
    Literal(Literal),
    EnumVariant {
        variant: String,
    },
    Default,
    StructConstruct {
        fields: Vec<Value>,
    },
    StructProject {
        value: Value,
        field: String,
        index: usize,
    },
    TupleProject {
        value: Value,
        index: usize,
    },
    VectorProject {
        value: Value,
        index: usize,
    },
    Tuple {
        elements: Vec<Value>,
    },
    Vector {
        elements: Vec<Value>,
    },
    /// A lexical, context-free mapping body with fresh formal and outer captures.
    VectorMap {
        source: Value,
        parameter: Value,
        body: Block,
    },
    /// Ordered fixed-vector reduction with lexical formals and owned accumulator.
    /// Operand producers precede this binding; the checked body can have effects.
    VectorFold {
        initial: Value,
        sources: Vec<Value>,
        accumulator: Value,
        items: Vec<Value>,
        body: Block,
    },
    /// Private intent operations delegate allocation and transcript policy to the frame.
    CreateZswapInput {
        coin: Value,
    },
    CreateZswapOutput {
        coin: Value,
        recipient: Value,
    },
    /// Configured execution wallet key; contributes one ordered private output.
    OwnPublicKey,
    /// Ordered official VM observation of the current contract address.
    KernelSelf,
    KernelBalance {
        token: Value,
    },
    KernelBalanceLessThan {
        token: Value,
        amount: Value,
    },
    KernelBalanceGreaterThan {
        token: Value,
        amount: Value,
    },
    KernelBlockTimeLessThan {
        bound: Value,
    },
    KernelBlockTimeGreaterThan {
        bound: Value,
    },
    EmitShieldedSpend(Value),
    EmitShieldedBurn(Value),
    EmitShieldedMint(Value),
    EmitShieldedReceive(Value),
    EmitUnshieldedSpend(Value),
    EmitUnshieldedReceive(Value),
    EmitUnshieldedMint(Value),
    EmitUnshieldedBurn(Value),
    EmitMisc(Value),
    EmitPaused(Value),
    EmitUnpaused(Value),
    KernelClaim {
        kind: crate::ir::KernelClaimKind,
        value: Value,
    },
    KernelMintShielded {
        domain: Value,
        amount: Value,
    },
    KernelUnshieldedEffect {
        kind: crate::ir::KernelUnshieldedEffectKind,
        key: Value,
        recipient: Option<Value>,
        amount: Value,
    },
    /// The ledger8 commitment signature qualified by this rollout is a Bytes32 pair.
    PersistentCommit {
        value: Value,
        opening: Value,
    },
    /// Canonical little-endian Field encoding, distinct from transient degradation.
    FieldToBytes32(Value),
    /// Persistent FAB hashing of independently checked fixed aligned values.
    PersistentHash(Value),
    Keccak256(Value, KeccakEncoding),
    Sha512(Value),
    HashToCurve(Value),
    /// Official ledger8 digest/field conversions and transient FAB operations.
    DegradeToTransient(Value),
    UpgradeFromTransient(Value),
    TransientHash(Value),
    TransientCommit {
        value: Value,
        opening: Value,
    },
    Add(Value, Value),
    /// Modular subtraction in the official Field domain.
    Subtract(Value, Value),
    /// Modular multiplication in the official Field domain.
    Multiply(Value, Value),
    Secp256k1Unary {
        kind: Secp256k1Unary,
        value: Value,
    },
    /// Checked small unsigned arithmetic; operand and result bounds are independent.
    UnsignedAdd(Value, Value),
    UnsignedSubtract(Value, Value),
    UnsignedMultiply(Value, Value),
    /// Ordered comparison of independently bounded u128 unsigned carriers.
    Compare {
        operator: crate::ir::ComparisonOperator,
        left: Value,
        right: Value,
    },
    Equal(Value, Value),
    NotEqual(Value, Value),
    /// Coordinates of an already validated official embedded-curve point.
    JubjubPointX(Value),
    JubjubPointY(Value),
    JubjubScalarFromNative(Value),
    EcMulGenerator(Value),
    EcNeg(Value),
    /// Fallible validation of two affine Field coordinates.
    ConstructJubjubPoint {
        x: Value,
        y: Value,
    },
    EcMul {
        point: Value,
        scalar: Value,
    },
    EcAdd {
        left: Value,
        right: Value,
    },
    Convert {
        value: Value,
        kind: Conversion,
    },
    Merkle {
        slot: MerkleSlot,
        operation: MerkleOperation,
    },
    List {
        slot: ListSlot,
        operation: ListOperation,
    },
    CellRead(CellSlot),
    CellWrite {
        slot: CellSlot,
        value: Value,
    },
    /// Store a coin using the recipient-bound index allocated by the ledger context.
    CellWriteCoin {
        slot: CellSlot,
        coin: Value,
        recipient: Value,
    },
    /// Map identity comes from declarations; structural values never become SSA.
    MapMember {
        slot: MapSlot,
        key: Value,
    },
    MapInsert {
        slot: MapSlot,
        key: Value,
        value: Value,
    },
    MapRemove {
        slot: MapSlot,
        key: Value,
    },
    MapLookup {
        slot: MapSlot,
        key: Value,
    },
    NestedMapLookup {
        slot: MapSlot,
        outer: Value,
        inner: Value,
    },
    NestedMapInsert {
        slot: MapSlot,
        outer: Value,
        inner: Value,
        value: Value,
    },
    MapInitChild {
        slot: MapSlot,
        key: Value,
    },
    MapInsertDefault {
        slot: MapSlot,
        key: Value,
    },
    MapReset {
        slot: MapSlot,
    },
    MapSize {
        slot: MapSlot,
    },
    MapIsEmpty {
        slot: MapSlot,
    },
    /// Ordinary typed membership/insertion; qualified-coin allocation is separate.
    SetMember {
        slot: SetSlot,
        value: Value,
    },
    SetInsert {
        slot: SetSlot,
        value: Value,
    },
    /// Insert a coin qualified by the recipient-bound allocation in the ledger context.
    SetInsertCoin {
        slot: SetSlot,
        coin: Value,
        recipient: Value,
    },
    SetRemove {
        slot: SetSlot,
        value: Value,
    },
    SetReset {
        slot: SetSlot,
    },
    SetSize {
        slot: SetSlot,
    },
    SetIsEmpty {
        slot: SetSlot,
    },
    CounterRead {
        slot: CounterSlot,
    },
    CounterIncrement {
        slot: CounterSlot,
        amount: Value,
    },
    CounterDecrement {
        slot: CounterSlot,
        amount: Value,
    },
    CounterReset {
        slot: CounterSlot,
    },
    CounterLessThan {
        slot: CounterSlot,
        threshold: Value,
    },
    Witness {
        declaration: WitnessId,
        arguments: Vec<Value>,
    },
    /// Arguments live in the caller; only fresh formals enter the callee block.
    Call {
        declaration: CallId,
        arguments: Vec<Value>,
        parameters: Vec<Value>,
        body: Block,
    },
    /// Invoke a certified context-free function after evaluating its arguments.
    PureCall {
        declaration: CallId,
        arguments: Vec<Value>,
    },
    Assert {
        condition: Value,
        message: String,
    },
    If {
        condition: Value,
        then: Block,
        otherwise: Block,
    },
}
#[derive(Clone, Debug)]
pub(super) struct Binding {
    pub value: Value,
    pub operation: Operation,
    pub path: String,
}
#[derive(Clone, Debug)]
pub(super) struct Block {
    pub bindings: Vec<Binding>,
    pub result: Value,
}
#[derive(Clone, Debug)]
pub(super) struct Plan {
    pub parameters: Vec<Value>,
    pub body: Block,
    pub result_type: Type,
}

/// Only the validator can mint a checked plan. Access is read-only elsewhere.
#[derive(Debug)]
pub(in crate::recorded) struct CheckedPlan {
    plan: Plan,
    declarations: Declarations,
}
impl CheckedPlan {
    pub(super) fn plan(&self) -> &Plan {
        &self.plan
    }
    pub(super) fn declarations(&self) -> &Declarations {
        &self.declarations
    }
    pub(super) fn validate(
        plan: Plan,
        declarations: Declarations,
    ) -> Result<Self, super::RecordingGap> {
        super::validate::validate(&plan, &declarations)?;
        Ok(Self { plan, declarations })
    }
}
