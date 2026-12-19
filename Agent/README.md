# Sushi Agent

Sushi uses two models:

- **Groq** generates the assistant's main replies and is required by both local
  setup options.
- **Ollama** runs the lightweight `qwen3:0.6b` message classifier. The Agent
  falls back to its Groq flow if Ollama is unavailable, but the classifier will
  not be active until Ollama is reachable.

The Agent also needs a running Spree Store API and a storefront URL for
authenticated wishlist requests. From the project root, start Spree with
`npx spree dev --no-open`; the storefront can be started separately from
`apps/storefront`.

## Native setup

Requirements: Python 3.11, [Ollama](https://ollama.com/download), and a running
Spree API.

1. Copy `.env.example` to `.env` only if you do not already have a local `.env`,
   then fill in the Groq API key, Spree publishable key, and internal secret.
   The internal secret must match `SUSHI_INTERNAL_API_SECRET` in
   `apps/storefront/.env.local`.

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

2. Start Ollama and download the classifier model:

   ```powershell
   ollama pull qwen3:0.6b
   ```

3. Install and start the Agent from the `Agent` directory:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-prod.txt
   .\.venv\Scripts\python.exe -m app.sushi_server
   ```

The Agent listens at `http://localhost:8000`; its health check is
`http://localhost:8000/health`. Set `SUSHI_AGENT_URL=http://localhost:8000` in
`apps/storefront/.env.local`.

On macOS/Linux, create the environment with
`python3.11 -m venv .venv`, install with
`./.venv/bin/pip install -r requirements-prod.txt`, and run with
`./.venv/bin/python -m app.sushi_server`.
Create `.env` there with `test -f .env || cp .env.example .env` before
starting the Agent.

## Docker setup

Docker Compose here runs only the Agent and Ollama; start Spree through the
Spree CLI as described above. Docker Desktop is recommended on Windows/macOS.

1. From the `Agent` directory, create `.env` from `.env.example` if needed and
   fill in the same required values as the native setup.

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

2. Start Ollama, download its model into the persistent Compose volume, then
   build and start the Agent:

   ```sh
   docker compose up -d ollama
   docker compose exec ollama ollama pull qwen3:0.6b
   docker compose up -d --build sushi-agent
   ```

3. Set `SUSHI_AGENT_URL=http://localhost:8000` in
   `apps/storefront/.env.local`, using the same internal secret as `Agent/.env`.

Compose connects the Agent container to Ollama over a private Docker network
and to Spree/storefront on the host. It binds the Agent only to
`127.0.0.1:8000`; it does not publish Ollama's unauthenticated API port. The
Ollama model persists in the `ollama_data` volume. Use
`docker compose logs -f sushi-agent` to inspect startup and
`docker compose down` to stop the local Agent services.

## Hosted Agent

An Agent running on Render or another remote host cannot reach Ollama at
`localhost` on your laptop. Set `OLLAMA_BASE_URL` to an Ollama endpoint
reachable from the Agent host (prefer a private network). Do not expose an
unauthenticated Ollama server directly to the public internet. If no hosted
Ollama endpoint is configured, the Agent falls back to its Groq flow.

Never commit `.env` files, API keys, publishable keys, or the shared internal
secret. The checked-in `.env.example` files contain placeholders only.
