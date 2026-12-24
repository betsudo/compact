#!chezscheme

;;; This file is part of Compact.
;;; Copyright (C) 2026 Midnight Foundation
;;; SPDX-License-Identifier: Apache-2.0
;;; Licensed under the Apache License, Version 2.0 (the "License");
;;; you may not use this file except in compliance with the License.
;;; You may obtain a copy of the License at
;;;
;;; http://www.apache.org/licenses/LICENSE-2.0
;;;
;;; Unless required by applicable law or agreed to in writing, software
;;; distributed under the License is distributed on an "AS IS" BASIS,
;;; WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
;;; See the License for the specific language governing permissions and
;;; limitations under the License.

(import (except (chezscheme) errorf) (utils) (passes) (config-params) (json))

(define checks 0)
(define (check name result)
  (unless result (error 'external-contract-call-ir "failed ~s" name))
  (set! checks (+ checks 1)))
(define (get object key)
  (cdr (or (assoc key object) (error 'external-contract-call-ir "missing ~s" key))))
(define (file-bytes path)
  (call-with-port (open-file-input-port path) get-bytevector-all))
(define (kind? value name)
  (and (list? value) (for-all pair? value)
       (let ([entry (assoc "kind" value)])
         (and entry (equal? (cdr entry) name)))))
(define (nodes value name)
  (cond
    [(vector? value) (apply append (map (lambda (v) (nodes v name)) (vector->list value)))]
    [(and (list? value) (for-all pair? value))
     (append (if (kind? value name) (list value) '())
       (apply append (map (lambda (field) (nodes (cdr field) name)) value)))]
    [else '()]))
(define (contains? text wanted)
  (let loop ([i 0])
    (and (<= (+ i (string-length wanted)) (string-length text))
         (or (string=? wanted (substring text i (+ i (string-length wanted))))
             (loop (+ i 1))))))
(define (compile-source source output)
  (guard (condition
           [else
            ;; generate-everything can aggregate frontend diagnostics before
            ;; raising halt; retain the real cause rather than just that tag.
            (for-each (lambda (pending)
                        (fprintf (console-error-port) "~a\n" (format-condition pending)))
                      (pending-conditions))
            (raise condition)])
    (generate-everything source output)))

(check 'one-fresh-output-directory (= (length (command-line)) 2))
(define target (cadr (command-line)))
(mkdir target)
(define callee "test-center/composable/EntryPoint/Callee.compact")
(define caller "test-center/composable/EntryPoint/Caller.compact")
(parameterize ([feature-zkir-v3 #t] [compile-contract-statements #t]
               [emit-rust-ir #t] [skip-zk #t])
  (compile-source callee (string-append target "/Callee"))
  (compile-source caller (string-append target "/Caller")))
(define callee-ir (read-json-file (string-append target "/Callee/contract/compact-rust-ir.json")))
(define caller-ir (read-json-file (string-append target "/Caller/contract/compact-rust-ir.json")))
(define consumer-corpus "tools/compact-rust-backend/src/external_contract_calls/tests/")
(check 'ordinary-producer-bytes-match-consumer-corpus
  (equal? (file-bytes (string-append target "/Callee/contract/compact-rust-ir.json"))
          (file-bytes (string-append consumer-corpus "callee-v3.json"))))
(check 'external-producer-bytes-match-consumer-corpus
  (equal? (file-bytes (string-append target "/Caller/contract/compact-rust-ir.json"))
          (file-bytes (string-append consumer-corpus "caller-v3.json"))))
(check 'ordinary-callee-keeps-schema20 (= (get callee-ir "schema_version") 20))
(check 'external-caller-selects-experimental21 (= (get caller-ir "schema_version") 21))
(define calls (nodes caller-ir "external_contract_call"))
(check 'original-call-has-one-owner (= (length calls) 1))
(define call (car calls))
(check 'raw-selected-entrypoint (equal? (get call "circuit") "transfer"))
(check 'original-receiver-cell
  (let ([receiver (get call "receiver")])
    (and (kind? receiver "cell_read")
         (equal? (get receiver "field") "callee")
         (= (get receiver "index") 0))))
(check 'original-argument-once
  (equal? (get call "arguments") '#((("kind" . "parameter") ("name" . "amount")))))
(define declaration (get call "declaration"))
(check 'raw-interface-name (equal? (get declaration "name") "Callee"))
(define circuits (vector->list (get declaration "circuits")))
(check 'complete-interface-preserves-valid-sibling
  (equal? (map (lambda (c) (get c "name")) circuits) '("transfer" "decoy")))
(define uint64 '(("kind" . "unsigned") ("max" . "18446744073709551615")))
(for-each
  (lambda (circuit)
    (check 'raw-purity-is-not-a-proof-flag (eq? (get circuit "declared_pure") #f))
    (check 'complete-parameter-types (equal? (get circuit "parameter_types") (vector uint64)))
    (check 'complete-result-type (equal? (get circuit "result_type") uint64)))
  circuits)
(define receiver-field
  (find (lambda (field) (equal? (get field "id") "callee"))
        (vector->list (get caller-ir "ledger_fields"))))
(check 'receiver-keeps-exact-nominal-reference-type
  (equal? (get declaration "reference_type") (get (get receiver-field "declaration") "ty")))
(define pay
  (find (lambda (circuit) (equal? (get circuit "name") "pay"))
        (vector->list (get caller-ir "stateful_circuits"))))
(check 'no-duplicated-action-owner (equal? (get pay "actions") '#()))
(check 'result-and-following-effects-share-one-lexical-owner
  (kind? (get pay "return_value") "effectful"))
(define body (get (get pay "return_value") "body"))
(check 'call-result-is-bound-before-payments (kind? body "let"))
(define bindings (get body "bindings"))
(check 'single-original-result-binding
  (and (= (vector-length bindings) 1)
       (equal? (get (vector-ref bindings 0) "value") call)))
(check 'payments-follow-the-call-in-the-same-scope
  (kind? (get body "result") "sequence"))
(check 'payments-remains-single-effect (= (length (nodes caller-ir "counter_increment")) 1))
(check 'not-a-local-call (null? (nodes caller-ir "call")))
(check 'not-a-user-witness (null? (nodes caller-ir "witness_call")))
(define info (read-json-file (string-append target "/Callee/compiler/contract-info.json")))
(check 'actual-proof-metadata-bytes-match-consumer-corpus
  (equal? (file-bytes (string-append target "/Callee/compiler/contract-info.json"))
          (file-bytes (string-append consumer-corpus "callee-info-v3.json"))))
(check 'actual-proof-requirement-is-separate-metadata
  (for-all (lambda (circuit) (eq? (get circuit "proof") #t))
           (vector->list (get info "circuits"))))

;; This supplemental probe is not a replacement for an upstream fixture.
;; Exercise a parameter receiver, generic signatures and a raw mixed-case
;; selector. Contract-type purity refusals remain separate from actual proof
;; metadata; the raw flag must never authenticate an installed operation.
(define remote-source (string-append target "/Remote.compact"))
(call-with-output-file remote-source
  (lambda (port)
    (display "import CompactStandardLibrary;\nexport ledger calls: Counter;\nexport circuit receiveValues(value: Vector<2, Uint<8>>): [Boolean, Bytes<4>] {\n  calls.increment(1);\n  return [true, default<Bytes<4>>];\n}\nexport circuit look(value: Boolean): Boolean {\n  calls.increment(1);\n  return value;\n}\n" port)))
(define probe (string-append target "/transport-probe.compact"))
(call-with-output-file probe
  (lambda (port)
    (display "import CompactStandardLibrary;\ncontract Remote {\n  circuit receiveValues(value: Vector<2, Uint<8>>): [Boolean, Bytes<4>];\n  circuit look(value: Boolean): Boolean;\n}\nexport circuit transport(remote: Remote, value: Vector<2, Uint<8>>): [Boolean, Bytes<4>] {\n  return disclose(remote).receiveValues(disclose(value));\n}\n" port)))
(parameterize ([feature-zkir-v3 #t] [compile-contract-statements #t]
               [emit-rust-ir #t] [skip-ts #t] [skip-zk #t])
  ;; Compile the actual implementation metadata; do not fabricate a dependency
  ;; descriptor merely to make the interface probe pass.
  (compile-source remote-source (string-append target "/Remote"))
  (compile-source probe (string-append target "/probe"))
  (compile-source callee (string-append target "/Callee-after-external")))
(define probe-ir (read-json-file (string-append target "/probe/contract/compact-rust-ir.json")))
(define probe-calls (nodes probe-ir "external_contract_call"))
(check 'generic-call-is-not-fixture-allowlisted (= (length probe-calls) 1))
(define probe-call (car probe-calls))
(check 'parameter-receiver-once
  (equal? (get probe-call "receiver") '(("kind" . "parameter") ("name" . "remote"))))
(check 'raw-selector-is-not-a-rust-identifier
  (equal? (get probe-call "circuit") "receiveValues"))
(define probe-members (vector->list (get (get probe-call "declaration") "circuits")))
(check 'complete-interface-keeps-legal-purity-flags
  (equal? (map (lambda (member) (get member "declared_pure")) probe-members) '(#f #f)))
(define probe-circuit (vector-ref (get probe-ir "stateful_circuits") 0))
(check 'generic-parameter-type-is-preserved
  (and (not (equal? (get (car probe-members) "parameter_types") (vector uint64)))
       (equal? (get (car probe-members) "parameter_types")
               (vector (get (vector-ref (get probe-circuit "parameters") 1) "ty")))))
(check 'generic-result-type-is-preserved
  (and (not (equal? (get (car probe-members) "result_type") uint64))
       (equal? (get (car probe-members) "result_type") (get probe-circuit "result"))))
;; Alias lookup must agree with the frontend's already accepted receiver type.
;; Keep the established type-ir carrier; aliases confer no invocation authority.
(for-each
  (lambda (nominal?)
    (let* ([name (if nominal? "nominal-alias" "transparent-alias")]
           [source (string-append target "/" name ".compact")]
           [output (string-append target "/" name)])
      (call-with-output-file source
        (lambda (port)
          (display "import CompactStandardLibrary;\ncontract Remote {\n  circuit receiveValues(value: Vector<2, Uint<8>>): [Boolean, Bytes<4>];\n  circuit look(value: Boolean): Boolean;\n}\n" port)
          (when nominal? (display "new " port))
          (display "type RemoteAlias = Remote;\nexport circuit transport(remote: RemoteAlias, value: Vector<2, Uint<8>>): [Boolean, Bytes<4>] {\n  return disclose(remote).receiveValues(disclose(value));\n}\n" port)))
      (parameterize ([feature-zkir-v3 #t] [compile-contract-statements #t]
                     [emit-rust-ir #t] [skip-ts #t] [skip-zk #t])
        (compile-source source output))
      (let* ([ir (read-json-file (string-append output "/contract/compact-rust-ir.json"))]
             [calls (nodes ir "external_contract_call")]
             [circuit (vector-ref (get ir "stateful_circuits") 0)])
        (check name (= (length calls) 1))
        (let ([declaration (get (car calls) "declaration")])
          (check 'alias-resolves-complete-underlying-interface
            (and (equal? (get declaration "name") "Remote")
                 (equal? (get declaration "circuits")
                         (get (get probe-call "declaration") "circuits"))))
          (check 'alias-reference-carrier-matches-parameter
            (equal? (get declaration "reference_type")
                    (get (vector-ref (get circuit "parameters") 0) "ty")))))))
  '(#f #t))
(define callee-after-ir
  (read-json-file (string-append target "/Callee-after-external/contract/compact-rust-ir.json")))
;; A shared compiler process advances its temporary identifier supply. Exact
;; ordinary-output byte parity is checked separately in fresh processes.
(check 'ordinary20-schema-restored-after-external-program
  (and (= (get callee-after-ir "schema_version") 20)
       (null? (nodes callee-after-ir "external_contract_call"))
       (equal? (get callee-after-ir "ledger_fields") (get callee-ir "ledger_fields"))))
(define pure-probe (string-append target "/pure-interface.compact"))
(call-with-output-file pure-probe
  (lambda (port)
    (display "import CompactStandardLibrary;\ncontract Remote {\n  circuit receiveValues(value: Vector<2, Uint<8>>): [Boolean, Bytes<4>];\n  pure circuit look(value: Boolean): Boolean;\n}\nexport circuit transport(remote: Remote, value: Vector<2, Uint<8>>): [Boolean, Bytes<4>] {\n  return disclose(remote).receiveValues(disclose(value));\n}\n" port)))
(define pure-refusal
  (guard (condition [else (format-condition condition)])
    (parameterize ([feature-zkir-v3 #t] [compile-contract-statements #t]
                   [emit-rust-ir #t] [skip-ts #t] [skip-zk #t])
      (generate-everything pure-probe (string-append target "/pure-interface")))
    #f))
;; This is the current fork's private-profile boundary, not a claim that the
;; pinned mainstream producer rejects the declaration through the same route.
(check 'current-private-profile-pure-interface-refusal
  (and (string? pure-refusal) (contains? pure-refusal "cannot be declared pure")))
(define private-probe (string-append target "/private-receiver.compact"))
(call-with-output-file private-probe
  (lambda (port)
    (display "import CompactStandardLibrary;\ncontract Remote {\n  circuit receiveValues(value: Vector<2, Uint<8>>): [Boolean, Bytes<4>];\n  circuit look(value: Boolean): Boolean;\n}\nexport circuit transport(remote: Remote, value: Vector<2, Uint<8>>): [Boolean, Bytes<4>] {\n  return remote.receiveValues(disclose(value));\n}\n" port)))
(define private-refusal
  (guard (condition
           [else (apply string-append (format-condition condition)
                        (map format-condition (pending-conditions)))])
    (parameterize ([feature-zkir-v3 #t] [compile-contract-statements #t]
                   [emit-rust-ir #t] [skip-ts #t] [skip-zk #t])
      (generate-everything private-probe (string-append target "/private-receiver")))
    #f))
(check 'contract-address-disclosure-remains-explicit
  (and (string? private-refusal)
       (contains? private-refusal "contract call contract reference might disclose the witness value")))

;; These are the original source refusals. Private transport does not open a
;; public call route, and a declared same-shape sibling is not an unknown name.
(for-each
  (lambda (v3?)
    (define refusal
      (guard (condition [else (format-condition condition)])
        (parameterize ([feature-zkir-v3 v3?] [compile-contract-statements #f]
                       [skip-zk #t] [emit-rust-ir #t])
          (generate-everything caller
            (string-append target (if v3? "/ordinary-v3" "/ordinary-v2"))))
        #f))
    (check 'ordinary-call-route-remains-closed
      (and (string? refusal) (contains? refusal "cross-contract calls are not yet supported"))))
  '(#t #f))
(printf "External contract call IR: ~d checks passed; invocation/proof admission remains unavailable.\n" checks)
