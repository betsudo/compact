import * as __compactRuntime from '@midnight-ntwrk/compact-runtime';
__compactRuntime.checkRuntimeVersion('0.18.0');

const _descriptor_0 = __compactRuntime.CompactTypeField;

const _descriptor_1 = new __compactRuntime.CompactTypeUnsignedInteger(255n, 1);

const _descriptor_2 = new __compactRuntime.CompactTypeVector(2, _descriptor_1);

const _descriptor_3 = new __compactRuntime.CompactTypeUnsignedInteger(65535n, 2);

class _tuple_0 {
  alignment() {
    return _descriptor_2.alignment().concat(_descriptor_3.alignment());
  }
  fromValue(value_0) {
    return [
      _descriptor_2.fromValue(value_0),
      _descriptor_3.fromValue(value_0)
    ]
  }
  toValue(value_0) {
    return _descriptor_2.toValue(value_0[0]).concat(_descriptor_3.toValue(value_0[1]));
  }
}

const _descriptor_4 = new _tuple_0();

const _descriptor_5 = new __compactRuntime.CompactTypeVector(2, _descriptor_4);

const _descriptor_6 = new __compactRuntime.CompactTypeVector(2, _descriptor_3);

const _descriptor_7 = new __compactRuntime.CompactTypeUnsignedInteger(4294967295n, 4);

class _tuple_1 {
  alignment() {
    return _descriptor_6.alignment().concat(_descriptor_7.alignment());
  }
  fromValue(value_0) {
    return [
      _descriptor_6.fromValue(value_0),
      _descriptor_7.fromValue(value_0)
    ]
  }
  toValue(value_0) {
    return _descriptor_6.toValue(value_0[0]).concat(_descriptor_7.toValue(value_0[1]));
  }
}

const _descriptor_8 = new _tuple_1();

const _descriptor_9 = new __compactRuntime.CompactTypeVector(2, _descriptor_8);

const _descriptor_10 = new __compactRuntime.CompactTypeVector(2, _descriptor_0);

class _tuple_2 {
  alignment() {
    return _descriptor_10.alignment().concat(_descriptor_0.alignment());
  }
  fromValue(value_0) {
    return [
      _descriptor_10.fromValue(value_0),
      _descriptor_0.fromValue(value_0)
    ]
  }
  toValue(value_0) {
    return _descriptor_10.toValue(value_0[0]).concat(_descriptor_0.toValue(value_0[1]));
  }
}

const _descriptor_11 = new _tuple_2();

const _descriptor_12 = new __compactRuntime.CompactTypeVector(2, _descriptor_11);

const _descriptor_13 = new __compactRuntime.CompactTypeUnsignedInteger(18446744073709551615n, 8);

const _descriptor_14 = __compactRuntime.CompactTypeBoolean;

const _descriptor_15 = new __compactRuntime.CompactTypeBytes(32);

class _Either_0 {
  alignment() {
    return _descriptor_14.alignment().concat(_descriptor_15.alignment().concat(_descriptor_15.alignment()));
  }
  fromValue(value_0) {
    return {
      is_left: _descriptor_14.fromValue(value_0),
      left: _descriptor_15.fromValue(value_0),
      right: _descriptor_15.fromValue(value_0)
    }
  }
  toValue(value_0) {
    return _descriptor_14.toValue(value_0.is_left).concat(_descriptor_15.toValue(value_0.left).concat(_descriptor_15.toValue(value_0.right)));
  }
}

const _descriptor_16 = new _Either_0();

const _descriptor_17 = new __compactRuntime.CompactTypeUnsignedInteger(340282366920938463463374607431768211455n, 16);

class _ContractAddress_0 {
  alignment() {
    return _descriptor_15.alignment();
  }
  fromValue(value_0) {
    return {
      bytes: _descriptor_15.fromValue(value_0)
    }
  }
  toValue(value_0) {
    return _descriptor_15.toValue(value_0.bytes);
  }
}

const _descriptor_18 = new _ContractAddress_0();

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
      run: (...args_1) => {
        if (args_1.length !== 2) {
          throw new __compactRuntime.CompactError(`run: expected 2 arguments (as invoked from Typescript), received ${args_1.length}`);
        }
        const contextOrig_0 = args_1[0];
        const input_0 = args_1[1];
        if (!(typeof(contextOrig_0) === 'object' && contextOrig_0.currentQueryContext != undefined)) {
          __compactRuntime.typeError('run',
                                     'argument 1 (as invoked from Typescript)',
                                     'proof_candidate.compact line 9 char 1',
                                     'CircuitContext',
                                     contextOrig_0)
        }
        if (!(Array.isArray(input_0) && input_0.length === 2 && input_0.every((t) => Array.isArray(t) && t.length === 2  && Array.isArray(t[0]) && t[0].length === 2 && t[0].every((t) => typeof(t) === 'bigint' && t >= 0n && t <= 255n) && typeof(t[1]) === 'bigint' && t[1] >= 0n && t[1] <= 65535n))) {
          __compactRuntime.typeError('run',
                                     'argument 1 (argument 2 as invoked from Typescript)',
                                     'proof_candidate.compact line 9 char 1',
                                     'Vector<2, [Vector<2, Uint<0..256>>, Uint<0..65536>]>',
                                     input_0)
        }
        const context = { ...contextOrig_0, gasCost: __compactRuntime.emptyRunningCost() };
        const partialProofData = {
          input: {
            value: _descriptor_5.toValue(input_0),
            alignment: _descriptor_5.alignment()
          },
          output: undefined,
          publicTranscript: [],
          privateTranscriptOutputs: []
        };
        const result_0 = this._run_0(context, partialProofData, input_0);
        partialProofData.output = { value: _descriptor_9.toValue(result_0), alignment: _descriptor_9.alignment() };
        return { result: result_0, context: context, proofData: partialProofData, gasCost: context.gasCost };
      },
      run_field: (...args_1) => {
        if (args_1.length !== 2) {
          throw new __compactRuntime.CompactError(`run_field: expected 2 arguments (as invoked from Typescript), received ${args_1.length}`);
        }
        const contextOrig_0 = args_1[0];
        const input_0 = args_1[1];
        if (!(typeof(contextOrig_0) === 'object' && contextOrig_0.currentQueryContext != undefined)) {
          __compactRuntime.typeError('run_field',
                                     'argument 1 (as invoked from Typescript)',
                                     'proof_candidate.compact line 10 char 1',
                                     'CircuitContext',
                                     contextOrig_0)
        }
        if (!(Array.isArray(input_0) && input_0.length === 2 && input_0.every((t) => Array.isArray(t) && t.length === 2  && Array.isArray(t[0]) && t[0].length === 2 && t[0].every((t) => typeof(t) === 'bigint' && t >= 0n && t <= 255n) && typeof(t[1]) === 'bigint' && t[1] >= 0n && t[1] <= 65535n))) {
          __compactRuntime.typeError('run_field',
                                     'argument 1 (argument 2 as invoked from Typescript)',
                                     'proof_candidate.compact line 10 char 1',
                                     'Vector<2, [Vector<2, Uint<0..256>>, Uint<0..65536>]>',
                                     input_0)
        }
        const context = { ...contextOrig_0, gasCost: __compactRuntime.emptyRunningCost() };
        const partialProofData = {
          input: {
            value: _descriptor_5.toValue(input_0),
            alignment: _descriptor_5.alignment()
          },
          output: undefined,
          publicTranscript: [],
          privateTranscriptOutputs: []
        };
        const result_0 = this._run_field_0(context, partialProofData, input_0);
        partialProofData.output = { value: _descriptor_12.toValue(result_0), alignment: _descriptor_12.alignment() };
        return { result: result_0, context: context, proofData: partialProofData, gasCost: context.gasCost };
      }
    };
    this.impureCircuits = {
      run: this.circuits.run,
      run_field: this.circuits.run_field
    };
    this.provableCircuits = {
      run: this.circuits.run,
      run_field: this.circuits.run_field
    };
  }
  initialState(...args_0) {
    if (args_0.length !== 2) {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 2 arguments (as invoked from Typescript), received ${args_0.length}`);
    }
    const constructorContext_0 = args_0[0];
    const initialSeen_0 = args_0[1];
    if (typeof(constructorContext_0) !== 'object') {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'constructorContext' in argument 1 (as invoked from Typescript) to be an object`);
    }
    if (!('initialZswapLocalState' in constructorContext_0)) {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'initialZswapLocalState' in argument 1 (as invoked from Typescript)`);
    }
    if (typeof(constructorContext_0.initialZswapLocalState) !== 'object') {
      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'initialZswapLocalState' in argument 1 (as invoked from Typescript) to be an object`);
    }
    if (!(typeof(initialSeen_0) === 'bigint' && initialSeen_0 >= 0 && initialSeen_0 <= __compactRuntime.MAX_FIELD)) {
      __compactRuntime.typeError('Contract state constructor',
                                 'argument 1 (argument 2 as invoked from Typescript)',
                                 'proof_candidate.compact line 8 char 1',
                                 'Field',
                                 initialSeen_0)
    }
    const state_0 = new __compactRuntime.ContractState();
    let stateValue_0 = __compactRuntime.StateValue.newArray();
    stateValue_0 = stateValue_0.arrayPush(__compactRuntime.StateValue.newNull());
    state_0.data = new __compactRuntime.ChargedState(stateValue_0);
    state_0.setOperation('run', new __compactRuntime.ContractOperation());
    state_0.setOperation('run_field', new __compactRuntime.ContractOperation());
    const context = __compactRuntime.createCircuitContext(__compactRuntime.dummyContractAddress(), constructorContext_0.initialZswapLocalState.coinPublicKey, state_0.data, constructorContext_0.initialPrivateState);
    const partialProofData = {
      input: { value: [], alignment: [] },
      output: undefined,
      publicTranscript: [],
      privateTranscriptOutputs: []
    };
    __compactRuntime.queryLedgerState(context,
                                      partialProofData,
                                      [
                                       { push: { storage: false,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_1.toValue(0n),
                                                                                              alignment: _descriptor_1.alignment() }).encode() } },
                                       { push: { storage: true,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_0.toValue(0n),
                                                                                              alignment: _descriptor_0.alignment() }).encode() } },
                                       { ins: { cached: false, n: 1 } }]);
    __compactRuntime.queryLedgerState(context,
                                      partialProofData,
                                      [
                                       { push: { storage: false,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_1.toValue(0n),
                                                                                              alignment: _descriptor_1.alignment() }).encode() } },
                                       { push: { storage: true,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_0.toValue(initialSeen_0),
                                                                                              alignment: _descriptor_0.alignment() }).encode() } },
                                       { ins: { cached: false, n: 1 } }]);
    state_0.data = new __compactRuntime.ChargedState(context.currentQueryContext.state.state);
    return {
      currentContractState: state_0,
      currentPrivateState: context.currentPrivateState,
      currentZswapLocalState: context.currentZswapLocalState
    }
  }
  _keep_0(input_0) { return input_0; }
  _flip_0(input_0) { return [input_0[1], input_0[0]]; }
  _run_0(context, partialProofData, input_0) {
    let tmp_0, tmp_1;
    return _descriptor_0.fromValue(__compactRuntime.queryLedgerState(context,
                                                                     partialProofData,
                                                                     [
                                                                      { dup: { n: 0 } },
                                                                      { idx: { cached: false,
                                                                               pushPath: false,
                                                                               path: [
                                                                                      { tag: 'value',
                                                                                        value: { value: _descriptor_1.toValue(0n),
                                                                                                 alignment: _descriptor_1.alignment() } }] } },
                                                                      { popeq: { cached: false,
                                                                                 result: undefined } }]).value)
           ===
           0n
           ?
           ((tmp_0 = 1n,
             __compactRuntime.queryLedgerState(context,
                                               partialProofData,
                                               [
                                                { push: { storage: false,
                                                          value: __compactRuntime.StateValue.newCell({ value: _descriptor_1.toValue(0n),
                                                                                                       alignment: _descriptor_1.alignment() }).encode() } },
                                                { push: { storage: true,
                                                          value: __compactRuntime.StateValue.newCell({ value: _descriptor_0.toValue(tmp_0),
                                                                                                       alignment: _descriptor_0.alignment() }).encode() } },
                                                { ins: { cached: false, n: 1 } }])),
            this._keep_0(input_0))
           :
           ((tmp_1 = 3n,
             __compactRuntime.queryLedgerState(context,
                                               partialProofData,
                                               [
                                                { push: { storage: false,
                                                          value: __compactRuntime.StateValue.newCell({ value: _descriptor_1.toValue(0n),
                                                                                                       alignment: _descriptor_1.alignment() }).encode() } },
                                                { push: { storage: true,
                                                          value: __compactRuntime.StateValue.newCell({ value: _descriptor_0.toValue(tmp_1),
                                                                                                       alignment: _descriptor_0.alignment() }).encode() } },
                                                { ins: { cached: false, n: 1 } }])),
            this._flip_0(input_0));
  }
  _run_field_0(context, partialProofData, input_0) {
    const tmp_0 = 2n;
    __compactRuntime.queryLedgerState(context,
                                      partialProofData,
                                      [
                                       { push: { storage: false,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_1.toValue(0n),
                                                                                              alignment: _descriptor_1.alignment() }).encode() } },
                                       { push: { storage: true,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_0.toValue(tmp_0),
                                                                                              alignment: _descriptor_0.alignment() }).encode() } },
                                       { ins: { cached: false, n: 1 } }]);
    const current_field_value_0 = this._keep_0(input_0);
    return [[[current_field_value_0[0][0][0], current_field_value_0[0][0][1]],
             current_field_value_0[0][1]],
            [[current_field_value_0[1][0][0], current_field_value_0[1][0][1]],
             current_field_value_0[1][1]]];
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
    get seen() {
      return _descriptor_0.fromValue(__compactRuntime.queryLedgerState(context,
                                                                       partialProofData,
                                                                       [
                                                                        { dup: { n: 0 } },
                                                                        { idx: { cached: false,
                                                                                 pushPath: false,
                                                                                 path: [
                                                                                        { tag: 'value',
                                                                                          value: { value: _descriptor_1.toValue(0n),
                                                                                                   alignment: _descriptor_1.alignment() } }] } },
                                                                        { popeq: { cached: false,
                                                                                   result: undefined } }]).value);
    }
  };
}
const _emptyContext = {
  currentQueryContext: new __compactRuntime.QueryContext(new __compactRuntime.ContractState().data, __compactRuntime.dummyContractAddress())
};
const _dummyContract = new Contract({ });
export const pureCircuits = {};
export const circuitSignatures = {
  __proto__: null,
  'run': {pure: false, provable: true, argumentTypes: [{tag: 'Vector', length: 2, type: {tag: 'Tuple', types: [{tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '255'}}, {tag: 'Uint', maxval: '65535'}]}}], resultType: {tag: 'Vector', length: 2, type: {tag: 'Tuple', types: [{tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '65535'}}, {tag: 'Uint', maxval: '4294967295'}]}}},
  'run_field': {pure: false, provable: true, argumentTypes: [{tag: 'Vector', length: 2, type: {tag: 'Tuple', types: [{tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '255'}}, {tag: 'Uint', maxval: '65535'}]}}], resultType: {tag: 'Vector', length: 2, type: {tag: 'Tuple', types: [{tag: 'Vector', length: 2, type: {tag: 'Field'}}, {tag: 'Field'}]}}},
};

export const declaredInterfaces = { __proto__: null };

export const contractReferenceLocations =
  { tag: 'publicLedgerArray', indices: { } };
//# sourceMappingURL=index.js.map
