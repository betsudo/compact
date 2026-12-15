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


// Opt-in only: the *.original.ts files are outside default test discovery.
import { fileURLToPath } from 'node:url';

const runtimeRoot = fileURLToPath(new URL('.', import.meta.url));
const builtRuntimeIndex = fileURLToPath(new URL('./dist/index.js', import.meta.url));

export default {
  root: runtimeRoot,
  resolve: {
    alias: [
      { find: /^\.\.\/src\/index\.js$/, replacement: builtRuntimeIndex },
    ],
  },
  test: {
    include: [
      'upstream-test/compact-types.original.ts',
      'upstream-test/conformance.original.ts',
      'upstream-test/schnorr.original.ts',
      'upstream-test/stdlib.original.ts',
    ],
    environment: 'node',
    maxWorkers: 1,
    fileParallelism: false,
    passWithNoTests: false,
    retry: 0,
    bail: 0,
  },
};
