// Passwords, sessions and API tokens. Nothing here is stored on disk: the app is a demo.
import { randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';

const SCRYPT = { N: 4096 };

export function hashPassword(password, salt = randomBytes(16).toString('hex')) {
  return { salt, hash: scryptSync(password, salt, 32, SCRYPT).toString('hex') };
}

export function verifyPassword(password, { salt, hash }) {
  const candidate = scryptSync(String(password), salt, 32, SCRYPT);
  return timingSafeEqual(candidate, Buffer.from(hash, 'hex'));
}

/** Session tokens, sent as the `sid` cookie by the web pages or as a bearer token by API clients. */
export class Sessions {
  #byToken = new Map();

  create(memberId) {
    const token = randomBytes(24).toString('base64url');
    this.#byToken.set(token, memberId);
    return token;
  }

  memberId(token) {
    return this.#byToken.get(token) ?? null;
  }

  delete(token) {
    this.#byToken.delete(token);
  }

  deleteFor(memberId) {
    for (const [token, id] of this.#byToken) if (id === memberId) this.#byToken.delete(token);
  }
}

export function parseCookies(header = '') {
  const cookies = {};
  for (const part of header.split(';')) {
    const index = part.indexOf('=');
    if (index > 0) cookies[part.slice(0, index).trim()] = decodeURIComponent(part.slice(index + 1).trim());
  }
  return cookies;
}

/** The token a request carries: `Authorization: Bearer <token>` first, then the `sid` cookie. */
export function requestToken(headers) {
  const auth = headers.authorization ?? '';
  if (auth.toLowerCase().startsWith('bearer ')) return auth.slice(7).trim() || null;
  return parseCookies(headers.cookie).sid ?? null;
}
