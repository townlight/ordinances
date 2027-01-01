# Linux server install (standalone Townlight Code)

This guide runs Townlight Code as a standalone Docker Compose service on one Linux server. It uses the repository's `docker-compose.yml`, which starts PostgreSQL (pgvector) and the Townlight Code API with the built web interface.

## What you need

- A Linux server with **Docker Engine** and the **Docker Compose v2** plugin (`docker compose version`). The commands in this guide are run as a user that can run `docker` (for example a member of the `docker` group, or with `sudo`).
- **`git`** to clone the repository, and **internet access during the build**: the image fetches the pinned `townlight/core` commit from GitHub and installs Python packages from PyPI, and Compose pulls `python:3.11-slim` and `pgvector/pgvector:pg17`.
- Disk space for the Docker images, the database volume, and the Agent Access volume.
- No GPU is needed. The default stack does not start an AI model.

Tested on Ubuntu 24.04 (WSL2) with Docker Engine 29.10.2. Other Linux distributions were not tested.

## Build and start

1. Clone the repository and enter its folder:

   ```bash
   git clone https://github.com/townlight/ordinances.git
   cd ordinances
   ```

2. (Optional) Copy the example environment file if you want to change defaults:

   ```bash
   cp docker.env.example .env
   ```

   The Compose defaults work without `.env`. Defaults are local-demo only: the synthetic Portland demo data is seeded when `TOWNLIGHT_CODE_DEMO_SEED=1`, and the database password is the local-demo value in `docker.env.example`. Do not reuse that password on a shared system.

3. Build the image and start the services:

   ```bash
   docker compose up -d --build
   ```

   The first build downloads the pinned Townlight Core source, builds it, and installs the package and its dependencies. The image build needs GitHub and PyPI access. The API container runs the database migrations (`alembic upgrade head`) before starting the web server.

4. Check that the services are healthy:

   ```bash
   docker compose ps
   curl http://127.0.0.1:8002/health
   ```

   `/health` returns JSON with `"status": "ok"`, `"service": "townlight_code"`, `"version"`, and `"townlight_core"`.

## Ports and proxy trust

- The API is published on **127.0.0.1:8002** on the host and listens on port 8000 inside the container.
- To use a different host port, set `TOWNLIGHT_CODE_PORT` in `.env` (or the environment) before starting, for example `TOWNLIGHT_CODE_PORT=18002`. The container port stays 8000.
- The compose default 8002 avoids the port 8000 used by a co-hosted Townlight Records stack.
- The published port is bound to host loopback (`127.0.0.1`) only. Other machines cannot reach it directly.
- The API container starts Uvicorn with `--proxy-headers --forwarded-allow-ips="${TOWNLIGHT_CODE_TRUSTED_PROXIES:-172.30.0.1}"`. The default `TOWNLIGHT_CODE_TRUSTED_PROXIES=172.30.0.1` is the bundled Compose bridge gateway (`TOWNLIGHT_CODE_DOCKER_GATEWAY`, default `172.30.0.1`; subnet `TOWNLIGHT_CODE_DOCKER_SUBNET`, default `172.30.0.0/24`). Uvicorn trusts `X-Forwarded-For` only from that gateway address.
- When a reverse proxy in front of the API sends `X-Forwarded-For`, each resident gets an independent public rate-limit bucket based on their forwarded client address. Direct host-only access without `X-Forwarded-For` appears as the gateway address and shares one public bucket.
- If you change `TOWNLIGHT_CODE_DOCKER_SUBNET` or `TOWNLIGHT_CODE_DOCKER_GATEWAY`, set `TOWNLIGHT_CODE_TRUSTED_PROXIES` to the new gateway address so forwarded client addresses are still trusted. If you change the network settings on an existing stack, recreate the containers with `docker compose down` (without `-v`) followed by `docker compose up -d --build`.
- Do not expose the published port beyond loopback without a reverse proxy that strips any client-supplied staff headers and adds its own.

## Public pages

With the stack running, open these on the server (or through an SSH tunnel) at `http://127.0.0.1:8002`:

- `/townlight_code` — public code home and search (synthetic demo content is seeded by default).
- `/townlight_code/search?q=13.40.020` — search results.
- `/townlight_code/sections/13.40.020` — section permalink.
- `/townlight_code/app` — the web application shell and assets. Static scripts and styles under `/townlight_code/app/assets/` are excluded from the public-agent OFF switch and rate limit: asset files stay available, but the public pages `/townlight_code` and `/townlight_code/app` return 403 when public agent access is off.

The API is under `/api/v1/townlight_code/`.

### Public-agent OFF switch and rate limit

- `TOWNLIGHT_CODE_PUBLIC_AGENTS_ENABLED` defaults to `true`. Turning it off (via `PUT /api/v1/agent/policy` with `{"public_agents_enabled": false}`, or the sidecar/env default) returns HTTP `403` with `{"error":{"code":"public_agents_disabled",...}}` on the shared public lookup pages and public JSON routes. This affects human visitors on those shared public lookup routes too, not only automated agents. `/health` and `/robots.txt` remain available, static asset files under `/townlight_code/app/assets/` stay available (the public lookup pages themselves return 403), and staff routes keep working.
- Public requests share one per-client sliding-window rate limit (`TOWNLIGHT_CODE_AGENT_RATE_LIMIT_PER_MINUTE`, default `60` per minute) across discovery (`/llms.txt`, `/api/v1/public/openapi.json`), public lookup pages, public JSON routes, and `GET /api/v1/townlight_code/sources`. Exceeding it returns HTTP `429` with a `Retry-After` header. `/health`, `/robots.txt`, and static assets under `/townlight_code/app/assets/` are excluded.

## Staff access

Staff pages and staff API routes do not have a browser login in this module. They trust staff headers (`X-Townlight-Code-Role` and `X-Townlight-Code-Actor`) **only** when the request comes from an address in `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS`. The compose default is `127.0.0.1/32,::1/128`, meaning loopback inside the API container.

- Requests from the host with forged staff headers are rejected with HTTP 403, because the Docker port mapping does not arrive from the container's loopback address.
- Forwarded staff header requests that claim a loopback client address are rejected with HTTP 403: when `X-Forwarded-For` is present and the effective client address is loopback (`127.0.0.1`, `::1`, or an IPv4-mapped loopback address), the staff trusted-header check refuses the request. This stops a client from spoofing `X-Forwarded-For: 127.0.0.1` through the trusted Docker gateway to satisfy the default loopback staff CIDR.
- With the default settings, the staff workspace can be reached only from inside the API container, for example:

  ```bash
  docker compose exec -T api curl -fsS \
    -H "X-Townlight-Code-Role: staff" \
    -H "X-Townlight-Code-Actor: clerk@portland.example.gov" \
    http://127.0.0.1:8000/staff/code
  ```

- To expose staff pages to staff PCs, put a reverse proxy in front of the API that strips any client-supplied `X-Townlight-Code-*` headers and adds its own, and list the real client address in `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS`. A forwarded request whose effective client address is loopback is always rejected by the guard above. Alternatively, use a Townlight Core suite-session bearer token (`Authorization: Bearer ...`), which does not depend on trusted proxy headers. That proxy setup is not included or verified in this repository.
- **Upgrade note for existing installs:** if you previously listed the reverse proxy's own address in `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS`, change it to the real client address(es) behind the proxy. When the proxy sends `X-Forwarded-For`, the effective client address is the forwarded client address, not the proxy address; listing only the proxy address returns 403 for forwarded staff requests, and a forwarded loopback address is always rejected.

The same trust rule applies to the TownlightMeetings ordinance handoff intake routes. Setting `TOWNLIGHT_CODE_INTAKE_SECRET` lets TownlightMeetings authorize with the matching `X-Townlight-Code-Intake-Secret` header or bearer token; when it is empty (the default), those routes fall back to the trusted-proxy staff check.

## Agent-Ready discovery and operator controls

On unreleased `main` (pinned to Townlight Core 1.3.0.dev7), Townlight Code implements the ForkCommons Agent-Ready Standard v1.0:

- Discovery: `GET /robots.txt` (with `Content-Signal` matching the active policy), `GET /llms.txt`, and `GET /api/v1/public/openapi.json` (public GET routes only, security schemes stripped).
- Operator controls (authenticated human staff session only): `GET/PUT /api/v1/agent/policy`, `GET/POST /api/v1/agent/tokens`, `DELETE /api/v1/agent/tokens/{id}`, and `GET /api/v1/agent/audit`. These are API-only on unreleased `main`; a dedicated Agent Access UI panel or CLI is pending.
- Delegated agents (default off): scoped `tl_agent_...` Bearer tokens call `POST /api/v1/agent/mcp` (JSON-RPC 2.0) with `code_health` and `code_public_sources`.
- `/openapi.json`, `/docs`, and `/redoc` are API documentation pages; delegated agent Bearer tokens are blocked on them. They are not staff sign-in pages.

Default policy environment variables (passed through `docker-compose.yml`):

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `TOWNLIGHT_CODE_PUBLIC_AGENTS_ENABLED` | `true` | Public live-agent read access (`ai-input`); OFF also returns 403 on shared public lookup pages for human visitors |
| `TOWNLIGHT_CODE_AI_TRAINING_ALLOWED` | `false` | AI model training crawlers (`ai-train`) |
| `TOWNLIGHT_CODE_DELEGATED_AGENTS_ENABLED` | `false` | Delegated `tl_agent_...` Bearer tokens and MCP |
| `TOWNLIGHT_CODE_AGENT_RATE_LIMIT_PER_MINUTE` | `60` | Shared public per-client rate limit (`1..=600`) |
| `TOWNLIGHT_CODE_AGENT_ACCESS_PATH` | `/data/agent-access/townlight-code.json` | Agent Access sidecar path inside the container |
| `TOWNLIGHT_CODE_TRUSTED_PROXIES` | `172.30.0.1` | Immediate peer address(es) trusted for `X-Forwarded-For` (Docker bridge gateway) |

The Agent Access sidecar file at `TOWNLIGHT_CODE_AGENT_ACCESS_PATH` is the source of truth once it exists: the environment variables supply defaults only while the sidecar file is absent. After the first policy change (or token mint), the sidecar wins over the environment. A corrupt sidecar is quarantined and fails closed. See `docs/AGENT-API.md` for the full endpoint, policy, MCP, and human-only gate reference.

## Data and backup

- PostgreSQL data lives in the PostgreSQL container and the named Docker volume `townlight_code-postgres-data` (the volume name is prefixed with the Compose project name, which defaults to the folder name `ordinances`, so `ordinances_townlight_code-postgres-data`). It survives restarts, rebuilds and updates. `docker compose down -v` deletes it.
- The Agent Access policy, delegated tokens, and audit log live in a sidecar JSON file at `/data/agent-access/townlight-code.json` inside the API container, persisted in the named Docker volume `townlight_code-agent-access` (prefixed as `ordinances_townlight_code-agent-access` by default). It survives restarts, rebuilds and updates; without this volume an update would reset the OFF switch and lose minted tokens. `docker compose down -v` deletes it too.
- The database runs inside the `postgres` service, user `townlight_code`, database `townlight_code` (unless changed in `.env`).
- If you copied and changed `.env`, back it up too.

Back up the database with a compressed SQL dump:

```bash
cd ~/ordinances
docker compose exec -T postgres pg_dump -U townlight_code townlight_code | gzip > backup_$(date +%Y%m%d).sql.gz
```

Back up the Agent Access volume (confirm the exact volume name with `docker volume ls | grep townlight_code-agent-access`):

```bash
cd ~/ordinances
docker run --rm \
  -v ordinances_townlight_code-agent-access:/data \
  -v "$PWD":/backup \
  alpine tar czf /backup/agent-access_$(date +%Y%m%d).tar.gz -C /data .
```

To restore a database dump into the running database:

```bash
gunzip -c backup_YYYYMMDD.sql.gz | docker compose exec -T postgres psql -U townlight_code townlight_code
```

To restore the Agent Access volume:

```bash
cd ~/ordinances
docker run --rm \
  -v ordinances_townlight_code-agent-access:/data \
  -v "$PWD":/backup \
  alpine sh -c 'rm -rf /data/* && tar xzf /backup/agent-access_YYYYMMDD.tar.gz -C /data'
docker compose restart api
```

There is no automatic backup schedule or backup script configured by this install; run the dumps on a schedule yourself.

## Updating

There is no automatic updater. To update to newer files:

1. Back up the database and the Agent Access volume first (see above).
2. Pull the latest files and rebuild/restart:

   ```bash
   cd ~/ordinances
   git pull
   docker compose up -d --build
   ```

   The database migrations run when the API container starts. Both named volumes (`townlight_code-postgres-data` and `townlight_code-agent-access`) are kept, so the database and the Agent Access policy, tokens, and audit log survive the rebuild. The Townlight Core commit is pinned in `config/core-source.json` and built into the image during `--build`.
3. If the Compose network settings changed (for example a new subnet or gateway), recreate the containers once without deleting volumes:

   ```bash
   docker compose down
   docker compose up -d --build
   ```

   Do not add `-v` to `docker compose down` unless you intend to delete both volumes. Keep `TOWNLIGHT_CODE_TRUSTED_PROXIES` equal to the Compose gateway so forwarded client addresses remain trusted.

## Stopping, starting, and checking

Run these from the repository folder:

```bash
cd ~/ordinances
docker compose ps          # list services and health
docker compose logs api    # API log (add -f to follow)
docker compose stop        # stop everything (data is kept)
docker compose up -d       # start everything again (no rebuild)
docker compose down        # stop and remove containers (data volumes are kept)
```

Do not add `-v` to `docker compose down` unless you intend to delete the database and Agent Access volumes.

Every service in `docker-compose.yml` sets `restart: unless-stopped`, and Docker is enabled at boot, so after a server reboot the services start again by themselves. You do not need to run anything after a reboot.

## Troubleshooting

- **Build fails while installing Townlight Core or Python packages** — the build must reach GitHub (`github.com/townlight/core`) and PyPI. Check the build output with `docker compose build` and confirm the server's network/proxy settings.
- **`Bind for 127.0.0.1:8002 failed: port is already allocated`** — another process uses the port. Set a different `TOWNLIGHT_CODE_PORT` in `.env` and run `docker compose up -d` again.
- **Docker Compose fails with a network pool overlap (`Pool overlaps with other one on this address space`)** — the stack uses subnet `172.30.0.0/24` and gateway `172.30.0.1` by default. If another Docker network or route on the server already uses that range, set `TOWNLIGHT_CODE_DOCKER_SUBNET`, `TOWNLIGHT_CODE_DOCKER_GATEWAY`, and `TOWNLIGHT_CODE_TRUSTED_PROXIES` together to matching values in `.env` (for example `172.31.0.0/24`, `172.31.0.1`, and `172.31.0.1`), then run `docker compose up -d --build`.
- **API is not healthy** — check `docker compose ps` and `docker compose logs api`. The API runs migrations before starting; wait for the healthcheck to pass. To re-run migrations/start by hand:
  `docker compose restart api`.
- **Staff request returns HTTP 403** — the request did not arrive from a trusted proxy address, the proxy did not send `X-Townlight-Code-Role` and `X-Townlight-Code-Actor`, or a forwarded request claimed a loopback client address (`X-Forwarded-For` present while the effective client is loopback). Check `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS`, make the proxy strip client-supplied staff headers and list the real client address, or use a suite-session bearer token. See "Staff access".
- **Public lookup or API returns HTTP 429** — the shared per-client public rate limit was exceeded. Behind a reverse proxy, make sure it sends `X-Forwarded-For` and that `TOWNLIGHT_CODE_TRUSTED_PROXIES` matches the Compose gateway so each resident has an independent bucket. Static assets under `/townlight_code/app/assets/`, `/health`, and `/robots.txt` are excluded from the limit.
- **Public lookup returns HTTP 403 `public_agents_disabled`** — the public-agent OFF switch is off. Turn it back on with `PUT /api/v1/agent/policy` (`{"public_agents_enabled": true}`) or by fixing the sidecar/env default. This switch also blocks shared public lookup pages for human visitors; `/health`, `/robots.txt`, static assets, and staff routes remain available.
- **`TOWNLIGHT_CODE_*` policy environment changes do not take effect** — the Agent Access sidecar file already exists and wins over environment defaults once created. Update policy with `PUT /api/v1/agent/policy` instead (removing the sidecar resets policy and invalidates minted tokens).
- **Cannot reach port 8002 from another PC** — expected: the port is bound to `127.0.0.1`. Use a local SSH tunnel or put a reverse proxy in front; a direct firewall rule will not reach a loopback-bound port.
