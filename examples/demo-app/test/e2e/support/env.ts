/** The value of an environment variable the suite needs. Fails with the variable's name when it is unset. */
export function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} before running the E2E tests (see README.md).`);
  return value;
}
