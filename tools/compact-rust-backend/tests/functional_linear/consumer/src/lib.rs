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

// Qualification-only consumer. Actual renderer output is mandatory; no body fallback.
use std::cell::RefCell;
thread_local! { static EVENTS: RefCell<Vec<String>> = const { RefCell::new(Vec::new()) }; }
fn event(value: impl Into<String>) {
    EVENTS.with(|events| events.borrow_mut().push(value.into()));
}
#[cfg(test)]
fn reset() {
    EVENTS.with(|events| events.borrow_mut().clear());
}
#[cfg(test)]
fn events() -> Vec<String> {
    EVENTS.with(|events| events.borrow().clone())
}

// Only arithmetic is wrapped to observe producer calls. Types, Circuit, Executor,
// storage adapters, arithmetic results and errors remain the actual runtime's.
pub mod runtime {
    pub use actual_runtime::{BoundedUint, CompactError, functional};
    pub fn add_unsigned<const L: u128, const R: u128, const OUT: u128>(
        left: BoundedUint<L>,
        right: BoundedUint<R>,
    ) -> Result<BoundedUint<OUT>, CompactError> {
        super::event(format!("add:{}+{}", left.value(), right.value()));
        actual_runtime::add_unsigned::<L, R, OUT>(left, right)
    }
}
// Deliberate hard compilation failure unless the actual exporter has run.
include!(env!("LINEAR_PROBE_BODIES"));

#[cfg(test)]
use runtime::functional::{CellRead, CellWrite, Executor};
#[cfg(test)]
use runtime::{BoundedUint, CompactError};
#[cfg(test)]
type U8 = BoundedUint<255>;
#[cfg(test)]
#[derive(Clone, Copy, Debug)]
enum Mode {
    Legacy,
    Flat,
}
#[cfg(test)]
fn run<E: Executor + CellRead<U8> + CellWrite<U8>>(
    mode: Mode,
    executor: E,
    delta: U8,
) -> Result<E::Outcome<()>, CompactError> {
    match mode {
        Mode::Legacy => run_legacy(executor, delta),
        Mode::Flat => run_flat(executor, delta),
    }
}
#[cfg(test)]
fn ingress(value: u128) -> U8 {
    event("ingress");
    U8::new(value).unwrap()
}
#[cfg(test)]
mod adapters;
#[cfg(test)]
mod journal;
