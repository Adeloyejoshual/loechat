const TAVILY_SEARCH_ENDPOINT = "https://api.tavily.com/search";
const SEARCH_TIMEOUT_MS = 8000;
const MAX_QUERY_LENGTH = 600;

function searchError(code, status, message) {
  const error = new Error(message);
  error.code = code;
  error.status = status;
  return error;
}

function normalizeResult(item) {
  if (typeof item?.url !== "string") return null;
  let parsed;
  try {
    parsed = new URL(item.url);
  } catch {
    return null;
  }
  if (!["http:", "https:"].includes(parsed.protocol) || !parsed.hostname || parsed.username || parsed.password) return null;
  const domain = parsed.hostname.replace(/^www\./i, "").toLowerCase();
  return {
    title: String(item.title || domain).replace(/<[^>]*>/g, "").slice(0, 180),
    url: parsed.href,
    description: String(item.content || "").replace(/<[^>]*>/g, "").slice(0, 420),
    domain
  };
}

export function isWebSearchConfigured() {
  return process.env.LOECHAT_WEB_SEARCH_ENABLED !== "false" &&
    Boolean(process.env.TAVILY_API_KEY?.trim());
}

export async function searchWeb(query) {
  const apiKey = process.env.TAVILY_API_KEY?.trim();
  if (process.env.LOECHAT_WEB_SEARCH_ENABLED === "false" || !apiKey) {
    throw searchError("WEB_SEARCH_NOT_CONFIGURED", 503, "Web search is not configured on this server.");
  }

  const safeQuery = typeof query === "string" ? query.trim().slice(0, MAX_QUERY_LENGTH) : "";
  if (!safeQuery) throw searchError("EMPTY_SEARCH_QUERY", 400, "Enter a search query.");

  let response;
  try {
    response = await fetch(TAVILY_SEARCH_ENDPOINT, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        api_key: apiKey,
        query: safeQuery,
        search_depth: "basic",
        max_results: 5,
        include_answer: false
      }),
      signal: AbortSignal.timeout(SEARCH_TIMEOUT_MS)
    });
  } catch (cause) {
    if (cause?.name === "TimeoutError" || cause?.name === "AbortError") {
      throw searchError("WEB_SEARCH_TIMEOUT", 504, "Web search timed out. Try again shortly.");
    }
    throw searchError("WEB_SEARCH_UNAVAILABLE", 502, "The web search service could not be reached.");
  }

  if (response.status === 429) {
    throw searchError("WEB_SEARCH_RATE_LIMITED", 429, "The web search provider rate limit was reached. Try again shortly.");
  }
  if (!response.ok) {
    throw searchError("WEB_SEARCH_PROVIDER_ERROR", 502, "The web search provider could not complete the request.");
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    throw searchError("WEB_SEARCH_PROVIDER_ERROR", 502, "The web search provider returned an invalid response.");
  }
  const results = (Array.isArray(payload?.results) ? payload.results : [])
    .map(normalizeResult)
    .filter(Boolean)
    .slice(0, 5);
  const context = results.slice(0, 2)
    .map((item, index) => `[${index + 1}] ${item.title}: ${item.description}`)
    .join("\n")
    .slice(0, 900);

  return { query: safeQuery, results, context, provider: "Tavily Search" };
}
