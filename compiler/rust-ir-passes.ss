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

;;; The Rust target starts from Lnodisclose, before any TypeScript-specific
;;; pass. Scheme owns Compact semantics and emits a closed JSON domain model;
;;; compact-rust-backend constructs and prints Rust syntax from that model.

(library (rust-ir-passes)
  (export rust-ir-passes)
  (import (except (chezscheme) errorf)
          (only (config-params) feature-zkir-v3 ts-runtime-profile compile-contract-statements)
          (utils)
          (nanopass)
          (json)
          (rust-source-origins)
          (rust-vector-indices)
          (langs)
          (pass-helpers))

  (define-pass emit-rust-ir : Lnodisclose (ir) -> Lnodisclose ()
    (definitions
      (define (object . fields) (origin-object fields))

      ;; Included modules can contribute distinct ledger slots with the same
      ;; source spelling. Keep the existing Rust name for unique slots and
      ;; disambiguate only colliding spellings by their certified root index.
      (define duplicate-ledger-field-names '())
      (define all-ledger-field-names '())

      (define (rust-ledger-field-name ledger-field-name index)
        (let ([name (symbol->string (id-sym ledger-field-name))])
          (if (member name duplicate-ledger-field-names)
              (let loop ([candidate (string-append name "__compact_index_"
                                                (number->string index))])
                (if (member candidate all-ledger-field-names)
                    (loop (string-append candidate "__"))
                    candidate))
              name)))

      (define (ledger-array-names pl-array)
        (nanopass-case (Lnodisclose Public-Ledger-Array) pl-array
          [(public-ledger-array ,pl-array-elt* ...)
           (apply append
             (map (lambda (element)
                    (nanopass-case (Lnodisclose Public-Ledger-Array-Element) element
                      [,pl-array (ledger-array-names pl-array)]
                      [(,src ,ledger-field-name (,path-index* ...) ,type)
                       (list (symbol->string (id-sym ledger-field-name)))]))
                  pl-array-elt*))]))

      (define (ledger-declaration-names pelt)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(public-ledger-declaration ,pl-array ,lconstructor)
           (ledger-array-names pl-array)]
          [else '()]))

      (define (find-duplicate-ledger-names names)
        (let ([seen (make-hashtable string-hash string=?)] [duplicates '()])
          (for-each (lambda (name)
                      (if (hashtable-ref seen name #f)
                          (set! duplicates (cons name duplicates))
                          (hashtable-set! seen name #t)))
                    names)
          duplicates))

      ;; Propagate-ledger-paths emits array indices followed by typed Map
      ;; keys. A one-key suffix denotes a lookup in the selected child.
      (define (nested-map-path? path-elt*)
        (let loop ([tail path-elt*] [saw-index? #f])
          (and (pair? tail)
               (let ([element (car tail)])
                 (if (and (integer? element) (<= 0 element 14))
                     (loop (cdr tail) #t)
                     (and saw-index? (null? (cdr tail)) (not (integer? element))))))))

      (define (ledger-default-kind expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(default ,src ,type)
           (let loop ([type type])
             (nanopass-case (Lnodisclose Type) type
               [(talias ,src ,nominal? ,type-name ,type^) (loop type^)]
               [(tadt ,src ,adt-name ([,adt-formal* ,adt-arg*] ...) ,vm-expr (,adt-op* ...) (,adt-rt-op* ...))
                adt-name]
               [else #f]))]
          [else #f]))

      (define (nested-map-lookup-ir src ledger-field-name path-elt* inner inner-type lower)
        (nanopass-case (Lnodisclose Path-Element) (car (reverse path-elt*))
          [(,src^ ,type ,expr)
           (object (cons "kind" "nested_map_lookup")
                   (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                   (cons "index" (car path-elt*))
                   (cons "outer" (lower expr type src^))
                   (cons "inner" (lower inner inner-type src)))]))

      (define (secp256k1-carrier type)
        (nanopass-case (Lnodisclose Type) type
          [(talias ,src ,nominal? ,type-name ,type^) (secp256k1-carrier type^)]
          [(topaque ,src ,opaque-type)
           (and (foreign-native-type? opaque-type) opaque-type)]
          [else #f]))

      (define (same-secp256k1-carrier? type1 type2)
        (let ([carrier (secp256k1-carrier type1)])
          (and carrier (equal? carrier (secp256k1-carrier type2)))))

      (define (jubjub-cast-ir src type value)
        (object (cons "kind" "jubjub_cast")
                (cons "ty" (type-ir type src))
                (cons "value" value)))

      (define (secp256k1-cast-ir src type value)
        (object (cons "kind" "secp256k1_bytes_cast")
                (cons "ty" (type-ir type src))
                (cons "value" value)))

      (define (keccak-ir value)
        (let ([fields (list (cons "kind" "keccak256") (cons "value" value))])
          (apply object
            (if (feature-zkir-v3)
                (cons '("encoding" . "aligned") fields)
                fields))))

      ;; Source-only accessors cover Lnodisclose's supplied locations.  They do
      ;; not unparse or walk children, and do not change admission/typechecking.
      (define (expression-origin expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(quote ,src ,datum) src]
          [(var-ref ,src ,var-name) src]
          [(default ,src ,type) src]
          [(if ,src ,expr0 ,expr1 ,expr2) src]
          [(elt-ref ,src ,expr ,elt-name ,nat) src]
          [(enum-ref ,src ,type ,elt-name) src]
          [(tuple ,src ,tuple-arg* ...) src]
          [(vector ,src ,tuple-arg* ...) src]
          [(tuple-ref ,src ,expr ,kindex) src]
          [(tuple-slice ,src ,type ,expr ,kindex ,len) src]
          [(vector-ref ,src ,type ,expr ,index) src]
          [(vector-slice ,src ,type ,expr ,index ,len) src]
          [(bytes-ref ,src ,type ,expr ,index) src]
          [(bytes-slice ,src ,type ,expr ,index ,len) src]
          [(+ ,src ,mbits ,expr1 ,expr2) src]
          [(- ,src ,mbits ,expr1 ,expr2) src]
          [(* ,src ,mbits ,expr1 ,expr2) src]
          [(< ,src ,bits ,expr1 ,expr2) src]
          [(<= ,src ,bits ,expr1 ,expr2) src]
          [(> ,src ,bits ,expr1 ,expr2) src]
          [(>= ,src ,bits ,expr1 ,expr2) src]
          [(== ,src ,type ,expr1 ,expr2) src]
          [(!= ,src ,type ,expr1 ,expr2) src]
          [(map ,src ,len ,fun ,map-arg ,map-arg* ...) src]
          [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...) src]
          [(call ,src ,function-name ,expr* ...) src]
          [(new ,src ,type ,expr* ...) src]
          [(seq ,src ,expr* ... ,expr) src]
          [(let* ,src ([,local* ,expr*] ...) ,expr) src]
          [(emit-log ,src ,nat ,len ,expr) src]
          [(assert ,src ,expr ,mesg) src]
          [(secp256k1-arithmetic ,src ,arithmetic-op ,type ,expr1 ,expr2) src]
          [(jubjub-cast ,src ,type ,expr) src]
          [(secp256k1-bytes-cast ,src ,type ,expr) src]
          [(field->bytes ,src ,len ,expr) src]
          [(cast-from-bytes ,src ,type ,len ,expr) src]
          [(vector->bytes ,src ,len ,expr) src]
          [(bytes->vector ,src ,len ,expr) src]
          [(cast-from-enum ,src ,type ,type^ ,expr) src]
          [(cast-to-enum ,src ,type ,type^ ,expr) src]
          [(safe-cast ,src ,type ,type^ ,expr) src]
          [(downcast-unsigned ,src ,nat? ,nat ,expr) src]
          [(contract-call ,src ,elt-name (,expr ,type) ,expr* ...) src]
          [(return ,src ,expr) src]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...) src]))

      (define (type-origin ty)
        (nanopass-case (Lnodisclose Type) ty
          [(tboolean ,src) src]
          [(tfield ,src) src]
          [(tunsigned ,src ,nat) src]
          [(tbytes ,src ,len) src]
          [(topaque ,src ,opaque-type) src]
          [(tvector ,src ,len ,type) src]
          [(ttuple ,src ,type* ...) src]
          [(tcontract ,src ,contract-name (,elt-name* ,pure-dcl* (,type** ...) ,type*) ...) src]
          [(tstruct ,src ,struct-name (,elt-name* ,type*) ...) src]
          [(tenum ,src ,enum-name ,elt-name ,elt-name* ...) src]
          [(tadt ,src ,adt-name ([,adt-formal* ,adt-arg*] ...) ,vm-expr (,adt-op* ...) (,adt-rt-op* ...)) src]
          [(talias ,src ,nominal? ,type-name ,type) src]
          ;; tunknown and an unresolved type variable do not supply a source.
          [else #f]))

      (define (expression-origin-preserve? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) #t]
          [(seq ,src ,expr* ... ,expr) #t]
          [else #f]))

      ;; Lwithpaths keeps the field reference and final operation dot separate.
      ;; Keep the node's field origin; attach this second supplied location to
      ;; the serialized kind occurrence, without changing that kind's bytes.
      (define (expression-operation-origin expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...) src^]
          [else #f]))

      ;; Distinct lexical source IDs can share a spelling. The Rust IR uses
      ;; names as binding identities, so retain a stable unique name for every
      ;; ID in one callable (including all of its export aliases). Root formals
      ;; are reserved before any return/body emission, independent of evaluation
      ;; order. Rust-compatible spellings stay unchanged unless a collision is
      ;; encountered. Compact '$' is normalized like Rust naming::ident; later
      ;; source names resembling suffixes are checked too.
      (define current-rust-variable-names (make-parameter #f))
      (define current-rust-used-variable-names (make-parameter #f))
      (define (rust-var-name var-name)
        (let ([names (current-rust-variable-names)]
              [used (current-rust-used-variable-names)])
          (unless (and names used)
            (internal-errorf 'rust-var-name "missing callable binding environment"))
          (or (eq-hashtable-ref names var-name #f)
              (let* ([base (list->string
                             (map (lambda (char) (if (char=? char #\$) #\_ char))
                                  (string->list (symbol->string (id-sym var-name)))))]
                     [preferred (if (id-temp? var-name)
                                    (format "~a_~a" base (id-uniq var-name))
                                    base)])
                (let loop ([name preferred] [suffix 1])
                  (if (hashtable-contains? used name)
                      (loop (format "~a_Compact~a" preferred suffix) (+ suffix 1))
                      (begin
                        (hashtable-set! used name #t)
                        (eq-hashtable-set! names var-name name)
                        name)))))))

      (define (with-rust-variable-names pelt owner thunk)
        (parameterize ([current-rust-variable-names (make-eq-hashtable)]
                       [current-rust-used-variable-names (make-hashtable string-hash string=?)])
          (define (reserve-arguments args)
            (for-each (lambda (arg)
                        (nanopass-case (Lnodisclose Argument) arg
                          [(,var-name ,type) (rust-var-name var-name)]))
                      args))
          (nanopass-case (Lnodisclose Program-Element) pelt
            [(circuit ,src ,function-name (,arg* ...) ,type ,expr)
             (when (or (and (eq? owner 'pure) (id-pure? function-name))
                       (and (eq? owner 'stateful) (not (id-pure? function-name))))
               (reserve-arguments arg*))]
            [(witness ,src ,function-name (,arg* ...) ,type)
             (when (eq? owner 'witness) (reserve-arguments arg*))]
            [(public-ledger-declaration ,pl-array ,lconstructor)
             (when (eq? owner 'constructor)
               (nanopass-case (Lnodisclose Ledger-Constructor) lconstructor
                 [(constructor ,src ((,var-name* ,type*) ...) ,expr)
                  (for-each rust-var-name var-name*)]))]
            [else (void)])
          (thunk)))

      ;; Only declaration/binding names use the identifier's declaration range.
      ;; A reference keeps its expression use-site range.  Copying this string
      ;; prevents the cached spelling from aliasing metadata between sites.
      (define (sourced-rust-var-name var-name)
        (remember-rust-origin (string-copy (rust-var-name var-name))
          (id-src var-name) "identifier" "provided" #f))

      (define call-argument-types (make-eq-hashtable))
      (define function-rust-names (make-eq-hashtable))
      (define native-witness-ids (make-eq-hashtable))
      (define secp256k1-unary-natives (make-eq-hashtable))
      (define curve-group-natives (make-eq-hashtable))
      (define emitted-external-contract-call? #f)
      (define collecting-external-contract-call? (make-parameter #f))

      (define-pass collect-external-contract-calls : (Lnodisclose Expression) (ir) -> (Lnodisclose Expression) ()
        (Expression : Expression (ir) -> Expression ()
          [(contract-call ,src ,elt-name (,expr ,type) ,expr* ...)
           (collecting-external-contract-call? #t)
           ir]))

      (define (stateful-body-has-external-contract-call? expr)
        (and (feature-zkir-v3) (compile-contract-statements)
             (parameterize ([collecting-external-contract-call? #f])
               (collect-external-contract-calls expr)
               (collecting-external-contract-call?))))

      ;; Preserve the typed interface before tcontract becomes an address
      ;; carrier. This is transport metadata, not installed verifier authority;
      ;; the consumer keeps invocation unavailable until its runtime is wired.
      (define (external-contract-call-ir src circuit receiver receiver-type arguments witness-ids)
        ;; Lookup follows the frontend's alias resolution, while reference_type
        ;; below retains type-ir's existing representation of the receiver.
        (define interface-type
          (let unalias ([type receiver-type])
            (nanopass-case (Lnodisclose Type) type
              [(talias ,src^ ,nominal? ,type-name ,type) (unalias type)]
              [else type])))
        (unless (and (feature-zkir-v3) (compile-contract-statements))
          (source-errorf src "cross-contract calls are not yet supported"))
        (nanopass-case (Lnodisclose Type) interface-type
          [(tcontract ,src^ ,contract-name (,elt-name* ,pure-dcl* (,type** ...) ,type*) ...)
           (let unique ([names elt-name*])
             (unless (null? names)
               (when (memq (car names) (cdr names))
                 (source-errorf src "Rust contract interface has duplicate circuits"))
               (unique (cdr names))))
           (let select ([names elt-name*] [parameters type**])
             (cond
               [(null? names)
                (source-errorf src "Rust external call circuit is absent from its interface")]
               [(eq? (car names) circuit)
                (unless (= (length arguments) (length (car parameters)))
                  (source-errorf src "Rust external call argument count differs from its declaration"))
                (set! emitted-external-contract-call? #t)
                (object (cons "kind" "external_contract_call")
                        (cons "receiver" (stateful-expression-ir receiver src witness-ids))
                        (cons "declaration"
                              (object (cons "name" (symbol->string contract-name))
                                      (cons "reference_type" (type-ir receiver-type src))
                                      (cons "circuits"
                                            (list->vector
                                              (map (lambda (name pure? parameter-types result-type)
                                                     (object (cons "name" (symbol->string name))
                                                             (cons "declared_pure" pure?)
                                                             (cons "parameter_types"
                                                                   (list->vector
                                                                     (map (lambda (ty) (type-ir ty src))
                                                                          parameter-types)))
                                                             (cons "result_type" (type-ir result-type src))))
                                                   elt-name* pure-dcl* type** type*)))))
                        (cons "circuit" (symbol->string circuit))
                        (cons "arguments"
                              (list->vector
                                (map (lambda (arg formal-type)
                                       (stateful-typed-expression-ir arg formal-type src witness-ids))
                                     arguments (car parameters)))))]
               [else (select (cdr names) (cdr parameters))]))]
          [else (source-errorf src "Rust external call requires a typed contract interface")]))

      (define (curve-group-ir name src args lower lower-field)
        (case name
          [(ecAdd)
           (unless (= (length args) 2)
             (source-errorf src "ecAdd expects two arguments"))
           (object (cons "kind" "ec_add")
                   (cons "left" (lower (car args)))
                   (cons "right" (lower (cadr args))))]
          [(ecMul ecMulJubjubScalar secp256k1Mul secp256r1Mul curve25519Mul)
           (unless (= (length args) 2)
             (source-errorf src "ecMul expects two arguments"))
           (object (cons "kind" "ec_mul")
                   (cons "point" (lower (car args)))
                   (cons "scalar"
                         (case name
                           [(ecMul) (lower-field (cadr args))]
                           [(ecMulJubjubScalar)
                            (jubjub-cast-ir src
                              (with-output-language (Lnodisclose Type) `(tfield ,src))
                              (lower (cadr args)))]
                           [else (lower (cadr args))])))]
          [(ecMulGenerator ecMulGeneratorJubjubScalar secp256k1MulGenerator secp256r1MulGenerator curve25519MulGenerator)
           (unless (= (length args) 1)
             (source-errorf src "ecMulGenerator expects one argument"))
           (object (cons "kind" "ec_mul_generator")
                   (cons "scalar"
                         (case name
                           [(ecMulGenerator) (lower-field (car args))]
                           [(ecMulGeneratorJubjubScalar)
                            (jubjub-cast-ir src
                              (with-output-language (Lnodisclose Type) `(tfield ,src))
                              (lower (car args)))]
                           [else (lower (car args))])))]
          [else (assert cannot-happen)]))

      (define (secp256k1-unary-ir kind src args lower)
        (unless (= (length args) 1)
          (source-errorf src "foreign field or coordinate operation expects one argument"))
        (object (cons "kind" kind) (cons "value" (lower (car args)))))
      (define current-variable-types (make-parameter #f))
      ;; An inline Fold over literal unsigned items can give its reducer a
      ;; closed index domain. Key it by the analyzed item formal and scope it
      ;; only to that reducer body.
      (define current-static-fold-index-domains (make-parameter #f))
      ;; Preserve only pure, fixed byte constructors in lexical scope. A
      ;; Bytes-valued Fold source must come from this map before its item can
      ;; receive a circuit-certified index domain.
      (define current-static-byte-bindings (make-parameter #f))
      (define current-static-byte-fold-index-domains (make-parameter #f))
      ;; Only constructor predicates need infallible implicit conversions.
      ;; Keep ordinary expressions and constructor value initializers on their
      ;; existing cast transport; parameterize restores this scope afterward.
      (define current-constructor-condition? (make-parameter #f))
      (define (constructor-unsigned-coercion-ir value source-maximum target-type maximum src)
        (and (current-constructor-condition?) source-maximum
             (<= source-maximum maximum)
             (object (cons "kind" "coerce") (cons "value" value)
                     (cons "ty" (type-ir target-type src)))))
      ;; Counter amounts use the existing checked lexical action bindings.
      (define current-counter-environment (make-parameter '()))
      (define struct-shape-names '())
      (define used-struct-names '())

      ;; Module expansion can leave distinct structs with the same source
      ;; name. Use the complete field structure, including nested structs,
      ;; to choose one stable Rust name at every type and value site.
      (define (struct-rust-name source-name fields kind)
        (let* ([source-name (symbol->string source-name)]
               [fingerprint (list kind source-name fields)]
               [existing (assoc fingerprint struct-shape-names)])
          (if existing
              (cdr existing)
              (let ([assigned
                      (if (member source-name used-struct-names)
                          (let loop ([suffix 1])
                            (let ([candidate (format "~aCompact~a" source-name suffix)])
                              (if (member candidate used-struct-names)
                                  (loop (+ suffix 1))
                                  candidate)))
                          source-name)])
                (set! struct-shape-names
                      (cons (cons fingerprint assigned) struct-shape-names))
                (set! used-struct-names (cons assigned used-struct-names))
                assigned))))

      (define (kind name)
        (object (cons "kind" name)))

      ;; Keep diagnostics reproducible when the same source is compiled from
      ;; different checkout paths. A later IR slice can retain relative paths
      ;; for imports whose basenames collide.
      (define (with-source src fields)
        (remember-rust-origin (with-source-fields src fields) src "declaration" "provided" #f))

      (define (with-source-fields src fields)
        (call-with-values
          (lambda () (locate-source-object-source src #t #f))
          (case-lambda
            [() fields]
            [(ignored-path line column)
             (append fields
               (list (cons "source"
                     (object
                       (cons "file" (path-last (source-file-descriptor-path (source-object-sfd src))))
                       (cons "line" line)
                       (cons "column" column)))))])))

      (define (type-ir ty owner-src)
        (call-with-rust-origin "type" (type-origin ty) #t
          (lambda () (type-ir-value ty owner-src))))

      (define (type-ir-value ty owner-src)
        (nanopass-case (Lnodisclose Type) ty
          [(tboolean ,src) (kind "boolean")]
          [(tfield ,src) (kind "field")]
          [(topaque ,src ,opaque-type)
           (cond
             [(string=? opaque-type "JubjubScalar") (kind "jubjub_scalar")]
             [(string=? opaque-type "JubjubPoint") (kind "jubjub_point")]
             [(string=? opaque-type "Secp256k1Base") (kind "secp256k1_base")]
             [(string=? opaque-type "Secp256k1Scalar") (kind "secp256k1_scalar")]
             [(string=? opaque-type "Secp256r1Base") (kind "secp256r1_base")]
             [(string=? opaque-type "Secp256r1Scalar") (kind "secp256r1_scalar")]
             [(string=? opaque-type "Curve25519Base") (kind "curve25519_base")]
             [(string=? opaque-type "Curve25519Scalar") (kind "curve25519_scalar")]
             [(string=? opaque-type "Secp256k1Point") (kind "secp256k1_point")]
             [(string=? opaque-type "Secp256r1Point") (kind "secp256r1_point")]
             [(string=? opaque-type "Curve25519Point") (kind "curve25519_point")]
             [(string=? opaque-type "string") (kind "opaque_string")]
             [(string=? opaque-type "Uint8Array") (kind "opaque_bytes")]
             [else (source-errorf src "Rust backend does not yet support this opaque type")])]
          [(tbytes ,src ,len)
           (object (cons "kind" "bytes")
                   (cons "length" len))]
          [(tcontract ,src ,contract-name (,elt-name* ,pure-dcl* (,type** ...) ,type*) ...)
           (let ([fields
                   (vector
                     (object (cons "name" "bytes")
                             (cons "ty" (object (cons "kind" "bytes") (cons "length" 32)))))])
             (object (cons "kind" "struct")
                     (cons "name" (struct-rust-name contract-name fields 'contract))
                     (cons "fields" fields)))]
          [(tstruct ,src ,struct-name (,elt-name* ,type*) ...)
           (let ([fields
                   (list->vector
                     (map (lambda (name ty)
                            (object (cons "name" (symbol->string name))
                                    (cons "ty" (type-ir ty owner-src))))
                          elt-name* type*))])
             (object (cons "kind" "struct")
                     (cons "name" (struct-rust-name struct-name fields 'struct))
                     (cons "fields" fields)))]
          [(tenum ,src ,enum-name ,elt-name ,elt-name* ...)
           (object (cons "kind" "enum")
                   (cons "name" (symbol->string enum-name))
                   (cons "variants"
                         (list->vector (map symbol->string (cons elt-name elt-name*)))))]
          [(tunsigned ,src ,nat)
           (object (cons "kind" "unsigned")
                   (cons "max" (number->string nat)))]
          [(ttuple ,src ,type* ...)
           (if (null? type*)
               (kind "unit")
               (object (cons "kind" "tuple")
                       (cons "elements" (list->vector (map (lambda (ty) (type-ir ty owner-src)) type*)))))]
          [(tvector ,src ,len ,type)
           (object (cons "kind" "vector")
                   (cons "length" len)
                   (cons "element" (type-ir type owner-src)))]
          [(tadt ,src ,adt-name ([,adt-formal* ,adt-arg*] ...) ,vm-expr (,adt-op* ...) (,adt-rt-op* ...))
           (cond
             [(and (eq? adt-name 'Map) (= (length adt-arg*) 2))
              (object (cons "kind" "ledger_map")
                      (cons "key" (type-ir (car adt-arg*) src))
                      (cons "value" (type-ir (cadr adt-arg*) src)))]
             [(and (memq adt-name '(MerkleTree HistoricMerkleTree)) (= (length adt-arg*) 2))
              (object (cons "kind" "ledger_merkle")
                      (cons "historic" (eq? adt-name 'HistoricMerkleTree))
                      (cons "depth" (car adt-arg*))
                      (cons "ty" (type-ir (cadr adt-arg*) src)))]
             [else (source-errorf src "Rust backend does not yet support this ledger ADT type")])]
          [(talias ,src ,nominal? ,type-name ,type)
           (type-ir type owner-src)]
          [else (source-errorf owner-src "Rust backend does not yet support this Compact type")]))

      (define (tuple-argument-ir arg owner-src)
        (nanopass-case (Lnodisclose Tuple-Argument) arg
          [(single ,src ,expr) (expression-ir expr owner-src)]
          [else (source-errorf owner-src "Rust backend does not yet support tuple spreads")]))

      (define (reject-spreads tuple-arg* kind)
        (for-each
          (lambda (arg)
            (nanopass-case (Lnodisclose Tuple-Argument) arg
              [(spread ,src ,nat ,expr)
               (source-errorf src "Rust backend does not yet support ~a spreads" kind)]
              [else (void)]))
          tuple-arg*))

      (define (literal-has-spread? tuple-arg*)
        (exists (lambda (arg)
                  (nanopass-case (Lnodisclose Tuple-Argument) arg
                    [(spread ,src ,nat ,expr) #t]
                    [else #f]))
                tuple-arg*))

      ;; The source compiler has already checked every spread's width and
      ;; element type. Bind each argument in source order, then project each
      ;; spread exactly once into the flat literal expected by Rust IR. This
      ;; also evaluates a zero-width spread, which can carry a witness call.
      (define (expanded-spread-literal src tuple-arg* expected-type)
        (define (split-types type* count)
          (let loop ([type* type*] [count count] [front '()])
            (if (= count 0)
                (values (reverse front) type*)
                (if (null? type*)
                    (source-errorf src "Rust spread literal length does not match its type")
                    (loop (cdr type*) (- count 1) (cons (car type*) front))))))
        (let-values ([(target-type* vector-element)
                     (nanopass-case (Lnodisclose Type) expected-type
                       [(tvector ,src^ ,len ,type) (values (make-list len type) type)]
                       [(ttuple ,src^ ,type* ...) (values type* #f)]
                       [else (source-errorf src "Rust spread literal needs an aggregate type")])])
          (let loop ([arg* tuple-arg*] [type* target-type*]
                     [rbindings '()] [relements '()])
            (if (null? arg*)
                (begin
                  (unless (null? type*)
                    (source-errorf src "Rust spread literal length does not match its type"))
                  (let ([body (with-output-language (Lnodisclose Expression)
                                `(tuple ,src ,(reverse relements) ...))])
                    (fold-right
                      (lambda (binding expr^)
                        (let ([var-name (car binding)] [type (cadr binding)]
                              [expr (caddr binding)])
                          (with-output-language (Lnodisclose Expression)
                            `(let* ,src (((,var-name ,type) ,expr)) ,expr^))))
                      body (reverse rbindings))))
                (nanopass-case (Lnodisclose Tuple-Argument) (car arg*)
                  [(single ,src1 ,expr)
                   (let-values ([(slot rest) (split-types type* 1)])
                     (let ([var-name (make-source-id src1 'spread_single)])
                       (loop (cdr arg*) rest
                             (cons (list var-name (car slot) expr) rbindings)
                             (cons (with-output-language (Lnodisclose Tuple-Argument)
                                     `(single ,src1 (var-ref ,src1 ,var-name)))
                                   relements))))]
                  [(spread ,src1 ,nat ,expr)
                   (let-values ([(slots rest) (split-types type* nat)])
                     (let* ([var-name (make-source-id src1 'spread_vector)]
                            [type^ vector-element]
                            [type^* slots]
                            [type (if vector-element
                                      (with-output-language (Lnodisclose Type)
                                        `(tvector ,src1 ,nat ,type^))
                                      (with-output-language (Lnodisclose Type)
                                        `(ttuple ,src1 ,type^* ...)))]
                            [rprojections
                              (map (lambda (kindex)
                                     (with-output-language (Lnodisclose Tuple-Argument)
                                       `(single ,src1
                                          (tuple-ref ,src1 (var-ref ,src1 ,var-name) ,kindex))))
                                   (iota nat))])
                       (loop (cdr arg*) rest
                             (cons (list var-name type expr) rbindings)
                             (append (reverse rprojections) relements))))])))))

      ;; Circuit lowering has already checked slice bounds and reduced the
      ;; index. Use its exact original-node observation, then retain index
      ;; evaluation after the input expression for source failure ordering.
      (define (expanded-vector-slice src type expr start len index)
        (let ([input-len
                (nanopass-case (Lnodisclose Type) type
                  [(tvector ,src^ ,len^ ,type^) len^]
                  [(ttuple ,src^ ,type* ...) (length type*)]
                  [else (source-errorf src "Rust Vector slice needs a Vector or tuple input")])])
          (unless (<= (+ start len) input-len)
            (source-errorf src "Rust Vector slice index and length exceed input length"))
          (let* ([var-name (make-source-id src 'vector_slice_value)]
                 [kindex* (map (lambda (offset) (+ start offset)) (iota len))]
                 [tuple-arg*
                   (map (lambda (kindex)
                          (with-output-language (Lnodisclose Tuple-Argument)
                            `(single ,src (tuple-ref ,src (var-ref ,src ,var-name) ,kindex))))
                        kindex*)]
                 [result (with-output-language (Lnodisclose Expression)
                           `(tuple ,src ,tuple-arg* ...))])
            (if index
                (let ([index-name (make-source-id src 'vector_slice_position)]
                      [index-type (vector-index-type index '() src)])
                  (with-output-language (Lnodisclose Expression)
                    `(let* ,src (((,var-name ,type) ,expr)
                                 ((,index-name ,index-type) ,index)) ,result)))
                (with-output-language (Lnodisclose Expression)
                  `(let* ,src (((,var-name ,type) ,expr)) ,result))))))

      (define (expanded-constant-vector-slice original src type expr index len)
        (let ([start (rust-vector-index original)])
          (unless start
            (source-errorf src "Rust backend requires a constant Vector slice index"))
          (expanded-vector-slice src type expr start len index)))

      (define (maybe-nonnegative-integer-literal expr owner-src)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (maybe-nonnegative-integer-literal expr src)]
          [(quote ,src ,datum)
           (if (and (integer? datum) (<= 0 datum))
               datum
               (source-errorf src "Rust backend supports nonnegative numeric literals only"))]
          [else #f]))

      (define (field-argument-ir expr owner-src)
        (call-with-rust-origin "expression" (expression-origin expr) #t
          (lambda () (field-argument-ir-value expr owner-src)) (expression-operation-origin expr)))

      (define (field-argument-ir-value expr owner-src)
        (nanopass-case (Lnodisclose Expression) expr
          [(quote ,src ,datum)
           (if (and (integer? datum) (<= 0 datum))
               (object (cons "kind" "field_literal")
                       (cons "value" (number->string datum)))
               (source-errorf src "Rust backend Field literal must be nonnegative"))]
          [else (expression-ir expr owner-src)]))

      (define let-expression-ir
        (case-lambda
          [(local* expr* body expected-type src)
           (let-expression-ir local* expr* body expected-type src #f)]
          [(local* expr* body expected-type src source-type)
           (when (current-variable-types)
             (for-each (lambda (local)
                         (nanopass-case (Lnodisclose Argument) local
                           [(,var-name ,type)
                            (eq-hashtable-set! (current-variable-types) var-name type)]))
                       local*))
           (object (cons "kind" "let")
                   (cons "bindings"
                         (list->vector
                           (map (lambda (local value)
                                  (nanopass-case (Lnodisclose Argument) local
                                    [(,var-name ,type)
                                     (object (cons "name" (sourced-rust-var-name var-name))
                                             (cons "ty" (type-ir type src))
                                             (cons "value" (typed-expression-ir value type src)))]))
                                local* expr*)))
                   (cons "body"
                         (if expected-type
                             (typed-expression-ir body expected-type src source-type)
                             (expression-ir body src))))]))

      ;; Analysis inserts this guard for Uint subtraction. The native checked
      ;; subtraction performs the same comparison, so only this exact guard
      ;; may be folded into the arithmetic expression.
      (define (checked-unsigned-subtraction? statements tail)
        (and (= (length statements) 1)
             (nanopass-case (Lnodisclose Expression) tail
               [(- ,src ,mbits ,expr1 ,expr2)
                (and mbits
                     (nanopass-case (Lnodisclose Expression) (car statements)
                       [(assert ,src1 ,expr5 ,mesg)
                        (and (equal? mesg "result of subtraction would be negative")
                             (nanopass-case (Lnodisclose Expression) expr5
                               [(>= ,src2 ,bits ,expr3 ,expr4)
                                (and (= bits mbits)
                                     (equal? (expression-ir expr3 src)
                                             (expression-ir expr1 src))
                                     (equal? (expression-ir expr4 src)
                                             (expression-ir expr2 src)))]
                               [else #f]))]
                       [else #f]))]
               [else #f])))

      ;; Compact's Bytes-to-Field cast is little-endian and range checked;
      ;; it does not reduce an out-of-range integer modulo the field prime.
      ;; Keep this normalization closed over literal data, without evaluating
      ;; variables, calls, or effects at compile time.
      (define (literal-bytes-expression? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(quote ,src ,datum) (bytevector? datum)]
          [(vector->bytes ,src ,len (tuple ,src^ ,tuple-arg* ...))
           (andmap (lambda (arg)
                     (nanopass-case (Lnodisclose Tuple-Argument) arg
                       [(single ,src (quote ,src^ ,datum)) #t]
                       [else #f]))
                   tuple-arg*)]
          [else #f]))

      (define (literal-bytes-field-ir type len expr src)
        (define (literal-byte arg)
          (nanopass-case (Lnodisclose Tuple-Argument) arg
            [(single ,src^ ,expr^)
             (nanopass-case (Lnodisclose Expression) expr^
               [(quote ,src^^ ,datum)
                (if (and (integer? datum) (exact? datum) (<= 0 datum 255))
                    datum
                    (source-errorf src^^ "Rust Bytes-to-Field vector requires literal bytes"))]
               [else (source-errorf src^ "Rust Bytes-to-Field cast requires literal bytes")])]
            [else (source-errorf src "Rust Bytes-to-Field cast does not support vector spreads")]))
        (unless (field-carrier? type)
          (source-errorf src "Rust backend requires a Field or Uint target for a Bytes cast"))
        (let ([bytes
                (nanopass-case (Lnodisclose Expression) expr
                  [(quote ,src^ ,datum)
                   (if (bytevector? datum) datum
                       (source-errorf src^ "Rust Bytes-to-Field cast requires literal bytes"))]
                  [(vector->bytes ,src^ ,len^ ,expr^)
                   (unless (= len len^)
                     (source-errorf src^ "Rust Bytes-to-Field literal length mismatch"))
                   (nanopass-case (Lnodisclose Expression) expr^
                     [(tuple ,src^^ ,tuple-arg* ...)
                      (u8-list->bytevector (map literal-byte tuple-arg*))]
                     [else (source-errorf src^ "Rust Bytes-to-Field cast requires a literal byte vector")])]
                  [else (source-errorf src "Rust Bytes-to-Field cast requires literal bytes")])])
          (unless (= len (bytevector-length bytes))
            (source-errorf src "Rust Bytes-to-Field literal length mismatch"))
          (let ([value
                  (let loop ([index (- len 1)] [value 0])
                    (if (< index 0) value
                        (loop (- index 1) (+ (* value 256) (bytevector-u8-ref bytes index)))))])
            (unless (field? value)
              (source-errorf src "Bytes-to-Field literal exceeds maximum value ~a of Field type" (max-field)))
            (object (cons "kind" "field_literal")
                    (cons "value" (number->string value))))))

      (define (kernel-operation-ir ledger-op expr* type* type src lower)
        (define (arity! count)
          (unless (and (= (length expr*) count) (= (length type*) count))
            (source-errorf src "Rust Kernel operation ~a has an unexpected argument count" ledger-op)))
        (case ledger-op
          [(self)
           (arity! 0)
           (object (cons "kind" "kernel_self") (cons "ty" (type-ir type src)))]
          [(claimZswapNullifier claimZswapCoinSpend claimZswapCoinReceive)
           (arity! 1)
           (object (cons "kind" "kernel_claim")
                   (cons "claim" (case ledger-op [(claimZswapNullifier) "nullifier"] [(claimZswapCoinSpend) "coin_spend"] [else "coin_receive"]))
                   (cons "value" (lower (car expr*) (car type*))))]
          [(mintShielded)
           (arity! 2)
           (object (cons "kind" "kernel_mint_shielded")
                   (cons "domain" (lower (car expr*) (car type*)))
                   (cons "amount" (lower (cadr expr*) (cadr type*))))]
          [(mintUnshielded incUnshieldedInputs incUnshieldedOutputs)
           (arity! 2)
           (object (cons "kind" "kernel_unshielded_effect")
                   (cons "effect" (case ledger-op
                                    [(mintUnshielded) "mint"]
                                    [(incUnshieldedInputs) "inputs"]
                                    [else "outputs"]))
                   (cons "key" (lower (car expr*) (car type*)))
                   (cons "amount" (lower (cadr expr*) (cadr type*))))]
          [(claimUnshieldedCoinSpend)
           (arity! 3)
           (object (cons "kind" "kernel_unshielded_effect")
                   (cons "effect" "claim")
                   (cons "key" (lower (car expr*) (car type*)))
                   (cons "recipient" (lower (cadr expr*) (cadr type*)))
                   (cons "amount" (lower (caddr expr*) (caddr type*))))]
          [(balance)
           (arity! 1)
           (object (cons "kind" "kernel_balance")
                   (cons "token" (lower (car expr*) (car type*))))]
          [(balanceLessThan balanceGreaterThan)
           (arity! 2)
           (object (cons "kind" (if (eq? ledger-op 'balanceLessThan)
                                    "kernel_balance_less_than"
                                    "kernel_balance_greater_than"))
                   (cons "token" (lower (car expr*) (car type*)))
                   (cons "amount" (lower (cadr expr*) (cadr type*))))]
          [(blockTimeLessThan blockTimeGreaterThan)
           (unless (and (feature-zkir-v3)
                        (eq? (ts-runtime-profile) 'released-0.21.0))
             (source-errorf src "Rust backend does not yet support Kernel operation ~a" ledger-op))
           (arity! 1)
           (object (cons "kind" (if (eq? ledger-op 'blockTimeLessThan)
                                    "kernel_block_time_less_than"
                                    "kernel_block_time_greater_than"))
                   (cons "bound" (lower (car expr*) (car type*))))]
          [else (source-errorf src "Rust backend does not yet support Kernel operation ~a" ledger-op)]))

      (define (expression-ir expr owner-src)
        (call-with-rust-origin "expression" (expression-origin expr)
          (expression-origin-preserve? expr)
          (lambda () (expression-ir-value expr owner-src)) (expression-operation-origin expr)))

      ;; Only an if in discarded sequence-step position needs a Unit branch
      ;; join. An inlined lambda returning a default Field is represented as
      ;; an empty let around a Field literal. This restricted shape gives a
      ;; checked binding type for evaluating that value before discarding it;
      ;; other source expressions retain the existing sequence-step refusal.
      (define (literal-field-ir? value)
        (let ([kind^ (assoc "kind" value)])
          (and kind^
               (cond
                 [(equal? (cdr kind^) "field_literal") #t]
                 [(equal? (cdr kind^) "let")
                  (let ([bindings (assoc "bindings" value)]
                        [body (assoc "body" value)])
                    (and bindings (vector? (cdr bindings))
                         (zero? (vector-length (cdr bindings)))
                         body (literal-field-ir? (cdr body))))]
                 [else #f]))))

      (define (discarded-field-ir src value)
        (let ([name (make-source-id src 'discarded_field)])
          (object (cons "kind" "let")
                  (cons "bindings"
                    (vector (object (cons "name" (sourced-rust-var-name name))
                                    (cons "ty" (kind "field"))
                                    (cons "value" value))))
                  (cons "body" (kind "unit")))))

      (define (discarded-expression-ir expr owner-src)
        (nanopass-case (Lnodisclose Expression) expr
          [(if ,src ,expr0 ,expr1 ,expr2)
           (call-with-rust-origin "expression" (expression-origin expr)
             (expression-origin-preserve? expr)
             (lambda ()
               (object (cons "kind" "if")
                       (cons "condition" (expression-ir expr0 src))
                       (cons "then" (discarded-expression-ir expr1 src))
                       (cons "otherwise" (discarded-expression-ir expr2 src))))
             (expression-operation-origin expr))]
          [else
           (let ([value (expression-ir expr owner-src)])
             (if (literal-field-ir? value)
                 (discarded-field-ir owner-src value)
                 value))]))

      (define (sequence-step-ir expr owner-src)
        (nanopass-case (Lnodisclose Expression) expr
          [(if ,src ,expr0 ,expr1 ,expr2)
           (discarded-expression-ir expr owner-src)]
          [else (expression-ir expr owner-src)]))

      ;; Rust's existing type-ir erases numeric aliases to the same carrier.
      ;; Use the bridge's shared analyzed-bound query for typed expressions and
      ;; cast annotations too; do not mistake an aliased Uint for a new value.
      (define (unsigned-canonical-type type)
        (let ([maximum (rust-unsigned-maximum type)])
          (if maximum
              (with-output-language (Lnodisclose Type)
                `(tunsigned ,(type-origin type) ,maximum))
              type)))

      ;; Compact resolves nominal identity before this pass. Boolean aliases
      ;; share the same Rust carrier, so their checked casts are identity.
      (define (boolean-carrier? type)
        (nanopass-case (Lnodisclose Type) type
          [(tboolean ,src) #t]
          [(talias ,src ,nominal? ,type-name ,type^) (boolean-carrier? type^)]
          [else #f]))

      (define (field-carrier? type)
        (nanopass-case (Lnodisclose Type) type
          [(tfield ,src) #t]
          [(talias ,src ,nominal? ,type-name ,type^) (field-carrier? type^)]
          [else #f]))

      (define (bytes-cast-ir src type len expr lower)
        (cond
          [(rust-unsigned-maximum type) =>
           (lambda (maximum)
             (object (cons "kind" "bytes_to_uint")
                     (cons "value" (lower expr))
                     (cons "max" (number->string maximum))))]
          [(and (field-carrier? type) (not (literal-bytes-expression? expr)))
           (object (cons "kind" "bytes_to_field")
                   (cons "value" (lower expr)))]
          [else (literal-bytes-field-ir type len expr src)]))

      (define (field-to-bytes-ir src len expr lower)
        (if (= len 32)
            (object (cons "kind" "field_to_bytes32")
                    (cons "value" (lower expr)))
            (or (nanopass-case (Lnodisclose Expression) expr
                  [(safe-cast ,src^ ,type ,type^ ,expr^)
                   (let ([maximum (rust-unsigned-maximum type^)])
                     (and maximum
                          (object (cons "kind" (if (<= (integer-length maximum) 128)
                                                   "uint_to_bytes"
                                                   "wide_uint_to_bytes"))
                                  (cons "value" (lower expr^))
                                  (cons "length" len))))]
                  [else #f])
                ;; The pinned Field cast targets Bytes<4>. Check that the
                ;; canonical value fits before encoding its four little-endian
                ;; bytes; slicing the 32-byte representation would incorrectly
                ;; accept an overflowing Field. Keep other direct widths on
                ;; the explicit refusal path.
                (and (= len 4)
                     (object (cons "kind" "uint_to_bytes")
                             (cons "value"
                                   (object (cons "kind" "bytes_to_uint")
                                           (cons "value"
                                                 (object (cons "kind" "field_to_bytes32")
                                                         (cons "value" (lower expr))))
                                           (cons "max" "4294967295")))
                             (cons "length" 4)))
                (source-errorf src "Rust backend supports Field-to-Bytes<32> casts only"))))

      ;; Checked nominal casts on products leave the generated carrier
      ;; unchanged. Compare both Rust types before dropping the cast.
      (define (nominal-product-type? type)
        (nanopass-case (Lnodisclose Type) type
          [(talias ,src ,nominal? ,type-name ,type^)
           (let loop ([type type^])
             (nanopass-case (Lnodisclose Type) type
               [(talias ,src ,nominal? ,type-name ,type^) (loop type^)]
               [(tstruct ,src ,struct-name (,elt-name* ,type*) ...) #t]
               [(ttuple ,src ,type* ...) #t]
               [(tvector ,src ,len ,type^) #t]
               [else #f]))]
          [else #f]))

      (define (same-product-carrier? type type^ src)
        (and (or (nominal-product-type? type) (nominal-product-type? type^))
             (equal? (type-ir type src) (type-ir type^ src))))

      (define (enum-carrier? type)
        (nanopass-case (Lnodisclose Type) type
          [(tenum ,src ,enum-name ,elt-name ,elt-name* ...) #t]
          [(talias ,src ,nominal? ,type-name ,type^) (enum-carrier? type^)]
          [else #f]))

      (define (enum-cast-ir type src value)
        (object (cons "kind" "enum_cast")
                (cons "ty" (type-ir type src))
                (cons "value" value)))

      (define (bytes-carrier-width type)
        (nanopass-case (Lnodisclose Type) type
          [(tbytes ,src ,len) len]
          [(talias ,src ,nominal? ,type-name ,type^) (bytes-carrier-width type^)]
          [else #f]))

      ;; type-ir erases aliases to their Vector carrier. Use that carrier
      ;; for expected Vector context and cast dispatch, including reducer
      ;; Vector literals. Other alias families retain their current owners.
      (define (vector-carrier-type type)
        (let loop ([value type])
          (nanopass-case (Lnodisclose Type) value
            [(talias ,src ,nominal? ,type-name ,type^) (loop type^)]
            [(tvector ,src ,len ,type^) value]
            [else type])))

      (define (secp256k1-arithmetic-ir op left right)
        (object
          (cons "kind" (case op [(+) "add"] [(-) "subtract"] [(*) "multiply"] [else (assert cannot-happen)]))
          (cons "left" left)
          (cons "right" right)))

      ;; arithmetic-binop annotates both operands with the result bound.
      ;; For multiplication by zero that bound is smaller than an operand's;
      ;; this safe-cast is erased by the circuit pipeline, not a checked
      ;; source downcast. Keep the original operand carrier and let the
      ;; existing checked arithmetic helper validate the result. Never fold
      ;; the operand away: its evaluation and failures still occur in order.
      (define (unsigned-arithmetic-operand-ir expr src lower lower-typed)
        (nanopass-case (Lnodisclose Expression) expr
          [(safe-cast ,src^ ,type ,type^ ,expr^)
           (let ([maximum (rust-unsigned-maximum type)]
                 [source-maximum (rust-unsigned-maximum type^)])
             (if (and maximum source-maximum (< maximum source-maximum))
                 (lower-typed expr^ type^ src^)
                 (lower expr src)))]
          [else (lower expr src)]))

      (define (pure-unsigned-arithmetic-operand-ir expr src)
        (unsigned-arithmetic-operand-ir expr src expression-ir typed-expression-ir))

      (define (stateful-unsigned-arithmetic-operand-ir expr src witness-ids)
        (unsigned-arithmetic-operand-ir expr src
          (lambda (expr src) (stateful-expression-ir expr src witness-ids))
          (lambda (expr type src) (stateful-typed-expression-ir expr type src witness-ids))))

      ;; Recover the carrier used by ordinary expression lowering, without
      ;; evaluating the index or using its resolved value as a type bound.
      ;; Explicit analyzed types stay intact; bare arithmetic has only mbits
      ;; here, so its unused evaluation binding retains that native carrier.
      (define (vector-index-type index locals owner-src)
        (nanopass-case (Lnodisclose Expression) index
          [(quote ,src ,datum)
           (with-output-language (Lnodisclose Type) `(tunsigned ,src ,datum))]
          [(var-ref ,src ,var-name)
           (let ([local (assq var-name locals)])
             (if local (cdr local)
                 (let ([types (current-variable-types)])
                   (or (and types (eq-hashtable-ref types var-name #f))
                       (source-errorf src "Rust backend has no type for this constant Vector index binding")))))]
          [(safe-cast ,src ,type ,type^ ,expr) type]
          [(downcast-unsigned ,src ,nat? ,nat ,expr)
           (with-output-language (Lnodisclose Type) `(tunsigned ,src ,nat))]
          [(if ,src ,expr0 ,expr1 ,expr2) (vector-index-type expr1 locals src)]
          [(+ ,src ,mbits ,expr1 ,expr2)
           (with-output-language (Lnodisclose Type) `(tunsigned ,src ,(- (expt 2 mbits) 1)))]
          [(- ,src ,mbits ,expr1 ,expr2)
           (with-output-language (Lnodisclose Type) `(tunsigned ,src ,(- (expt 2 mbits) 1)))]
          [(* ,src ,mbits ,expr1 ,expr2)
           (with-output-language (Lnodisclose Type) `(tunsigned ,src ,(- (expt 2 mbits) 1)))]
          [(seq ,src ,expr* ... ,expr) (vector-index-type expr locals src)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (vector-index-type expr
             (append (map (lambda (local)
                            (nanopass-case (Lnodisclose Argument) local
                              [(,var-name ,type) (cons var-name type)])) local*) locals) src)]
          [else (source-errorf owner-src
                  "Rust backend cannot preserve evaluation of this constant Vector index")]))

      (define (resolved-vector-expression original src type expr index)
        (let ([kindex (rust-vector-index original)])
          (unless kindex
            (source-errorf src "Rust backend has no unique constant-valued Vector index for this occurrence"))
          ;; A known numeric result does not prove successful evaluation:
          ;; multiplication by zero can retain a failing subtraction guard.
          ;; Keep the first failure supplied by the same circuit evaluator.
          ;; Total constant arithmetic with proven guards needs no runtime
          ;; arithmetic support (including wide constant index arithmetic).
          ;; An unavailable/conflicting guard fact instead retains evaluation.
          ;; The admitted grammar's only failure is its canonical subtraction
          ;; guard: unsigned addition/multiplication cannot overflow the
          ;; analyzed result, and genuine checked downcasts are not admitted.
          (let ([guard (rust-vector-index-guard-state original)])
            (cond
            [(eq? guard 'safe)
             (with-output-language (Lnodisclose Expression)
               `(tuple-ref ,src ,expr ,kindex))]
            [(pair? guard)
             (let ([var-name (make-source-id src 'vector_index_value)]
                   [guard-src (car guard)] [message (cdr guard)])
               (with-output-language (Lnodisclose Expression)
                 `(let* ,src (((,var-name ,type) ,expr))
                    (seq ,src (assert ,guard-src (quote ,guard-src #f) ,message)
                      (tuple-ref ,src (var-ref ,src ,var-name) ,kindex)))))]
            [else
             (let ([var-name (make-source-id src 'vector_index_value)]
                   [index-name (make-source-id src 'vector_index_position)]
                   [index-type (vector-index-type index '() src)])
               (with-output-language (Lnodisclose Expression)
                 `(let* ,src (((,var-name ,type) ,expr)
                              ((,index-name ,index-type) ,index))
                    (tuple-ref ,src (var-ref ,src ,var-name) ,kindex))))]))))

      (define (literal-fold-index-domain expr len item-type)
        (define (literal arg)
          (nanopass-case (Lnodisclose Tuple-Argument) arg
            [(single ,src ,expr^)
             (nanopass-case (Lnodisclose Expression) expr^
               [(quote ,src^ ,datum)
                (and (integer? datum) (exact? datum) (>= datum 0) datum)]
               [else #f])]
            [else #f]))
        (let ([maximum (rust-unsigned-maximum item-type)])
          (and maximum (> len 0) (<= len 10)
               (nanopass-case (Lnodisclose Expression) expr
                 [(tuple ,src ,tuple-arg* ...)
                  (let ([indices (map literal tuple-arg*)])
                    (and (= (length indices) len)
                         (for-all (lambda (index) (and index (<= index maximum))) indices)
                         (cons maximum indices)))]
                 [else #f]))))

      (define (literal-byte-binding-value expr bindings)
        (define (byte expr)
          (nanopass-case (Lnodisclose Expression) expr
            [(quote ,src ,datum)
             (and (integer? datum) (exact? datum) (<= 0 datum 255) datum)]
            [(safe-cast ,src ,type ,type^ ,expr^)
             (let ([target (rust-unsigned-maximum type)]
                   [source (rust-unsigned-maximum type^)]
                   [value (byte expr^)])
               (and target source value (<= value source target) value))]
            [else #f]))
        (define (part arg)
          (nanopass-case (Lnodisclose Tuple-Argument) arg
            [(single ,src ,expr^)
             (let ([value (byte expr^)])
               (and value (list value)))]
            [(spread ,src ,nat (bytes->vector ,src^ ,len (var-ref ,src^^ ,var-name)))
             (let ([bytes (eq-hashtable-ref bindings var-name #f)])
               (and bytes (= nat len) (= (length bytes) len) bytes))]
            [else #f]))
        (nanopass-case (Lnodisclose Expression) expr
          [(vector->bytes ,src ,len (vector ,src^ ,tuple-arg* ...))
           (and (integer? len) (exact? len) (<= 0 len 9)
                (let ([parts (map part tuple-arg*)])
                  (and (for-all (lambda (part) part) parts)
                       (let ([bytes (apply append parts)])
                         (and (= (length bytes) len) bytes)))))]
          [else #f]))

      (define (literal-byte-fold-index-domain expr len item-type)
        (let ([bindings (current-static-byte-bindings)]
              [maximum (rust-unsigned-maximum item-type)])
          (and bindings maximum (= maximum 255) (> len 0) (<= len 8)
               (nanopass-case (Lnodisclose Expression) expr
                 [(var-ref ,src ,var-name)
                  (let ([bytes (eq-hashtable-ref bindings var-name #f)])
                    (and bytes (= (length bytes) len) (cons maximum bytes)))]
                 [else #f]))))

      ;; The Fold item is still a runtime formal, but an exact literal source
      ;; limits its values. Keep direct dynamic indexes refused. Both the
      ;; indexed operand and the index must be side-effect-free references;
      ;; this preserves their source evaluation order without duplicating an
      ;; effect in the conditional branches. A forged out-of-domain item fails.
      (define (static-fold-vector-operand? value type src)
        (nanopass-case (Lnodisclose Expression) value
          [(var-ref ,src^ ,var-name) #t]
          ;; A heterogeneous tuple binding is inserted as a safe-cast when
          ;; the source indexes it as a Vector. The wrapper is
          ;; pure and contains one bare reference, so each selected dispatch
          ;; arm evaluates it exactly once. Keep calls, storage reads, nested
          ;; casts and narrowing conversions outside this admission.
          [(safe-cast ,src^ ,type^ ,type^^ ,expr^)
           (and (nanopass-case (Lnodisclose Expression) expr^
                  [(var-ref ,src^^ ,var-name) #t]
                  [else #f])
                (equal? (type-ir type^ src) (type-ir (vector-carrier-type type) src))
                (nanopass-case (Lnodisclose Type) (vector-carrier-type type^)
                  [(tvector ,src^^ ,len ,type1)
                   (let ([maximum (rust-unsigned-maximum type1)])
                     (and maximum
                          (nanopass-case (Lnodisclose Type) type^^
                            [(ttuple ,src^^^ ,type* ...)
                             (and (= (length type*) len)
                                  (for-all
                                    (lambda (item)
                                      (let ([bound (rust-unsigned-maximum item)])
                                        (and bound (<= bound maximum))))
                                    type*))]
                            [else #f])))]
                  [else #f]))]
          [else #f]))

      (define (static-fold-vector-ref-ir original src type value index lower)
        (and (rust-vector-unique-source? original)
             (static-fold-vector-operand? value type src)
             (nanopass-case (Lnodisclose Expression) index
               [(var-ref ,src^ ,var-name)
                (let* ([domains (current-static-fold-index-domains)]
                          [domain (and domains (eq-hashtable-ref domains var-name #f))]
                          [width (nanopass-case (Lnodisclose Type) (vector-carrier-type type)
                                   [(tvector ,src^^^ ,len ,type^) len]
                                   [else #f])]
                          [item-maximum (nanopass-case (Lnodisclose Type) (vector-carrier-type type)
                                          [(tvector ,src^^^ ,len ,type^)
                                           (rust-unsigned-maximum type^)]
                                          [else #f])])
                     (and domain width
                          (for-all (lambda (k) (< k width)) (cdr domain))
                          ;; The same circuit evaluator that admits each
                          ;; position must have visited this exact occurrence
                          ;; once per literal item, in the same order. The
                          ;; admitted index is a bare formal, so it contains
                          ;; no hidden subtraction or assertion guard.
                          (rust-vector-domain-certified? original (cdr domain))
                          (let ([maximum (car domain)]
                                [indices (cdr domain)]
                                [name (rust-var-name var-name)])
                            (define (item) (object (cons "kind" "parameter") (cons "name" name)))
                            (define (same k)
                              (object (cons "kind" "equal")
                                      (cons "left" (item))
                                      (cons "right" (object (cons "kind" "unsigned_literal")
                                                            (cons "value" (number->string k))
                                                            (cons "max" (number->string maximum))))))
                            (define (project k)
                              (let ([selected (object (cons "kind" "tuple_index")
                                                      (cons "value" (lower value))
                                                      (cons "index" k))])
                                ;; A tuple-backed Vector retains each source
                                ;; element's narrower Uint bound in Rust IR.
                                ;; Widen the selected value to the admitted
                                ;; Vector item bound before joining the arms.
                                (nanopass-case (Lnodisclose Expression) value
                                  [(safe-cast ,src^ ,type^ ,type^^ ,expr^)
                                   (object (cons "kind" "unsigned_cast")
                                           (cons "max" (number->string item-maximum))
                                           (cons "value" selected))]
                                  [else selected])))
                            (let loop ([remaining indices])
                              (if (null? (cdr remaining))
                                  (object (cons "kind" "sequence")
                                          (cons "steps" (vector
                                            (object (cons "kind" "assert")
                                                    (cons "condition" (same (car remaining)))
                                                    (cons "message" "index outside static Fold domain"))))
                                          (cons "value" (project (car remaining))))
                                  (object (cons "kind" "if")
                                          (cons "condition" (same (car remaining)))
                                          (cons "then" (project (car remaining)))
                                          (cons "otherwise" (loop (cdr remaining)))))))))]
               [else #f])))

      (define (static-fold-bytes-ref-ir original src type value index lower)
        (and (rust-vector-unique-source? original)
             (nanopass-case (Lnodisclose Expression) index
               [(var-ref ,src^ ,var-name)
                (nanopass-case (Lnodisclose Expression) value
                  [(var-ref ,src^^ ,var-name^)
                   (let* ([domains (current-static-byte-fold-index-domains)]
                          [domain (and domains (eq-hashtable-ref domains var-name #f))]
                          [bindings (current-static-byte-bindings)]
                          [operand (and bindings (eq-hashtable-ref bindings var-name^ #f))]
                          [width (bytes-carrier-width type)])
                     (and domain operand width (= (length operand) width)
                          (for-all (lambda (k) (< k width)) (cdr domain))
                          ;; Only the circuit evaluator can attest that this
                          ;; exact Bytes-ref occurrence saw every immutable
                          ;; item once and in source order.
                          (rust-vector-domain-certified? original (cdr domain))
                          (let ([maximum (car domain)]
                                [indices (cdr domain)]
                                [name (rust-var-name var-name)])
                            (define (item)
                              (object (cons "kind" "parameter") (cons "name" name)))
                            (define (same k)
                              (object (cons "kind" "equal")
                                      (cons "left" (item))
                                      (cons "right"
                                        (object (cons "kind" "unsigned_literal")
                                                (cons "value" (number->string k))
                                                (cons "max" (number->string maximum))))))
                            (define (project k)
                              (object (cons "kind" "bytes_to_uint")
                                      (cons "value"
                                        (object (cons "kind" "bytes_slice")
                                                (cons "value" (lower value))
                                                (cons "start" k)
                                                (cons "length" 1)))
                                      (cons "max" "255")))
                            (let loop ([remaining indices])
                              (if (null? (cdr remaining))
                                  (object (cons "kind" "sequence")
                                          (cons "steps" (vector
                                            (object (cons "kind" "assert")
                                                    (cons "condition" (same (car remaining)))
                                                    (cons "message" "index outside static Bytes Fold domain"))))
                                          (cons "value" (project (car remaining))))
                                  (object (cons "kind" "if")
                                          (cons "condition" (same (car remaining)))
                                          (cons "then" (project (car remaining)))
                                          (cons "otherwise" (loop (cdr remaining)))))))))]
                  [else #f])]
               [else #f])))

      (define (byte-vector-type src len)
        (with-output-language (Lnodisclose Type)
          `(tvector ,src ,len (tunsigned ,src 255))))

      (define (vector-to-bytes-ir src len value lower)
        (define (from-vector value)
          (let* ([byte-type (byte-vector-type src len)]
                 [source-value
                   (nanopass-case (Lnodisclose Expression) value
                     ;; A default<Vector<N, Uint<M>>> keeps its declared
                     ;; element bound in analyzed IR. Widen that value to
                     ;; byte elements explicitly before serialization; asking
                     ;; typed lowering to reinterpret the default as Uint<8>
                     ;; would discard its source type and fail binding.
                     [(default ,src^ ,type)
                      (object (cons "kind" "coerce")
                              (cons "value" (lower value type))
                              (cons "ty" (type-ir byte-type src)))]
                     [else (lower value byte-type)])])
            (object (cons "kind" "vector_to_bytes")
                    (cons "value" source-value)
                    (cons "length" len))))
        (define (zero-bytes? datum nat)
          (and (bytevector? datum) (= nat (bytevector-length datum))
               (let loop ([i 0])
                 (or (= i nat)
                     (and (= 0 (bytevector-u8-ref datum i))
                          (loop (+ i 1)))))))
        ;; Fixed-width serialization constructs a byte prefix followed by
        ;; literal zero padding. Preserve that shape as one checked Rust
        ;; conversion, irrespective of the declared width.
        (define (zero-padded-prefix prefix suffix)
          (nanopass-case (Lnodisclose Tuple-Argument) prefix
            [(spread ,src1 ,nat1 (bytes->vector ,src2 ,len^ ,expr))
             (and (= nat1 len^)
                  (nanopass-case (Lnodisclose Tuple-Argument) suffix
                    [(spread ,src1 ,nat2 (bytes->vector ,src2 ,len^^ (quote ,src3 ,datum)))
                     (and (= nat2 len^^) (= (+ len^ len^^) len) (zero-bytes? datum nat2)
                          (object (cons "kind" "bytes_zero_pad")
                                  (cons "value" (lower expr (with-output-language (Lnodisclose Type)
                                                              `(tbytes ,src ,len^))))
                                  (cons "length" len)))]
                    [else #f]))]
            [else #f]))
        (define (byte-chunk arg)
          (nanopass-case (Lnodisclose Tuple-Argument) arg
            [(spread ,src^ ,nat (bytes->vector ,src^^ ,len^ ,expr))
             (and (= nat len^)
                  (cons nat (lambda ()
                    (lower expr (with-output-language (Lnodisclose Type)
                                  `(tbytes ,src^ ,nat))))))]
            [else #f]))
        (define (from-chunks args)
          (let ([chunks (map byte-chunk args)])
            (and (pair? chunks) (for-all pair? chunks)
                 (= len (apply + (map car chunks)))
                 (object (cons "kind" "bytes_from_chunks")
                         (cons "value" (object (cons "kind" "tuple")
                                               (cons "elements" (list->vector
                                                 (map (lambda (chunk) ((cdr chunk))) chunks)))))
                         (cons "length" len)
                         (cons "chunk_count" (length chunks))))))
        (nanopass-case (Lnodisclose Expression) value
          [(vector ,src^ ,tuple-arg* ...)
           (or (and (= (length tuple-arg*) 2)
                    (zero-padded-prefix (car tuple-arg*) (cadr tuple-arg*)))
               (from-chunks tuple-arg*)
               (from-vector (with-output-language (Lnodisclose Expression)
                              `(tuple ,src^ ,tuple-arg* ...))))]
          [else (from-vector value)]))

      (define (bytes-slice-ir src value index length lower)
        (let ([start (maybe-nonnegative-integer-literal index src)])
          (unless start
            (source-errorf src "Rust backend requires a constant Bytes slice index"))
          (object (cons "kind" "bytes_slice")
                  (cons "value" (lower value))
                  (cons "start" start)
                  (cons "length" length))))

      (define (bytes-ref-ir original src type value index lower)
        (let ([width (bytes-carrier-width type)]
              [position (or (maybe-nonnegative-integer-literal index src)
                            (and (eq? (rust-vector-index-guard-state original) 'safe)
                                 (rust-vector-index original)))])
          (unless width
            (source-errorf src "Rust backend requires a Bytes indexing operand"))
          (unless position
            (source-errorf src "Rust backend requires a constant Bytes index"))
          (unless (< position width)
            (source-errorf src "Bytes index ~d is out of bounds for length ~d" position width))
          (object (cons "kind" "bytes_to_uint")
                  (cons "value"
                        (object (cons "kind" "bytes_slice")
                                (cons "value" (lower value))
                                (cons "start" position)
                                (cons "length" 1)))
                  (cons "max" "255"))))

      (define (unsigned-downcast-ir src unsigned-source? maximum value lower)
        (if unsigned-source?
            (object (cons "kind" "unsigned_cast")
                    (cons "max" (number->string maximum))
                    (cons "value" (lower value)))
            (object (cons "kind" "bytes_to_uint")
                    (cons "value"
                          (object (cons "kind" "field_to_bytes32")
                                  (cons "value" (lower value))))
                    (cons "max" (number->string maximum)))))

      ;; The Rust IR has one VectorMap source. Zip multiple Compact map
      ;; operands into a vector of tuples, then bind the original formals from
      ;; each tuple. Bind every operand once, in source order, including for an
      ;; empty vector: an operand can still fail before the map body is skipped.
      (define (vector-map-source-element-type source-type index src)
        (nanopass-case (Lnodisclose Type) source-type
          [(talias ,src^ ,nominal? ,type-name ,type)
           (vector-map-source-element-type type index src)]
          [(tbytes ,src^ ,len)
           (with-output-language (Lnodisclose Type) `(tunsigned ,src 255))]
          [(tvector ,src^ ,len ,type) type]
          [(ttuple ,src^ ,type* ...) (list-ref type* index)]
          [else (source-errorf src "Rust backend requires a Vector, Tuple, or Bytes map operand")]))

      (define (vector-map-projection-ir src source-name index element-type formal-type)
        (let* ([projection
                 (with-output-language (Lnodisclose Expression)
                   `(tuple-ref ,src (var-ref ,src ,source-name) ,index))]
               [value (typed-expression-ir projection element-type src)]
               [actual (type-ir element-type src)]
               [target (type-ir formal-type src)])
          (if (equal? actual target)
              value
              (object (cons "kind" "coerce") (cons "value" value) (cons "ty" target)))))

      (define (unary-vector-map-source-ir src len expr source-type formal-type)
        (let* ([bytes? (bytes-carrier-width source-type)]
               [carrier (if bytes? (byte-vector-type src len) source-type)]
               [value (typed-expression-ir expr source-type src)]
               [normalized (if bytes?
                               (object (cons "kind" "bytes_to_vector")
                                       (cons "value" value) (cons "length" len))
                               value)]
               [target (with-output-language (Lnodisclose Type)
                         `(tvector ,src ,len ,formal-type))])
          (if (or (and (zero? len) (not bytes?))
                  (equal? (type-ir carrier src) (type-ir target src)))
              normalized
              (object (cons "kind" "coerce")
                      (cons "value" normalized) (cons "ty" (type-ir target src))))))

      (define (vector-fold-source-ir src len expr source-type item-type)
        (if (bytes-carrier-width source-type)
            (unary-vector-map-source-ir src len expr source-type item-type)
            (typed-expression-ir expr source-type src)))

      (define (multi-vector-map-ir src len arg* result-type body map-arg*)
        (unless (= (length arg*) (length map-arg*))
          (source-errorf src "Vector map argument count differs from its function arity"))
        (let* ([input*
                (map (lambda (arg map-arg)
                       (nanopass-case (Lnodisclose Argument) arg
                         [(,var-name ,type^)
                          (nanopass-case (Lnodisclose Map-Argument) map-arg
                            [(,expr1 ,type1 ,type2)
                             (list var-name type^ expr1 type1 type2)])]))
                     arg* map-arg*)]
               [source-name*
                (map (lambda (input) (make-source-id src 'vector_map_source)) input*)]
               [item-name (make-source-id src 'vector_map_item)]
               [item-type
                (object (cons "kind" "tuple")
                        (cons "elements"
                              (list->vector
                                (map (lambda (input) (type-ir (cadr input) src))
                                     input*))))]
               [source
                (object (cons "kind" "let")
                        (cons "bindings"
                              (list->vector
                                (map (lambda (name input)
                                       (object (cons "name" (sourced-rust-var-name name))
                                               (cons "ty"
                                                     (type-ir
                                                       (if (bytes-carrier-width (list-ref input 3))
                                                           (byte-vector-type src len)
                                                           (list-ref input 3)) src))
                                               (cons "value"
                                                     (let ([value
                                                             (typed-expression-ir
                                                               (list-ref input 2) (list-ref input 3) src)])
                                                       (if (bytes-carrier-width (list-ref input 3))
                                                           (object (cons "kind" "bytes_to_vector")
                                                                   (cons "value" value)
                                                                   (cons "length" len))
                                                           value)))))
                                     source-name* input*)))
                        (cons "body"
                              (object (cons "kind" "vector")
                                      (cons "element" item-type)
                                      (cons "elements"
                                            (list->vector
                                              (let loop ([index 0] [items '()])
                                                (if (= index len)
                                                    (reverse items)
                                                    (loop (+ index 1)
                                                      (cons
                                                        (object (cons "kind" "tuple")
                                                                (cons "elements"
                                                                      (list->vector
                                                                        (map
                                                                          (lambda (name input)
                                                                            (vector-map-projection-ir
                                                                              src name index
                                                                              (vector-map-source-element-type
                                                                                (list-ref input 3) index src)
                                                                              (cadr input)))
                                                                          source-name* input*))))
                                                        items)))))))))]
               [item-ref (object (cons "kind" "parameter")
                                 (cons "name" (rust-var-name item-name)))])
          (when (current-variable-types)
            (for-each
              (lambda (input)
                (eq-hashtable-set! (current-variable-types) (car input) (cadr input)))
              input*))
          (object (cons "kind" "vector_map")
                  (cons "parameter"
                        (object (cons "name" (sourced-rust-var-name item-name))
                                (cons "ty" item-type)))
                  (cons "source" source)
                  (cons "body"
                        (object (cons "kind" "let")
                                (cons "bindings"
                                      (list->vector
                                        (let loop ([index 0] [inputs input*] [items '()])
                                          (if (null? inputs)
                                              (reverse items)
                                              (let ([input (car inputs)])
                                                (loop (+ index 1) (cdr inputs)
                                                  (cons
                                                    (object (cons "name" (sourced-rust-var-name (car input)))
                                                            (cons "ty" (type-ir (cadr input) src))
                                                            (cons "value"
                                                                  (object (cons "kind" "tuple_index")
                                                                          (cons "value" item-ref)
                                                                          (cons "index" index))))
                                                    items)))))))
                                (cons "body" (typed-expression-ir body result-type src))))
                  (cons "result" (type-ir result-type src))
                  (cons "length" len))))

      (define (expression-ir-value expr owner-src)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (expression-ir expr owner-src)]
          [(var-ref ,src ,var-name)
           (object (cons "kind" "parameter")
                   (cons "name" (rust-var-name var-name)))]
          [(elt-ref ,src ,expr ,elt-name ,nat)
           (object (cons "kind" "struct_field")
                   (cons "value" (expression-ir expr src))
                   (cons "field" (symbol->string elt-name))
                   (cons "index" nat))]
          [(tuple-ref ,src ,expr ,kindex)
           (object (cons "kind" "tuple_index")
                   (cons "value" (expression-ir expr src))
                   (cons "index" kindex))]
          [(vector-ref ,src ,type ,expr^ ,index)
           (expression-ir (resolved-vector-expression expr src type expr^ index) owner-src)]
          [(enum-ref ,src ,type ,elt-name^)
           (object (cons "kind" "enum_variant")
                   (cons "ty" (type-ir type src))
                   (cons "variant" (symbol->string elt-name^)))]
          [(new ,src ,type ,expr* ...)
           (nanopass-case (Lnodisclose Type) type
             [(tstruct ,src^ ,struct-name (,elt-name* ,type*) ...)
              (unless (= (length expr*) (length type*))
                (source-errorf src "Rust struct literal field count does not match its type"))
              (object (cons "kind" "struct_literal")
                      (cons "ty" (type-ir type src))
                      (cons "fields"
                            (list->vector
                              (map (lambda (value field-type)
                                     (typed-expression-ir value field-type src))
                                   expr* type*))))]
             [else (source-errorf src "Rust backend does not yet support this struct literal")])]
          [(quote ,src ,datum)
           (cond
             [(boolean? datum)
              (object (cons "kind" "boolean") (cons "value" datum))]
             [(bytevector? datum)
              (object (cons "kind" "bytes_literal")
                      (cons "bytes"
                            (list->vector
                              (let loop ([index 0] [bytes '()])
                                (if (= index (bytevector-length datum))
                                    (reverse bytes)
                                    (loop (+ index 1)
                                          (cons (bytevector-u8-ref datum index) bytes)))))))]
             ;; infer-types assigns an unsigned literal its exact maximum.
             ;; Arithmetic operands need this case when no widening cast was
             ;; inserted (for example the 2 in a local constant `i * 2`).
             [(and (integer? datum) (<= 0 datum (max-unsigned)))
              (object (cons "kind" "unsigned_literal")
                      (cons "value" (number->string datum))
                      (cons "max" (number->string datum)))]
             [(and (integer? datum) (> datum (max-unsigned)) (field? datum))
              (object (cons "kind" "field_literal")
                      (cons "value" (number->string datum)))]
             [else (source-errorf src "Rust backend does not yet support this literal")])]
          [(default ,src ,type)
           (nanopass-case (Lnodisclose Type) type
             [(tboolean ,src^) (object (cons "kind" "boolean") (cons "value" #f))]
             [(tfield ,src^) (object (cons "kind" "field_literal") (cons "value" "0"))]
             [(tunsigned ,src^ ,nat)
              (object (cons "kind" "unsigned_literal")
                      (cons "value" "0")
                      (cons "max" (number->string nat)))]
             [else (object (cons "kind" "default")
                           (cons "ty" (type-ir type src)))])]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (or (and (boolean-carrier? type) (boolean-carrier? type^))
                      (and (field-carrier? type) (field-carrier? type^))))
           (expression-ir expr src)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (let ([width (bytes-carrier-width type)])
                    (and width (eqv? width (bytes-carrier-width type^)))))
           (expression-ir expr src)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (same-product-carrier? type type^ src))
           (expression-ir expr src)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (enum-carrier? type) (enum-carrier? type^)
                  (equal? (type-ir type src) (type-ir type^ src)))
           (expression-ir expr src)]
          [(cast-from-enum ,src ,type ,type^ ,expr)
           (enum-cast-ir type src (expression-ir expr src))]
          [(cast-to-enum ,src ,type ,type^ ,expr)
           (enum-cast-ir type src (expression-ir expr src))]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (same-secp256k1-carrier? type type^))
           (typed-expression-ir expr type^ src)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (nanopass-case (Lnodisclose Type) (vector-carrier-type (unsigned-canonical-type type))
             [(tfield ,src^)
              (let ([value (maybe-nonnegative-integer-literal expr src)])
                (if value
                    (object (cons "kind" "field_literal")
                            (cons "value" (number->string value)))
                    (nanopass-case (Lnodisclose Type) (unsigned-canonical-type type^)
                      [(tunsigned ,src1 ,nat)
                       (object (cons "kind" "field_cast")
                               (cons "value" (typed-expression-ir expr type^ src)))]
                      [else (source-errorf src "Rust backend does not yet support this Field cast")])))]
             [(tunsigned ,src^ ,nat)
              (let ([value (maybe-nonnegative-integer-literal expr src)])
                (if value
                    (begin
                      (unless (<= value nat)
                        (source-errorf src "Rust backend Uint literal exceeds its maximum"))
                      (object (cons "kind" "unsigned_literal")
                              (cons "value" (number->string value))
                              (cons "max" (number->string nat))))
                    (let ([value (typed-expression-ir expr type^ src)])
                      (or (constructor-unsigned-coercion-ir value
                            (and (current-constructor-condition?) (rust-unsigned-maximum type^))
                            type nat src)
                          (object (cons "kind" "unsigned_cast")
                                  (cons "max" (number->string nat))
                                  (cons "value" value))))))]
             [(tvector ,src^ ,len ,type1)
              (typed-expression-ir expr type src type^)]
             [(ttuple ,src^ ,type* ...)
              (typed-expression-ir expr type src type^)]
             [else (source-errorf src "Rust backend does not yet support this cast")])]
          [(secp256k1-arithmetic ,src ,arithmetic-op ,type ,expr1 ,expr2)
           (secp256k1-arithmetic-ir arithmetic-op
             (typed-expression-ir expr1 type src)
             (typed-expression-ir expr2 type src))]
          [(jubjub-cast ,src ,type ,expr)
           (jubjub-cast-ir src type (field-argument-ir expr src))]
          [(secp256k1-bytes-cast ,src ,type ,expr)
           (secp256k1-cast-ir src type (expression-ir expr src))]
          [(vector->bytes ,src ,len ,expr)
           (vector-to-bytes-ir src len expr
             (lambda (value type) (typed-expression-ir value type src)))]
          [(bytes->vector ,src ,len ,expr)
           (object (cons "kind" "bytes_to_vector")
                   (cons "value" (expression-ir expr src))
                   (cons "length" len))]
          [(bytes-slice ,src ,type ,expr ,index ,len)
           (bytes-slice-ir src expr index len (lambda (value) (expression-ir value src)))]
          [(bytes-ref ,src ,type ,expr^ ,index)
           ;; The outer expr is the exact analyzed Bytes-ref occurrence. The
           ;; operand is a distinct child and must not shadow that identity.
           (bytes-ref-ir expr src type expr^ index
             (lambda (operand) (expression-ir operand src)))]
          [(cast-from-bytes ,src ,type ,len ,expr)
           (bytes-cast-ir src type len expr (lambda (value) (expression-ir value src)))]
          [(field->bytes ,src ,len ,expr)
           (field-to-bytes-ir src len expr (lambda (value) (expression-ir value src)))]
          [(downcast-unsigned ,src ,nat? ,nat (jubjub-cast ,src^ ,type ,expr^))
           (guard (not nat?))
           (jubjub-cast-ir src
             (with-output-language (Lnodisclose Type) `(tunsigned ,src ,nat))
             (expression-ir expr^ src))]
          [(downcast-unsigned ,src ,nat? ,nat ,expr)
           (unsigned-downcast-ir src nat? nat expr
             (lambda (value) (expression-ir value src)))]
          [(tuple ,src ,tuple-arg* ...)
           (reject-spreads tuple-arg* "tuple")
           (if (null? tuple-arg*)
               (kind "unit")
               (object (cons "kind" "tuple")
                       (cons "elements"
                             (list->vector
                               (map (lambda (arg) (tuple-argument-ir arg owner-src)) tuple-arg*)))))]
          [(vector ,src ,tuple-arg* ...)
           (reject-spreads tuple-arg* "vector")
           (source-errorf src "Rust backend does not yet support this Vector construction")]
          [(map ,src ,len ,fun ,map-arg ,map-arg* ...)
           (nanopass-case (Lnodisclose Function) fun
             [(circuit ,src^ (,arg* ...) ,type ,expr)
              (if (null? map-arg*)
                  (begin
                    (unless (= (length arg*) 1)
                      (source-errorf src "Rust backend supports one formal for unary Vector map"))
                    (nanopass-case (Lnodisclose Argument) (car arg*)
                      [(,var-name ,type^)
                       (nanopass-case (Lnodisclose Map-Argument) map-arg
                         [(,expr1 ,type1 ,type2)
                          (when (current-variable-types)
                            (eq-hashtable-set! (current-variable-types) var-name type^))
                          (object (cons "kind" "vector_map")
                                  (cons "parameter"
                                        (object (cons "name" (sourced-rust-var-name var-name))
                                                (cons "ty" (type-ir type^ src))))
                                  (cons "source" (unary-vector-map-source-ir src len expr1 type1 type^))
                                  (cons "body" (typed-expression-ir expr type src))
                                  (cons "result" (type-ir type src))
                                  (cons "length" len))])]))
                  (multi-vector-map-ir src len arg* type expr (cons map-arg map-arg*)))]
             [else (source-errorf src "Rust backend supports inline Vector map functions only")])]
          [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...)
           (unless (null? map-arg*)
             (source-errorf src "Rust backend supports one iterable in Vector fold"))
           (nanopass-case (Lnodisclose Function) fun
             [(fref ,src^ ,function-name)
              (nanopass-case (Lnodisclose Map-Argument) map-arg
                [(,expr1 ,type1 ,type2)
                 (object (cons "kind" "vector_fold_call")
                         (cons "name" (rust-function-name function-name))
                         (cons "initial" (typed-expression-ir expr0 type0 src))
                         (cons "source" (vector-fold-source-ir src len expr1 type1 type2))
                         (cons "accumulator" (type-ir type0 src))
                         (cons "element" (type-ir type2 src))
                         (cons "length" len))])]
             [(circuit ,src^ (,arg* ...) ,type ,expr)
              (unless (= (length arg*) 2)
                (source-errorf src "Rust Vector fold reducer needs an accumulator and one item"))
              (let ([variable-types (if (current-variable-types)
                                        (hashtable-copy (current-variable-types) #t)
                                        (make-eq-hashtable))])
                (for-each (lambda (arg)
                            (nanopass-case (Lnodisclose Argument) arg
                              [(,var-name ,type^)
                               (eq-hashtable-set! variable-types var-name type^)])) arg*)
                (parameterize ([current-variable-types variable-types])
                  (nanopass-case (Lnodisclose Map-Argument) map-arg
                    [(,expr1 ,type1 ,type2)
                     (if (and (= len 0)
                              (nanopass-case (Lnodisclose Expression) expr1
                                [(tuple ,src2 ,tuple-arg* ...) (null? tuple-arg*)]
                                [else #f]))
                         ;; The literal empty source has no evaluation effects.
                         ;; Its element type remains Unknown, but no reducer
                         ;; call or item can occur; retain the initial value.
                         (typed-expression-ir expr0 type0 src)
                         (object (cons "kind" "vector_fold")
                                 (cons "accumulator" (argument-ir (car arg*) src))
                                 (cons "items" (vector (argument-ir (cadr arg*) src)))
                                 (cons "initial" (typed-expression-ir expr0 type0 src))
                                 (cons "sources" (vector (vector-fold-source-ir src len expr1 type1 type2)))
                                 (cons "body"
                                       (object (cons "kind" "value")
                                               (cons "value" (typed-expression-ir expr type src))))
                                 (cons "length" len)))])))]
             [else (source-errorf src "Rust backend supports named Vector fold functions only")])]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "if")
                   (cons "condition" (expression-ir expr0 src))
                   (cons "then" (expression-ir expr1 src))
                   (cons "otherwise" (expression-ir expr2 src)))]
          [(== ,src ,type ,expr1 ,expr2)
           (object (cons "kind" "equal")
                   (cons "left" (typed-expression-ir expr1 type src))
                   (cons "right" (typed-expression-ir expr2 type src)))]
          [(< ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "less")
                   (cons "left" (expression-ir expr1 src))
                   (cons "right" (expression-ir expr2 src)))]
          [(<= ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "less_equal")
                   (cons "left" (expression-ir expr1 src))
                   (cons "right" (expression-ir expr2 src)))]
          [(> ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "greater")
                   (cons "left" (expression-ir expr1 src))
                   (cons "right" (expression-ir expr2 src)))]
          [(>= ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "greater_equal")
                   (cons "left" (expression-ir expr1 src))
                   (cons "right" (expression-ir expr2 src)))]
          [(!= ,src ,type ,expr1 ,expr2)
           (object (cons "kind" "not_equal")
                   (cons "left" (typed-expression-ir expr1 type src))
                   (cons "right" (typed-expression-ir expr2 type src)))]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (let-expression-ir local* expr* expr #f src)]
          [(seq ,src ,expr* ... ,expr)
           (if (checked-unsigned-subtraction? expr* expr)
               (expression-ir expr src)
               (object (cons "kind" "sequence")
                       (cons "steps" (list->vector (map (lambda (step) (sequence-step-ir step src)) expr*)))
                       (cons "value" (expression-ir expr src))))]
          [(assert ,src ,expr ,mesg)
           (object (cons "kind" "assert")
                   (cons "condition" (expression-ir expr src))
                   (cons "message" mesg))]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (unless (or (and (eq? adt-name 'Kernel) (null? path-elt*))
                          (and (not (eq? adt-name 'Kernel)) (pair? path-elt*)
                               (for-all (lambda (index) (and (integer? index) (<= 0 index 14))) path-elt*)))
                (source-errorf src "Rust backend has an unsupported path for ~a.~a" adt-name ledger-op))
              (cond
                [(eq? adt-name 'Kernel)
                 (kernel-operation-ir ledger-op expr* type* type src
                   (lambda (arg ty) (typed-expression-ir arg ty src)))]
                [(and (eq? adt-name '__compact_Cell) (eq? ledger-op 'read) (null? expr*))
                 (object (cons "kind" "cell_read")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'read) (null? expr*))
                 (object (cons "kind" "counter_read")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'lessThan) (= (length expr*) 1))
                 (object (cons "kind" "counter_less_than")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "threshold" (typed-expression-ir (car expr*) (car type*) src)))]
                [(and (eq? adt-name 'Set) (eq? ledger-op 'member) (= (length expr*) 1))
                 (object (cons "kind" "set_member")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name 'Map) (memq ledger-op '(member lookup)) (= (length expr*) 1))
                 (object (cons "kind" (if (eq? ledger-op 'member) "map_member" "map_lookup"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [else (source-errorf src "Rust backend does not yet support this nested ledger query: ~a.~a" adt-name ledger-op)])])]
          [(call ,src ,function-name ,expr* ...)
           (let ([name (id-sym function-name)])
             (cond
               [(eq? name 'transientHash)
                (unless (= (length expr*) 1)
                  (source-errorf src "transientHash expects one argument"))
                (object (cons "kind" "transient_hash")
                        (cons "value" (expression-ir (car expr*) src)))]
               [(eq? name 'transientCommit)
                (unless (= (length expr*) 2)
                  (source-errorf src "transientCommit expects two arguments"))
               (object (cons "kind" "transient_commit")
                        (cons "value" (expression-ir (car expr*) src))
                        (cons "opening" (expression-ir (cadr expr*) src)))]
               [(eq? name 'persistentHash)
                (unless (= (length expr*) 1)
                  (source-errorf src "persistentHash expects one argument"))
               (object (cons "kind" "persistent_hash")
                        (cons "value" (expression-ir (car expr*) src)))]
               [(eq? name 'keccak256)
                (unless (= (length expr*) 1)
                  (source-errorf src "keccak256 expects one argument"))
                (keccak-ir (expression-ir (car expr*) src))]
               [(eq? name 'sha512)
                (unless (= (length expr*) 1)
                  (source-errorf src "sha512 expects one argument"))
                (object (cons "kind" "sha512")
                        (cons "value" (expression-ir (car expr*) src)))]
               [(eq? name 'persistentCommit)
                (unless (= (length expr*) 2)
                  (source-errorf src "persistentCommit expects two arguments"))
                (object (cons "kind" "persistent_commit")
                        (cons "value" (expression-ir (car expr*) src))
                        (cons "opening" (expression-ir (cadr expr*) src)))]
               [(eq? name 'degradeToTransient)
                (unless (= (length expr*) 1)
                  (source-errorf src "degradeToTransient expects one argument"))
                (object (cons "kind" "degrade_to_transient")
                        (cons "value" (expression-ir (car expr*) src)))]
               [(eq? name 'upgradeFromTransient)
                (unless (= (length expr*) 1)
                  (source-errorf src "upgradeFromTransient expects one argument"))
                (object (cons "kind" "upgrade_from_transient")
                        (cons "value" (expression-ir (car expr*) src)))]
               [(eq? name 'hashToCurve)
                (unless (= (length expr*) 1)
                  (source-errorf src "hashToCurve expects one argument"))
                (object (cons "kind" "hash_to_curve")
                        (cons "value" (expression-ir (car expr*) src)))]
               [(memq name '(jubjubPointX jubjubPointY))
                (unless (= (length expr*) 1)
                  (source-errorf src "Jubjub coordinate function expects one argument"))
                (object (cons "kind" (if (eq? name 'jubjubPointX)
                                          "jubjub_point_x"
                                          "jubjub_point_y"))
                        (cons "value" (expression-ir (car expr*) src)))]
               [(eq-hashtable-ref curve-group-natives function-name #f) =>
                (lambda (kind)
                  (curve-group-ir kind src expr*
                    (lambda (value) (expression-ir value src))
                    (lambda (value) (field-argument-ir value src))))]
               [(eq? name 'constructJubjubPoint)
                (unless (= (length expr*) 2)
                  (source-errorf src "constructJubjubPoint expects two arguments"))
                (object (cons "kind" "construct_jubjub_point")
                        (cons "x" (expression-ir (car expr*) src))
                        (cons "y" (expression-ir (cadr expr*) src)))]
               [(eq? name 'ecNeg)
                (unless (= (length expr*) 1)
                  (source-errorf src "ecNeg expects one argument"))
                (object (cons "kind" "ec_neg")
                        (cons "value" (expression-ir (car expr*) src)))]
               [(eq-hashtable-ref secp256k1-unary-natives function-name #f) =>
                (lambda (kind)
                  (secp256k1-unary-ir kind src expr* (lambda (value) (expression-ir value src))))]
               [(eq? name 'jubjubScalarFromNative)
                (unless (= (length expr*) 1)
                  (source-errorf src "jubjubScalarFromNative expects one argument"))
                (object (cons "kind" "jubjub_scalar_from_native")
                        (cons "value" (expression-ir (car expr*) src)))]
               [else
                (let ([formal-types (eq-hashtable-ref call-argument-types function-name #f)])
                  (object (cons "kind" "call")
                          (cons "name" (rust-function-name function-name))
                          (cons "arguments"
                                (list->vector
                                  (if formal-types
                                      (begin
                                        (unless (= (length expr*) (length formal-types))
                                          (source-errorf src "Rust call argument count differs from its declaration"))
                                        (map (lambda (arg formal-type)
                                               (typed-call-argument-ir arg formal-type src))
                                             expr* formal-types))
                                      (map (lambda (arg) (expression-ir arg src)) expr*))))))]))]
          [(+ ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (object (cons "kind" "unsigned_add")
                       (cons "max" (number->string (- (expt 2 mbits) 1)))
                       (cons "left" (pure-unsigned-arithmetic-operand-ir expr1 src))
                       (cons "right" (pure-unsigned-arithmetic-operand-ir expr2 src)))
               (object (cons "kind" "add")
                       (cons "left" (field-argument-ir expr1 owner-src))
                       (cons "right" (field-argument-ir expr2 owner-src))))]
          [(- ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (object (cons "kind" "unsigned_subtract")
                       (cons "max" (number->string (- (expt 2 mbits) 1)))
                       (cons "left" (pure-unsigned-arithmetic-operand-ir expr1 src))
                       (cons "right" (pure-unsigned-arithmetic-operand-ir expr2 src)))
               (object (cons "kind" "subtract")
                       (cons "left" (field-argument-ir expr1 src))
                       (cons "right" (field-argument-ir expr2 src))))]
          [(* ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (object (cons "kind" "unsigned_multiply")
                       (cons "max" (number->string (- (expt 2 mbits) 1)))
                       (cons "left" (pure-unsigned-arithmetic-operand-ir expr1 src))
                       (cons "right" (pure-unsigned-arithmetic-operand-ir expr2 src)))
               (object (cons "kind" "multiply")
                       (cons "left" (field-argument-ir expr1 src))
                       (cons "right" (field-argument-ir expr2 src))))]
          [else (source-errorf owner-src "Rust backend does not yet support this circuit expression")]))

      ;; Only literal elements are expanded: never unroll a declared Vector
      ;; length independently of the actual source syntax. Cast analysis owns
      ;; these source types; desired target types do not infer actual bounds.
      (define (literal-source-types source-type count owner-src)
        (nanopass-case (Lnodisclose Type) source-type
          [(talias ,src ,nominal? ,type-name ,type)
           (literal-source-types type count owner-src)]
          [(ttuple ,src ,type* ...)
           (unless (= (length type*) count)
             (source-errorf owner-src "Rust literal source type arity differs"))
           type*]
          [(tvector ,src ,len ,type)
           (unless (= len count)
             (source-errorf owner-src "Rust literal source Vector length differs"))
           (make-list count type)]
          [else (source-errorf owner-src "Rust literal lacks an aggregate source type")]))

      (define (typed-projection-value-ir expr expected-type source-type owner-src)
        (let ([value (expression-ir expr owner-src)])
          (if source-type
              (let ([actual (type-ir source-type owner-src)]
                    [target (type-ir expected-type owner-src)])
                (if (equal? actual target)
                    value
                    (object (cons "kind" "coerce")
                            (cons "value" value) (cons "ty" target))))
              value)))

      ;; Conditional arms already supply an outer Coerce. Preserve the original
      ;; Fold accumulator, source alias or nested cast without a new wrapper.
      (define typed-coercion-value-ir
        (case-lambda
          [(expr expected-type owner-src)
           (typed-coercion-value-ir expr expected-type owner-src #f)]
          [(expr expected-type owner-src source-type)
           (nanopass-case (Lnodisclose Expression) expr
              [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...)
               (expression-ir expr owner-src)]
              [(safe-cast ,src ,type ,type^ ,expr^)
               (expression-ir expr owner-src)]
              [(var-ref ,src ,var-name)
               (let ([actual-type (and (current-variable-types)
                                       (eq-hashtable-ref (current-variable-types) var-name #f))])
                 (if (and actual-type
                          (nanopass-case (Lnodisclose Type) actual-type
                            [(talias ,src1 ,nominal? ,type-name ,type1)
                             (nanopass-case (Lnodisclose Type) (vector-carrier-type actual-type)
                               [(tvector ,src2 ,len2 ,type2) #t]
                               [else #f])]
                            [else #f]))
                     (expression-ir expr owner-src)
                     (typed-expression-ir expr expected-type owner-src source-type)))]
              [else (typed-expression-ir expr expected-type owner-src source-type)])]))

      ;; Overload resolution can select a unique wider Vector parameter for
      ;; an explicitly typed default value. Preserve the frontend's exact
      ;; safe-cast around that default and let checked Coerce validate the
      ;; conversion at the resolved call formal. Other casts and contexts keep
      ;; their existing lowering.
      (define (typed-call-argument-ir arg formal-type owner-src)
        (nanopass-case (Lnodisclose Expression) arg
          [(safe-cast ,src ,type ,type^ ,expr)
           (nanopass-case (Lnodisclose Expression) expr
             [(default ,src^ ,type^^)
              (if (and (equal? (type-ir formal-type src)
                               (type-ir type src))
                       (equal? (type-ir type^ src)
                               (type-ir type^^ src^))
                       (not (equal? (type-ir type src)
                                    (type-ir type^ src)))
                       (vector-value-widening? type type^))
                  (object (cons "kind" "coerce")
                          (cons "value" (typed-expression-ir expr type^ src^))
                          (cons "ty" (type-ir type src)))
                  (typed-expression-ir arg formal-type owner-src))]
             [else (typed-expression-ir arg formal-type owner-src)])]
          [else (typed-expression-ir arg formal-type owner-src)]))

      (define typed-expression-ir
        (case-lambda
          [(expr expected-type owner-src)
           (typed-expression-ir expr expected-type owner-src #f)]
          [(expr expected-type owner-src source-type)
           (call-with-rust-origin "expression" (expression-origin expr) #t
             (lambda ()
               (typed-expression-ir-value expr
                 (vector-carrier-type (unsigned-canonical-type expected-type))
                 owner-src source-type))
             (expression-operation-origin expr))]))

      (define (typed-expression-ir-value expr expected-type owner-src source-type)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (typed-expression-ir expr expected-type src source-type)]
          [(bytes->vector ,src ,len ,expr)
           ;; Bytes decode to Uint<8> elements. An explicit cast can then
           ;; widen those elements; retain that checked Vector conversion in
           ;; the Rust IR instead of assigning the narrow carrier directly to
           ;; the widened binding.
           (let* ([decoded (object (cons "kind" "bytes_to_vector")
                                   (cons "value" (expression-ir expr src))
                                   (cons "length" len))]
                  [source (type-ir (byte-vector-type src len) src)]
                  [target (type-ir expected-type src)])
             (if (equal? source target)
                 decoded
                 (object (cons "kind" "coerce")
                         (cons "value" decoded)
                         (cons "ty" target))))]
          [(elt-ref ,src ,expr^ ,elt-name ,nat)
           (typed-projection-value-ir expr expected-type source-type owner-src)]
          [(tuple-ref ,src ,expr^ ,kindex)
           (typed-projection-value-ir expr expected-type source-type owner-src)]
          [(vector-ref ,src ,type ,expr^ ,index)
           (typed-projection-value-ir expr expected-type source-type owner-src)]
          [(downcast-unsigned ,src ,nat? ,nat ,expr^)
           (typed-projection-value-ir expr expected-type source-type owner-src)]
          [(safe-cast ,src ,type ,type^ ,expr^)
           ;; Nominal cast analysis can retain an inner alias-unwrapping cast.
           ;; Lower that complete cast first, then preserve its wider Vector
           ;; context instead of losing it while unwrapping the source alias.
           (let* ([value (expression-ir expr owner-src)]
                  [actual (type-ir type src)]
                  [target (type-ir expected-type src)])
             (if (and (or source-type
                          (and (equal? (cdr (assoc "kind" actual)) "vector")
                               (equal? (cdr (assoc "kind" target)) "vector")))
                      (not (equal? actual target)))
                 (object (cons "kind" "coerce") (cons "value" value) (cons "ty" target))
                 value))]
          [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...)
           ;; Lower the complete Fold at its supplied accumulator type first.
           ;; Its reducer and guards retain that type; independent existing
           ;; Coerce owners validate any declared Vector result conversion.
           (let* ([value (expression-ir expr owner-src)]
                  [actual (type-ir type0 src)]
                  [target (type-ir expected-type src)])
             (if (and (equal? (cdr (assoc "kind" target)) "vector")
                      (not (equal? actual target)))
                 (object (cons "kind" "coerce") (cons "value" value) (cons "ty" target))
                 value))]
          [(var-ref ,src ,var-name)
           ;; Constructor tuple casts carry analyzed source types down to each
           ;; child, even without a callable variable-type table. Retain that
           ;; authority for the existing checked constructor widening owner.
           ;; Ordinary expressions and value initializers keep their transport.
           (let ([actual-type (or (and (current-variable-types)
                                      (eq-hashtable-ref (current-variable-types) var-name #f))
                                 (and (current-constructor-condition?) source-type))])
             (if actual-type
                 (nanopass-case (Lnodisclose Type) expected-type
                   [(tfield ,src^)
                    (nanopass-case (Lnodisclose Type) actual-type
                      [(tunsigned ,src1 ,nat)
                       (object (cons "kind" "field_cast")
                               (cons "value" (expression-ir expr src)))]
                      [else (expression-ir expr owner-src)])]
                   [(tunsigned ,src^ ,nat)
                    (nanopass-case (Lnodisclose Type) actual-type
                      [(tunsigned ,src1 ,nat1)
                       (if (= nat nat1)
                           (expression-ir expr owner-src)
                           (let ([value (expression-ir expr src)])
                             (or (constructor-unsigned-coercion-ir
                                   value nat1 expected-type nat src)
                                 (object (cons "kind" "unsigned_cast")
                                         (cons "value" value)
                                         (cons "max" (number->string nat))))))]
                      [else (expression-ir expr owner-src)])]
                   [(tvector ,src^ ,len ,type)
                    (nanopass-case (Lnodisclose Type) actual-type
                      [(talias ,src1 ,nominal? ,type-name ,type1)
                       ;; Frontend typing retains nominal/implicit-cast authority.
                       ;; Only a Vector source carrier needs the existing Coerce;
                       ;; retain the original identity-alias IR unchanged.
                       (nanopass-case (Lnodisclose Type) (vector-carrier-type actual-type)
                         [(tvector ,src2 ,len2 ,type2)
                          (if (equal? (type-ir actual-type src)
                                      (type-ir expected-type src))
                              (expression-ir expr owner-src)
                              (object (cons "kind" "coerce")
                                      (cons "value" (expression-ir expr src))
                                      (cons "ty" (type-ir expected-type src))))]
                         [else (expression-ir expr owner-src)])]
                      [(tvector ,src1 ,len1 ,type1)
                       (object (cons "kind" "coerce")
                               (cons "value" (expression-ir expr src))
                               (cons "ty" (type-ir expected-type src)))]
                      [(ttuple ,src1 ,type* ...)
                       (object (cons "kind" "coerce")
                               (cons "value" (expression-ir expr src))
                               (cons "ty" (type-ir expected-type src)))]
                      [else (expression-ir expr owner-src)])]
                   [(ttuple ,src^ ,type* ...)
                    (nanopass-case (Lnodisclose Type) actual-type
                      [(ttuple ,src1 ,type1* ...)
                       (object (cons "kind" "coerce")
                               (cons "value" (expression-ir expr src))
                               (cons "ty" (type-ir expected-type src)))]
                      [(tvector ,src1 ,len1 ,type1)
                       (object (cons "kind" "coerce")
                               (cons "value" (expression-ir expr src))
                               (cons "ty" (type-ir expected-type src)))]
                      [else (expression-ir expr owner-src)])]
                   [else (expression-ir expr owner-src)])
                 (expression-ir expr owner-src)))]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (let-expression-ir local* expr* expr expected-type src source-type)]
          [(tuple-slice ,src ,type ,expr ,kindex ,len)
           (typed-expression-ir
             (expanded-vector-slice src type expr kindex len #f)
             expected-type src source-type)]
          [(vector-slice ,src ,type ,expr^ ,index ,len)
           (typed-expression-ir
             (expanded-constant-vector-slice expr src type expr^ index len)
             expected-type src source-type)]
          [(vector ,src ,tuple-arg* ...)
           (guard (literal-has-spread? tuple-arg*))
           (typed-expression-ir
             (expanded-spread-literal src tuple-arg* expected-type)
             expected-type src source-type)]
          [(tuple ,src ,tuple-arg* ...)
           (guard (literal-has-spread? tuple-arg*))
           (typed-expression-ir
             (expanded-spread-literal src tuple-arg* expected-type)
             expected-type src source-type)]
          [(tuple ,src ,tuple-arg* ...)
           (let ([source-type* (if source-type
                                   (literal-source-types source-type (length tuple-arg*) src)
                                   (make-list (length tuple-arg*) #f))])
             (nanopass-case (Lnodisclose Type) expected-type
               [(tvector ,src^ ,len ,type)
                (reject-spreads tuple-arg* "vector")
                (unless (= (length tuple-arg*) len)
                  (source-errorf src "Rust vector literal length does not match its type"))
                (object (cons "kind" "vector")
                        (cons "element" (type-ir type src))
                        (cons "elements"
                              (list->vector
                                (map (lambda (arg source-type)
                                       (nanopass-case (Lnodisclose Tuple-Argument) arg
                                         [(single ,src1 ,expr)
                                          (typed-expression-ir expr type src1 source-type)]
                                         [else (source-errorf src "Rust backend does not yet support vector spreads")]))
                                     tuple-arg* source-type*))))]
               [(ttuple ,src^ ,type* ...)
                (reject-spreads tuple-arg* "tuple")
                (unless (= (length tuple-arg*) (length type*))
                  (source-errorf src "Rust tuple literal length does not match its type"))
                (if (null? type*)
                    (kind "unit")
                    (object (cons "kind" "tuple")
                            (cons "elements"
                                  (list->vector
                                    (map (lambda (arg ty source-type)
                                           (nanopass-case (Lnodisclose Tuple-Argument) arg
                                             [(single ,src1 ,expr)
                                              (typed-expression-ir expr ty src1 source-type)]
                                             [else (source-errorf src "Rust backend does not yet support tuple spreads")]))
                                         tuple-arg* type* source-type*)))))]
               [else (expression-ir expr owner-src)]))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "if")
                   (cons "condition" (expression-ir expr0 src))
                   (cons "then" (object (cons "kind" "coerce")
                                        (cons "value" (typed-coercion-value-ir expr1 expected-type src source-type))
                                        (cons "ty" (type-ir expected-type src))))
                   (cons "otherwise" (object (cons "kind" "coerce")
                                             (cons "value" (typed-coercion-value-ir expr2 expected-type src source-type))
                                             (cons "ty" (type-ir expected-type src)))))]
          [(seq ,src ,expr* ... ,expr)
           (if (checked-unsigned-subtraction? expr* expr)
               (typed-expression-ir expr expected-type src source-type)
               (object (cons "kind" "sequence")
                       (cons "steps" (list->vector (map (lambda (step) (sequence-step-ir step src)) expr*)))
                       (cons "value" (typed-expression-ir expr expected-type src source-type))))]
          [(+ ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (nanopass-case (Lnodisclose Type) expected-type
                 [(tunsigned ,src^ ,nat)
                  (object (cons "kind" "unsigned_add")
                          (cons "max" (number->string nat))
                          (cons "left" (pure-unsigned-arithmetic-operand-ir expr1 src))
                          (cons "right" (pure-unsigned-arithmetic-operand-ir expr2 src)))]
                 [else (expression-ir expr owner-src)])
               (expression-ir expr owner-src))]
          [(- ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (nanopass-case (Lnodisclose Type) expected-type
                 [(tunsigned ,src^ ,nat)
                  (object (cons "kind" "unsigned_subtract")
                          (cons "max" (number->string nat))
                          (cons "left" (pure-unsigned-arithmetic-operand-ir expr1 src))
                          (cons "right" (pure-unsigned-arithmetic-operand-ir expr2 src)))]
                 [else (expression-ir expr owner-src)])
               (expression-ir expr owner-src))]
          [(* ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (nanopass-case (Lnodisclose Type) expected-type
                 [(tunsigned ,src^ ,nat)
                  (object (cons "kind" "unsigned_multiply")
                          (cons "max" (number->string nat))
                          (cons "left" (pure-unsigned-arithmetic-operand-ir expr1 src))
                          (cons "right" (pure-unsigned-arithmetic-operand-ir expr2 src)))]
                 [else (expression-ir expr owner-src)])
               (expression-ir expr owner-src))]
          [(quote ,src ,datum)
           (if (and (integer? datum) (<= 0 datum))
               (nanopass-case (Lnodisclose Type) expected-type
                 [(tunsigned ,src^ ,nat)
                  (unless (<= datum nat)
                    (source-errorf src "Rust backend Uint literal exceeds its maximum"))
                  (object (cons "kind" "unsigned_literal")
                          (cons "value" (number->string datum))
                          (cons "max" (number->string nat)))]
                 [(tfield ,src^)
                  (object (cons "kind" "field_literal")
                          (cons "value" (number->string datum)))]
                 [else (expression-ir expr owner-src)])
               (expression-ir expr owner-src))]
          [else (expression-ir expr owner-src)]))

      (define (argument-ir arg owner-src)
        (call-with-rust-origin "argument"
          (nanopass-case (Lnodisclose Argument) arg
            [(,var-name ,type) (id-src var-name)])
          #f (lambda () (argument-ir-value arg owner-src))))

      (define (argument-ir-value arg owner-src)
        (nanopass-case (Lnodisclose Argument) arg
          [(,var-name ,type)
           (object (cons "name" (sourced-rust-var-name var-name))
                   (cons "ty" (type-ir type owner-src)))]))

      (define (rust-function-name function-name)
        (or (eq-hashtable-ref function-rust-names function-name #f)
            (let ([name (id-sym function-name)])
              ;; Compact permits an import alias named _, but Rust reserves
              ;; that spelling for a pattern. Keep its lexical identity in
              ;; the source ID and give only the private Rust binding a name.
              (if (eq? name '_)
                  (format "__compact_function_underscore_~a" (id-uniq function-name))
                  (symbol->string name)))))

      (define (index-function-names pelt*)
        (let ([counts (make-eq-hashtable)])
          (for-each
            (lambda (pelt)
              (nanopass-case (Lnodisclose Program-Element) pelt
                [(circuit ,src ,function-name (,arg* ...) ,type ,expr)
                 (let ([name (id-sym function-name)])
                   (eq-hashtable-set! counts name
                     (+ 1 (eq-hashtable-ref counts name 0))))]
                [else (void)]))
            pelt*)
          (for-each
            (lambda (pelt)
              (nanopass-case (Lnodisclose Program-Element) pelt
                [(circuit ,src ,function-name (,arg* ...) ,type ,expr)
                 (when (> (eq-hashtable-ref counts (id-sym function-name) 0) 1)
                   (eq-hashtable-set! function-rust-names function-name
                     (format "__compact_function_~a_~a"
                       (id-sym function-name) (id-uniq function-name))))]
                [else (void)]))
            pelt*)))

      (define (exported-names function-name export-alist)
        (define (rust-export-name source-name)
          (if (eq? source-name '_)
              ;; The public Rust method cannot be spelled _. Avoid aliases
              ;; already exported by this source, including a user's chosen
              ;; spelling of the fallback itself.
              (let loop ([suffix 0])
                (let ([candidate (if (= suffix 0)
                                     "__compact_export_underscore"
                                     (format "__compact_export_underscore_~a" suffix))])
                  (if (ormap (lambda (entry)
                               (string=? candidate (symbol->string (car entry))))
                             export-alist)
                      (loop (+ suffix 1))
                      candidate)))
              (symbol->string source-name)))
        (fold-right
          (lambda (entry names)
            (if (eq? (cdr entry) function-name)
                (cons (rust-export-name (car entry)) names)
                names))
          '()
          export-alist))

      (define (witness-declaration-ir pelt declarations)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(witness ,src ,function-name (,arg* ...) ,type)
           (cons (with-source src
                   (object (cons "name" (rust-function-name function-name))
                           (cons "parameters" (list->vector (map (lambda (arg) (argument-ir arg src)) arg*)))
                           (cons "result" (type-ir type src))))
                 declarations)]
          [else declarations]))

      (define (witness-id-table pelt*)
        (let ([table (make-eq-hashtable)])
          (for-each
            (lambda (pelt)
              (nanopass-case (Lnodisclose Program-Element) pelt
                [(witness ,src ,function-name (,arg* ...) ,type)
                 (eq-hashtable-set! table function-name #t)]
                [else (void)]))
            pelt*)
          table))

      (define (index-native-witnesses pelt*)
        (for-each
          (lambda (pelt)
            (nanopass-case (Lnodisclose Program-Element) pelt
              [(native ,src ,function-name ,native-entry (,arg* ...) ,type)
               (when (eq? (native-entry-class native-entry) 'witness)
                 (eq-hashtable-set! native-witness-ids function-name (id-sym function-name))
                 (eq-hashtable-set! call-argument-types function-name
                   (map (lambda (arg) (nanopass-case (Lnodisclose Argument) arg [(,var-name ,type) type])) arg*)))]
              [else (void)]))
          pelt*))

      (define (index-callables pelt)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(native ,src ,function-name ,native-entry (,arg* ...) ,type)
           (let ([kind (case (native-entry-function native-entry)
                         [("__compactRuntime.secp256k1BaseNeg" "__compactRuntime.secp256k1ScalarNeg"
                           "__compactRuntime.secp256r1BaseNeg" "__compactRuntime.secp256r1ScalarNeg"
                           "__compactRuntime.curve25519BaseNeg" "__compactRuntime.curve25519ScalarNeg") "secp256k1_neg"]
                         [("__compactRuntime.secp256k1BaseInv" "__compactRuntime.secp256k1ScalarInv"
                           "__compactRuntime.secp256r1BaseInv" "__compactRuntime.secp256r1ScalarInv"
                           "__compactRuntime.curve25519BaseInv" "__compactRuntime.curve25519ScalarInv") "secp256k1_inv"]
                         [("__compactRuntime.secp256k1PointX" "__compactRuntime.secp256r1PointX" "__compactRuntime.curve25519PointX") "secp256k1_point_x"]
                         [("__compactRuntime.secp256k1PointY" "__compactRuntime.secp256r1PointY" "__compactRuntime.curve25519PointY") "secp256k1_point_y"]
                         [else #f])])
             (when kind (eq-hashtable-set! secp256k1-unary-natives function-name kind)))
           (let ([group (case (native-entry-function native-entry)
                          [("__compactRuntime.ecAdd" "__compactRuntime.secp256k1Add" "__compactRuntime.secp256r1Add" "__compactRuntime.curve25519Add") 'ecAdd]
                          [("__compactRuntime.ecMul") 'ecMul]
                          [("__compactRuntime.ecMulGenerator") 'ecMulGenerator]
                          [("__compactRuntime.ecMulJubjubScalar") 'ecMulJubjubScalar]
                          [("__compactRuntime.ecMulGeneratorJubjubScalar") 'ecMulGeneratorJubjubScalar]
                          [("__compactRuntime.secp256k1Mul") 'secp256k1Mul]
                          [("__compactRuntime.secp256r1Mul") 'secp256r1Mul]
                          [("__compactRuntime.curve25519Mul") 'curve25519Mul]
                          [("__compactRuntime.secp256k1MulGenerator") 'secp256k1MulGenerator]
                          [("__compactRuntime.secp256r1MulGenerator") 'secp256r1MulGenerator]
                          [("__compactRuntime.curve25519MulGenerator") 'curve25519MulGenerator]
                          [else #f])])
             (when group (eq-hashtable-set! curve-group-natives function-name group)))]
          [(circuit ,src ,function-name (,arg* ...) ,type ,expr)
           (eq-hashtable-set! call-argument-types function-name
             (map (lambda (arg)
                    (nanopass-case (Lnodisclose Argument) arg
                      [(,var-name ,type) type]))
                  arg*))]
          [(witness ,src ,function-name (,arg* ...) ,type)
           (eq-hashtable-set! call-argument-types function-name
             (map (lambda (arg)
                    (nanopass-case (Lnodisclose Argument) arg
                      [(,var-name ,type) type]))
                  arg*))]
          [else (void)]))

      (define (stateful-call-arguments-ir function-name expr* src witness-ids)
        (let ([formal-types (eq-hashtable-ref call-argument-types function-name #f)])
          (if formal-types
              (begin
                (unless (= (length expr*) (length formal-types))
                  (source-errorf src "Rust call argument count differs from its declaration"))
                (list->vector
                  (map (lambda (arg formal-type)
                         (object (cons "kind" "coerce")
                                 (cons "value" (stateful-expression-ir arg src witness-ids))
                                 (cons "ty" (type-ir formal-type src))))
                       expr* formal-types)))
              (list->vector
                (map (lambda (arg) (stateful-expression-ir arg src witness-ids)) expr*)))))

      (define (circuit-ir pelt export-alist circuits)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(circuit ,src ,function-name (,arg* ...) ,type ,expr)
           (let* ([names (exported-names function-name export-alist)]
                  [internal-name (rust-function-name function-name)])
             (if (id-pure? function-name)
                 (let ([variable-types (make-eq-hashtable)])
                   (for-each (lambda (arg)
                               (nanopass-case (Lnodisclose Argument) arg
                                 [(,var-name ,type)
                                  (eq-hashtable-set! variable-types var-name type)]))
                             arg*)
                   (parameterize ([current-variable-types variable-types])
                     (append
                   (map
                     (lambda (name)
                       (with-source src
                         (object (cons "name" name)
                                 (cons "parameters" (list->vector (map (lambda (arg) (argument-ir arg src)) arg*)))
                                 (cons "result" (type-ir type src))
                                 (cons "body" (typed-expression-ir expr type src)))))
                     names)
                   (if (member internal-name names)
                       '()
                       (list (with-source src
                               (object (cons "name" internal-name)
                                       (cons "internal" #t)
                                       (cons "parameters" (list->vector (map (lambda (arg) (argument-ir arg src)) arg*)))
                                       (cons "result" (type-ir type src))
                                       (cons "body" (typed-expression-ir expr type src))))))
                   circuits)))
                 circuits))]
          [else circuits]))

      (define (ledger-binding-ir binding owner-src)
        (nanopass-case (Lnodisclose Public-Ledger-Array-Element) binding
          [(,src ,ledger-field-name (,path-index* ...) ,type)
           (unless (and (pair? path-index*)
                        (for-all (lambda (index) (and (integer? index) (<= 0 index 14))) path-index*))
             (source-errorf src "Rust backend requires an array-index ledger path"))
           (with-source src
             (let unwrap-alias ([type type])
               (nanopass-case (Lnodisclose Type) type
             [(talias ,src^ ,nominal? ,type-name ,type^)
              ;; Ledger ADT operations survive a Compact `new type` alias.
              ;; The generated storage carrier already erases that wrapper.
              (unwrap-alias type^)]
             [(tadt ,src^ ,adt-name ([,adt-formal* ,adt-arg*] ...) ,vm-expr (,adt-op* ...) (,adt-rt-op* ...))
              (cond
                [(eq? adt-name 'Counter)
                 (object (cons "id" (rust-ledger-field-name ledger-field-name (car path-index*)))
                         (cons "index" (car path-index*))
                         (cons "path" (list->vector path-index*))
                         (cons "declaration" (kind "counter")))]
                [(and (eq? adt-name '__compact_Cell) (= (length adt-arg*) 1))
                 (object (cons "id" (rust-ledger-field-name ledger-field-name (car path-index*)))
                         (cons "index" (car path-index*))
                         (cons "path" (list->vector path-index*))
                         (cons "declaration"
                               (object (cons "kind" "cell")
                                       (cons "ty" (type-ir (car adt-arg*) src)))))]
                [(and (eq? adt-name 'Set) (= (length adt-arg*) 1))
                 (object (cons "id" (rust-ledger-field-name ledger-field-name (car path-index*)))
                         (cons "index" (car path-index*))
                         (cons "path" (list->vector path-index*))
                         (cons "declaration"
                               (object (cons "kind" "set")
                                       (cons "ty" (type-ir (car adt-arg*) src)))))]
                [(and (eq? adt-name 'List) (= (length adt-arg*) 1))
                 (object (cons "id" (rust-ledger-field-name ledger-field-name (car path-index*)))
                         (cons "index" (car path-index*))
                         (cons "path" (list->vector path-index*))
                         (cons "declaration"
                               (object (cons "kind" "list")
                                       (cons "ty" (type-ir (car adt-arg*) src)))))]
                [(and (eq? adt-name 'Map) (= (length adt-arg*) 2))
                 (object (cons "id" (rust-ledger-field-name ledger-field-name (car path-index*)))
                         (cons "index" (car path-index*))
                         (cons "path" (list->vector path-index*))
                         (cons "declaration"
                               (object (cons "kind" "map")
                                       (cons "key" (type-ir (car adt-arg*) src))
                                       (cons "value" (type-ir (cadr adt-arg*) src)))))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree)) (= (length adt-arg*) 2))
                 (object (cons "id" (rust-ledger-field-name ledger-field-name (car path-index*)))
                         (cons "index" (car path-index*))
                         (cons "path" (list->vector path-index*))
                         (cons "declaration"
                               (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                                        "merkle_tree"
                                                        "historic_merkle_tree"))
                                       (cons "depth" (car adt-arg*))
                                       (cons "ty" (type-ir (cadr adt-arg*) src)))))]
                [else (source-errorf src "Rust backend does not yet support this ledger ADT")])]
             [else (source-errorf src "Rust backend does not yet support this ledger field type")])))]
          [else (source-errorf owner-src "Rust backend does not yet support this ledger field shape")]))

      (define (ledger-array-ir pl-array owner-src)
        (nanopass-case (Lnodisclose Public-Ledger-Array) pl-array
          [(public-ledger-array ,pl-array-elt* ...)
           (apply append
             (map (lambda (element)
                    (nanopass-case (Lnodisclose Public-Ledger-Array-Element) element
                      [,pl-array (ledger-array-ir pl-array owner-src)]
                      [,public-binding (list (ledger-binding-ir public-binding owner-src))]))
                  pl-array-elt*))]))

      (define (ledger-fields-ir pelt fields owner-src)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(public-ledger-declaration ,pl-array ,lconstructor)
           (append (ledger-array-ir pl-array owner-src) fields)]
          [else fields]))

      (define (counter-amount-ir expr environment owner-src)
        (call-with-rust-origin "counter_amount" (expression-origin expr)
          (expression-origin-preserve? expr)
          (lambda () (counter-amount-ir-value expr environment owner-src)) (expression-operation-origin expr)))

      (define (counter-amount-ir-value expr environment owner-src)
        (nanopass-case (Lnodisclose Expression) expr
          [(quote ,src ,datum)
           (unless (and (integer? datum) (<= 0 datum 65535))
             (source-errorf src "Counter increment amount must fit Uint<16>"))
           (object (cons "kind" "literal") (cons "value" datum))]
          [(safe-cast ,src ,type ,type^ ,expr)
           (counter-amount-ir expr environment owner-src)]
          [(var-ref ,src ,var-name)
           (let ([entry (assq var-name environment)])
             (if entry
                 (cdr entry)
                 (source-errorf src "Rust backend cannot resolve Counter increment amount")))]
          [else (source-errorf owner-src "Rust backend supports literal or parameter Counter increments only")]))

      ;; Let initializers see preceding checked bindings, and the body sees all
      ;; bindings. Keep Counter lookup in that same lexical scope when a Fold
      ;; appears inside an initializer or an ordinary value expression.
      (define (stateful-bindings-ir local* value* src environment witness-ids emit)
        (let ([byte-bindings (if (current-static-byte-bindings)
                                 (hashtable-copy (current-static-byte-bindings) #t)
                                 (make-eq-hashtable))])
          (parameterize ([current-static-byte-bindings byte-bindings])
            (let loop ([locals local*] [values value*]
                       [environment environment] [bindings '()])
              (if (null? locals)
                  (parameterize ([current-counter-environment environment])
                    (emit (list->vector (reverse bindings)) environment))
                  (nanopass-case (Lnodisclose Argument) (car locals)
                    [(,var-name ,type)
                     (let* ([value (car values)]
                            [binding
                              (parameterize ([current-counter-environment environment])
                                (object (cons "name" (sourced-rust-var-name var-name))
                                        (cons "ty" (type-ir type src))
                                        (cons "value"
                                          (stateful-typed-expression-ir value type src witness-ids))))]
                            [width (bytes-carrier-width type)]
                            [bytes (and width (literal-byte-binding-value value byte-bindings))])
                       (eq-hashtable-set! byte-bindings var-name
                         (and bytes (= (length bytes) width) bytes))
                       (loop (cdr locals) (cdr values)
                             (cons (cons var-name
                                         (object (cons "kind" "parameter")
                                                 (cons "name" (rust-var-name var-name))))
                                   environment)
                             (cons binding bindings)))]))))))

      (define (state-action-ir expr owner-src environment witness-ids)
        (call-with-rust-origin "state_action" (expression-origin expr)
          (expression-origin-preserve? expr)
          (lambda ()
            (parameterize ([current-counter-environment environment])
              (state-action-ir-value expr owner-src environment witness-ids))) (expression-operation-origin expr)))

      (define (state-action-ir-value action owner-src environment witness-ids)
        (nanopass-case (Lnodisclose Expression) action
          [(tuple ,src ,tuple-arg* ...)
           (if (null? tuple-arg*)
               (object (cons "kind" "sequence") (cons "actions" (vector)))
               (source-errorf src "Rust backend does not support tuple values as state actions"))]
          [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...)
           (if (= len 0)
               ;; The reducer is unreachable, but the initial value and each
               ;; iterable still evaluate in Fold operand order.
               (object (cons "kind" "sequence")
                       (cons "actions"
                             (list->vector
                               (cons
                                 (object (cons "kind" "expression")
                                         (cons "value"
                                               (stateful-typed-expression-ir
                                                 expr0 type0 src witness-ids)))
                                 (map (lambda (arg)
                                        (nanopass-case (Lnodisclose Map-Argument) arg
                                          [(,expr ,type1 ,type2)
                                           (object (cons "kind" "expression")
                                                   (cons "value"
                                                         (stateful-typed-expression-ir
                                                           expr type1 src witness-ids)))]))
                                      (cons map-arg map-arg*))))))
               (object (cons "kind" "expression")
                       (cons "value" (stateful-expression-ir action src witness-ids))))]
          [(seq ,src ,expr* ... ,expr)
           (object (cons "kind" "sequence")
                   (cons "actions"
                         (list->vector
                           (append (map (lambda (step)
                                          (state-action-ir step src environment witness-ids))
                                        expr*)
                                   (if (empty-constructor-expression? expr)
                                       '()
                                       (list (state-action-ir expr src environment witness-ids)))))))]
          [(call ,src ,function-name ,expr* ...)
           (cond
             [(or (eq-hashtable-ref witness-ids function-name #f)
                  (eq-hashtable-ref secp256k1-unary-natives function-name #f)
                  (eq-hashtable-ref curve-group-natives function-name #f))
              (object (cons "kind" "expression")
                      (cons "value" (stateful-expression-ir action src witness-ids)))]
             [(eq-hashtable-ref native-witness-ids function-name #f)
              (if (and (eq? (id-sym function-name) 'ownPublicKey) (null? expr*))
                  (object (cons "kind" "native_witness_call") (cons "builtin" "own_public_key"))
                  (object (cons "kind" "expression")
                          (cons "value" (stateful-expression-ir action src witness-ids))))]
             [else
              (object (cons "kind" (if (id-pure? function-name) "pure_call" "circuit_call"))
                      (cons "name" (rust-function-name function-name))
                      (cons "arguments" (stateful-call-arguments-ir function-name expr* src witness-ids)))])]
          [(emit-log ,src ,nat ,len ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir action src witness-ids)))]
          [(assert ,src ,expr ,mesg)
           (object (cons "kind" "assert")
                   (cons "condition" (stateful-expression-ir expr src witness-ids))
                   (cons "message" mesg))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "if")
                   (cons "condition" (stateful-expression-ir expr0 src witness-ids))
                   (cons "then" (state-action-ir expr1 src environment witness-ids))
                   (cons "otherwise" (state-action-ir expr2 src environment witness-ids)))]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (if (exists unit-mutation-initializer? local* expr*)
               (unit-initializer-bindings-ir local* expr* src environment witness-ids
                 (lambda (bindings action)
                   (object (cons "kind" "let") (cons "bindings" bindings) (cons "action" action)))
                 (lambda (before after)
                   (object (cons "kind" "sequence") (cons "actions" (vector before after))))
                 (lambda (environment^)
                   (state-action-ir expr owner-src environment^ witness-ids)))
               (stateful-bindings-ir local* expr* src environment witness-ids
                 (lambda (bindings environment^)
                   (object (cons "kind" "let")
                           (cons "bindings" bindings)
                           (cons "action" (state-action-ir expr owner-src environment^ witness-ids))))))]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (unless (or (eq? adt-name 'Kernel)
                          (and (pair? path-elt*)
                               (for-all (lambda (index) (and (integer? index) (<= 0 index 14))) path-elt*))
                          (and (eq? adt-name 'Map) (eq? ledger-op 'insert)
                               (nested-map-path? path-elt*)))
                (source-errorf src "Rust backend requires an array-index ledger path"))
              (cond
                [(eq? adt-name 'Kernel)
                 (object (cons "kind" "expression")
                         (cons "value" (stateful-expression-ir action src witness-ids)))]
                [(and (eq? adt-name 'Counter)
                      (eq? ledger-op 'increment)
                      (= (length expr*) 1))
                 (object (cons "kind" "counter_increment")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "amount" (counter-amount-ir (car expr*) environment src)))]
                [(and (eq? adt-name 'Counter)
                      (eq? ledger-op 'decrement)
                      (= (length expr*) 1))
                 (object (cons "kind" "counter_decrement")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "amount" (counter-amount-ir (car expr*) environment src)))]
                [(and (eq? adt-name 'Counter)
                      (eq? ledger-op 'resetToDefault)
                      (null? expr*))
                 (object (cons "kind" "counter_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name '__compact_Cell)
                      (eq? ledger-op 'write)
                      (= (length expr*) 1))
                 (object (cons "kind" "cell_write")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (stateful-expression-ir (car expr*) src witness-ids)))]
                [(and (eq? adt-name '__compact_Cell)
                      (eq? ledger-op 'resetToDefault)
                      (null? expr*)
                      (foreign-point-base (secp256k1-carrier (car adt-arg*))))
                 (let ([default-value (with-output-language (Lnodisclose Expression)
                                        `(default ,src ,(car adt-arg*)))])
                   (object (cons "kind" "cell_write")
                           (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                           (cons "index" (car path-elt*))
                           (cons "value" (stateful-expression-ir default-value src witness-ids))))]
                [(and (eq? adt-name 'Set)
                      (eq? ledger-op 'insert)
                      (= (length expr*) 1))
                 (object (cons "kind" "set_insert")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name '__compact_Cell)
                      (eq? ledger-op 'writeCoin)
                      (= (length expr*) 2))
                 (object (cons "kind" "cell_write_coin")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "coin" (stateful-typed-expression-ir (car expr*) (car type*) src witness-ids))
                         (cons "recipient" (stateful-typed-expression-ir (cadr expr*) (cadr type*) src witness-ids)))]
                [(and (eq? adt-name 'Set)
                      (eq? ledger-op 'insertCoin)
                      (= (length expr*) 2))
                 (object (cons "kind" "set_insert_coin")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "coin" (typed-expression-ir (car expr*) (car type*) src))
                         (cons "recipient" (typed-expression-ir (cadr expr*) (cadr type*) src)))]
                [(and (eq? adt-name 'Set)
                      (eq? ledger-op 'remove)
                      (= (length expr*) 1))
                 (object (cons "kind" "set_remove")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name 'Set)
                      (eq? ledger-op 'resetToDefault)
                      (null? expr*))
                 (object (cons "kind" "set_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List)
                      (eq? ledger-op 'pushFront)
                      (= (length expr*) 1))
                 (object (cons "kind" "list_push_front")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (expression-ir (car expr*) src)))]
                [(and (eq? adt-name 'List)
                      (eq? ledger-op 'popFront)
                      (null? expr*))
                 (object (cons "kind" "list_pop_front")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List)
                      (eq? ledger-op 'resetToDefault)
                      (null? expr*))
                 (object (cons "kind" "list_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'insert)
                      (= (length expr*) 2) (nested-map-path? path-elt*))
                 (nanopass-case (Lnodisclose Path-Element) (car (reverse path-elt*))
                   [(,src^ ,type ,expr)
                    (object (cons "kind" "nested_map_insert")
                            (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                            (cons "index" (car path-elt*))
                            (cons "outer" (typed-expression-ir expr type src^))
                            (cons "inner" (typed-expression-ir (car expr*) (car adt-arg*) src))
                            (cons "value" (typed-expression-ir (cadr expr*) (cadr adt-arg*) src)))])]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'insert)
                      (= (length expr*) 2) (eq? (ledger-default-kind (cadr expr*)) 'Map))
                 (object (cons "kind" "map_init_child")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name 'Map)
                      (or (and (eq? ledger-op 'insertDefault) (= (length expr*) 1))
                          (and (eq? ledger-op 'insert) (= (length expr*) 2)
                               (memq (ledger-default-kind (cadr expr*)) '(MerkleTree HistoricMerkleTree)))))
                 (object (cons "kind" "map_insert_default")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name 'Map)
                      (eq? ledger-op 'insert)
                      (= (length expr*) 2))
                 (object (cons "kind" "map_insert")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (typed-expression-ir (car expr*) (car adt-arg*) src))
                         (cons "value" (typed-expression-ir (cadr expr*) (cadr adt-arg*) src)))]
                [(and (eq? adt-name 'Map)
                      (eq? ledger-op 'remove)
                      (= (length expr*) 1))
                 (object (cons "kind" "map_remove")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name 'Map)
                      (eq? ledger-op 'resetToDefault)
                      (null? expr*))
                 (object (cons "kind" "map_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'resetToDefault)
                      (null? expr*))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_reset_to_default"
                                          "historic_merkle_reset_to_default"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'HistoricMerkleTree)
                      (eq? ledger-op 'resetHistory)
                      (null? expr*))
                 (object (cons "kind" "historic_merkle_reset_history")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'insert)
                      (= (length expr*) 1))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_insert"
                                          "historic_merkle_insert"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (stateful-expression-ir (car expr*) src witness-ids)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'insertIndex)
                      (= (length expr*) 2))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_insert_index"
                                          "historic_merkle_insert_index"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (stateful-expression-ir (car expr*) src witness-ids))
                         (cons "position" (stateful-expression-ir (cadr expr*) src witness-ids)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'insertHash)
                      (= (length expr*) 1))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_insert_hash"
                                          "historic_merkle_insert_hash"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "hash" (stateful-expression-ir (car expr*) src witness-ids)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'insertHashIndex)
                      (= (length expr*) 2))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_insert_hash_index"
                                          "historic_merkle_insert_hash_index"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "hash" (stateful-expression-ir (car expr*) src witness-ids))
                         (cons "position" (stateful-expression-ir (cadr expr*) src witness-ids)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'insertIndexDefault)
                      (= (length expr*) 1))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_insert_index_default"
                                          "historic_merkle_insert_index_default"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "position" (stateful-expression-ir (car expr*) src witness-ids)))]
                [else (source-errorf src "Rust backend does not yet support this ledger operation")])])]
          [else (source-errorf owner-src "Rust backend does not yet support this state action")]))

      (define (tail-return-variable value-expr)
        (nanopass-case (Lnodisclose Expression) value-expr
          [(return ,src ,expr) (tail-return-variable expr)]
          [(seq ,src ,expr* ... ,expr) (tail-return-variable expr)]
          [(var-ref ,src ,var-name) var-name]
          [else #f]))

      (define (let-return-uses-binding? local* body)
        (let ([returned (tail-return-variable body)])
          (and returned
               (exists (lambda (local)
                         (nanopass-case (Lnodisclose Argument) local
                           [(,var-name ,type) (eq? var-name returned)]))
                       local*))))

      (define (stateful-body-has-cell-write? value-expr)
        (nanopass-case (Lnodisclose Expression) value-expr
          [(return ,src ,expr) (stateful-body-has-cell-write? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (stateful-body-has-cell-write? expr)]
          [(seq ,src ,expr* ... ,expr)
           (or (exists stateful-body-has-cell-write? expr*)
               (stateful-body-has-cell-write? expr))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (or (stateful-body-has-cell-write? expr1)
               (stateful-body-has-cell-write? expr2))]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (and (eq? adt-name '__compact_Cell) (eq? ledger-op 'write))])]
          [else #f]))

      (define (let-scope-needs-action? local* body)
        (or (let-return-uses-binding? local* body)
            (stateful-body-has-cell-write? body)))

      (define (stateful-body-has-actions? value-expr)
        (nanopass-case (Lnodisclose Expression) value-expr
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (and (let-scope-needs-action? local* expr)
                (stateful-body-has-actions? expr))]
          [(seq ,src ,expr* ... ,expr)
           (if (checked-unsigned-subtraction? expr* expr)
               (stateful-body-has-actions? expr)
               (or (pair? expr*) (stateful-body-has-actions? expr)))]
          [else #f]))

      (define (stateful-body-ir expr src environment witness-ids)
        (call-with-rust-origin "state_action" (expression-origin expr) #t
          (lambda ()
            (parameterize ([current-counter-environment environment])
              (stateful-body-ir-value expr src environment witness-ids))) (expression-operation-origin expr)))

      (define (stateful-body-ir-value expr src environment witness-ids)
        (nanopass-case (Lnodisclose Expression) expr
          [(let* ,src1 ([,local* ,expr*] ...) ,expr)
           (if (and (let-scope-needs-action? local* expr)
                    (stateful-body-has-actions? expr))
               (stateful-bindings-ir local* expr* src1 environment witness-ids
                 (lambda (bindings environment^)
                   (vector
                     (object (cons "kind" "let")
                             (cons "bindings" bindings)
                             (cons "action"
                                   (object (cons "kind" "sequence")
                                           (cons "actions"
                                                 (stateful-body-ir expr src1 environment^ witness-ids))))))))
               (vector))]
          [(seq ,src1 ,expr* ... ,expr)
           (if (checked-unsigned-subtraction? expr* expr)
               (vector)
               (list->vector
                 (append
                   (map (lambda (action) (state-action-ir action src environment witness-ids)) expr*)
                   (vector->list (stateful-body-ir expr src1 environment witness-ids)))))]
          [else (vector)]))

      ;; Contract storage operations carry a nonempty ledger path. Mutation
      ;; classes require StateAction lowering; read-only operations and the
      ;; empty-path Kernel domain already have effect-bearing Expr forms.
      ;; This classification follows ledger metadata, never an ADT allowlist.
      (define (stateful-body-has-storage-mutation? value-expr)
        (nanopass-case (Lnodisclose Expression) value-expr
          [(safe-cast ,src ,type ,type^ ,expr)
           (and (return-value-widening? type type^)
                (stateful-body-has-storage-mutation? expr))]
          [(return ,src ,expr) (stateful-body-has-storage-mutation? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (stateful-body-has-storage-mutation? expr)]
          [(seq ,src ,expr* ... ,expr)
           (or (exists stateful-body-has-storage-mutation? expr*)
               (stateful-body-has-storage-mutation? expr))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (or (stateful-body-has-storage-mutation? expr1)
               (stateful-body-has-storage-mutation? expr2))]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (and (pair? path-elt*) (not (eq? op-class 'read)))])]
          [else #f]))

      ;; Inferred branch joins can add monotone Uint widenings inside the
      ;; final Uint-to-Field conversion, including each component of a scalar
      ;; pair. These conversions cannot fail on their checked input domains.
      ;; Narrowing and other aggregate shapes keep their source boundaries.
      (define (return-component-widening? target source)
        (nanopass-case (Lnodisclose Type) source
          [(tunsigned ,src ,nat1)
           (nanopass-case (Lnodisclose Type) target
             [(tfield ,src^) #t]
             [(tunsigned ,src^ ,nat2) (<= nat1 nat2)]
             [else #f])]
          [(tfield ,src)
           (nanopass-case (Lnodisclose Type) target
             [(tfield ,src^) #t]
             [else #f])]
          [else #f]))

      ;; Classify only frontend-supplied Vector value conversions. This chooses
      ;; ordered evaluation; the existing native/recording Coerce owners still
      ;; independently check the reached value and its representation bounds.
      (define (vector-value-widening? target source)
        ;; Type emission already erases these aliases. Unwrap them only for
        ;; Vector conversion classification; do not change other owners.
        (define (leaf-carrier type)
          (nanopass-case (Lnodisclose Type) type
            [(talias ,src ,nominal? ,type-name ,type^) (leaf-carrier type^)]
            [else type]))
        (define (scalar-widening? target source)
          (let ([target (leaf-carrier target)] [source (leaf-carrier source)])
            (or (return-component-widening? target source)
                ;; A Boolean product component is preserved, never converted
                ;; to a number. Other identity types keep their current owner.
                (nanopass-case (Lnodisclose Type) source
                  [(tboolean ,src)
                   (nanopass-case (Lnodisclose Type) target
                     [(tboolean ,src^) #t]
                     [else #f])]
                  [else #f]))))
        ;; Products below a component Vector compose scalar, tuple and fixed
        ;; Vector children. Preserve every dimension and product arity, including
        ;; empty/single products and static-empty Vectors. New identity carriers
        ;; retain their owners; checked Coerce owns conversion and resources.
        (define (component-product-widening? target source)
          (nanopass-case (Lnodisclose Type) (leaf-carrier source)
            [(ttuple ,src ,type* ...)
             (nanopass-case (Lnodisclose Type) (leaf-carrier target)
               [(ttuple ,src^ ,type^* ...)
                (and (= (length type*) (length type^*))
                     (for-all
                       (lambda (target source)
                         (or (scalar-widening? target source)
                             (component-product-widening? target source)
                             (vector-component-widening? target source)))
                       type^* type*))]
               [else #f])]
            [else #f]))
        ;; Product components may contain fixed Vector dimensions ending in
        ;; scalar/product/Vector leaves, with unchanged dimensions and shape.
        (define (vector-component-widening? target source)
          (nanopass-case (Lnodisclose Type) (leaf-carrier source)
            [(tvector ,src ,len ,type)
             (nanopass-case (Lnodisclose Type) (leaf-carrier target)
               [(tvector ,src^ ,len^ ,type^)
                (and (= len len^)
                     (or (scalar-widening? type^ type)
                         (component-product-widening? type^ type)
                         (vector-component-widening? type^ type)))]
               [else #f])]
            [else #f]))
        (define (element-widening? target source)
          (nanopass-case (Lnodisclose Type) (leaf-carrier source)
            [(ttuple ,src ,type* ...)
             (nanopass-case (Lnodisclose Type) (leaf-carrier target)
               [(ttuple ,src^ ,type^* ...)
                (and (= (length type*) (length type^*))
                     ;; Compose the existing scalar, product and fixed Vector
                     ;; relations directly below the outer element product.
                     ;; Preserve every arity/dimension and identity boundary;
                     ;; checked Coerce still owns conversion and resources.
                     (for-all
                       (lambda (target source)
                         (or (scalar-widening? target source)
                             (component-product-widening? target source)
                             (vector-component-widening? target source)))
                       type^* type*))]
               [else #f])]
            [else (or (vector-value-widening? target source)
                      (scalar-widening? target source))]))
        (nanopass-case (Lnodisclose Type) (vector-carrier-type source)
          [(tvector ,src ,len ,type)
           (nanopass-case (Lnodisclose Type) (vector-carrier-type target)
             [(tvector ,src^ ,len^ ,type^)
              (and (= len len^)
                   (element-widening? type^ type))]
             [else #f])]
          [else #f]))

      ;; Preserve a supplied local Vector conversion at its original source
      ;; value. Identity casts keep their current IR and evaluation owner.
      (define (nonidentity-vector-widening-cast? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(safe-cast ,src ,type ,type^ ,expr^)
           (and (vector-value-widening? type type^)
                (not (equal? (type-ir type src) (type-ir type^ src))))]
          [else #f]))

      ;; A local initializer can call a witness or a stateful helper even when
      ;; the returned value is only a variable. Keep its binding and surrounding
      ;; actions in one ordered body instead of evaluating it in both halves of
      ;; the legacy action/return split. This selects an owner, not admission.
      (define (stateful-local-vector-widening? expr)
        (let loop ([expr expr])
          (nanopass-case (Lnodisclose Expression) expr
            [(let* ,src ([,local* ,expr*] ...) ,expr^)
             (or (exists nonidentity-vector-widening-cast? expr*)
                 (exists loop expr*) (loop expr^))]
            [(safe-cast ,src ,type ,type^ ,expr^) (loop expr^)]
            [(return ,src ,expr^) (loop expr^)]
            [(seq ,src ,expr* ... ,expr^)
             (or (exists loop expr*) (loop expr^))]
            [(if ,src ,expr0 ,expr1 ,expr2)
             (or (loop expr0) (loop expr1) (loop expr2))]
            [else #f])))

      (define (return-value-widening? target source)
        (nanopass-case (Lnodisclose Type) source
          [(tunsigned ,src ,nat) (return-component-widening? target source)]
          [(ttuple ,src ,type* ...)
           (nanopass-case (Lnodisclose Type) target
             [(ttuple ,src^ ,type^* ...)
              (and (= (length type*) 2) (= (length type^*) 2)
                   (for-all return-component-widening? type^* type*))]
             [else #f])]
          [else #f]))

      (define (return-widening-ir target value)
        (nanopass-case (Lnodisclose Type) target
          [(tfield ,src)
           (object (cons "kind" "field_cast") (cons "value" value))]
          [(tunsigned ,src ,nat)
           (object (cons "kind" "unsigned_cast")
                   (cons "max" (number->string nat)) (cons "value" value))]
          [(ttuple ,src ,type* ...)
           ;; The checked aggregate coercion owner binds the reached tuple
           ;; once and converts its components in order.
           (object (cons "kind" "coerce") (cons "value" value)
                   (cons "ty" (type-ir target src)))]
          [(tvector ,src ,len ,type)
           (object (cons "kind" "coerce") (cons "value" value)
                   (cons "ty" (type-ir target src)))]
          [(talias ,src ,nominal? ,type-name ,type)
           (return-widening-ir type value)]))

      ;; Preserve a terminal conditional and its selected storage mutations in
      ;; one ordered return body. Re-evaluating its condition after a mutation
      ;; could select a different branch. Expression-only effects retain their
      ;; existing representation and recording capabilities.
      (define (terminal-storage-mutation-conditional? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(safe-cast ,src ,type ,type^ ,expr)
           (and (return-value-widening? type type^)
                (terminal-storage-mutation-conditional? expr))]
          [(return ,src ,expr) (terminal-storage-mutation-conditional? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (terminal-storage-mutation-conditional? expr)]
          [(seq ,src ,expr* ... ,expr)
           (terminal-storage-mutation-conditional? expr)]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (or (stateful-body-has-storage-mutation? expr1)
               (stateful-body-has-storage-mutation? expr2))]
          [else #f]))

      ;; A lexical value used inside a composite return can outlive storage
      ;; actions in the same scope. Preserve that scope in the existing typed
      ;; return plan when the legacy action/return split did not select it.
      (define (lexical-storage-mutation-return? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (lexical-storage-mutation-return? expr)]
          [(seq ,src ,expr* ... ,expr) (lexical-storage-mutation-return? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (or (and (not (let-scope-needs-action? local* expr))
                    (stateful-body-has-storage-mutation? expr))
               (lexical-storage-mutation-return? expr))]
          [else #f]))

      (define (unit-return-type? ty)
        (nanopass-case (Lnodisclose Type) ty
          [(ttuple ,src ,type* ...) (null? type*)]
          [(talias ,src ,nominal? ,type-name ,type)
           (unit-return-type? type)]
          [else #f]))

      ;; A selected Set insertion can be the value of a Unit return. Keep it
      ;; in the ordered return body; lowering it as an ordinary nested value
      ;; would either drop the mutation or evaluate it outside its branch.
      (define (unit-set-insert-return-leaf? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (and (eq? adt-name 'Set) (eq? ledger-op 'insert)
                   (eq? op-class 'update)
                   (= (length expr*) 1) (pair? path-elt*)
                   (for-all pure-unit-set-insert-argument? expr*)
                   (unit-return-type? type))])]
          [else #f]))

      ;; The branch's compiler-created argument bindings may contain casts
      ;; and conditionals, but no call, witness, or ledger operation. Those
      ;; effects need a separate ordered return qualification.
      (define (pure-unit-set-insert-argument? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(quote ,src ,datum) #t]
          [(var-ref ,src ,var-name) #t]
          [(safe-cast ,src ,type ,type^ ,expr)
           (pure-unit-set-insert-argument? expr)]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (and (pure-unit-set-insert-argument? expr0)
                (pure-unit-set-insert-argument? expr1)
                (pure-unit-set-insert-argument? expr2))]
          [else #f]))

      (define (unit-set-insert-return-branch? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (unit-set-insert-return-branch? expr))]
          [(seq ,src ,expr* ... ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (unit-set-insert-return-branch? expr))]
          [else (unit-set-insert-return-leaf? expr)]))

      (define (terminal-unit-set-insert-return? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (terminal-unit-set-insert-return? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-set-insert-return? expr))]
          [(seq ,src ,expr* ... ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-set-insert-return? expr))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (and (pure-unit-set-insert-argument? expr0)
                (unit-set-insert-return-branch? expr1)
                (unit-set-insert-return-branch? expr2))]
          [else #f]))

      ;; The original Map<Field, Field> export fixture returns the Unit result
      ;; of four root-slot mutations directly. Keep each existing StateAction
      ;; exactly once in the ordered return owner, followed by Unit. Other Map
      ;; types, paths and effect-bearing arguments retain their old boundaries.
      (define (unit-map-mutation-return-leaf? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (and (eq? adt-name 'Map)
                   (case ledger-op
                     [(insert) (and (eq? op-class 'update) (= (length expr*) 2))]
                     [(insertDefault) (and (eq? op-class 'update) (= (length expr*) 1))]
                     [(remove) (and (eq? op-class 'remove) (= (length expr*) 1))]
                     [(resetToDefault) (and (eq? op-class 'remove) (null? expr*))]
                     [else #f])
                   (= (length adt-arg*) 2)
                   (for-all (lambda (ty) (equal? (type-ir ty src) (kind "field"))) adt-arg*)
                   (for-all pure-unit-set-insert-argument? expr*)
                   (= (length path-elt*) 1)
                   (integer? (car path-elt*)) (<= 0 (car path-elt*) 14)
                   (unit-return-type? type))])]
          [else #f]))

      (define (terminal-unit-map-mutation-return? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (terminal-unit-map-mutation-return? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-map-mutation-return? expr))]
          [(seq ,src ,expr* ... ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-map-mutation-return? expr))]
          [else (unit-map-mutation-return-leaf? expr)]))

      ;; The intact original Set<Field> exports return reset/insert/remove's Unit
      ;; values directly. Keep only these typed, pure-argument root operations
      ;; in the existing ordered StateAction owner, once before Unit. The older
      ;; conditional Set-insert owner retains its existing domain.
      (define (unit-root-field-set-mutation-return-leaf? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (and (eq? adt-name 'Set)
                   (case ledger-op
                     [(insert remove)
                      (and (eq? op-class (if (eq? ledger-op 'insert) 'update 'remove))
                           (= (length type*) 1)
                           (equal? (type-ir (car type*) src) (kind "field"))
                           (= (length expr*) 1))]
                     [(resetToDefault)
                      (and (eq? op-class 'remove) (null? type*) (null? expr*))]
                     [else #f])
                   (= (length adt-arg*) 1)
                   (equal? (type-ir (car adt-arg*) src) (kind "field"))
                   (for-all pure-unit-set-insert-argument? expr*)
                   (= (length path-elt*) 1)
                   (integer? (car path-elt*)) (<= 0 (car path-elt*) 14)
                   (unit-return-type? type))])]
          [else #f]))

      (define (terminal-unit-root-field-set-mutation-return? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (terminal-unit-root-field-set-mutation-return? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-root-field-set-mutation-return? expr))]
          [(seq ,src ,expr* ... ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-root-field-set-mutation-return? expr))]
          [else (unit-root-field-set-mutation-return-leaf? expr)]))

      ;; The intact original List<Field> exports return Unit-valued mutations.
      ;; Select only pure-argument root slots in the existing ordered owner.
      ;; Keep the published Set/Map domains and their refusals unchanged.
      (define (unit-root-field-list-mutation-return-leaf? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (and (eq? adt-name 'List)
                   (case ledger-op
                     [(pushFront)
                      (and (eq? op-class 'update)
                           (= (length type*) 1)
                           (equal? (type-ir (car type*) src) (kind "field"))
                           (= (length expr*) 1))]
                     [(popFront resetToDefault)
                      (and (eq? op-class 'remove) (null? type*) (null? expr*))]
                     [else #f])
                   (= (length adt-arg*) 1)
                   (equal? (type-ir (car adt-arg*) src) (kind "field"))
                   (for-all pure-unit-set-insert-argument? expr*)
                   (= (length path-elt*) 1)
                   (integer? (car path-elt*)) (<= 0 (car path-elt*) 14)
                   (unit-return-type? type))])]
          [else #f]))

      (define (terminal-unit-root-field-list-mutation-return? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (terminal-unit-root-field-list-mutation-return? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-root-field-list-mutation-return? expr))]
          [(seq ,src ,expr* ... ,expr)
           (and (for-all pure-unit-set-insert-argument? expr*)
                (terminal-unit-root-field-list-mutation-return? expr))]
          [else (unit-root-field-list-mutation-return-leaf? expr)]))

      ;; This selects the existing ordered return owner, not recording
      ;; admission. Keep the declared Vector context on actual literal tails;
      ;; nonliteral conversions select this owner through the value predicate.
      ;; A mixed conditional is one ordered body, including its helper branch.
      (define (stateful-vector-literal-return? expr result-type)
        (and
          (nanopass-case (Lnodisclose Type) (vector-carrier-type result-type)
            [(tvector ,src ,len ,type) #t]
            [else #f])
          (let loop ([expr expr])
            (nanopass-case (Lnodisclose Expression) expr
              [(return ,src ,expr) (loop expr)]
              [(safe-cast ,src ,type ,type^ ,expr) (loop expr)]
              [(let* ,src ([,local* ,expr*] ...) ,expr) (loop expr)]
              [(seq ,src ,expr* ... ,expr) (loop expr)]
              [(if ,src ,expr0 ,expr1 ,expr2) (or (loop expr1) (loop expr2))]
              [(tuple ,src ,tuple-arg* ...) #t]
              [else #f]))))

      ;; A Vector-valued helper, parameter, query or witness need not end in a
      ;; literal. Keep its declared conversion in the same ordered return body.
      ;; Look only along the returned value flow; unrelated call arguments and
      ;; discarded expressions retain their existing owners.
      (define (stateful-vector-value-widening-return? expr result-type)
        (and
          (nanopass-case (Lnodisclose Type) (vector-carrier-type result-type)
            [(tvector ,src ,len ,type) #t]
            [else #f])
          (let loop ([expr expr])
            (nanopass-case (Lnodisclose Expression) expr
              [(safe-cast ,src ,type ,type^ ,expr^)
               (or (vector-value-widening? type type^) (loop expr^))]
              [(return ,src ,expr^) (loop expr^)]
              [(let* ,src ([,local* ,expr*] ...) ,expr^) (loop expr^)]
              [(seq ,src ,expr* ... ,expr^) (loop expr^)]
              [(if ,src ,expr0 ,expr1 ,expr2) (or (loop expr1) (loop expr2))]
              [else #f]))))

      ;; A Unit binding has one possible value, but its initializer may still
      ;; select and execute storage effects. Preserve those effects before the
      ;; lexical binding using the existing ordered return/action forms.
      (define (unit-mutation-initializer? local value)
        (nanopass-case (Lnodisclose Argument) local
          [(,var-name ,type)
           (and (unit-return-type? type)
                (stateful-body-has-storage-mutation? value))]))

      (define (has-unit-mutation-initializer? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(safe-cast ,src ,type ,type^ ,expr)
           (and (return-value-widening? type type^)
                (has-unit-mutation-initializer? expr))]
          [(return ,src ,expr) (has-unit-mutation-initializer? expr)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (or (exists unit-mutation-initializer? local* expr*)
               (has-unit-mutation-initializer? expr))]
          [(seq ,src ,expr* ... ,expr)
           (or (exists has-unit-mutation-initializer? expr*)
               (has-unit-mutation-initializer? expr))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (or (has-unit-mutation-initializer? expr1)
               (has-unit-mutation-initializer? expr2))]
          [else #f]))

      ;; Both ordered returns and statement actions must execute the initializer
      ;; before binding its one Unit value. Only the existing let/sequence
      ;; constructors differ; scope lookup and source provenance share one walk.
      (define (unit-initializer-bindings-ir local* value* src environment witness-ids scope-ir prepend-action-ir emit)
        (let loop ([locals local*] [values value*] [environment environment])
          (if (null? locals)
              (emit environment)
              (let ([local (car locals)] [value (car values)])
                (define (scope bindings environment^)
                  (scope-ir bindings (loop (cdr locals) (cdr values) environment^)))
                (if (unit-mutation-initializer? local value)
                    (nanopass-case (Lnodisclose Argument) local
                      [(,var-name ,type)
                       (let* ([action (state-action-ir value src environment witness-ids)]
                              [bindings
                                (vector
                                  (object (cons "name" (sourced-rust-var-name var-name))
                                          (cons "ty" (type-ir type src))
                                          (cons "value"
                                            (call-with-rust-origin "expression" (expression-origin value) #t
                                              (lambda () (kind "unit")) (expression-operation-origin value)))))])
                         (prepend-action-ir action
                           (scope bindings
                             (cons (cons var-name
                                         (object (cons "kind" "parameter")
                                                 (cons "name" (rust-var-name var-name))))
                                   environment))))])
                    (stateful-bindings-ir (list local) (list value) src environment witness-ids scope))))))

      (define (stateful-return-plan-ir expr expected-type owner-src environment witness-ids . finish*)
        (call-with-rust-origin "return_plan" (expression-origin expr)
          (expression-origin-preserve? expr)
          (lambda ()
            (parameterize ([current-counter-environment environment])
              (stateful-return-plan-ir-value expr expected-type owner-src environment witness-ids
                (if (null? finish*) (lambda (value) value) (car finish*))))) (expression-operation-origin expr)))

      ;; A uniform source literal already has one checked Rust element carrier.
      ;; Materialize that source as a Vector before its aggregate conversion,
      ;; keeping the original bound (not the wider destination bound). This
      ;; avoids a generated N-tuple type at the source-value boundary. Mixed
      ;; carriers retain their exact Tuple source and the same native Coerce.
      (define (uniform-vector-literal-source-type source)
        (nanopass-case (Lnodisclose Type) source
          [(ttuple ,src ,type* ...)
           (and (pair? type*)
                (let ([element (car type*)])
                  (and (for-all (lambda (other)
                                   (equal? (type-ir-value element src)
                                           (type-ir-value other src)))
                                (cdr type*))
                       (with-output-language (Lnodisclose Type)
                         `(tvector ,src ,(length type*) ,element)))))]
          [else #f]))

      (define (stateful-return-plan-ir-value expr expected-type owner-src environment witness-ids finish)
        (nanopass-case (Lnodisclose Expression) expr
          [(safe-cast ,src ,type ,type^ ,expr^)
           (if (or (return-value-widening? type type^)
                   (vector-value-widening? type type^)
                   (stateful-vector-literal-return? expr^ type))
               ;; Reach the original source value after its actions, then
               ;; apply the existing checked conversion exactly once. The
               ;; supplied source type retains intermediate casts and guards.
               (stateful-return-plan-ir expr^
                 (if (stateful-vector-literal-return? expr^ type)
                     (or (uniform-vector-literal-source-type type^) type^)
                     type^)
                 src environment witness-ids
                 (lambda (value)
                   (finish (return-widening-ir type value))))
               (object (cons "kind" "value")
                       (cons "value"
                             (finish (stateful-typed-expression-ir expr expected-type owner-src witness-ids)))))]
          [(return ,src ,expr)
           (stateful-return-plan-ir expr expected-type src environment witness-ids finish)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (if (exists unit-mutation-initializer? local* expr*)
               (unit-initializer-bindings-ir local* expr* src environment witness-ids
                 (lambda (bindings result)
                   (object (cons "kind" "let") (cons "bindings" bindings) (cons "result" result)))
                 (lambda (action result)
                   (object (cons "kind" "sequence") (cons "actions" (vector action)) (cons "result" result)))
                 (lambda (environment^)
                   (stateful-return-plan-ir expr expected-type src environment^ witness-ids finish)))
               (stateful-bindings-ir local* expr* src environment witness-ids
                 (lambda (bindings environment^)
                   (object (cons "kind" "let")
                           (cons "bindings" bindings)
                           (cons "result"
                                 (stateful-return-plan-ir expr expected-type src environment^ witness-ids finish))))))]
          [(seq ,src ,expr* ... ,expr)
           (if (checked-unsigned-subtraction? expr* expr)
               ;; Keep the compiler-inserted guard folded into the same checked
               ;; arithmetic value, as on the ordinary expression path.
               (object (cons "kind" "value")
                       (cons "value"
                             (finish (stateful-typed-expression-ir expr expected-type src witness-ids))))
               (object (cons "kind" "sequence")
                       (cons "actions"
                             (list->vector
                               (map (lambda (action)
                                      (state-action-ir action src environment witness-ids)) expr*)))
                       (cons "result"
                             (stateful-return-plan-ir expr expected-type src environment witness-ids finish))))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "conditional")
                   (cons "condition" (stateful-expression-ir expr0 src witness-ids))
                   (cons "then"
                         (stateful-return-plan-ir expr1 expected-type src environment witness-ids finish))
                   (cons "otherwise"
                         (stateful-return-plan-ir expr2 expected-type src environment witness-ids finish)))]
          [else
           (if (and (unit-return-type? expected-type)
                    (or (unit-set-insert-return-leaf? expr)
                        (unit-map-mutation-return-leaf? expr)
                        (unit-root-field-set-mutation-return-leaf? expr)
                        (unit-root-field-list-mutation-return-leaf? expr)))
               (object (cons "kind" "sequence")
                       (cons "actions" (vector (state-action-ir expr owner-src environment witness-ids)))
                       (cons "result" (object (cons "kind" "value")
                                              (cons "value" (finish (kind "unit"))))))
               (object (cons "kind" "value")
                       (cons "value"
                             (finish (stateful-typed-expression-ir expr expected-type owner-src witness-ids)))))]))

      ;; A lexical Fold keeps its actual reducer body and typed formal carriers.
      ;; The paired schema20 consumer checks every annotation independently.
      (define (stateful-fold-ir src len fun expr0 type0 map-args witness-ids)
        (define (formal name type)
          (object (cons "name" name) (cons "ty" (type-ir type src))))
        (define (source-ir expr source-type item-type)
          (let* ([bytes? (bytes-carrier-width source-type)]
                 [value (stateful-typed-expression-ir expr source-type src witness-ids)])
            (if (not bytes?)
                value
                (let* ([decoded (object (cons "kind" "bytes_to_vector")
                                        (cons "value" value) (cons "length" len))]
                       [carrier (byte-vector-type src len)]
                       [target (with-output-language (Lnodisclose Type)
                                 `(tvector ,src ,len ,item-type))])
                  (if (equal? (type-ir carrier src) (type-ir target src))
                      decoded
                      (object (cons "kind" "coerce")
                              (cons "value" decoded) (cons "ty" (type-ir target src))))))))
        (define (emit formals body-ir)
          (unless (= (length formals) (+ 1 (length map-args)))
            (source-errorf src "Rust Fold reducer needs an accumulator and one item per iterable"))
          (let* ([initial-ir (stateful-typed-expression-ir expr0 type0 src witness-ids)]
                 [sources-ir
                   (map (lambda (arg)
                          (nanopass-case (Lnodisclose Map-Argument) arg
                            [(,expr ,type1 ,type2)
                             (source-ir expr type1 type2)])) map-args)]
                 [reducer-ir (body-ir)])
            (object (cons "kind" "vector_fold")
                    (cons "accumulator" (car formals))
                    (cons "items" (list->vector (cdr formals)))
                    (cons "initial" initial-ir)
                    (cons "sources" (list->vector sources-ir))
                    (cons "body" reducer-ir)
                    (cons "length" len))))
        (nanopass-case (Lnodisclose Function) fun
          [(fref ,src^ ,function-name)
           (let* ([types (eq-hashtable-ref call-argument-types function-name #f)]
                  [names (cons "__compact_fold_accumulator"
                               (map (lambda (i) (format "__compact_fold_item_~a" i))
                                    (enumerate map-args)))])
             (unless (and types (= (length types) (length names)))
               (source-errorf src "Rust Fold reducer signature differs from iterable arity"))
             (emit (map formal names types)
               (lambda ()
                 (object (cons "kind" "value")
                         (cons "value"
                         (object (cons "kind" (if (eq-hashtable-ref witness-ids function-name #f)
                                          "witness_call" "call"))
                         (cons "name" (rust-function-name function-name))
                         (cons "arguments"
                               (list->vector
                                 (map (lambda (name)
                                        (object (cons "kind" "parameter") (cons "name" name))) names)))))))))]
          [(circuit ,src^ (,arg* ...) ,type ,expr)
           (let ([variable-types (if (current-variable-types)
                                     (hashtable-copy (current-variable-types) #t)
                                     (make-eq-hashtable))]
                 [index-domains (if (current-static-fold-index-domains)
                                    (hashtable-copy (current-static-fold-index-domains) #t)
                                    (make-eq-hashtable))]
                 [byte-index-domains (if (current-static-byte-fold-index-domains)
                                         (hashtable-copy (current-static-byte-fold-index-domains) #t)
                                         (make-eq-hashtable))])
             (unless (= (length arg*) (+ 1 (length map-args)))
               (source-errorf src "Rust Fold reducer needs an accumulator and one item per iterable"))
             (for-each
               (lambda (arg map-arg)
                 (nanopass-case (Lnodisclose Argument) arg
                   [(,var-name ,type^)
                    (nanopass-case (Lnodisclose Map-Argument) map-arg
                      [(,expr1 ,type1 ,type2)
                       (let ([domain (literal-fold-index-domain expr1 len type2)]
                             [byte-domain (literal-byte-fold-index-domain expr1 len type2)])
                         (when domain (eq-hashtable-set! index-domains var-name domain))
                         (when byte-domain
                           (eq-hashtable-set! byte-index-domains var-name byte-domain)))])]))
               (cdr arg*) map-args)
             (for-each (lambda (arg)
                         (nanopass-case (Lnodisclose Argument) arg
                           [(,var-name ,type^)
                            (eq-hashtable-set! variable-types var-name type^)])) arg*)
             (parameterize ([current-variable-types variable-types]
                            [current-static-fold-index-domains index-domains]
                            [current-static-byte-fold-index-domains byte-index-domains])
               (emit (map (lambda (arg) (argument-ir arg src)) arg*)
                 (lambda ()
                   (if (stateful-body-has-storage-mutation? expr)
                       (stateful-return-plan-ir expr type src
                         (append
                           (map (lambda (arg)
                                  (nanopass-case (Lnodisclose Argument) arg
                                    [(,var-name ,type^)
                                     (cons var-name (object (cons "kind" "parameter")
                                                            (cons "name" (rust-var-name var-name))))])) arg*)
                           (current-counter-environment)) witness-ids)
                       (object (cons "kind" "value")
                               (cons "value" (stateful-typed-expression-ir expr type src witness-ids))))))))]
          [else (source-errorf src "Rust backend does not support this Fold reducer form")]))

      ;; Stateful expressions keep witness calls explicit so Rust can evaluate
      ;; them in order and append each private transcript value exactly once.
      (define (stateful-typed-expression-ir value-expr expected-type owner-src witness-ids)
        (call-with-rust-origin "expression" (expression-origin value-expr) #t
          (lambda () (stateful-typed-expression-ir-value value-expr (unsigned-canonical-type expected-type) owner-src witness-ids)) (expression-operation-origin value-expr)))

      (define (stateful-typed-expression-ir-value value-expr expected-type owner-src witness-ids)
        (nanopass-case (Lnodisclose Expression) value-expr
          [(return ,src ,expr)
           (stateful-return-expression-ir expr expected-type src witness-ids)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (stateful-bindings-ir local* expr* src (current-counter-environment) witness-ids
             (lambda (bindings environment^)
               (object (cons "kind" "let")
                       (cons "bindings" bindings)
                       (cons "body" (stateful-typed-expression-ir expr expected-type src witness-ids)))))]
          [(seq ,src ,expr* ... ,expr)
           (if (checked-unsigned-subtraction? expr* expr)
               (stateful-typed-expression-ir expr expected-type src witness-ids)
               (object (cons "kind" "sequence")
                       (cons "steps" (list->vector
                                      (map (lambda (step) (stateful-expression-ir step src witness-ids)) expr*)))
                       (cons "value" (stateful-typed-expression-ir expr expected-type src witness-ids))))]
          [(+ ,src ,mbits ,expr1 ,expr2)
           (stateful-typed-unsigned-arithmetic-ir "unsigned_add" value-expr expected-type
             src mbits expr1 expr2 owner-src witness-ids)]
          [(- ,src ,mbits ,expr1 ,expr2)
           (stateful-typed-unsigned-arithmetic-ir "unsigned_subtract" value-expr expected-type
             src mbits expr1 expr2 owner-src witness-ids)]
          [(* ,src ,mbits ,expr1 ,expr2)
           (stateful-typed-unsigned-arithmetic-ir "unsigned_multiply" value-expr expected-type
             src mbits expr1 expr2 owner-src witness-ids)]
          [(var-ref ,src ,var-name)
           (typed-expression-ir value-expr expected-type owner-src)]
          [(tuple-slice ,src ,type ,expr ,kindex ,len)
           (stateful-typed-expression-ir
             (expanded-vector-slice src type expr kindex len #f)
             expected-type src witness-ids)]
          [(vector-slice ,src ,type ,expr ,index ,len)
           (stateful-typed-expression-ir
             (expanded-constant-vector-slice value-expr src type expr index len)
             expected-type src witness-ids)]
          [(vector ,src ,tuple-arg* ...)
           (guard (literal-has-spread? tuple-arg*))
           (stateful-typed-expression-ir
             (expanded-spread-literal src tuple-arg* expected-type)
             expected-type src witness-ids)]
          [(tuple ,src ,tuple-arg* ...)
           (guard (literal-has-spread? tuple-arg*))
           (stateful-typed-expression-ir
             (expanded-spread-literal src tuple-arg* expected-type)
             expected-type src witness-ids)]
          [(tuple ,src ,tuple-arg* ...)
           (nanopass-case (Lnodisclose Type) expected-type
             [(tvector ,src^ ,len ,type)
              (reject-spreads tuple-arg* "vector")
              (unless (= (length tuple-arg*) len)
                (source-errorf src "Rust vector literal length does not match its type"))
              (object (cons "kind" "vector")
                      (cons "element" (type-ir type src))
                      (cons "elements"
                            (list->vector
                              (map (lambda (arg)
                                     (nanopass-case (Lnodisclose Tuple-Argument) arg
                                       [(single ,src1 ,expr)
                                        (stateful-typed-expression-ir expr type src1 witness-ids)]
                                       [else (source-errorf src "Rust backend does not yet support vector spreads")]))
                                   tuple-arg*))))]
             [(ttuple ,src^ ,type* ...)
              (reject-spreads tuple-arg* "tuple")
              (unless (= (length tuple-arg*) (length type*))
                (source-errorf src "Rust tuple literal length does not match its type"))
              (if (null? type*)
                  (kind "unit")
                  (object (cons "kind" "tuple")
                          (cons "elements"
                                (list->vector
                                  (map (lambda (arg ty)
                                         (nanopass-case (Lnodisclose Tuple-Argument) arg
                                           [(single ,src1 ,expr)
                                            (stateful-typed-expression-ir expr ty src1 witness-ids)]
                                           [else (source-errorf src "Rust backend does not yet support tuple spreads")]))
                                       tuple-arg* type*)))))]
             [else (stateful-expression-ir value-expr owner-src witness-ids)])]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "if")
                   (cons "condition" (stateful-expression-ir expr0 src witness-ids))
                   (cons "then" (object (cons "kind" "coerce")
                                        (cons "value" (stateful-typed-expression-ir expr1 expected-type src witness-ids))
                                        (cons "ty" (type-ir expected-type src))))
                   (cons "otherwise" (object (cons "kind" "coerce")
                                             (cons "value" (stateful-typed-expression-ir expr2 expected-type src witness-ids))
                                             (cons "ty" (type-ir expected-type src)))))]
          [(quote ,src ,datum)
           (typed-expression-ir value-expr expected-type src)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (if (nonidentity-vector-widening-cast? value-expr)
               (object (cons "kind" "coerce")
                       (cons "value" (stateful-typed-expression-ir expr type^ src witness-ids))
                       (cons "ty" (type-ir type src)))
               (nanopass-case (Lnodisclose Type) (unsigned-canonical-type type)
             [(tfield ,src^)
              (if (maybe-nonnegative-integer-literal expr src)
                  (expression-ir value-expr owner-src)
                  (nanopass-case (Lnodisclose Type) (unsigned-canonical-type type^)
                    [(tunsigned ,src1 ,nat)
                     (object (cons "kind" "field_cast")
                             (cons "value" (stateful-typed-expression-ir expr type^ src witness-ids)))]
                    [else (source-errorf src "Rust backend does not yet support this Field cast")]))]
             [(tboolean ,src^) (stateful-expression-ir expr src witness-ids)]
             [(tunsigned ,src^ ,nat)
              (let ([literal (maybe-nonnegative-integer-literal expr src)])
                (if literal
                    (begin
                      (unless (<= literal nat)
                        (source-errorf src "Rust backend Uint literal exceeds its maximum"))
                      (object (cons "kind" "unsigned_literal")
                              (cons "value" (number->string literal))
                              (cons "max" (number->string nat))))
                    (object (cons "kind" "unsigned_cast")
                            (cons "max" (number->string nat))
                            (cons "value" (stateful-typed-expression-ir expr type^ src witness-ids)))))]
             [(tvector ,src^ ,len ,type1)
              ;; A checked aggregate cast can change nested Tuple/Vector
              ;; carriers even when it is not a Vector-to-Vector widening.
              ;; Preserve the frontend source carrier before the target Coerce;
              ;; typed conditional arms and their effects keep their owners.
              (object (cons "kind" "coerce")
                      (cons "value" (stateful-typed-expression-ir expr type^ src witness-ids))
                      (cons "ty" (type-ir type src)))]
             [(ttuple ,src^ ,type* ...)
              (object (cons "kind" "coerce")
                      (cons "value" (stateful-typed-expression-ir expr type^ src witness-ids))
                      (cons "ty" (type-ir type src)))]
             [else (stateful-expression-ir value-expr owner-src witness-ids)]))]
          [else (stateful-expression-ir value-expr owner-src witness-ids)]))

      (define (stateful-expression-ir value-expr owner-src witness-ids)
        (call-with-rust-origin "expression" (expression-origin value-expr)
          (expression-origin-preserve? value-expr)
          (lambda () (stateful-expression-ir-value value-expr owner-src witness-ids)) (expression-operation-origin value-expr)))

      ;; Match the pure typed arithmetic owner: analysis can declare a tighter
      ;; result than the rounded mbits carrier (notably constant 0 + 0).
      (define (stateful-typed-unsigned-arithmetic-ir kind value-expr expected-type
                src mbits expr1 expr2 owner-src witness-ids)
        (if mbits
            (nanopass-case (Lnodisclose Type) expected-type
              [(tunsigned ,src^ ,nat)
               (object (cons "kind" kind)
                       (cons "max" (number->string nat))
                       (cons "left" (stateful-unsigned-arithmetic-operand-ir expr1 src witness-ids))
                       (cons "right" (stateful-unsigned-arithmetic-operand-ir expr2 src witness-ids)))]
              [else (stateful-expression-ir value-expr owner-src witness-ids)])
            (stateful-expression-ir value-expr owner-src witness-ids)))

      (define (stateful-expression-ir-value value-expr owner-src witness-ids)
        (nanopass-case (Lnodisclose Expression) value-expr
          [(contract-call ,src ,elt-name (,expr ,type) ,expr* ...)
           (external-contract-call-ir src elt-name expr type expr* witness-ids)]
          [(vector-ref ,src ,type ,expr ,index)
           (or (static-fold-vector-ref-ir value-expr src type expr index
                 (lambda (value) (stateful-expression-ir value src witness-ids)))
               (stateful-expression-ir
                 (resolved-vector-expression value-expr src type expr index) owner-src witness-ids))]
          [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...)
           (stateful-fold-ir src len fun expr0 type0 (cons map-arg map-arg*) witness-ids)]
          [(return ,src ,expr) (stateful-expression-ir expr src witness-ids)]
          [(emit-log ,src ,nat ,len ,expr)
           (object (cons "kind" (case nat
                                  [(0) "emit_shielded_spend"]
                                  [(1) "emit_shielded_receive"]
                                  [(2) "emit_shielded_mint"]
                                  [(3) "emit_shielded_burn"]
                                  [(4) "emit_unshielded_spend"]
                                  [(5) "emit_unshielded_receive"]
                                  [(6) "emit_unshielded_mint"]
                                  [(7) "emit_unshielded_burn"]
                                  [(8) "emit_paused"]
                                  [(9) "emit_unpaused"]
                                  [(10) "emit_misc"]
                                  [else (assert cannot-happen)]))
                   (cons "value" (stateful-expression-ir expr src witness-ids)))]
          [(assert ,src ,expr ,mesg)
           (object (cons "kind" "assert")
                   (cons "condition" (stateful-expression-ir expr src witness-ids))
                   (cons "message" mesg))]
          [(new ,src ,type ,expr* ...)
           (nanopass-case (Lnodisclose Type) type
             [(tstruct ,src^ ,struct-name (,elt-name* ,type*) ...)
              (unless (= (length expr*) (length type*))
                (source-errorf src "Rust stateful struct literal field count does not match its type"))
              (object (cons "kind" "struct_literal")
                      (cons "ty" (type-ir type src))
                      (cons "fields"
                            (list->vector
                              (map (lambda (value field-type)
                                     (stateful-typed-expression-ir value field-type src witness-ids))
                                   expr* type*))))]
             [else (source-errorf src "Rust backend does not yet support this stateful struct literal")])]
          [(elt-ref ,src ,expr ,elt-name ,nat)
           (object (cons "kind" "struct_field")
                   (cons "value" (stateful-expression-ir expr src witness-ids))
                   (cons "field" (symbol->string elt-name))
                   (cons "index" nat))]
          [(tuple-ref ,src ,expr ,kindex)
           (object (cons "kind" "tuple_index")
                   (cons "value" (stateful-expression-ir expr src witness-ids))
                   (cons "index" kindex))]
          [(call ,src ,function-name ,expr* ...)
           (let ([name (id-sym function-name)])
             (cond
               [(eq-hashtable-ref witness-ids function-name #f)
                (let ([formal-types (eq-hashtable-ref call-argument-types function-name #f)])
                  (unless (and formal-types (= (length expr*) (length formal-types)))
                    (source-errorf src "Rust witness argument count differs from its declaration"))
                  (object (cons "kind" "witness_call")
                          (cons "name" (rust-function-name function-name))
                          (cons "arguments"
                                (list->vector
                                  (map (lambda (arg formal-type)
                                         (object (cons "kind" "coerce")
                                                 (cons "value" (stateful-expression-ir arg src witness-ids))
                                                 (cons "ty" (type-ir formal-type src))))
                                       expr* formal-types)))))]
               [(eq-hashtable-ref native-witness-ids function-name #f)
                (case name
                  [(ownPublicKey)
                   (unless (null? expr*) (source-errorf src "Rust native ownPublicKey expects no arguments"))
                   (object (cons "kind" "native_witness_call") (cons "builtin" "own_public_key"))]
                  [(createZswapInput createZswapOutput)
                   (let ([formal-types (eq-hashtable-ref call-argument-types function-name #f)])
                     (unless (and formal-types (= (length expr*) (length formal-types))
                                  (= (length expr*) (if (eq? name 'createZswapInput) 1 2)))
                       (source-errorf src "Rust native ~a argument count differs from its declaration" name))
                     (let ([arguments (map (lambda (arg ty) (stateful-typed-expression-ir arg ty src witness-ids)) expr* formal-types)])
                       (if (eq? name 'createZswapInput)
                           (object (cons "kind" "create_zswap_input") (cons "coin" (car arguments)))
                           (object (cons "kind" "create_zswap_output") (cons "coin" (car arguments))
                                   (cons "recipient" (cadr arguments))))))]
                  [else (source-errorf src "Rust backend does not yet support native witness ~a" name)])]
               [(eq? name 'keccak256)
                (unless (= (length expr*) 1)
                  (source-errorf src "keccak256 expects one argument"))
                (keccak-ir (stateful-expression-ir (car expr*) src witness-ids))]
               [(eq-hashtable-ref secp256k1-unary-natives function-name #f) =>
                (lambda (kind)
                  (secp256k1-unary-ir kind src expr*
                    (lambda (value) (stateful-expression-ir value src witness-ids))))]
               [(memq name '(transientHash persistentHash sha512 degradeToTransient upgradeFromTransient
                              hashToCurve jubjubPointX jubjubPointY ecNeg jubjubScalarFromNative))
                (unless (= (length expr*) 1)
                  (source-errorf src "Rust backend native expects one argument"))
                (object (cons "kind" (case name
                                        [(transientHash) "transient_hash"]
                                        [(persistentHash) "persistent_hash"]
                                        [(sha512) "sha512"]
                                        [(degradeToTransient) "degrade_to_transient"]
                                        [(upgradeFromTransient) "upgrade_from_transient"]
                                        [(hashToCurve) "hash_to_curve"]
                                        [(jubjubPointX) "jubjub_point_x"]
                                        [(jubjubPointY) "jubjub_point_y"]
                                        [(ecNeg) "ec_neg"]
                                        [else "jubjub_scalar_from_native"]))
                        (cons "value" (stateful-expression-ir (car expr*) src witness-ids)))]
               [(eq-hashtable-ref curve-group-natives function-name #f) =>
                (lambda (kind)
                  (let ([lower (lambda (value) (stateful-expression-ir value src witness-ids))])
                    (curve-group-ir kind src expr* lower lower)))]
               [(memq name '(transientCommit persistentCommit))
                (unless (= (length expr*) 2)
                  (source-errorf src "Rust backend native expects two arguments"))
                (object (cons "kind" (if (eq? name 'transientCommit)
                                          "transient_commit"
                                          "persistent_commit"))
                        (cons "value" (stateful-expression-ir (car expr*) src witness-ids))
                        (cons "opening" (stateful-expression-ir (cadr expr*) src witness-ids)))]
               [(eq? name 'constructJubjubPoint)
                (unless (= (length expr*) 2)
                  (source-errorf src "Rust backend curve native expects two arguments"))
                (object (cons "kind" "construct_jubjub_point")
                        (cons "x" (stateful-expression-ir (car expr*) src witness-ids))
                        (cons "y" (stateful-expression-ir (cadr expr*) src witness-ids)))]
               [else
                (object (cons "kind" "call")
                        (cons "name" (rust-function-name function-name))
                        (cons "arguments" (stateful-call-arguments-ir function-name expr* src witness-ids)))]))]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (unless (or (eq? adt-name 'Kernel)
                          (and (pair? path-elt*)
                               (for-all (lambda (index) (and (integer? index) (<= 0 index 14))) path-elt*))
                          (and (eq? adt-name 'Map) (eq? ledger-op 'lookup)
                               (nested-map-path? path-elt*)))
                (source-errorf src "Rust backend requires an array-index ledger query path"))
              (when (and (eq? adt-name 'Kernel) (not (null? path-elt*)))
                (source-errorf src "Rust Kernel operation ~a requires its special empty path" ledger-op))
              (cond
                [(eq? adt-name 'Kernel)
                 (kernel-operation-ir ledger-op expr* type* type src
                   (lambda (arg ty) (stateful-typed-expression-ir arg ty src witness-ids)))]
                [(and (eq? adt-name '__compact_Cell) (eq? ledger-op 'read) (null? expr*))
                 (object (cons "kind" "cell_read")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'read) (null? expr*))
                 (object (cons "kind" "counter_read")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'lessThan) (= (length expr*) 1))
                 (object (cons "kind" "counter_less_than")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "threshold" (stateful-typed-expression-ir (car expr*) (car type*) src witness-ids)))]
                [(and (eq? adt-name 'Set) (eq? ledger-op 'member) (= (length expr*) 1))
                 (object (cons "kind" "set_member")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (stateful-typed-expression-ir (car expr*) (car adt-arg*) src witness-ids)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'member) (= (length expr*) 1))
                 (object (cons "kind" "map_member")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (stateful-typed-expression-ir (car expr*) (car adt-arg*) src witness-ids)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'lookup) (= (length expr*) 1))
                 (if (nested-map-path? path-elt*)
                     (nested-map-lookup-ir src ledger-field-name path-elt* (car expr*) (car adt-arg*)
                       (lambda (expr type src) (stateful-typed-expression-ir expr type src witness-ids)))
                     (object (cons "kind" "map_lookup")
                             (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                             (cons "index" (car path-elt*))
                             (cons "key" (stateful-typed-expression-ir (car expr*) (car adt-arg*) src witness-ids))))]
                [(and (eq? adt-name 'List) (eq? ledger-op 'length) (null? expr*))
                 (object (cons "kind" "list_length")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List) (eq? ledger-op 'isEmpty) (null? expr*))
                 (object (cons "kind" "list_is_empty")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List) (eq? ledger-op 'head) (null? expr*))
                 (object (cons "kind" "list_head")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "ty" (type-ir type src)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'checkRoot)
                      (= (length expr*) 1))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_check_root"
                                          "historic_merkle_check_root"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "root" (stateful-expression-ir (car expr*) src witness-ids)))]
                [(and (eq? adt-name 'Set) (eq? ledger-op 'isEmpty) (null? expr*))
                 (object (cons "kind" "set_is_empty")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Set) (eq? ledger-op 'size) (null? expr*))
                 (object (cons "kind" "set_size")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'isEmpty) (null? expr*))
                 (object (cons "kind" "map_is_empty")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'size) (null? expr*))
                 (object (cons "kind" "map_size")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [else (source-errorf src "Rust backend does not yet support this nested ledger query: ~a.~a" adt-name ledger-op)])])]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (or (and (boolean-carrier? type) (boolean-carrier? type^))
                      (and (field-carrier? type) (field-carrier? type^))))
           (stateful-expression-ir expr src witness-ids)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (let ([width (bytes-carrier-width type)])
                    (and width (eqv? width (bytes-carrier-width type^)))))
           (stateful-expression-ir expr src witness-ids)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (same-product-carrier? type type^ src))
           (stateful-expression-ir expr src witness-ids)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (enum-carrier? type) (enum-carrier? type^)
                  (equal? (type-ir type src) (type-ir type^ src)))
           (stateful-expression-ir expr src witness-ids)]
          [(cast-from-enum ,src ,type ,type^ ,expr)
           (enum-cast-ir type src (stateful-expression-ir expr src witness-ids))]
          [(cast-to-enum ,src ,type ,type^ ,expr)
           (enum-cast-ir type src (stateful-expression-ir expr src witness-ids))]
          [(safe-cast ,src ,type ,type^ ,expr)
           (guard (same-secp256k1-carrier? type type^))
           (stateful-typed-expression-ir expr type^ src witness-ids)]
          [(safe-cast ,src ,type ,type^ ,expr)
           (nanopass-case (Lnodisclose Type) (unsigned-canonical-type type)
             [(tfield ,src^)
              (if (maybe-nonnegative-integer-literal expr src)
                  (expression-ir value-expr owner-src)
                  (nanopass-case (Lnodisclose Type) (unsigned-canonical-type type^)
                    [(tunsigned ,src1 ,nat)
                     (object (cons "kind" "field_cast")
                             (cons "value" (stateful-typed-expression-ir expr type^ src witness-ids)))]
                    [else (source-errorf src "Rust backend does not yet support this Field cast")]))]
             [(tboolean ,src^) (stateful-expression-ir expr src witness-ids)]
             [(tunsigned ,src^ ,nat)
              (if (maybe-nonnegative-integer-literal expr src)
                  (expression-ir value-expr owner-src)
                  (object (cons "kind" "unsigned_cast")
                          (cons "max" (number->string nat))
                          (cons "value" (stateful-expression-ir expr src witness-ids))))]
             [else (expression-ir value-expr owner-src)])]
          [(secp256k1-arithmetic ,src ,arithmetic-op ,type ,expr1 ,expr2)
           (secp256k1-arithmetic-ir arithmetic-op
             (stateful-typed-expression-ir expr1 type src witness-ids)
             (stateful-typed-expression-ir expr2 type src witness-ids))]
          [(jubjub-cast ,src ,type ,expr)
           (jubjub-cast-ir src type (stateful-expression-ir expr src witness-ids))]
          [(secp256k1-bytes-cast ,src ,type ,expr)
           (secp256k1-cast-ir src type (stateful-expression-ir expr src witness-ids))]
          [(vector->bytes ,src ,len ,expr)
           (vector-to-bytes-ir src len expr
             (lambda (value type) (stateful-typed-expression-ir value type src witness-ids)))]
          [(bytes->vector ,src ,len ,expr)
           (object (cons "kind" "bytes_to_vector")
                   (cons "value" (stateful-expression-ir expr src witness-ids))
                   (cons "length" len))]
          [(bytes-slice ,src ,type ,expr ,index ,len)
           (bytes-slice-ir src expr index len
             (lambda (value) (stateful-expression-ir value src witness-ids)))]
          [(bytes-ref ,src ,type ,expr ,index)
           (or (static-fold-bytes-ref-ir value-expr src type expr index
                 (lambda (value) (stateful-expression-ir value src witness-ids)))
               (bytes-ref-ir value-expr src type expr index
                 (lambda (value) (stateful-expression-ir value src witness-ids))))]
          [(cast-from-bytes ,src ,type ,len ,expr)
           (bytes-cast-ir src type len expr (lambda (value) (stateful-expression-ir value src witness-ids)))]
          [(field->bytes ,src ,len ,expr)
           (field-to-bytes-ir src len expr (lambda (value) (stateful-expression-ir value src witness-ids)))]
          [(downcast-unsigned ,src ,nat? ,nat (jubjub-cast ,src^ ,type ,expr^))
           (guard (not nat?))
           (jubjub-cast-ir src
             (with-output-language (Lnodisclose Type) `(tunsigned ,src ,nat))
             (stateful-expression-ir expr^ src witness-ids))]
          [(downcast-unsigned ,src ,nat? ,nat ,expr)
           (unsigned-downcast-ir src nat? nat expr
             (lambda (value) (stateful-expression-ir value src witness-ids)))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "if")
                   (cons "condition" (stateful-expression-ir expr0 src witness-ids))
                   (cons "then" (stateful-expression-ir expr1 src witness-ids))
                   (cons "otherwise" (stateful-expression-ir expr2 src witness-ids)))]
          [(== ,src ,type ,expr1 ,expr2)
           (object (cons "kind" "equal")
                   (cons "left" (stateful-typed-expression-ir expr1 type src witness-ids))
                   (cons "right" (stateful-typed-expression-ir expr2 type src witness-ids)))]
          [(< ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "less")
                   (cons "left" (stateful-expression-ir expr1 src witness-ids))
                   (cons "right" (stateful-expression-ir expr2 src witness-ids)))]
          [(<= ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "less_equal")
                   (cons "left" (stateful-expression-ir expr1 src witness-ids))
                   (cons "right" (stateful-expression-ir expr2 src witness-ids)))]
          [(> ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "greater")
                   (cons "left" (stateful-expression-ir expr1 src witness-ids))
                   (cons "right" (stateful-expression-ir expr2 src witness-ids)))]
          [(>= ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "compare") (cons "operator" "greater_equal")
                   (cons "left" (stateful-expression-ir expr1 src witness-ids))
                   (cons "right" (stateful-expression-ir expr2 src witness-ids)))]
          [(!= ,src ,type ,expr1 ,expr2)
           (object (cons "kind" "not_equal")
                   (cons "left" (stateful-typed-expression-ir expr1 type src witness-ids))
                   (cons "right" (stateful-typed-expression-ir expr2 type src witness-ids)))]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (stateful-bindings-ir local* expr* src (current-counter-environment) witness-ids
             (lambda (bindings environment^)
               (object (cons "kind" "let")
                       (cons "bindings" bindings)
                       (cons "body" (stateful-expression-ir expr src witness-ids)))))]
          [(seq ,src ,expr* ... ,expr)
           (if (checked-unsigned-subtraction? expr* expr)
               (stateful-expression-ir expr src witness-ids)
               (object (cons "kind" "sequence")
                       (cons "steps" (list->vector (map (lambda (step) (stateful-expression-ir step src witness-ids)) expr*)))
                       (cons "value" (stateful-expression-ir expr src witness-ids))))]
          [(tuple ,src ,tuple-arg* ...)
           (reject-spreads tuple-arg* "tuple")
           (if (null? tuple-arg*)
               (kind "unit")
               (object (cons "kind" "tuple")
                       (cons "elements"
                             (list->vector
                               (map (lambda (arg)
                                      (nanopass-case (Lnodisclose Tuple-Argument) arg
                                        [(single ,src ,expr)
                                         (stateful-expression-ir expr src witness-ids)]
                                        [else (source-errorf src "Rust backend does not yet support tuple spreads")]))
                                    tuple-arg*)))))]
          [(+ ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (object (cons "kind" "unsigned_add")
                       (cons "max" (number->string (- (expt 2 mbits) 1)))
                       (cons "left" (stateful-unsigned-arithmetic-operand-ir expr1 src witness-ids))
                       (cons "right" (stateful-unsigned-arithmetic-operand-ir expr2 src witness-ids)))
               (object (cons "kind" "add")
                       (cons "left" (stateful-expression-ir expr1 src witness-ids))
                       (cons "right" (stateful-expression-ir expr2 src witness-ids))))]
          [(- ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (object (cons "kind" "unsigned_subtract")
                       (cons "max" (number->string (- (expt 2 mbits) 1)))
                       (cons "left" (stateful-unsigned-arithmetic-operand-ir expr1 src witness-ids))
                       (cons "right" (stateful-unsigned-arithmetic-operand-ir expr2 src witness-ids)))
               (object (cons "kind" "subtract")
                       (cons "left" (stateful-expression-ir expr1 src witness-ids))
                       (cons "right" (stateful-expression-ir expr2 src witness-ids))))]
          [(* ,src ,mbits ,expr1 ,expr2)
           (if mbits
               (object (cons "kind" "unsigned_multiply")
                       (cons "max" (number->string (- (expt 2 mbits) 1)))
                       (cons "left" (stateful-unsigned-arithmetic-operand-ir expr1 src witness-ids))
                       (cons "right" (stateful-unsigned-arithmetic-operand-ir expr2 src witness-ids)))
               (object (cons "kind" "multiply")
                       (cons "left" (stateful-expression-ir expr1 src witness-ids))
                       (cons "right" (stateful-expression-ir expr2 src witness-ids))))]
          [else (expression-ir value-expr owner-src)]))

      ;; This representation-only identity check deliberately excludes aliases,
      ;; named/opaque carriers, and unknown types. Their existing checked Coerce
      ;; remains the owner even when the emitted Rust carrier happens to match.
      (define (stateful-return-identity-type? type)
        (nanopass-case (Lnodisclose Type) type
          [(tboolean ,src) #t]
          [(tfield ,src) #t]
          [(tunsigned ,src ,nat) #t]
          [(tbytes ,src ,len) #t]
          [(ttuple ,src ,type* ...)
           (for-all stateful-return-identity-type? type*)]
          [(tvector ,src ,len ,type^)
           (stateful-return-identity-type? type^)]
          [else #f]))

      (define stateful-return-ir
        (case-lambda
          [(return-expr expected-type owner-src witness-ids)
           (stateful-return-ir return-expr expected-type owner-src witness-ids #f)]
          [(return-expr expected-type owner-src witness-ids argument-types)
           (call-with-rust-origin "return_plan" (expression-origin return-expr)
             (expression-origin-preserve? return-expr)
             (lambda ()
               (stateful-return-ir-value return-expr expected-type owner-src witness-ids argument-types))
             (expression-operation-origin return-expr))]))

      ;; Preserve the analyzed zero singleton through return wrappers. Other
      ;; result annotations retain their historical untyped expression owner.
      (define (stateful-return-expression-ir expr expected-type src witness-ids)
        (nanopass-case (Lnodisclose Type) (unsigned-canonical-type expected-type)
          [(tunsigned ,src^ ,nat)
           (if (= nat 0)
               (stateful-typed-expression-ir expr expected-type src witness-ids)
               (stateful-expression-ir expr src witness-ids))]
          [else (stateful-expression-ir expr src witness-ids)]))

      (define (stateful-return-ir-value return-expr expected-type owner-src witness-ids argument-types)
        (nanopass-case (Lnodisclose Expression) return-expr
          [(emit-log ,src ,nat ,len ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(quote ,src ,datum)
           (guard (boolean? datum))
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(return ,src ,expr) (stateful-return-ir expr expected-type src witness-ids argument-types)]
          [(seq ,src ,expr* ... ,expr) (stateful-return-ir expr expected-type src witness-ids argument-types)]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (if (and (let-scope-needs-action? local* expr)
                    (stateful-body-has-actions? expr))
               (stateful-return-ir expr expected-type src witness-ids argument-types)
               (object (cons "kind" "expression")
                       (cons "value" (stateful-return-expression-ir return-expr expected-type src witness-ids))))]
          [(var-ref ,src ,var-name)
           (object (cons "kind" "expression")
                   (cons "value"
                         ;; Frontend sametype? deliberately equates recursive
                         ;; Tuple/Vector carriers, so this boundary may have no
                         ;; safe-cast node. Preserve the declared Vector result;
                         ;; checked Coerce still validates the actual carrier.
                         (nanopass-case (Lnodisclose Type) (vector-carrier-type expected-type)
                           [(tvector ,src^ ,len ,type)
                            (let* ([argument (and argument-types (assq var-name argument-types))]
                                   [actual-type (and argument (cdr argument))])
                              ;; Only the current callable's hygienic formal IDs
                              ;; are known here. Local/unknown bindings keep Coerce.
                              ;; Do not use frontend sametype?: it also equates
                              ;; Tuple/Vector carriers that still need conversion.
                              (if (and actual-type
                                       (stateful-return-identity-type? actual-type)
                                       (stateful-return-identity-type? expected-type)
                                       (equal? (type-ir actual-type src)
                                               (type-ir expected-type src)))
                                  (expression-ir return-expr src)
                                  (object (cons "kind" "coerce")
                                          (cons "value" (expression-ir return-expr src))
                                          (cons "ty" (type-ir expected-type src)))))]
                           [else (expression-ir return-expr src)])))]
          [(new ,src ,type ,expr* ...)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(elt-ref ,src ,expr ,elt-name ,nat)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(call ,src ,function-name ,expr* ...)
           (if (or (eq-hashtable-ref witness-ids function-name #f)
                   (memq (id-sym function-name)
                         '(transientHash transientCommit persistentHash persistentCommit keccak256 sha512
                           degradeToTransient upgradeFromTransient hashToCurve
                           jubjubPointX jubjubPointY ecAdd ecNeg ecMul ecMulGenerator constructJubjubPoint
                           jubjubScalarFromNative)))
               (object (cons "kind" "expression")
                       (cons "value" (stateful-expression-ir return-expr src witness-ids)))
               (object (cons "kind" "expression")
                       (cons "value" (stateful-expression-ir return-expr src witness-ids))))]
          [(tuple ,src ,tuple-arg* ...)
           (if (null? tuple-arg*)
               (kind "unit")
               (object (cons "kind" "expression")
                       (cons "value" (stateful-expression-ir return-expr src witness-ids))))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-return-expression-ir return-expr expected-type src witness-ids)))]
          [(== ,src ,type ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(< ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(<= ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(> ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(>= ,src ,bits ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(!= ,src ,type ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(safe-cast ,src ,type ,type^ ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(secp256k1-arithmetic ,src ,arithmetic-op ,type ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(jubjub-cast ,src ,type ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(secp256k1-bytes-cast ,src ,type ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(cast-from-enum ,src ,type ,type^ ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(cast-to-enum ,src ,type ,type^ ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(cast-from-bytes ,src ,type ,len ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(field->bytes ,src ,len ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(downcast-unsigned ,src ,nat? ,nat ,expr)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(+ ,src ,mbits ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(- ,src ,mbits ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
          [(* ,src ,mbits ,expr1 ,expr2)
           (object (cons "kind" "expression")
                   (cons "value" (stateful-return-expression-ir return-expr expected-type src witness-ids)))]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (unless (or (eq? adt-name 'Kernel)
                          (and (pair? path-elt*)
                               (for-all (lambda (index) (and (integer? index) (<= 0 index 14))) path-elt*))
                          (and (eq? adt-name 'Map) (eq? ledger-op 'lookup)
                               (nested-map-path? path-elt*)))
                (source-errorf src "Rust backend requires an array-index ledger path"))
              (cond
                [(eq? adt-name 'Kernel)
                 (object (cons "kind" "expression")
                         (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
                [(and (eq? adt-name '__compact_Cell)
                      (eq? ledger-op 'read)
                      (null? expr*))
                 (object (cons "kind" "cell_read")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'lessThan) (= (length expr*) 1))
                 (object (cons "kind" "expression")
                         (cons "value" (stateful-expression-ir return-expr src witness-ids)))]
                [(and (eq? adt-name 'Counter)
                      (eq? ledger-op 'read)
                      (null? expr*))
                 (object (cons "kind" "counter_read")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Set)
                      (eq? ledger-op 'member)
                      (= (length expr*) 1))
                 (object (cons "kind" "set_member")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name 'Set)
                      (eq? ledger-op 'size)
                      (null? expr*))
                 (object (cons "kind" "set_size")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Set)
                      (eq? ledger-op 'isEmpty)
                      (null? expr*))
                 (object (cons "kind" "set_is_empty")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Map)
                      (eq? ledger-op 'member)
                      (= (length expr*) 1))
                 (object (cons "kind" "map_member")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (typed-expression-ir (car expr*) (car adt-arg*) src)))]
                [(and (eq? adt-name 'Map)
                      (eq? ledger-op 'lookup)
                      (= (length expr*) 1))
                 (if (nested-map-path? path-elt*)
                     (object (cons "kind" "expression")
                             (cons "value" (stateful-expression-ir return-expr src witness-ids)))
                     (object (cons "kind" "map_lookup")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (typed-expression-ir (car expr*) (car adt-arg*) src))))]
                [(and (eq? adt-name 'Map)
                      (eq? ledger-op 'size)
                      (null? expr*))
                 (object (cons "kind" "map_size")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Map)
                      (eq? ledger-op 'isEmpty)
                      (null? expr*))
                 (object (cons "kind" "map_is_empty")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List)
                      (eq? ledger-op 'length)
                      (null? expr*))
                 (object (cons "kind" "list_length")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List)
                      (eq? ledger-op 'isEmpty)
                      (null? expr*))
                 (object (cons "kind" "list_is_empty")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List)
                      (eq? ledger-op 'head)
                      (null? expr*))
                 (object (cons "kind" "list_head")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'isFull)
                      (null? expr*))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_is_full"
                                          "historic_merkle_is_full"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (memq adt-name '(MerkleTree HistoricMerkleTree))
                      (eq? ledger-op 'checkRoot)
                      (= (length expr*) 1))
                 (object (cons "kind" (if (eq? adt-name 'MerkleTree)
                                          "merkle_check_root"
                                          "historic_merkle_check_root"))
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "root" (expression-ir (car expr*) src)))]
                [else (source-errorf src "Rust backend does not yet support this ledger return operation")])])]
          [else (source-errorf owner-src "Rust backend does not yet support this stateful return value")]))

      (define (stateful-circuit-ir pelt export-alist witness-ids circuits)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(circuit ,src ,function-name (,arg* ...) ,type ,expr)
           (if (id-pure? function-name)
               circuits
               (let* ([names (exported-names function-name export-alist)]
                      [internal-name (rust-function-name function-name)]
                      [environment
                        (map (lambda (arg)
                               (nanopass-case (Lnodisclose Argument) arg
                                 [(,var-name ,type)
                                  (cons var-name (object (cons "kind" "parameter")
                                                        (cons "name" (rust-var-name var-name))))])) arg*)]
                      [vector-literal-return? (stateful-vector-literal-return? expr type)]
                      [vector-value-return? (stateful-vector-value-widening-return? expr type)]
                      [local-vector-widening? (stateful-local-vector-widening? expr)]
                      [effectful-return? (or (stateful-body-has-external-contract-call? expr)
                                             vector-literal-return? vector-value-return? local-vector-widening?
                                             (has-unit-mutation-initializer? expr)
                                             (or (and (unit-return-type? type)
                                                      (or (terminal-unit-set-insert-return? expr)
                                                          (terminal-unit-map-mutation-return? expr)
                                                          (terminal-unit-root-field-set-mutation-return? expr)
                                                          (terminal-unit-root-field-list-mutation-return? expr)))
                                                 (and (not (unit-return-type? type))
                                                      (or (terminal-storage-mutation-conditional? expr)
                                                          (lexical-storage-mutation-return? expr)))))]
                      [all-names (if (member internal-name names)
                                     names
                                     (append names (list internal-name)))])
                 (append
                   (map (lambda (name)
                          (with-source src
                            (parameterize ([current-counter-environment environment])
                            (append
                              (object (cons "name" name)
                                    (cons "parameters" (list->vector (map (lambda (arg) (argument-ir arg src)) arg*)))
                                    (cons "result" (type-ir type src))
                                    (cons "return_value"
                                          (if effectful-return?
                                              (object (cons "kind" "effectful")
                                                      (cons "body"
                                                            (stateful-return-plan-ir expr
                                                              (if (or vector-literal-return? vector-value-return? local-vector-widening?) (vector-carrier-type type) type) src
                                                              (map (lambda (arg)
                                                                     (nanopass-case (Lnodisclose Argument) arg
                                                                       [(,var-name ,type)
                                                                        (cons var-name
                                                                              (object (cons "kind" "parameter")
                                                                                      (cons "name" (rust-var-name var-name))))]))
                                                                   arg*) witness-ids)))
                                              (stateful-return-ir expr type src witness-ids
                                                (map (lambda (arg)
                                                       (nanopass-case (Lnodisclose Argument) arg
                                                         [(,var-name ,type)
                                                          (cons var-name type)])) arg*))))
                                    (cons "actions"
                                          (if effectful-return?
                                              (vector)
                                              (stateful-body-ir expr src
                                                (map (lambda (arg)
                                                       (nanopass-case (Lnodisclose Argument) arg
                                                         [(,var-name ,type)
                                                          (cons var-name
                                                                (object (cons "kind" "parameter")
                                                                        (cons "name" (rust-var-name var-name))))]))
                                                     arg*) witness-ids))))
                              (if (member name names) '() (list (cons "internal" #t)))))))
                        all-names)
                   circuits)))]
          [else circuits]))

      (define (empty-constructor-expression? expr)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (empty-constructor-expression? expr)]
          [(tuple ,src ,tuple-arg* ...) (null? tuple-arg*)]
          [else #f]))

      (define (constructor-counter-environment parameters bindings)
        (append
          (fold-left
            (lambda (environment binding)
              (let* ([value (cdr binding)]
                     [kind-entry (assoc "kind" value)])
                (if (and kind-entry (string=? (cdr kind-entry) "unsigned_literal"))
                    (let ([amount (string->number (cdr (assoc "value" value)))])
                      (if (and (integer? amount) (<= 0 amount 65535))
                          (cons (cons (car binding)
                                      (object (cons "kind" "literal") (cons "value" amount)))
                                environment)
                          environment))
                    environment)))
            '() bindings)
          (map (lambda (name)
                 (cons name (object (cons "kind" "parameter")
                                    (cons "name" (rust-var-name name)))))
               parameters)))

      ;; Constructor literals retain the same expected-type inference as pure
      ;; expressions. A direct witness call instead needs an explicit effect
      ;; node so the Rust constructor can thread private state.
      (define (constructor-typed-expression-ir expr expected-type owner-src witness-ids)
        (nanopass-case (Lnodisclose Expression) expr
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (stateful-typed-expression-ir expr expected-type owner-src witness-ids)]
          [(call ,src ,function-name ,expr* ...)
           (if (eq-hashtable-ref witness-ids function-name #f)
               (stateful-typed-expression-ir expr expected-type owner-src witness-ids)
               (typed-expression-ir expr expected-type owner-src))]
          [else (typed-expression-ir expr expected-type owner-src)]))

      (define (constructor-value-ir expr expected-type parameters bindings owner-src witness-ids)
        (call-with-rust-origin "expression" (expression-origin expr)
          (expression-origin-preserve? expr)
          (lambda () (constructor-value-ir-value expr expected-type parameters bindings owner-src witness-ids)) (expression-operation-origin expr)))

      (define (constructor-value-ir-value expr expected-type parameters bindings owner-src witness-ids)
        (nanopass-case (Lnodisclose Expression) expr
          [(var-ref ,src ,var-name)
           (let ([binding (assq var-name bindings)])
             (cond
               [binding (expression-ir expr src)]
               [(memq var-name parameters) (expression-ir expr src)]
               [else (source-errorf src "Rust constructor value must be a parameter or typed literal")]))]
          [else (constructor-typed-expression-ir expr expected-type owner-src witness-ids)]))

      (define (constructor-fold-body-ir expr accumulator parameters bindings owner-src witness-ids)
        (call-with-rust-origin "state_action" (expression-origin expr)
          (expression-origin-preserve? expr)
          (lambda () (constructor-fold-body-ir-value expr accumulator parameters bindings owner-src witness-ids)) (expression-operation-origin expr)))

      (define (constructor-fold-body-ir-value expr accumulator parameters bindings owner-src witness-ids)
        (nanopass-case (Lnodisclose Expression) expr
          [(seq ,src ,expr* ... ,expr)
           (append
             (apply append
               (map (lambda (step) (constructor-fold-body-ir step accumulator parameters bindings src witness-ids)) expr*))
             (constructor-fold-body-ir expr accumulator parameters bindings src witness-ids))]
          [(tuple ,src ,tuple-arg* ...)
           (if (null? tuple-arg*)
               '()
               (source-errorf src "Rust constructor fold body must have unit effects"))]
          [(var-ref ,src ,var-name)
           (if (eq? var-name accumulator)
               '()
               (source-errorf src "Rust constructor fold must return its accumulator"))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (list (object (cons "kind" "if")
                         (cons "condition"
                               (parameterize ([current-constructor-condition? #t])
                                 (expression-ir expr0 src)))
                         (cons "then_steps"
                               (list->vector (constructor-fold-body-ir expr1 accumulator parameters bindings src witness-ids)))
                         (cons "otherwise_steps"
                               (list->vector (constructor-fold-body-ir expr2 accumulator parameters bindings src witness-ids)))))]
          [else (list (constructor-step-ir expr parameters bindings owner-src witness-ids))]))

      ;; Both literal ranges and array iteration arrive here as a unit-accumulator fold.
      ;; Preserve its item binding and ordered effects instead of emitting Rust syntax.
      (define (constructor-step-ir expr parameters bindings owner-src witness-ids)
        (call-with-rust-origin "state_action" (expression-origin expr)
          (expression-origin-preserve? expr)
          (lambda () (constructor-step-ir-value expr parameters bindings owner-src witness-ids)) (expression-operation-origin expr)))

      (define (constructor-step-ir-value expr parameters bindings owner-src witness-ids)
        (nanopass-case (Lnodisclose Expression) expr
          [(call ,src ,function-name ,expr* ...)
           (object (cons "kind" "expression")
                   (cons "value"
                         (if (or (eq-hashtable-ref witness-ids function-name #f)
                                 (eq-hashtable-ref secp256k1-unary-natives function-name #f)
                                 (eq-hashtable-ref curve-group-natives function-name #f))
                             (stateful-expression-ir expr src witness-ids)
                             (object (cons "kind" "call")
                                     (cons "name" (rust-function-name function-name))
                                     (cons "arguments"
                                           (stateful-call-arguments-ir function-name expr* src witness-ids))))))]
          [(seq ,src ,expr* ... ,expr)
           (object (cons "kind" "sequence")
                   (cons "steps"
                         (list->vector
                           (append (map (lambda (step)
                                          (constructor-step-ir step parameters bindings src witness-ids))
                                        expr*)
                                   (if (empty-constructor-expression? expr)
                                       '()
                                       (list (constructor-step-ir expr parameters bindings src witness-ids)))))))]
          [(if ,src ,expr0 ,expr1 ,expr2)
           (object (cons "kind" "if")
                   (cons "condition"
                         (parameterize ([current-constructor-condition? #t])
                           (expression-ir expr0 src)))
                   (cons "then_steps"
                         (if (empty-constructor-expression? expr1)
                             (vector)
                             (vector (constructor-step-ir expr1 parameters bindings src witness-ids))))
                   (cons "otherwise_steps"
                         (if (empty-constructor-expression? expr2)
                             (vector)
                             (vector (constructor-step-ir expr2 parameters bindings src witness-ids)))))]
          [(assert ,src ,expr ,mesg)
           (object (cons "kind" "assert")
                   (cons "condition" (stateful-expression-ir expr src witness-ids))
                   (cons "message" mesg))]
          [(fold ,src ,len ,fun (,expr0 ,type0) ,map-arg ,map-arg* ...)
           (unless (and (null? map-arg*) (empty-constructor-expression? expr0))
             (source-errorf src "Rust backend supports one iterable with a unit fold accumulator"))
           (nanopass-case (Lnodisclose Function) fun
             [(circuit ,src1 (,arg* ...) ,type ,expr1)
              (unless (= (length arg*) 2)
                (source-errorf src1 "Rust constructor fold expects accumulator and item parameters"))
              (nanopass-case (Lnodisclose Argument) (car arg*)
                [(,var-name ,type)
                 (let ([acc-name var-name])
                 (nanopass-case (Lnodisclose Argument) (cadr arg*)
                   [(,var-name ,type)
                    (let ([item-name var-name] [item-type type])
                    (nanopass-case (Lnodisclose Map-Argument) map-arg
                      [(,expr2 ,type ,type^)
                       (nanopass-case (Lnodisclose Expression) expr2
                         [(tuple ,src2 ,tuple-arg* ...)
                          (unless (= (length tuple-arg*) len)
                            (source-errorf src2 "Rust constructor fold length differs from its iterable"))
                          (object (cons "kind" "for_each")
                                  (cons "binding"
                                        (object (cons "name" (sourced-rust-var-name item-name))
                                                (cons "ty" (type-ir item-type src))))
                                  (cons "values"
                                        (list->vector
                                          (map (lambda (arg)
                                                 (nanopass-case (Lnodisclose Tuple-Argument) arg
                                                   [(single ,src3 ,expr)
                                                    (typed-expression-ir expr item-type src3)]
                                                   [else (source-errorf src2 "Rust constructor fold does not support iterable spreads")]))
                                               tuple-arg*)))
                                  (cons "steps"
                                        (list->vector
                                          (constructor-fold-body-ir expr1 acc-name
                                                                    (cons item-name parameters) bindings
                                                                    src1 witness-ids))))]
                         [(var-ref ,src2 ,var-name)
                          (unless (or (memq var-name parameters) (assq var-name bindings))
                            (source-errorf src2 "Rust constructor Vector iterable must be in scope"))
                          (object (cons "kind" "for_each_vector")
                                  (cons "binding"
                                        (object (cons "name" (sourced-rust-var-name item-name))
                                                (cons "ty" (type-ir item-type src))))
                                  (cons "source" (typed-expression-ir expr2 type src2))
                                  (cons "length" len)
                                  (cons "steps"
                                        (list->vector
                                          (constructor-fold-body-ir expr1 acc-name
                                                                    (cons item-name parameters) bindings
                                                                    src1 witness-ids))))]
                         [else (object (cons "kind" "for_each_vector")
                                  (cons "binding"
                                        (object (cons "name" (sourced-rust-var-name item-name))
                                                (cons "ty" (type-ir item-type src))))
                                  (cons "source" (stateful-typed-expression-ir expr2 type src witness-ids))
                                  (cons "length" len)
                                  (cons "steps"
                                        (list->vector
                                          (constructor-fold-body-ir expr1 acc-name
                                                                    (cons item-name parameters) bindings
                                                                    src1 witness-ids))))])]))]))])]
             [else (source-errorf src "Rust constructor fold needs an inline circuit body")])]
          [(let* ,src ([,local* ,expr*] ...) ,expr)
           (let ([bindings^
                   (fold-left
                     (lambda (bindings local value)
                       (nanopass-case (Lnodisclose Argument) local
                         [(,var-name ,type)
                          (cons (cons var-name (constructor-typed-expression-ir value type src witness-ids)) bindings)]))
                     bindings local* expr*)])
             (object (cons "kind" "let")
                     (cons "bindings"
                           (list->vector
                             (map (lambda (local value)
                                    (nanopass-case (Lnodisclose Argument) local
                                      [(,var-name ,type)
                                       (object (cons "name" (sourced-rust-var-name var-name))
                                               (cons "ty" (type-ir type src))
                                               (cons "value" (constructor-typed-expression-ir value type src witness-ids)))]))
                                  local* expr*)))
                     (cons "step" (constructor-step-ir expr parameters bindings^ src witness-ids))))]
          [(public-ledger ,src ,ledger-field-name ,sugar? (,path-elt* ...) ,src^ ,adt-op ,expr* ...)
           (unless (and (pair? path-elt*)
                        (for-all (lambda (index) (and (integer? index) (<= 0 index 14))) path-elt*))
             (source-errorf src "Rust backend requires an array-index constructor ledger path"))
           (nanopass-case (Lnodisclose ADT-Op) adt-op
             [(,ledger-op ,op-class (,adt-name (,adt-formal* ,adt-arg*) ...) ((,var-name* ,type*) ...) ,type ,vm-code)
              (cond
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'increment) (= (length expr*) 1))
                 (object (cons "kind" "counter_increment")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "amount" (counter-amount-ir (car expr*)
                                                           (constructor-counter-environment parameters bindings)
                                                           src)))]
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'decrement) (= (length expr*) 1))
                 (object (cons "kind" "counter_decrement")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "amount" (counter-amount-ir (car expr*)
                                                           (constructor-counter-environment parameters bindings)
                                                           src)))]
                [(and (eq? adt-name 'Counter) (eq? ledger-op 'resetToDefault) (null? expr*))
                 (object (cons "kind" "counter_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Set) (eq? ledger-op 'insert) (= (length expr*) 1))
                 (object (cons "kind" "set_insert")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (constructor-value-ir (car expr*) (car adt-arg*)
                                                             parameters bindings src witness-ids)))]
                [(and (eq? adt-name 'Set) (eq? ledger-op 'remove) (= (length expr*) 1))
                 (object (cons "kind" "set_remove")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (constructor-value-ir (car expr*) (car adt-arg*)
                                                             parameters bindings src witness-ids)))]
                [(and (eq? adt-name 'Set) (eq? ledger-op 'resetToDefault) (null? expr*))
                 (object (cons "kind" "set_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List) (eq? ledger-op 'pushFront) (= (length expr*) 1))
                 (object (cons "kind" "list_push_front")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "value" (constructor-value-ir (car expr*) (car adt-arg*)
                                                             parameters bindings src witness-ids)))]
                [(and (eq? adt-name 'List) (eq? ledger-op 'popFront) (null? expr*))
                 (object (cons "kind" "list_pop_front")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'List) (eq? ledger-op 'resetToDefault) (null? expr*))
                 (object (cons "kind" "list_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name 'Map) (or (and (eq? ledger-op 'insertDefault) (= (length expr*) 1))
                          (and (eq? ledger-op 'insert) (= (length expr*) 2)
                               (memq (ledger-default-kind (cadr expr*)) '(MerkleTree HistoricMerkleTree)))))
                 (object (cons "kind" "map_insert_default")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (constructor-value-ir (car expr*) (car adt-arg*)
                                                           parameters bindings src witness-ids)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'insert) (= (length expr*) 2))
                 (object (cons "kind" "map_insert")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (constructor-value-ir (car expr*) (car adt-arg*)
                                                           parameters bindings src witness-ids))
                         (cons "value" (constructor-value-ir (cadr expr*) (cadr adt-arg*)
                                                             parameters bindings src witness-ids)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'remove) (= (length expr*) 1))
                 (object (cons "kind" "map_remove")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*))
                         (cons "key" (constructor-value-ir (car expr*) (car adt-arg*)
                                                           parameters bindings src witness-ids)))]
                [(and (eq? adt-name 'Map) (eq? ledger-op 'resetToDefault) (null? expr*))
                 (object (cons "kind" "map_reset")
                         (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                         (cons "index" (car path-elt*)))]
                [(and (eq? adt-name '__compact_Cell) (eq? ledger-op 'write) (= (length expr*) 1))
                 (nanopass-case (Lnodisclose Expression) (car expr*)
                   [(var-ref ,src1 ,var-name)
                    (let ([binding (assq var-name bindings)])
                      (unless (or binding (memq var-name parameters))
                        (source-errorf src1 "Rust constructor Cell initializer must be a constructor parameter or literal"))
                      (object (cons "kind" "cell_write")
                              (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                              (cons "index" (car path-elt*))
                              (cons "value" (expression-ir (car expr*) src))))]
                   [else
                    (object (cons "kind" "cell_write")
                            (cons "field" (rust-ledger-field-name ledger-field-name (car path-elt*)))
                            (cons "index" (car path-elt*))
                            (cons "value" (if (null? adt-arg*)
                                              (expression-ir (car expr*) src)
                                              (constructor-typed-expression-ir (car expr*) (car adt-arg*) src witness-ids))))])]
                [else (source-errorf src "Rust backend does not yet support this constructor ledger operation")])])]
          [else (source-errorf owner-src "Rust backend does not yet support this constructor action")]))

      (define (constructor-steps-ir expr parameters owner-src witness-ids)
        (nanopass-case (Lnodisclose Expression) expr
          [(return ,src ,expr) (constructor-steps-ir expr parameters src witness-ids)]
          [(seq ,src ,expr* ... ,expr)
           (unless (empty-constructor-expression? expr)
             (source-errorf src "Rust backend does not yet support constructor return values"))
           (map (lambda (action) (constructor-step-ir action parameters '() src witness-ids)) expr*)]
          [(tuple ,src ,tuple-arg* ...)
           (if (null? tuple-arg*)
               '()
               (source-errorf src "Rust backend does not yet support constructor return values"))]
          [else (source-errorf owner-src "Rust backend does not yet support this constructor body")]))

      (define (type-alias-ir pelt aliases)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(export-typedef ,src ,type-name (,tvar-name* ...) ,type)
           (if (and (not (null? tvar-name*))
                    (nanopass-case (Lnodisclose Type) type
                      [(tstruct ,src^ ,struct-name (,elt-name* ,type*) ...)
                       (eq? type-name struct-name)]
                      [(tenum ,src^ ,enum-name ,elt-name ,elt-name* ...)
                       (eq? type-name enum-name)]
                      [else #f]))
               ;; Generic struct and enum templates are monomorphized by
               ;; earlier passes. Their concrete instances are collected
               ;; from typed uses, so no Rust alias is needed here.
               aliases
               (begin
                 (unless (null? tvar-name*)
                   (source-errorf src "Rust backend does not yet support parameterized exported type alias ~s" type-name))
                 (let* ([name (symbol->string type-name)]
                        [ty (type-ir type src)]
                        [kind (cdr (assoc "kind" ty))]
                        [defined-name (assoc "name" ty)])
                   ;; Exported struct and enum definitions also appear as
                   ;; export-typedef nodes. Their concrete types are emitted
                   ;; by the normal named-type collector.
                   (if (and defined-name
                            (or (string=? kind "struct") (string=? kind "enum"))
                            (string=? name (cdr defined-name)))
                       aliases
                       (cons (with-source src
                               (object (cons "name" name) (cons "ty" ty)))
                             aliases)))))]
          [else aliases]))

      (define (constructor-ir pelt witness-ids)
        (nanopass-case (Lnodisclose Program-Element) pelt
          [(public-ledger-declaration ,pl-array ,lconstructor)
           (nanopass-case (Lnodisclose Ledger-Constructor) lconstructor
             [(constructor ,src ((,var-name* ,type*) ...) ,expr)
              (let ([steps (constructor-steps-ir expr var-name* src witness-ids)])
                (if (and (null? var-name*) (null? steps))
                    #f
                    (with-source src
                      (object (cons "parameters"
                                  (list->vector
                                    (map (lambda (name ty)
                                           (object (cons "name" (sourced-rust-var-name name))
                                                   (cons "ty" (type-ir ty src))))
                                         var-name* type*)))
                              (cons "steps" (list->vector steps))))))])]
          [else #f])))

    (Program : Program (ir) -> Program ()
      [(program ,src (,contract-name* ...) (,contract-type* ...) ((,export-name* ,name*) ...) ,pelt* ...)
       (parameterize ([current-rust-origins (make-rust-origins)])
       (hashtable-clear! call-argument-types)
       (set! emitted-external-contract-call? #f)
       (hashtable-clear! function-rust-names)
       (hashtable-clear! native-witness-ids)
       (hashtable-clear! secp256k1-unary-natives)
       (hashtable-clear! curve-group-natives)
       (set! struct-shape-names '())
       (set! used-struct-names '())
       (set! all-ledger-field-names (apply append (map ledger-declaration-names pelt*)))
       (set! duplicate-ledger-field-names
         (find-duplicate-ledger-names all-ledger-field-names))
       (index-function-names pelt*)
       (index-native-witnesses pelt*)
       (for-each index-callables pelt*)
       (let* ([witness-ids (witness-id-table pelt*)]
              [constructor* (filter (lambda (value) value)
                                    (map (lambda (pelt)
                                           (with-rust-variable-names pelt 'constructor
                                             (lambda () (constructor-ir pelt witness-ids))))
                                         pelt*))]
              [export-alist (map cons export-name* name*)])
         (when (> (length constructor*) 1)
           (source-errorf src "Rust backend found multiple constructors"))
         (let* ([semantic-fields
                   (append (object (cons "schema_version" 20)
                   (cons "type_aliases"
                         (list->vector (fold-right type-alias-ir '() pelt*)))
                   (cons "ledger_fields"
                         (list->vector
                           (fold-right (lambda (pelt fields) (ledger-fields-ir pelt fields src)) '() pelt*)))
                   (cons "witnesses"
                         (list->vector
                           (fold-right
                             (lambda (pelt declarations)
                               (with-rust-variable-names pelt 'witness
                                 (lambda () (witness-declaration-ir pelt declarations))))
                             '() pelt*)))
                   (cons "circuits"
                         (list->vector
                           (fold-right
                             (lambda (pelt circuits)
                               (with-rust-variable-names pelt 'pure
                                 (lambda () (circuit-ir pelt export-alist circuits))))
                             '()
                             pelt*)))
                   (cons "stateful_circuits"
                         (list->vector
                           (fold-right
                             (lambda (pelt circuits)
                               (with-rust-variable-names pelt 'stateful
                                 (lambda () (stateful-circuit-ir pelt export-alist witness-ids circuits))))
                             '()
                             pelt*))))
                   (if (null? constructor*) '() (list (cons "constructor" (car constructor*)))))]
                [semantic-json
                 (remember-rust-origin
                   ;; Choose after constructing the children: Scheme does not
                   ;; promise an operand evaluation order. Ordinary contracts
                   ;; retain their exact schema20 object and output bytes.
                   (if emitted-external-contract-call?
                       (cons (cons "schema_version" 21) (cdr semantic-fields))
                       semantic-fields)
                   src "program" "provided" #f)])
           (print-json (get-target-port 'rust.ir.json) semantic-json)
           (print-rust-origins (get-target-port 'rust.origins.json) semantic-json)))
       ir)]))

  (define-passes rust-ir-passes
    (emit-rust-ir Lnodisclose)))
