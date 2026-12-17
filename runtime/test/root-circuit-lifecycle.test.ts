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
  assertLiveCircuitCall, CompactTypeUnsignedInteger, copyCircuitContext,
  createCircuitContext, createNextRootCircuitContext, emitShieldedSpend,
  enterRootCircuitCall, exitRootCircuitCall, finalizeCallProofData,
  queryLedgerState, type CircuitContext, type ProofData,
} from '../src/index.js';
import { assertQuerySourceState } from '../src/circuit-context.js';

const u8 = new CompactTypeUnsignedInteger(255n, 1);
const cell = (value: bigint) => ({ value: u8.toValue(value), alignment: u8.alignment() });
const seed = () => {
  const state = new ocrt.ContractState();
  state.data = new ocrt.ChargedState(ocrt.StateValue.newArray().arrayPush(ocrt.StateValue.newCell(cell(42n))));
  const context = createCircuitContext({
    circuitId: 'get', contractAddress: ocrt.dummyContractAddress(),
    coinPublicKeyOrZswapState: '0'.repeat(64), contractState: state,
    privateState: { marker: 'initial' }, time: 123, parentBlockHash: 'ab'.repeat(32),
    crossContract: {
      stateProvider: { getContractState: async () => undefined },
      moduleProvider: { resolve: () => undefined },
    },
  });
  return { context, state };
};
const proofData = (): ProofData => ({
  input: { value: [], alignment: [] }, output: { value: [], alignment: [] },
  publicTranscript: [], privateTranscriptOutputs: [],
});
const readOps = (): ocrt.Op<null>[] => [
  { dup: { n: 0 } },
  { idx: { cached: false, pushPath: false, path: [{ tag: 'value', value: cell(0n) }] } },
  { popeq: { cached: false, result: null } },
];

// Supplemental API-boundary units, NOT a substitute for fresh generated wrappers.
// These named bodies use real SDK VM operations and the same owning-finally shape.
const get = async (input: CircuitContext<{ marker: string }>, pending?: Promise<void>) => {
  const context = copyCircuitContext(input);
  const lease = enterRootCircuitCall(context, 'get');
  try {
    if (pending !== undefined) await pending;
    const data = proofData();
    const value = queryLedgerState(context, data, readOps());
    finalizeCallProofData(context, data);
    return { context, value };
  } finally {
    exitRootCircuitCall(context, lease);
  }
};
const set = async (input: CircuitContext<{ marker: string }>) => {
  const context = copyCircuitContext(input);
  const lease = enterRootCircuitCall(context, 'set');
  try {
    const data = proofData();
    // The existing Tiny golden emits these exact push/push/ins operations.
    queryLedgerState(context, data, [
      { push: { storage: false, value: ocrt.StateValue.newCell(cell(0n)).encode() } },
      { push: { storage: true, value: ocrt.StateValue.newCell(cell(7n)).encode() } },
      { ins: { cached: false, n: 1 } },
    ]);
    context.callContext.currentPrivateState = { marker: 'set' };
    emitShieldedSpend(context, data, Uint8Array.from({ length: 32 }, () => 1));
    emitShieldedSpend(context, data, Uint8Array.from({ length: 32 }, () => 2));
    finalizeCallProofData(context, data);
    return { context };
  } finally {
    exitRootCircuitCall(context, lease);
  }
};

test('successive guarded get/set/get roots preserve complete contexts and leave prior results live', async () => {
  const { context: initial, state } = seed();
  const extra = ocrt.sampleContractAddress();
  initial.queryContexts[extra] = new ocrt.QueryContext(state.data, extra);
  initial.gasCosts[extra] = initial.callContext.currentGasCost;
  initial.zswapLocalStates[extra] = initial.callContext.currentZswapLocalState;
  initial.contractStates[extra] = state;
  const first = await get(initial);
  expect(first.value).toEqual(cell(42n));
  const firstQuery = first.context.callContext.currentQueryContext;
  const firstTrace = first.context.callProofDataTrace;
  const next = createNextRootCircuitContext(first.context, 'set');
  expect(next.callContext.circuitId).toBe('set');
  expect(next.callContext.initialQueryContext).toBe(firstQuery);
  expect(next.callContext.currentQueryContext).toBe(firstQuery);
  expect(next.queryContexts).not.toBe(first.context.queryContexts);
  expect(next.queryContexts[extra]).toBe(first.context.queryContexts[extra]);
  expect(next.gasCosts[extra]).toBe(first.context.gasCosts[extra]);
  expect(next.zswapLocalStates[extra]).toBe(first.context.zswapLocalStates[extra]);
  expect(next.contractStates[extra]).toBe(state);
  expect(next.stateProvider).toBe(first.context.stateProvider);
  expect(next.moduleProvider).toBe(first.context.moduleProvider);
  expect(next.costModel).toBe(first.context.costModel);
  expect(next.gasLimit).toBe(first.context.gasLimit);
  expect(next.activeContracts).toBe(first.context.activeContracts);
  expect(next.callContext.currentGasCost).toBe(first.context.callContext.currentGasCost);
  expect(next.callContext.currentZswapLocalState).toBe(first.context.callContext.currentZswapLocalState);
  expect(next.callContext.parentBlockHash).toBe(first.context.callContext.parentBlockHash);
  expect(next.callContext.time).toBe(first.context.callContext.time);
  const second = await set(next);
  const thirdSeed = createNextRootCircuitContext(second.context, 'get');
  expect(thirdSeed.currentPrivateState).toBe(second.context.callContext.currentPrivateState);
  expect(thirdSeed.currentPrivateState).toEqual({ marker: 'set' });
  expect(thirdSeed.events).toEqual(second.context.events);
  expect(thirdSeed.events).not.toBe(second.context.events);
  expect(thirdSeed.events).toHaveLength(2);
  expect(thirdSeed.callProofDataTrace).toEqual(second.context.callProofDataTrace);
  expect(thirdSeed.callProofDataTrace).not.toBe(second.context.callProofDataTrace);
  expect(thirdSeed.callProofDataTrace).toHaveLength(2);
  const third = await get(thirdSeed);
  expect(third.value).toEqual(cell(7n));
  expect(third.context.callProofDataTrace.map((row) => row.circuitId)).toEqual(['get', 'set', 'get']);
  expect(first.context.callContext.circuitId).toBe('get');
  expect(first.context.callContext.currentQueryContext).toBe(firstQuery);
  expect(first.context.callProofDataTrace).toBe(firstTrace);
  expect(firstTrace).toHaveLength(1);
  expect(first.context.events).toHaveLength(0);
  for (const result of [first.context, second.context, third.context]) {
    expect(() => assertLiveCircuitCall(result)).not.toThrow();
    expect(() => assertQuerySourceState(result.callContext.currentQueryContext, state)).not.toThrow();
  }
});

test('unguarded finalization and unbranded or legacy seeds cannot authenticate next-root idle', () => {
  const { context } = seed();
  finalizeCallProofData(context, proofData());
  expect(() => createNextRootCircuitContext(context, 'set')).toThrow(/completed guarded result/);
  const unbranded = Object.fromEntries(Object.entries(context));
  expect(() => Reflect.apply(createNextRootCircuitContext, undefined, [unbranded, 'set'])).toThrow(/provenance/);
  const legacy = createCircuitContext(ocrt.dummyContractAddress(), '0'.repeat(64), new ocrt.ContractState(), 0);
  expect(() => createNextRootCircuitContext(legacy, 'set')).toThrow();
});

test('a suspended owning lease refuses overlap/reentry and finally releases on rejection', async () => {
  const done = await get(seed().context);
  const input = createNextRootCircuitContext(done.context, 'get');
  let reject!: (error: Error) => void;
  const pending = new Promise<void>((_resolve, fail) => { reject = fail; });
  const running = get(input, pending);
  expect(() => createNextRootCircuitContext(done.context, 'set')).toThrow(/busy/);
  await expect(get(input)).rejects.toThrow(/busy/);
  reject(new Error('witness-style rejection'));
  await expect(running).rejects.toThrow(/witness-style rejection/);
  // The rejected body never finalized its copy, but release permits a new attempt.
  const successful = await get(input);
  expect(successful.value).toEqual(cell(42n));
});

test('only the owning lease/context can exit, once; malformed or foreign exit keeps busy', () => {
  const a = seed().context;
  const b = seed().context;
  const lease = enterRootCircuitCall(a, 'get');
  expect(() => exitRootCircuitCall(b, lease)).toThrow(/invalid, foreign/);
  expect(() => Reflect.apply(exitRootCircuitCall, undefined, [a, Object.freeze({})])).toThrow(/invalid/);
  expect(() => enterRootCircuitCall(copyCircuitContext(a), 'get')).toThrow(/busy/);
  exitRootCircuitCall(a, lease);
  expect(() => exitRootCircuitCall(a, lease)).toThrow(/already exited/);
  expect(() => createNextRootCircuitContext(a, 'set')).toThrow(/completed guarded/);
  const again = enterRootCircuitCall(a, 'get');
  exitRootCircuitCall(a, again);
});

test('next-root refusals preserve stale cells, name/source pins and input containers', async () => {
  const done = await get(seed().context);
  for (const name of ['', ' ', 'get set']) {
    expect(() => createNextRootCircuitContext(done.context, name)).toThrow(/canonical identifier/);
  }
  expect(() => enterRootCircuitCall(copyCircuitContext(done.context), 'set')).toThrow(/differs from its pin/);
  const queryMap = done.context.queryContexts;
  const trace = done.context.callProofDataTrace;
  done.context.queryContexts[done.context.callContext.contractAddress] = done.context.callContext.initialQueryContext;
  expect(() => createNextRootCircuitContext(done.context, 'set')).toThrow(/live call cells/);
  expect(done.context.queryContexts).toBe(queryMap);
  expect(done.context.callProofDataTrace).toBe(trace);
  const sourceDone = await get(seed().context);
  const foreign = seed().context.callContext.currentQueryContext;
  sourceDone.context.callContext.currentQueryContext = foreign;
  sourceDone.context.currentQueryContext = foreign;
  sourceDone.context.queryContexts[sourceDone.context.callContext.contractAddress] = foreign;
  expect(() => createNextRootCircuitContext(sourceDone.context, 'set')).toThrow(/different sources/);
  const activeDone = await get(seed().context);
  activeDone.context.activeContracts.add(ocrt.sampleContractAddress());
  expect(() => createNextRootCircuitContext(activeDone.context, 'set')).toThrow(/foreign active/);
});

// Regression for the exact valid-token descriptor boundary found in v1 review.
// This does not claim all normal enumerable-copy transitions failed in v1.
test('a completed result with a non-enumerable valid token gets one fresh root binding', async () => {
  const done = await get(seed().context);
  const symbols = Object.getOwnPropertySymbols(done.context);
  expect(symbols).toHaveLength(1);
  const symbol = symbols[0];
  if (symbol === undefined) throw new Error('missing context provenance symbol');
  const original = Object.getOwnPropertyDescriptor(done.context, symbol);
  expect(original?.configurable).toBe(true);
  const oldToken: unknown = original?.value;
  Object.defineProperty(done.context, symbol, { enumerable: false });
  expect(Object.getOwnPropertyDescriptor(done.context, symbol)?.value).toBe(oldToken);
  expect(() => assertLiveCircuitCall(done.context)).not.toThrow();
  // Preserve old public-copy behavior: a non-enumerable input token is not spread,
  // and the usual public bind creates an immutable own token property.
  const publicCopy = copyCircuitContext(done.context);
  const copied = Object.getOwnPropertyDescriptor(publicCopy, symbol);
  expect(copied?.value).toBe(oldToken);
  expect(copied?.enumerable).toBe(true);
  expect(copied?.writable).toBe(false);
  expect(copied?.configurable).toBe(false);
  const next = createNextRootCircuitContext(done.context, 'set');
  const fresh = Object.getOwnPropertyDescriptor(next, symbol);
  expect(fresh?.value).not.toBe(oldToken);
  expect(fresh?.enumerable).toBe(true);
  expect(fresh?.writable).toBe(false);
  expect(fresh?.configurable).toBe(false);
  expect(next.callContext.circuitId).toBe('set');
  expect(next.callContext.initialQueryContext).toBe(done.context.callContext.currentQueryContext);
  expect(() => assertLiveCircuitCall(next)).not.toThrow();
  expect(() => assertLiveCircuitCall(done.context)).not.toThrow();
  expect(Object.getOwnPropertyDescriptor(done.context, symbol)?.enumerable).toBe(false);
  expect(Object.getOwnPropertyDescriptor(done.context, symbol)?.value).toBe(oldToken);
});
