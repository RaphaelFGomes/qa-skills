/** The roles the suite signs in as. PLACEHOLDER: the app's real roles (`roles` in .qa-skills.yml). */
export const roles = ['shopper'] as const;

export type Role = (typeof roles)[number];

/** Where the setup project saves a role's signed-in browser state. The folder is git-ignored. */
export function storageStatePath(role: Role): string {
  return `playwright/.auth/${role}.json`;
}
