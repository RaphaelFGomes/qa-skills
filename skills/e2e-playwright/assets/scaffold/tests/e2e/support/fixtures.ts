import { mergeTests } from '@playwright/test';
import { test as dataTest } from './data-fixtures';
import { test as pageTest } from './page-fixtures';

/** The only `test` and `expect` the specs import: page objects and test data, merged. */
export const test = mergeTests(pageTest, dataTest);

export { expect } from '@playwright/test';
