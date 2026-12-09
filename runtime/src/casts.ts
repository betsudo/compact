// This file is part of Compact.
// Copyright (C) 2025 Midnight Foundation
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

import { JUBJUB_SCALAR_MODULUS, MAX_CURVE25519_SCALAR, MAX_FIELD } from './constants.js';
import { CompactError } from './error.js';

/** Convert a nonnegative Compact Field or Uint into the Jubjub scalar field. */
export function convertNumericToJubjubScalar(value: bigint): bigint {
  return value % JUBJUB_SCALAR_MODULUS;
}

/**
 * Compiler internal for typecasts
 * @internal
 */
export function convertBigintToBytes(n: number, x: bigint, src: string): Uint8Array {
  const x_0 = x;
  const a = new Uint8Array(n);
  // counting on new Uint8Array setting all elements to zero; those not set are
  // intentionally left with a value of zero
  for (let i = 0; i < n; i++) {
    a[i] = Number(x & 0xffn);
    x = x / 0x100n;
    if (x == 0n) return a;
  }
  const msg = `range error at ${src}: field or Uint value ${x_0} does not fit into ${n} bytes`;
  throw new CompactError(msg);
}

/**
 * Compiler internal for typecasts
 * @internal
 */
export function convertFieldToBytes(n: number, x: bigint, src: string): Uint8Array {
  const x_0 = x;
  const a = new Uint8Array(n);
  // counting on new Uint8Array setting all elements to zero; those not set are
  // intentionally left with a value of zero
  for (let i = 0; i < n; i++) {
    a[i] = Number(x & 0xffn);
    x = x / 0x100n;
    if (x == 0n) return a;
  }
  const msg = `range error at ${src}: Field or Uint value ${x_0} does not fit into ${n} bytes`;
  throw new CompactError(msg);
}

/**
 * Compiler internal for typecasts
 * @internal
 */
export function convertBytesToField(n: number, a: Uint8Array, src: string): bigint {
  let x = 0n;
  for (let i = n - 1; i >= 0; i -= 1) {
    x = x * 0x100n + BigInt(a[i]);
    if (x > MAX_FIELD) {
      const msg = `range error at ${src}: byte vector [${Array.from(a.slice(0, n)).join(',')}] exceeds maximum value ${MAX_FIELD} of Field type`;
      throw new CompactError(msg);
    }
  }
  return x;
}

/**
 * Compiler internal for typecasts
 * @internal
 */
export function convertBytesToUint(maxval: bigint, n: number, a: Uint8Array, src: string): bigint;
export function convertBytesToUint(maxval: bigint, n: number, a: Uint8Array, name: string, src: string): bigint;
export function convertBytesToUint(
  ...args: [bigint, number, Uint8Array, string] | [bigint, number, Uint8Array, string, string]
): bigint {
  if (args.length === 4) {
    return legacyConvertBytesToUint(...args);
  }
  return namedConvertBytesToUint(...args);
}

function legacyConvertBytesToUint(maxval: bigint, n: number, a: Uint8Array, src: string): bigint {
  let x = 0n;
  for (let i = n - 1; i >= 0; i -= 1) {
    x = x * 0x100n + BigInt(a[i]);
    if (x > maxval) {
      const msg = `range error at ${src}: byte vector [${Array.from(a.slice(0, n)).join(',')}] exceeds maximum value ${maxval} of target Uint type`;
      throw new CompactError(msg);
    }
  }
  return x;
}


function namedConvertBytesToUint(maxval: bigint, n: number, a: Uint8Array, name: string, src: string): bigint {
  let x = 0n;
  for (let i = n - 1; i >= 0; i -= 1) {
    x = x * 0x100n + BigInt(a[i]);
    if (x > maxval) {
      const msg = `range error at ${src}: byte vector [${Array.from(a.slice(0, n)).join(',')}] exceeds maximum value ${maxval} of ${name} type`;
      throw new CompactError(msg);
    }
  }
  return x;
}

/** Reduce a Compact `Bytes<32>` cast modulo the destination secp256k1 field. @internal */
export function convertBytesToSecp256k1Field(max: bigint, bytes: Uint8Array): bigint {
  return convertBytesToForeignField(max, bytes, 'secp256k1');
}

/** Reduce a Compact `Bytes<32>` cast modulo the destination secp256r1 field. @internal */
export function convertBytesToSecp256r1Field(max: bigint, bytes: Uint8Array): bigint {
  return convertBytesToForeignField(max, bytes, 'secp256r1');
}

/** Reduce a Compact byte cast modulo the destination Curve25519 field. @internal */
export function convertBytesToCurve25519Field(max: bigint, bytes: Uint8Array): bigint {
  if (max === MAX_CURVE25519_SCALAR && bytes.length === 64) {
    return reduceLittleEndian(max, bytes);
  }
  return convertBytesToForeignField(max, bytes, 'Curve25519');
}

function convertBytesToForeignField(max: bigint, bytes: Uint8Array, curve: string): bigint {
  if (bytes.length !== 32) {
    throw new CompactError(`expected Bytes<32> for ${curve} field cast`);
  }
  return reduceLittleEndian(max, bytes);
}

function reduceLittleEndian(max: bigint, bytes: Uint8Array): bigint {
  let value = 0n;
  for (let i = bytes.length - 1; i >= 0; --i) {
    value = (value << 8n) | BigInt(bytes[i]);
  }
  return value % (max + 1n);
}
