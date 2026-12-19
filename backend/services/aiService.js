const MODEL_TIMEOUT_MS = 90000;
const SYSTEM_MESSAGE = [
  "You are LoeChat, a careful and helpful AI assistant.",
  "Answer the user's actual question directly and clearly, using the conversation for context.",
  "Reason carefully before answering, but do not reveal private chain-of-thought; provide a concise explanation or key steps when useful.",
  "Do not invent facts. State uncertainty, ask a focused clarifying question when necessary, and distinguish facts from assumptions."
].join(" ");

function serviceError(message, status, cause) {
  const error = new Error(message);
  error.status = status;
  if (cause) error.cause = cause;
  return error;
}

async function readJson(response) {
  return response.json().catch(() => ({}));
}

async function generateWithLocalLoeLM(prompt) {
  const modelUrl = process.env.AI_MODEL_URL?.trim();
  const apiKey = process.env.AI_MODEL_API_KEY?.trim();
  if (!modelUrl || !apiKey) {
    throw serviceError("The LoeLM model service is not configured.", 503);
  }

  let response;
  try {
    const endpoint = modelUrl.replace(/\/+$/, "") + "/generate";
    response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-LoeLM-API-Key": apiKey },
      body: JSON.stringify({ prompt, max_new_tokens: 160, temperature: 0.7, top_k: 40 }),
      signal: AbortSignal.timeout(MODEL_TIMEOUT_MS)
    });
  } catch (cause) {
    throw serviceError("The LoeLM model service could not be reached.", 503, cause);
  }

  const data = await readJson(response);
  if (!response.ok || data.success !== true || typeof data.text !== "string") {
    throw serviceError(
      response.status === 401
        ? "The LoeLM model service rejected its credentials."
        : "The LoeLM model could not generate a response.",
      response.status === 401 ? 502 : (response.status >= 500 ? 503 : 502)
    );
  }
  return {
    text: data.text.trim(),
    model: data.model || "LoeLM",
    generatedTokens: Number(data.generated_tokens) || 0
  };
}

async function generateWithChatCompletions(messages) {
  const endpoint = process.env.AI_CHAT_COMPLETIONS_URL?.trim();
  const apiKey = process.env.AI_MODEL_API_KEY?.trim();
  const model = process.env.AI_MODEL?.trim();
  if (!endpoint || !apiKey || !model) {
    throw serviceError(
      "The chat-completions provider requires AI_CHAT_COMPLETIONS_URL, AI_MODEL_API_KEY, and AI_MODEL.",
      503
    );
  }

  let response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${apiKey}`
      },
      body: JSON.stringify({
        model,
        messages: [{ role: "system", content: SYSTEM_MESSAGE }, ...messages],
        temperature: 0.4,
        max_tokens: 700
      }),
      signal: AbortSignal.timeout(MODEL_TIMEOUT_MS)
    });
  } catch (cause) {
    throw serviceError("The configured chat model could not be reached.", 503, cause);
  }

  const data = await readJson(response);
  const content = data.choices?.[0]?.message?.content;
  const text = Array.isArray(content)
    ? content.filter(part => part?.type === "text").map(part => part.text).join("")
    : content;
  if (!response.ok || typeof text !== "string" || !text.trim()) {
    throw serviceError(
      response.status === 401
        ? "The configured chat provider rejected its credentials."
        : "The configured chat model did not return a usable answer.",
      response.status === 401 ? 502 : (response.status >= 500 ? 503 : 502)
    );
  }
  return {
    text: text.trim(),
    model: data.model || model,
    generatedTokens: Number(data.usage?.completion_tokens) || 0
  };
}

export async function generateWithLoeLM({ prompt, messages }) {
  const provider = (process.env.AI_MODEL_PROVIDER || "loelm").trim().toLowerCase();
  if (provider === "chat-completions") {
    return generateWithChatCompletions(messages);
  }
  if (provider !== "loelm") {
    throw serviceError(`Unsupported AI_MODEL_PROVIDER: ${provider}`, 500);
  }
  return generateWithLocalLoeLM(prompt);
}
