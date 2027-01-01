Townlight Code, in the Townlight for Windows public beta, gives towns a municipal code with every section traced to its source and history. [A Fork Commons project](https://forkcommons.org/townlight.html#shipping-now).

## Linux server install

Quick start on Ubuntu with Docker Engine and the Compose plugin: from the repository root, run `./install.sh`. It checks Docker, creates `.env` from `docker.env.example` with a random database password if `.env` is missing (an existing `.env` is kept), starts Docker Compose, waits for `/health`, and prints the URL. `./install.sh --dry-run` checks only and writes nothing; `--no-open` is accepted and ignored. To run Townlight Code as a standalone service on a Linux server with Docker Compose, see [docs/install-linux.md](docs/install-linux.md).

## Agent-Ready discovery and operator controls

Townlight Code implements the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md). The signed Windows 1.13.0.3 MSI (Townlight Code 1.0.11 with Townlight Core 1.3.0.dev4) is Level 1: `install-manifest.json` describes the verified download, checksums, silent install, headless bootstrap, and `/health`. Unreleased `main` (Townlight Code 1.0.11 with Townlight Core 1.3.0.dev6) adds Level 2 discovery and Level 3 operator-controlled delegated access. See [docs/AGENT-API.md](docs/AGENT-API.md) for the full endpoint, policy, MCP, and human-only gate reference.

### For non-technical staff

Nothing changes in the clerk workflow. Public read-only code lookup pages and JSON endpoints — the public lookup site, section text and exports, source catalog, search, popular questions, related sections, citations, and staff-approved plain-language summaries — are readable by automated assistants by default, while AI training crawlers are off. Turning public agent access off returns a 403 message on the shared public lookup pages and JSON routes for human visitors too until it is turned back on; `/health`, `/robots.txt`, static asset files, and staff screens keep working, while the public lookup pages return 403. Source registration, source status transitions, title/chapter/section creation, section versioning, staff imports and sync, and agent access administration require an authenticated human operator session; a delegated agent token can never perform them.

### For technical teams

- **Discovery (unreleased `main`):** `GET /robots.txt` (with `Content-Signal` reflecting live policy), `GET /llms.txt`, and `GET /api/v1/public/openapi.json` (public GET routes only, security schemes stripped).
- **Public policy switch and rate limit:** `TOWNLIGHT_CODE_PUBLIC_AGENTS_ENABLED` (default on), `TOWNLIGHT_CODE_AI_TRAINING_ALLOWED` (default off), `TOWNLIGHT_CODE_DELEGATED_AGENTS_ENABLED` (default off), and `TOWNLIGHT_CODE_AGENT_RATE_LIMIT_PER_MINUTE` (default 60). Invalid boolean values fail closed; invalid rate-limit values fall back to 60. One shared per-client sliding-window bucket covers `/llms.txt`, `/api/v1/public/openapi.json`, the public lookup pages and JSON routes, and `GET /api/v1/townlight_code/sources`; `/health`, `/robots.txt`, and static files under `/townlight_code/app/assets/` are excluded: asset files stay available, but the public lookup pages return 403 when public agent access is off.
- **Operator controls:** authenticated staff API routes at `/api/v1/agent/policy`, `/api/v1/agent/tokens`, `DELETE /api/v1/agent/tokens/{id}`, and `/api/v1/agent/audit`, secured by the existing Townlight Code staff session (suite-session bearer token, trusted-header staff proxy, or test dependency override). A dedicated Agent Access UI panel or CLI command is pending; the API routes are the complete control surface today. `/openapi.json`, `/docs`, and `/redoc` are disabled (not served); delegated agent tokens are blocked on those paths.
- **Delegated agents:** scoped `tl_agent_...` Bearer tokens (hashed at rest, revocable) call `POST /api/v1/agent/mcp` (JSON-RPC 2.0) with the `code_health` and `code_public_sources` tools. Every authenticated call is recorded in the bounded persisted audit log.
- **Docker deployment:** the Agent Access sidecar is persisted at `/data/agent-access/townlight-code.json` in the `townlight_code-agent-access` volume (`TOWNLIGHT_CODE_AGENT_ACCESS_PATH`), so policy, tokens, and audit survive rebuilds and updates. Uvicorn runs with `--proxy-headers` and trusts `X-Forwarded-For` from `TOWNLIGHT_CODE_TRUSTED_PROXIES` (default Docker bridge gateway `172.30.0.1`), giving each resident an independent public rate-limit bucket behind a reverse proxy. Forwarded staff header requests that claim a loopback client address are rejected with 403; list the real client address in `TOWNLIGHT_CODE_STAFF_TRUSTED_PROXY_CIDRS` or use a suite-session bearer token.

### Architecture

```mermaid
flowchart LR
  Human["Human staff session"] -->|"Suite bearer / trusted header"| Operator["Operator API /api/v1/agent/*"]
  Operator -->|"policy + tokens + audit"| Store["AgentAccessStore sidecar"]
  Agent["Delegated agent (tl_agent_...)"] -->|"POST /api/v1/agent/mcp"| MCP["MCP JSON-RPC endpoint"]
  MCP --> Store
  MCP --> Tools["code_health, code_public_sources"]
  Public["Public reader / live agent"] -->|"policy + rate limit"| Discovery["robots.txt, llms.txt, public OpenAPI"]
  Public --> PublicRoutes["/townlight_code, /api/v1/townlight_code public reads"]
  Agent -.->|"403 human-only gate"| Blocked["Staff routes, source writes, agent admin"]
  PublicRoutes --> Stores["SourceRegistryStore, SectionLifecycleStore, PublicDiscoveryStore"]
```

## Windows 1.13.0.3 current release

Townlight for Windows 1.13.0.3 is the current signed public beta. See the [release notes](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) and [acceptance record](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md).

Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2.

This module is released as part of the Townlight Windows suite. For the current release, see [Townlight Windows 1.13.0.3](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3).

For an existing city, make and verify a backup, close Townlight, run the signed Windows 1.13.0.3 MSI, then reopen Townlight under the same Windows account and existing profile. Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. See the [acceptance record](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md).

## Windows 1.9.2.1 historical Suite release

This component remains part of Townlight's Windows desktop suite; 1.9.2.1 is not a standalone release of this repository. See the signed release for the exact integrated source, installer identity and acceptance limits.

Acceptance used synthetic data and a test portal on the physical Windows host with a clean Windows Sandbox guest on the same PC. It does not establish recovery under another Windows account, on a production portal or in city network operation, direct MSI upgrade from an earlier version, new hardware or broadcast acceptance, or PDF/UA and full assistive-technology review.

[Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md)

Townlight for Windows 1.13.0.3 (signed public beta)

Windows 1.8.1.1 added shared meeting imports for 31 source families, with 34 supported source/format pairs. Installed Windows Sandbox checks exercised preview, save and durable readback using public captures and fixtures, plus the documented Townlight handoffs. These checks do not establish automatic discovery on every live portal or a complete retest of every module.

- <a href="https://townlight.github.io/manuals/code.html#townlight-code-manual" id="toc-townlight-code-manual">Townlight Code Manual</a>
  - <a href="https://townlight.github.io/manuals/code.html#contents" id="toc-contents">Contents</a>
  - <a href="https://townlight.github.io/manuals/code.html#using-this-manual" id="toc-using-this-manual">Using this manual</a>
  - <a href="https://townlight.github.io/manuals/code.html#beta-identity" id="toc-beta-identity">Beta identity</a>
  - <a href="https://townlight.github.io/manuals/code.html#first-run" id="toc-first-run">First run</a>
  - <a href="https://townlight.github.io/manuals/code.html#daily-workflow" id="toc-daily-workflow">Daily workflow</a>
  - <a href="https://townlight.github.io/manuals/code.html#connected-workflows" id="toc-connected-workflows">Connected workflows</a>
  - <a href="https://townlight.github.io/manuals/code.html#architecture" id="toc-architecture">Architecture</a>
  - <a href="https://townlight.github.io/manuals/code.html#cited-questions-summaries-and-local-synchronization" id="toc-cited-questions-summaries-and-local-synchronization">Cited questions summaries and local synchronization</a>
  - <a href="https://townlight.github.io/manuals/code.html#technical-specifications" id="toc-technical-specifications">Technical specifications</a>
  - <a href="https://townlight.github.io/manuals/code.html#configuration-and-administration" id="toc-configuration-and-administration">Configuration and administration</a>
  - <a href="https://townlight.github.io/manuals/code.html#api-and-integration-examples" id="toc-api-and-integration-examples">API and integration examples</a>
  - <a href="https://townlight.github.io/manuals/code.html#mcp-and-automation-boundary" id="toc-mcp-and-automation-boundary">MCP and automation boundary</a>
  - <a href="https://townlight.github.io/manuals/code.html#security-and-permissions" id="toc-security-and-permissions">Security and permissions</a>
  - <a href="https://townlight.github.io/manuals/code.html#backup-recovery-and-maintenance" id="toc-backup-recovery-and-maintenance">Backup recovery and maintenance</a>
  - <a href="https://townlight.github.io/manuals/code.html#troubleshooting" id="toc-troubleshooting">Troubleshooting</a>
  - <a href="https://townlight.github.io/manuals/code.html#verified-workflows-and-limits" id="toc-verified-workflows-and-limits">Verified workflows and limits</a>
  - <a href="https://townlight.github.io/manuals/code.html#terms-of-service-and-license" id="toc-terms-of-service-and-license">Terms of service and license</a>
  - <a href="https://townlight.github.io/manuals/code.html#glossary" id="toc-glossary">Glossary</a>
  - <a href="https://townlight.github.io/manuals/code.html#alphabetical-subject-index" id="toc-alphabetical-subject-index">Alphabetical subject index</a>
  - <a href="https://townlight.github.io/manuals/code.html#source-and-document-control" id="toc-source-and-document-control">Source and document control</a>

# Townlight Code Manual

## Earlier release: shared meeting imports · Windows 1.8.1.1

Windows 1.8.1.1 added shared meeting imports for 31 source families, with 34 supported source/format pairs. Installed Windows Sandbox checks exercised preview, save and durable readback using public captures and fixtures, plus the documented Townlight handoffs. These checks do not establish automatic discovery on every live portal or a complete retest of every module.

[All 31 sources, formats and handoffs](https://townlight.github.io/manuals/meeting-imports.html) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/ACCEPTANCE-Windows-1.8.1.1.md).

The release acceptance summary and corresponding-source archive identify the exact packaged component sources, artifact hashes and installed evidence for Windows 1.13.0.3.


**Townlight Beta 1** · Windows 1.13.0.3 documentation

## Contents

- [Using this manual](https://townlight.github.io/manuals/code.html#using-this-manual)
- [Beta identity](https://townlight.github.io/manuals/code.html#beta-identity)
- [First run](https://townlight.github.io/manuals/code.html#first-run)
- [Daily workflow](https://townlight.github.io/manuals/code.html#daily-workflow)
- [Connected workflows](https://townlight.github.io/manuals/code.html#connected-workflows)
- [Architecture](https://townlight.github.io/manuals/code.html#architecture)
- [Cited questions summaries and local synchronization](https://townlight.github.io/manuals/code.html#cited-questions-summaries-and-local-synchronization)
- [Technical specifications](https://townlight.github.io/manuals/code.html#technical-specifications)
- [Configuration and administration](https://townlight.github.io/manuals/code.html#configuration-and-administration)
- [API and integration examples](https://townlight.github.io/manuals/code.html#api-and-integration-examples)
- [MCP and automation boundary](https://townlight.github.io/manuals/code.html#mcp-and-automation-boundary)
- [Security and permissions](https://townlight.github.io/manuals/code.html#security-and-permissions)
- [Backup recovery and maintenance](https://townlight.github.io/manuals/code.html#backup-recovery-and-maintenance)
- [Troubleshooting](https://townlight.github.io/manuals/code.html#troubleshooting)
- [Verified workflows and limits](https://townlight.github.io/manuals/code.html#verified-workflows-and-limits)
- [Terms of service and license](https://townlight.github.io/manuals/code.html#terms-of-service-and-license)
- [Glossary](https://townlight.github.io/manuals/code.html#glossary)
- [Alphabetical subject index](https://townlight.github.io/manuals/code.html#alphabetical-subject-index)
- [Source and document control](https://townlight.github.io/manuals/code.html#source-and-document-control)

## Using this manual

Townlight Code helps code custodians, clerks, legal reviewers and staff seeking cited authority. Code imports and preserves municipal code sources, supplies exact citations and version history, and connects proposed legislation to Meetings. Authorized staff separately record adoption evidence and codification.

Staff should begin with First run and Daily workflow. Administrators should also read Architecture, Technical specifications, Configuration, Security and Recovery. Developers should use the exact API/data dictionary and examples. The table of contents and alphabetical subject index link to the relevant sections in the HTML edition; the PDF preserves headings and searchable text. An editable Word edition is included with the same documentation companion.

## Beta identity

| Identity | Value |
|----|----|
| Documentation | Townlight Beta 1 |
| Windows MSI version | 1.13.0.3 |
| Product component | townlight-code 1.0.11 |
| Principal import package | townlight_code |
| Native desktop source version | 1.13.0-3 |
| Published MSI checksums | [SHA-256 checksums](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/SHA256SUMS-Windows-1.13.0.3.txt) and [Windows acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) |
| Current owned software license | Apache-2.0 (code); CC BY 4.0 (documents) |
| Acceptance composition | Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. |

## First run

### Fresh installation

For a new city, install the signed Townlight Windows 1.13.0.3 MSI and complete first-run under the intended named Windows account with an empty database and a new profile. Current release acceptance: [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md).

1.  Download the signed MSI, matching source companion and checksums from the [public Windows release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3).
2.  Verify the MSI hash and Authenticode publisher before installation. See the [Windows acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) for the tested setup.
3.  Launch Townlight under the intended Windows account and choose storage folders. On the setup screen, choose the profile labeled **Townlight Inspections candidate** (it installs all 23 modules): Core, Records, Meetings, Code, Access, Notice, Zoning, Planning, Permitting, Inspections, Boards & Commissions, Contracts, Procurement, Data, Budget, Grants, 311, Communications, Parks, Utilities, Library, Elections and Safety.
4.  Enter the city profile, time zone and contacts. Create the first named local administrator, sign in and choose protected backup storage. **Continue without local AI** is valid for the deterministic workflows.
5.  Select **Run Health Check**, then choose **Finish setup**; in System Health, if **Prepare Records** appears, choose it and follow its prompts, otherwise skip it.
6.  Create named staff through Settings. Import authorized sources using each product’s source library. All examples in this package are synthetic; they are not municipal authority.
7.  Set up Station during first run with the profile labeled Townlight Inspections candidate or with Meetings and Records selected. On an existing installation, open Settings → Modules → Townlight Station → Set up meeting recording. Configure vision explicitly only if automatic photo drafting is selected.

## Daily workflow

<span id="workflow-1"></span>

### 1. Import a source

Inspect the complete bundle JSON for jurisdiction, section identifiers, source/effective dates, original name and hashes before selecting Import. Import submits directly; inspect the saved import and provenance afterward. There is no separate preview/confirmation step.

<span id="workflow-2"></span>

### 2. Find the exact section

Search the topic and open the cited section. Check the requested as-of date and version. Keep explanatory wording separate from the retained source text.

<span id="workflow-3"></span>

### 3. Inspect provenance

Read import history, original source and section history. Export the exact cited source when it is needed for a staff workpaper or Records evidence.

<span id="workflow-4"></span>

### 4. Connect a proposal

Create the existing Code–Meetings connection for the actual proposal and agenda context. Retain the connection identifier and keep pending text distinct from adopted code.

<span id="workflow-5"></span>

### 5. Record adoption

Record the actual authorized meeting decision with its adoption context. An unrelated motion, packet or draft minutes does not establish that the proposal was adopted.

<span id="workflow-6"></span>

### 6. Codify separately

Review the adopted text and affected sections, then record the distinct codification closeout. Preserve prior versions and the link to adoption evidence.

<span id="workflow-7"></span>

### 7. Share the right version

Select permitted source evidence downstream. If visibility or source content changes, resolve the mismatch and select current evidence rather than accepting a stale cached citation.

### Working safely

Use your own named account and save before leaving a screen. A saved draft is durable; unsaved form text may not be. If a write has an unknown result, reopen its record before repeating it.

Read source jurisdiction, dates, citation, version and visibility. A copied source hash identifies exact bytes, not their legal applicability. If a source changes or permission is removed, resolve the source problem rather than substituting stale cached content.

Keep originals and derivatives separate. Review the intended audience before export. A public summary excludes private fields only through the applicable copy contract and your review. A renamed private packet is still private content.

Drafting, review, approval, attachment, export, fulfillment and publication are separate operations. A Townlight workpaper does not itself adopt law, issue a permit, impose a fine or release a records response. The responsible staff member records the applicable decision.

## Connected workflows

Receives Meetings decision evidence. Supplies permitted cited material to Records, Zoning, Permitting and Inspections. Planning’s selected installed evidence providers are Meetings and Zoning; no separate direct Code connection is implied.

| Direction | Material |
|----|----|
| Input | A complete supported source bundle, source and effective dates, original file hashes and actual meeting adoption evidence. |
| Output | Cited code text and history, exact exports, staff explanations with source references and an explicit adoption/codification trail. |

### Product boundary

An imported document is not automatically adopted law. Local imports and orchestration do not establish a live agreement with every commercial codifier. Human approval and authoritative source applicability remain necessary.

## Architecture

<figure>
<img src="https://townlight.github.io/assets/code-architecture.svg" alt="Townlight Code architecture and evidence flow" />
<figcaption aria-hidden="true">Townlight Code architecture and evidence flow</figcaption>
</figure>

The drawing shows the principal staff/evidence path. Native commands carry trusted identity to Python business services; PostgreSQL and retained original files hold durable state. A downstream copy does not silently transfer decision authority. Station has its own configured authority/media boundary, database and mutable files. The connected-workflow text supplies the drawing’s reading order and accessibility alternative.

## Cited questions summaries and local synchronization

### Ask against an actual retained section

Import and inspect the complete source bundle first. **Import submits directly**; there is no separate preview/confirmation screen in this Code UI. Check the JSON source envelope before pressing Import, then inspect its saved import/provenance result.

Use the existing question control or authenticated `POST /desktop/v1/code/questions`. A synthetic body is:

``` json
{"question":"What does the retained synthetic section require?","section_number":"18.20.050","as_of":null}
```

The section number must resolve in the imported source, and an optional `as_of` must be the intended effective date. Read the answer and cited retained version together. Missing or ambiguous authority is a review issue, not permission to invent a section. Save staff interpretation notes separately from official section text.

### Draft and approve an explanatory summary

Obtain the actual section ID and version ID from lookup/history. Use `POST /desktop/v1/code/sections/{section_id}/summaries` with `section_version_id`, `summary_text`, optional `language_code` (default `en`) and draft status. For example:

``` json
{"section_version_id":"synthetic-replace-with-retained-version","summary_text":"Synthetic explanatory draft for staff review.","language_code":"en","status":"draft"}
```

Reopen the section’s summaries, compare the draft with the cited version, and use the separate `/desktop/v1/code/summaries/{summary_id}/approve` operation only after review. The summary is explanatory material, not a change to adopted code. An approved summary does not record legislative adoption or complete codification.

### Operate the existing local codifier contract

The local synchronization orchestrator exists in the **standalone Code application source**. Its `/api/v1/townlight_code/staff/sync/...` routes and `/staff/sync` page are not mounted merely because the Townlight desktop Code workspace is enabled. Use them only in an already configured standalone deployment with genuine staff access. The role/actor headers in its source are a trusted deployment boundary, not credentials for an arbitrary client to invent. This guide does not ask you to deploy another server for the desktop beta.

1.  Register the actual official source through that application’s source registry, preserving its vendor, official URL and source identity. Retain the returned `source_id`.
2.  Configure `/api/v1/townlight_code/staff/sync/codifier-sources` with that ID, `sync_schedule` and reviewed `allowlisted_hosts`. Use a standard five-field cron expression no more frequent than every 15 minutes; for example `0 3 * * *`. A synthetic configure body is `{"source_id":"replace-with-registered-synthetic-id","sync_schedule":"0 3 * * *","allowlisted_hosts":[]}`. A reviewed intended on-prem host needs its explicit source-specific allowlist; this does not bypass URL safety.
3.  Read the configured source list and `/staff/sync`. Check host validation, circuit-breaker state, delta/cursor readiness and recorded run history. A configured source is not proof of a vendor network connection.
4.  Submit a **local complete import payload** to `/api/v1/townlight_code/staff/sync/codifier-sources/{source_id}/run`. The body is `{"payload": <complete ImportBundleCreate>, "changed_since": null}`. Use the full synthetic code-bundle example in the reference directory as the payload, replacing source identity only with a registered synthetic source from this exercise.
5.  Retain the run/import identity, inspect import status, sections, source hash and recorded cursor/history, and resolve circuit/readiness refusals before another run. An unknown result requires readback, not blind resubmission. This operation does not itself fetch every commercial codifier or automatically codify an ordinance.

Source contracts: the shared runtime code bridge, the Code service and its codifier and staff sync components. Standalone request signatures and refusals remain in the Code API source supplement.

## Technical specifications

### Runtime and storage

The 1.9.1.1 physical Station camera and microphone test applies only to that historical release. Current Windows 1.13.0.3 acceptance is documented in the release summary. Its native shell uses **Rust 2021, Tauri 2 and Microsoft WebView2**; browser assets are JavaScript built with **Vite 8.4.2**. This describes the native desktop frontend; Station has a separate React operator, specified below or in its product manual. Canonical business workflows use bundled **CPython 3.13.5, FastAPI, Pydantic, SQLAlchemy and Alembic**, with **PostgreSQL 17 / PostGIS** and managed original files. Bundled dependency versions are recorded with the release evidence. Package minimum Python requirements can differ from the bundled executable; the metadata reference preserves both. No stack rewrite is implied by the beta label.

The native transport is fixed to loopback `127.0.0.1:15480`; PostgreSQL uses the configured local runtime port (default `15432`). Optional local model service defaults to `127.0.0.1:15434`. Those are deployment defaults, not internet endpoints. The runtime has health, module and readiness endpoints; readiness is stronger than process existence. The task queue is the existing local Core task infrastructure, not an assertion that a separate Redis service is required for this desktop composition.

The default native profile is `%LOCALAPPDATA%\CivicSuite`; the historical directory name remains part of compatibility. Do not rename it to Townlight. A configured `TOWNLIGHT_PROFILE_ROOT` must be absolute. Local configuration and secrets live under that profile; protected managed files and database state must be backed up coherently. Source/runtime identity is distinct from a product’s display label.

### Data and consistency

Source registry entries; import jobs and originals; sections and versions; effective-date citations; questions, notes and summaries; Meetings connections; adoption and codification closeout.

Versioned saves use expected prior revision identifiers where defined. Reopen and reconcile on conflict. Exact exports and handoffs use source IDs, current visibility, revision and SHA256. Review belongs to the saved revision and does not transfer silently to edited text. Database changes use the owning product’s migrations; a request or readiness check is not an authorization to mutate schema.

### Capacity and platform statements

This beta has synthetic single-profile workflow evidence. It does not have a published benchmark for concurrent staff capacity, minimum RAM/CPU, large-source limits or a field SLA. Do not turn a developer machine’s specification into a supported minimum. The release download lists the exact MSI size; allow additional disk for extracted runtime, database, originals, exports, media and backups. Select equipment/storage after sizing those actual workloads.

The exact [runtime payload lock](https://townlight.github.io/reference/runtime-payload-lock.json) records pinned files, sizes and hashes. The [component metadata](https://townlight.github.io/reference/component-metadata.json) records shipped dependency declarations. These references are more precise than a manually copied dependency list. Third-party and historical license notices must accompany their matching payloads.

## Configuration and administration

### Native deployment configuration

Use Setup, Settings and System Health for supported staff operation. Administrators provision folders, backup storage, named accounts and the city profile. Select the profile labeled **Townlight Inspections candidate** (it installs all 23 modules) for the bounded desktop composition, including Access and Notice. Station remains a separate service boundary. Do not use a standalone product’s demo server as a substitute for the installed workspace.

Technical deployments use `TOWNLIGHT_PRODUCT_PROFILE`, `TOWNLIGHT_PROFILE_ROOT`, `DATABASE_URL`, `TOWNLIGHT_RUNTIME_PORT`, `PORTAL_MODE` and the runtime-managed secret files. Treat database URLs and native session proofs as secrets. The installed native domain runtime explicitly refuses non-loopback binding. `PORTAL_MODE=private` is the accepted posture; changing it does not by itself commission an internet portal, authentication provider or reverse proxy.

The isolated documentation exporter sets a fictional profile and unusable synthetic database origin only to read schemas; those values are not deployment configuration. Keep deployment values in the intended process/account scope. An already-running process does not automatically inherit later environment edits.

## API and integration examples

### Native command example

The following JavaScript belongs in the existing trusted Townlight frontend/development environment with `invoke` imported from `@tauri-apps/api/core`. It is not a command for an arbitrary web page or an instruction for nontechnical staff. IDs must come from records created in an isolated synthetic exercise.

``` javascript
import { invoke } from '@tauri-apps/api/core';
const result = await invoke('code_domain_request', {request: {operation: 'citation', section_number: '18.20.050', as_of: null}});
console.log(result);
```

### Trusted local HTTP example

An administrator/developer can inspect an already-configured isolated runtime from a trusted local process. This PowerShell example reads the signed-in synthetic profile’s existing proof into memory; it does not create a user, seed a session, reveal the proof in output or bypass a permission check. Do not use real city data in development examples. A read response does not prove approval or publication.

``` powershell
$profilePath = Join-Path $env:LOCALAPPDATA 'CivicSuite'
$sessionPath = Join-Path $profilePath 'config\local-session.json'
$session = Get-Content -LiteralPath $sessionPath -Raw | ConvertFrom-Json
$headers = @{ 'X-Townlight-Session' = $session.session_hash }
Invoke-RestMethod -Uri 'http://127.0.0.1:15480/desktop/v1/code/sources' -Headers $headers
Remove-Variable session, headers
```

### Complete synthetic source bundle

The [synthetic Code bundle](https://townlight.github.io/reference/examples/synthetic-code-bundle.json) is the retained fixture used by the beta staff exercise. It includes the complete supported source envelope rather than a shortened pseudo-payload. Keep its fictional source labels. For Planning, wrap it as `{"bundle": BUNDLE, "expected_previous_revision": null}`; for Permitting use `{"bundle": BUNDLE, "expected_revision": null}`. Code and Zoning take their own complete import envelopes. Replace null with the current expected revision when revising an existing source, as the applicable schema requires. These are import examples, not legal authority or permission to load them into a live city profile.

### A synthetic write with subsequent readback

This example demonstrates the existing Meetings HTTP contract in an isolated exercise. It is intentionally fictional. It does not start a service. Its authentication setup is included so it can be run independently under the signed-in synthetic account. If a write times out, inspect current records before repeating it.

``` powershell
$profilePath = Join-Path $env:LOCALAPPDATA 'CivicSuite'
$sessionPath = Join-Path $profilePath 'config/local-session.json'
$session = Get-Content -LiteralPath $sessionPath -Raw | ConvertFrom-Json
$headers = @{ 'X-Townlight-Session' = $session.session_hash }
$body = @{
  title = 'Synthetic documentation exercise'
  scheduled_start = '2026-11-05T18:00:00-07:00'
  location = 'Synthetic room'
  meeting_type = 'regular'
} | ConvertTo-Json
$meeting = Invoke-RestMethod -Method Post `
  -Uri 'http://127.0.0.1:15480/desktop/v1/meetings/meetings' `
  -Headers $headers -ContentType 'application/json' -Body $body
Invoke-RestMethod `
  -Uri ('http://127.0.0.1:15480/desktop/v1/meetings/meetings/' + $meeting.id) `
  -Headers $headers
Remove-Variable session, headers
```

This write requires Meetings to be enabled and the signed-in staff role to permit it. It is a cross-suite integration example; for this product’s request models, use the complete technical reference below.

### Complete technical contract

Read the [Code API reference](https://townlight.github.io/api/code.html) for every documented operation, request field, constraint, response declaration and source supplement. Download the [OpenAPI JSON](https://townlight.github.io/api/code-openapi.json) for tools. For Station this is the suite-side schema only; its separate service contract is documented in the API supplement. The [reference directory](https://townlight.github.io/reference/index.html) includes configuration/source inventories, dependency declarations, native command contracts, MCP signatures and candidate evidence.

## MCP and automation boundary

No direct product MCP server is exposed by the accepted Townlight desktop or Station boundary in the 1.13.0.3 release. (Unreleased `main` adds an operator-controlled, default-off Agent-Ready MCP endpoint; see [Agent-Ready discovery and operator controls](#agent-ready-discovery-and-operator-controls).) Do not configure an invented `townlight mcp` command or assume an AI client has staff permissions. The integration surfaces for this beta are native IPC, the documented HTTP APIs, source bundle imports, exact exports and the existing Station CLI.

The bundled transcription code includes a **optional transcription adapter** as a separate source capability. It offers job-based `transcribe_media`, `get_transcript`, `list_jobs`, `get_job_status` and `export_transcript`, and additional tools declared in that adapter. It uses stdio first and optional Streamable HTTP, with the MCP SDK as an optional extra. It is not automatically launched, authenticated as Townlight staff or accepted as a Townlight product MCP deployment. This documentation does not add such a service.

For a transcription client already provisioned separately, an illustrative tool call is:

``` json
{"name":"get_job_status","arguments":{"job_id":"synthetic-existing-job-id"}}
```

Use a job ID returned by that transcription service. This example does not create a Townlight record or bypass its review/Records handoff. The exact optional adapter tool signatures are supplied in the [MCP source reference](https://townlight.github.io/reference/mcp.html). This optional transcription adapter does not turn Station meeting capture into live speech recognition.

## Security and permissions

Use your own named account and save before leaving a screen. A saved draft is durable; unsaved form text may not be. If a write has an unknown result, reopen its record before repeating it.

Read source jurisdiction, dates, citation, version and visibility. A copied source hash identifies exact bytes, not their legal applicability. If a source changes or permission is removed, resolve the source problem rather than substituting stale cached content.

Keep originals and derivatives separate. Review the intended audience before export. A public summary excludes private fields only through the applicable copy contract and your review. A renamed private packet is still private content.

Drafting, review, approval, attachment, export, fulfillment and publication are separate operations. A Townlight workpaper does not itself adopt law, issue a permit, impose a fine or release a records response. The responsible staff member records the applicable decision.

The native session is validated and mapped to a persisted SQL identity. An editable actor/reviewer label is not authentication. Product/module permissions and source visibility apply at the server boundary. Revoked/unavailable authority fails closed for new Station operations; a previous permission result is not a perpetual authorization.

Use protected local folders, account permissions and credential storage. Never include the native session file, database passwords, provider keys or unredacted support bundles in a public issue or generated public documentation. A local public view is not automatically a secured internet deployment. Keep network exposure and real equipment acceptance specific to the chosen beta site.

## Backup recovery and maintenance

Save work and use Core’s canonical **Backup Now** before maintenance. That operation stops writers. Preserve the coherent profile/database/document backup and its receipt, then use **Start** to resume. A source export is not a full backup.

Use **Restore Latest Backup** through the supported controls. If the result says **Restore needs service start**, use **Start**, then **Check**, and reopen a known record. Do not repeat restore merely because services need to start. The [Windows 1.6.0.1 Beta 1 fresh-install acceptance](https://github.com/townlight/townlight/releases/tag/townlight-beta-1) verified that a fulfilled request survived restore and a post-backup marker did not.

Keep Station’s dedicated database and media evidence together in its own backup. Core’s native-profile backup must not be assumed to include an external Station data directory. Stop writers during a coordinated backup. Preserve failed media attempts and logs.

On failure, record the time, selected composition, component/installer versions and exact message. Check System Health for stopped, starting, ready or failed dependencies. Use the existing Retry control after readiness; do not create duplicate business records to refresh a stale view. Share only a redacted diagnostic bundle. Preserve secrets, original evidence, recovery material and unrelated installations.

## Troubleshooting

| Symptom | Likely meaning | Next action |
|----|----|----|
| Workspace absent | Wrong product composition or unavailable canonical runtime. | Check selected composition; activate through Prepare Records; wait for readiness. |
| Cannot sign in / 401 | Missing or expired named account session. | Sign in normally; reopen a Station launch ticket if applicable. |
| Permission denied / 403 | Account, module, source or browser-origin permission. | Ask the authorized administrator to inspect the intended permission; do not invent role headers. |
| Save conflict / 409 | The saved revision, expected source hash or lifecycle changed. | Keep edits, reopen current state and reconcile deliberately. |
| Invalid input / 422 | Required field, format, geometry, source envelope or state is invalid. | Read the field detail and correct the input/source; preserve originals. |
| Service unavailable / 503 | Database, schema, connected source or configuration unavailable. | Inspect System Health and the named dependency. Preserve work; retry only after readiness. |
| Export refused | Missing exact review, approval, audience or source authorization. | Read the refusal and complete the owning product’s explicit decision. |
| Restore needs service start | The snapshot was restored but services have not resumed. | Use Start, then Check and verify a saved record; do not blindly repeat restore. |

## Verified workflows and limits

### Earlier release: Windows 1.6.0.1 Beta 1

The table lists selected synthetic workflows recorded in the original [Windows 1.6.0.1 Beta 1](https://github.com/townlight/townlight/releases/tag/townlight-beta-1) Sandbox run. Station’s later delivery had [separate Windows 1.6.0.1 acceptance](https://github.com/townlight/townlight/releases/tag/townlight-beta-1-station-delivery). The [Windows 1.8.0.1 acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.0.1/ACCEPTANCE-Windows-1.8.0.1.md) recorded the workflows and upgrade path exercised on the previous 1.8.0.1 MSI.

| Product | Recorded result | Precisely exercised |
|----|----|----|
| Code | PASS | Synthetic official source import, exact citation/history/export; proposal into Meetings, recorded adoption and separately codified version; native connection readback. |

The Windows 1.8.0.1 acceptance covered the tested installation paths and selected synthetic workflows, including Boards & Commissions, Contracts, and Procurement. Earlier results applied to their original builds. City field acceptance, physical equipment and network commissioning, Station automatic provisioning, and comprehensive UI and role coverage were outside the 1.8.0.1 checks.

## Terms of service and license

### Scope and status

These terms describe the Townlight Beta 1 software and this documentation package. This public Windows beta is for evaluation. No uptime commitment, support response time, indemnity, data-processing agreement or paid service is created by these documents. A separate signed agreement, if any, governs services it actually provides.

### Software license and rights

Current Townlight-owned code in this release uses the **Apache License, Version 2.0**. Current Townlight-owned documents use **CC BY 4.0**. Both license texts are supplied with this documentation and with the source companion. The licenses govern rights to use, copy, modify and distribute the covered material; these operational terms do not add restrictions to those rights. Historical grants and dependency licenses retain their own terms. CivicCast remains a separate product and is not relicensed by this documentation work.

When distributing covered code, keep the applicable notices and provide the license text and any NOTICE file as the Apache License, Version 2.0 requires. The companion archive identifies the source for this release; a link to a different public branch is not a substitute for the matching source. Read the supplied license for the complete conditions. See the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0.txt) and the [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/).

### Data ownership and access

Importing a document does not transfer its ownership or grant permission to publish it. The operating organization controls its accounts, access decisions, lawful source use, retention and review/release policy. Keep resident information, credentials, private notes and restricted evidence in their authorized locations. Documentation examples contain fictional data. No real city account, credential or record is required to exercise these examples in an isolated test environment.

### Local operation and external processors

The accepted beta workflow is local and uses named staff accounts. Station has separate storage and credentials. Configure backup destinations and optional model/network providers deliberately. A configured external provider may receive submitted prompts, images or audio according to that configuration and provider’s terms; this documentation does not promise that every optional configuration is offline. An email outbox or local public view does not establish external delivery or an internet deployment. This static documentation site has no analytics, account collection or remote font dependency.

### Staff decisions and source applicability

Staff verify the jurisdiction, source currency, permissions, citations and proposed audience. Model output and generated guidance require review. No draft is automatically an official legal interpretation, zoning determination, permit approval, fee assessment, enforcement notice or records-release decision. Official permit fee authority remains with the adopted source and responsible organization; imported amounts do not become a new authoritative calculation.

### Beta operation and recovery

For an existing city, make and verify a backup, close Townlight, run the signed Windows 1.13.0.3 MSI, then reopen Townlight under the same Windows account and existing profile. Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. See the [acceptance record](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md).

### Warranty and liability

The covered software’s warranty and liability conditions are those in sections 7 and 8 of the supplied Apache License, Version 2.0 and any applicable separate written undertaking. This documentation creates no additional warranty or limitation beyond those terms. Third-party software is subject to its retained license notices. Nothing here removes rights that applicable law makes nonwaivable.

### Support and incident reporting

Use the project’s existing SUPPORT and SECURITY guidance for its matching repository. Report reproducible behavior with the version, operation and redacted logs. Do not put credentials, resident records or unredacted evidence in a public issue. Coordinate sensitive reports through the channel designated in SECURITY. No new support address or service commitment is invented here.

### Ending a beta exercise and document changes

When an organization ends testing, it controls retention/export and removes access according to its policy. Uninstall may retain data; back up and inspect the selected removal options. Ending an exercise does not revoke rights already granted by the license. Later software/documentation versions must identify their changed release and scope; historical receipts retain their original identities. These terms do not claim that a city has accepted a contract merely by reading a manual.

## Glossary

| Term | Meaning |
|----|----|
| Approval | An explicit authorized decision on the saved text/artifact. It is separate from saving or attachment. |
| Canonical record | The owning product’s retained identity and saved version, rather than an editable copied label. |
| Composition | The selected set of desktop modules; the profile labeled Townlight Inspections candidate (it installs all 23 modules) is the profile Windows 1.13.0.3 installs. |
| Corresponding source | The source/build material matching the delivered covered program, subject to its license. |
| Derivative / Records copy | A separately prepared document with its own intended audience and hash. |
| Hash / SHA256 | A fingerprint of exact bytes. It detects change; it does not establish legal authority. |
| Idempotency | Repeating the same identified request has the same intended effect; changing its payload can be refused. |
| IPC | The native desktop command boundary between its browser interface and Rust host. |
| MCP | Model Context Protocol; no direct Townlight product server is enabled by the 1.13.0.3 release (unreleased `main` adds an operator-controlled, default-off Agent-Ready MCP endpoint; see [Agent-Ready discovery and operator controls](#agent-ready-discovery-and-operator-controls)). |
| Original | Retained source bytes. A reviewed derivative does not replace them. |
| Provenance | Source, version, date, actor and relationship information retained with evidence. |
| Revision | An immutable saved version. Later edits do not inherit an earlier review automatically. |
| Snapshot | A fixed audience-specific copy tied to a source/reviewed revision. |
| Station | Townlight’s separate media boundary using a pinned CivicCast-derived engine; standalone CivicCast remains separate. |

## Alphabetical subject index

- **Accounts and authentication** — [Security and permissions](https://townlight.github.io/manuals/code.html#security-and-permissions).
- **License and source** — [Terms of service and license](https://townlight.github.io/manuals/code.html#terms-of-service-and-license).
- **API contracts** — [API and integration examples](https://townlight.github.io/manuals/code.html#api-and-integration-examples).
- **Architecture** — [Architecture](https://townlight.github.io/manuals/code.html#architecture).
- **Backup** — [Backup recovery and maintenance](https://townlight.github.io/manuals/code.html#backup-recovery-and-maintenance).
- **Beta version** — [Beta identity](https://townlight.github.io/manuals/code.html#beta-identity).
- **Configuration** — [Configuration and administration](https://townlight.github.io/manuals/code.html#configuration-and-administration).
- **Evidence and acceptance** — [Verified workflows and limits](https://townlight.github.io/manuals/code.html#verified-workflows-and-limits).
- **Fees and official decisions** — [Terms of service and license](https://townlight.github.io/manuals/code.html#terms-of-service-and-license).
- **First run** — [First run](https://townlight.github.io/manuals/code.html#first-run).
- **Handoffs and audience** — [Connected workflows](https://townlight.github.io/manuals/code.html#connected-workflows).
- **MCP** — [MCP and automation boundary](https://townlight.github.io/manuals/code.html#mcp-and-automation-boundary).
- **Originals and provenance** — [Security and permissions](https://townlight.github.io/manuals/code.html#security-and-permissions).
- **Recovery** — [Backup recovery and maintenance](https://townlight.github.io/manuals/code.html#backup-recovery-and-maintenance).
- **Staff procedures** — [Daily workflow](https://townlight.github.io/manuals/code.html#daily-workflow).
- **Station configuration** — [Configuration and administration](https://townlight.github.io/manuals/code.html#configuration-and-administration).
- **Technical stack** — [Technical specifications](https://townlight.github.io/manuals/code.html#technical-specifications).
- **Troubleshooting** — [Troubleshooting](https://townlight.github.io/manuals/code.html#troubleshooting).

### Operating subject links

- **Ask against an actual retained section** — [Ask against an actual retained section](https://townlight.github.io/manuals/code.html#ask-against-an-actual-retained-section).
- **Cited questions summaries and local synchronization** — [Cited questions summaries and local synchronization](https://townlight.github.io/manuals/code.html#cited-questions-summaries-and-local-synchronization).
- **Draft and approve an explanatory summary** — [Draft and approve an explanatory summary](https://townlight.github.io/manuals/code.html#draft-and-approve-an-explanatory-summary).
- **Operate the existing local codifier contract** — [Operate the existing local codifier contract](https://townlight.github.io/manuals/code.html#operate-the-existing-local-codifier-contract).

## Source and document control

This edition is authored from the immutable corresponding-source companion, the generated installed-domain schema and the retained workflow receipts. The current software versions and signed artifacts are unchanged.

### Workflow subject index

- **Codify separately** — [Daily workflow, step 6](https://townlight.github.io/manuals/code.html#workflow-6).

- **Connect a proposal** — [Daily workflow, step 4](https://townlight.github.io/manuals/code.html#workflow-4).

- **Find the exact section** — [Daily workflow, step 2](https://townlight.github.io/manuals/code.html#workflow-2).

- **Import a source** — [Daily workflow, step 1](https://townlight.github.io/manuals/code.html#workflow-1).

- **Inspect provenance** — [Daily workflow, step 3](https://townlight.github.io/manuals/code.html#workflow-3).

- **Record adoption** — [Daily workflow, step 5](https://townlight.github.io/manuals/code.html#workflow-5).

- **Share the right version** — [Daily workflow, step 7](https://townlight.github.io/manuals/code.html#workflow-7).

- [Source inventory and file hashes](https://townlight.github.io/reference/source-inventory.json)

- [All component metadata](https://townlight.github.io/reference/component-metadata.json)

- [Installed domain OpenAPI](https://townlight.github.io/reference/desktop-domain-openapi.json)

- [Workflow matrix](https://townlight.github.io/reference/workflow-matrix.json)

- [Full code license text](https://www.apache.org/licenses/LICENSE-2.0.txt)


## Source package installation

Use locally built wheels from the exact component sources in the corresponding-source companion and verify their hashes. Do not relabel historical release assets. **Developer and package-maintainer check only.** Installing these Python packages from locally built wheels is a developer/package check;
the signed Windows MSI and its installed acceptance remain separate.

In a new Windows virtual environment, replace the example wheel-directory path
with your locally built wheel directory from the matching pinned source and verify its SHA256 manifest:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
$wheelDir = (Resolve-Path '<built-wheel-directory>').Path
python -m pip install (Join-Path $wheelDir 'townlight_core-1.3.0.dev6-py3-none-any.whl')
python -m pip install (Join-Path $wheelDir 'townlight_code-1.0.11-py3-none-any.whl')
python -c "import townlight_code; from importlib.metadata import version; print(version('townlight-code'))"
```

Expected principal import: `townlight_code`; expected distribution version:
`1.0.11`. For standalone component workflow testing, use a fresh empty database and profile. These component commands do not perform a Windows MSI upgrade. See First run for the supported Windows upgrade.

## License and responsible use

Current owned code is Apache-2.0 and current owned documents are CC BY 4.0. Preserve the full license texts, matching corresponding source, dependency notices and historical grants. Terms of use do not remove license rights. Source imports do not confer permission to publish third-party material. Review all automatic drafts and use the separate owning-product decision before official action. CivicCast remains independent.

## Earlier documentation

Earlier editions are kept for historical reference. They describe their original software and license grants. Use the current manual for Townlight for Windows 1.13.0.3.
