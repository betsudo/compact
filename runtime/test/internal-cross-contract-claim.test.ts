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

import { describe, expect, test, vi } from 'vitest';
import * as ocrt from '@midnightntwrk/onchain-runtime-v4';
import {
  applyVerifiedCallProofBinding,
  kernelClaimContractCallProgram,
  prepareCallProofBinding,
} from '../src/cross-contract-proof-binding.js';
import {
  createCircuitContext,
  emptyRunningCost,
  finalizeCallProofData,
  forkCalleeCircuitContext,
  queryLedgerState,
  type CallProofData,
  type CircuitContext,
  type CrossContractInputs,
} from '../src/circuit-context.js';
import { InternalGeneratedContextTransaction } from '../src/internal-generated-context-transaction.js';
import * as publicRuntime from '../src/index.js';

const A = `0200${'11'.repeat(30)}`;
const B = `0200${'22'.repeat(30)}`;
const BLOCK = 'ab'.repeat(32);

const aligned = (byte: number): ocrt.AlignedValue => ({
  value: [Uint8Array.of(byte)],
  alignment: [{ tag: 'atom', value: { tag: 'field' } }],
});

const setup = (crossContract?: CrossContractInputs) => {
  const state = new ocrt.ContractState();
  const caller = createCircuitContext({
    circuitId: 'caller',
    contractAddress: A,
    coinPublicKeyOrZswapState: '0'.repeat(64),
    contractState: state,
    privateState: {},
    parentBlockHash: BLOCK,
    time: 42,
    crossContract,
  });
  const callerProof = {
    input: aligned(1),
    publicTranscript: [] as ocrt.Op<ocrt.AlignedValue>[],
    privateTranscriptOutputs: [] as ocrt.AlignedValue[],
  };
  const initial = caller.callContext.currentQueryContext;
  const afterRead = new ocrt.QueryContext(state.data, A);
  afterRead.block = { ...initial.block };
  vi.spyOn(initial, 'query').mockReturnValue({
    context: afterRead,
    gasCost: { ...emptyRunningCost(), readTime: 1n },
    events: [],
  } as ReturnType<typeof initial.query>);
  queryLedgerState(caller, callerProof, [{ dup: { n: 0 } }]);
  const calleeQuery = new ocrt.QueryContext(state.data, B);
  calleeQuery.block = {
    ...calleeQuery.block,
    ownAddress: B,
    parentBlockHash: BLOCK,
    secondsSinceEpoch: 42n,
    caller: { tag: 'contract', address: A },
  };
  const calleeProof: CallProofData = {
    circuitId: 'transfer',
    contractAddress: B,
    input: aligned(2),
    output: aligned(3),
    publicTranscript: [],
    privateTranscriptOutputs: [],
    initialQueryContext: calleeQuery,
    finalQueryContext: calleeQuery,
    zswapLocalState: caller.currentZswapLocalState,
  };
  caller.callProofDataTrace.push(calleeProof);
  const binding = prepareCallProofBinding(B, 'transfer', calleeProof.input, calleeProof.output);
  return { caller, callerProof, calleeProof, afterRead, state, binding };
};

const calleeContext = (caller: CircuitContext, state: ocrt.ContractState): CircuitContext => {
  const seeded = createCircuitContext({
    circuitId: 'transfer',
    contractAddress: B,
    coinPublicKeyOrZswapState: '0'.repeat(64),
    contractState: state,
    privateState: undefined,
    parentBlockHash: BLOCK,
    time: 42,
  });
  const query = seeded.callContext.currentQueryContext;
  query.block = { ...query.block, caller: { tag: 'contract', address: A } };
  return forkCalleeCircuitContext(caller, 'transfer', B, query, emptyRunningCost(), state);
};

describe('internal real Runtime Kernel claim commit', () => {
  test('appends after the genuine pre-call query and runs the exact claim program', async () => {
    const { caller, callerProof, calleeProof, afterRead, state, binding } = setup();
    const afterClaim = new ocrt.QueryContext(state.data, A);
    afterClaim.block = { ...afterRead.block };
    const claim = vi.spyOn(afterRead, 'query').mockReturnValue({
      context: afterClaim,
      gasCost: { ...emptyRunningCost(), computeTime: 3n },
      events: [],
    } as ReturnType<typeof afterRead.query>);
    const journal = new InternalGeneratedContextTransaction();
    await journal.transact(caller, callerProof, () =>
      applyVerifiedCallProofBinding(journal, caller, callerProof, calleeProof, binding),
    );

    expect(claim).toHaveBeenCalledExactlyOnceWith(
      kernelClaimContractCallProgram(B, 'transfer', binding.commCommData.commComm),
      caller.costModel,
      caller.gasLimit,
    );
    expect(callerProof.publicTranscript[0]).toEqual({ dup: { n: 0 } });
    expect(callerProof.publicTranscript.slice(1)).toEqual(binding.claimProgram);
    expect(callerProof.privateTranscriptOutputs).toEqual(binding.privateTranscriptOutputs);
    expect(calleeProof.commCommData).toEqual(binding.commCommData);
    expect(caller.callContext.currentQueryContext).toBe(afterClaim);
    expect(caller.gasCosts[A].computeTime).toBe(3n);
    expect('applyVerifiedCallProofBinding' in publicRuntime).toBe(false);
    expect('crossContractCall' in publicRuntime).toBe(false);
  });

  test('VM failure restores claim and randomness while retaining the pre-call read', async () => {
    const { caller, callerProof, calleeProof, afterRead, binding } = setup();
    vi.spyOn(afterRead, 'query').mockImplementation(() => {
      throw new Error('Kernel rejected the claim');
    });
    const journal = new InternalGeneratedContextTransaction();
    await expect(
      journal.transact(caller, callerProof, () =>
        applyVerifiedCallProofBinding(journal, caller, callerProof, calleeProof, binding),
      ),
    ).rejects.toThrow(/Kernel rejected the claim/);
    expect(callerProof.publicTranscript).toEqual([{ dup: { n: 0 } }]);
    expect(callerProof.privateTranscriptOutputs).toEqual([]);
    expect(calleeProof.commCommData).toBeUndefined();
    expect(caller.callContext.currentQueryContext).toBe(afterRead);
    expect(journal.isPoisoned).toBe(false);
  });

  test('VM failure restores a callee record finalized after journal entry through its retained alias', async () => {
    const {
      caller,
      callerProof,
      calleeProof: previousCall,
      afterRead,
      state,
    } = setup({
      stateProvider: { getContractState: async () => undefined },
      moduleProvider: { resolve: () => undefined },
    });
    const trace = caller.callProofDataTrace;
    const transcript = callerProof.publicTranscript;
    const privateOutputs = callerProof.privateTranscriptOutputs;
    const frame = caller.callContext;
    const queryContexts = caller.queryContexts;
    const gasCosts = caller.gasCosts;
    const zswapStates = caller.zswapLocalStates;
    const contractStates = caller.contractStates;
    const activeContracts = caller.activeContracts;
    const events = caller.events;
    const privateState = caller.currentPrivateState;
    const zswapState = caller.currentZswapLocalState;
    const gasBefore = { ...frame.currentGasCost };
    let completed: CallProofData | undefined;
    const query = vi.spyOn(afterRead, 'query').mockImplementation(() => {
      // Failure follows both binding writes, so rollback must reach this new alias.
      expect(completed?.commCommData).toBeDefined();
      expect(callerProof.privateTranscriptOutputs).toHaveLength(2);
      throw new Error('Kernel rejected the newly completed claim');
    });
    const journal = new InternalGeneratedContextTransaction();
    await expect(
      journal.transact(caller, callerProof, () => {
        const child = calleeContext(caller, state);
        finalizeCallProofData(child, {
          input: aligned(4),
          output: aligned(5),
          publicTranscript: [],
          privateTranscriptOutputs: [],
        });
        completed = child.callProofDataTrace[child.callProofDataTrace.length - 1];
        caller.callProofDataTrace = child.callProofDataTrace;
        const binding = prepareCallProofBinding(B, 'transfer', completed.input, completed.output);
        applyVerifiedCallProofBinding(journal, caller, callerProof, completed, binding);
      }),
    ).rejects.toThrow(/Kernel rejected the newly completed claim/);
    expect(query).toHaveBeenCalledOnce();
    expect(completed).toBeDefined();
    expect(completed?.commCommData).toBeUndefined();
    expect(Object.prototype.hasOwnProperty.call(completed, 'commCommData')).toBe(false);
    expect(caller.callProofDataTrace).toBe(trace);
    expect(caller.callProofDataTrace).toEqual([previousCall]);
    expect(callerProof.publicTranscript).toBe(transcript);
    expect(callerProof.publicTranscript).toEqual([{ dup: { n: 0 } }]);
    expect(callerProof.privateTranscriptOutputs).toBe(privateOutputs);
    expect(callerProof.privateTranscriptOutputs).toEqual([]);
    expect(caller.callContext).toBe(frame);
    expect(caller.currentQueryContext).toBe(afterRead);
    expect(caller.callContext.currentQueryContext).toBe(afterRead);
    expect(caller.queryContexts).toBe(queryContexts);
    expect(caller.queryContexts[A]).toBe(afterRead);
    expect(caller.gasCosts).toBe(gasCosts);
    expect(caller.gasCosts[A]).toBe(frame.currentGasCost);
    expect(caller.gasCosts[A]).toEqual(gasBefore);
    expect(caller.zswapLocalStates).toBe(zswapStates);
    expect(caller.contractStates).toBe(contractStates);
    expect(caller.activeContracts).toBe(activeContracts);
    expect(caller.activeContracts).toEqual(new Set([A]));
    expect(caller.events).toBe(events);
    expect(caller.currentPrivateState).toBe(privateState);
    expect(caller.currentZswapLocalState).toBe(zswapState);
    expect(journal.activeDepth).toBe(0);
    expect(journal.isPoisoned).toBe(false);
    expect('crossContractCall' in publicRuntime).toBe(false);
    expect('enrollCompletedCall' in publicRuntime).toBe(false);
  });

  test('parent failure undoes a completed nested call without late snapshots overwriting shared aliases', async () => {
    const {
      caller,
      callerProof,
      calleeProof: previousCall,
      afterRead,
      state,
    } = setup({
      stateProvider: { getContractState: async () => undefined },
      moduleProvider: { resolve: () => undefined },
    });
    const input = callerProof.input;
    const transcript = callerProof.publicTranscript;
    const privateOutputs = callerProof.privateTranscriptOutputs;
    const trace = caller.callProofDataTrace;
    const afterClaim = new ocrt.QueryContext(state.data, A);
    afterClaim.block = { ...afterRead.block };
    const query = vi.spyOn(afterRead, 'query').mockReturnValue({
      context: afterClaim,
      gasCost: { ...emptyRunningCost(), computeTime: 3n },
      events: [],
    } as ReturnType<typeof afterRead.query>);
    const failure = new Error('Parent rejected after nested call success');
    let completed: CallProofData | undefined;
    const journal = new InternalGeneratedContextTransaction();
    await expect(
      journal.transact(caller, callerProof, async () => {
        // These cells are already owned by the parent before a new record shares them.
        input.value[0][0] = 4;
        transcript.push({ dup: { n: 1 } });
        privateOutputs.push(aligned(6));
        await journal.transact(caller, callerProof, () => {
          const child = calleeContext(caller, state);
          finalizeCallProofData(child, {
            input,
            output: aligned(5),
            publicTranscript: transcript,
            privateTranscriptOutputs: privateOutputs,
          });
          completed = child.callProofDataTrace[child.callProofDataTrace.length - 1];
          caller.callProofDataTrace = child.callProofDataTrace;
          const binding = prepareCallProofBinding(B, 'transfer', completed.input, completed.output);
          applyVerifiedCallProofBinding(journal, caller, callerProof, completed, binding);
        });
        expect(completed?.commCommData).toBeDefined();
        expect(caller.callContext.currentQueryContext).toBe(afterClaim);
        expect(caller.gasCosts[A].computeTime).toBe(3n);
        expect(callerProof.privateTranscriptOutputs).toHaveLength(3);
        throw failure;
      }),
    ).rejects.toBe(failure);
    expect(query).toHaveBeenCalledOnce();
    expect(completed?.commCommData).toBeUndefined();
    expect(Object.prototype.hasOwnProperty.call(completed, 'commCommData')).toBe(false);
    expect(completed?.input).toBe(input);
    expect(completed?.publicTranscript).toBe(transcript);
    expect(completed?.privateTranscriptOutputs).toBe(privateOutputs);
    expect(input).toEqual(aligned(1));
    expect(transcript).toEqual([{ dup: { n: 0 } }]);
    expect(privateOutputs).toEqual([]);
    expect(callerProof.input).toBe(input);
    expect(callerProof.publicTranscript).toBe(transcript);
    expect(callerProof.privateTranscriptOutputs).toBe(privateOutputs);
    expect(caller.callProofDataTrace).toBe(trace);
    expect(caller.callProofDataTrace).toEqual([previousCall]);
    expect(caller.callContext.currentQueryContext).toBe(afterRead);
    expect(caller.currentQueryContext).toBe(afterRead);
    expect(caller.queryContexts[A]).toBe(afterRead);
    expect(caller.gasCosts[A]).toEqual({ ...emptyRunningCost(), readTime: 1n });
    expect(journal.activeDepth).toBe(0);
    expect(journal.isPoisoned).toBe(false);
  });

  test('an unjournaled call, decoy, or changed callee bytes refuse before a Kernel query', async () => {
    const { caller, callerProof, calleeProof, afterRead } = setup();
    const query = vi.spyOn(afterRead, 'query');
    const decoy = prepareCallProofBinding(B, 'decoy', calleeProof.input, calleeProof.output);
    const binding = prepareCallProofBinding(B, 'transfer', calleeProof.input, calleeProof.output);
    const journal = new InternalGeneratedContextTransaction();
    expect(() => applyVerifiedCallProofBinding(journal, caller, callerProof, calleeProof, binding)).toThrow(
      /requires its active transaction journal/,
    );
    await expect(
      journal.transact(caller, callerProof, () =>
        applyVerifiedCallProofBinding(journal, caller, callerProof, calleeProof, decoy),
      ),
    ).rejects.toThrow(/differs from the sealed/);
    calleeProof.output.value[0][0] ^= 1;
    await expect(
      journal.transact(caller, callerProof, () =>
        applyVerifiedCallProofBinding(journal, caller, callerProof, calleeProof, binding),
      ),
    ).rejects.toThrow(/differs from the sealed/);
    expect(query).not.toHaveBeenCalled();
    expect(callerProof.publicTranscript).toEqual([{ dup: { n: 0 } }]);
    expect(callerProof.privateTranscriptOutputs).toEqual([]);
  });
});
