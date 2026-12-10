// This file is part of Compact.
// Copyright (C) 2026 Midnight Foundation
// SPDX-License-Identifier: Apache-2.0
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//  	http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
// Copyright (C) 2026 contributors to Minokawa Compact

// Actual full Program output is mandatory; no body or metadata fallback.
// Backend-only checked canary; no Compact frontend/source issuance claim.
pub use actual_runtime as runtime;
use runtime::{Field, functional::Executor};
use std::{cell::Cell, rc::Rc};
include!(env!("FUNCTIONAL_INGRESS_MODULE"));

fn request(reverse: bool) -> functional::functional_names::Program {
    let mut values: [Field; 12] = core::array::from_fn(|i| Field::from((i + 1) as u64));
    if reverse {
        values.reverse();
    }
    functional::functional_names::Program::new(
        values[0], values[1], values[2], values[3], values[4], values[5], values[6], values[7],
        values[8], values[9], values[10], values[11],
    )
}

// Neither Copy nor Clone; the actual generated run consumes this owner.
struct FinishProbe {
    finishes: Rc<Cell<usize>>,
    drops: Rc<Cell<usize>>,
    token: Box<u64>,
}
impl Executor for FinishProbe {
    type Outcome<T> = (Self, T);
    fn finish<T>(self, result: T) -> Self::Outcome<T> {
        self.finishes.set(self.finishes.get() + 1);
        (self, result)
    }
}
impl Drop for FinishProbe {
    fn drop(&mut self) {
        assert_eq!(*self.token, 73);
        self.drops.set(self.drops.get() + 1);
    }
}

#[test]
fn actual_program_new_and_run_preserve_source_key_order_and_finish_once() {
    for (reverse, expected) in [(false, 0xCBA987654321_u64), (true, 0x123456789ABC_u64)] {
        let finishes = Rc::new(Cell::new(0));
        let drops = Rc::new(Cell::new(0));
        let executor = FinishProbe {
            finishes: finishes.clone(),
            drops: drops.clone(),
            token: Box::new(73),
        };
        let program = request(reverse);
        assert_eq!(finishes.get(), 0);
        assert_eq!(drops.get(), 0);
        let (executor, result) = program.run(executor).unwrap();
        assert_eq!(result, Field::from(expected));
        assert_eq!(finishes.get(), 1);
        assert_eq!(drops.get(), 0);
        assert_eq!(*executor.token, 73);
        drop(executor);
        assert_eq!(drops.get(), 1);
    }
}

fn context() -> runtime::context::CircuitContext<u64> {
    runtime::context::ConstructorResult::new(
        runtime::context::ConstructorContext::new(73_u64),
        runtime::ledger::contract_state(vec![]),
    )
    .into_circuit_context(Default::default())
}

#[test]
fn actual_program_native_and_recorded_adapters_keep_the_same_scalar_request() {
    let expected = Field::from(0xCBA987654321_u64);
    let native = request(false).execute_native(context()).unwrap();
    let recorded = request(false).execute_recorded(context()).unwrap();
    assert_eq!(native.result, expected);
    assert_eq!(recorded.execution.result, expected);
    assert_eq!(native.context.private_state, 73);
    assert_eq!(recorded.execution.context.private_state, 73);
    assert_eq!(native.gas_cost, runtime::context::RunningCost::ZERO);
    assert_eq!(recorded.execution.gas_cost, native.gas_cost);
    assert!(native.private_transcript_outputs.is_empty());
    assert!(recorded.execution.private_transcript_outputs.is_empty());
    assert!(recorded.public.verify_ops().is_empty());
    // A pure no-effect program has no replay/proof/funded qualification here.
}
