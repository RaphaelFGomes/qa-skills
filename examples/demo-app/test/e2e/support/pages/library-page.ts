import type { Locator, Page, Response } from '@playwright/test';

// Every link and enabled form control. The app sets no tabindex, so their document order is also the
// Tab order. Selected by element type on purpose: the keyboard check sweeps the whole page.
const KEYBOARD_CONTROLS = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
].join(', ');

/** What every page of the app shares (src/views.js, layout): the two message areas and the controls. */
export class LibraryPage {
  protected readonly page: Page;
  readonly toast: Locator;
  readonly alert: Locator;
  readonly controls: Locator;

  constructor(page: Page) {
    // assign in the constructor: since 1.65 a field initializer cannot read `this.page`
    this.page = page;
    this.toast = page.getByTestId('toast').describe('Confirmation message');
    this.alert = page.getByTestId('alert').describe('Refusal message');
    this.controls = page.locator(KEYBOARD_CONTROLS).describe('Keyboard-reachable controls');
  }

  /** Starts waiting for the response to a POST to `path`. Call it before the action that sends it. */
  protected waitForPost(path: string | RegExp): Promise<Response> {
    return this.page.waitForResponse((response) => {
      const { pathname } = new URL(response.url());
      const matches = typeof path === 'string' ? pathname === path : path.test(pathname);
      return matches && response.request().method() === 'POST';
    });
  }
}
