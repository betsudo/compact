<!-- This file is part of Compact.
Copyright (C) 2026 Midnight Foundation
SPDX-License-Identifier: Apache-2.0
Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License. -->

# Original EntryPoint staging owner

This dedicated owner stages the EntryPoint group from LFDT-Minokawa/compact
`672bd0f226f47a7d036c5c074ce71fbe1af1925e`. It does not compile, install dependencies,
execute generated modules, check proofs, generate keys, or submit transactions.
The public invocation and real joint two-contract qualification gates remain open.

`source-provenance.json` binds Git blob identities, SHA256, byte lengths and modes
for the exact helpers, fixtures and configs. The three `compiler/*.ss.raw` files
are byte spans of the original `compiler/test.ss`, with source offsets and whole
source identities. They retain the original stage module, EntryPoint group and
prelude as data. `prelude.ts.raw` is the decoded original prelude. No existing
fixture or test helper is replaced. The upstream source is Apache-2.0, with its
original copyright notices retained in full-file copies; the raw compiler spans
are attributed to their source file in the manifest.

`stage.py` is the small layout adapter. Its inputs are existing generated bundles
and the **actual** `registered-source-pathnames` for each compilation. It copies
all three contract files and the entire ZKIR tree as bytes, and copies every
registered source to the original `src/<path>` layout. As in the original module,
a leading `./` on a registered source is removed. Duplicate identical source
copies are harmless; conflicting copies refuse. It reproduces the Callee then
Caller import order, lexical scope, `contractDir` values, four-space assertion
indentation and original `run-test` command. The outer diagnostic `describe`
label identifies the pinned group instead of a live Scheme source location.
The complete original assertion fragment is otherwise unchanged.

The two original tests require honest result/balance 990, decoys 0 and payments 1.
The sibling-declaration test first requires result 10, balance 1000, decoys 1 and
payments 1, then caller transcript refusal. An unknown-selector error or refusal
before those state assertions is not a passing substitute.

## Dependencies and limits

The exact pinned dependency graph is:

- wrapper → `ccc-util.ts` (TestChain), `util.ts`, Vitest, Compact runtime, Noble curves;
- TestChain → async runtime module/context APIs, onchain-runtime-v4, Node crypto/fs/path,
  `util.ts`, `key-provider.ts`, `fixtures/verifier-keys/template.verifier`;
- util → async runtime/contract types, onchain-runtime-v4, Node fs and key-provider;
- key-provider → ZKIR-v3 `check`/encoder, onchain preimage serialization, Node fs/path.

The original package lock fixes the ordinary npm development graph; the original
`nixDependencies` declaration supplies ZKIR-v3 outside that lock. Runtime, onchain
runtime, Noble, ZKIR-v3 and Node type resolution must be supplied by an explicitly
recorded, compatible closure. No package manager is invoked here. The pinned
runtime source package is **0.21.101**, with onchain-runtime-v4 `^4.0.0-rc.3`;
that fact is separate from the interoperability baseline of released Compact
**0.36.0**, runtime **0.21.0** and Ledger SDK **9.1.0.1**. The current fork's default
runtime **0.18.0** does not supply the original async TestChain surface. Merely
staging this owner does not qualify any of these profiles.

The original key provider returns **empty** prover/verifier key arrays and ZKIR IR.
The unchanged template is an opaque TestChain installation carrier, not the keys
of the tested contracts. Original ZKIR `check` execution is not genuine proving,
independent verification or funded joint application. `getParams` retains the
original fetch behavior; any future execution needs an explicitly admitted
parameter/network policy. No cache/fetch shim is added. Original Vitest limits
remain testTimeout 180000 ms and hookTimeout 20000 ms; util's checker timeout
remains 10000 ms. They are test-owner limits, not proof-resource budgets.

## Root commands after explicit admission

Source-only identity/control commands (safe before execution admission):

```sh
python3 -B test-center/entrypoint-original-v1/stage.py check-source
python3 -B test-center/entrypoint-original-v1/test_stage.py
```

A future compiler/source owner must produce the bundles, capture the actual
registered-source list after **each** compile and retain exact source/tool/profile
identities. Do not derive that list from imports or a filesystem glob. For the
current private compiler the source controls use ZKIR-v3 + contract statements +
skip-zk; the released TS profile must be selected explicitly if used. This adapter
does not invent a replacement compiler command or authorize that compilation.
`bundle-inputs.example.json` documents the closed input structure with illustrative
paths; its source rows are not a captured registry or an execution input.

Given those reviewed existing inputs, staging uses a fresh owned path:

```sh
python3 -B test-center/entrypoint-original-v1/stage.py stage \
  --inputs /absolute/owned/bundle-inputs.json \
  --output /private/tmp/owned-entrypoint-stage
```

After a separate execution admission and dependency/tool/parameter preflight,
the original owner command from the staged root is:

```sh
exec test-center/run-test compiler/javascript-tests.ts
```

The original runner copies the wrapper to `test-center/test.ts` then runs Vitest
from `test-center`. Running `ts/composable/entry-point.ts` directly is invalid:
it is a fragment requiring the injected prelude and compiled module bindings.
The stage receipt binds every copied input/output and records `STAGED_NOT_EXECUTED`;
it cannot be presented as an execution or proof receipt.
