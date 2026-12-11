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
