import * as __compactRuntime from '@midnight-ntwrk/compact-runtime';
__compactRuntime.checkRuntimeVersion('0.18.0');

const _descriptor_0 = __compactRuntime.CompactTypeBoolean;

const _descriptor_1 = new __compactRuntime.CompactTypeUnsignedInteger(255n, 1);

const _descriptor_2 = new __compactRuntime.CompactTypeVector(2, _descriptor_1);

const _descriptor_3 = new __compactRuntime.CompactTypeUnsignedInteger(65535n, 2);

const _descriptor_4 = new __compactRuntime.CompactTypeVector(2, _descriptor_3);

const _descriptor_5 = new __compactRuntime.CompactTypeUnsignedInteger(18446744073709551615n, 8);

const _descriptor_6 = new __compactRuntime.CompactTypeUnsignedInteger(340282366920938463463374607431768211455n, 16);

export class Contract {
  witnesses;
  constructor(...args_0) {
    if (args_0.length !== 1) {
      throw new __compactRuntime.CompactError(`Contract constructor: expected 1 argument, received ${args_0.length}`);
    }
    const witnesses_0 = args_0[0];
    if (typeof(witnesses_0) !== 'object') {
      throw new __compactRuntime.CompactError('first (witnesses) argument to Contract constructor is not an object');
    }
    this.witnesses = witnesses_0;
    this.circuits = {
      value(context, ...args_1) {
        return { result: pureCircuits.value(...args_1), context };
      }
    };
    this.impureCircuits = {};
    this.provableCircuits = {};
  }
  initialState(...args_0) {
    if (args_0.length !== 1) {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 1 argument (as invoked from Typescript), received ${args_0.length}`);
    }
    const constructorContext_0 = args_0[0];
    if (typeof(constructorContext_0) !== 'object') {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'constructorContext' in argument 1 (as invoked from Typescript) to be an object`);
    }
    if (!('initialZswapLocalState' in constructorContext_0)) {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'initialZswapLocalState' in argument 1 (as invoked from Typescript)`);
    }
    if (typeof(constructorContext_0.initialZswapLocalState) !== 'object') {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'initialZswapLocalState' in argument 1 (as invoked from Typescript) to be an object`);
    }
    const state_0 = new __compactRuntime.ContractState();
    let stateValue_0 = __compactRuntime.StateValue.newArray();
    state_0.data = new __compactRuntime.ChargedState(stateValue_0);
    const context = __compactRuntime.createCircuitContext(__compactRuntime.dummyContractAddress(), constructorContext_0.initialZswapLocalState.coinPublicKey, state_0.data, constructorContext_0.initialPrivateState);
    const partialProofData = {
      input: { value: [], alignment: [] },
      output: undefined,
      publicTranscript: [],
      privateTranscriptOutputs: []
    };
    state_0.data = new __compactRuntime.ChargedState(context.currentQueryContext.state.state);
    return {
      currentContractState: state_0,
      currentPrivateState: context.currentPrivateState,
      currentZswapLocalState: context.currentZswapLocalState
    }
  }
  _first_source_0(ok_0, input_0) {
    __compactRuntime.assert(ok_0, 'first denied'); return input_0;
  }
  _second_source_0(ok_0, input_0) {
    __compactRuntime.assert(ok_0, 'second denied'); return input_0;
  }
  _value_0(first_0, second_0, input_0, other_0) {
    return [this._first_source_0(first_0, input_0)[0],
            this._second_source_0(second_0, other_0)[1]];
  }
}
export function ledger(stateOrChargedState) {
  const state = stateOrChargedState instanceof __compactRuntime.StateValue ? stateOrChargedState : stateOrChargedState.state;
  const chargedState = stateOrChargedState instanceof __compactRuntime.StateValue ? new __compactRuntime.ChargedState(stateOrChargedState) : stateOrChargedState;
  const context = {
    currentQueryContext: new __compactRuntime.QueryContext(chargedState, __compactRuntime.dummyContractAddress()),
    costModel: __compactRuntime.CostModel.initialCostModel()
  };
  const partialProofData = {
    input: { value: [], alignment: [] },
    output: undefined,
    publicTranscript: [],
    privateTranscriptOutputs: []
  };
  return {
  };
}
const _emptyContext = {
  currentQueryContext: new __compactRuntime.QueryContext(new __compactRuntime.ContractState().data, __compactRuntime.dummyContractAddress())
};
const _dummyContract = new Contract({ });
export const pureCircuits = {
  value: (...args_0) => {
    if (args_0.length !== 4) {
      throw new __compactRuntime.CompactError(`value: expected 4 arguments (as invoked from Typescript), received ${args_0.length}`);
    }
    const first_0 = args_0[0];
    const second_0 = args_0[1];
    const input_0 = args_0[2];
    const other_0 = args_0[3];
    if (!(typeof(first_0) === 'boolean')) {
      __compactRuntime.typeError('value',
                                 'argument 1',
                                 'source_checked.compact line 6 char 1',
                                 'Boolean',
                                 first_0)
    }
    if (!(typeof(second_0) === 'boolean')) {
      __compactRuntime.typeError('value',
                                 'argument 2',
                                 'source_checked.compact line 6 char 1',
                                 'Boolean',
                                 second_0)
    }
    if (!(Array.isArray(input_0) && input_0.length === 2 && input_0.every((t) => typeof(t) === 'bigint' && t >= 0n && t <= 255n))) {
      __compactRuntime.typeError('value',
                                 'argument 3',
                                 'source_checked.compact line 6 char 1',
                                 'Vector<2, Uint<0..256>>',
                                 input_0)
    }
    if (!(Array.isArray(other_0) && other_0.length === 2 && other_0.every((t) => typeof(t) === 'bigint' && t >= 0n && t <= 255n))) {
      __compactRuntime.typeError('value',
                                 'argument 4',
                                 'source_checked.compact line 6 char 1',
                                 'Vector<2, Uint<0..256>>',
                                 other_0)
    }
    return _dummyContract._value_0(first_0, second_0, input_0, other_0);
  }
};
export const circuitSignatures = {
  __proto__: null,
  'value': {pure: true, provable: false, argumentTypes: [{tag: 'Boolean'}, {tag: 'Boolean'}, {tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '255'}}, {tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '255'}}], resultType: {tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '65535'}}},
};

export const declaredInterfaces = { __proto__: null };

export const contractReferenceLocations =
  { tag: 'publicLedgerArray', indices: { } };
//# sourceMappingURL=index.js.map
