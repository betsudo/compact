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

import { describe, expect, test } from 'vitest';
import * as runtime from '../src/index.js';

// Affected exact original bodies only; repeated coverage adds no unique credit.
describe('input validation', () => {
  test('Opaque<"Uint8Array"> throws rather than returning undefined', () => {
    expect(() => runtime.CompactTypeOpaqueUint8Array.fromValue([])).toThrow(runtime.CompactError);
  });

  test('Opaque<"string"> throws rather than returning the empty string', () => {
    // TextDecoder.prototype.decode(undefined) is specified to return "".
    expect(() => runtime.CompactTypeOpaqueString.fromValue([])).toThrow(runtime.CompactError);
  });

  test('Enum reports an out-of-range value as an Enum failure', () => {
    expect(() => new runtime.CompactTypeEnum(3, 1).fromValue([new Uint8Array([9])])).toThrow(/expected Enum\[<=3\]/);
  });

  test('Enum rejects an out-of-range value on encode', () => {
    expect(() => new runtime.CompactTypeEnum(3, 1).toValue(9)).toThrow(/expected Enum\[<=3\]/);
  });

  test('Bytes rejects an over-long value on encode', () => {
    expect(() => new runtime.CompactTypeBytes(4).toValue(new Uint8Array([1, 2, 3, 4, 5]))).toThrow(/expected Bytes\[4\]/);
  });

  test('Bytes.fromValue does not alias the atom it decoded', () => {
    const b = new runtime.CompactTypeBytes(4);
    const encoded = b.toValue(new Uint8Array([1, 2, 3, 4]));
    const decoded = b.fromValue(encoded.slice());
    decoded[0] = 255;
    expect(b.fromValue(encoded)[0]).toBe(1);
  });
});

describe('opaque strings', () => {
  test.each([
    ['a leading U+FEFF', [0xef, 0xbb, 0xbf, 0x68, 0x69]],
    ['two leading U+FEFFs', [0xef, 0xbb, 0xbf, 0xef, 0xbb, 0xbf, 0x68, 0x69]],
    ['nothing but U+FEFF', [0xef, 0xbb, 0xbf]],
  ])('Opaque<"string"> decoded from bytes with %s encodes back to those bytes', (_label, bytes) => {
    const stored = new Uint8Array(bytes);
    const decoded = runtime.CompactTypeOpaqueString.fromValue([stored]);
    expect(runtime.CompactTypeOpaqueString.toValue(decoded)).toStrictEqual([stored]);
  });
});
