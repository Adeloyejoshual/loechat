const MAX_MODEL_INPUT_BYTES = 127; // Hard safeguard: 128-token context minus BOS.
const MODEL_CONTEXT_TOKENS = 128;
const RESERVED_GENERATION_TOKENS = 32;
const EFFECTIVE_INPUT_BYTES = Math.min(
  MAX_MODEL_INPUT_BYTES,
  MODEL_CONTEXT_TOKENS - 1 - RESERVED_GENERATION_TOKENS
);
const USER_PREFIX = "User: ";
const ASSISTANT_SUFFIX = "\nAssistant:";

function utf8Prefix(text, maxBytes) {
  let result = "";
  let usedBytes = 0;
  for (const character of text) {
    const characterBytes = Buffer.byteLength(character, "utf8");
    if (usedBytes + characterBytes > maxBytes) break;
    result += character;
    usedBytes += characterBytes;
  }
  return result;
}

export function buildPrompt(history, currentMessage, webContext = "") {
  const safeHistory = Array.isArray(history)
    ? history
        .filter(item =>
          item &&
          (item.role === "user" || item.role === "assistant") &&
          typeof item.content === "string"
        )
        .slice(-6)
        .map(item =>
          (item.role === "user" ? "User: " : "Assistant: ") +
          item.content.slice(0, 700)
        )
    : [];

  const originalCurrentTurn = USER_PREFIX + currentMessage;
  const completePrompt = [...safeHistory, originalCurrentTurn, "Assistant:"].join("\n");
  const availableMessageBytes = EFFECTIVE_INPUT_BYTES -
    Buffer.byteLength(USER_PREFIX, "utf8") - Buffer.byteLength(ASSISTANT_SUFFIX, "utf8");
  const currentMessageBytes = Buffer.byteLength(currentMessage, "utf8");
  const boundedMessage = currentMessageBytes > availableMessageBytes
    ? utf8Prefix(currentMessage, availableMessageBytes)
    : currentMessage;
  const currentTurn = USER_PREFIX + boundedMessage;
  const currentPrompt = currentTurn + ASSISTANT_SUFFIX;
  let remainingBytes = EFFECTIVE_INPUT_BYTES - Buffer.byteLength(currentPrompt, "utf8");
  const contextPrefix = "Web: ";
  const contextAvailableBytes = Math.max(0, remainingBytes - (webContext ? Buffer.byteLength(contextPrefix, "utf8") + 1 : 0));
  const boundedWebContext = webContext && contextAvailableBytes > 0
    ? utf8Prefix(webContext, contextAvailableBytes)
    : "";
  const contextBlock = boundedWebContext ? contextPrefix + boundedWebContext : "";
  const webContextBytes = Buffer.byteLength(contextBlock, "utf8");
  if (contextBlock) remainingBytes -= webContextBytes + 1;
  const includedHistory = [];

  // Preserve the current user turn first. Add only the newest complete history
  // turns that fit, rather than letting inference silently discard prompt head.
  for (let index = safeHistory.length - 1; index >= 0; index -= 1) {
    const entry = safeHistory[index];
    const requiredBytes = Buffer.byteLength(entry, "utf8") + 1;
    if (requiredBytes > remainingBytes) break;
    includedHistory.unshift(entry);
    remainingBytes -= requiredBytes;
  }

  const promptParts = [];
  if (contextBlock) promptParts.push(contextBlock);
  if (includedHistory.length) promptParts.push(includedHistory.join("\n"));
  promptParts.push(currentPrompt);
  const prompt = promptParts.join("\n");
  const bytesBeforeLimit = Buffer.byteLength(completePrompt, "utf8");
  const bytesSent = Buffer.byteLength(prompt, "utf8");
  const currentMessageTruncated = boundedMessage !== currentMessage;

  return {
    prompt,
    charactersBeforeLimit: completePrompt.length,
    charactersSent: prompt.length,
    bytesBeforeLimit,
    bytesSent,
    limitBytes: EFFECTIVE_INPUT_BYTES,
    hardLimitBytes: MAX_MODEL_INPUT_BYTES,
    reservedGenerationTokens: RESERVED_GENERATION_TOKENS,
    truncated: bytesSent < bytesBeforeLimit,
    currentMessageTruncated,
    webContextIncluded: Boolean(contextBlock),
    webContextBytes,
    webContextTruncated: Boolean(webContext) && boundedWebContext.length < webContext.length,
    historyTurnsAvailable: safeHistory.length,
    historyTurnsIncluded: includedHistory.length,
    historyTurnsOmitted: safeHistory.length - includedHistory.length
  };
}
