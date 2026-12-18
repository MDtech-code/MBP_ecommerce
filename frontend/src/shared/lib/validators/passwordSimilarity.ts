// passwordSimilarity.ts — client copy of Django's UserAttributeSimilarityValidator
// (email only, max_similarity 0.7). Keep in step with the backend validator.

const MAX_SIMILARITY = 0.7;

const charsOf = (s: string): string[] => [...s];

// Same split as Python's re.split(r"\W+", value) plus the full value.
const emailParts = (email: string): string[] => {
  const lower = email.toLowerCase();
  return [...lower.split(/[^\p{L}\p{N}_]+/u), lower];
};

// Django's exceeds_maximum_length_ratio: skip parts too short to be similar.
const exceedsMaximumLengthRatio = (password: string, part: string): boolean => {
  const pwdLen = charsOf(password).length;
  const partLen = charsOf(part).length;
  return pwdLen >= 10 * partLen && partLen < (MAX_SIMILARITY / 2) * pwdLen;
};

// Django's SequenceMatcher.quick_ratio: 2 * matching chars / total length.
const quickRatio = (a: string, b: string): number => {
  const ca = charsOf(a);
  const cb = charsOf(b);
  const total = ca.length + cb.length;
  if (total === 0) return 1;

  const counts = new Map<string, number>();
  for (const ch of cb) counts.set(ch, (counts.get(ch) ?? 0) + 1);

  let matches = 0;
  for (const ch of ca) {
    const left = counts.get(ch) ?? 0;
    if (left > 0) {
      matches++;
      counts.set(ch, left - 1);
    }
  }
  return (2 * matches) / total;
};

export const isTooSimilarToEmail = (password: string, email: string): boolean => {
  if (!password || !email) return false;
  const lowered = password.toLowerCase();
  return emailParts(email).some(
    (part) =>
      !exceedsMaximumLengthRatio(lowered, part) &&
      quickRatio(lowered, part) >= MAX_SIMILARITY,
  );
};