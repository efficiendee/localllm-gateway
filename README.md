# LocalLLM Gateway

OpenAI-compatible API gateway for local LLMs via [Ollama](https://ollama.com), with API-key authentication, role-based access, rate limiting, and request logging.

## Features

- **OpenAI-compatible API** — drop-in replacement for `/v1/chat/completions` and `/v1/models`
- **Streaming** — full SSE streaming support (`stream: true`)
- **API-Key Auth** — SHA-256 hashed keys, Bearer token authentication (`lgw-` prefix)
- **Role-based Access** — Admin and User roles with scoped endpoints
- **Rate Limiting** — configurable per-key request limits
- **Key Expiry & Revocation** — optional expiration dates and instant revocation
- **Request Logging** — full audit trail (who, when, what model, token counts)
- **Docker-ready** — single `docker-compose up` to run everything

## Prerequisites

### jq (recommended)

`jq` is used in the examples below to format JSON output. It's optional but highly recommended.

**Linux (Debian/Ubuntu):**
```bash
sudo apt-get install -y jq
```

**Linux (Fedora/RHEL):**
```bash
sudo dnf install -y jq
```

**Windows (via Chocolatey):**
```powershell
choco install jq
```

**Windows (via Scoop):**
```powershell
scoop install jq
```

**Alternative without jq:** Replace `| jq` with `| python3 -m json.tool` in the commands below.

## Quickstart

```bash
# Clone
git clone https://github.com/efficiendee/localllm-gateway.git
cd localllm-gateway

# Configure
cp .env.example .env

# Start
docker-compose up -d

# Wait for the gateway to be ready
curl -s http://localhost:8000/health
# → {"status": "ok"}

# Create your first admin key
curl -s -X POST http://localhost:8000/setup/admin-key | jq
# → { "key": "lgw-abc123...", "message": "Admin key created..." }
# ⚠️  Save this key! It's only shown once.

# Pull a model
curl -s -X POST http://localhost:8000/admin/models/pull \
  -H "Authorization: Bearer lgw-YOUR_ADMIN_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "llama3.1:8b"}'

# Create a user key
curl -s -X POST http://localhost:8000/admin/keys \
  -H "Authorization: Bearer lgw-YOUR_ADMIN_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "my-app", "role": "user"}' | jq

# Chat!
curl -s http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer lgw-YOUR_USER_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "llama3.1:8b",
    "messages": [{"role": "user", "content": "Hello!"}]
  }' | jq
```

## API Reference

### User Endpoints

Accessible with any valid API key (user or admin).

#### POST /v1/chat/completions

OpenAI-compatible chat completions. Supports streaming.

```json
{
  "model": "llama3.1:8b",
  "messages": [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "What is the capital of France?"}
  ],
  "temperature": 0.7,
  "max_tokens": 512,
  "stream": false
}
```

**Response:**

```json
{
  "id": "chatcmpl-abc123",
  "object": "chat.completion",
  "created": 1700000000,
  "model": "llama3.1:8b",
  "choices": [{
    "index": 0,
    "message": {"role": "assistant", "content": "The capital of France is Paris."},
    "finish_reason": "stop"
  }],
  "usage": {"prompt_tokens": 24, "completion_tokens": 8, "total_tokens": 32}
}
```

**Streaming** (`"stream": true`): Returns SSE events:

```
data: {"id":"chatcmpl-abc123","object":"chat.completion.chunk","created":1700000000,"model":"llama3.1:8b","choices":[{"index":0,"delta":{"role":"assistant"},"finish_reason":null}]}

data: {"id":"chatcmpl-abc123","object":"chat.completion.chunk","created":1700000000,"model":"llama3.1:8b","choices":[{"index":0,"delta":{"content":"The"},"finish_reason":null}]}

data: {"id":"chatcmpl-abc123","object":"chat.completion.chunk","created":1700000000,"model":"llama3.1:8b","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]
```

#### GET /v1/models

List available models.

```json
{
  "object": "list",
  "data": [
    {"id": "llama3.1:8b", "object": "model", "created": 0, "owned_by": "ollama"}
  ]
}
```

### Admin Endpoints

Require an admin API key.

#### POST /admin/keys

Create a new API key.

```json
// Request
{"name": "my-app", "role": "user", "rate_limit": 30, "expires_at": "2025-12-31T23:59:59"}

// Response (201)
{
  "key": "lgw-abc123...",
  "info": {
    "id": 2, "key_prefix": "lgw-abc1", "name": "my-app", "role": "user",
    "rate_limit": 30, "expires_at": "2025-12-31T23:59:59", "revoked": false,
    "created_at": "2025-01-15T10:30:00"
  }
}
```

#### GET /admin/keys

List all API keys (hashes are never exposed).

#### DELETE /admin/keys/{id}

Revoke a key (immediate, returns 204).

#### POST /admin/models/pull

Pull a model from the Ollama registry. Returns streaming NDJSON progress.

```json
{"name": "llama3.1:8b"}
```

#### DELETE /admin/models/{name}

Delete a model from Ollama (returns 204).

#### GET /admin/logs

Query request logs. Parameters: `limit` (1-1000), `offset`, `key_id`.

```json
[
  {
    "id": 1, "key_id": 2, "key_name": "my-app", "method": "POST",
    "path": "/v1/chat/completions", "status_code": 200, "model": "llama3.1:8b",
    "tokens_in": 24, "tokens_out": 8, "duration_ms": 1234.56,
    "created_at": "2025-01-15T10:30:00"
  }
]
```

### Setup Endpoint

#### POST /setup/admin-key

Creates the initial admin key. **Only works when no keys exist in the database.** No authentication required.

## Configuration

All settings via environment variables (`.env` file):

| Variable | Default | Description |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://ollama:11434` | Ollama API URL |
| `GATEWAY_HOST` | `0.0.0.0` | Listen address |
| `GATEWAY_PORT` | `8000` | Listen port |
| `DATABASE_PATH` | `/app/data/gateway.db` | SQLite database path |
| `RATE_LIMIT_RPM` | `60` | Default rate limit (req/min) |
| `CORS_ORIGINS` | `*` | Allowed CORS origins (comma-separated) |
| `MAX_REQUEST_SIZE` | `1048576` | Max request body in bytes |
| `LOG_RETENTION_DAYS` | `30` | Log retention (0 = forever) |

## OpenClaw Integration

Use LocalLLM Gateway as a custom OpenAI-compatible provider in [OpenClaw](https://openclaw.com):

Add to your OpenClaw auth config (`~/.openclaw/auth.json` or via the UI):

```json
{
  "profiles": {
    "localllm": {
      "provider": "openai",
      "mode": "token",
      "apiKey": "lgw-YOUR_KEY_HERE",
      "baseUrl": "http://localhost:8000/v1"
    }
  }
}
```

Then use models from your local Ollama instance in OpenClaw:

```
/model localllm/llama3.1:8b
```

All requests are authenticated, rate-limited, and logged through the gateway.

## Security Notes

- API keys are **SHA-256 hashed** in the database — raw keys are never stored
- The bootstrap endpoint (`/setup/admin-key`) is automatically disabled once any key exists
- Use key expiration dates for temporary access
- Revoked keys are rejected immediately
- All requests are logged with key ID, model, token counts, and timing
- Set `CORS_ORIGINS` to specific origins in production (not `*`)
- Consider placing behind a reverse proxy (nginx/Caddy) with TLS for production use
- The `/health` endpoint is unauthenticated for monitoring purposes

## Local Development (without Docker)

If you want to run or develop the gateway without Docker, always use a **Python virtual environment** to avoid polluting your system packages.

### Linux / macOS

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the gateway
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# When done — deactivate the virtual environment
deactivate

# To remove the venv completely when no longer needed
rm -rf venv/
```

### Windows

```powershell
# Create virtual environment
python -m venv venv

# Activate it
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the gateway
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# When done — deactivate the virtual environment
deactivate

# To remove the venv completely when no longer needed
Remove-Item -Recurse -Force venv\
```

> ⚠️ **Important:** Never install Python packages directly on your system. Always use a virtual environment (`venv`). This keeps your system clean and allows easy cleanup by simply deleting the `venv/` folder.

> 💡 **Note:** For local development, you need Ollama running separately. Set `OLLAMA_BASE_URL=http://localhost:11434` in your `.env` file.

## License

MIT
