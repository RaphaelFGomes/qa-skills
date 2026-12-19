import type { TestInfo } from '@playwright/test';

/**
 * A seed id unique to the worker that runs the test: tests that run at the same time never share
 * records, and the next test in the same worker finds and deletes any leftover first. Set
 * E2E_RUN_ID when several runs at a time share one environment (for example, one per CI shard).
 */
export function uniqueId(base: string, testInfo: TestInfo): string {
  const run = process.env.E2E_RUN_ID ? `_${process.env.E2E_RUN_ID}` : '';
  return `${base}${run}_W${testInfo.parallelIndex}`;
}
