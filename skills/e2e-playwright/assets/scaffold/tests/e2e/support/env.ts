/** The value of an environment variable the suite needs. Fails at once, naming the variable, when it is unset. */
export function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} before running the E2E tests (see .env.example).`);
  return value;
}
