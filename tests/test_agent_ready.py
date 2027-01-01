"""Agent-Ready Standard v1.0 regression tests for Townlight Code."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib import robotparser

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from townlight_core import __version__ as CORE_VERSION
from townlight_core.agent_ready import load_policy_from_env

from townlight_code import __version__
from townlight_code.agent_ready import (
    ENV_PREFIX,
    PUBLIC_ROUTES,
    mount_code_agent_ready,
    require_agent_operator,
    resolve_agent_access_path,
)
from townlight_code.main import app

REPO_ROOT = Path(__file__).resolve().parents[1]
POST_ONLY_PUBLIC_ROUTES = {
    "/api/v1/townlight_code/sections/resolve",
    "/api/v1/townlight_code/questions/answer",
}
OPERATOR_HEADERS = {
    "X-Townlight-Code-Role": "staff",
    "X-Townlight-Code-Actor": "clerk@example.gov",
}
STATIC_ASSET_PATH = "/townlight_code/app/assets/index-C7DZW53C.js"


@pytest.fixture(autouse=True)
def _reset_agent_policy() -> Any:
    store = app.state.agent_access_store
    store.update_policy(
        public_agents_enabled=True,
        ai_training_allowed=False,
        delegated_agents_enabled=False,
        rate_limit_per_minute=60,
    )
    yield
    store.update_policy(
        public_agents_enabled=True,
        ai_training_allowed=False,
        delegated_agents_enabled=False,
        rate_limit_per_minute=60,
    )


def _client(ip: str = "198.51.100.20") -> TestClient:
    return TestClient(app, client=(ip, 50000))


def _operator_client() -> TestClient:
    return TestClient(app, client=("127.0.0.1", 50000))


def test_discovery_endpoints_and_public_openapi() -> None:
    client = _client("198.51.100.21")
    health = client.get("/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "townlight_code"
    assert payload["version"] == __version__
    assert payload["townlight_core"] == CORE_VERSION

    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    robots_text = robots.text
    assert "# ForkCommons Agent-Ready Standard v1.0" in robots_text
    assert "Content-Signal: search=yes, ai-input=yes, ai-train=no" in robots_text
    assert robots_text.index("Allow:") < robots_text.index("Disallow:")

    parser = robotparser.RobotFileParser()
    parser.parse(robots_text.splitlines())
    assert parser.can_fetch("*", "/api/v1/townlight_code/sources/catalog")
    assert parser.can_fetch("*", "/api/v1/townlight_code/sources")
    assert not parser.can_fetch("*", "/api/v1/townlight_code/staff/sources")
    assert not parser.can_fetch("*", "/staff/code")
    assert not parser.can_fetch("*", "/openapi.json")
    assert not parser.can_fetch("*", "/docs")
    assert not parser.can_fetch("*", "/redoc")
    assert not parser.can_fetch("*", "/api/v1/agent/mcp")

    llms = client.get("/llms.txt")
    assert llms.status_code == 200
    assert "Townlight Code" in llms.text
    assert __version__ in llms.text
    for route in PUBLIC_ROUTES:
        assert route in llms.text
    assert "operator controls are API-only on unreleased main; dedicated UI/CLI pending" in llms.text
    assert "Policy changes and token administration" in llms.text
    assert "Municipal publication windows" not in llms.text
    assert "host module supplies operator UI controls" not in llms.text
    assert "Static web assets under `/townlight_code/app/assets/`" in llms.text
    assert "asset files stay available" in llms.text
    assert "Turning public agent access off also returns 403" in llms.text

    public_openapi = client.get("/api/v1/public/openapi.json")
    assert public_openapi.status_code == 200
    schema = public_openapi.json()
    expected_public_paths = set(PUBLIC_ROUTES) - POST_ONLY_PUBLIC_ROUTES
    assert set(schema["paths"]) == expected_public_paths
    assert "securitySchemes" not in schema.get("components", {})
    for item in schema["paths"].values():
        for operation in item.values():
            assert "security" not in operation
    for private_path in (
        "/api/v1/townlight_code/sources",
        "/api/v1/townlight_code/titles",
        "/api/v1/townlight_code/chapters",
        "/api/v1/townlight_code/sections",
        "/api/v1/townlight_code/sections/{section_id}/versions",
        "/api/v1/townlight_code/sources/{source_id}/transitions",
        "/api/v1/townlight_code/staff/sources",
        "/staff/sources",
        "/api/v1/agent/policy",
    ):
        assert private_path not in schema["paths"], private_path

    full_paths = app.openapi()["paths"]
    for route in PUBLIC_ROUTES:
        assert route in full_paths, f"runtime app missing public route {route}"

    for docs_path in ("/openapi.json", "/docs", "/redoc"):
        assert client.get(docs_path).status_code == 404, docs_path

    static_llms = (REPO_ROOT / "docs" / "llms.txt").read_text(encoding="utf-8")
    static_api = (REPO_ROOT / "docs" / "AGENT-API.md").read_text(encoding="utf-8")
    for route in PUBLIC_ROUTES:
        assert route in static_llms
        assert route in static_api
    assert "Municipal publication windows" not in static_llms
    assert "Policy changes and token administration" in static_llms
    assert "Static web assets under `/townlight_code/app/assets/`" in static_llms
    assert "asset files stay available" in static_llms
    assert "Turning public agent access off also returns 403" in static_llms
    assert "townlight_core" in static_api
    assert "1.3.0.dev7" in static_api
    assert "townlight_code-agent-access" in static_api
    assert "TOWNLIGHT_CODE_TRUSTED_PROXIES" in static_api

    manifest = json.loads((REPO_ROOT / "install-manifest.json").read_text(encoding="utf-8"))
    assert manifest["product"] == "Townlight Code"
    assert manifest["version"] == "1.13.0.3"
    assert manifest["agent_readiness_level"] == 1
    assert manifest["unreleased_main_level"] == 3
    assert manifest["public_endpoints"]["api_base"] == "/api/v1/townlight_code"
    windows = manifest["platforms"][0]
    assert "townlight-windows-v1.13.0.3" in windows["download_url"]
    assert "townlight-windows-v1.13.0.3" in windows["checksums_url"]
    assert "-PassThru" in windows["headless_bootstrap"]
    assert "exit $p.ExitCode" in windows["headless_bootstrap"]
    assert (
        "API docs (/openapi.json, /docs, /redoc) are disabled (not served); "
        "agent tokens blocked on those paths"
    ) in manifest["human_only_gates"]


def test_public_agents_off_switch_and_staff_routes_still_work() -> None:
    public_client = _client("198.51.100.22")
    operator_client = _operator_client()
    assert public_client.get("/townlight_code").status_code == 200
    assert public_client.get("/api/v1/townlight_code/sources/catalog").status_code == 200
    assert public_client.get("/api/v1/townlight_code/sources").status_code == 200
    assert public_client.get(STATIC_ASSET_PATH).status_code == 200

    policy = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"public_agents_enabled": False},
    )
    assert policy.status_code == 200, policy.text
    assert policy.json()["public_agents_enabled"] is False

    robots = public_client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Content-Signal: search=no, ai-input=no, ai-train=no" in robots.text
    assert "Disallow: /" in robots.text

    for path in (
        "/llms.txt",
        "/api/v1/public/openapi.json",
        "/townlight_code",
        "/townlight_code/search",
        "/townlight_code/sections/13.40.020",
        "/api/v1/townlight_code/sources/catalog",
        "/api/v1/townlight_code/sources",
        "/api/v1/townlight_code/search?q=livestock",
        "/api/v1/townlight_code/popular-questions",
    ):
        response = public_client.get(path)
        assert response.status_code == 403, path
        assert response.json()["error"]["code"] == "public_agents_disabled"

    assert public_client.get("/health").status_code == 200
    # Static assets stay available when the public-agent OFF switch is off so the
    # public lookup page shell and its scripts/styles still load.
    assert public_client.get(STATIC_ASSET_PATH).status_code == 200

    # Staff routes remain reachable with a human staff session when public agents are off.
    staff_sources = operator_client.get(
        "/api/v1/townlight_code/staff/sources",
        headers=OPERATOR_HEADERS,
    )
    assert staff_sources.status_code == 200, staff_sources.text

    # POST /api/v1/townlight_code/sources shares a path with public GET /sources but is
    # staff-only and must not be blocked by the public-agent OFF switch (it reaches the
    # route's own auth/body validation instead of public_agents_disabled).
    staff_create = operator_client.post(
        "/api/v1/townlight_code/sources",
        headers=OPERATOR_HEADERS,
        json={},
    )
    assert staff_create.status_code in {401, 422}, staff_create.text
    assert "public_agents_disabled" not in staff_create.text


def test_public_rate_limit_and_health_exemption() -> None:
    operator_client = _operator_client()
    policy = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"rate_limit_per_minute": 1},
    )
    assert policy.status_code == 200

    client = _client("198.51.100.23")
    first = client.get("/api/v1/townlight_code/sources/catalog")
    assert first.status_code == 200
    second = client.get("/api/v1/townlight_code/sources/catalog")
    assert second.status_code == 429
    assert int(second.headers["retry-after"]) >= 1
    assert second.json()["error"]["code"] == "public_rate_limited"
    assert client.get("/health").status_code == 200
    assert client.get("/robots.txt").status_code == 200
    assert client.get(STATIC_ASSET_PATH).status_code == 200

    # Discovery, public routes, and legacy GET /sources share one per-client bucket.
    for path in (
        "/api/v1/townlight_code/sources",
        "/llms.txt",
        "/api/v1/public/openapi.json",
    ):
        limited = client.get(path)
        assert limited.status_code == 429, path
        assert int(limited.headers["retry-after"]) >= 1
        assert limited.json()["error"]["code"] == "public_rate_limited"

    # A different client address gets its own bucket.
    other = _client("198.51.100.29")
    assert other.get("/api/v1/townlight_code/sources").status_code == 200
    other_limited = other.get("/api/v1/townlight_code/sources")
    assert other_limited.status_code == 429
    assert other_limited.json()["error"]["code"] == "public_rate_limited"


def test_delegated_mcp_lifecycle_audit_and_revocation() -> None:
    operator_client = _operator_client()
    minted = operator_client.post(
        "/api/v1/agent/tokens",
        headers=OPERATOR_HEADERS,
        json={"name": "code-test-agent", "scopes": ["read"]},
    )
    assert minted.status_code == 201, minted.text
    token = minted.json()["bearer_token"]
    token_id = minted.json()["token"]["id"]
    agent_headers = {"Authorization": f"Bearer {token}"}
    agent_client = _client("198.51.100.24")

    disabled = agent_client.post(
        "/api/v1/agent/mcp",
        headers=agent_headers,
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert disabled.status_code == 403
    assert disabled.json()["error"]["code"] == "delegated_agents_disabled"

    enabled = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"delegated_agents_enabled": True},
    )
    assert enabled.status_code == 200

    init = agent_client.post(
        "/api/v1/agent/mcp",
        headers=agent_headers,
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert init.status_code == 200
    assert init.json()["result"]["serverInfo"]["name"] == "Townlight Code"

    notified = agent_client.post(
        "/api/v1/agent/mcp",
        headers=agent_headers,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    assert notified.status_code == 202

    tools = agent_client.post(
        "/api/v1/agent/mcp",
        headers=agent_headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    tool_names = {tool["name"] for tool in tools.json()["result"]["tools"]}
    assert {"code_health", "code_public_sources"} <= tool_names

    call_health = agent_client.post(
        "/api/v1/agent/mcp",
        headers=agent_headers,
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "code_health", "arguments": {}},
        },
    )
    assert call_health.status_code == 200
    health_payload = json.loads(call_health.json()["result"]["content"][0]["text"])
    assert health_payload["status"] == "ok"
    assert health_payload["version"] == __version__
    assert health_payload["townlight_core"] == CORE_VERSION

    call_sources = agent_client.post(
        "/api/v1/agent/mcp",
        headers=agent_headers,
        json={
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "code_public_sources", "arguments": {}},
        },
    )
    assert call_sources.status_code == 200
    sources_payload = json.loads(call_sources.json()["result"]["content"][0]["text"])
    assert isinstance(sources_payload["sources"], list)

    for _ in range(5):
        ping = agent_client.post(
            "/api/v1/agent/mcp",
            headers=agent_headers,
            json={"jsonrpc": "2.0", "id": 5, "method": "ping"},
        )
        assert ping.status_code == 200

    audit = operator_client.get("/api/v1/agent/audit", headers=OPERATOR_HEADERS)
    assert audit.status_code == 200
    audit_payload = audit.json()
    assert audit_payload["ping_count"] >= 5
    entries = audit_payload["entries"]
    assert any(entry["path_or_tool"] == "mcp:tool:code_health" for entry in entries)
    assert any(entry["path_or_tool"] == "mcp:tool:code_public_sources" for entry in entries)
    for entry in entries:
        assert {"token_id", "token_name", "method", "path_or_tool", "outcome", "status_code"} <= set(
            entry
        )

    tokens = operator_client.get("/api/v1/agent/tokens", headers=OPERATOR_HEADERS)
    assert tokens.status_code == 200
    assert token not in tokens.text

    revoked = operator_client.delete(
        f"/api/v1/agent/tokens/{token_id}",
        headers=OPERATOR_HEADERS,
    )
    assert revoked.status_code == 200
    after_revoke = agent_client.post(
        "/api/v1/agent/mcp",
        headers=agent_headers,
        json={"jsonrpc": "2.0", "id": 6, "method": "tools/list"},
    )
    assert after_revoke.status_code == 401
    assert after_revoke.json()["error"]["code"] == "agent_token_revoked"


def test_human_only_gate_blocks_agent_tokens_on_staff_and_write_routes() -> None:
    operator_client = _operator_client()
    minted = operator_client.post(
        "/api/v1/agent/tokens",
        headers=OPERATOR_HEADERS,
        json={"name": "human-gate-agent", "scopes": ["read"]},
    )
    assert minted.status_code == 201
    agent_headers = {"Authorization": f"Bearer {minted.json()['bearer_token']}"}
    agent_client = _client("198.51.100.25")

    for method, path in (
        ("GET", "/staff/sources"),
        ("GET", "/api/v1/townlight_code/staff/sources"),
        ("GET", "/api/v1/townlight_code/staff/operational-state"),
        ("POST", "/api/v1/townlight_code/sources"),
        ("POST", "/api/v1/townlight_code/sources/src-1/transitions"),
        ("POST", "/api/v1/townlight_code/titles"),
        ("POST", "/api/v1/townlight_code/chapters"),
        ("POST", "/api/v1/townlight_code/sections"),
        ("POST", "/api/v1/townlight_code/sections/sec-1/versions"),
        ("GET", "/openapi.json"),
        ("GET", "/docs"),
        ("GET", "/redoc"),
    ):
        response = agent_client.request(
            method,
            path,
            headers=agent_headers,
            json={} if method == "POST" else None,
        )
        assert response.status_code == 403, f"{method} {path} returned {response.status_code}"
        assert response.json()["detail"] == "This operation requires a human operator session."

    # Discovery and public read routes remain reachable with an agent Bearer token.
    for path in (
        "/health",
        "/robots.txt",
        "/llms.txt",
        "/api/v1/public/openapi.json",
        "/api/v1/townlight_code/sources/catalog",
        "/api/v1/townlight_code/sources",
    ):
        assert agent_client.get(path, headers=agent_headers).status_code == 200, path


def test_operator_requires_human_staff_session_in_default_mode() -> None:
    client = _client("198.51.100.26")
    response = client.get("/api/v1/agent/policy")
    assert response.status_code == 403

    app.dependency_overrides[require_agent_operator] = lambda: "clerk@example.gov"
    try:
        allowed = client.get("/api/v1/agent/policy")
        assert allowed.status_code == 200
        assert allowed.json()["public_agents_enabled"] is True
    finally:
        app.dependency_overrides.pop(require_agent_operator, None)


def test_env_policy_typo_fails_closed_and_sidecar_precedence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    policy = load_policy_from_env("TOWNLIGHT_CODE")
    assert policy.public_agents_enabled is True
    assert policy.ai_training_allowed is False
    assert policy.delegated_agents_enabled is False
    assert policy.rate_limit_per_minute == 60

    monkeypatch.setenv("TOWNLIGHT_CODE_PUBLIC_AGENTS_ENABLED", "tru")
    typo_policy = load_policy_from_env("TOWNLIGHT_CODE")
    assert typo_policy.public_agents_enabled is False

    override = tmp_path / "override.json"
    monkeypatch.setenv("TOWNLIGHT_CODE_AGENT_ACCESS_PATH", str(override))
    assert resolve_agent_access_path() == override

    monkeypatch.delenv("TOWNLIGHT_CODE_AGENT_ACCESS_PATH")
    profile_root = tmp_path / "profile"
    monkeypatch.setenv("TOWNLIGHT_PROFILE_ROOT", str(profile_root))
    assert resolve_agent_access_path() == profile_root / "agent-access" / "townlight-code.json"

    monkeypatch.delenv("TOWNLIGHT_PROFILE_ROOT")
    monkeypatch.setenv("TOWNLIGHT_CODE_TESTING", "1")
    testing_path = resolve_agent_access_path()
    assert testing_path.parent.name == "townlight-agent-access"
    assert testing_path.name.startswith("townlight-code-")

    monkeypatch.delenv("TOWNLIGHT_CODE_TESTING")
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    if os.name == "nt":
        assert resolve_agent_access_path().name == "townlight-code.json"


def test_mount_uses_townlight_code_env_prefix_for_default_policy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert ENV_PREFIX == "TOWNLIGHT_CODE"
    monkeypatch.setenv("TOWNLIGHT_CODE_AGENT_ACCESS_PATH", str(tmp_path / "agent-access.json"))
    monkeypatch.setenv("TOWNLIGHT_CODE_PUBLIC_AGENTS_ENABLED", "false")
    monkeypatch.setenv("TOWNLIGHT_CODE_AI_TRAINING_ALLOWED", "true")
    monkeypatch.setenv("TOWNLIGHT_CODE_DELEGATED_AGENTS_ENABLED", "true")
    monkeypatch.setenv("TOWNLIGHT_CODE_AGENT_RATE_LIMIT_PER_MINUTE", "17")

    fresh_app = FastAPI()
    store = mount_code_agent_ready(fresh_app)
    policy = store.policy()
    assert policy.public_agents_enabled is False
    assert policy.ai_training_allowed is True
    assert policy.delegated_agents_enabled is True
    assert policy.rate_limit_per_minute == 17

    # A different prefix must not pick up TOWNLIGHT_CODE_* values.
    other = load_policy_from_env("OTHER_MODULE")
    assert other.public_agents_enabled is True
    assert other.ai_training_allowed is False
    assert other.delegated_agents_enabled is False
    assert other.rate_limit_per_minute == 60


def test_mcp_and_public_sources_exclude_staff_only_sources(
    monkeypatch: pytest.MonkeyPatch, suite_staff_headers: Callable[..., dict[str, str]]
) -> None:
    import townlight_code.main as main_module
    from townlight_code.source_registry import SourceRegistryStore

    monkeypatch.delenv("TOWNLIGHT_CODE_SOURCE_REGISTRY_DB_URL", raising=False)
    monkeypatch.setattr(main_module, "SOURCE_STORE", SourceRegistryStore())
    operator_client = _operator_client()
    created = operator_client.post(
        "/api/v1/townlight_code/sources",
        headers=suite_staff_headers(),
        json={
            "name": "Internal Staff Notes",
            "publisher": "City of Portland",
            "source_type": "official_docx_export",
            "source_category": "internal_staff_notes",
            "file_reference": "staff/source-review.docx",
            "status": "draft",
        },
    )
    assert created.status_code == 201, created.text
    source_id = created.json()["source_id"]
    assert created.json()["public_visible"] is False

    public_client = _client("198.51.100.27")
    public_sources = public_client.get("/api/v1/townlight_code/sources")
    assert public_sources.status_code == 200
    assert all(item["source_id"] != source_id for item in public_sources.json()["sources"])

    minted = operator_client.post(
        "/api/v1/agent/tokens",
        headers=OPERATOR_HEADERS,
        json={"name": "staff-source-filter-agent", "scopes": ["read"]},
    )
    assert minted.status_code == 201, minted.text
    enabled = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"delegated_agents_enabled": True},
    )
    assert enabled.status_code == 200
    agent_client = _client("198.51.100.28")
    call_sources = agent_client.post(
        "/api/v1/agent/mcp",
        headers={"Authorization": f"Bearer {minted.json()['bearer_token']}"},
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "code_public_sources", "arguments": {}},
        },
    )
    assert call_sources.status_code == 200
    payload = json.loads(call_sources.json()["result"]["content"][0]["text"])
    assert all(item["source_id"] != source_id for item in payload["sources"])


def test_root_path_prefix_enforces_public_policy_and_mcp() -> None:
    operator_client = _operator_client()
    minted = operator_client.post(
        "/api/v1/agent/tokens",
        headers=OPERATOR_HEADERS,
        json={"name": "root-path-agent", "scopes": ["read"]},
    )
    assert minted.status_code == 201, minted.text
    token = minted.json()["bearer_token"]
    enabled = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"delegated_agents_enabled": True, "public_agents_enabled": False},
    )
    assert enabled.status_code == 200

    prefixed = TestClient(app, client=("198.51.100.30", 50000), root_path="/code")
    off_sources = prefixed.get("/code/api/v1/townlight_code/sources")
    assert off_sources.status_code == 403
    assert off_sources.json()["error"]["code"] == "public_agents_disabled"

    mcp = prefixed.post(
        "/code/api/v1/agent/mcp",
        headers={"Authorization": f"Bearer {token}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert mcp.status_code == 200, mcp.text
    assert {tool["name"] for tool in mcp.json()["result"]["tools"]} == {
        "code_health",
        "code_public_sources",
    }


def test_trusted_proxy_isolates_resident_public_rate_limit_buckets() -> None:
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    operator_client = _operator_client()
    policy = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"rate_limit_per_minute": 1},
    )
    assert policy.status_code == 200

    proxied = ProxyHeadersMiddleware(app, trusted_hosts=["172.30.0.1"])
    gateway_client = TestClient(proxied, client=("172.30.0.1", 50000))
    resident_a = gateway_client.get(
        "/api/v1/townlight_code/sources/catalog",
        headers={"X-Forwarded-For": "203.0.113.10"},
    )
    assert resident_a.status_code == 200
    resident_b = gateway_client.get(
        "/api/v1/townlight_code/sources/catalog",
        headers={"X-Forwarded-For": "203.0.113.11"},
    )
    assert resident_b.status_code == 200
    resident_a_again = gateway_client.get(
        "/api/v1/townlight_code/sources/catalog",
        headers={"X-Forwarded-For": "203.0.113.10"},
    )
    assert resident_a_again.status_code == 429
    assert resident_a_again.json()["error"]["code"] == "public_rate_limited"

    # An untrusted peer cannot rotate X-Forwarded-For to get fresh buckets.
    untrusted = TestClient(proxied, client=("198.51.100.40", 50000))
    first = untrusted.get(
        "/api/v1/townlight_code/sources/catalog",
        headers={"X-Forwarded-For": "203.0.113.20"},
    )
    assert first.status_code == 200
    second = untrusted.get(
        "/api/v1/townlight_code/sources/catalog",
        headers={"X-Forwarded-For": "203.0.113.21"},
    )
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "public_rate_limited"


def test_staff_trusted_headers_reject_forwarded_loopback_claim() -> None:
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    proxied = ProxyHeadersMiddleware(app, trusted_hosts=["172.30.0.1"])
    gateway_client = TestClient(proxied, client=("172.30.0.1", 50000))
    spoofed = gateway_client.get(
        "/api/v1/townlight_code/staff/sources",
        headers=[*OPERATOR_HEADERS.items(), ("X-Forwarded-For", "127.0.0.1")],
    )
    assert spoofed.status_code == 403, spoofed.text
    assert "loopback" in spoofed.text.lower()

    # Duplicate blank then loopback headers are joined by Uvicorn; presence alone must
    # trigger the guard even when the first header value is blank.
    blank_then_loopback = gateway_client.get(
        "/api/v1/townlight_code/staff/sources",
        headers=[
            *OPERATOR_HEADERS.items(),
            ("X-Forwarded-For", ""),
            ("X-Forwarded-For", "127.0.0.1"),
        ],
    )
    assert blank_then_loopback.status_code == 403, blank_then_loopback.text
    assert "loopback" in blank_then_loopback.text.lower()

    # Direct loopback trusted-header access without X-Forwarded-For still works.
    direct = _operator_client().get(
        "/api/v1/townlight_code/staff/sources",
        headers=OPERATOR_HEADERS,
    )
    assert direct.status_code == 200, direct.text


def test_head_requests_enforce_public_policy_and_rate_limit() -> None:
    operator_client = _operator_client()
    client = _client("198.51.100.31")
    policy = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"rate_limit_per_minute": 1},
    )
    assert policy.status_code == 200

    first = client.head("/api/v1/townlight_code/sources")
    assert first.status_code == 200
    second = client.head("/api/v1/townlight_code/sources")
    assert second.status_code == 429
    assert int(second.headers["retry-after"]) >= 1

    off = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"public_agents_enabled": False, "rate_limit_per_minute": 60},
    )
    assert off.status_code == 200
    off_head = client.head("/api/v1/townlight_code/sources")
    assert off_head.status_code == 403


class _UvicornRootPath:
    """Simulate uvicorn setting scope['path'] = root_path + request path."""

    def __init__(self, target_app: Any, root_path: str) -> None:
        self.app = target_app
        self.root_path = root_path

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            scope = dict(scope)
            scope["root_path"] = self.root_path
            scope["path"] = self.root_path + scope["path"]
        await self.app(scope, receive, send)


def test_trailing_newline_path_cannot_bypass_public_policy_or_rate_limit() -> None:
    operator_client = _operator_client()
    off = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"public_agents_enabled": False},
    )
    assert off.status_code == 200

    client = _client("198.51.100.81")
    for path in (
        "/townlight_code%0A",
        "/llms.txt%0A",
        "/api/v1/public/openapi.json%0A",
    ):
        response = client.get(path)
        assert response.status_code == 403, path
        assert response.json()["error"]["code"] == "public_agents_disabled"
    for path, payload in (
        ("/api/v1/townlight_code/sections/resolve", {"consumer_module": "townlight-zoning"}),
        ("/api/v1/townlight_code/questions/answer", {"question": "backyard chickens"}),
    ):
        response = client.post(path + "%0A", json=payload)
        assert response.status_code == 403, path
        assert response.json()["error"]["code"] == "public_agents_disabled"

    enabled = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"public_agents_enabled": True, "rate_limit_per_minute": 1},
    )
    assert enabled.status_code == 200
    app.state.public_rate_limiter.reset()

    limited_client = _client("198.51.100.82")
    first = limited_client.post(
        "/api/v1/townlight_code/sections/resolve%0A",
        json={"consumer_module": "townlight-zoning"},
    )
    assert first.status_code != 429, first.text
    for _ in range(2):
        limited = limited_client.post(
            "/api/v1/townlight_code/sections/resolve%0A",
            json={"consumer_module": "townlight-zoning"},
        )
        assert limited.status_code == 429, limited.text
        assert limited.json()["error"]["code"] == "public_rate_limited"

    other = _client("198.51.100.83")
    first_page = other.get("/townlight_code%0A")
    assert first_page.status_code in {200, 404}, first_page.text
    second_page = other.get("/townlight_code%0A")
    assert second_page.status_code == 429
    assert second_page.json()["error"]["code"] == "public_rate_limited"


def test_trailing_slash_root_path_enforces_public_policy_rate_limit_and_mcp() -> None:
    operator_client = _operator_client()
    minted = operator_client.post(
        "/api/v1/agent/tokens",
        headers=OPERATOR_HEADERS,
        json={"name": "trailing-slash-root-agent", "scopes": ["read"]},
    )
    assert minted.status_code == 201, minted.text
    token = minted.json()["bearer_token"]
    off = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"delegated_agents_enabled": True, "public_agents_enabled": False},
    )
    assert off.status_code == 200

    prefixed = TestClient(app, client=("198.51.100.84", 50000), root_path="/code/")
    for path in (
        "/code//townlight_code",
        "/code//llms.txt",
        "/code//api/v1/public/openapi.json",
    ):
        response = prefixed.get(path)
        assert response.status_code == 403, (path, response.text)
        assert response.json()["error"]["code"] == "public_agents_disabled"
    for path, payload in (
        ("/api/v1/townlight_code/sections/resolve", {"consumer_module": "townlight-zoning"}),
        ("/api/v1/townlight_code/questions/answer", {"question": "backyard chickens"}),
    ):
        response = prefixed.post("/code/" + path, json=payload)
        assert response.status_code == 403, (path, response.text)
        assert response.json()["error"]["code"] == "public_agents_disabled"

    mcp = prefixed.post(
        "/code//api/v1/agent/mcp",
        headers={"Authorization": f"Bearer {token}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert mcp.status_code == 200, mcp.text
    assert {tool["name"] for tool in mcp.json()["result"]["tools"]} == {
        "code_health",
        "code_public_sources",
    }

    enabled = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"public_agents_enabled": True, "rate_limit_per_minute": 1},
    )
    assert enabled.status_code == 200
    app.state.public_rate_limiter.reset()
    limited = TestClient(app, client=("198.51.100.85", 50000), root_path="/code/")
    first = limited.post(
        "/code//api/v1/townlight_code/sections/resolve",
        json={"consumer_module": "townlight-zoning"},
    )
    assert first.status_code != 429, first.text
    for _ in range(2):
        blocked = limited.post(
            "/code//api/v1/townlight_code/sections/resolve",
            json={"consumer_module": "townlight-zoning"},
        )
        assert blocked.status_code == 429, blocked.text
        assert blocked.json()["error"]["code"] == "public_rate_limited"


def test_odd_root_path_values_enforce_public_policy_and_rate_limit() -> None:
    operator_client = _operator_client()
    off = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"public_agents_enabled": False},
    )
    assert off.status_code == 200

    for index, root_path in enumerate(("code", "code/", "//code")):
        wrapped = _UvicornRootPath(app, root_path)
        client = TestClient(wrapped, client=(f"198.51.100.{88 + index}", 50000))
        for path in ("/", "/townlight_code", "/llms.txt", "/api/v1/public/openapi.json"):
            response = client.get(path)
            assert response.status_code == 403, (root_path, path, response.text)
            assert response.json()["error"]["code"] == "public_agents_disabled"

    enabled = operator_client.put(
        "/api/v1/agent/policy",
        headers=OPERATOR_HEADERS,
        json={"public_agents_enabled": True, "rate_limit_per_minute": 1},
    )
    assert enabled.status_code == 200
    app.state.public_rate_limiter.reset()
    for index, root_path in enumerate(("code", "code/", "//code")):
        wrapped = _UvicornRootPath(app, root_path)
        client = TestClient(wrapped, client=(f"198.51.100.{91 + index}", 50000))
        first = client.get("/townlight_code")
        assert first.status_code == 200, (root_path, first.text)
        second = client.get("/townlight_code")
        assert second.status_code == 429, (root_path, second.text)
        assert second.json()["error"]["code"] == "public_rate_limited"
