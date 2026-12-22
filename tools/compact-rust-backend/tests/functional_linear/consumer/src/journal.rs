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

use super::*;
use runtime::functional::Cell;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Case {
    Success,
    ReadRefusal,
    InnerBound,
    OuterBound,
    WriteRefusal,
}
impl Case {
    pub(super) const ALL: [Self; 5] = [
        Self::Success,
        Self::ReadRefusal,
        Self::InnerBound,
        Self::OuterBound,
        Self::WriteRefusal,
    ];
    pub(super) fn initial(self) -> u128 {
        if self == Self::OuterBound { 255 } else { 3 }
    }
    pub(super) fn delta(self) -> u128 {
        match self {
            Self::InnerBound => 255,
            Self::OuterBound => 0,
            _ => 2,
        }
    }
    pub(super) fn prefix(self) -> Vec<String> {
        let values: &[&str] = match self {
            Self::Success => &["ingress", "read", "add:2+1", "add:3+3", "write:6", "finish"],
            Self::ReadRefusal => &["ingress", "read", "drop"],
            Self::InnerBound => &["ingress", "read", "add:255+1", "drop"],
            Self::OuterBound => &["ingress", "read", "add:0+1", "add:255+1", "drop"],
            Self::WriteRefusal => &["ingress", "read", "add:2+1", "add:3+3", "write:6", "drop"],
        };
        values.iter().map(|value| (*value).to_owned()).collect()
    }
}

// Deliberately neither Copy nor Clone. Its Drop is the executor ownership probe.
struct JournalExecutor {
    value: U8,
    case: Case,
    private: Box<u64>,
}
impl Drop for JournalExecutor {
    fn drop(&mut self) {
        assert_eq!(*self.private, 73);
        event("drop");
    }
}
struct Outcome<T> {
    owner: JournalExecutor,
    value: T,
}
impl Executor for JournalExecutor {
    // Retain the whole executor in Outcome: finish must not trigger early Drop.
    type Outcome<T> = Outcome<T>;
    fn finish<T>(self, value: T) -> Self::Outcome<T> {
        event("finish");
        Outcome { owner: self, value }
    }
}
impl CellRead<U8> for JournalExecutor {
    fn read(self, cell: Cell<U8>) -> Result<(Self, U8), CompactError> {
        assert_eq!(cell.id().index(), 0);
        event("read");
        if self.case == Case::ReadRefusal {
            return Err(CompactError::InvalidLedgerCell(
                "journal read refusal".into(),
            ));
        }
        let value = self.value;
        Ok((self, value))
    }
}
impl CellWrite<U8> for JournalExecutor {
    fn write(mut self, cell: Cell<U8>, value: U8) -> Result<Self, CompactError> {
        assert_eq!(cell.id().index(), 0);
        event(format!("write:{}", value.value()));
        if self.case == Case::WriteRefusal {
            return Err(CompactError::InvalidLedgerCell(
                "journal write refusal".into(),
            ));
        }
        self.value = value;
        Ok(self)
    }
}

#[test]
fn actual_legacy_and_flat_bodies_preserve_ingress_operands_and_drop_boundaries() {
    for case in Case::ALL {
        let mut previous = None;
        for mode in [Mode::Legacy, Mode::Flat] {
            reset();
            let executor = JournalExecutor {
                value: U8::new(case.initial()).unwrap(),
                case,
                private: Box::new(73),
            };
            // Source ingress is eager and runs once even if the first read fails.
            let result = run(mode, executor, ingress(case.delta()));
            if case == Case::Success {
                let output = result.ok().expect("successful canary");
                assert_eq!(output.value, ());
                assert_eq!(output.owner.value.value(), 6);
                assert_eq!(*output.owner.private, 73);
                assert_eq!(events(), case.prefix(), "{case:?} {mode:?}");
                // No destructor at finish; ownership survives until Outcome drop.
                drop(output);
                let mut expected = case.prefix();
                expected.push("drop".into());
                assert_eq!(events(), expected);
            } else {
                let error = result.err().expect("terminal failure has no Outcome");
                let expected = match case {
                    Case::ReadRefusal => {
                        CompactError::InvalidLedgerCell("journal read refusal".into())
                    }
                    Case::WriteRefusal => {
                        CompactError::InvalidLedgerCell("journal write refusal".into())
                    }
                    Case::InnerBound | Case::OuterBound => CompactError::UnsignedOutOfRange {
                        value: 256,
                        max: 255,
                    },
                    Case::Success => unreachable!(),
                };
                assert_eq!(error, expected);
                assert_eq!(events(), case.prefix(), "{case:?} {mode:?}");
            }
            let current = events();
            assert_eq!(
                current
                    .iter()
                    .filter(|value| value.as_str() == "drop")
                    .count(),
                1
            );
            assert_eq!(
                current
                    .iter()
                    .filter(|value| value.as_str() == "finish")
                    .count(),
                usize::from(case == Case::Success)
            );
            if let Some(previous) = &previous {
                assert_eq!(&current, previous);
            }
            previous = Some(current);
        }
    }
}
