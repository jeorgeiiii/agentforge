/**
 * Which saved key belongs to which service, by the key's name - one rule for the editor (filling in a block's key)
 * and the assistant (is this service connected?).
 *   "Slack - main"                                 -> Slack            (first word of the service name)
 *   "Google Sheets - BIRD workspace"               -> Google Sheets    (Google apps: the FULL name - "Google Drive -
 *                                                     ..." must not count for Sheets: its sign-in can't open sheets)
 *   "Google (Gmail, Drive, Sheets) - BIRD ..."     -> Gmail, Google Drive and Google Sheets (the one Google sign-in)
 */
export const GOOGLE_ALL_KEY = "google (gmail, drive, sheets)";
const GOOGLE_APPS = new Set(["gmail", "google_drive", "google_sheets"]);
/** Vendor words shared by several services: never enough on their own. */
const VENDOR_WORDS = new Set(["google", "microsoft", "amazon", "aws", "azure"]);

export function keyMatchesService(keyName: string, type: string, displayName: string): boolean {
  const key = keyName.toLowerCase();
  if (GOOGLE_APPS.has(type) && key.startsWith(GOOGLE_ALL_KEY)) return true;
  const name = (displayName || type).toLowerCase();
  const first = name.split(/[\s(]/)[0];
  const service = VENDOR_WORDS.has(first) ? name.replace(/\s*\(.*$/, "") : first;
  return service.length >= 3 && key.includes(service);
}
