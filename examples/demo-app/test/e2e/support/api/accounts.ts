import type { APIRequestContext } from '@playwright/test';

/** An account, as the API returns it (openapi.json, schema Member). */
export type Member = { id: string; name: string; email: string; role: 'member' | 'librarian'; fines: number };

/** The accounts endpoints (openapi.json, tag "accounts"). */
export class AccountsApi {
  private readonly request: APIRequestContext;

  constructor(request: APIRequestContext) {
    this.request = request;
  }

  /** POST /api/auth/login. Sent with a browser context's `request`, its `sid` cookie signs the browser in. */
  async postLogin(email: string, password: string): Promise<{ token: string; member: Member }> {
    const res = await this.request.post('/api/auth/login', { data: { email, password }, failOnStatusCode: true });
    return res.json();
  }

  /** GET /api/me */
  async getMe(): Promise<Member> {
    return (await this.request.get('/api/me')).json();
  }

  /** POST /api/members (librarian) */
  async postMember(member: { name: string; email: string; password: string }): Promise<Member> {
    return (await this.request.post('/api/members', { data: member })).json();
  }

  /** DELETE /api/members/{id} (librarian). A member who is already gone is fine. */
  async deleteMember(id: string): Promise<void> {
    const res = await this.request.delete(`/api/members/${encodeURIComponent(id)}`, { failOnStatusCode: false });
    if (!res.ok() && res.status() !== 404) {
      throw new Error(`deleteMember(${id}) failed: ${res.status()} ${await res.text()}`);
    }
  }
}
