import type { APIRequestContext } from '@playwright/test';
import type { Login, Member } from './types';

/** The accounts endpoints (openapi.json, tag "accounts"). */
export class AccountsApi {
  private readonly request: APIRequestContext;

  constructor(request: APIRequestContext) {
    this.request = request;
  }

  /** POST /api/auth/login */
  postLogin(body: object) {
    return this.request.post<Login>('api/auth/login', { data: body });
  }

  /** POST /api/members (librarian) */
  postMember(body: object) {
    return this.request.post<Member>('api/members', { data: body });
  }

  /** DELETE /api/members/{id} (librarian) */
  deleteMember(id: string) {
    return this.request.delete(`api/members/${encodeURIComponent(id)}`);
  }
}
