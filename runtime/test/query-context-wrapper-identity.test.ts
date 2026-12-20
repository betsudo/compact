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

import { expect, test } from 'vitest';
import * as ocrt from '@midnightntwrk/onchain-runtime-v4';
import {
  assertLiveCircuitCall,
  CompactTypeUnsignedInteger,
  createCircuitContext,
  queryLedgerState,
  type PartialProofData,
} from '../src/index.js';
import { assertQuerySourceState } from '../src/circuit-context.js';

test('genuine SDK queries keep one live QueryContext wrapper and still refuse a stale map', () => {
  const address = ocrt.dummyContractAddress();
  const uint8 = new CompactTypeUnsignedInteger(255n, 1);
  const cell = { value: uint8.toValue(42n), alignment: uint8.alignment() };
  const state = new ocrt.ContractState();
  state.data = new ocrt.ChargedState(ocrt.StateValue.newArray().arrayPush(ocrt.StateValue.newCell(cell)));
  const context = createCircuitContext({
    circuitId: 'readTwice',
    contractAddress: address,
    coinPublicKeyOrZswapState: '0'.repeat(64),
    contractState: state,
    privateState: 0,
    parentBlockHash: 'ab'.repeat(32),
    time: 123,
  });
  const partial: PartialProofData = {
    input: { value: [], alignment: [] },
    publicTranscript: [],
    privateTranscriptOutputs: [],
  };
  const readCell = (): ocrt.Op<null>[] => [
    { dup: { n: 0 } },
    {
      idx: {
        cached: false,
        pushPath: false,
        path: [{ tag: 'value', value: { value: uint8.toValue(0n), alignment: uint8.alignment() } }],
      },
    },
    { popeq: { cached: false, result: null } },
  ];
  const initial = context.currentQueryContext;

  // These are actual SDK VM reads, not mocked query results or getter stand-ins.
  expect(queryLedgerState(context, partial, readCell())).toEqual(cell);
  const first = context.currentQueryContext;
  expect(first).not.toBe(initial);
  expect(context.callContext.currentQueryContext).toBe(first);
  expect(context.queryContexts[address]).toBe(first);
  expect(context.gasCosts[address]).toBe(context.callContext.currentGasCost);
  expect(() => assertLiveCircuitCall(context)).not.toThrow();
  expect(() => assertQuerySourceState(first, state)).not.toThrow();

  expect(queryLedgerState(context, partial, readCell())).toEqual(cell);
  const second = context.currentQueryContext;
  expect(second).not.toBe(first);
  expect(context.callContext.currentQueryContext).toBe(second);
  expect(context.queryContexts[address]).toBe(second);
  expect(context.callContext.initialQueryContext).toBe(initial);
  expect(context.gasCosts[address]).toBe(context.callContext.currentGasCost);
  expect(() => assertLiveCircuitCall(context)).not.toThrow();
  expect(() => assertQuerySourceState(second, state)).not.toThrow();
  expect(partial.publicTranscript).toHaveLength(6);
  expect(partial.publicTranscript[2]).toEqual({ popeq: { cached: false, result: cell } });
  expect(partial.publicTranscript[5]).toEqual({ popeq: { cached: false, result: cell } });

  // Even an earlier, valid SDK wrapper must refuse when substituted into the map.
  const frame = context.callContext;
  const transcript = partial.publicTranscript;
  context.queryContexts[address] = first;
  expect(() => queryLedgerState(context, partial, readCell())).toThrow(/live call cells are incomplete or stale/);
  expect(context.callContext).toBe(frame);
  expect(context.currentQueryContext).toBe(second);
  expect(context.queryContexts[address]).toBe(first);
  expect(partial.publicTranscript).toBe(transcript);
  expect(partial.publicTranscript).toHaveLength(6);
});
