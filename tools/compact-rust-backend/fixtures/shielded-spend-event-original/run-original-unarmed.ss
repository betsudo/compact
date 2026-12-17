#!chezscheme
;;; UNARMED native-only original case; bind an exclusive scratch CWD first.
(define root-owned-cwd #f)
(unless (and (string? root-owned-cwd)
             (equal? (current-directory) root-owned-cwd))
  (error 'original-shielded-spend "UNBOUND_OR_UNEXPECTED_OWNED_CWD"))
(unless (equal? (cdr (command-line)) '("--original-shielded-spend"))
  (error 'original-shielded-spend "expected --original-shielded-spend; no list or JavaScript mode"))
;;; Focused exact originals; Source-only proposal, qualification belongs to Root.
(reset-handler abort)
(keyboard-interrupt-handler (lambda () (reset)))
(print-extended-identifiers #t)
; Do not silently build compiler libraries while listing/running this harness.
(compile-imported-libraries #f)
(library (go)
  (export failed)
  (import (chezscheme))
  ; failed is set upon failure to #t by test.ss
  (define failed (make-parameter #f)))

;;; This file is part of Compact.
;;; Copyright (C) 2025 Midnight Foundation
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

;;; The initial version of this code was extracted from Chez Scheme
;;; examples/ez-grammar-test.ss. test-equal? was adapted from Chez
;;; Scheme mats/mat.ss equivalent-expansion.  Both are covered by
;;; the following copyright notice:
;;;
;;; Copyright 2017 Cisco Systems, Inc.
;;;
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

#!chezscheme

#|
NB: Please follow the existing formatting and indentation of tests in this file.
The formatting and indentation is specifically crafted to simplify comparison
and updating of check forms (e.g., return and oops forms).  That is, when the
test driver prints the actual check form, it is in the expected format and with
the expected indentation.  This simplifies comparisons between the expected and
actual check output and the replacement of expected check output with new expected
output based on the actual output.

For single-file tests, the test form should be indented two spaces from the left
margin, the input filename or list of strings two spaces in from that (four total),
and the checks also indented two spaces in from the test form (four total).
The closing newline for the test should appear on a separate line from the last
check. For example:

  (test
    '(
      "circuit foo() : Bytes<20> { return 'Hello world!'; }"
      )
    (returns
      (program
        (circuit #f #f foo () ()
            (tbytes 20)
          (block (return ,(string->utf8 "Hello world!"))))))
    )

When replacing a check form with the one printed by the test driver, resist
any reformtting, since this complicates comparison.  If the output is not to
your liking, consider instead changing the formatting controls embedded in the
lparser.ss or langs.ss intermediate language definitions.

For test groups, the test-group form should be indented two spaces from the left
margin.  The group members should be indented two spaces in from that (four total).
The checkers should be indented one space in from that (five total).  The closing
newline for the group member should appear on a separate line from the last check.
For example:

  (test-group
    ((create-file "testfile.compact" '())
     (custom-check
       (lambda (pass-name x)
         (chmod "compiler/testdir/testfile.compact" 000)
         #t))
     )
    ((source-file "compiler/testdir/testfile.compact")
     (oops
       message: "error ~a: ~a"
       irritants: '("opening source file" "failed for compiler/testdir/testfile.compact: permission denied"))
     )
    )

The test driver knows to indent the actual check output differently for test
groups than for single tests.
|#

(import (except (chezscheme) errorf)
        (nanopass)
        (langs)
        (parser)
        (passes)
        (sourcemaps)
        (config-params)
        (utils)
        (json)
        (runtime-version)
        (language-version)
        (compiler-version))

#|
(module ()
(record-writer (record-rtd (make-eq-hashtable))
    (lambda (x p wr)
      (let-values ([(keys vals) (hashtable-entries x)])
        (fprintf p "eqht{~{~a~^, ~a~}}"
          (map (lambda (key val) (format "~s=~s" key val))
               (vector->list keys) (vector->list vals)))))))
|#

(module (run-tests test-group test oops warning returns pass-returns succeeds custom-check >output-file output-file stage-javascript run-javascript
         testdir show-last-successes show-successes show-all-passes show-stack-backtrace with-compact-path
         with-parameter-values)

  (define-record-type feedback
    (nongenerative)
    (fields bfp efp emit)
    (protocol
      (lambda (new)
        (case-lambda
          [(bfp efp emit) (new bfp efp emit)]
          [(emit) (new #f #f emit)]))))

  (define n)
  (define nfail)
  (define successes)
  (define positive-feedback*)
  (define negative-feedback*)
  (define warning-conditions (make-parameter '()))

  (define target-file-name)
  (define contractCode*)
  (define test-root*)

  (define show-last-successes (make-parameter 0))
  (define show-successes (make-parameter #f))
  (define show-all-passes (make-parameter #f))
  (define show-stack-backtrace (make-parameter #t))

  (define-record-type success
    (nongenerative)
    (fields pass-name unparser pretty-formats ir))

  (define-syntax testdir (identifier-syntax "compiler/testdir"))
  (define (recreate-testdir)
    (rm-rf testdir)
    (mkdir testdir))

  (define (pretty-print/formats pretty-formats x)
    (let loop ([alist pretty-formats])
      (if (null? alist)
          (pretty-print x)
          (let ([a (car alist)] [alist (cdr alist)])
            (parameterize ([(let ([name (car a)])
                              (case-lambda
                                [() (pretty-format name)]
                                [(x) (pretty-format name x)]))
                            (cdr a)])
              (loop alist))))))

  (define (print-result pretty-formats result)
    (pretty-print/formats
      (cons
        (cons 'returns '(returns #f e))
        pretty-formats)
      (list 'returns result)))

  (define (print-pass-result pass-name pretty-formats result)
    (pretty-print/formats
      (cons 
        (cons 'pass-returns '(pass-returns pass-name #f e))
        pretty-formats)
      (list 'pass-returns pass-name result)))

  (define (indent in s) ; prefixes each line by "in" and aligns tabbed text
    (define (end-col rcol* rchar*)
      (if (null? rchar*)
          rcol*
          (cons (list->string (reverse rchar*)) rcol*)))
    (define (end-line rline* rcol* rchar*)
      (cons (reverse (end-col rcol* rchar*)) rline*))
    (let ([n (string-length s)])
      (let loop ([i 0] [rline* '()] [rcol* '()] [rchar* '()])
        (if (fx= i n)
            (let* ([line+ (reverse (end-line rline* rcol* rchar*))]
                   [ncols (apply fxmax 0 (map length line+))]
                   [width* (map (lambda (s*) (apply fxmax 0 (map string-length s*)))
                                (apply map list
                                       (map (lambda (col*)
                                              (append col*
                                                (make-list (fx- ncols (length col*)) "")))
                                            line+)))])
                (let doline ([line+ line+])
                  (let ([col* (car line+)])
                    (unless (null? col*)
                      (let docol ([col+ col*] [width+ width*] [in in])
                        (let ([col (car col+)] [col* (cdr col+)] [width (car width+)] [width* (cdr width+)])
                          (display-string in)
                          (display-string col)
                          (unless (null? col*)
                            (docol col* width*
                              (make-string (fx- (fx+ width 1) (string-length col)) #\space)))))))
                  (let ([line* (cdr line+)])
                    (unless (null? line*)
                      (newline)
                      (doline line*)))))
            (let ([c (string-ref s i)])
              (case c
                [(#\newline) (loop (fx+ i 1) (end-line rline* rcol* rchar*) '() '())]
                [(#\tab) (loop (fx+ i 1) rline* (end-col rcol* rchar*) '())]
                [else (loop (fx+ i 1) rline* rcol* (cons c rchar*))]))))))

  (define (format-stack-backtrace c n)
    (unless (continuation-condition? c)
      (internal-errorf 'format-stack-backtrace "~s is not a continuation condition" c))
    (with-output-to-string
      (lambda ()
        (let loop ([n n] [x (inspect/object (condition-continuation c))])
          (if (eq? (x 'type) 'continuation)
              (if (= n 0)
                  '("...")
                  (begin
                    (printf "~a:\t" (or ((x 'code) 'name) "unknown"))
                    (call-with-values
                      (lambda () (x 'source-path))
                      (case-lambda
                        [() (printf "source file unknown\n")]
                        [(path pos) (printf "~a character ~s\n" path pos)]
                        [(path line col) (printf "~a line ~s, char ~s\n" path line col)]))
                    (loop (- n 1) (x 'link))))
              '())))))

  (define-syntax with-compact-path
    (syntax-rules ()
      [(_ new-path test)
       (lambda (pass-name maybe-src)
         (parameterize ([compact-path new-path])
           (test pass-name maybe-src)))]))

  (define-record-type groupie
    (nongenerative)
    (fields sfn code tfn okay?*))

  (define-syntax test-group
    (lambda (x)
      (define (do-groupie groupie)
        (syntax-case groupie (source-file create-file)
          [((source-file sfn) okay? ...)
           (string? (datum sfn))
           #`(make-groupie
               sfn
               sfn
               #,(format "~a/~a" testdir (path-root (path-last (datum sfn))))
               (list okay? ...))]
          [((create-file sfn code) okay? ...)
           (string? (datum sfn))
           #`(make-groupie
               #,(format "~a/~a" testdir (datum sfn))
               code
               #,(format "~a/~a" testdir (path-root (path-last (datum sfn))))
               (list okay? ...))]))
      (syntax-case x ()
        [(_ (file okay? ...) ... (file^ okay?^ ...))
         (begin
           (when (null? #'(okay?^ ...)) (syntax-error x "last groupie has no checks"))
           #`($test 5 "../src/" #,@(map do-groupie #'((file okay? ...) ... (file^ okay?^ ...)))))])))
  (indirect-export test-group $test make-groupie)

  (define-syntax test
    (lambda (x)
      (define (do-groupie code checks)
        (syntax-case code ()
          [sfn
           (string? (datum sfn))
           #`(make-groupie sfn sfn testdir #,checks)]
          [code
           #`(make-groupie
               (format "~a/testfile.compact" testdir)
               code
               testdir
               #,checks)]))
      (syntax-case x ()
        [(_ code okay? ...)
         (when (null? #'(okay? ...)) (syntax-error x "test has no checks"))
         #`($test 4 "../src/" #,(do-groupie #'code #'(list okay? ...)))])))
  (indirect-export test $test make-groupie)

  (module (write-replacement-result!)
    (define (write-replacement-result! bfp efp str)
      (define (trim str) ; trim leading spaces and trailing newline
        (let ([n (string-length str)])
          (let loop ([i 0])
            (if (or (fx= i n) (not (char=? (string-ref str i) #\space)))
                (substring str i
                  (if (and (fx>= n 0) (char=? (string-ref str (fx- n 1)) #\newline))
                      (fx- n 1)
                      n))
                (loop (fx+ i 1))))))
      (let ([str (trim str)])
        (call-with-port
          (open-output-file "replacement-results.ss" 'append)
          (lambda (op)
            (write `(,bfp ,efp ,str) op)
            (newline op)))))
    (delete-file "replacement-results.ss" #f))

  (define ($test result-indent sourceRoot . groupie*)
    (lambda (pass-name maybe-src)
      (define (print-code code)
        (printf "  test code:\n")
        (if (string? code)
            (printf "    ~a\n" code)
            (for-each (lambda (line) (printf "    ~a\n" line)) code)))
      (define (print-success s)
        (parameterize ([pretty-initial-indent result-indent] [print-gensym #f])
          (printf (make-string result-indent #\space))
          (print-pass-result (success-pass-name s) (success-pretty-formats s) ((success-unparser s) (success-ir s)))))
      (define (print-pass-output success)
        (let ([result ((success-unparser success) (success-ir success))])
          (printf "  pass ~s produced:\n" (success-pass-name success))
          (parameterize ([pretty-initial-indent result-indent] [print-gensym #f])
            (printf (make-string result-indent #\space))
            (print-result (success-pretty-formats success) result))))
      (define (print-feedback feedback* write-replacement?)
        (printf "  results:\n")
        (for-each
          (lambda (fb)
            (let ([str (with-output-to-string (lambda () (indent (make-string result-indent #\space) (with-output-to-string (feedback-emit fb)))))])
              (when write-replacement?
                (let-values ([(bfp efp) (values (feedback-bfp fb) (feedback-efp fb))])
                  (when bfp (write-replacement-result! bfp efp str))))
              (display-string str)))
          (reverse feedback*)))
      (define (go source-fn target-fn okay?* code)
        (fluid-let ([successes '()] [positive-feedback* '()] [negative-feedback* '()] [condition-recorded? #f])
          (parameterize ([id-counter 0] [warning-conditions '()])
            (let-values ([(result pretty-formats)
                          (parameterize ([pending-conditions '()])
                            (guard (c [else (values
                                              (let ([c* (pending-conditions)])
                                                (if (null? c*)
                                                    c
                                                    (condition c (make-others-condition (pending-conditions)))))
                                              '())])
                              (with-exception-handler
                                (lambda (c)
                                  (if (warning? c)
                                      (warning-conditions (cons c (warning-conditions)))
                                      (raise-continuable c)))
                                (lambda ()
                                  (generate-everything source-fn target-fn
                                    pass-name
                                    (lambda (pass-name unparser pretty-formats x)
                                      (set! successes (cons (make-success pass-name unparser pretty-formats x) successes))))))))])
              (let* ([okay? (not (memq #f (maplr (lambda (okay?) (okay? pass-name pretty-formats result)) okay?*)))]
                     [okay? (if (null? (warning-conditions)) okay? (warnings-okay?))])
                (when (and okay? (show-successes))
                  (printf "test ~s succeeded\n" n)
                  (print-code code)
                  (print-feedback positive-feedback* #f)
                  (when (show-all-passes)
                    (for-each print-success (reverse successes))))
                (unless okay?
                  (set! nfail (+ nfail 1))
                  (let () (import (go)) (failed #t))
                  (printf "test ~s failed~@[ at ~a~]\n" n (and maybe-src (format-source-object maybe-src)))
                  (print-code code)
                  (print-feedback negative-feedback* #t)
                  (let ([n (show-last-successes)])
                    (for-each
                      print-success
                      (if (fx<= n (length successes)) (list-head successes n) successes))))
                okay?)))))
      (recreate-testdir)
      (set! n (+ n 1))
      ; (printf "starting test ~s\n" n)
      (fluid-let ([contractCode* '()] [test-root* '()])
        (for-each
          (lambda (groupie)
            (unregister-pathnames!)
            (register-source-root! sourceRoot)
            (let ([sfn (groupie-sfn groupie)] [code (groupie-code groupie)] [tfn (groupie-tfn groupie)])
              (fluid-let ([target-file-name tfn])
                (unless (equal? code sfn)
                  (when (file-exists? sfn)
                    (internal-errorf #f "file ~s to be created already exists~@[ at ~a~]"
                                     sfn
                                     (and maybe-src (format-source-object maybe-src))))
                  (unless (and (list? code) (andmap string? code))
                    (internal-errorf #f "supplied code is not a list of strings~@[ at ~a~]" 
                                     (and maybe-src (format-source-object maybe-src))))
                  (mkdir-p (path-parent sfn))
                  (with-output-to-file sfn
                    (lambda () (printf "~{~a~^\n~}" code))))
                (unless (null? (groupie-okay?* groupie))
                  (go sfn tfn (groupie-okay?* groupie) code)))))
          groupie*))
      (void)))

  (define ($run-tests pass-name stx* . test*)
    (let* ([t (current-time)])
      (printf "\\\\\\\\ Starting ~s.\n" pass-name)
      (flush-output-port (current-output-port))
      (fluid-let ([n 0] [nfail 0])
        (for-each
          (lambda (stx test)
            (test pass-name
              (let ([a (syntax->annotation stx)])
                (and (annotation? a) (annotation-source a)))))
          stx* test*)
        (let ([t (time-difference (current-time) t)])
          (printf "//// Completed ~s with ~s/~s passing in ~,2fs.\n" pass-name (- n nfail) n
                  (/ (+ (* (time-second t) (expt 10 9))
                        (time-nanosecond t))
                     (expt 10 9)))
          (flush-output-port (current-output-port))))))

  (define-syntax run-tests
    (syntax-rules ()
      [(_ ?pass test ...)
       ($run-tests '?pass #'(test ...) test ...)]))

  (indirect-export run-tests $run-tests)

  (define test-equal?
   ; equal modulo unification of syms in the second input with gensyms and ids in the first
   ; a procedure in the second input is used as predicate for the first
    (lambda (pretty-formats x y)
      (and (not (condition? x))
        (let ([syms (make-hashtable symbol-hash eq?)]
              [ids/gensyms (make-eq-hashtable)]
              [oops? #f])
          (let e? ([x x] [y y])
            (or (cond
                  [(pair? y) (and (pair? x) (e? (car x) (car y)) (e? (cdr x) (cdr y)))]
                  [(symbol? y)
                   (or (eq? x y)
                       (and (or (id? x) (gensym? x))
                            (let ([a (hashtable-cell syms y #f)]
                                  [b (hashtable-cell ids/gensyms x #f)])
                              (or (and (eq? (cdr a) x) (eq? (cdr b) y))
                                  (and (and (not (cdr a)) (not (cdr b)))
                                       (begin
                                         (set-cdr! a x)
                                         (set-cdr! b y)
                                         #t))))))]
                  [(eqv? x y) #t]
                  [(string? x) (and (string? y) (string=? x y))]
                  [(bytevector? x) (and (bytevector? y) (bytevector=? x y))]
                  [(vector? x)
                   (and (vector? y)
                        (fx= (vector-length x) (vector-length y))
                        (let f ([i (fx- (vector-length x) 1)])
                          (or (fx< i 0)
                              (and (e? (tuple-ref x i) (tuple-ref y i))
                                   (f (fx1- i))))))]
                  [(procedure? y) (y x)]
                  [else #f])
                (begin
                  (unless oops?
                    (set! oops? #t)
                    (printf "failure in test-equal?:\n  ")
                    (parameterize ([pretty-initial-indent 2]) (pretty-print/formats pretty-formats x))
                    (printf "is not equivalent to\n  ")
                    (parameterize ([pretty-initial-indent 2]) (pretty-print/formats pretty-formats y)))
                  #f)))))))

  (define (warning-feedback bfp efp)
    (let ([c* (reverse (warning-conditions))])
      (make-feedback bfp efp
        (lambda ()
          (for-each
            (lambda (c) (printf "~a\n" (format-condition c)))
            c*)
          (printf "(warning~{~a~})\n"
            (map (lambda (c)
                   (format "\n  message: ~s\n  irritants: '~s"
                     (if (message-condition? c) (condition-message c) "no message")
                     (if (irritants-condition? c) (condition-irritants c) '())))
                 c*))))))

  (define (warnings-okay?)
    (or (null? (warning-conditions))
        (begin
          (set! negative-feedback* (cons (warning-feedback #f #f) negative-feedback*))
          #f)))

  (module (make-others-condition returns pass-returns condition-recorded? oops warning succeeds custom-check >output-file output-file stage-javascript run-javascript)
    (define-condition-type &others-condition &condition
      make-others-condition others-condition?
      (others condition-others))

    (define condition-recorded?)
    (define condition!
      (case-lambda
        [(c) (condition! c #f #f)]
        [(c bfp efp)
         (unless condition-recorded?
           (set! condition-recorded? #t)
           (let ([feedback
                  (make-feedback bfp efp
                    (lambda ()
                      (define (print-condition c)
                        (display-string (format-condition c))
                        (newline)
                        (when (and (show-stack-backtrace) (continuation-condition? c))
                          (printf "stack backtrace:\n")
                          (indent "  " (format-stack-backtrace c 10))))
                      (when (pass-name-condition? c)
                        (printf "exception occurred while running ~s\n" (condition-pass-name c)))
                      (cond
                        [(or (halt-condition? c) (source-error-condition? c))
                         (let ([c* (let ([c* (if (others-condition? c) (condition-others c) '())])
                                     (reverse (if (source-error-condition? c) (cons c c*) c*)))])
                           (for-each print-condition c*)
                           (printf "(oops~{~a~})\n"
                             (map (lambda (c)
                                    (format "\n  message: ~s\n  irritants: '~s"
                                      (if (message-condition? c) (condition-message c) "no message")
                                      (if (irritants-condition? c) (condition-irritants c) '())))
                                  c*)))]
                        [else
                          (when (others-condition? c) (for-each print-condition (condition-others c)))
                          (printf "Internal compiler error: ")
                          (print-condition c)
                          (printf "(internal-error)\n")])))])
             (set! negative-feedback* (cons feedback negative-feedback*))))
         #f]))

    (define ($returns bfp efp k)
      (lambda (pass-name pretty-formats x)
        (if (condition? x)
            (condition! x)
            (let* ([printed-result (with-output-to-string (lambda () (print-result pretty-formats x)))]
                   [feedback (make-feedback bfp efp (lambda () (display-string printed-result)))])
              (let-values ([(op get-output) (open-string-output-port)])
                (if (parameterize ([current-output-port op])
                      (test-equal? pretty-formats x k))
                    (begin
                      (set! positive-feedback* (cons feedback positive-feedback*))
                      #t)
                    (let ([msg (get-output)])
                      (set! negative-feedback* (cons* (make-feedback (lambda () (display-string msg))) negative-feedback*))
                      (set! negative-feedback* (cons feedback negative-feedback*))
                      #f)))))))

    (define-syntax returns
      (lambda (x)
        (let-values ([(bfp efp) (source-position x)])
          (syntax-case x ()
            [(_ k) #`($returns #,bfp #,efp `k)]))))

    (indirect-export returns $returns)

    (define ($pass-returns bfp efp pass-name k)
      (lambda (ignore-pass-name pretty-formats x)
        (if (condition? x)
            (condition! x)
            (let* ([s (find (lambda (s) (eq? (success-pass-name s) pass-name)) successes)]
                   [x (and s ((success-unparser s) (success-ir s)))]
                   [printed-result (with-output-to-string
                                     (lambda ()
                                       (if x
                                           (print-pass-result pass-name (success-pretty-formats s) x)
                                           (pretty-print `(pass-returns ,pass-name #f)))))]
                   [feedback (make-feedback bfp efp (lambda () (display-string printed-result)))])
              (let-values ([(op get-output) (open-string-output-port)])
                (if (parameterize ([current-output-port op])
                      (test-equal? pretty-formats x k))
                    (begin
                      (set! positive-feedback* (cons feedback positive-feedback*))
                      #t)
                    (let ([msg (get-output)])
                      (set! negative-feedback* (cons* (make-feedback (lambda () (display-string msg))) negative-feedback*))
                      (set! negative-feedback* (cons feedback negative-feedback*))
                      #f)))))))

    (define-syntax pass-returns
      (lambda (x)
        (let-values ([(bfp efp) (source-position x)])
          (syntax-case x ()
            [(_ pass-name k)
             #`($pass-returns #,bfp #,efp 'pass-name `k)]))))

    (indirect-export pass-returns $pass-returns)

    (define ($oops bfp efp ls)
      (let ([feedback (make-feedback bfp efp
                        (lambda ()
                          (printf "test did not produce the expected exception(s):\n")
                          (for-each
                            (lambda (message irritants)
                              (indent "  " (format "Exception: ~?\n" message irritants)))
                            (map car ls)
                            (map cdr ls))))])
        (lambda (pass-name pretty-formats x)
          (if (condition? x)
              (or (and (or (source-error-condition? x) (halt-condition? x))
                       (let ([c* (let ([c* (if (others-condition? x) (condition-others x) '())])
                                   (reverse (if (source-error-condition? x) (cons x c*) c*)))])
                         (and (andmap message-condition? c*)
                              (andmap irritants-condition? c*)
                              (fx= (length c*) (length ls))
                              (andmap equal? (map condition-message c*) (map car ls))
                              (andmap equal? (map condition-irritants c*) (map cdr ls)))))
                  (begin
                    (set! negative-feedback* (cons feedback negative-feedback*))
                    (condition! x)))
              (begin
                (set! negative-feedback* (cons feedback negative-feedback*))
                (set! negative-feedback* (cons (make-feedback (lambda () (print-result pretty-formats x))) negative-feedback*))
                #f)))))

    (define-syntax oops
      (lambda (x)
        (let-values ([(bfp efp) (source-position x)])
          (syntax-case x ()
            [(_ x ...)
             #`($oops #,bfp #,efp
                 (list
                   #,@(let f ([x* #'(x ...)])
                        (syntax-case x* (message: irritants:)
                          [() '()]
                          [(message: ?message irritants: ?irritants x ...)
                           (cons #`(cons ?message ?irritants) (f #'(x ...)))]))))]))))

    (indirect-export oops $oops)

    (define ($warning bfp efp ls)
      (lambda (pass-name pretty-formats x)
        (let ([c* (reverse (warning-conditions))] [feedback (warning-feedback bfp efp)])
          (warning-conditions '())
          (if (and (andmap message-condition? c*)
                   (andmap irritants-condition? c*)
                   (fx= (length c*) (length ls))
                   (andmap equal? (map condition-message c*) (map car ls))
                   (andmap equal? (map condition-irritants c*) (map cdr ls)))
              (begin
                (set! positive-feedback* (cons feedback positive-feedback*))
                #t)
              (begin
                (set! negative-feedback* (cons feedback negative-feedback*))
                #f)))))

    (define-syntax warning
      (lambda (x)
        (let-values ([(bfp efp) (source-position x)])
          (syntax-case x ()
            [(_ x ...)
             #`($warning #,bfp #,efp
                 (list
                   #,@(let f ([x* #'(x ...)])
                        (syntax-case x* (message: irritants:)
                          [() '()]
                          [(message: ?message irritants: ?irritants x ...)
                           (cons #`(cons ?message ?irritants) (f #'(x ...)))]))))]))))

    (indirect-export warning $warning)

    (define (succeeds)
      (lambda (pass-name pretty-formats x)
        (if (condition? x)
            (condition! x)
            #t)))

    (define (custom-check proc)
      (lambda (pass-name pretty-formats x)
        (if (condition? x)
            (condition! x)
            (proc pass-name x))))

    (define (file->lines path)
      (call-with-port
        (open-input-file path)
        (lambda (ip)
          (define (get-line)
            (let loop ([rc* '()])
              (let ([c (get-char ip)])
                (if (eof-object? c)
                    (if (null? rc*) c (warningf 'string->lines "~a is missing a trailing newline" path))
                    (if (char=? c #\newline)
                        (list->string (reverse rc*))
                        (loop (cons c rc*)))))))
          (let f ()
            (let ([line (get-line)])
              (if (eof-object? line)
                  '()
                  (cons line (f))))))))

    (define-syntax >output-file
      (syntax-rules (call-with-port open-input-file)
        [(_ ipath opath)
         (and (string? (datum ipath)) (string? (datum opath)))
         (lambda (pass-name pretty-formats x)
           (if (condition? x)
               (condition! x)
               (call-with-port (open-output-file opath 'replace)
                 (lambda (op) (put-string op (call-with-port (open-input-file ipath) get-string-all)))))
           #t)]))
    (indirect-export >output-file condition!)

    (define ($output-file bfp efp path k)
      (lambda (pass-name pretty-formats x)
        (if (condition? x)
            (condition! x)
            (guard (c [else
                       (let ([feedback
                              (make-feedback
                                (lambda ()
                                  (display-string (format-condition c))
                                  (newline)))])
                         (set! negative-feedback* (cons feedback negative-feedback*))
                         #f)])
              (let ([line* (and k (if (and (string? k) (file-exists? k))
                                      (file->lines k)
                                      k))]
                    [line^* (and (file-exists? path) (file->lines path))])
                (let ([feedback
                       (make-feedback bfp efp
                         (lambda ()
                           (if line^*
                               (if (null? line^*)
                                   (printf "(output-file ~s '())\n" path)
                                   (printf "(output-file ~s\n  '(~{\n    ~s~}))\n" path line^*))
                               (printf "(output-file ~s #f)\n" path))))])
                  (if (equal? line^* line*)
                      (begin
                        (set! positive-feedback* (cons feedback positive-feedback*))
                        #t)
                      (begin
                        (set! negative-feedback* (cons feedback negative-feedback*))
                        #f))))))))

    (define-syntax output-file
      (lambda (x)
        (let-values ([(bfp efp) (source-position x)])
          (syntax-case x ()
            [(_ path k) #`($output-file #,bfp #,efp path k)]))))

    (indirect-export output-file $output-file)

    (module (stage-javascript run-javascript)
      (define javascript-fn "compiler/javascript-tests.ts")
      (define javascript-dir "compiler/javascript-code")
      (define javascript-counter 0)
      (define javascript-op #f)
      (define (copy-file ifn ofn)
        (call-with-port
          (open-output-file ofn)
          (lambda (op)
            (let ([x (call-with-port (open-input-file ifn) get-string-all)])
              (unless (eof-object? x) (put-string op x))))))
      (define (copy-dir src dst)
        (when (file-directory? src)
          (mkdir-p dst)
          (for-each
           (lambda (name)
             (unless (member name '("." ".."))
               (let* ([src-path (format "~a/~a" src name)]
                      [dst-path (format "~a/~a" dst name)])
                 (if (file-directory? src-path)
                     (copy-dir src-path dst-path)
                     (copy-file src-path dst-path)))))
           (directory-list src))))
      (define-syntax stage-javascript
        (lambda (x)
          (syntax-case x ()
            [(_ contractCode k) #`($stage-javascript #'#,x 'contractCode k)]
            [(_ k) #`($stage-javascript #'#,x 'contractCode k)])))
      (indirect-export stage-javascript $stage-javascript)
      (define ($stage-javascript stx contractCode k)
        (lambda (pass-name pretty-formats x)
          (if (condition? x)
              (condition! x)
              (let ([desc (format-source-object (annotation-source (syntax->annotation stx)))]
                    [line* (if (string? k) (file->lines k) k)])
                (unless javascript-op
                  (rm-rf javascript-dir)
                  (delete-file javascript-fn)
                  (set! javascript-op (open-output-file javascript-fn 'replace))
                  (for-each
                    (lambda (s) (put-string javascript-op s))
                    '(
                      "import * as runtime from '@midnight-ntwrk/compact-runtime';\n"
                      "import { startContract, flushProofChecks } from './util.js';\n"
                      "import { describe, expect, test, afterEach } from 'vitest';\n"
                      "\n"
                      "afterEach(async () => {\n"
                      "  await flushProofChecks();\n"
                      "});\n"
                      "\n"
                      )))
                (unless (file-directory? javascript-dir) (mkdir javascript-dir))
                (when (null? contractCode*) (set! javascript-counter (+ javascript-counter 1)))
                (let ([test-root (cond
                                   [(string=? target-file-name "compiler/testdir")
                                    (format "~a/test~d" javascript-dir javascript-counter)]
                                   [(string-prefix? "compiler/testdir/" target-file-name)
                                    (format "~a/test~d/~a" javascript-dir javascript-counter (path-rest (path-rest target-file-name)))]
                                   [else (assert #f)])])
                  (mkdir-p test-root)
                  (let* ([source-path* (registered-source-pathnames)]
                         [source-dir*
                           (map (lambda (s)
                                  (let* ([s (if (string-prefix? "./" s) (substring s 2 (string-length s)) s)]
                                         [s (path-parent s)])
                                    (assert (not (string-prefix? "/" s)))
                                    (assert (not (string-prefix? "." s)))
                                    (format "~a/src/~a" test-root s)))
                                source-path*)])
                    (for-each
                      (lambda (source-dir source-path)
                        (mkdir-p source-dir)
                        (copy-file source-path (format "~a/~a" source-dir (path-last source-path))))
                      source-dir* source-path*))
                  (let ([contract-dir (format "~a/contract" test-root)])
                    (mkdir contract-dir)
                    (copy-dir (format "~a/zkir" target-file-name) (format "~a/zkir" test-root))
                    (for-each
                      (lambda (ext)
                        (let ([fn (format "index.~a" ext)])
                          (copy-file
                            (format "~a/contract/~a" target-file-name fn)
                            (format "~a/~a" contract-dir fn))))
                      '("d.ts" "js" "js.map"))
                    (let ([_contractCode (format "_$~d~a" javascript-counter contractCode)])
                      (fprintf javascript-op "import * as ~a from '../~a/index.js'\n" _contractCode contract-dir)
                      (set! contractCode* (cons (cons contractCode _contractCode) contractCode*))
                      (set! test-root* (cons test-root test-root*)))
                    (unless (null? line*)
                      (fprintf javascript-op "{\n")
                      (for-each
                        (lambda (a test-root)
                          (fprintf javascript-op "  const ~a = { ...~a, contractDir: '~a' };\n" (car a) (cdr a) (format "../~a" test-root)))
                        (reverse contractCode*) (reverse test-root*))
                      (fprintf javascript-op "  describe('~a', () => {\n" desc)
                      (fprintf javascript-op "~{    ~a\n~}" line*)
                      (fprintf javascript-op "  })\n}\n"))))
                #t))))
      (define (run-javascript)
        (when javascript-op
          (close-output-port javascript-op)
          (let ([t (current-time)])
            (printf "\\\\\\\\ Starting ~s.\n" 'run-javascript)
            (let-values ([(stdout stderr) (shell (format "exec test-center/run-test ~a" javascript-fn))])
              (let ([t (time-difference (current-time) t)])
                (let ([success? (and (equal? stdout "success\n") (equal? stderr ""))])
                  (unless success?
                    (let () (import (go)) (failed #t))
                    (printf "test 1 failed: 'run-test ~a' produced:\n~a~a"
                            javascript-fn stderr stdout))
                  (printf "//// Completed ~s with ~s/~s passing in ~,2fs.\n"
                          'run-javascript
                          (if success? 1 0)
                          1
                          (/ (+ (* (time-second t) (expt 10 9))
                                (time-nanosecond t))
                             (expt 10 9)))))))
          (set! javascript-op #f))))
    )

  (define-syntax with-parameter-values
    (syntax-rules ()
      [(_ ([param e ...] ...) b1 b2 ...)
       (let ([th (lambda () b1 b2 ...)])
         (let next-param ([ls (list (list param e ...) ...)] [rchosen* '()])
           (if (null? ls)
               (begin
                 (unless (null? '(param ...))
                   (printf "==== parameterizing ~{~a~^, ~}\n"
                     (map (lambda (p v) (format "~a = ~a" p v))
                          '(param ...)
                          (reverse rchosen*))))
                 (th))
               (let next-value ([v* (cdar ls)])
                 (unless (null? v*)
                   (parameterize ([(caar ls) (car v*)])
                     (next-param (cdr ls) (cons (car v*) rchosen*))
                     (next-value (cdr v*))))))))]))
)


(import (go))
(failed #f)
;;; Pinned mainstream has unconditional ZKIR3/async behavior, not these fork flags.
;;; This explicit current-fork mapping is not a claim that the original will pass.
(parameterize ([feature-zkir-v3 #t]
               [compile-contract-statements #t]
               [ts-runtime-profile #f]
               [skip-zk #t]
               [skip-ts #f]
               [emit-rust-ir #f]
               [emit-verifier-key-metadata #f]
               [show-successes #t]
               [show-all-passes #f])
  (assert (feature-zkir-v3))
  (assert (compile-contract-statements))
  (assert (not (ts-runtime-profile)))
  (assert (skip-zk))
  (assert (not (skip-ts)))
  (assert (not (emit-rust-ir)))
  (assert (not (emit-verifier-key-metadata)))
  (display "ORIGINAL-SHIELDED-SPEND-BEGIN cases=1 originalJS=0 profile=current-v3
")
  (run-tests save-manifest
  (test
    '(
      "import CompactStandardLibrary;"
      "witness bar(): Bytes<32>;"
      "export struct S { F: Field };"
      "export circuit foo (): [] {"
      "  return emit ( disclose (ShieldedSpend {bar()} ));"
      "}"
      )
    (returns
      (program
        (kernel-declaration (%kernel.0 () (Kernel)))
        (public-ledger-declaration ())
        (witness %bar.1 ()
             (ty ((abytes 32))
                 ((tunsigned 255)
                   (tunsigned
                     452312848583266388373324160190187140051835877600158453279131187530910662655))))
        (circuit %foo.2 ()
             (ty () ())
          (= 1 (%t.3 %t.4) (call %bar.1))
          (= 1 () (emit 1 0 32 %t.3 %t.4))
          ())))
    (output-file "compiler/testdir/contract/index.d.ts"
      '(
        "import type * as __compactRuntime from '@midnight-ntwrk/compact-runtime';"
        ""
        "export type S = { F: bigint };"
        ""
        "export type Witnesses<PS> = {"
        "  bar(context: __compactRuntime.WitnessContext<Ledger, PS>): [PS, Uint8Array];"
        "}"
        ""
        "export type ImpureCircuits<PS> = {"
        "  foo(context: __compactRuntime.CircuitContext<PS>): Promise<__compactRuntime.CircuitResults<PS, []>>;"
        "}"
        ""
        "export type ProvableCircuits<PS> = {"
        "  foo(context: __compactRuntime.CircuitContext<PS>): Promise<__compactRuntime.CircuitResults<PS, []>>;"
        "}"
        ""
        "export type PureCircuits = {"
        "}"
        ""
        "export type Circuits<PS> = {"
        "  foo(context: __compactRuntime.CircuitContext<PS>): Promise<__compactRuntime.CircuitResults<PS, []>>;"
        "}"
        ""
        "export type Ledger = {"
        "}"
        ""
        "export declare class Contract<PS = any, W extends Witnesses<PS> = Witnesses<PS>> {"
        "  witnesses: W;"
        "  circuits: Circuits<PS>;"
        "  impureCircuits: ImpureCircuits<PS>;"
        "  provableCircuits: ProvableCircuits<PS>;"
        "  constructor(witnesses: W);"
        "  initialState(context: __compactRuntime.ConstructorContext<PS>): Promise<__compactRuntime.ConstructorResult<PS>>;"
        "}"
        ""
        "export declare function ledger(state: __compactRuntime.StateValue | __compactRuntime.ChargedState): Ledger;"
        "export declare const pureCircuits: PureCircuits;"
        "export declare const expectedVk: Record<string, string>;"
        "export declare const circuitSignatures: __compactRuntime.CircuitSignatures;"
        "export declare const declaredInterfaces: __compactRuntime.DeclaredInterfaces;"))
    ; WARNING: Do not replace this wholesale...maintain the structure of the first several
    ; lines to avoid hard-coding a specific runtime version string into the test
    (output-file "compiler/testdir/contract/index.js"
      `(
        "import * as __compactRuntime from '@midnight-ntwrk/compact-runtime';"
         ,(format "__compactRuntime.checkRuntimeVersion('~a');" runtime-version-string)
        ""
        "const _descriptor_0 = new __compactRuntime.CompactTypeBytes(32);"
        ""
        "const _descriptor_1 = new __compactRuntime.CompactTypeUnsignedInteger(18446744073709551615n, 8);"
        ""
        "const _descriptor_2 = __compactRuntime.CompactTypeBoolean;"
        ""
        "class _Either_0 {"
        "  alignment() {"
        "    return _descriptor_2.alignment().concat(_descriptor_0.alignment().concat(_descriptor_0.alignment()));"
        "  }"
        "  fromValue(value_0) {"
        "    return {"
        "      is_left: _descriptor_2.fromValue(value_0),"
        "      left: _descriptor_0.fromValue(value_0),"
        "      right: _descriptor_0.fromValue(value_0)"
        "    }"
        "  }"
        "  toValue(value_0) {"
        "    return _descriptor_2.toValue(value_0.is_left).concat(_descriptor_0.toValue(value_0.left).concat(_descriptor_0.toValue(value_0.right)));"
        "  }"
        "}"
        ""
        "const _descriptor_3 = new _Either_0();"
        ""
        "const _descriptor_4 = new __compactRuntime.CompactTypeUnsignedInteger(340282366920938463463374607431768211455n, 16);"
        ""
        "class _ContractAddress_0 {"
        "  alignment() {"
        "    return _descriptor_0.alignment();"
        "  }"
        "  fromValue(value_0) {"
        "    return {"
        "      bytes: _descriptor_0.fromValue(value_0)"
        "    }"
        "  }"
        "  toValue(value_0) {"
        "    return _descriptor_0.toValue(value_0.bytes);"
        "  }"
        "}"
        ""
        "const _descriptor_5 = new _ContractAddress_0();"
        ""
        "class _UserAddress_0 {"
        "  alignment() {"
        "    return _descriptor_0.alignment();"
        "  }"
        "  fromValue(value_0) {"
        "    return {"
        "      bytes: _descriptor_0.fromValue(value_0)"
        "    }"
        "  }"
        "  toValue(value_0) {"
        "    return _descriptor_0.toValue(value_0.bytes);"
        "  }"
        "}"
        ""
        "const _descriptor_6 = new _UserAddress_0();"
        ""
        "class _Either_1 {"
        "  alignment() {"
        "    return _descriptor_2.alignment().concat(_descriptor_5.alignment().concat(_descriptor_6.alignment()));"
        "  }"
        "  fromValue(value_0) {"
        "    return {"
        "      is_left: _descriptor_2.fromValue(value_0),"
        "      left: _descriptor_5.fromValue(value_0),"
        "      right: _descriptor_6.fromValue(value_0)"
        "    }"
        "  }"
        "  toValue(value_0) {"
        "    return _descriptor_2.toValue(value_0.is_left).concat(_descriptor_5.toValue(value_0.left).concat(_descriptor_6.toValue(value_0.right)));"
        "  }"
        "}"
        ""
        "const _descriptor_7 = new _Either_1();"
        ""
        "class _Maybe_0 {"
        "  alignment() {"
        "    return _descriptor_2.alignment().concat(_descriptor_7.alignment());"
        "  }"
        "  fromValue(value_0) {"
        "    return {"
        "      is_some: _descriptor_2.fromValue(value_0),"
        "      value: _descriptor_7.fromValue(value_0)"
        "    }"
        "  }"
        "  toValue(value_0) {"
        "    return _descriptor_2.toValue(value_0.is_some).concat(_descriptor_7.toValue(value_0.value));"
        "  }"
        "}"
        ""
        "const _descriptor_8 = new _Maybe_0();"
        ""
        "const _descriptor_9 = new __compactRuntime.CompactTypeUnsignedInteger(255n, 1);"
        ""
        "const _descriptor_10 = new __compactRuntime.CompactTypeUnsignedInteger(4294967295n, 4);"
        ""
        "export class Contract {"
        "  witnesses;"
        "  constructor(...args_0) {"
        "    if (args_0.length !== 1) {"
        "      throw new __compactRuntime.CompactError(`Contract constructor: expected 1 argument, received ${args_0.length}`);"
        "    }"
        "    const witnesses_0 = args_0[0];"
        "    if (typeof(witnesses_0) !== 'object') {"
        "      throw new __compactRuntime.CompactError('first (witnesses) argument to Contract constructor is not an object');"
        "    }"
        "    if (typeof(witnesses_0.bar) !== 'function') {"
        "      throw new __compactRuntime.CompactError('first (witnesses) argument to Contract constructor does not contain a function-valued field named bar');"
        "    }"
        "    this.witnesses = witnesses_0;"
        "    this.circuits = {"
        "      foo: async (...args_1) => {"
        "        if (args_1.length !== 1) {"
        "          throw new __compactRuntime.CompactError(`foo: expected 1 argument (as invoked from Typescript), received ${args_1.length}`);"
        "        }"
        "        const contextOrig_0 = args_1[0];"
        "        if (!(typeof(contextOrig_0) === 'object' && contextOrig_0.callContext.currentQueryContext != undefined)) {"
        "          __compactRuntime.typeError('foo',"
        "                                     'argument 1 (as invoked from Typescript)',"
        "                                     'testfile.compact line 4 char 1',"
        "                                     'CircuitContext',"
        "                                     contextOrig_0)"
        "        }"
        "        const context = __compactRuntime.copyCircuitContext(contextOrig_0);"
        "        const partialProofData = {"
        "          input: { value: [], alignment: [] },"
        "          output: undefined,"
        "          publicTranscript: [],"
        "          privateTranscriptOutputs: []"
        "        };"
        "        const result_0 = await this._foo_0(context, partialProofData);"
        "        partialProofData.output = { value: [], alignment: [] };"
        "        __compactRuntime.finalizeCallProofData(context, partialProofData);"
        "        return { result: result_0, context: context, gasCost: context.callContext.currentGasCost };"
        "      }"
        "    };"
        "    this.impureCircuits = { foo: this.circuits.foo };"
        "    this.provableCircuits = { foo: this.circuits.foo };"
        "  }"
        "  async initialState(...args_0) {"
        "    if (args_0.length !== 1) {"
        "      throw new __compactRuntime.CompactError(`Contract state constructor: expected 1 argument (as invoked from Typescript), received ${args_0.length}`);"
        "    }"
        "    const constructorContext_0 = args_0[0];"
        "    if (typeof(constructorContext_0) !== 'object') {"
        "      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'constructorContext' in argument 1 (as invoked from Typescript) to be an object`);"
        "    }"
        "    if (!('initialPrivateState' in constructorContext_0)) {"
        "      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'initialPrivateState' in argument 1 (as invoked from Typescript)`);"
        "    }"
        "    if (!('initialZswapLocalState' in constructorContext_0)) {"
        "      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'initialZswapLocalState' in argument 1 (as invoked from Typescript)`);"
        "    }"
        "    if (typeof(constructorContext_0.initialZswapLocalState) !== 'object') {"
        "      throw new __compactRuntime.CompactError(`Contract state constructor: expected 'initialZswapLocalState' in argument 1 (as invoked from Typescript) to be an object`);"
        "    }"
        "    const state_0 = new __compactRuntime.ContractState();"
        "    let stateValue_0 = __compactRuntime.StateValue.newArray();"
        "    state_0.data = new __compactRuntime.ChargedState(stateValue_0);"
        "    state_0.setOperation('foo', new __compactRuntime.ContractOperation());"
        "    const context = __compactRuntime.createCircuitContext({circuitId: 'constructor', contractAddress: __compactRuntime.dummyContractAddress(), coinPublicKeyOrZswapState: constructorContext_0.initialZswapLocalState.coinPublicKey, contractState: state_0.data, privateState: constructorContext_0.initialPrivateState});"
        "    const partialProofData = {"
        "      input: { value: [], alignment: [] },"
        "      output: undefined,"
        "      publicTranscript: [],"
        "      privateTranscriptOutputs: []"
        "    };"
        "    state_0.data = new __compactRuntime.ChargedState(context.callContext.currentQueryContext.state.state);"
        "    return {"
        "      currentContractState: state_0,"
        "      currentPrivateState: context.callContext.currentPrivateState,"
        "      currentZswapLocalState: context.callContext.currentZswapLocalState"
        "    }"
        "  }"
        "  _bar_0(context, partialProofData) {"
        "    const witnessContext_0 = __compactRuntime.createWitnessContext(ledger(context.callContext.currentQueryContext.state), context.callContext.currentPrivateState, context.callContext.currentQueryContext.address);"
        "    const [nextPrivateState_0, result_0] = this.witnesses.bar(witnessContext_0);"
        "    context.callContext.currentPrivateState = nextPrivateState_0;"
        "    if (!(result_0.buffer instanceof ArrayBuffer && result_0.BYTES_PER_ELEMENT === 1 && result_0.length === 32)) {"
        "      __compactRuntime.typeError('bar',"
        "                                 'return value',"
        "                                 'testfile.compact line 2 char 1',"
        "                                 'Bytes<32>',"
        "                                 result_0)"
        "    }"
        "    partialProofData.privateTranscriptOutputs.push({"
        "      value: _descriptor_0.toValue(result_0),"
        "      alignment: _descriptor_0.alignment()"
        "    });"
        "    return result_0;"
        "  }"
        "  async _foo_0(context, partialProofData) {"
        "    return __compactRuntime.queryLedgerState(context,"
        "                                             partialProofData,"
        "                                             ["
        "                                              { push: { storage: false,"
        "                                                        value: __compactRuntime.StateValue.newArray()"
        "                                                                 .arrayPush(__compactRuntime.StateValue.newCell({ value: _descriptor_10.toValue(1n),"
        "                                                                                                                  alignment: _descriptor_10.alignment() })).arrayPush(__compactRuntime.StateValue.newCell({ value: _descriptor_9.toValue(0n),"
        "                                                                                                                                                                                                            alignment: _descriptor_9.alignment() })).arrayPush(__compactRuntime.StateValue.newCell({ value: _descriptor_0.toValue({ nullifier:"
        "                                                                                                                                                                                                                                                                                                                                      this._bar_0(context,"
        "                                                                                                                                                                                                                                                                                                                                                  partialProofData) }.nullifier),"
        "                                                                                                                                                                                                                                                                                                     alignment: _descriptor_0.alignment() }))"
        "                                                                 .encode() } },"
        "                                              'log']);"
        "  }"
        "}"
        "export function ledger(stateOrChargedState) {"
        "  const state = stateOrChargedState instanceof __compactRuntime.StateValue ? stateOrChargedState : stateOrChargedState.state;"
        "  const chargedState = stateOrChargedState instanceof __compactRuntime.StateValue ? new __compactRuntime.ChargedState(stateOrChargedState) : stateOrChargedState;"
        "  const context = {"
        "    callContext: { currentQueryContext: new __compactRuntime.QueryContext(chargedState, __compactRuntime.dummyContractAddress()), currentGasCost: __compactRuntime.emptyRunningCost() },"
        "    costModel: __compactRuntime.CostModel.initialCostModel()"
        "  };"
        "  const partialProofData = {"
        "    input: { value: [], alignment: [] },"
        "    output: undefined,"
        "    publicTranscript: [],"
        "    privateTranscriptOutputs: []"
        "  };"
        "  return {"
        "  };"
        "}"
        "const _emptyContext = {"
        "  callContext: { currentQueryContext: new __compactRuntime.QueryContext(new __compactRuntime.ContractState().data, __compactRuntime.dummyContractAddress()), currentGasCost: __compactRuntime.emptyRunningCost() }"
        "};"
        "const _dummyContract = new Contract({ bar: (...args) => undefined });"
        "export const pureCircuits = {};"
        "export const expectedVk = {};"
        ""
        "export const circuitSignatures = {"
        "  'foo': {pure: false, provable: true, argumentTypes: [], resultType: {tag: 'Tuple', types: []}},"
        "};"
        ""
        "export const declaredInterfaces = {};"
        ""
        "//# sourceMappingURL=index.js.map"))
    )
)
  (printf "ORIGINAL-SHIELDED-SPEND-END cases=1 originalJS=0 failed=~s
" (failed)))
;;; No run-javascript, witness invocation, checker, key or proof generation.
(exit (if (failed) 1 0))
