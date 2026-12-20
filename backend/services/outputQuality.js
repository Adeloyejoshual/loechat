const NONWORD_PATTERN = /[^\p{L}\p{N}]+/u;

/**
 * Conservative smoke check for obvious repetitive/empty output.
 * This is not a semantic quality or safety evaluation; deployment still needs
 * the project’s independent conversation-quality gate.
 */
export function assessGeneratedText(text) {
  if (typeof text !== "string") {
    return { degenerate: true, reason: "non-text", tokenCount: 0, uniqueShare: 0, dominantShare: 0, adjacentRepeatShare: 0 };
  }

  const tokens = text
    .toLocaleLowerCase("en")
    .split(NONWORD_PATTERN)
    .filter(Boolean);

  if (tokens.length === 0) {
    return { degenerate: true, reason: "empty", tokenCount: 0, uniqueShare: 0, dominantShare: 0, adjacentRepeatShare: 0 };
  }

  // Very short replies can legitimately have low lexical diversity.
  if (tokens.length < 9) {
    return { degenerate: false, reason: "short-reply", tokenCount: tokens.length, uniqueShare: 1, dominantShare: 1 / tokens.length, adjacentRepeatShare: 0 };
  }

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
  let reason = "varied";

  if (dominantShare > 0.34) reason = "dominant-token";
  else if (tokens.length >= 14 && uniqueShare < 0.42) reason = "low-lexical-diversity";
  else if (adjacentRepeatShare > 0.2) reason = "adjacent-repetition";

  return {
    degenerate: reason !== "varied",
    reason,
    tokenCount: tokens.length,
    uniqueShare,
    dominantShare,
    adjacentRepeatShare
  };
}

export function isObviouslyDegenerate(text) {
  return assessGeneratedText(text).degenerate;
}
