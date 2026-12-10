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

use super::shorten;
use quote::{ToTokens, quote};

fn file(items: proc_macro2::TokenStream) -> syn::File {
    syn::parse2(quote! {
        pub use midnight_compact_runtime as runtime;
        #items
    })
    .unwrap()
}

fn print(file: &syn::File) -> String {
    prettyplease::unparse(file)
}

fn apply(items: proc_macro2::TokenStream) -> String {
    let mut syntax = file(items);
    shorten(&mut syntax);
    print(&syntax)
}

#[test]
fn repeated_types_are_imported_without_rewriting_expression_paths_or_metadata() {
    let current = apply(quote! {
        pub mod pure_circuits {
            use midnight_compact_runtime as runtime;
            #[allow(clippy::type_complexity, reason = "declared Compact carrier")]
            pub fn identity(
                value: runtime::FixedVector<runtime::Field, 2>,
                row: crate::types::Row,
            ) -> (runtime::FixedVector<runtime::Field, 2>, crate::types::Row) {
                let _: runtime::Field = runtime::Field::from(1u64);
                (value, row)
            }
        }
    });
    assert!(current.contains("use self::runtime::Field;"));
    assert!(current.contains("use self::runtime::FixedVector;"));
    assert!(current.contains("use crate::types::Row;"));
    assert!(current.contains("value: FixedVector<Field, 2>"));
    assert!(current.contains("row: Row"));
    assert!(current.contains("let _: Field = runtime::Field::from(1u64);"));
    assert!(current.contains("clippy::type_complexity"));
    assert!(current.contains("reason = \"declared Compact carrier\""));
}

#[test]
fn one_use_and_unrecognized_runtime_types_keep_their_qualified_spelling() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn one(value: runtime::FixedBytes<32>) -> runtime::FutureType { todo!() }
            fn two(value: runtime::FutureType) {}
        }
    });
    assert!(!current.contains("use self::runtime::FixedBytes;"));
    assert!(!current.contains("use self::runtime::FutureType;"));
    assert!(current.contains("value: runtime::FixedBytes<32>"));
    assert!(current.contains("value: runtime::FutureType"));
}

#[test]
fn declarations_bindings_generics_imports_and_associated_names_block_imports() {
    for occupied in [
        quote!(
            fn Field() {}
        ),
        quote!(
            struct Field;
        ),
        quote!(
            enum Field {
                Value,
            }
        ),
        quote!(
            type Field = u64;
        ),
        quote!(
            const Field: u64 = 0;
        ),
        quote!(
            static Field: u64 = 0;
        ),
        quote!(
            trait Field {}
        ),
        quote!(
            mod Field {}
        ),
        quote!(
            use elsewhere::Field;
        ),
        quote!(
            use elsewhere::Item as Field;
        ),
        quote!(
            use elsewhere::Field::{self};
        ),
        quote!(
            fn binding() {
                let Field = 1u64;
            }
        ),
        quote!(
            fn raw_binding() {
                let r#Field = 1u64;
            }
        ),
        quote!(
            fn generic<Field>() {}
        ),
        quote!(
            fn generic_const<const Field: usize>() {}
        ),
        quote!(struct Owner; impl Owner { type Field = u64; }),
        quote!(
            trait Owner {
                type Field;
            }
        ),
        quote!(
            enum Owner {
                Field,
            }
        ),
        quote!(
            extern "C" {
                type Field;
            }
        ),
    ] {
        let current = apply(quote! {
            mod api {
                use midnight_compact_runtime as runtime;
                #occupied
                fn identity(value: runtime::Field) -> runtime::Field { value }
            }
        });
        assert!(!current.contains("use self::runtime::Field;"), "{current}");
        assert!(current.contains("value: runtime::Field"), "{current}");
    }
}

#[test]
fn existing_unqualified_references_are_not_captured_by_a_new_import() {
    for existing in [
        quote!(
            fn inherited_type(value: Field) {}
        ),
        quote!(
            fn inherited_value() {
                inherited(Field);
            }
        ),
        quote!(
            fn trait_argument<T: inherited::Trait<Field>>() {}
        ),
        quote!(
            fn call_argument() {
                inherited::<Field>();
            }
        ),
        quote!(
            fn inherited_constructor() {
                Field::default();
            }
        ),
        quote!(
            type InheritedAssociated = Field::Associated;
        ),
        quote!(
            fn qualified_bound<T: Field::Trait>() {}
        ),
        quote!(
            fn inherited_struct() {
                consume(Field { value: 1 });
            }
        ),
        quote!(
            use Field::Associated as Another;
        ),
    ] {
        let current = apply(quote! {
            mod api {
                use midnight_compact_runtime as runtime;
                #existing
                fn identity(value: runtime::Field) -> runtime::Field { value }
            }
        });
        assert!(!current.contains("use self::runtime::Field;"), "{current}");
    }
}

#[test]
fn distinct_origins_with_the_same_leaf_both_keep_full_paths() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn identity(
                field: runtime::Field,
                user: crate::types::Field,
            ) -> (runtime::Field, crate::types::Field) { (field, user) }
        }
    });
    assert!(!current.contains("use self::runtime::Field;"));
    assert!(!current.contains("use crate::types::Field;"));
    assert!(current.contains("field: runtime::Field"));
    assert!(current.contains("user: crate::types::Field"));
}

#[test]
fn matching_runtime_aliases_share_an_origin_and_qualified_modules_need_no_alias() {
    let current = apply(quote! {
        mod aliased {
            use midnight_compact_runtime as runtime;
            fn identity(value: runtime::Field) -> crate::runtime::Field { value }
        }
        mod qualified {
            fn identity(value: crate::runtime::Field) -> crate::runtime::Field { value }
        }
        mod unrelated {
            fn identity(value: runtime::Field) -> runtime::Field { value }
        }
    });
    assert_eq!(current.matches("use self::runtime::Field;").count(), 1);
    assert_eq!(current.matches("use crate::runtime::Field;").count(), 1);
    assert!(
        current
            .contains("mod unrelated {\n    fn identity(value: runtime::Field) -> runtime::Field")
    );
}

#[test]
fn qualified_runtime_requires_the_existing_root_facade_binding() {
    let mut syntax: syn::File = syn::parse_quote! {
        mod api {
            fn identity(value: crate::runtime::Field) -> crate::runtime::Field { value }
        }
    };
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn source_declarations_and_macro_syntax_stay_exactly_qualified() {
    let mut syntax = file(quote! {
        pub mod types {
            #[derive(::midnight_compact_runtime::CompactMerklePath)]
            pub struct Path {
                leaf: ::midnight_compact_runtime::Field,
                path: ::midnight_compact_runtime::FixedVector<crate::types::Entry, 4>,
            }
            type Another = ::midnight_compact_runtime::Field;
            mod nested {
                use midnight_compact_runtime as runtime;
                fn identity(value: runtime::Field) -> runtime::Field { value }
            }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn unknown_expansion_or_glob_keeps_the_whole_parent_subtree_qualified() {
    for unknown in [
        quote!(make_items!();),
        quote!(
            #[custom_attribute]
            fn supplied() {}
        ),
        quote!(
            #[derive(Custom)]
            struct Supplied;
        ),
        quote!(
            use inherited::*;
        ),
        quote!(
            fn supplied() {
                custom_expression!();
            }
        ),
        quote!(
            #[cfg_attr(feature = "custom", custom_attribute)]
            fn supplied() {}
        ),
    ] {
        let mut syntax = file(quote! {
            mod parent {
                use midnight_compact_runtime as runtime;
                #unknown
                fn identity(value: runtime::Field) -> runtime::Field { value }
                mod child {
                    use midnight_compact_runtime as runtime;
                    fn identity(value: runtime::Field) -> runtime::Field { value }
                }
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn unknown_module_and_file_attributes_preserve_the_whole_affected_tree() {
    for mut syntax in [
        file(quote! {
            #[custom_attribute]
            mod api {
                use midnight_compact_runtime as runtime;
                fn identity(value: runtime::Field) -> runtime::Field { value }
                mod nested {
                    use midnight_compact_runtime as runtime;
                    fn identity(value: runtime::Field) -> runtime::Field { value }
                }
            }
        }),
        syn::parse_quote! {
            #![custom_attribute]
            pub use midnight_compact_runtime as runtime;
            mod api {
                use midnight_compact_runtime as runtime;
                fn identity(value: runtime::Field) -> runtime::Field { value }
            }
        },
    ] {
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn conditional_items_keep_full_paths_and_do_not_create_unconditional_imports() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn identity(value: runtime::Field) -> runtime::Field { value }
            #[cfg(feature = "optional")]
            fn optional(value: runtime::OpaqueString) -> runtime::OpaqueString { value }
            #[cfg(feature = "optional")]
            fn another(value: runtime::Field) -> runtime::Field { value }
            struct Program;
            impl Program {
                #[cfg(feature = "optional")]
                fn call(value: runtime::FixedBytes<32>) -> runtime::FixedBytes<32> { value }
            }
            trait Witnesses {
                #[cfg(feature = "optional")]
                fn witness(value: runtime::JubjubPoint) -> runtime::JubjubPoint;
            }
        }
    });
    assert!(current.contains("use self::runtime::Field;"));
    assert!(!current.contains("use self::runtime::OpaqueString;"));
    assert!(!current.contains("use self::runtime::FixedBytes;"));
    assert!(!current.contains("use self::runtime::JubjubPoint;"));
    assert!(current.contains("fn another(value: runtime::Field) -> runtime::Field"));
    assert!(current.contains("fn identity(value: Field) -> Field"));
}

#[test]
fn unmodeled_conditional_expression_keeps_the_scope_qualified() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn identity(value: runtime::Field) -> runtime::Field {
                #[cfg(feature = "optional")]
                let _: runtime::OpaqueString = make();
                value
            }
        }
    });
    assert!(!current.contains("use self::runtime::Field;"));
}

#[test]
fn known_witness_bridge_introduced_names_are_reserved_in_copied_signatures() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            #[runtime::compact_witness_bridge]
            pub trait Witnesses<Private> {
                fn witness(
                    &self,
                    context: Private,
                    value: runtime::Field,
                ) -> (Private, runtime::Field);
            }
            fn keep_w(value: crate::types::W) -> crate::types::W { value }
            fn keep_private(value: crate::types::Private) -> crate::types::Private { value }
            fn keep_companion(value: crate::types::TryWitnesses) -> crate::types::TryWitnesses { value }
        }
    });
    assert!(current.contains("use self::runtime::Field;"));
    for reserved in ["W", "Private", "TryWitnesses"] {
        assert!(
            !current.contains(&format!("use crate::types::{reserved};")),
            "{current}"
        );
    }
    assert!(current.contains("#[runtime::compact_witness_bridge]"));
}

#[test]
fn trait_bounds_expression_paths_qself_and_macro_tokens_are_not_shortened() {
    let mut syntax = file(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn expression() {
                runtime::FixedVector::<runtime::Field, 2>::new([make(), make()]);
            }
            fn bound<T: Trait<runtime::Field, runtime::Field>>() {}
            type Associated = <runtime::FixedVector<runtime::Field, 2> as Trait>::Output;
            type Another = <runtime::FixedVector<runtime::Field, 2> as Trait>::Output;
            fn macro_operand() { vec![runtime::FixedBytes::<32>::new(*b"unchanged")]; }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn known_macro_operands_cannot_be_captured_by_new_imports() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn identity(value: runtime::Field) -> runtime::Field {
                assert!(check::<Field>());
                value
            }
        }
    });
    assert!(!current.contains("use self::runtime::Field;"));
}

#[test]
fn private_source_imports_keep_raw_identifiers_and_const_generic_arguments() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn identity(
                value: runtime::FixedBytes<0>,
                other: runtime::FixedBytes<32>,
                source: crate::types::r#type,
            ) -> crate::types::r#type { source }
        }
    });
    assert!(current.contains("use self::runtime::FixedBytes;"));
    assert!(current.contains("use crate::types::r#type;"));
    assert!(current.contains("value: FixedBytes<0>"));
    assert!(current.contains("other: FixedBytes<32>"));
    assert!(current.contains("source: r#type"));
}

#[test]
fn import_order_is_stable_and_the_pass_is_idempotent() {
    let mut syntax = file(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn identity(
                a: runtime::OpaqueString,
                b: runtime::Field,
                c: crate::types::Zed,
                d: crate::types::Alpha,
            ) -> (runtime::Field, runtime::OpaqueString, crate::types::Alpha, crate::types::Zed) {
                (b, a, d, c)
            }
        }
    });
    shorten(&mut syntax);
    let first = syntax.to_token_stream().to_string();
    let rendered = print(&syntax);
    assert!(
        rendered
            .find("use self::runtime::Field;")
            .expect("Field import")
            < rendered
                .find("use self::runtime::OpaqueString;")
                .expect("OpaqueString import")
    );
    assert!(
        rendered
            .find("use crate::types::Alpha;")
            .expect("Alpha import")
            < rendered.find("use crate::types::Zed;").expect("Zed import")
    );
    shorten(&mut syntax);
    assert_eq!(syntax.to_token_stream().to_string(), first);
}

#[test]
fn unicode_lookup_ambiguity_keeps_original_qualification() {
    let mut syntax = file(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn inherited() { K::default(); }
            fn identity(value: crate::types::K) -> crate::types::K { value }
            fn unicode_source(value: crate::types::É) -> crate::types::É { value }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn runtime_type_parameters_cannot_be_reinterpreted_as_sdk_paths() {
    let mut syntax = file(quote! {
        trait Has { type Field; }
        mod api {
            use midnight_compact_runtime as runtime;
            fn f<runtime: crate::Has>(
                x: runtime::Field,
                y: runtime::Field,
            ) -> runtime::Field { x }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn local_runtime_bindings_keep_the_affected_scope_qualified() {
    for local in [
        quote!(
            type runtime = crate::Foreign;
        ),
        quote!(
            mod runtime {
                pub type Field = u64;
            }
        ),
        quote!(
            use foreign as runtime;
        ),
        quote!(
            use foreign::runtime;
        ),
        quote!(
            extern crate foreign as runtime;
        ),
        quote!(
            use foreign as midnight_compact_runtime;
        ),
    ] {
        let mut syntax = file(quote! {
            mod api {
                use midnight_compact_runtime as runtime;
                fn f() {
                    #local
                    let value: runtime::Field = make();
                    let another: runtime::Field = value;
                    consume(another);
                }
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn canonical_dependency_provider_cannot_be_inferred_through_a_local_shadow() {
    let mut syntax = file(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            mod midnight_compact_runtime { pub type Field = u64; }
            fn f(x: runtime::Field, y: crate::runtime::Field) -> runtime::Field { x }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn new_parent_imports_cannot_flow_into_child_globs() {
    let mut syntax = file(quote! {
        mod parent {
            fn id(x: crate::types::Vec) -> crate::types::Vec { x }
            mod child {
                use super::*;
                fn ordinary() -> Vec<u8> { Vec::new() }
            }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn function_local_modules_also_block_new_parent_imports() {
    let mut syntax = file(quote! {
        mod parent {
            fn id(x: crate::types::Vec) -> crate::types::Vec {
                mod child {
                    use super::*;
                    fn ordinary() -> Vec<u8> { Vec::new() }
                }
                x
            }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn parent_fallback_does_not_prevent_independent_closed_child_modules() {
    let current = apply(quote! {
        mod parent {
            fn id(x: crate::types::Vec) -> crate::types::Vec { x }
            mod child {
                use midnight_compact_runtime as runtime;
                fn identity(value: runtime::Field) -> runtime::Field { value }
            }
        }
    });
    assert!(!current.contains("use crate::types::Vec;"));
    assert_eq!(current.matches("use self::runtime::Field;").count(), 1);
    assert!(current.contains("fn identity(value: Field) -> Field"));
}

#[test]
fn unknown_root_macro_provider_keeps_all_descendants_qualified() {
    let mut syntax = file(quote! {
        macro_rules! vec { () => { Vec::<u8>::new() } }
        mod child {
            use midnight_compact_runtime as runtime;
            fn id(x: crate::types::Vec) -> crate::types::Vec { x }
            fn ordinary() { vec![]; }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn inherited_unknown_macro_provider_keeps_the_parent_subtree_qualified() {
    let mut syntax = file(quote! {
        mod parent {
            macro_rules! vec { () => { Vec::<u8>::new() } }
            mod child {
                use midnight_compact_runtime as runtime;
                fn id(x: crate::types::Vec) -> crate::types::Vec { x }
                fn ordinary() { vec![]; }
            }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn explicit_imports_cannot_rebind_assumed_builtin_macro_names() {
    for imported in [
        quote!(
            use external::macro_name as vec;
        ),
        quote!(
            use external::vec;
        ),
        quote!(
            use external::{macro_name as vec};
        ),
        quote!(
            use external::vec::{self};
        ),
        quote!(
            use external::macro_name as assert;
        ),
        quote!(
            use external::macro_name as format;
        ),
        quote!(
            use external::macro_name as matches;
        ),
        quote!(
            use external::macro_name as include_str;
        ),
    ] {
        let mut syntax = file(quote! {
            mod api {
                use midnight_compact_runtime as runtime;
                #imported
                fn id(x: crate::types::Vec) -> crate::types::Vec { x }
                fn ordinary() { vec![]; }
                mod child {
                    use midnight_compact_runtime as runtime;
                    fn identity(value: runtime::Field) -> runtime::Field { value }
                }
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);

        let mut root_import = file(quote! {
            #imported
            mod api {
                use midnight_compact_runtime as runtime;
                fn id(x: crate::types::Vec) -> crate::types::Vec { x }
                fn ordinary() { vec![]; }
            }
        });
        let before = print(&root_import);
        shorten(&mut root_import);
        assert_eq!(print(&root_import), before);
    }
}

#[test]
fn plain_closed_leaf_with_an_unshadowed_builtin_macro_remains_eligible() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn id(x: crate::types::Vec) -> crate::types::Vec {
                let _: runtime::Field = make();
                let _: runtime::Field = make();
                vec![];
                x
            }
        }
    });
    assert!(current.contains("use crate::types::Vec;"));
    assert!(current.contains("use self::runtime::Field;"));
    assert!(current.contains("fn id(x: Vec) -> Vec"));
    assert!(current.contains("vec![]"));
}

#[test]
fn closed_native_parent_imports_runtime_types_without_rewriting_child_paths() {
    let current = apply(quote! {
        mod ledger_contract {
            use midnight_compact_runtime as runtime;
            #[inline(never)]
            fn schnorr_verify(
                context: runtime::context::CircuitContext<()>,
                value: runtime::FixedVector<runtime::Field, 4>,
            ) -> Result<runtime::context::CircuitResult<(), runtime::Field>, runtime::CompactError> {
                let _: runtime::CompactError = make();
                todo!()
            }
            mod recorded {
                use midnight_compact_runtime as runtime;
                fn one(value: runtime::FixedBytes<32>) { let _ = value; }
            }
        }
    });
    assert!(current.contains("use self::runtime::Field;"), "{current}");
    assert!(
        current.contains("use self::runtime::CompactError;"),
        "{current}"
    );
    assert!(
        current.contains("value: runtime::FixedBytes<32>"),
        "{current}"
    );
    assert!(current.contains("#[inline(never)]"), "{current}");
    assert!(
        current.contains("value: runtime::FixedVector<Field, 4>"),
        "{current}"
    );
}

#[test]
fn source_imports_remain_leaf_only_with_an_independent_closed_child() {
    let current = apply(quote! {
        mod parent {
            use midnight_compact_runtime as runtime;
            fn id(x: crate::types::Row, y: runtime::Field) -> (crate::types::Row, runtime::Field) {
                (x, y)
            }
            mod child {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::FixedBytes<32>) -> runtime::FixedBytes<32> { x }
            }
        }
    });
    assert!(current.contains("use self::runtime::Field;"), "{current}");
    assert!(
        current.contains("use self::runtime::FixedBytes;"),
        "{current}"
    );
    assert!(!current.contains("use crate::types::Row;"), "{current}");
    assert!(current.contains("x: crate::types::Row"), "{current}");
}

#[test]
fn explicit_ancestor_paths_and_import_aliases_reserve_parent_runtime_leaves() {
    for child in [
        quote!(
            mod child {
                type Existing = super::Field;
            }
        ),
        quote!(
            mod child {
                fn existing() {
                    super::Field::default();
                }
            }
        ),
        quote!(
            mod child {
                use super::Field as Existing;
            }
        ),
        quote!(
            mod child {
                use super::Field as Existing;
            }
        ),
        quote!(
            mod child {
                use super::Other as Field;
            }
        ),
        quote!(
            mod child {
                use super::Field::{self as Existing};
            }
        ),
        quote!(
            mod child {
                mod grandchild {
                    type Existing = super::super::Field;
                }
            }
        ),
        quote!(
            mod child {
                mod grandchild {
                    use super::super::Field as Existing;
                }
            }
        ),
    ] {
        let current = apply(quote! {
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                #child
            }
        });
        assert!(!current.contains("use self::runtime::Field;"), "{current}");
        assert!(current.contains("x: runtime::Field"), "{current}");
    }
}

#[test]
fn uncertain_descendants_block_new_parent_runtime_imports() {
    for child in [
        quote!(
            mod child {
                use super::*;
            }
        ),
        quote!(
            mod child {
                use external::*;
            }
        ),
        quote!(
            mod child {
                macro_rules! vec {
                    () => {};
                }
            }
        ),
        quote!(
            mod child {
                fn f() {
                    external_macro!();
                }
            }
        ),
        quote!(
            mod child {
                use external::renamed as vec;
            }
        ),
        quote!(
            #[cfg(feature = "optional")]
            mod child {}
        ),
        quote!(
            #[cfg_attr(feature = "optional", custom)]
            mod child {}
        ),
        quote!(
            #[custom]
            mod child {}
        ),
        quote!(
            mod child;
        ),
        quote!(
            mod types {}
        ),
        quote!(
            mod child {
                mod deeper {
                    use super::*;
                }
            }
        ),
        quote!(
            mod child {
                fn f() {
                    mod local {}
                }
            }
        ),
        quote!(
            mod child {
                fn f<runtime>() {}
            }
        ),
    ] {
        let current = apply(quote! {
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                #child
            }
        });
        assert!(!current.contains("use self::runtime::Field;"), "{current}");
        assert!(current.contains("x: runtime::Field"), "{current}");
    }
}

#[test]
fn local_modules_still_block_parent_runtime_imports() {
    let mut syntax = file(quote! {
        mod parent {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field {
                mod local { use super::*; }
                x
            }
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn descendant_builtin_macro_operands_reserve_parent_candidate_names() {
    let current = apply(quote! {
        mod parent {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            mod child { fn ordinary() { vec![Field::default()]; } }
        }
    });
    assert!(!current.contains("use self::runtime::Field;"), "{current}");
    assert!(current.contains("vec![Field::default()]"), "{current}");
}

#[test]
fn only_the_exact_inline_never_hint_is_newly_accepted() {
    for hint in [
        quote!(#[inline]),
        quote!(#[inline(always)]),
        quote!(#[inline(never, always)]),
        quote!(#[custom]),
    ] {
        let mut syntax = file(quote! {
            mod parent {
                use midnight_compact_runtime as runtime;
                #hint
                fn id(x: runtime::Field) -> runtime::Field { x }
                mod child {}
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn conditional_parent_and_child_apis_keep_their_qualified_spelling() {
    let current = apply(quote! {
        mod parent {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            #[cfg(feature = "optional")]
            fn optional(x: runtime::Field) -> runtime::Field { x }
            mod recorded {
                use midnight_compact_runtime as runtime;
                #[cfg(feature = "ledger-transaction")]
                fn optional(x: runtime::FixedBytes<32>) -> runtime::FixedBytes<32> { x }
            }
        }
    });
    assert!(current.contains("use self::runtime::Field;"), "{current}");
    assert!(current.contains("fn id(x: Field) -> Field"), "{current}");
    assert!(
        current.contains("fn optional(x: runtime::Field) -> runtime::Field"),
        "{current}"
    );
    assert!(current.contains("x: runtime::FixedBytes<32>"), "{current}");
    assert!(
        !current.contains("use self::runtime::FixedBytes;"),
        "{current}"
    );
}

#[test]
fn parent_and_child_import_selection_is_deterministic_and_idempotent() {
    let original = file(quote! {
        mod parent {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            mod recorded {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::FixedBytes<32>) -> runtime::FixedBytes<32> { x }
            }
        }
    });
    let mut first = original.clone();
    let mut second = original;
    shorten(&mut first);
    shorten(&mut second);
    assert_eq!(print(&first), print(&second));
    let once = print(&first);
    shorten(&mut first);
    assert_eq!(print(&first), once);
    assert_eq!(once.matches("use self::runtime::Field;").count(), 1);
    assert_eq!(once.matches("use self::runtime::FixedBytes;").count(), 1);
}

#[test]
fn ancestor_module_aliases_keep_parent_runtime_paths_qualified() {
    for imported in [
        quote!(
            use super as Parent;
        ),
        quote!(
            use super::{self as Parent};
        ),
        quote!(
            use super::super as Parent;
        ),
        quote!(
            use super::super::{self as Parent};
        ),
    ] {
        let current = apply(quote! {
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                mod child { #imported }
            }
        });
        assert!(!current.contains("use self::runtime::Field;"), "{current}");
        assert!(current.contains("x: runtime::Field"), "{current}");
    }
}

#[test]
fn descendant_expansion_keeps_sibling_modules_qualified_after_plain_guard_failure() {
    for provider in [
        quote!(
            #[macro_export]
            macro_rules! vec {
                () => {};
            }
        ),
        quote!(
            fn supplied() {
                custom_expression!();
            }
        ),
        quote!(
            use external::macro_name as vec;
        ),
        quote!(
            use external::*;
        ),
    ] {
        let mut syntax = file(quote! {
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                #[cfg(feature = "optional")]
                mod optional {}
                mod provider { #provider }
                mod sibling {
                    use midnight_compact_runtime as runtime;
                    fn id(x: runtime::FixedBytes<32>) -> runtime::FixedBytes<32> { x }
                }
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn a_plain_descendant_guard_failure_preserves_independent_child_processing() {
    let current = apply(quote! {
        mod parent {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            #[cfg(feature = "optional")]
            mod optional {}
            mod child {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::FixedBytes<32>) -> runtime::FixedBytes<32> { x }
            }
        }
    });
    assert!(!current.contains("use self::runtime::Field;"), "{current}");
    assert!(
        current.contains("use self::runtime::FixedBytes;"),
        "{current}"
    );
    assert!(current.contains("x: runtime::Field"), "{current}");
    assert!(
        current.contains("fn id(x: FixedBytes<32>) -> FixedBytes<32>"),
        "{current}"
    );
}

#[test]
fn exported_macro_providers_in_other_root_modules_keep_the_whole_file_qualified() {
    let provider = quote! {
        mod provider {
            #[macro_export]
            macro_rules! vec {
                () => { Field::helper() };
            }
        }
    };
    let api = quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            fn call() { vec![]; }
            mod child {}
        }
    };
    for items in [quote!(#provider #api), quote!(#api #provider)] {
        let mut syntax = file(items);
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn providers_inside_function_local_modules_keep_root_siblings_qualified() {
    let mut syntax = file(quote! {
        mod provider {
            fn host() {
                mod local {
                    #[macro_export]
                    macro_rules! vec {
                        () => { Field::helper() };
                    }
                }
            }
        }
        mod api {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            fn call() { vec![]; }
            mod child {}
        }
    });
    let before = print(&syntax);
    shorten(&mut syntax);
    assert_eq!(print(&syntax), before);
}

#[test]
fn sibling_macro_rebindings_globs_and_unknown_expansions_keep_the_file_qualified() {
    for provider in [
        quote!(
            use external::macro_name as vec;
        ),
        quote!(
            use external::{macro_name as vec};
        ),
        quote!(
            use external::*;
        ),
        quote!(
            fn supplied() {
                custom_expression!();
            }
        ),
    ] {
        let mut syntax = file(quote! {
            mod provider { #provider }
            mod api {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                fn call() { vec![]; }
                mod child {}
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn source_owned_or_conditional_unknown_attribute_providers_are_not_whitelisted() {
    for provider in [
        quote!(
            mod types {
                #[derive(Custom)]
                pub struct Row;
            }
        ),
        quote!(
            #[custom]
            mod provider {}
        ),
        quote!(
            #[cfg_attr(feature = "custom", custom)]
            mod provider {}
        ),
        quote!(
            mod provider {
                #[custom]
                fn supplied() {}
            }
        ),
    ] {
        let mut syntax = file(quote! {
            #provider
            mod api {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                mod child {}
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn closed_nonconflicting_root_siblings_remain_independently_eligible() {
    let current = apply(quote! {
        mod parent {
            use midnight_compact_runtime as runtime;
            #[inline(never)]
            fn id(x: runtime::Field) -> runtime::Field { x }
            mod child {}
        }
        mod sibling {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::FixedBytes<32>) -> runtime::FixedBytes<32> { x }
        }
    });
    assert_eq!(
        current.matches("use self::runtime::Field;").count(),
        1,
        "{current}"
    );
    assert_eq!(
        current.matches("use self::runtime::FixedBytes;").count(),
        1,
        "{current}"
    );
    assert!(current.contains("fn id(x: Field) -> Field"), "{current}");
    assert!(
        current.contains("fn id(x: FixedBytes<32>) -> FixedBytes<32>"),
        "{current}"
    );
}

#[test]
fn ordinary_conditional_sibling_items_do_not_imply_an_expansion_provider() {
    let current = apply(quote! {
        #[cfg(feature = "optional")]
        mod optional {}
        mod parent {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            mod child {}
        }
    });
    assert!(current.contains("use self::runtime::Field;"), "{current}");
    assert!(current.contains("fn id(x: Field) -> Field"), "{current}");
}

fn exact_generated_struct_derives() -> proc_macro2::TokenStream {
    quote! {
        #[derive(::core::clone::Clone, ::core::fmt::Debug, ::core::default::Default,
            ::core::cmp::PartialEq, ::core::cmp::Eq,
            ::midnight_compact_runtime::CompactCellValue,
            ::midnight_compact_runtime::CompactStructRepr,
            ::midnight_compact_runtime::CompactHashInput)]
    }
}

fn exact_generated_enum_derives() -> proc_macro2::TokenStream {
    quote! {
        #[derive(::core::clone::Clone, ::core::marker::Copy, ::core::fmt::Debug,
            ::core::cmp::PartialEq, ::core::cmp::Eq,
            ::midnight_compact_runtime::CompactCellValue,
            ::midnight_compact_runtime::CompactEnum,
            ::midnight_compact_runtime::CompactHashInput)]
    }
}

#[test]
fn exact_did_struct_and_enum_derive_lists_leave_types_opaque_and_parent_eligible() {
    let struct_derives = exact_generated_struct_derives();
    let enum_derives = exact_generated_enum_derives();
    let types = quote! {
        pub mod types {
            #struct_derives
            pub struct Row { pub value: ::midnight_compact_runtime::Field }
            #enum_derives
            pub enum Choice { First, Second }
        }
    };
    let current = apply(quote! {
        #types
        mod parent {
            use midnight_compact_runtime as runtime;
            #[inline(never)]
            fn id(x: runtime::Field, row: crate::types::Row)
                -> (runtime::Field, crate::types::Row) { (x, row) }
            mod recorded {}
        }
    });
    assert!(current.contains("use self::runtime::Field;"), "{current}");
    assert!(current.contains("x: Field"), "{current}");
    assert!(current.contains("row: crate::types::Row"), "{current}");
    assert!(!current.contains("use crate::types::Row;"), "{current}");
    let expected_types = print(&file(types));
    assert!(
        current.contains(expected_types.split_once("pub mod types").unwrap().1),
        "{current}"
    );
}

#[test]
fn known_paths_in_mixed_bare_relative_renamed_or_reordered_derives_still_fall_back() {
    for derives in [
        quote!(#[derive(Clone, Debug, Default, PartialEq, Eq, CompactCellValue, CompactStructRepr, CompactHashInput)]),
        quote!(#[derive(core::clone::Clone, ::core::fmt::Debug, ::core::default::Default,
            ::core::cmp::PartialEq, ::core::cmp::Eq, ::midnight_compact_runtime::CompactCellValue,
            ::midnight_compact_runtime::CompactStructRepr, ::midnight_compact_runtime::CompactHashInput)]),
        quote!(#[derive(::core::clone::Clone, ::core::fmt::Debug, ::core::default::Default,
            ::core::cmp::PartialEq, ::core::cmp::Eq, ::renamed_runtime::CompactCellValue,
            ::midnight_compact_runtime::CompactStructRepr, ::midnight_compact_runtime::CompactHashInput)]),
        quote!(#[derive(::core::clone::Clone, ::core::fmt::Debug, ::core::default::Default,
            ::core::cmp::PartialEq, ::core::cmp::Eq, ::midnight_compact_runtime::CompactCellValue,
            ::midnight_compact_runtime::CompactStructRepr, ::midnight_compact_runtime::CompactHashInput, Custom)]),
        quote!(#[derive(::core::fmt::Debug, ::core::clone::Clone, ::core::default::Default,
            ::core::cmp::PartialEq, ::core::cmp::Eq, ::midnight_compact_runtime::CompactCellValue,
            ::midnight_compact_runtime::CompactStructRepr, ::midnight_compact_runtime::CompactHashInput)]),
        quote!(#[derive(::core::clone::Clone<u8>, ::core::fmt::Debug, ::core::default::Default,
            ::core::cmp::PartialEq, ::core::cmp::Eq, ::midnight_compact_runtime::CompactCellValue,
            ::midnight_compact_runtime::CompactStructRepr, ::midnight_compact_runtime::CompactHashInput)]),
    ] {
        let mut syntax = file(quote! {
            mod types { #derives pub struct Row { pub value: u8 } }
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                mod child {}
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn exact_derive_lists_do_not_override_provider_root_rebinding_guards() {
    let derives = exact_generated_struct_derives();
    for binding in [
        quote!(
            extern crate other as core;
        ),
        quote!(
            extern crate other as std;
        ),
        quote!(
            extern crate other as midnight_compact_runtime;
        ),
        quote!(
            use other as core;
        ),
        quote!(
            use other as std;
        ),
        quote!(
            use other as midnight_compact_runtime;
        ),
        quote!(
            use other::{self as core};
        ),
        quote!(
            use other::{std};
        ),
        quote!(
            use other::{Thing as midnight_compact_runtime};
        ),
        quote!(
            mod core {}
        ),
        quote!(
            mod std {}
        ),
        quote!(
            mod midnight_compact_runtime {}
        ),
    ] {
        let mut syntax = file(quote! {
            #binding
            mod types { #derives pub struct Row { pub value: u8 } }
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                mod child {}
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn exact_derive_lists_do_not_hide_nested_root_aliases_or_exported_macros() {
    let derives = exact_generated_struct_derives();
    for provider in [
        quote!(
            mod other {
                extern crate custom as core;
            }
        ),
        quote!(
            mod other {
                use custom as std;
            }
        ),
        quote!(
            mod other {
                fn host() {
                    use custom as midnight_compact_runtime;
                }
            }
        ),
        quote!(
            mod other {
                #[macro_export]
                macro_rules! vec {
                    () => {
                        Field::helper()
                    };
                }
            }
        ),
    ] {
        let mut syntax = file(quote! {
            mod types { #derives pub struct Row { pub value: u8 } }
            #provider
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                mod child {}
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn splitting_or_extending_the_exact_derive_list_is_not_a_provider_exemption() {
    let derives = exact_generated_struct_derives();
    for extra in [
        quote!(#[derive(Custom)]),
        quote!(#[derive(::midnight_compact_runtime::CompactMerklePath)]),
        quote!(#[cfg_attr(feature = "custom", derive(Custom))]),
    ] {
        let mut syntax = file(quote! {
            mod types { #derives #extra pub struct Row { pub value: u8 } }
            mod parent {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                mod child {}
            }
        });
        let before = print(&syntax);
        shorten(&mut syntax);
        assert_eq!(print(&syntax), before);
    }
}

#[test]
fn final_render_keeps_qualified_source_when_import_overhead_would_grow_it() {
    let syntax = file(quote! {
        mod tiny {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
        }
    });
    let qualified = print(&syntax);
    let mut candidate = syntax.clone();
    shorten(&mut candidate);
    assert!(print(&candidate).len() > qualified.len());
    assert_eq!(super::render(syntax), qualified);
}

#[test]
fn final_render_shortens_repeated_composite_signatures_only_when_smaller() {
    let syntax = file(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn pair(a: runtime::FixedVector<runtime::Field, 4>,
                b: runtime::FixedVector<runtime::Field, 4>)
                -> (runtime::FixedVector<runtime::Field, 4>,
                    runtime::FixedVector<runtime::Field, 4>) { (a, b) }
        }
    });
    let qualified = print(&syntax);
    let imported = super::render(syntax);
    assert!(imported.len() < qualified.len());
    assert!(imported.contains("a: FixedVector<Field, 4>"), "{imported}");
    let parsed = syn::parse_file(&imported).unwrap();
    assert_eq!(super::render(parsed), imported);
}

#[test]
fn final_render_preserves_unknown_expansion_source_exactly() {
    let syntax = file(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            custom!();
            fn pair(a: runtime::FixedVector<runtime::Field, 4>)
                -> runtime::FixedVector<runtime::Field, 4> { a }
        }
    });
    let qualified = print(&syntax);
    assert_eq!(super::render(syntax), qualified);
}

#[test]
fn known_outer_macro_tokens_cannot_hide_cross_root_expansion_providers() {
    for payload in [
        quote!({
            #[macro_export]
            macro_rules! vec {
                () => {
                    Field::helper()
                };
            }
            0
        }),
        quote!(custom!()),
        quote!({
            #[custom]
            fn supplied() {}
            0
        }),
        quote!(vec![custom!()]),
    ] {
        let syntax = file(quote! {
            mod provider { fn supply() { let _ = vec![#payload]; } }
            mod api {
                use midnight_compact_runtime as runtime;
                fn id(x: runtime::Field) -> runtime::Field { x }
                fn call() { vec![]; }
            }
        });
        let before = print(&syntax);
        let mut candidate = syntax.clone();
        shorten(&mut candidate);
        assert_eq!(print(&candidate), before);
        assert_eq!(super::render(syntax), before);
    }
}

#[test]
fn punctuation_in_literal_macro_operands_is_not_a_nested_provider() {
    let current = apply(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn id(x: runtime::Field) -> runtime::Field { x }
            fn literal() { let _ = vec!["!", "#"]; }
        }
    });
    assert!(current.contains("use self::runtime::Field;"), "{current}");
    assert!(current.contains("vec![\"!\", \"#\"]"), "{current}");
}

#[test]
fn augmented_output_defers_imports_until_the_complete_provider_boundary_is_known() {
    let native = file(quote! {
        mod api {
            use midnight_compact_runtime as runtime;
            fn pair(a: runtime::FixedVector<runtime::Field, 4>,
                b: runtime::FixedVector<runtime::Field, 4>)
                -> (runtime::FixedVector<runtime::Field, 4>,
                    runtime::FixedVector<runtime::Field, 4>) { (a, b) }
        }
    });
    let qualified = print(&native);
    assert!(
        super::Presentation::ScopedImports
            .render(native.clone())
            .len()
            < qualified.len()
    );
    let deferred = super::Presentation::Qualified.render(native);
    assert_eq!(deferred, qualified);
    let mut complete = syn::parse_file(&deferred).unwrap();
    complete.items.push(syn::parse_quote! {
        mod appended {
            #[macro_export]
            macro_rules! vec { () => { Field::helper() }; }
        }
    });
    // Adding the provider after an earlier import decision would leave captured
    // names in the file. The whole augmented file is still qualified here.
    let before = print(&complete);
    assert_eq!(super::render(complete), before);
}

#[test]
fn deep_expressions_keep_qualified_types_before_import_visitors() {
    let mut expression = "value".to_owned();
    for _ in 0..17 {
        expression = format!("if flag {{ {expression} }} else {{ value }}");
    }
    let source = format!(
        "pub use midnight_compact_runtime as runtime; \
         mod api {{ use midnight_compact_runtime as runtime; \
         fn id(value: runtime::Field, flag: bool) -> runtime::Field {{ \
         let _: runtime::Field = value; {expression} }} }}"
    );
    let syntax = syn::parse_file(&source).unwrap();
    let qualified = print(&syntax);
    let actual = super::render(syntax);
    assert_eq!(actual, qualified);
    assert!(!actual.contains("use self::runtime::Field;"));
}
