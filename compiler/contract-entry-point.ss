#!chezscheme

;;; This file is part of Compact.
;;; Copyright (C) 2026 Midnight Foundation
;;; SPDX-License-Identifier: Apache-2.0
;;; Licensed under the Apache License, Version 2.0 (the "License");
;;; you may not use this file except in compliance with the License.
;;; You may obtain a copy of the License at
;;;
;;; 	http://www.apache.org/licenses/LICENSE-2.0
;;;
;;; Unless required by applicable law or agreed to in writing, software
;;; distributed under the License is distributed on an "AS IS" BASIS,
;;; WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
;;; See the License for the specific language governing permissions and
;;; limitations under the License.

(library (contract-entry-point)
  (export contract-entry-point-hash
          make-contract-call-binding contract-call-binding?
          contract-call-binding-selector contract-call-binding-declared-pure?
          contract-call-binding-parameter-types contract-call-binding-result-type
          contract-call-binding-opening-type contract-call-binding-result-with-opening-type
          contract-call-binding-commitment-input-type contract-call-binding-expected-entry-point-hash
          contract-call-binding-operations contract-call-binding-steps)
  (import (except (chezscheme) errorf) (utils))

  ;; Types are supplied by the small Lnodisclose/Lcircuit adapters. This owner
  ;; chooses the member and the proof-input roles, never installed-code or VK
  ;; authority. declared-pure? remains the raw declaration flag.
  (define-record-type (contract-call-binding $make-contract-call-binding contract-call-binding?)
    (nongenerative)
    (fields selector declared-pure? parameter-types result-type opening-type
            result-with-opening-type commitment-input-type expected-entry-point-hash
            operations))

  (define (make-contract-call-binding src selector names pure* parameter-types* result-types
              actual-arity opening-type make-tuple-type . diagnostic-prefix*)
    (unless (and (list? names) (list? pure*) (list? parameter-types*) (list? result-types)
                 (= (length names) (length pure*) (length parameter-types*) (length result-types))
                 (andmap symbol? names) (andmap boolean? pure*)
                 (andmap list? parameter-types*) (symbol? selector)
                 (integer? actual-arity) (exact? actual-arity) (>= actual-arity 0)
                 (procedure? make-tuple-type)
                 (or (null? diagnostic-prefix*)
                     (and (null? (cdr diagnostic-prefix*)) (string? (car diagnostic-prefix*)))))
      (source-errorf src "malformed typed contract call interface"))
    (let ([prefix (if (null? diagnostic-prefix*) "" (car diagnostic-prefix*))])
      (let unique ([remaining names])
        (unless (null? remaining)
          (when (memq (car remaining) (cdr remaining))
            (source-errorf src "~acontract interface has duplicate circuits" prefix))
          (unique (cdr remaining))))
      (let select ([names names] [pure* pure*]
                   [parameter-types* parameter-types*] [result-types result-types])
        (cond
          [(null? names)
           (source-errorf src "~aexternal call circuit is absent from its interface" prefix)]
          [(eq? selector (car names))
           (let ([parameter-types (car parameter-types*)] [result-type (car result-types)])
             (unless (= actual-arity (length parameter-types))
               (source-errorf src "~aexternal call argument count differs from its declaration" prefix))
             (let* ([result-with-opening-type (make-tuple-type (list result-type opening-type))]
                    [commitment-input-type (make-tuple-type (append parameter-types (list result-type)))]
                    [expected-entry-point-hash (contract-entry-point-hash selector)])
               ($make-contract-call-binding selector (car pure*) parameter-types result-type opening-type
                 result-with-opening-type commitment-input-type expected-entry-point-hash
                 '(witness-result-and-opening transient-commit kernel-claim-contract-call))))]
          [else (select (cdr names) (cdr pure*) (cdr parameter-types*) (cdr result-types))]))))

  ;; maplr, unlike map, guarantees source order for effectful adapter builders.
  ;; The runtime's observed callee selector is separate from the source-fixed
  ;; expected hash above; this recipe does not replace that runtime selection.
  (define (contract-call-binding-steps binding witness commit claim)
    (maplr
      (lambda (operation)
        (case operation
          [(witness-result-and-opening) (witness)]
          [(transient-commit) (commit)]
          [(kernel-claim-contract-call) (claim)]
          [else (assertion-violation 'contract-call-binding-steps "invalid operation" operation)]))
      (contract-call-binding-operations binding)))

  (define (hex-digit? c)
    (or (char<=? #\0 c #\9)
        (char<=? #\a c #\f)
        (char<=? #\A c #\F)))

  (define (hash-preimage preimage)
    ;; sha256sum also produces the contract manifest's digests. The marker
    ;; follows its NUL-terminated stdin record only after a successful exit.
    (let-values ([(stdout stderr) (shell "sha256sum -b -z -- && printf ok" preimage)])
      (unless (string=? stderr "")
        (external-errorf "sha256sum failed while hashing a contract entry point: ~a" stderr))
      (unless (and (= (string-length stdout) 70)
                   (string=? (substring stdout 64 70) " *-\x0;ok")
                   (andmap hex-digit? (string->list (substring stdout 0 64))))
        (external-errorf "invalid sha256sum output while hashing a contract entry point"))
      (let ([digest (make-bytevector 32)])
        (bytevector-uint-set! digest 0 (string->number (substring stdout 0 64) 16)
          (endianness big) 32)
        digest)))

  ;; Ledger 9 EntryPointBuf::ep_hash commits to the UTF-8 name under a fixed
  ;; 32-byte domain. Copy both inputs as bytes so embedded zeroes survive.
  (define (contract-entry-point-hash elt-name)
    (let* ([domain (string->utf8 "midnight:entry-point")]
           [name (string->utf8 (symbol->string elt-name))]
           [preimage (make-bytevector (+ 32 (bytevector-length name)) 0)])
      (bytevector-copy! domain 0 preimage 0 (bytevector-length domain))
      (bytevector-copy! name 0 preimage 32 (bytevector-length name))
      (hash-preimage preimage))))
