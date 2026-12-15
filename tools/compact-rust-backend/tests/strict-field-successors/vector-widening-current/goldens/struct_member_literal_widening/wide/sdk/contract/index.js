import * as __compactRuntime from '@midnight-ntwrk/compact-runtime';
__compactRuntime.checkRuntimeVersion('0.18.0');

const _descriptor_0 = new __compactRuntime.CompactTypeUnsignedInteger(680564733841876926926749214863536422911n, 17);

class _Input_0 {
  alignment() {
    return _descriptor_0.alignment().concat(_descriptor_0.alignment());
  }
  fromValue(value_0) {
    return {
      left: _descriptor_0.fromValue(value_0),
      right: _descriptor_0.fromValue(value_0)
    }
  }
  toValue(value_0) {
    return _descriptor_0.toValue(value_0.left).concat(_descriptor_0.toValue(value_0.right));
  }
}

const _descriptor_1 = new _Input_0();

const _descriptor_2 = new __compactRuntime.CompactTypeUnsignedInteger(452312848583266388373324160190187140051835877600158453279131187530910662655n, 31);

const _descriptor_3 = new __compactRuntime.CompactTypeVector(2, _descriptor_2);

const _descriptor_4 = new __compactRuntime.CompactTypeUnsignedInteger(255n, 1);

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
  _value_0(input_0) { return [input_0.right, input_0.left]; }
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
    if (args_0.length !== 1) {
      throw new __compactRuntime.CompactError(`value: expected 1 argument (as invoked from Typescript), received ${args_0.length}`);
    }
    const input_0 = args_0[0];
    if (!(typeof(input_0) === 'object' && typeof(input_0.left) === 'bigint' && input_0.left >= 0n && input_0.left <= 680564733841876926926749214863536422911n && typeof(input_0.right) === 'bigint' && input_0.right >= 0n && input_0.right <= 680564733841876926926749214863536422911n)) {
      __compactRuntime.typeError('value',
                                 'argument 1',
                                 'wide.compact line 5 char 1',
                                 'struct Input<left: Uint<0..680564733841876926926749214863536422912>, right: Uint<0..680564733841876926926749214863536422912>>',
                                 input_0)
    }
    return _dummyContract._value_0(input_0);
  }
};
export const circuitSignatures = {
  __proto__: null,
  'value': {pure: true, provable: false, argumentTypes: [{tag: 'Struct', name: 'Input', elements: [{name: 'left', type: {tag: 'Uint', maxval: '680564733841876926926749214863536422911'}}, {name: 'right', type: {tag: 'Uint', maxval: '680564733841876926926749214863536422911'}}]}], resultType: {tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '452312848583266388373324160190187140051835877600158453279131187530910662655'}}},
};

export const declaredInterfaces = { __proto__: null };

export const contractReferenceLocations =
  { tag: 'publicLedgerArray', indices: { } };
//# sourceMappingURL=index.js.map
