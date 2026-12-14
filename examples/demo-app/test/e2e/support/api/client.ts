import { request, type APIRequestContext } from '@playwright/test';
import { requireEnv } from '../env';

/** A client for the app's API at BASE_URL, signed in with `token` when given. Any non-2xx response throws. */
export async function newApiContext(token?: string): Promise<APIRequestContext> {
  return request.newContext({
    baseURL: requireEnv('BASE_URL'),
    extraHTTPHeaders: token ? { Authorization: `Bearer ${token}` } : {},
    failOnStatusCode: true,
  });
}
