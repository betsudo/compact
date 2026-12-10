# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Literal-preserving placement of the registry's generated Rust source.

This qualification-side scanner is intentionally independent of the producer's
proc_macro2 lexer. Both must match the independently supplied whole-text oracle.
It is not a Rust parser and never admits invalid Rust for compilation.
"""
import re

_RAW_STRING = re.compile('(?:br|cr|r)(#*)"')
_CHARACTER = re.compile("b?'(?:\\\\(?:u\\{[0-9a-fA-F_]+\\}|x[0-9a-fA-F]{2}|[^\\n])|[^'\\\\\\n])'")

_KEYWORDS = set("_ abstract as async await become box break const continue crate do dyn else enum extern false final fn for if impl in let loop macro match mod move mut override priv pub ref return Self self static struct super trait true try type typeof unsafe unsized use virtual where while yield gen".split())
# Rust char::is_whitespace (Unicode White_Space), plus proc_macro2's LRM/RLM.
# Python str.isspace also accepts C0 U+001C..U+001F, which this lexer does not.
_SPACE = set(" \t\n\r\v\f\x85\u00a0\u1680"
             "\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
             "\u200e\u200f\u2028\u2029\u202f\u205f\u3000")


def _word_start(ch):
    return ch == "_" or ch.isidentifier()


def _word_continue(ch):
    return ("a" + ch).isidentifier()


def _literal_end(text, index):
    # Rust token literals may have an identifier suffix, even inside opaque
    # macros where that suffix has no built-in scalar meaning.
    if index < len(text) and _word_start(text[index]):
        index += 1
        while index < len(text) and _word_continue(text[index]):
            index += 1
    return index


def _tokens(text):
    index, length = 0, len(text)
    while index < length:
        start = index
        if text[index] in _SPACE or (index == 0 and text[index] == "\ufeff"):
            index += 1
            continue
        if text.startswith("//", index):
            # proc_macro2 1.0.106 skip_whitespace/doc_comment_contents:
            # //// remains ordinary; /// and //! become attribute tokens.
            doc = (text.startswith("//!", index)
                   or text.startswith("///", index) and not text.startswith("////", index))
            newline = text.find("\n", index + 2)
            index = length if newline < 0 else newline
            if doc:
                yield ("doc-comment", start, index)
            continue
        if text.startswith("/*", index):
            # Empty /**/ and /***... are ordinary, even though /**... is doc.
            doc = (text.startswith("/*!", index)
                   or text.startswith("/**", index)
                   and not text.startswith("/**/", index)
                   and not text.startswith("/***", index))
            index += 2
            depth = 1
            while depth and index < length:
                if text.startswith("/*", index):
                    depth += 1
                    index += 2
                elif text.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            if depth:
                raise ValueError("unterminated Rust block comment")
            if doc:
                yield ("doc-comment", start, index)
            continue
        # All Rust raw string families; the exact hash count closes the token.
        raw = _RAW_STRING.match(text, index)
        if raw:
            end = text.find('"' + raw[1], raw.end())
            if end < 0:
                raise ValueError("unterminated Rust raw string")
            index = _literal_end(text, end + 1 + len(raw[1]))
            yield ("literal", start, index)
            continue
        prefix = 1 if text[index] in "bc" and index + 1 < length and text[index + 1] == '"' else 0
        if text[index + prefix] == '"':
            index += prefix + 1
            while index < length and text[index] != '"':
                index += 2 if text[index] == "\\" else 1
            if index >= length:
                raise ValueError("unterminated Rust string")
            index = _literal_end(text, index + 1)
            yield ("literal", start, index)
            continue
        # Character/byte-character literals, then lifetime identifiers.
        character = _CHARACTER.match(text, index)
        if character:
            index = _literal_end(text, character.end())
            yield ("literal", start, index)
            continue
        if text[index] == "'" and index + 1 < length and _word_start(text[index + 1]):
            index += 2
            while index < length and _word_continue(text[index]):
                index += 1
            yield ("lifetime", start, index)
            continue
        raw_ident = text.startswith("r#", index) and index + 2 < length and _word_start(text[index + 2])
        if raw_ident or _word_start(text[index]):
            index += 3 if raw_ident else 1
            while index < length and _word_continue(text[index]):
                index += 1
            yield (text[start:index], start, index)
            continue
        if text[index].isdecimal():
            index += 1
            while index < length and (text[index].isalnum() or text[index] == "_"):
                index += 1
            yield ("literal", start, index)
            continue
        if text.startswith("::", index):
            index += 2
        else:
            index += 1
        yield (text[start:index], start, index)


def place_generated_source_in_module(source: bytes, namespace: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", namespace) or namespace in _KEYWORDS:
        raise ValueError("invalid host module identifier")
    text = source.decode("utf-8")
    tokens = list(_tokens(text))
    positions = [end for index, (word, _, end) in enumerate(tokens)
                 if word == "crate" and index + 1 < len(tokens)
                 and tokens[index + 1][0] == "::"
                 and (index == 0 or tokens[index - 1][0] != "$")]
    parts, previous = [], 0
    for end in positions:
        parts.extend((text[previous:end], "::" + namespace))
        previous = end
    parts.append(text[previous:])
    return "".join(parts).encode("utf-8")
