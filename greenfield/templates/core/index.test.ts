// src/core/index.test.ts
// The seed test: it covers the seed code in src/core/index.ts, so the
// coverage thresholds in vitest.config.ts hold from the first commit.
import { describe, expect, it } from 'vitest';
import { errorMessage } from './index.js';

describe('errorMessage', () => {
  it('returns the message of an Error', () => {
    expect(errorMessage(new Error('disk full'))).toBe('disk full');
  });

  it('returns any other thrown value as text', () => {
    expect(errorMessage('timeout')).toBe('timeout');
    expect(errorMessage(42)).toBe('42');
  });
});
