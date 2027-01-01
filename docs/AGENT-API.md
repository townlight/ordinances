# Townlight Code Agent API & Discovery Guide

Townlight Code implements the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md).

- **Tagged Windows release `townlight-windows-v1.13.0.3` (`1.13.0.3`):** Level 1. `install-manifest.json` describes the signed `Townlight-Windows-x64-1.13.0.3.msi`, its `SHA256SUMS-Windows-1.13.0.3.txt`, silent installation, headless bootstrap, and the `/health` probe. The Windows 1.13.0.3 MSI ships Townlight Code 1.0.11 with Townlight Core 1.3.0.dev4.
- **Unreleased `main` (Townlight Code 1.0.11 + Townlight Core 1.3.0.dev7):** Level 3. Adds runtime discovery endpoints (`/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`), operator-managed public-agent policy and rate limits, scoped delegated Bearer tokens, the `POST /api/v1/agent/mcp` JSON-RPC endpoint, and the persisted agent audit log.

> **Operator control surface status on unreleased `main`:** The Level 3 operator controls are exposed as authenticated staff API routes (`/api/v1/agent/policy`, `/api/v1/agent/tokens`, `DELETE /api/v1/agent/tokens/{id}`, `/api/v1/agent/audit`) secured by the existing Townlight Code staff session (suite-session bearer token, trusted-header staff proxy, or test dependency override). A dedicated Agent Access UI panel or CLI command is pending; the API routes are the complete control surface today.

> **Docker and reverse-proxy deployment (unreleased `main`):** The bundled Compose stack persists the Agent Access sidecar at `/data/agent-access/townlight-code.json` in the named `townlight_code-agent-access` volume (`TOWNLIGHT_CODE_AGENT_ACCESS_PATH`), so policy, tokens, and audit survive restarts and rebuilds. The `TOWNLIGHT_CODE_PUBLIC_AGENTS_ENABLED`, `TOWNLIGHT_CODE_AI_TRAINING_ALLOWED`, `TOWNLIGHT_CODE_DELEGATED_AGENTS_ENABLED`, and `TOWNLIGHT_CODE_AGENT_RATE_LIMIT_PER_MINUTE` environment variables supply defaults only until the sidecar file exists; once created, the sidecar wins. Uvicorn runs with `--proxy-headers --forwarded-allow-ips="${TOWNLIGHT_CODE_TRUSTED_PROXIES:-172.30.0.1}"` (default Docker bridge gateway `172.30.0.1`), so a reverse proxy that sends `X-Forwarded-For` gives each resident an independent public rate-limit bucket. Forwarded staff header requests that claim a loopback client address are rejected with 403; configure `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS` for the real client address or use a suite-session bearer token.

## Default Operator Policy

| Control | Default | Environment Variable | Invalid/Typo Behavior |
| :--- | :--- | :--- | :--- |
| Public live-agent read access (`ai-input`) | **ON** (`true`) | `TOWNLIGHT_CODE_PUBLIC_AGENTS_ENABLED` | Fails closed to `false` (warning logged) |
| AI model training crawlers (`ai-train`) | **OFF** (`false`) | `TOWNLIGHT_CODE_AI_TRAINING_ALLOWED` | Fails closed to `false` (warning logged) |
| Delegated operator agents (Bearer + MCP) | **OFF** (`false`) | `TOWNLIGHT_CODE_DELEGATED_AGENTS_ENABLED` | Fails closed to `false` (warning logged) |
| Public/MCP rate limit (per client IP or token/min) | `60` (`1..=600`) | `TOWNLIGHT_CODE_AGENT_RATE_LIMIT_PER_MINUTE` | Falls back to `60` (warning logged) |
| Agent Access sidecar path | Platform default (see below) | `TOWNLIGHT_CODE_AGENT_ACCESS_PATH` | Overrides profile/testing defaults |

The sidecar path resolves in this order: `TOWNLIGHT_CODE_AGENT_ACCESS_PATH`, `TOWNLIGHT_PROFILE_ROOT/agent-access/townlight-code.json`, a per-process temporary file when `TOWNLIGHT_CODE_TESTING=1`, `%LOCALAPPDATA%\CivicSuite\agent-access\townlight-code.json` on Windows, and `~/.local/state/townlight/agent-access/townlight-code.json` on Linux/macOS. A corrupt sidecar is quarantined (`*.corrupt.<timestamp>`) and fails closed (`public_agents_enabled=false`, `delegated_agents_enabled=false`, `ai_training_allowed=false`).

## Runtime Discovery Endpoints (unreleased `main`)

| Method & Path | Purpose |
| :--- | :--- |
| `GET/HEAD /health` | JSON liveness probe (`{"status":"ok","service":"townlight_code","version":"1.0.11","townlight_core":"1.3.0.dev7"}`); always available |
| `GET/HEAD /robots.txt` | Crawler rules with `Content-Signal` matching active policy and `Allow` before `Disallow`; always available |
| `GET/HEAD /llms.txt` | Plain-Markdown overview, public routes, operator controls, and human-only gates (`403 public_agents_disabled` when off) |
| `GET/HEAD /api/v1/public/openapi.json` | Filtered OpenAPI 3.1 schema containing only public GET routes, with security schemes and requirements stripped (`403` when off) |

## Public Read-Only Routes (enforced by public-agent policy and rate limit)

| Method & Path | Purpose |
| :--- | :--- |
| `GET /` | Runtime status JSON |
| `GET /townlight_code` | Resident-facing public lookup HTML |
| `GET /townlight_code/app` | Public application shell |
| `GET /townlight_code/app/` | Public application static assets (static files under `/townlight_code/app/assets/` are excluded from the public-agent OFF switch and rate limit: asset files stay available, but the public pages `/townlight_code` and `/townlight_code/app` return 403 when public agent access is off) |
| `GET /townlight_code/search` | Public search HTML |
| `GET /townlight_code/answer` | Public cited-answer HTML |
| `GET /townlight_code/sections/{section_ref}` | Public section lookup HTML |
| `GET /townlight_code/sections/{section_ref}/export` | Public section export HTML |
| `GET /api/v1/townlight_code/sources/catalog` | Public source catalog JSON |
| `GET /api/v1/townlight_code/sources/{source_id}` | Public source detail JSON |
| `GET /api/v1/townlight_code/sections/lookup` | Public section lookup JSON |
| `POST /api/v1/townlight_code/sections/resolve` | Public section resolution query (read-only POST; excluded from public OpenAPI because the OpenAPI filter lists only GET/HEAD/OPTIONS operations) |
| `GET /api/v1/townlight_code/sections/{section_id}/history` | Public section history JSON |
| `GET /api/v1/townlight_code/sections/{section_id}/permalink` | Public section permalink JSON |
| `GET /api/v1/townlight_code/search` | Public search JSON |
| `GET /api/v1/townlight_code/popular-questions` | Public popular questions JSON |
| `GET /api/v1/townlight_code/sections/{section_number}/related` | Public related sections JSON |
| `GET /api/v1/townlight_code/citations/build` | Public deterministic citation builder |
| `GET /api/v1/townlight_code/sections/{section_ref}/export` | Public section export JSON |
| `POST /api/v1/townlight_code/questions/answer` | Public citation-grounded Q&A query (read-only POST; excluded from public OpenAPI because the OpenAPI filter lists only GET/HEAD/OPTIONS operations) |
| `GET /api/v1/townlight_code/sections/{section_id}/summaries` | Public staff-approved plain-language summaries JSON |

`GET /api/v1/townlight_code/sources` is a legacy shared path whose exact route also carries the staff-only `POST /api/v1/townlight_code/sources`. It is intentionally excluded from the public OpenAPI allowlist and the runtime `/llms.txt` public-route list so the all-method public policy switch never blocks staff source creation; GET requests to it still enforce the same public-agent OFF switch and sliding-window rate limit, and public agents should prefer `GET /api/v1/townlight_code/sources/catalog` and `GET /api/v1/townlight_code/sources/{source_id}`.

All public reads and discovery share one per-client sliding-window rate limit (`TOWNLIGHT_CODE_AGENT_RATE_LIMIT_PER_MINUTE`, default `60` per minute) across `/llms.txt`, `/api/v1/public/openapi.json`, the public lookup pages and JSON routes, and `GET /api/v1/townlight_code/sources`. Exceeding it returns HTTP `429 Too Many Requests` with a `Retry-After` header and `{"error":{"code":"public_rate_limited",...}}`. `/health`, `/robots.txt`, and static assets under `/townlight_code/app/assets/` are exempt from the public rate limit.

Turning public agent access off (`public_agents_enabled=false`) returns HTTP `403` with `{"error":{"code":"public_agents_disabled",...}}` on the shared public lookup pages and public JSON routes. Because those routes are shared, this also blocks human visitors on the public lookup site until public access is turned back on; `/health`, `/robots.txt`, static asset files under `/townlight_code/app/assets/`, and staff routes remain available (the public pages themselves return 403).

## Level 3 Delegated Agent Access (Operator-Controlled, Default Off)

1. An authenticated human staff operator enables delegated access with `PUT /api/v1/agent/policy` (`{"delegated_agents_enabled": true}`).
2. The operator mints a scoped token with `POST /api/v1/agent/tokens` (`{"name": "..." , "scopes": ["read"]}`, optional `ttl_seconds`). The plaintext `tl_agent_<id>.<secret>` token is returned once; only its SHA-256 hash is persisted.
3. The agent calls `POST /api/v1/agent/mcp` with `Authorization: Bearer tl_agent_...` using JSON-RPC 2.0 (`initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`).

Available MCP tools (all require the `read` scope):

| Tool | Description |
| :--- | :--- |
| `code_health` | Return Townlight Code health status and version. |
| `code_public_sources` | Return the public municipal code source catalog. |

Every authenticated MCP call is recorded in the bounded persisted audit log (`GET /api/v1/agent/audit`) with `token_id`, `token_name`, `method`, `path_or_tool`, `outcome`, and `status_code`. `ping` calls update in-memory counters only and never evict tool-read audit entries. Revoking a token with `DELETE /api/v1/agent/tokens/{id}` immediately rejects further calls with `401 agent_token_revoked`.

## Human-Only Gates

The following routes are blocked for delegated `tl_agent_...` Bearer tokens with `403` (`This operation requires a human operator session.`), even when delegated access is enabled:

- Source registration, source status transitions, title/chapter/section creation, section versioning, and staff curation/import/sync actions (`POST /api/v1/townlight_code/sources`, `/api/v1/townlight_code/sources/{source_id}/transitions`, `/api/v1/townlight_code/titles`, `/api/v1/townlight_code/chapters`, `/api/v1/townlight_code/sections`, `/api/v1/townlight_code/sections/{section_id}/versions`, `/api/v1/townlight_code/staff/*`)
- Staff workbench pages and staff API routes (`/staff/*`, `/api/v1/townlight_code/staff/*`)
- Agent Access policy, token, and audit administration (`/api/v1/agent/policy`, `/api/v1/agent/tokens`, `/api/v1/agent/audit`)
- API docs (`/openapi.json`, `/docs`, `/redoc`) are disabled (not served); agent tokens blocked on those paths

Discovery/health paths (`/health`, `/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`), public read-only routes (including `GET /api/v1/townlight_code/sources`), and the MCP endpoint `/api/v1/agent/mcp` remain reachable with an agent Bearer token.

## Verifying Locally

```bash
python <forkcommons-.github>/tools/forkcommons-agent-check/agent_check.py verify-manifest install-manifest.json
python <forkcommons-.github>/tools/forkcommons-agent-check/agent_check.py verify-live http://127.0.0.1:8000 --require-level 2 --public-openapi-path /api/v1/public/openapi.json
```
