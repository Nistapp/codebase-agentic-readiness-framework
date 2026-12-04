import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    globals: true,
    environment: 'node',
    include: ['src/**/*.test.ts', 'test/**/*.test.ts'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'text-summary', 'lcov', 'html'],
      include: ['src/**/*.ts'],
      // The CLI entry point runs on import, so a test cannot load it; keep its logic in src/core/.
      exclude: ['src/**/*.test.ts', 'src/agents/**', 'src/cli/index.ts'],
      // On from the first commit: the seed test in src/core/index.test.ts meets them.
      // `npm run test:coverage` fails below a threshold, locally and in CI.
      thresholds: {
        statements: 80,
        branches: 75,
        functions: 80,
        lines: 80,
      },
    },
  },
});
