import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';

/**
 * Scans the page with the axe rules that carry these tags. Returns one line per violation (rule,
 * impact, the elements), so a failing assertion lists what to fix.
 */
export async function axeViolations(page: Page, tags: string[]): Promise<string[]> {
  const results = await new AxeBuilder({ page }).withTags(tags).analyze();
  return results.violations.map((violation) => {
    const targets = violation.nodes.map((node) => node.target.join(' ')).join(', ');
    return `${violation.id} (${violation.impact}): ${violation.help}. Elements: ${targets}`;
  });
}
