// src/core/index.ts
// ============================================================================
// Public Package Entry Point
// ============================================================================
// This file is `main` / `types` in package.json. Export ONLY the symbols
// consumers may rely on — everything else stays internal to the package.
// ============================================================================

export type { IFileSystem, ILogger } from './interfaces.js';

/**
 * The message of a thrown value, for a log line or an error report.
 *
 * This is seed code: its test, src/core/index.test.ts, keeps the coverage
 * thresholds in vitest.config.ts green from the first commit. Keep both, or
 * replace them with your own code and its tests.
 */
export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
