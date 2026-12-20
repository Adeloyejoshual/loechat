const NONWORD_PATTERN = /[^\p{L}\p{N}]+/u;

/**
 * Conservative smoke check for obvious degeneration (repeated-token babble).
 * This is not a semantic quality or safety evaluation; deployment still needs
 * the project’s independent conversation-quality gate.
 */
export function isObviouslyDegenerate(text) {
  if (typeof text !== "string") return true;
  const tokens = text
    .toLocaleLowerCase("en")
    .split(NONWORD_PATTERN)
    .filter(Boolean);

  if (tokens.length === 0) return true;
  // Very short replies can legitimately have low lexical diversity.
  if (tokens.length < 9) return false;

  const counts = new Map();
  let adjacentRepeats = 0;
  for (let index = 0; index < tokens.length; index += 1) {
    counts.set(tokens[index], (counts.get(tokens[index]) || 0) + 1);
    if (index > 0 && tokens[index] === tokens[index - 1]) {
      adjacentRepeats += 1;
    }
  }

  const dominantShare = Math.max(...counts.values()) / tokens.length;
  const uniqueShare = counts.size / tokens.length;
  const adjacentRepeatShare = adjacentRepeats / (tokens.length - 1);

  return (
    dominantShare > 0.34 ||
    (tokens.length >= 14 && uniqueShare < 0.42) ||
    adjacentRepeatShare > 0.2
  );
}
