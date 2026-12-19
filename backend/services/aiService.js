const MODEL_TIMEOUT_MS = 90000;

export async function generateWithLoeLM(prompt) {
  const modelUrl = process.env.AI_MODEL_URL?.trim();
  const apiKey = process.env.AI_MODEL_API_KEY?.trim();
  if (!modelUrl || !apiKey) {
    const error = new Error("The LoeLM model service is not configured.");
    error.status = 503;
    throw error;
  }

  let response;
  try {
    const endpoint = modelUrl.replace(/\/+$/, "") + "/generate";
    response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-LoeLM-API-Key": apiKey },
      body: JSON.stringify({ prompt, max_new_tokens: 80, temperature: 0.8, top_k: 40 }),
      signal: AbortSignal.timeout(MODEL_TIMEOUT_MS)
    });
  } catch (cause) {
    const error = new Error("The LoeLM model service could not be reached.");
    error.status = 503;
    error.cause = cause;
    throw error;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.success !== true || typeof data.text !== "string") {
    const error = new Error(response.status === 401
      ? "The LoeLM model service rejected its credentials."
      : "The LoeLM model could not generate a response.");
    error.status = response.status === 401 ? 502 : (response.status >= 500 ? 503 : 502);
    throw error;
  }
  return {
    text: data.text.trim(),
    model: data.model || "LoeLM",
    generatedTokens: Number(data.generated_tokens) || 0
  };
}
