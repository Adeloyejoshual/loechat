const BRAVE_SEARCH_ENDPOINT = "https://api.search.brave.com/res/v1/web/search";
const SEARCH_TIMEOUT_MS = 8000;
const MAX_QUERY_LENGTH = 600;

export function isWebSearchConfigured() {
  return process.env.LOECHAT_WEB_SEARCH_ENABLED !== "false" &&
    Boolean(process.env.BRAVE_SEARCH_API_KEY?.trim());
}

export async function searchWeb(query) {
  const apiKey = process.env.BRAVE_SEARCH_API_KEY?.trim();
  if (process.env.LOECHAT_WEB_SEARCH_ENABLED === "false" || !apiKey) {
    const error = new Error("Web search is not configured. Add BRAVE_SEARCH_API_KEY to the server environment.");
    error.status = 503;
    error.code = "WEB_SEARCH_NOT_CONFIGURED";
    throw error;
  }

  const safeQuery = typeof query === "string" ? query.trim().slice(0, MAX_QUERY_LENGTH) : "";
  if (!safeQuery) {
    const error = new Error("Enter a search query.");
    error.status = 400;
    error.code = "EMPTY_SEARCH_QUERY";
    throw error;
  }

  const url = new URL(BRAVE_SEARCH_ENDPOINT);
  url.searchParams.set("q", safeQuery);
  url.searchParams.set("count", "5");
  url.searchParams.set("country", process.env.BRAVE_SEARCH_COUNTRY || "NG");
  url.searchParams.set("search_lang", "en");
  url.searchParams.set("safesearch", "strict");
  url.searchParams.set("text_decorations", "false");

  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        "X-Subscription-Token": apiKey
      },
      signal: AbortSignal.timeout(SEARCH_TIMEOUT_MS)
    });
  } catch (cause) {
    const error = new Error("The web search service could not be reached.");
    error.status = 502;
    error.code = "WEB_SEARCH_UNAVAILABLE";
    error.cause = cause;
    throw error;
  }

  if (!response.ok) {
    const error = new Error(response.status === 429
      ? "The web search provider rate limit was reached. Try again shortly."
      : "The web search provider rejected the request.");
    error.status = response.status === 429 ? 429 : 502;
    error.code = response.status === 429 ? "WEB_SEARCH_RATE_LIMITED" : "WEB_SEARCH_PROVIDER_ERROR";
    throw error;
  }

  const payload = await response.json().catch(() => null);
  const rawResults = Array.isArray(payload?.web?.results) ? payload.web.results : [];
  const results = rawResults.slice(0, 5).flatMap(item => {
    if (typeof item?.url !== "string" || !/^https?:\/\//i.test(item.url)) return [];
    let domain = "";
    try {
      domain = new URL(item.url).hostname.replace(/^www\./, "");
    } catch {
      return [];
    }
    return [{
      title: String(item.title || domain).slice(0, 180),
      url: item.url,
      description: String(item.description || "").replace(/<[^>]*>/g, "").slice(0, 420),
      domain
    }];
  });

  const context = results.slice(0, 2)
    .map((item, index) => `[${index + 1}] ${item.title}: ${item.description}`)
    .join("\n")
    .slice(0, 900);

  return {
    query: safeQuery,
    results,
    context,
    provider: "Brave Search"
  };
}
