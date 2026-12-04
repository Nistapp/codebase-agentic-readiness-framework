import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['src/**/*.test.ts'],
    coverage: {
      provider: 'v8',
      // thresholds: { lines: 80 },
      thresholds: {
        lines: 0,
        branches: 0,
      },
    },
  },
});
