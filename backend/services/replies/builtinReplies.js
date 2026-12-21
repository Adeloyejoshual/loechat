const GREETING_PATTERNS = [
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[.!?]*$/i,
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[,! ]+how are you(?: doing)?(?: today)?[.!?]*$/i,
  /^(?:hi|hello|hey|hiya|howdy)(?: there)?[.!? ]+how are you(?: doing)?(?: today)?[.!? ]+i(?:'m| am) happy to chat with you[.!?]*$/i,
  /^how are you(?: doing)?(?: today)?[.!?]*$/i
];

const AFFIRMATIVE_PATTERNS = [/^(?:yes|yeah|yep|sure|okay|ok|absolutely)[.!?]*$/i];
const POSITIVE_ACKNOWLEDGEMENT_PATTERNS = [/^(?:good|great|nice|sounds good)[.!?]*$/i];
const COMMON_CHAT_REPLIES = [
  {
    patterns: [/^good morning[.!?]*$/i],
    text: "Good morning. How may I assist you today?",
    label: "professional greeting"
  },
  {
    patterns: [/^good afternoon[.!?]*$/i],
    text: "Good afternoon. How may I assist you today?",
    label: "professional greeting"
  },
  {
    patterns: [/^good evening[.!?]*$/i],
    text: "Good evening. How may I assist you today?",
    label: "professional greeting"
  },
  {
    patterns: [/^(?:please help|i need help|i need assistance)[.!?]*$/i],
    text: "Of course. Please describe what you need help with. I'll do my best, but please verify important information.",
    label: "assistance"
  },
  {
    patterns: [/^(?:thanks|thank you|thank you so much|thx)[.!?]*$/i],
    text: "You're welcome! What else can I help you with?",
    label: "thanks"
  },
  {
    patterns: [/^(?:bye|goodbye|see you|see ya|good night)[.!?]*$/i],
    text: "Goodbye! You can come back whenever you'd like to chat.",
    label: "farewell"
  },
  {
    patterns: [/^(?:help|what can you do|what do you do)[.!?]*$/i],
    text: "I'm LoeChat. I can respond to your messages, but my research model may make mistakes or give incoherent replies. For simple greetings and acknowledgements, I use clearly labeled built-in replies.",
    label: "capabilities"
  },
  {
    patterns: [/^(?:who are you|what is your name|what's your name)[.!?]*$/i],
    text: "I'm LoeChat, an AI chat assistant. My replies may be inaccurate or incoherent, so please verify important information.",
    label: "identity"
  },
  {
    patterns: [/^(?:i'?m bored|im bored)[.!?]*$/i],
    text: "Want to try something quick? I can suggest a word game, a creative prompt, or a topic to explore. Which sounds fun?",
    label: "boredom"
  },
  {
    patterns: [/^(?:tell me a joke|make me laugh|got a joke)[.!?]*$/i],
    text: "Why did the scarecrow win an award? Because he was outstanding in his field!",
    label: "joke"
  }
];

/** Return a clearly identifiable built-in reply for a narrow, recognized chat turn. */
export function getBuiltInReply(message) {
  if (typeof message !== "string") return null;
  const normalized = message
    .normalize("NFKC")
    .replace(/[’‘]/g, "'")
    .trim()
    .replace(/\s+/g, " ");
  if (!normalized) return null;

  if (/^\p{L}$/u.test(normalized)) {
    return {
      text: `I received the letter “${normalized}”. Are you asking about the letter, choosing an option, or did you mean to send more?`,
      model: "LoeChat built-in clarification",
      kind: "template-response"
    };
  }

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

  if (POSITIVE_ACKNOWLEDGEMENT_PATTERNS.some(pattern => pattern.test(normalized))) {
    return {
      text: "Glad to hear it! What would you like to talk about?",
      model: "LoeChat built-in acknowledgement",
      kind: "template-response"
    };
  }

  const commonReply = COMMON_CHAT_REPLIES.find(reply =>
    reply.patterns.some(pattern => pattern.test(normalized))
  );
  if (commonReply) {
    return {
      text: commonReply.text,
      model: `LoeChat built-in ${commonReply.label}`,
      kind: "template-response"
    };
  }

  return null;
}

/** Search is reserved for substantive prompts, never a fixed built-in turn. */
export function shouldUseWebSearch(message, enabled) {
  return enabled === true && getBuiltInReply(message) === null;
}
