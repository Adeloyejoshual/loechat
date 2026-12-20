const GREETING_PATTERNS = [
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[.!?]*$/i,
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[,! ]+how are you(?: doing)?(?: today)?[.!?]*$/i,
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[.!? ]+how are you(?: doing)?(?: today)?[.!? ]+i(?:'m| am) happy to chat with you[.!?]*$/i,
  /^how are you(?: doing)?(?: today)?[.!?]*$/i
];

const AFFIRMATIVE_PATTERNS = [/^(?:yes|yeah|yep|sure|okay|ok|absolutely)[.!?]*$/i];

/** Return a clearly identifiable built-in reply for a narrow, recognized chat turn. */
export function getBuiltInReply(message) {
  if (typeof message !== "string") return null;
  const normalized = message.trim().replace(/\s+/g, " ");
  if (!normalized) return null;

  if (GREETING_PATTERNS.some(pattern => pattern.test(normalized))) {
    return {
      text: "Hey! I'm here and ready to chat. What would you like to talk about?",
      model: "LoeChat built-in greeting",
      kind: "template-response"
    };
  }

  if (AFFIRMATIVE_PATTERNS.some(pattern => pattern.test(normalized))) {
    return {
      text: "Great! What would you like to talk about?",
      model: "LoeChat built-in acknowledgement",
      kind: "template-response"
    };
  }

  return null;
}
