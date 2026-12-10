#![allow(dead_code)]

use compact_contract_recorded_tuple13_result as generated;
use midnight_compact_runtime as runtime;

type Output = (
    runtime::Field, runtime::Field, runtime::Field, runtime::Field,
    runtime::Field, runtime::Field, runtime::Field, runtime::Field,
    runtime::Field, runtime::Field, runtime::Field, runtime::Field,
    runtime::OpaqueString,
);

fn plain<Private>(
    context: runtime::context::CircuitContext<Private>,
) -> Result<runtime::context::CircuitResult<Private, Output>, runtime::CompactError> {
    generated::ledger_contract::read(context)
}

fn recorded<Private>(
    context: runtime::context::CircuitContext<Private>,
) -> Result<runtime::recording::RecordedCircuitResult<Private, Output>, runtime::CompactError> {
    generated::ledger_contract::recorded::read(context)
}

fn wrapper<Private, W>(
    contract: &generated::ledger_contract::Contract<W>,
    context: runtime::context::CircuitContext<Private>,
) -> Result<runtime::context::CircuitResult<Private, Output>, runtime::CompactError> {
    contract.read(context)
}
