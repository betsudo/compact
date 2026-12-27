#!chezscheme

;;; This file is part of Compact.
;;; Copyright (C) 2026 Midnight Foundation
;;; SPDX-License-Identifier: Apache-2.0
;;; Licensed under the Apache License, Version 2.0 (the "License");
;;; you may not use this file except in compliance with the License.
;;; You may obtain a copy of the License at
;;;
;;;     http://www.apache.org/licenses/LICENSE-2.0
;;;
;;; Unless required by applicable law or agreed to in writing, software
;;; distributed under the License is distributed on an "AS IS" BASIS,
;;; WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
;;; See the License for the specific language governing permissions and
;;; limitations under the License.

;; The shared typed recipe only: no compiler generation, runtime or proof grant.
(import (except (chezscheme) errorf) (utils) (fake-src) (contract-entry-point))

(define checks 0)
(define (check name good?)
  (unless good? (assertion-violation 'contract-call-binding "failed" name))
  (set! checks (+ checks 1)))
(define src (fake-src 0))
(define parameters (list '(vector 2 (unsigned 8)) '(nominal UserBytes (bytes 4))))
(define result '(tuple (boolean) (bytes 32)))
(define opening '(field))
(define tuple-events '())
(define (tuple-type types)
  (set! tuple-events (append tuple-events (list types)))
  (cons 'tuple types))
(define binding
  (make-contract-call-binding src 'transfer '(decoy transfer) '(#f #t)
    (list '() parameters) (list '(unit) result) 2 opening tuple-type))

(check 'typed-recipe (contract-call-binding? binding))
(check 'selected-raw-name (eq? (contract-call-binding-selector binding) 'transfer))
(check 'raw-purity-not-proof-authority (eq? (contract-call-binding-declared-pure? binding) #t))
(check 'parameters-preserve-typed-identity (eq? (contract-call-binding-parameter-types binding) parameters))
(check 'result-preserves-typed-identity (eq? (contract-call-binding-result-type binding) result))
(check 'opening-preserves-typed-identity (eq? (contract-call-binding-opening-type binding) opening))
(check 'result-plus-opening
  (equal? (contract-call-binding-result-with-opening-type binding) (list 'tuple result opening)))
(check 'arguments-plus-result
  (equal? (contract-call-binding-commitment-input-type binding) (cons 'tuple (append parameters (list result)))))
(check 'type-construction-order
  (equal? tuple-events (list (list result opening) (append parameters (list result)))))
(check 'canonical-selector-owner
  (equal? (contract-call-binding-expected-entry-point-hash binding) (contract-entry-point-hash 'transfer)))
(check 'same-shape-sibling-selector-distinct
  (not (equal? (contract-call-binding-expected-entry-point-hash binding) (contract-entry-point-hash 'decoy))))
(check 'fixed-operation-roles
  (equal? (contract-call-binding-operations binding)
    '(witness-result-and-opening transient-commit kernel-claim-contract-call)))

(define (record-step name value events)
  (lambda () (set-car! events (append (car events) (list name))) value))
(let ([events (list '())])
  (check 'adapter-results-in-protocol-order
    (equal? (contract-call-binding-steps binding
              (record-step 'witness 1 events) (record-step 'commit 2 events) (record-step 'claim 3 events))
            '(1 2 3)))
  (check 'adapter-single-evaluation-and-order (equal? (car events) '(witness commit claim))))
(for-each
  (lambda (failure)
    (let ([events '()])
      (define (step name)
        (lambda ()
          (set! events (append events (list name)))
          (when (eq? name failure) (raise failure))
          name))
      (check 'adapter-preserves-failure
        (eq? (guard (condition [else condition])
               (contract-call-binding-steps binding (step 'witness) (step 'commit) (step 'claim)))
             failure))
      (check 'adapter-failure-prefix
        (equal? events (if (eq? failure 'witness) '(witness) '(witness commit))))))
  '(witness commit))

(define (refuses? thunk)
  (guard (condition [(source-error-condition? condition) #t] [else (raise condition)])
    (thunk)
    #f))
(for-each
  (lambda (case)
    (check (car case)
      (refuses? (lambda ()
        (apply make-contract-call-binding src (append (cdr case) (list opening tuple-type)))))))
  (list
    (list 'unknown-selector 'absent '(transfer) '(#f) (list parameters) (list result) 2)
    (list 'wrong-arity 'transfer '(transfer) '(#f) (list parameters) (list result) 1)
    (list 'duplicate-unselected-member 'transfer '(transfer decoy decoy) '(#f #f #f)
          (list parameters '() '()) (list result '(unit) '(unit)) 2)
    (list 'malformed-parallel-interface 'transfer '(transfer) '() (list parameters) (list result) 2)
    (list 'non-boolean-raw-purity 'transfer '(transfer) '(not-a-boolean) (list parameters) (list result) 2)))

(define (refusal-message thunk)
  (guard (condition
           [(source-error-condition? condition)
            ;; Inspect the actual source-error payload, excluding its location.
            (let ([arguments (condition-irritants condition)])
              (apply format (cadr arguments) (caddr arguments)))]
           [else (raise condition)])
    (thunk)
    #f))
(for-each
  (lambda (case)
    (check 'original-rust-diagnostic-text
      (equal? (car case)
        (refusal-message (lambda ()
          (apply make-contract-call-binding src
            (append (cdr case) (list opening tuple-type "Rust "))))))))
  (list
    (list "Rust contract interface has duplicate circuits" 'transfer '(transfer transfer) '(#f #f)
          (list parameters parameters) (list result result) 2)
    (list "Rust external call circuit is absent from its interface" 'absent '(transfer) '(#f)
          (list parameters) (list result) 2)
    (list "Rust external call argument count differs from its declaration" 'transfer '(transfer) '(#f)
          (list parameters) (list result) 1)))

(let* ([unit '(unit)]
       [empty (make-contract-call-binding src '$ '($) '(#f) '(()) (list unit) 0 opening
                (lambda (types) (cons 'tuple types)))])
  (check 'raw-selector-not-rust-identifier-policy (eq? (contract-call-binding-selector empty) '$))
  (check 'zero-argument-unit-commit-input
    (equal? (contract-call-binding-commitment-input-type empty) (list 'tuple unit)))
  (check 'unit-result-keeps-opening
    (equal? (contract-call-binding-result-with-opening-type empty) (list 'tuple unit opening))))

(printf "Contract call binding recipe: ~d checks passed; transport/runtime/proof qualification remains separate.\n" checks)
