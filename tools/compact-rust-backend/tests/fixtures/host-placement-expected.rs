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

// café: crate::path is documentation, not a reference.
/* crate::a /* crate::b */ crate::c */
#[doc = "crate::types::Ledger"]
#[cfg_attr(any(), path = "assets/crate::module.rs")]
pub(crate) mod example {
    use crate::nested /* keep this UTF-8 comment: λ */ ::types::Ledger;
    pub const BYTES: [u8; 7] = *b"crate::";
    pub const RAW_BYTES: [u8; 7] = *br##"crate::"##;
    pub const TEXT: &str = "escaped \\\" crate:: stays";
    pub const RAW_TEXT: &str = r###"raw " crate:: /* not comment */"###;
    pub const C_TEXT: &core::ffi::CStr = c"crate::";
    pub const RAW_C_TEXT: &core::ffi::CStr = cr##"crate::"##;
    suffixes! { "data"crate:: br#"raw"#crate:: 'x'crate:: }
    pub const FILE: &str = include_str!("assets/crate::note.txt");
    pub const CHARACTER: char = 'c';
    pub fn borrow<'a>(value: &'a crate::nested::types::Ledger) -> &'a crate::nested::types::Ledger { value }
    opaque! { (crate::nested::types::Ledger) [crate::nested::runtime::Field] { b"crate::" } }
    macro_rules! boundary { ($value:path) => { $crate::existing($value); crate::nested::types::Ledger }; }
    fn boundaries() { mycrate::value(); r#crate_name::value(); crate_suffix::value(); écrate::value(); craté::value(); }
}

// Opaque macro input is a token stream; doc comments are attributes, not trivia.
opaque_docs! {
    crate /// outer UTF-8 λ crate::payload
    ::Thing;
    crate //! inner UTF-8 café crate::payload
    ::Thing;
    crate /** outer "crate::payload" /* nested */ */ ::Thing;
    crate /*! inner "crate::payload" */ ::Thing;
    $ /** doc barrier */ crate::nested::Thing;
    $ /* ordinary adjacency */ crate::Thing;
    $crate /** doc barrier */ ::Thing;
    crate::nested:: /** doc after root separator */ Thing;
}
opaque_ordinary_comments! {
    crate::nested // ordinary crate::payload
    ::Thing;
    crate::nested //// ordinary exception crate::payload
    ::Thing;
    crate::nested ///// ordinary exception crate::payload
    ::Thing;
    crate::nested /**/ ::Thing;
    crate::nested /***/ ::Thing;
    crate::nested /****/ ::Thing;
    crate::nested /* outer ordinary /** nested doc-like */ remains ordinary */ ::Thing;
}

opaque_unicode_whitespace! {
    crate::nested::Thing; // U+0085
    crate::nested ::Thing; // U+00A0
    crate::nested ::Thing; // U+1680
    crate::nested ::Thing; // U+2000
    crate::nested ::Thing; // U+2001
    crate::nested ::Thing; // U+2002
    crate::nested ::Thing; // U+2003
    crate::nested ::Thing; // U+2004
    crate::nested ::Thing; // U+2005
    crate::nested ::Thing; // U+2006
    crate::nested ::Thing; // U+2007
    crate::nested ::Thing; // U+2008
    crate::nested ::Thing; // U+2009
    crate::nested ::Thing; // U+200A
    crate::nested‎::Thing; // U+200E
    crate::nested‏::Thing; // U+200F
    crate::nested ::Thing; // U+2028
    crate::nested ::Thing; // U+2029
    crate::nested ::Thing; // U+202F
    crate::nested ::Thing; // U+205F
    crate::nested　::Thing; // U+3000
}
