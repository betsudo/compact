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

import { expect, test } from 'vitest';
import { convertBytesToUint } from '../src/index.js';

// Supplemental API controls retained from isolated96b; no new original credit.
test('legacy Uint casts retain their target Uint diagnostic', () => {
  expect(() => convertBytesToUint(255n, 2, Uint8Array.of(0, 1), 'legacy-source')).toThrow(
    'range error at legacy-source: byte vector [0,1] exceeds maximum value 255 of target Uint type',
  );
});

test('five-argument Uint casts report the requested type and source', () => {
  expect(() => convertBytesToUint(255n, 2, Uint8Array.of(0, 1), 'Field', 'field-source')).toThrow(
    'range error at field-source: byte vector [0,1] exceeds maximum value 255 of Field type',
  );
  expect(() => convertBytesToUint(255n, 2, Uint8Array.of(0, 1), 'Uint<0..256>', 'uint-source')).toThrow(
    'range error at uint-source: byte vector [0,1] exceeds maximum value 255 of Uint<0..256> type',
  );
});

// Supplemental Uint-only projection of the accepted paired prefix control.
test('both Uint cast signatures consume only the selected little-endian prefix', () => {
  const bytes = Uint8Array.of(7, 255);
  expect(convertBytesToUint(255n, 1, bytes, 'legacy-source')).toBe(7n);
  expect(convertBytesToUint(255n, 1, bytes, 'Uint<0..256>', 'source')).toBe(7n);
  expect(bytes).toStrictEqual(Uint8Array.of(7, 255));
});
