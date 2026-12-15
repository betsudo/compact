import * as __compactRuntime from '@midnight-ntwrk/compact-runtime';
__compactRuntime.checkRuntimeVersion('0.18.0');

const _descriptor_0 = __compactRuntime.CompactTypeBoolean;

const _descriptor_1 = new __compactRuntime.CompactTypeUnsignedInteger(65535n, 2);

const _descriptor_2 = new __compactRuntime.CompactTypeVector(2, _descriptor_1);

const _descriptor_3 = new __compactRuntime.CompactTypeUnsignedInteger(4294967295n, 4);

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

const _descriptor_6 = new __compactRuntime.CompactTypeUnsignedInteger(255n, 1);

const _descriptor_7 = new __compactRuntime.CompactTypeVector(2, _descriptor_6);

class _tuple_1 {
  alignment() {
    return _descriptor_7.alignment().concat(_descriptor_1.alignment());
  }
  fromValue(value_0) {
    return [
      _descriptor_7.fromValue(value_0),
      _descriptor_1.fromValue(value_0)
    ]
  }
  toValue(value_0) {
    return _descriptor_7.toValue(value_0[0]).concat(_descriptor_1.toValue(value_0[1]));
  }
}

const _descriptor_8 = new _tuple_1();

const _descriptor_9 = new __compactRuntime.CompactTypeVector(2, _descriptor_8);

const _descriptor_10 = __compactRuntime.CompactTypeField;

const _descriptor_11 = new __compactRuntime.CompactTypeUnsignedInteger(18446744073709551615n, 8);

const _descriptor_12 = new __compactRuntime.CompactTypeBytes(32);

class _Either_0 {
  alignment() {
    return _descriptor_0.alignment().concat(_descriptor_12.alignment().concat(_descriptor_12.alignment()));
  }
  fromValue(value_0) {
    return {
      is_left: _descriptor_0.fromValue(value_0),
      left: _descriptor_12.fromValue(value_0),
      right: _descriptor_12.fromValue(value_0)
    }
  }
  toValue(value_0) {
    return _descriptor_0.toValue(value_0.is_left).concat(_descriptor_12.toValue(value_0.left).concat(_descriptor_12.toValue(value_0.right)));
  }
}

const _descriptor_13 = new _Either_0();

const _descriptor_14 = new __compactRuntime.CompactTypeUnsignedInteger(340282366920938463463374607431768211455n, 16);

class _ContractAddress_0 {
  alignment() {
    return _descriptor_12.alignment();
  }
  fromValue(value_0) {
    return {
      bytes: _descriptor_12.fromValue(value_0)
    }
  }
  toValue(value_0) {
    return _descriptor_12.toValue(value_0.bytes);
  }
}

const _descriptor_15 = new _ContractAddress_0();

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
        if (args_1.length !== 3) {
          throw new __compactRuntime.CompactError(`run: expected 3 arguments (as invoked from Typescript), received ${args_1.length}`);
        }
        const contextOrig_0 = args_1[0];
        const ok_0 = args_1[1];
        const input_0 = args_1[2];
        if (!(typeof(contextOrig_0) === 'object' && contextOrig_0.currentQueryContext != undefined)) {
          __compactRuntime.typeError('run',
                                     'argument 1 (as invoked from Typescript)',
                                     'checked_helper.compact line 13 char 1',
                                     'CircuitContext',
                                     contextOrig_0)
        }
        if (!(typeof(ok_0) === 'boolean')) {
          __compactRuntime.typeError('run',
                                     'argument 1 (argument 2 as invoked from Typescript)',
                                     'checked_helper.compact line 13 char 1',
                                     'Boolean',
                                     ok_0)
        }
        if (!(Array.isArray(input_0) && input_0.length === 2 && input_0.every((t) => Array.isArray(t) && t.length === 2  && Array.isArray(t[0]) && t[0].length === 2 && t[0].every((t) => typeof(t) === 'bigint' && t >= 0n && t <= 65535n) && typeof(t[1]) === 'bigint' && t[1] >= 0n && t[1] <= 4294967295n))) {
          __compactRuntime.typeError('run',
                                     'argument 2 (argument 3 as invoked from Typescript)',
                                     'checked_helper.compact line 13 char 1',
                                     'Vector<2, [Vector<2, Uint<0..65536>>, Uint<0..4294967296>]>',
                                     input_0)
        }
        const context = { ...contextOrig_0, gasCost: __compactRuntime.emptyRunningCost() };
        const partialProofData = {
          input: {
            value: _descriptor_0.toValue(ok_0).concat(_descriptor_5.toValue(input_0)),
            alignment: _descriptor_0.alignment().concat(_descriptor_5.alignment())
          },
          output: undefined,
          publicTranscript: [],
          privateTranscriptOutputs: []
        };
        const result_0 = this._run_0(context, partialProofData, ok_0, input_0);
        partialProofData.output = { value: _descriptor_5.toValue(result_0), alignment: _descriptor_5.alignment() };
        return { result: result_0, context: context, proofData: partialProofData, gasCost: context.gasCost };
      }
    };
    this.impureCircuits = { run: this.circuits.run };
    this.provableCircuits = { run: this.circuits.run };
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
    stateValue_0 = stateValue_0.arrayPush(__compactRuntime.StateValue.newNull());
    state_0.data = new __compactRuntime.ChargedState(stateValue_0);
    state_0.setOperation('run', new __compactRuntime.ContractOperation());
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
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_6.toValue(0n),
                                                                                              alignment: _descriptor_6.alignment() }).encode() } },
                                       { push: { storage: true,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_10.toValue(0n),
                                                                                              alignment: _descriptor_10.alignment() }).encode() } },
                                       { ins: { cached: false, n: 1 } }]);
    state_0.data = new __compactRuntime.ChargedState(context.currentQueryContext.state.state);
    return {
      currentContractState: state_0,
      currentPrivateState: context.currentPrivateState,
      currentZswapLocalState: context.currentZswapLocalState
    }
  }
  _checked_0(ok_0, input_0) {
    __compactRuntime.assert(ok_0, 'helper denied');
    return [[[((t1) => {
                if (t1 > 255n) {
                  throw new __compactRuntime.CompactError('checked_helper.compact line 9 char 7: cast from Field or Uint value to smaller Uint value failed: ' + t1 + ' is greater than 255');
                }
                return t1;
              })(input_0[1][0][0]),
              ((t1) => {
                if (t1 > 255n) {
                  throw new __compactRuntime.CompactError('checked_helper.compact line 9 char 34: cast from Field or Uint value to smaller Uint value failed: ' + t1 + ' is greater than 255');
                }
                return t1;
              })(input_0[1][0][1])],
             ((t1) => {
               if (t1 > 65535n) {
                 throw new __compactRuntime.CompactError('checked_helper.compact line 9 char 62: cast from Field or Uint value to smaller Uint value failed: ' + t1 + ' is greater than 65535');
               }
               return t1;
             })(input_0[1][1])],
            [[((t1) => {
                if (t1 > 255n) {
                  throw new __compactRuntime.CompactError('checked_helper.compact line 10 char 7: cast from Field or Uint value to smaller Uint value failed: ' + t1 + ' is greater than 255');
                }
                return t1;
              })(input_0[0][0][0]),
              ((t1) => {
                if (t1 > 255n) {
                  throw new __compactRuntime.CompactError('checked_helper.compact line 10 char 34: cast from Field or Uint value to smaller Uint value failed: ' + t1 + ' is greater than 255');
                }
                return t1;
              })(input_0[0][0][1])],
             ((t1) => {
               if (t1 > 65535n) {
                 throw new __compactRuntime.CompactError('checked_helper.compact line 10 char 62: cast from Field or Uint value to smaller Uint value failed: ' + t1 + ' is greater than 65535');
               }
               return t1;
             })(input_0[0][1])]];
  }
  _run_0(context, partialProofData, ok_0, input_0) {
    const tmp_0 = 1n;
    __compactRuntime.queryLedgerState(context,
                                      partialProofData,
                                      [
                                       { push: { storage: false,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_6.toValue(0n),
                                                                                              alignment: _descriptor_6.alignment() }).encode() } },
                                       { push: { storage: true,
                                                 value: __compactRuntime.StateValue.newCell({ value: _descriptor_10.toValue(tmp_0),
                                                                                              alignment: _descriptor_10.alignment() }).encode() } },
                                       { ins: { cached: false, n: 1 } }]);
    const wide_0 = this._checked_0(ok_0, input_0); return wide_0;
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
      return _descriptor_10.fromValue(__compactRuntime.queryLedgerState(context,
                                                                        partialProofData,
                                                                        [
                                                                         { dup: { n: 0 } },
                                                                         { idx: { cached: false,
                                                                                  pushPath: false,
                                                                                  path: [
                                                                                         { tag: 'value',
                                                                                           value: { value: _descriptor_6.toValue(0n),
                                                                                                    alignment: _descriptor_6.alignment() } }] } },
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
  'run': {pure: false, provable: true, argumentTypes: [{tag: 'Boolean'}, {tag: 'Vector', length: 2, type: {tag: 'Tuple', types: [{tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '65535'}}, {tag: 'Uint', maxval: '4294967295'}]}}], resultType: {tag: 'Vector', length: 2, type: {tag: 'Tuple', types: [{tag: 'Vector', length: 2, type: {tag: 'Uint', maxval: '65535'}}, {tag: 'Uint', maxval: '4294967295'}]}}},
};

export const declaredInterfaces = { __proto__: null };

export const contractReferenceLocations =
  { tag: 'publicLedgerArray', indices: { } };
//# sourceMappingURL=index.js.map
