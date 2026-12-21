# LoeChat Web Search Setup

LoeChat's optional web search uses the Brave Search API. Search runs only when a signed-in user enables **Search the web** in the chat composer. Normal chat requests do not call the search provider.

## 1. Create a Brave Search API key

1. Open the [Brave Search API dashboard](https://api-dashboard.search.brave.com/).
2. Activate a Search API plan and create an API key.
3. Keep the key private. Do not place it in React/Vite variables, source files, GitHub, or client-side code.

Brave authenticates requests with the `X-Subscription-Token` header. See the [official API documentation](https://api-dashboard.search.brave.com/documentation/services/web-search).

## 2. Add Render environment variables

In the LoeChat backend Render service, add:

| Variable | Value |
|---|---|
| `BRAVE_SEARCH_API_KEY` | Your private Brave Search API key |
| `BRAVE_SEARCH_COUNTRY` | `NG` |
| `LOECHAT_WEB_SEARCH_ENABLED` | `true` |

Do not prefix the API key with `VITE_`. The key must remain server-side.

If the key is absent, the web search feature returns a clear configuration error. If `LOECHAT_WEB_SEARCH_ENABLED=false`, search is disabled even when a key is present.

## 3. Deploy and test

After deploying the feature branch, sign in to LoeChat and:

1. Start a saved conversation.
2. Enable **Search the web** below the message box.
3. Ask a current question, for example: `What are the latest major technology news in Nigeria?`
4. Confirm the answer displays web source links below it.
5. Send another message with the toggle off and confirm normal chat does not call Brave.

The backend status endpoint `GET /api/ai/status` reports `webSearchConfigured` as a boolean. It never returns the API key.

## Important model-context limitation

The current `backend/services/promptBuilder.js` intentionally preserves a 127-byte prompt budget for the existing LoeLM serving context. Retrieved web context is therefore compressed/truncated to whatever space remains after the user's question. The interface shows up to five source links, but this small context budget may prevent LoeLM from using enough retrieved detail to produce a complete or accurate answer. Do not increase the prompt budget until the exact deployed checkpoint's tokenizer and maximum sequence length have been verified.

## Persistence

The generated assistant message is saved using the existing messages table. Source links are returned with the live response and shown in the current chat view; they are not yet stored in the database, so they will not reappear after reloading an old conversation.
