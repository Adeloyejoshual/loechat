const MODEL_TIMEOUT_MS = 90000;

function parseEnvNumber(name, fallback, min, max) {
  const raw = Number(process.env[name]);
  if (!Number.isFinite(raw)) return fallback;
  return Math.min(max, Math.max(min, raw));
}

export async function generateWithLoeLM(prompt) {
  const modelUrl = process.env.AI_MODEL_URL?.trim();
  const apiKey = process.env.AI_MODEL_API_KEY?.trim();
  if (!modelUrl || !apiKey) {
    const error = new Error("The LoeLM model service is not configured.");
    error.code = "AI_MODEL_NOT_CONFIGURED";
    error.status = 503;
    throw error;
  }

  const maxNewTokens = Math.round(parseEnvNumber("AI_MODEL_MAX_NEW_TOKENS", 120, 1, 200));
  const temperature = parseEnvNumber("AI_MODEL_TEMPERATURE", 0.2, 0.0, 2.0);
  const topK = Math.round(parseEnvNumber("AI_MODEL_TOP_K", 10, 1, 100000));

  let response;
  const requestStarted = performance.now();
  try {
    const endpoint = modelUrl.replace(/\/+$/, "") + "/generate";
    response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-LoeLM-API-Key": apiKey },
      body: JSON.stringify({
        prompt,
        max_new_tokens: maxNewTokens,
        temperature,
        top_k: topK
      }),
      signal: AbortSignal.timeout(MODEL_TIMEOUT_MS)
    });
  } catch (cause) {
    const error = new Error("The LoeLM model service could not be reached.");
    error.code = "AI_MODEL_UNAVAILABLE";
    error.status = 503;
    error.cause = cause;
    throw error;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.success !== true || typeof data.text !== "string") {
    const error = new Error(response.status === 401
      ? "The LoeLM model service rejected its credentials."
      : "The LoeLM model could not generate a response.");
    error.code = response.status === 401 ? "AI_MODEL_AUTH_REJECTED" : "AI_MODEL_GENERATION_FAILED";
    error.status = response.status === 401 ? 502 : (response.status >= 500 ? 503 : 502);
    throw error;
  }
  const requestLatencyMs = Math.round(performance.now() - requestStarted);
  const diagnostics = data.diagnostics && typeof data.diagnostics === "object"
    ? {
        ...data.diagnostics,
        generation: {
          ...(data.diagnostics.generation && typeof data.diagnostics.generation === "object" ? data.diagnostics.generation : {}),
          request_latency_ms: requestLatencyMs
        }
      }
    : {
        reliability_status: "diagnostics-unavailable",
        signals: [],
        generation: { request_latency_ms: requestLatencyMs },
        scope: "Inference diagnostics were not returned by the model service."
      };
  return {
    text: data.text.trim(),
    model: data.model || "LoeLM",
    experimentLabel: typeof data.experiment_label === "string" ? data.experiment_label : null,
    checkpointSha256: typeof data.checkpoint_sha256 === "string" && /^[a-f0-9]{64}$/i.test(data.checkpoint_sha256)
      ? data.checkpoint_sha256.toLowerCase()
      : null,
    generatedTokens: Number(data.generated_tokens) || 0,
    diagnostics
  };
}
