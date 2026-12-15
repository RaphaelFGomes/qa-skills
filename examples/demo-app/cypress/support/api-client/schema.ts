// The contract check: a response against what openapi.json documents for its operation and status. openapi.json
// is OpenAPI 3.1, whose schemas are JSON Schema 2020-12, so Ajv's 2020 mode reads them as they are. The specs run
// in the browser, so the description is imported, not read from disk.
import Ajv2020 from 'ajv/dist/2020';
import addFormats from 'ajv-formats';
import description from '../../../openapi.json';

type Responses = Record<string, { description: string; content?: Record<string, { schema?: object }> }>;
type Operation = { operationId?: string; responses: Responses };

/** What expectContract reads: a cy.request response, or the answer to a call sent at once. */
type Answer = { status: number; headers: Record<string, string | string[]>; body: unknown };

// strict: false, because strict mode rejects the keys of an OpenAPI document that are not JSON Schema
// (openapi, paths, example…).
const ajv = new Ajv2020({ allErrors: true, strict: false });
addFormats(ajv); // checks `format: date` and `format: email`
ajv.addSchema(description, 'openapi');

/** Every operation of openapi.json by operationId, with its path and method. */
const operations = new Map<string, { path: string; method: string; responses: Responses }>();
const paths: Record<string, Record<string, Operation>> = description.paths;
for (const [path, item] of Object.entries(paths)) {
  for (const [method, operation] of Object.entries(item)) {
    if (operation.operationId) operations.set(operation.operationId, { path, method, responses: operation.responses });
  }
}

/** A JSON pointer (RFC 6901) into the description, encoded the way Ajv reads the fragment of a reference. */
function pointer(...parts: string[]): string {
  return parts.map((part) => encodeURIComponent(part.replace(/~/g, '~0').replace(/\//g, '~1'))).join('/');
}

/**
 * Asserts that a response keeps the contract openapi.json documents for the operation: its status is one the
 * operation documents, and its JSON body matches the schema of that status (no body when it has none). Call it
 * next to the assertions on values: it does not replace them.
 */
export function expectContract(response: Answer, operationId: string): void {
  const operation = operations.get(operationId);
  if (!operation) throw new Error(`openapi.json has no operation '${operationId}'`);
  const status = String(response.status);
  expect(Object.keys(operation.responses), `${operationId} documents status ${status}`).to.include(status);
  if (!operation.responses[status].content?.['application/json']?.schema) {
    expect(response.body, `${operationId} ${status} has no body`).to.be.oneOf(['', undefined, null]);
    return;
  }
  expect(response.headers['content-type'], `${operationId} ${status} is JSON`).to.include('application/json');
  const ref = `openapi#/${pointer('paths', operation.path, operation.method, 'responses', status, 'content', 'application/json', 'schema')}`;
  const validate = ajv.getSchema(ref);
  if (!validate) throw new Error(`Ajv found no schema at ${ref}`);
  const valid = validate(response.body);
  expect(valid, `${operationId} ${status} matches openapi.json: ${ajv.errorsText(validate.errors)}`).to.eq(true);
}
