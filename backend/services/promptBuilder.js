const MAX_MODEL_INPUT_LENGTH = 3000;

export function buildPrompt(history, currentMessage) {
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

  safeHistory.push("User: " + currentMessage);
  safeHistory.push("Assistant:");
  const completePrompt = safeHistory.join("\n");
  const prompt = completePrompt.slice(-MAX_MODEL_INPUT_LENGTH);
  return {
    prompt,
    charactersBeforeLimit: completePrompt.length,
    charactersSent: prompt.length,
    truncated: prompt.length < completePrompt.length,
    limit: MAX_MODEL_INPUT_LENGTH
  };
}
