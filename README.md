# CodeGateSeek

CodeGateSeek is the experimental AI service for the CodeGate platform. It exposes an OpenAI-compatible chat API and a small browser console for testing.

> Important: this repository contains the service and integration layer, not a foundation model trained from scratch. The first release routes requests to a configurable hosted model. The default model ID is configurable and can be changed without editing source code.

## Features

- FastAPI backend with `POST /v1/chat/completions`.
- OpenAI-style `GET /v1/models`.
- Browser-based test console at `/`.
- Health endpoint at `/health`.
- Server-side provider credentials; secrets are never placed in browser code.
- Request-size limits, output-token limits, timeouts, and API-key protection.
- Hugging Face Inference Providers as the initial model adapter.

## Run locally

Python 3.11+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `HF_TOKEN` and `CODEGATESEEK_API_KEY` in your local environment or deployment secret manager. Then run:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

For local development, API-key enforcement is relaxed when `CODEGATESEEK_API_KEY` is empty. In production (`APP_ENV=production`), inference endpoints fail closed until the service API key is configured.

## Deploy on Render

1. Import this repository into Render.
2. Use the included `render.yaml` Blueprint.
3. Add `HF_TOKEN` as a secret environment variable.
4. Set a long, unique `CODEGATESEEK_API_KEY` as a secret environment variable.
5. Deploy and check `/health`.

Never commit real API keys to GitHub or put them in the browser.

## API usage

```bash
curl https://YOUR-SERVICE.onrender.com/v1/chat/completions \
  -H "Authorization: Bearer YOUR_CODEGATESEEK_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "codegateseek",
    "messages": [
      {"role": "user", "content": "Explain what a Python function is."}
    ],
    "temperature": 0.6,
    "max_tokens": 700,
    "stream": false
  }'
```

The service returns an OpenAI-compatible chat-completion response. CodeGate can connect to it using base URL `https://YOUR-SERVICE.onrender.com/v1`, model name `codegateseek`, and the service API key.

## Configuration

| Variable | Purpose |
|---|---|
| `HF_TOKEN` | Secret credential for Hugging Face Inference Providers |
| `HF_MODEL_ID` | Upstream model identifier |
| `HF_API_URL` | OpenAI-compatible upstream endpoint |
| `CODEGATESEEK_MODEL_NAME` | Public model name exposed to CodeGate |
| `CODEGATESEEK_API_KEY` | Private key required by this service |
| `APP_ENV` | Set to `production` on deployment |
| `MAX_MESSAGE_CHARS` | Maximum combined message length |
| `MAX_OUTPUT_TOKENS` | Hard cap for generated output |
| `REQUEST_TIMEOUT_SECONDS` | Upstream request timeout |

## Current limitations

- Streaming responses are not included in this first release.
- The model weights are hosted by an inference provider; they are not stored or trained in this repository.
- Provider access, model availability, rate limits, and billing depend on the provider account.
- This is an experimental service. Add usage quotas, monitoring, and abuse protection before opening it to the public.

## Roadmap

1. Connect the service to CodeGate's custom-assistant flow.
2. Add streaming and conversation persistence.
3. Add provider/model selection and safe per-user quotas.
4. Build a repeatable coding, reasoning, and instruction-following benchmark suite.
5. Evaluate whether fine-tuning or self-hosting an open-weight model is practical.

## License

This project is provided for experimentation. Add a license before redistributing it publicly.
