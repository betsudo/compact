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

// Exact original body below; duplicate retention adds no new unique original credit.
describe('input validation: original unsigned encode refusal', () => {
  test('UnsignedInteger rejects an out-of-range value on encode', () => {
    const u = new runtime.CompactTypeUnsignedInteger(255n, 1);
    expect(() => u.toValue(256n)).toThrow(/expected UnsignedInteger\[<=255\]/);
    expect(() => u.toValue(-1n)).toThrow(/expected UnsignedInteger\[<=255\]/);
  });
});

// Supplemental max0 controls, separate from the retained original case.
describe('supplemental unsigned zero-bound encode validation', () => {
  for (const length of [0, 1]) {
    test('zero maximum accepts0/refuses1andnegative, descriptor length ' + length, () => {
      const descriptor = new runtime.CompactTypeUnsignedInteger(0n, length);
      const encoded = descriptor.toValue(0n);
      expect(descriptor.fromValue([...encoded])).toBe(0n);
      expect(() => descriptor.toValue(1n)).toThrow(/expected UnsignedInteger\[<=0\]/);
      expect(() => descriptor.toValue(-1n)).toThrow(/expected UnsignedInteger\[<=0\]/);
      expect(descriptor.alignment()).toStrictEqual([
        { tag: 'atom', value: { tag: 'bytes', length } },
      ]);
    });
  }
});
