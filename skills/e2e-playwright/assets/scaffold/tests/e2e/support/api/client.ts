import { request, type APIRequestContext } from '@playwright/test';
import { requireEnv } from '../env';

/** A request context for the app's API. It throws on any non-2xx response unless a call opts out. */
export async function newApiContext(token: string): Promise<APIRequestContext> {
  return request.newContext({
    baseURL: requireEnv('API_URL'), // ends with '/', and request paths have no leading slash
    extraHTTPHeaders: { Authorization: `Bearer ${token}` }, // PLACEHOLDER: the app's auth scheme
    failOnStatusCode: true,
  });
}
