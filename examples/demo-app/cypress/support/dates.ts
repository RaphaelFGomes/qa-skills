/**
 * The calendar date `days` after today (negative: before), as YYYY-MM-DD. The app's "today" is the
 * server's date in UTC, and in CI the browser runs on the same machine as the app.
 */
export function dateFromToday(days: number): string {
  const date = new Date();
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}
