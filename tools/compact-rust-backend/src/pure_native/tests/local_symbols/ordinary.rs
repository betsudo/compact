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
use super::*;

#[test]
fn ordinary_names_same_key_shadows_and_unit_views_match_frozen_output() {
    for source in [
        lexical(vec![binding("x", Type::Field, field("1"))], reference("x")),
        lexical(
            vec![binding("x_0", Type::Field, field("1"))],
            reference("x_0"),
        ),
        lexical(
            vec![
                binding("x", Type::Field, field("1")),
                binding("x", Type::Field, reference("x")),
            ],
            reference("x"),
        ),
        lexical(
            vec![binding("flag", Type::Boolean, boolean(true))],
            assertion(reference("flag")),
        ),
    ] {
        byte_literal_presentation::assert_matches_old(
            &observe(&source, &HashMap::new(), &HashMap::new()),
            &old_oracle::observe(&source, &HashMap::new(), &HashMap::new()),
            &format!("{source:?}"),
        );
    }
    let outer = Type::Boolean;
    let parameters = HashMap::from([("x", (&outer, syn::parse_quote!(outer)))]);
    let source = Expr::Tuple {
        elements: vec![
            lexical(vec![binding("x", Type::Field, field("1"))], reference("x")),
            reference("x"),
        ],
    };
    byte_literal_presentation::assert_matches_old(
        &observe(&source, &parameters, &HashMap::new()),
        &old_oracle::observe(&source, &parameters, &HashMap::new()),
        &format!("{source:?}"),
    );
}
