// This file is part of Compact.
// Copyright (C) 2026 contributors to Minokawa Compact
// SPDX-License-Identifier: Apache-2.0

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
