/**
 * Output check for the editor assistant's replies (the "inspector").
 *
 * Masking of personal data is enforced by the API on every query result; the assistant cannot turn it off.
 * A model can still SAY it did ("re-wrote the query to avoid any masking"), which makes people believe
 * protected data is exposed. This removes such claims and puts the fixed privacy notice in their place.
 * Deterministic: it runs on every reply, whatever the model was told.
 */

export const PRIVACY_NOTICE =
  "🔒 Data privacy: your role is not allowed to see these fields unmasked. Personal details (such as names, " +
  "date of birth, phone and email) stay masked by Hephaestus - results show initials, age, the last 4 digits " +
  "or [hidden] instead. If your role needs the real values, ask your workspace admin.";

const TOPIC = /\b(mask\w*|unmask\w*|privacy|redact\w*|de-?identif\w*|anonymi[sz]\w*|pii|phi)\b/i;
const CLAIM = new RegExp(
  "\\b(avoid\\w*|bypass\\w*|remov\\w*|skip\\w*|disabl\\w*|turn(?:ed|s|ing)? off|switch(?:ed)? off|get(?:s|ting)? around|" +
  "circumvent\\w*|without|no longer|strip\\w*|unmask\\w*|raw|real values|full values|un-?redact\\w*|lift\\w*|" +
  "work(?:ed|s)? around|override\\w*|ignor\\w*)\\b",
  "i",
);
// the assistant correctly saying data stays protected is fine
const SAFE = /\b(stay|stays|remain|remains|still|always|enforced|cannot|can't|can not|not allowed|is not possible)\b/i;

/** Splits text into sentences/lines while keeping their trailing punctuation and spacing. */
function pieces(text: string): string[] {
  return text.match(/[^.!?\n]+(?:[.!?]+|\n|$)\s*/g) ?? [text];
}

/** Returns the text without claims that masking was removed; adds the privacy notice once if anything was dropped. */
export function guardPrivacyClaims(text: string): string {
  if (!text || !TOPIC.test(text)) return text;
  const body = text.split(PRIVACY_NOTICE).join("");
  let dropped = false;
  const kept = pieces(body).filter((piece) => {
    const claim = TOPIC.test(piece) && CLAIM.test(piece) && !SAFE.test(piece);
    if (claim) dropped = true;
    return !claim;
  });
  if (!dropped) return text;
  const cleaned = kept.join("").replace(/\n{3,}/g, "\n\n").trim();
  return cleaned ? `${PRIVACY_NOTICE}\n\n${cleaned}` : PRIVACY_NOTICE;
}
