import type * as __compactRuntime from '@midnight-ntwrk/compact-runtime';

export type Witnesses<PS> = {
}

export type ImpureCircuits<PS> = {
  run(context: __compactRuntime.CircuitContext<PS>, input_0: [bigint, bigint][]): __compactRuntime.CircuitResults<PS, [bigint,
                                                                                                                       bigint][]>;
  run_field(context: __compactRuntime.CircuitContext<PS>,
            input_0: [bigint, bigint][]): __compactRuntime.CircuitResults<PS, [bigint,
                                                                               bigint][]>;
}

export type ProvableCircuits<PS> = {
  run(context: __compactRuntime.CircuitContext<PS>, input_0: [bigint, bigint][]): __compactRuntime.CircuitResults<PS, [bigint,
                                                                                                                       bigint][]>;
  run_field(context: __compactRuntime.CircuitContext<PS>,
            input_0: [bigint, bigint][]): __compactRuntime.CircuitResults<PS, [bigint,
                                                                               bigint][]>;
}

export type PureCircuits = {
}

export type Circuits<PS> = {
  run(context: __compactRuntime.CircuitContext<PS>, input_0: [bigint, bigint][]): __compactRuntime.CircuitResults<PS, [bigint,
                                                                                                                       bigint][]>;
  run_field(context: __compactRuntime.CircuitContext<PS>,
            input_0: [bigint, bigint][]): __compactRuntime.CircuitResults<PS, [bigint,
                                                                               bigint][]>;
}

export type Ledger = {
  readonly seen: bigint;
}

export type ContractReferenceLocations = any;

export declare const contractReferenceLocations : ContractReferenceLocations;

export declare class Contract<PS = any, W extends Witnesses<PS> = Witnesses<PS>> {
  witnesses: W;
  circuits: Circuits<PS>;
  impureCircuits: ImpureCircuits<PS>;
  provableCircuits: ProvableCircuits<PS>;
  constructor(witnesses: W);
  initialState(context: __compactRuntime.ConstructorContext<PS>,
               initialSeen_0: bigint): __compactRuntime.ConstructorResult<PS>;
}

export declare function ledger(state: __compactRuntime.StateValue | __compactRuntime.ChargedState): Ledger;
export declare const pureCircuits: PureCircuits;
export declare const circuitSignatures: __compactRuntime.CircuitSignatures;
export declare const declaredInterfaces: __compactRuntime.DeclaredInterfaces;
