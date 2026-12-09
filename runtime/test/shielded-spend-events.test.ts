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
  CompactError,
  createCircuitContext,
  emitShieldedSpend,
  queryLedgerState,
  type PartialProofData,
} from '../src/index.js';
import { assertQuerySourceState } from '../src/circuit-context.js';

// Supplemental real-VM event controls, not pinned original runtime tests.
const cell = (value: ocrt.Value, length: number): ocrt.EncodedStateValue => ({
  tag: 'cell',
  content: { value, alignment: [{ tag: 'atom', value: { tag: 'bytes', length } }] },
});
const spendProgram = (payload: Uint8Array): ocrt.Op<null>[] => [
  {
    push: {
      storage: false,
      value: {
        tag: 'array',
        content: [cell(ocrt.bigIntToValue(1n), 4), cell(ocrt.bigIntToValue(0n), 1), cell([payload], 32)],
      },
    },
  },
  'log',
];
const fixture = () => {
  const state = new ocrt.ContractState();
  const address = ocrt.dummyContractAddress();
  const privateState = { retained: 'private-state' };
  const context = createCircuitContext({
    circuitId: 'spendEvents',
    contractAddress: address,
    coinPublicKeyOrZswapState: '0'.repeat(64),
    contractState: state,
    privateState,
    parentBlockHash: 'ab'.repeat(32),
    time: 123,
  });
  const proof: PartialProofData = {
    input: { value: [], alignment: [] },
    publicTranscript: [],
    privateTranscriptOutputs: [],
  };
  return { state, address, privateState, context, proof };
};

test('two ShieldedSpend emissions preserve ordered actual SDK events and live identities', () => {
  const { state, address, privateState, context, proof } = fixture();
  const previous = Uint8Array.from({ length: 32 }, (_, i) => 255 - i);
  emitShieldedSpend(context, proof, previous);
  const previousEvents = context.events;
  const previousEvent = previousEvents[0];
  const trace = context.callProofDataTrace;
  const privateOutputs = proof.privateTranscriptOutputs;
  const initial = context.currentQueryContext;
  const first = Uint8Array.from({ length: 32 }, (_, i) => i);
  const second = Uint8Array.from({ length: 32 }, (_, i) => i + 32);

  expect(emitShieldedSpend(context, proof, first)).toEqual([]);
  const afterFirst = context.currentQueryContext;
  expect(afterFirst).not.toBe(initial);
  expect(context.callContext.currentQueryContext).toBe(afterFirst);
  expect(context.queryContexts[address]).toBe(afterFirst);
  expect(() => assertQuerySourceState(afterFirst, state)).not.toThrow();
  expect(emitShieldedSpend(context, proof, second)).toEqual([]);
  const afterSecond = context.currentQueryContext;
  expect(afterSecond).not.toBe(afterFirst);
  expect(context.callContext.currentQueryContext).toBe(afterSecond);
  expect(context.queryContexts[address]).toBe(afterSecond);
  expect(context.gasCosts[address]).toBe(context.callContext.currentGasCost);
  expect(() => assertQuerySourceState(afterSecond, state)).not.toThrow();
  expect(() => assertLiveCircuitCall(context)).not.toThrow();
  expect(context.events).toEqual(
    [previous, first, second].map((payload) => ({
      address,
      version: 1,
      eventType: 'shielded-spend',
      data: cell([payload], 32),
    })),
  );
  expect(context.events[0]).toBe(previousEvent);
  expect(previousEvents).toEqual([previousEvent]);
  expect(context.currentPrivateState).toBe(privateState);
  expect(context.callContext.currentPrivateState).toBe(privateState);
  expect(context.callProofDataTrace).toBe(trace);
  expect(proof.privateTranscriptOutputs).toBe(privateOutputs);
  expect(proof.privateTranscriptOutputs).toEqual([]);
  // emitEvent contributes push + log, so three real emissions contribute six ops.
  expect(proof.publicTranscript).toEqual([...spendProgram(previous), ...spendProgram(first), ...spendProgram(second)]);
  expect(proof.publicTranscript).toHaveLength(6);
});

test('direct real SDK log queries retain the event-array result route', () => {
  const { context, proof, address } = fixture();
  const first = new Uint8Array(32).fill(17);
  const second = new Uint8Array(32).fill(34);
  const program = [...spendProgram(first), ...spendProgram(second)];
  const result = queryLedgerState(context, proof, program);
  expect(Array.isArray(result)).toBe(true);
  expect(result).toEqual(
    [first, second].map((payload) => ({
      tag: 'log',
      content: { version: 1, eventType: 'shielded-spend', data: cell([payload], 32) },
    })),
  );
  expect(context.events).toEqual(
    [first, second].map((payload) => ({
      address,
      version: 1,
      eventType: 'shielded-spend',
      data: cell([payload], 32),
    })),
  );
  expect(proof.publicTranscript).toEqual(program);
  expect(proof.publicTranscript).toHaveLength(4);
  expect(() => assertLiveCircuitCall(context)).not.toThrow();
});

test('malformed ShieldedSpend payload refuses before any VM or transcript commit', () => {
  const { context, proof, privateState } = fixture();
  emitShieldedSpend(context, proof, new Uint8Array(32).fill(7));
  const frame = context.callContext;
  const query = context.currentQueryContext;
  const queries = context.queryContexts;
  const gas = context.gasCosts;
  const events = context.events;
  const trace = context.callProofDataTrace;
  const transcript = proof.publicTranscript;
  const privateOutputs = proof.privateTranscriptOutputs;
  expect(() => emitShieldedSpend(context, proof, new Uint8Array(31))).toThrow(CompactError);
  expect(() => emitShieldedSpend(context, proof, new Uint8Array(31))).toThrow('ShieldedSpend nullifier must be Bytes<32>');
  expect(context.callContext).toBe(frame);
  expect(context.currentQueryContext).toBe(query);
  expect(context.queryContexts).toBe(queries);
  expect(context.gasCosts).toBe(gas);
  expect(context.events).toBe(events);
  expect(context.callProofDataTrace).toBe(trace);
  expect(context.currentPrivateState).toBe(privateState);
  expect(context.callContext.currentPrivateState).toBe(privateState);
  expect(proof.publicTranscript).toBe(transcript);
  expect(proof.publicTranscript).toHaveLength(2);
  expect(proof.privateTranscriptOutputs).toBe(privateOutputs);
});

test('a stale event query map still refuses before another event is committed', () => {
  const { context, proof, address } = fixture();
  const initial = context.currentQueryContext;
  emitShieldedSpend(context, proof, new Uint8Array(32).fill(9));
  const current = context.currentQueryContext;
  const frame = context.callContext;
  const events = context.events;
  const transcript = proof.publicTranscript;
  context.queryContexts[address] = initial;
  expect(() => emitShieldedSpend(context, proof, new Uint8Array(32).fill(10))).toThrow(/live call cells are incomplete or stale/);
  expect(context.callContext).toBe(frame);
  expect(context.currentQueryContext).toBe(current);
  expect(context.queryContexts[address]).toBe(initial);
  expect(context.events).toBe(events);
  expect(context.events).toHaveLength(1);
  expect(proof.publicTranscript).toBe(transcript);
  expect(proof.publicTranscript).toHaveLength(2);
});
