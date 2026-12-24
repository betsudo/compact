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

//! The interchange format from Compact's semantic lowering to Rust syntax.
//!
//! This is a Compact model, not a bag of Rust snippets. Adding a construct
//! requires a typed variant and an explicit renderer. The schema number is
//! checked before rendering so later compiler and renderer versions cannot
//! silently disagree.

use serde::{Deserialize, Serialize};

pub const SCHEMA_VERSION: u32 = 20;
/// Private transport-only extension. Generated runtime ABI remains 54.
pub const EXPERIMENTAL_EXTERNAL_CALL_SCHEMA_VERSION: u32 = 21;

/// Canonical ledger8 address representation shared by native and recorded lowering.
pub(crate) fn contract_address_type() -> Type {
    Type::Struct {
        name: "ContractAddress".into(),
        fields: vec![crate::ir::StructField {
            name: "bytes".into(),
            ty: Type::Bytes { length: 32 },
        }],
    }
}

/// A Compact source position, independent of the compiler checkout path.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SourceLocation {
    pub file: String,
    pub line: usize,
    pub column: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Contract {
    pub schema_version: u32,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub type_aliases: Vec<TypeAlias>,
    pub ledger_fields: Vec<LedgerField>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub constructor: Option<Constructor>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub witnesses: Vec<WitnessDeclaration>,
    pub circuits: Vec<PureCircuit>,
    pub stateful_circuits: Vec<StatefulCircuit>,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct TypeAlias {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source: Option<SourceLocation>,
    pub name: String,
    pub ty: Type,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Constructor {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source: Option<SourceLocation>,
    pub parameters: Vec<Parameter>,
    pub steps: Vec<ConstructorStep>,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum ConstructorStep {
    Expression {
        value: Expr,
    },
    Let {
        bindings: Vec<LocalBinding>,
        step: Box<ConstructorStep>,
    },
    Sequence {
        steps: Vec<ConstructorStep>,
    },
    Assert {
        condition: Expr,
        message: String,
    },
    CellWrite {
        field: String,
        index: u8,
        value: Expr,
    },
    CounterIncrement {
        field: String,
        index: u8,
        amount: CounterAmount,
    },
    CounterDecrement {
        field: String,
        index: u8,
        amount: CounterAmount,
    },
    CounterReset {
        field: String,
        index: u8,
    },
    SetInsert {
        field: String,
        index: u8,
        value: Expr,
    },
    SetRemove {
        field: String,
        index: u8,
        value: Expr,
    },
    SetReset {
        field: String,
        index: u8,
    },
    ListPushFront {
        field: String,
        index: u8,
        value: Expr,
    },
    ListPopFront {
        field: String,
        index: u8,
    },
    ListReset {
        field: String,
        index: u8,
    },
    MapInsert {
        field: String,
        index: u8,
        key: Expr,
        value: Expr,
    },
    MapInsertDefault {
        field: String,
        index: u8,
        key: Expr,
    },
    MapRemove {
        field: String,
        index: u8,
        key: Expr,
    },
    MapReset {
        field: String,
        index: u8,
    },
    ForEach {
        binding: Parameter,
        values: Vec<Expr>,
        steps: Vec<ConstructorStep>,
    },
    ForEachVector {
        binding: Parameter,
        source: Expr,
        length: usize,
        steps: Vec<ConstructorStep>,
    },
    If {
        condition: Expr,
        then_steps: Vec<ConstructorStep>,
        otherwise_steps: Vec<ConstructorStep>,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct WitnessDeclaration {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source: Option<SourceLocation>,
    pub name: String,
    pub parameters: Vec<Parameter>,
    pub result: Type,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct LedgerField {
    /// Frontend identity, distinct from any Rust identifier.
    pub id: String,
    pub index: u8,
    /// Full physical path when the compiler chunks more than 15 fields.
    /// Empty for the legacy single-segment `index` representation.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub path: Vec<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source: Option<SourceLocation>,
    pub declaration: LedgerFieldKind,
}

impl LedgerField {
    pub fn physical_path(&self) -> Vec<u8> {
        if self.path.is_empty() {
            vec![self.index]
        } else {
            self.path.clone()
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum LedgerFieldKind {
    Counter,
    Cell { ty: Type },
    Set { ty: Type },
    List { ty: Type },
    Map { key: Type, value: Type },
    MerkleTree { depth: u8, ty: Type },
    HistoricMerkleTree { depth: u8, ty: Type },
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct StatefulCircuit {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source: Option<SourceLocation>,
    pub name: String,
    #[serde(default)]
    pub internal: bool,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub parameters: Vec<Parameter>,
    pub actions: Vec<StateAction>,
    #[serde(default)]
    pub result: Type,
    #[serde(default)]
    pub return_value: StateReturn,
}

#[derive(Debug, Clone, PartialEq, Eq, Default, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum StateReturn {
    #[default]
    Unit,
    Expression {
        value: Expr,
    },
    Effectful {
        body: ReturnPlan,
    },
    CellRead {
        field: String,
        index: u8,
    },
    CounterRead {
        field: String,
        index: u8,
    },
    SetMember {
        field: String,
        index: u8,
        value: Expr,
    },
    SetSize {
        field: String,
        index: u8,
    },
    SetIsEmpty {
        field: String,
        index: u8,
    },
    MapMember {
        field: String,
        index: u8,
        key: Expr,
    },
    MapLookup {
        field: String,
        index: u8,
        key: Expr,
    },
    MapSize {
        field: String,
        index: u8,
    },
    MapIsEmpty {
        field: String,
        index: u8,
    },
    ListLength {
        field: String,
        index: u8,
    },
    ListIsEmpty {
        field: String,
        index: u8,
    },
    ListHead {
        field: String,
        index: u8,
    },
    HistoricMerkleIsFull {
        field: String,
        index: u8,
    },
    HistoricMerkleCheckRoot {
        field: String,
        index: u8,
        root: Expr,
    },
    MerkleIsFull {
        field: String,
        index: u8,
    },
    MerkleCheckRoot {
        field: String,
        index: u8,
        root: Expr,
    },
}

/// An ordered, single-owner body for a value-returning circuit with effects.
/// A circuit using this form must have no separate `actions`.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum ReturnPlan {
    Value {
        value: Expr,
    },
    Sequence {
        actions: Vec<StateAction>,
        result: Box<ReturnPlan>,
    },
    Let {
        bindings: Vec<LocalBinding>,
        result: Box<ReturnPlan>,
    },
    Conditional {
        condition: Expr,
        then: Box<ReturnPlan>,
        otherwise: Box<ReturnPlan>,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum StateAction {
    Sequence {
        actions: Vec<StateAction>,
    },
    If {
        condition: Expr,
        then: Box<StateAction>,
        otherwise: Box<StateAction>,
    },
    Expression {
        value: Expr,
    },
    PureCall {
        name: String,
        arguments: Vec<Expr>,
    },
    CircuitCall {
        name: String,
        arguments: Vec<Expr>,
    },
    NativeWitnessCall {
        builtin: NativeWitnessBuiltin,
    },
    Assert {
        condition: Expr,
        message: String,
    },
    Let {
        bindings: Vec<LocalBinding>,
        action: Box<StateAction>,
    },
    CounterIncrement {
        field: String,
        index: u8,
        amount: CounterAmount,
    },
    CounterDecrement {
        field: String,
        index: u8,
        amount: CounterAmount,
    },
    CounterReset {
        field: String,
        index: u8,
    },
    CellWrite {
        field: String,
        index: u8,
        value: Expr,
    },
    SetInsert {
        field: String,
        index: u8,
        value: Expr,
    },
    CellWriteCoin {
        field: String,
        index: u8,
        coin: Expr,
        recipient: Expr,
    },
    SetInsertCoin {
        field: String,
        index: u8,
        coin: Expr,
        recipient: Expr,
    },
    SetRemove {
        field: String,
        index: u8,
        value: Expr,
    },
    SetReset {
        field: String,
        index: u8,
    },
    ListPushFront {
        field: String,
        index: u8,
        value: Expr,
    },
    ListPopFront {
        field: String,
        index: u8,
    },
    ListReset {
        field: String,
        index: u8,
    },
    MapInsert {
        field: String,
        index: u8,
        key: Expr,
        value: Expr,
    },
    MapInsertDefault {
        field: String,
        index: u8,
        key: Expr,
    },
    MapRemove {
        field: String,
        index: u8,
        key: Expr,
    },
    MapReset {
        field: String,
        index: u8,
    },
    NestedMapInsert {
        field: String,
        index: u8,
        outer: Expr,
        inner: Expr,
        value: Expr,
    },
    MapInitChild {
        field: String,
        index: u8,
        key: Expr,
    },
    HistoricMerkleInsertIndexDefault {
        field: String,
        index: u8,
        position: Expr,
    },
    HistoricMerkleInsert {
        field: String,
        index: u8,
        value: Expr,
    },
    HistoricMerkleInsertIndex {
        field: String,
        index: u8,
        value: Expr,
        position: Expr,
    },
    HistoricMerkleInsertHash {
        field: String,
        index: u8,
        hash: Expr,
    },
    HistoricMerkleInsertHashIndex {
        field: String,
        index: u8,
        hash: Expr,
        position: Expr,
    },
    HistoricMerkleResetHistory {
        field: String,
        index: u8,
    },
    HistoricMerkleResetToDefault {
        field: String,
        index: u8,
    },
    MerkleInsertIndexDefault {
        field: String,
        index: u8,
        position: Expr,
    },
    MerkleInsert {
        field: String,
        index: u8,
        value: Expr,
    },
    MerkleInsertIndex {
        field: String,
        index: u8,
        value: Expr,
        position: Expr,
    },
    MerkleInsertHash {
        field: String,
        index: u8,
        hash: Expr,
    },
    MerkleInsertHashIndex {
        field: String,
        index: u8,
        hash: Expr,
        position: Expr,
    },
    MerkleResetToDefault {
        field: String,
        index: u8,
    },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeWitnessBuiltin {
    OwnPublicKey,
}

impl NativeWitnessBuiltin {
    pub fn result_type(self) -> Type {
        match self {
            Self::OwnPublicKey => Type::Struct {
                name: "ZswapCoinPublicKey".into(),
                fields: vec![StructField {
                    name: "bytes".into(),
                    ty: Type::Bytes { length: 32 },
                }],
            },
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum CounterAmount {
    Literal { value: u16 },
    Parameter { name: String },
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PureCircuit {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source: Option<SourceLocation>,
    pub name: String,
    #[serde(default)]
    pub internal: bool,
    pub parameters: Vec<Parameter>,
    pub result: Type,
    pub body: Expr,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Parameter {
    pub name: String,
    pub ty: Type,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct LocalBinding {
    pub name: String,
    pub ty: Type,
    pub value: Expr,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Type {
    #[default]
    Unit,
    Boolean,
    Field,
    JubjubPoint,
    JubjubScalar,
    Secp256k1Base,
    Secp256r1Base,
    Curve25519Base,
    Secp256k1Scalar,
    Secp256r1Scalar,
    Curve25519Scalar,
    Secp256k1Point,
    Secp256r1Point,
    Curve25519Point,
    OpaqueString,
    OpaqueBytes,
    Bytes {
        length: usize,
    },
    Struct {
        name: String,
        fields: Vec<StructField>,
    },
    Enum {
        name: String,
        variants: Vec<String>,
    },
    Unsigned {
        max: String,
    },
    Tuple {
        elements: Vec<Type>,
    },
    Vector {
        element: Box<Type>,
        length: usize,
    },
    /// A ledger Map value nested inside another collection, rather than a
    /// Compact value that can be encoded in a Cell.
    LedgerMap {
        key: Box<Type>,
        value: Box<Type>,
    },
    /// A nested Merkle ADT, which has a ledger shape and no scalar value codec.
    LedgerMerkle {
        historic: bool,
        depth: u8,
        ty: Box<Type>,
    },
}

impl Type {
    pub(crate) fn is_ledger_adt(&self) -> bool {
        matches!(self, Self::LedgerMap { .. } | Self::LedgerMerkle { .. })
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct StructField {
    pub name: String,
    pub ty: Type,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum KernelClaimKind {
    Nullifier,
    CoinSpend,
    CoinReceive,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum KernelUnshieldedEffectKind {
    Mint,
    Inputs,
    Outputs,
    Claim,
}

#[derive(Debug, Default, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum KeccakEncoding {
    /// Historical schema 20 contracts concatenate the normalized FAB atoms.
    #[default]
    NormalizedAtoms,
    /// Ledger 9 ZKIR uses the declared width of each FAB atom.
    Aligned,
}

impl KeccakEncoding {
    pub(crate) fn is_normalized_atoms(&self) -> bool {
        *self == Self::NormalizedAtoms
    }
}

/// Complete source-declared contract interface, not installed-operation authority.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ExternalContractDeclaration {
    pub name: String,
    pub reference_type: Type,
    pub circuits: Vec<ExternalContractCircuit>,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ExternalContractCircuit {
    pub name: String,
    /// Raw source declaration; it does not determine exported proof applicability.
    pub declared_pure: bool,
    pub parameter_types: Vec<Type>,
    pub result_type: Type,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
/// Typed backend expressions. Backend 0.3 adds typed time and requires a
/// fallback arm in downstream matches; this is separate from generated ABI54.
#[non_exhaustive]
pub enum Expr {
    Unit,
    Default {
        ty: Type,
    },
    Boolean {
        value: bool,
    },
    FieldLiteral {
        value: String,
    },
    BytesLiteral {
        bytes: Vec<u8>,
    },
    UnsignedLiteral {
        value: String,
        max: String,
    },
    UnsignedCast {
        max: String,
        value: Box<Expr>,
    },
    FieldCast {
        value: Box<Expr>,
    },
    FieldToBytes32 {
        value: Box<Expr>,
    },
    VectorToBytes {
        value: Box<Expr>,
        length: usize,
    },
    BytesToVector {
        value: Box<Expr>,
        length: usize,
    },
    UintToBytes {
        value: Box<Expr>,
        length: usize,
    },
    WideUintToBytes {
        value: Box<Expr>,
        length: usize,
    },
    BytesToField {
        value: Box<Expr>,
    },
    BytesToUint {
        value: Box<Expr>,
        max: String,
    },
    BytesZeroPad {
        value: Box<Expr>,
        length: usize,
    },
    BytesFromChunks {
        value: Box<Expr>,
        length: usize,
        chunk_count: usize,
    },
    BytesSlice {
        value: Box<Expr>,
        start: usize,
        length: usize,
    },
    JubjubCast {
        value: Box<Expr>,
        ty: Type,
    },
    EnumCast {
        value: Box<Expr>,
        ty: Type,
    },
    Secp256k1BytesCast {
        value: Box<Expr>,
        ty: Type,
    },
    Secp256k1Neg {
        value: Box<Expr>,
    },
    Secp256k1Inv {
        value: Box<Expr>,
    },
    Secp256k1PointX {
        value: Box<Expr>,
    },
    Secp256k1PointY {
        value: Box<Expr>,
    },
    Coerce {
        value: Box<Expr>,
        ty: Type,
    },
    Parameter {
        name: String,
    },
    EnumVariant {
        ty: Type,
        variant: String,
    },
    StructField {
        value: Box<Expr>,
        field: String,
        index: usize,
    },
    TupleIndex {
        value: Box<Expr>,
        index: usize,
    },
    StructLiteral {
        ty: Type,
        fields: Vec<Expr>,
    },
    SetMember {
        field: String,
        index: u8,
        value: Box<Expr>,
    },
    MapMember {
        field: String,
        index: u8,
        key: Box<Expr>,
    },
    MapLookup {
        field: String,
        index: u8,
        key: Box<Expr>,
    },
    NestedMapLookup {
        field: String,
        index: u8,
        outer: Box<Expr>,
        inner: Box<Expr>,
    },
    ListLength {
        field: String,
        index: u8,
    },
    ListIsEmpty {
        field: String,
        index: u8,
    },
    ListHead {
        field: String,
        index: u8,
        ty: Type,
    },
    MerkleCheckRoot {
        field: String,
        index: u8,
        root: Box<Expr>,
    },
    HistoricMerkleCheckRoot {
        field: String,
        index: u8,
        root: Box<Expr>,
    },
    CellRead {
        field: String,
        index: u8,
    },
    CounterLessThan {
        field: String,
        index: u8,
        threshold: Box<Expr>,
    },
    CounterRead {
        field: String,
        index: u8,
    },
    KernelSelf {
        ty: Type,
    },
    SetSize {
        field: String,
        index: u8,
    },
    SetIsEmpty {
        field: String,
        index: u8,
    },
    MapIsEmpty {
        field: String,
        index: u8,
    },
    MapSize {
        field: String,
        index: u8,
    },
    Tuple {
        elements: Vec<Expr>,
    },
    Vector {
        element: Type,
        elements: Vec<Expr>,
    },
    VectorMap {
        parameter: Parameter,
        source: Box<Expr>,
        body: Box<Expr>,
        result: Type,
        length: usize,
    },
    /// Lexical reduction with ordered operands and declaration-directed body effects.
    VectorFold {
        accumulator: Parameter,
        items: Vec<Parameter>,
        initial: Box<Expr>,
        sources: Vec<Expr>,
        body: Box<ReturnPlan>,
        length: usize,
    },
    VectorFoldCall {
        name: String,
        initial: Box<Expr>,
        source: Box<Expr>,
        accumulator: Type,
        element: Type,
        length: usize,
    },
    If {
        condition: Box<Expr>,
        then: Box<Expr>,
        otherwise: Box<Expr>,
    },
    Let {
        bindings: Vec<LocalBinding>,
        body: Box<Expr>,
    },
    Sequence {
        steps: Vec<Expr>,
        value: Box<Expr>,
    },
    Assert {
        condition: Box<Expr>,
        message: String,
    },
    Equal {
        left: Box<Expr>,
        right: Box<Expr>,
    },
    NotEqual {
        left: Box<Expr>,
        right: Box<Expr>,
    },
    Compare {
        operator: ComparisonOperator,
        left: Box<Expr>,
        right: Box<Expr>,
    },
    Call {
        name: String,
        arguments: Vec<Expr>,
    },
    TransientHash {
        value: Box<Expr>,
    },
    TransientCommit {
        value: Box<Expr>,
        opening: Box<Expr>,
    },
    PersistentHash {
        value: Box<Expr>,
    },
    Keccak256 {
        value: Box<Expr>,
        #[serde(default, skip_serializing_if = "KeccakEncoding::is_normalized_atoms")]
        encoding: KeccakEncoding,
    },
    Sha512 {
        value: Box<Expr>,
    },
    PersistentCommit {
        value: Box<Expr>,
        opening: Box<Expr>,
    },
    DegradeToTransient {
        value: Box<Expr>,
    },
    UpgradeFromTransient {
        value: Box<Expr>,
    },
    HashToCurve {
        value: Box<Expr>,
    },
    JubjubPointX {
        value: Box<Expr>,
    },
    JubjubPointY {
        value: Box<Expr>,
    },
    EcAdd {
        left: Box<Expr>,
        right: Box<Expr>,
    },
    ConstructJubjubPoint {
        x: Box<Expr>,
        y: Box<Expr>,
    },
    EcNeg {
        value: Box<Expr>,
    },
    EcMul {
        point: Box<Expr>,
        scalar: Box<Expr>,
    },
    EcMulGenerator {
        scalar: Box<Expr>,
    },
    JubjubScalarFromNative {
        value: Box<Expr>,
    },
    /// Experimental schema 21 source transport. Invocation rendering is unavailable.
    ExternalContractCall {
        receiver: Box<Expr>,
        declaration: ExternalContractDeclaration,
        circuit: String,
        arguments: Vec<Expr>,
    },
    WitnessCall {
        name: String,
        arguments: Vec<Expr>,
    },
    EmitShieldedSpend {
        value: Box<Expr>,
    },
    EmitShieldedBurn {
        value: Box<Expr>,
    },
    EmitShieldedMint {
        value: Box<Expr>,
    },
    EmitShieldedReceive {
        value: Box<Expr>,
    },
    EmitUnshieldedSpend {
        value: Box<Expr>,
    },
    EmitUnshieldedReceive {
        value: Box<Expr>,
    },
    EmitUnshieldedMint {
        value: Box<Expr>,
    },
    EmitUnshieldedBurn {
        value: Box<Expr>,
    },
    EmitMisc {
        value: Box<Expr>,
    },
    EmitPaused {
        value: Box<Expr>,
    },
    EmitUnpaused {
        value: Box<Expr>,
    },
    KernelClaim {
        claim: KernelClaimKind,
        value: Box<Expr>,
    },
    KernelMintShielded {
        domain: Box<Expr>,
        amount: Box<Expr>,
    },
    KernelUnshieldedEffect {
        effect: KernelUnshieldedEffectKind,
        key: Box<Expr>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        recipient: Option<Box<Expr>>,
        amount: Box<Expr>,
    },
    KernelBalance {
        token: Box<Expr>,
    },
    KernelBalanceLessThan {
        token: Box<Expr>,
        amount: Box<Expr>,
    },
    KernelBalanceGreaterThan {
        token: Box<Expr>,
        amount: Box<Expr>,
    },
    KernelBlockTimeLessThan {
        bound: Box<Expr>,
    },
    KernelBlockTimeGreaterThan {
        bound: Box<Expr>,
    },
    CreateZswapInput {
        coin: Box<Expr>,
    },
    CreateZswapOutput {
        coin: Box<Expr>,
        recipient: Box<Expr>,
    },
    NativeWitnessCall {
        builtin: NativeWitnessBuiltin,
    },
    Add {
        left: Box<Expr>,
        right: Box<Expr>,
    },
    Subtract {
        left: Box<Expr>,
        right: Box<Expr>,
    },
    Multiply {
        left: Box<Expr>,
        right: Box<Expr>,
    },
    UnsignedAdd {
        max: String,
        left: Box<Expr>,
        right: Box<Expr>,
    },
    UnsignedSubtract {
        max: String,
        left: Box<Expr>,
        right: Box<Expr>,
    },
    UnsignedMultiply {
        max: String,
        left: Box<Expr>,
        right: Box<Expr>,
    },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ComparisonOperator {
    Less,
    LessEqual,
    Greater,
    GreaterEqual,
}
