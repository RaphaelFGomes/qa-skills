import { readFileSync } from 'node:fs';
import { expect, type APIResponse } from '@playwright/test';
import Ajv2020 from 'ajv/dist/2020.js';
import type { SchemaObject, ValidateFunction } from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';

// openapi.json is OpenAPI 3.1, whose schemas are JSON Schema 2020-12: Ajv's 2020 mode reads them as they are.
const description = JSON.parse(readFileSync(new URL('../../../openapi.json', import.meta.url), 'utf8'));
const ajv = new Ajv2020({ allErrors: true, strict: false }); // strict mode rejects OpenAPI keys such as `example`
addFormats(ajv); // checks `format: date` and `format: email`
ajv.addSchema(description, 'openapi');

type Responses = Record<string, { content?: Record<string, { schema?: SchemaObject }> }>;

/** The responses openapi.json documents for each operation, by operationId. */
const documented = new Map<string, Responses>();
for (const item of Object.values<Record<string, { operationId?: string; responses?: Responses }>>(description.paths)) {
  for (const operation of Object.values(item)) {
    if (operation.operationId && operation.responses) documented.set(operation.operationId, operation.responses);
  }
}

/** A copy of an inline schema whose `#/...` references point into the registered description instead. */
function intoDescription(schema: unknown): unknown {
  if (Array.isArray(schema)) return schema.map(intoDescription);
  if (schema === null || typeof schema !== 'object') return schema;
  return Object.fromEntries(
    Object.entries(schema).map(([key, value]) => [
      key,
      key === '$ref' && typeof value === 'string' && value.startsWith('#') ? `openapi${value}` : intoDescription(value),
    ]),
  );
}

/** The validator of a documented response schema: a component (`$ref`) or an inline schema. */
function validatorFor(schema: SchemaObject): ValidateFunction {
  if (typeof schema.$ref === 'string') {
    const validate = ajv.getSchema(`openapi${schema.$ref}`);
    if (!validate) throw new Error(`openapi.json has no schema at ${schema.$ref}`);
    return validate as ValidateFunction;
  }
  return ajv.compile(intoDescription(schema) as SchemaObject);
}

/**
 * Asserts that a response keeps the contract openapi.json documents for the operation: the status is one
 * the operation documents, and the JSON body matches the schema of that status (no body when it has none).
 * Call it next to the assertions on values: it does not replace them.
 */
export async function expectContract(res: APIResponse, operationId: string): Promise<void> {
  const responses = documented.get(operationId);
  if (!responses) throw new Error(`openapi.json has no operation '${operationId}'`);
  const status = String(res.status());
  expect(Object.keys(responses), `${operationId} documents status ${status}`).toContain(status);
  const schema = responses[status].content?.['application/json']?.schema;
  if (!schema) {
    expect(await res.text(), `${operationId} ${status} has no body`).toBe('');
    return;
  }
  expect(res.headers()['content-type'], `${operationId} ${status} is JSON`).toContain('application/json');
  const validate = validatorFor(schema);
  const valid = validate(await res.json());
  expect(valid, `${operationId} ${status} matches openapi.json: ${ajv.errorsText(validate.errors)}`).toBe(true);
}
