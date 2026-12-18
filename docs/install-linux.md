# Linux server install (standalone Townlight Code)

This guide runs Townlight Code as a standalone Docker Compose service on one Linux server. It uses the repository's `docker-compose.yml`, which starts PostgreSQL (pgvector) and the Townlight Code API with the built web interface.

## What you need

- A Linux server with **Docker Engine** and the **Docker Compose v2** plugin (`docker compose version`). The commands in this guide are run as a user that can run `docker` (for example a member of the `docker` group, or with `sudo`).
- **`git`** to clone the repository, and **internet access during the build**: the image fetches the pinned `townlight/core` commit from GitHub and installs Python packages from PyPI, and Compose pulls `python:3.11-slim` and `pgvector/pgvector:pg17`.
- Disk space for the Docker images and the database volume.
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

## Ports

- The API is published on **127.0.0.1:8002** on the host and listens on port 8000 inside the container.
- To use a different host port, set `TOWNLIGHT_CODE_PORT` in `.env` (or the environment) before starting, for example `TOWNLIGHT_CODE_PORT=18002`. The container port stays 8000.
- The compose default 8002 avoids the port 8000 used by a co-hosted Townlight Records stack.
- The published port is bound to host loopback (`127.0.0.1`) only. Other machines cannot reach it directly.

## Public pages

With the stack running, open these on the server (or through an SSH tunnel) at `http://127.0.0.1:8002`:

- `/townlight_code` — public code home and search (synthetic demo content is seeded by default).
- `/townlight_code/search?q=13.40.020` — search results.
- `/townlight_code/sections/13.40.020` — section permalink.
- `/townlight_code/app` — the web application shell and assets.

The API is under `/api/v1/townlight_code/`.

## Staff access

Staff pages and staff API routes do not have a browser login in this module. They trust staff headers (`X-Townlight-Code-Role` and `X-Townlight-Code-Actor`) **only** when the request comes from an address in `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS`. The compose default is `127.0.0.1/32,::1/128`, meaning loopback inside the API container.

- Requests from the host with forged staff headers are rejected with HTTP 403, because the Docker port mapping does not arrive from the container's loopback address.
- With the default settings, the staff workspace can be reached only from inside the API container, for example:

  ```bash
  docker compose exec -T api curl -fsS \
    -H "X-Townlight-Code-Role: staff" \
    -H "X-Townlight-Code-Actor: clerk@portland.example.gov" \
    http://127.0.0.1:8000/staff/code
  ```

- To expose staff pages to staff PCs, put a reverse proxy in front of the API that strips any client-supplied `X-Townlight-Code-*` headers and adds its own, and list the proxy's address in `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS`. That proxy setup is not included or verified in this repository.

The same trust rule applies to the TownlightMeetings ordinance handoff intake routes. Setting `TOWNLIGHT_CODE_INTAKE_SECRET` lets TownlightMeetings authorize with the matching `X-Townlight-Code-Intake-Secret` header or bearer token; when it is empty (the default), those routes fall back to the trusted-proxy staff check.

## Data and backup

- All application data lives in the PostgreSQL container and the named Docker volume `townlight_code-postgres-data` (the volume name is prefixed with the Compose project name, which defaults to the folder name `ordinances`, so `ordinances_townlight_code-postgres-data`). It survives restarts, rebuilds and updates. `docker compose down -v` deletes it.
- The database runs inside the `postgres` service, user `townlight_code`, database `townlight_code` (unless changed in `.env`).
- If you copied and changed `.env`, back it up too.

Back up the database with a compressed SQL dump:

```bash
cd ~/ordinances
docker compose exec -T postgres pg_dump -U townlight_code townlight_code | gzip > backup_$(date +%Y%m%d).sql.gz
```

To restore a dump into the running database:

```bash
gunzip -c backup_YYYYMMDD.sql.gz | docker compose exec -T postgres psql -U townlight_code townlight_code
```

There is no automatic backup schedule or backup script configured by this install; run the dump on a schedule yourself.

## Updating

There is no automatic updater. To update to newer files:

1. Back up first (see above).
2. Pull the latest files and rebuild/restart:

   ```bash
   cd ~/ordinances
   git pull
   docker compose up -d --build
   ```

   The database migrations run when the API container starts. The database volume is kept. The Townlight Core commit is pinned in `config/core-source.json` and built into the image during `--build`.

## Stopping, starting, and checking

Run these from the repository folder:

```bash
cd ~/ordinances
docker compose ps          # list services and health
docker compose logs api    # API log (add -f to follow)
docker compose stop        # stop everything (data is kept)
docker compose up -d       # start everything again (no rebuild)
docker compose down        # stop and remove containers (data volume is kept)
```

Do not add `-v` to `docker compose down` unless you intend to delete the database volume.

Every service in `docker-compose.yml` sets `restart: unless-stopped`, and Docker is enabled at boot, so after a server reboot the services start again by themselves. You do not need to run anything after a reboot.

## Troubleshooting

- **Build fails while installing Townlight Core or Python packages** — the build must reach GitHub (`github.com/townlight/core`) and PyPI. Check the build output with `docker compose build` and confirm the server's network/proxy settings.
- **`Bind for 127.0.0.1:8002 failed: port is already allocated`** — another process uses the port. Set a different `TOWNLIGHT_CODE_PORT` in `.env` and run `docker compose up -d` again.
- **API is not healthy** — check `docker compose ps` and `docker compose logs api`. The API runs migrations before starting; wait for the healthcheck to pass. To re-run migrations/start by hand:
  `docker compose restart api`.
- **Staff request returns HTTP 403** — the request did not arrive from a trusted proxy address, or the proxy did not send `X-Townlight-Code-Role` and `X-Townlight-Code-Actor`. Check `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS` and see "Staff access".
- **Cannot reach port 8002 from another PC** — expected: the port is bound to `127.0.0.1`. Use a local SSH tunnel or put a reverse proxy in front; a direct firewall rule will not reach a loopback-bound port.
