# Deploying LoeLM inference

LoeChat's Node service and LoeLM inference are separate services. `AI_MODEL_URL` must be the **root URL** of this inference service (not `/generate`); the Node backend adds `/generate` itself. Configure the identical random secret, at least 32 characters, as `LOELM_API_KEY` on inference and `AI_MODEL_API_KEY` on the Node service. Never put either secret in frontend variables or commit real values.

## Docker deployment

Build from the repository root so the approved checkpoint is in the build context:

```sh
docker build -f loelm/Dockerfile -t loelm-inference .
```

Run the service with a randomly generated secret (replace the example locally; do not commit it):

```sh
docker run --rm -p 10000:10000 \
  -e LOELM_API_KEY='your-random-secret-of-at-least-32-characters' \
  -e LOELM_EXPERIMENT_LABEL='production-v2' \
  loelm-inference
```

The Dockerfile explicitly selects the existing `loelm/checkpoints/loelm-en-v2.pt` checkpoint, binds Uvicorn to `0.0.0.0`, uses one worker to avoid loading duplicate model copies, and honors the platform-provided `PORT`. It does not select an experimental checkpoint. Use a host with enough memory for PyTorch and the checkpoint; the service loads weights during startup, so the first healthy response can take time. Do not configure a platform health check on `/generate`.

## Platform settings

For a container platform such as Render, create a **private/internal web service** from this repository with Dockerfile path `loelm/Dockerfile` and repository root as build context. Set `LOELM_API_KEY` to a secure random value and optionally set `LOELM_EXPERIMENT_LABEL=production-v2`. Keep `LOELM_CHECKPOINT_PATH` at its Docker default (`/app/checkpoints/loelm-en-v2.pt`) unless intentionally selecting another authorized checkpoint. Set the Node service's `AI_MODEL_URL` to the inference service's internal root URL, and set `AI_MODEL_API_KEY` to the exact same secret. Do not expose the inference service publicly unless the host requires it; API-key authentication remains mandatory.

### Render native Python service (not Docker)

If the Render service is configured with a Python runtime and a start command such as `uvicorn inference:app --host 0.0.0.0 --port $PORT`, the Docker `/app/...` path does not exist. When the repository root is `/opt/render/project/src` and the module is loaded from `loelm/inference.py`, set `LOELM_CHECKPOINT_PATH=/opt/render/project/src/loelm/checkpoints/loelm-en-v2.pt`. The build command must install `loelm/requirements-inference.txt` from the repository root (or `requirements-inference.txt` if Render's Root Directory is `loelm`); set the start command/module import consistently with that Root Directory. The checkpoint file must be included in the deployed Git commit. Never guess the filesystem path—confirm it from the Root Directory and deployment logs.

Set a platform health check to `/ready` if it supports readiness checks; `/health` and `/ready` do not require the key. `/ready` reports success only after model and tokenizer are loaded. Make sure the platform's startup timeout allows checkpoint loading. A CPU-only or memory-limited instance may start but be too slow or fail under concurrent requests; verify with the actual target plan rather than assuming deployment capacity.

## Verify before enabling chat traffic

1. Confirm the inference deployment reaches `/ready` successfully and reports the expected checkpoint SHA-256 and `production-v2` label.
2. Set the two matching service secrets and the root `AI_MODEL_URL` on the Node service, then restart/redeploy both services.
3. Run a private generation smoke test using `loelm/live_check.py` in an environment with its Python requirements installed and the same `AI_MODEL_URL` / `AI_MODEL_API_KEY`. Never print or paste secrets into logs or chat.
4. Send a chat request through the deployed Node service and inspect the LoeLM diagnostics if it fails. A green health check alone does not prove generation works.

The repository can prepare and test deployment configuration, but cannot provision the user's hosting resources, set secrets, or verify an external deployment from this checkout. The model remains a research prototype; deployment does not certify answer quality. Keep experimental checkpoints isolated and do not promote them through these steps.
