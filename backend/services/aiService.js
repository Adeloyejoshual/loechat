const MODEL_TIMEOUT_MS = 90000;

function validUpstreamCode(value) {
  return typeof value === "string" && /^LOELM_[A-Z0-9_]{2,60}$/.test(value) ? value : null;
}

function upstreamFailure(response, data) {
  const upstreamCode = validUpstreamCode(data?.detail?.code);
  const error = new Error(
    response.status === 401
      ? "The LoeLM model service rejected its credentials."
      : upstreamCode === "LOELM_OUT_OF_MEMORY"
        ? "LoeLM ran out of memory while generating the answer."
        : upstreamCode === "LOELM_NOT_READY"
          ? "LoeLM is temporarily not ready to generate an answer."
          : upstreamCode === "LOELM_EMPTY_OUTPUT"
            ? "LoeLM returned an empty answer."
            : response.status >= 500
              ? "The LoeLM inference service failed while generating the answer."
              : "The LoeLM inference service rejected the generation request."
  );
  error.code = response.status === 401
    ? "AI_MODEL_AUTH_REJECTED"
    : upstreamCode === "LOELM_OUT_OF_MEMORY"
      ? "AI_MODEL_OUT_OF_MEMORY"
      : upstreamCode === "LOELM_NOT_READY"
        ? "AI_MODEL_NOT_READY"
        : upstreamCode === "LOELM_EMPTY_OUTPUT"
          ? "AI_MODEL_EMPTY_OUTPUT"
          : response.status >= 500
            ? "AI_MODEL_GENERATION_FAILED"
            : "AI_MODEL_REQUEST_REJECTED";
  error.status = response.status === 401 ? 502 : (response.status >= 500 ? 503 : 502);
  error.upstreamStatus = response.status;
  error.upstreamCode = upstreamCode;
  const detail = data?.detail;
  if (detail && typeof detail === "object") {
    error.upstreamDiagnostics = Object.fromEntries(
      ["generated_tokens", "eos_position", "latency_ms", "prompt_tokens_used", "generation_budget"]
        .filter(key => Number.isFinite(detail[key]))
        .map(key => [key, detail[key]])
    );
  }
  return error;
}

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
  let data;
  const requestStarted = performance.now();
  const endpoint = modelUrl.replace(/\/+$/, "") + "/generate";
  const requestBody = JSON.stringify({
    prompt,
    max_new_tokens: maxNewTokens,
    temperature,
    top_k: topK
  });
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-LoeLM-API-Key": apiKey },
        body: requestBody,
        signal: AbortSignal.timeout(MODEL_TIMEOUT_MS)
      });
    } catch (cause) {
      const error = new Error("The LoeLM model service could not be reached.");
      error.code = "AI_MODEL_UNAVAILABLE";
      error.status = 503;
      error.cause = cause;
      throw error;
    }

    data = await response.json().catch(() => null);
    // A service that is still loading has not started inference, so one brief
    // retry is safe. Do not retry OOM or generation exceptions; that can amplify load.
    const notReady = data?.detail?.code === "LOELM_NOT_READY" || data?.detail === "LoeLM is not ready.";
    if (attempt === 0 && response.status === 503 && notReady) {
      await new Promise(resolve => setTimeout(resolve, 300));
      continue;
    }
    break;
  }
  if (!response.ok) throw upstreamFailure(response, data);
  if (!data || data.success !== true || typeof data.text !== "string" || !data.text.trim()) {
    const error = new Error("The LoeLM inference service returned an invalid or empty response.");
    error.code = "AI_MODEL_INVALID_RESPONSE";
    error.status = 502;
    error.upstreamStatus = response.status;
    error.upstreamCode = validUpstreamCode(data?.detail?.code);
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
