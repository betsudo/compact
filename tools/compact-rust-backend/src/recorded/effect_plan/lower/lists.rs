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
//! Ordered List effects, bound to immutable declarations rather than circuit shapes.
use super::*;

pub(super) enum Query<'a> {
    Length,
    IsEmpty,
    Head(&'a Type),
}
impl Lowerer<'_> {
    /// One dispatcher result keeps query-specific temporaries off the recursive
    /// expression frame; the three variants have identical declaration authority.
    pub(super) fn list_expression(
        &self,
        expression: &Expr,
        path: &str,
    ) -> Result<(Operation, Type), RecordingGap> {
        let (field, index, query) = match expression {
            Expr::ListLength { field, index } => (field, *index, Query::Length),
            Expr::ListIsEmpty { field, index } => (field, *index, Query::IsEmpty),
            Expr::ListHead { field, index, ty } => (field, *index, Query::Head(ty)),
            _ => {
                return Err(invalid(
                    path,
                    "List expression dispatch requires a List query",
                ));
            }
        };
        self.list_query(field, index, query, path)
    }

    fn list_slot(
        &self,
        name: &str,
        index: u8,
        path: &str,
    ) -> Result<(ListSlot, Type), RecordingGap> {
        let (declaration, _) = self.field(name, index, path)?;
        let slot = ListSlot { declaration, index };
        let element = super::super::validate::lists::element(self.declarations, slot, path)?;
        Ok((slot, element.clone()))
    }
    pub(super) fn list_query(
        &self,
        field: &str,
        index: u8,
        query: Query<'_>,
        path: &str,
    ) -> Result<(Operation, Type), RecordingGap> {
        let (slot, element) = self.list_slot(field, index, path)?;
        let (operation, ty) = match query {
            Query::Length => (ListOperation::Length, uint("18446744073709551615")),
            Query::IsEmpty => (ListOperation::IsEmpty, Type::Boolean),
            Query::Head(result) => {
                super::super::validate::lists::head_type(
                    self.declarations,
                    &element,
                    result,
                    path,
                )?;
                (ListOperation::Head, result.clone())
            }
        };
        Ok((Operation::List { slot, operation }, ty))
    }
    pub(super) fn list_action(
        &mut self,
        action: &StateAction,
        scope: &Scope,
        bindings: &mut Vec<Binding>,
        path: &str,
    ) -> Result<(), RecordingGap> {
        let (field, index) = match action {
            StateAction::ListPushFront { field, index, .. }
            | StateAction::ListPopFront { field, index }
            | StateAction::ListReset { field, index } => (field, *index),
            _ => {
                return Err(invalid(
                    path,
                    "List action dispatch requires a List mutation",
                ));
            }
        };
        let (slot, element) = self.list_slot(field, index, path)?;
        let operation = match action {
            StateAction::ListPushFront { value, .. } => {
                let path = format!("{path}.value");
                let value = self.expression(value, scope, bindings, &path)?;
                let value = if value.ty == element {
                    value
                } else {
                    // Match native List's carrier-only tuple-to-vector case;
                    // retain exact leaf types and the declaration's length.
                    let same_vector_shape = matches!((&value.ty, &element),
                        (Type::Tuple { elements }, Type::Vector { element, length })
                        if !elements.is_empty() && elements.len() == *length
                            && elements.iter().all(|item| item == element.as_ref()));
                    if !same_vector_shape {
                        return Err(invalid(&path, "List operand type differs from declaration"));
                    }
                    self.coerce(value, &element, bindings, &path)?
                };
                ListOperation::PushFront(value)
            }
            StateAction::ListPopFront { .. } => ListOperation::PopFront,
            StateAction::ListReset { .. } => ListOperation::Reset,
            _ => {
                return Err(invalid(
                    path,
                    "List action dispatch requires a List mutation",
                ));
            }
        };
        self.emit(
            Operation::List { slot, operation },
            Type::Unit,
            bindings,
            path,
        );
        Ok(())
    }
}
