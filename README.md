# LoeChat

LoeChat's in-repository LoeLM is a small research model trained from scratch. It is not capable of reliable conversation or reasoning; more training on the current literary-only corpus will not make it comparable to a modern assistant.

## Configure a capable chat model

The backend supports an OpenAI-compatible Chat Completions endpoint. To use a hosted or self-hosted provider:

1. Copy `.env.example` to `.env`.
2. Set `AI_CHAT_COMPLETIONS_URL`, `AI_MODEL`, and `AI_MODEL_API_KEY` for a provider/model you have access to. The example URL is only an example; choose the endpoint supported by your provider.
3. Keep `.env` private and out of Git. Do not paste API keys into chat or commit them.
4. Start the backend with `npm start`. Check `/api/ai/status` to confirm configuration is present.

The backend sends the system instructions and recent user/assistant turns to the configured provider. It does not expose the provider key to the browser. Provider cost, data handling, and retention depend on the provider's terms; review those before use.

To use the experimental local model instead, set `AI_MODEL_PROVIDER=loelm`, `AI_MODEL_URL`, and `AI_MODEL_API_KEY` and run the LoeLM inference service. Its current weights can still produce incoherent output; the provider adapter does not make those weights more capable.
