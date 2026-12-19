# my-store

A [Spree Commerce](https://spreecommerce.org) project.

## Getting Started

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) installed and running

### Start the Spree API

```bash
cd my-store
npx spree dev
```

The first run completes setup automatically — it pulls the latest Spree image,
seeds the database, and configures API keys.

Wait for the services to be healthy, then open:

- **Admin Dashboard:** http://localhost:5173 — started automatically by `spree dev`
  - The first run opens a setup link where you create the admin account
- **Seller Panel (marketplace):** http://localhost:5174 — run it with `cd apps/seller-dashboard && npm run dev`
- **Store API:** http://localhost:3000/api/v3/store

### Start the storefront

Dependencies are already installed during setup — just start it:

```bash
cd apps/storefront
npm run dev
```

Open http://localhost:3001

### Start Sushi Agent

The Agent uses Groq for its main responses and local Ollama (`qwen3:0.6b`) for
message classification. See [Agent/README.md](Agent/README.md) for native and
Docker setup, including how to connect to the local Spree and storefront
services.

### The Admin Dashboard

`apps/dashboard/` is your admin — a customizable React SPA (plugins, your
own pages, table tweaks) with live reload. `spree dev` starts it
automatically alongside the API; to run it on its own:

```bash
cd apps/dashboard
npm run dev
```

Open http://localhost:5173 and sign in with the admin email and
password you chose during the first run.

When you deploy, the production image builds your dashboard and serves it at
`/dashboard` on the same origin as the API (`npx spree build --production`).

To learn how to add pages, tweak tables, or build plugins, see the
[Admin Dashboard docs](https://spreecommerce.org/docs/developer/dashboard/overview).

## Customizing the Spree API

The `server/` directory is the Spree API — a full Rails application serving the Store and Admin APIs (plus background jobs and transactional emails) that your storefront and dashboard talk to. By default, the project runs it from a prebuilt Docker image. To switch to building from your local copy:

```bash
npx spree eject
```

This rebuilds the Docker image from `server/` and restarts services. You can then:

- **Customize the API** by editing the files in `server/`
- **Add extensions** with `spree add <extension>`
- **Add new resources** with `spree generate model <name> <attributes>`

## Spree CLI

This project uses [`@spree/cli`](https://spreecommerce.org/docs/developer/cli/quickstart) to manage the Spree API.

### Services

| Command | Description |
|---------|-------------|
| `spree dev` | Run the app in the foreground — streams logs, Ctrl+C stops it. First run completes setup automatically |
| `spree stop` | Stop the API services |
| `spree upgrade` | Upgrade Spree — the server, database and `@spree/*` packages |
| `spree eject` | Switch from prebuilt image to building from `server/` |
| `spree build --production` | Build the production image — includes `apps/dashboard` when present |
| `spree logs` | View web server logs |
| `spree logs worker` | View background jobs logs |
| `spree console` | Open an interactive backend console |

### Data

| Command | Description |
|---------|-------------|
| `spree migrate` | Install pending Spree migrations, then run them along with your own |
| `spree seed` | Seed the database |
| `spree sample-data` | Load sample products, categories, images |

### Users & API Keys

| Command | Description |
|---------|-------------|
| `spree user create` | Create an admin user |
| `spree api-key create` | Create a publishable or secret API key |
| `spree api-key list` | List all API keys |
| `spree api-key revoke <id>` | Revoke an API key (ID from `api-key list`) |

### Generators

| Command | Description |
|---------|-------------|
| `spree generate model Brand name:string slug:string:uniq` | Generate a new database model |
| `spree generate api_resource Brand name:string slug:string:uniq` | Generate a new Spree API resource |
| `spree generate subscriber OmsOrderSync order.placed` | Generate a new event subscriber |
| `spree generate migration AddPositionToSpreeBrands position:integer` | Generate a new database migration |

### Admin API

Project setup mints a read-only secret key into `.spree/credentials.json` (gitignored), so the Admin API client works out of the box. If you skipped the setup step, `spree api` mints the key on first use instead:

```bash
npx spree api get products
npx spree api get "orders?q[status_eq]=complete"
npx spree api endpoints          # list endpoints + required scopes
npx spree api status             # show resolved credentials + server reachability
```

The pre-configured key is read-only. To write, create a scoped secret key and pass it via `SPREE_API_KEY`:

```bash
npx spree api-key create --scopes write_products
SPREE_API_KEY=sk_... npx spree api post products --data '{"name":"New product","prices":[{"currency":"USD","amount":"29.99"}]}'
```

| Command | Description |
|---------|-------------|
| `spree api get/post/patch/delete <path>` | Call the Admin API directly |
| `spree api endpoints` | List Admin API endpoints with required scopes |
| `spree auth login --profile <name>` | Save named credentials for a remote store |

> **Running `spree` directly.** The commands above use `npx` because `@spree/cli` is a local project dependency. You can also run any of the package scripts (e.g. `npm run api -- get products`), or install the CLI globally for a bare `spree` command:
>
> ```bash
> npm install -g @spree/cli
> spree api get products
> ```

## Learn More

- [Spree Documentation](https://spreecommerce.org/docs)
- [Spree Discord](https://discord.spreecommerce.org)
- [Store API Reference](https://spreecommerce.org/docs/api-reference/store-api/introduction)
- [Admin API Reference](https://spreecommerce.org/docs/api-reference/admin-api/introduction)
- [CLI Reference](https://spreecommerce.org/docs/developer/cli/quickstart)

## Free hosted demo

The Render Blueprint is a starting point for the Spree API and Sushi Agent;
deploy `apps/storefront/` as a separate Vercel project. This is a public
student demo, not a production-grade setup. Render Free provides 512 MB RAM,
while the Spree image notes it needs about 1 GB, so the API may be killed for
memory. Render's free web services also sleep after 15 minutes of inactivity,
share 750 instance-hours per month, and are explicitly not recommended for
production. Use a Neon free Postgres database for Spree data instead of Render
Postgres, which expires after 30 days.

1. Push this project to a GitHub repository and create a free Neon Postgres
   project. Add its connection string as `DATABASE_URL` when creating the
   Render Blueprint.
2. Deploy the Blueprint from the repository. Set the Agent's `GROQ_API_KEY`,
   `SPREE_API_URL`, `SPREE_PUBLISHABLE_KEY`, and `STOREFRONT_API_URL` values
   in Render. Ollama is optional: the Blueprint defaults it to loopback, so
   the Agent uses its Groq fallback. To enable Ollama, override
   `OLLAMA_BASE_URL` with an endpoint reachable from Render; `localhost` on
   Render is not your laptop. The Blueprint generates
   `SUSHI_INTERNAL_API_SECRET`; copy that value from Render into the Vercel
   project.
3. In Vercel, set the project root to `apps/storefront` and add:
   `SPREE_API_URL`, `SPREE_PUBLISHABLE_KEY`, `SUSHI_AGENT_URL`, and
   `SUSHI_INTERNAL_API_SECRET`. Set the internal secret to exactly the same
   value used by the Agent. Keep it server-side; never add a `NEXT_PUBLIC_`
   prefix.
4. Create a Spree publishable key after the API is up, then use it in both
   services. Set each public service URL to its HTTPS URL before opening the
   storefront.

Never commit `.env` files, API keys, or the internal secret. Free tiers may
sleep, rate-limit AI requests, or change their quotas; this setup has no uptime
guarantee or production support. A reliable production deployment for the full
Spree stack cannot be promised at zero cost.
- [Spree GitHub](https://github.com/spree/spree)
