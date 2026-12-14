/** The value of an environment variable the API tests need. Fails with the variable's name when it is unset. */
export function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set ${name} before running the API tests (see README.md).`);
  return value;
}
