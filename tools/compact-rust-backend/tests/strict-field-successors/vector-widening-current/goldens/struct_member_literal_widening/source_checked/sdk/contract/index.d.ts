import type * as __compactRuntime from '@midnight-ntwrk/compact-runtime';

export type Input = { left: bigint; right: bigint };

export type Witnesses<PS> = {
}

export type ImpureCircuits<PS> = {
}

export type ProvableCircuits<PS> = {
}

export type PureCircuits = {
  value(first_0: boolean, second_0: boolean, input_0: Input, other_0: Input): bigint[];
}

export type Circuits<PS> = {
  value(context: __compactRuntime.CircuitContext<PS>,
        first_0: boolean,
        second_0: boolean,
        input_0: Input,
        other_0: Input): __compactRuntime.CircuitResults<PS, bigint[]>;
}

export type Ledger = {
}

export type ContractReferenceLocations = any;

export declare const contractReferenceLocations : ContractReferenceLocations;

export declare class Contract<PS = any, W extends Witnesses<PS> = Witnesses<PS>> {
  witnesses: W;
  circuits: Circuits<PS>;
  impureCircuits: ImpureCircuits<PS>;
  provableCircuits: ProvableCircuits<PS>;
  constructor(witnesses: W);
  initialState(context: __compactRuntime.ConstructorContext<PS>): __compactRuntime.ConstructorResult<PS>;
}

export declare function ledger(state: __compactRuntime.StateValue | __compactRuntime.ChargedState): Ledger;
export declare const pureCircuits: PureCircuits;
export declare const circuitSignatures: __compactRuntime.CircuitSignatures;
export declare const declaredInterfaces: __compactRuntime.DeclaredInterfaces;
