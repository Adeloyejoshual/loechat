# LoeChat Tavily Web Search Setup

Optional web search runs only when a signed-in user enables **Search the web** in the chat composer. Tavily retrieves source material; LoeLM remains the only model that generates the final chat response. Search results are never used as a generated answer by themselves.

## Render environment variables

In the LoeChat backend service on Render, configure:

| Variable | Value |
|---|---|
| `TAVILY_API_KEY` | Your private Tavily API key (required to enable search) |
| `LOECHAT_WEB_SEARCH_ENABLED` | `true` (optional; defaults to enabled when the key exists) |

Create/manage the key in your Tavily account and enter it only as a Render secret. Never add it to frontend/Vite environment variables, source code, GitHub, logs, or client requests. The backend sends it to Tavily over HTTPS in the JSON request body. LoeChat's status endpoint exposes only whether search is configured, never the key.

If the key is absent or search is explicitly disabled, enabling search returns a safe configuration error. Timeouts, rate limiting, and provider failures also return sanitized messages. Without the toggle, LoeChat does not call Tavily.

## Verify after deployment

1. Sign in and start a saved conversation.
2. Enable **Search the web** below the message box.
3. Ask a current question and confirm LoeLM responds with Tavily source titles, domains, and links.
4. Turn the toggle off and verify that ordinary chat proceeds without web retrieval.

`GET /api/ai/status` reports `webSearchConfigured` as a boolean and `webSearchProvider` as `Tavily Search` only when configured.

## Prompt budget and source persistence

The current prompt builder retains the 127-byte input limit for the deployed LoeLM context. Search context is clipped to remaining bytes after the current question; the limit must not be increased until the deployed checkpoint and tokenizer limits are verified. Sources are shown with the live response but are not persisted with saved messages, so they do not reappear after reloading an older conversation.
