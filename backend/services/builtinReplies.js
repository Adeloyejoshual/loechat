const GREETING_PATTERNS = [
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[.!?]*$/i,
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[,! ]+how are you(?: doing)?(?: today)?[.!?]*$/i,
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[.!? ]+how are you(?: doing)?(?: today)?[.!? ]+i(?:'m| am) happy to chat with you[.!?]*$/i,
  /^how are you(?: doing)?(?: today)?[.!?]*$/i
];

/** Return a clearly identifiable built-in reply for a plain greeting only. */
export function getBuiltInReply(message) {
  if (typeof message !== "string") return null;
  const normalized = message.trim().replace(/\s+/g, " ");
  if (!normalized || !GREETING_PATTERNS.some(pattern => pattern.test(normalized))) {
    return null;
  }

  return {
    text: "Hey! I'm here and ready to chat. What would you like to talk about?",
    model: "LoeChat built-in greeting",
    kind: "template-response"
  };
}
