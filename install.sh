#!/usr/bin/env bash
# Townlight Code Linux installer (twin of install.ps1 in Townlight Meetings).
# Checks Docker, prepares .env from docker.env.example with a generated
# database password, starts Docker Compose, waits for health, prints the URL.
set -euo pipefail

NO_OPEN=0
DRY_RUN=0

usage() {
    cat <<'EOF'
Usage: ./install.sh [--no-open] [--dry-run]

  --no-open   Accepted for parity with install.ps1; ignored (no browser is opened on Linux).
  --dry-run   Run every check and print what would be done; writes no .env and starts nothing.
  -h, --help  Show this help.
EOF
}

for arg in "$@"; do
    case "$arg" in
        --no-open) NO_OPEN=1 ;;
        --dry-run) DRY_RUN=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $arg" >&2; usage >&2; exit 2 ;;
    esac
done
: "$NO_OPEN"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_PATH="$ROOT_DIR/.env"
TEMPLATE_PATH="$ROOT_DIR/docker.env.example"
PASSWORD_PLACEHOLDER="townlight_code-local-only"

step() {
    echo
    echo "==> $1"
}

fail() {
    echo "ERROR: $1" >&2
    exit 1
}

require_command() {
    local command="$1"
    local fix="$2"
    if ! command -v "$command" >/dev/null 2>&1; then
        fail "$command was not found. $fix"
    fi
}

new_hex_secret() {
    if command -v openssl >/dev/null 2>&1; then
        openssl rand -hex 24
    else
        od -An -N24 -tx1 /dev/urandom | tr -d ' \n'
    fi
}

read_env_value() {
    local name="$1"
    local default="$2"
    local line value
    if [[ ! -f "$ENV_PATH" ]]; then
        printf '%s' "$default"
        return
    fi
    line="$(grep -m1 -E "^${name}=" "$ENV_PATH" || true)"
    if [[ -n "$line" ]]; then
        value="${line#*=}"
        value="${value%$'\r'}"
        value="${value#"${value%%[![:space:]]*}"}"
        value="${value%"${value##*[![:space:]]}"}"
        if [[ -n "$value" ]]; then
            printf '%s' "$value"
            return
        fi
    fi
    printf '%s' "$default"
}

http_status() {
    local url="$1"
    if command -v curl >/dev/null 2>&1; then
        curl -s -o /dev/null -w '%{http_code}' --max-time 4 "$url" || true
    elif command -v wget >/dev/null 2>&1; then
        wget -S -O /dev/null --timeout=4 "$url" 2>&1 | awk 'toupper($1) ~ /^HTTP\// {code=$2} END {print code}' || true
    else
        printf ''
    fi
}

wait_http() {
    local url="$1"
    local name="$2"
    local attempts=45
    local i code
    for ((i = 1; i <= attempts; i++)); do
        code="$(http_status "$url")"
        if [[ "$code" =~ ^[0-9]+$ ]] && ((code >= 200 && code < 400)); then
            echo "$name is responding at $url"
            return 0
        fi
        if ((i == attempts)); then
            fail "$name did not respond at $url. Run 'docker compose ps' and 'docker compose logs api postgres' from $ROOT_DIR for details."
        fi
        sleep 3
    done
}

cd "$ROOT_DIR"

echo "Townlight Code Linux Install or Repair"
echo "This starts the local Docker Compose product stack with seeded demo data by default."
if ((DRY_RUN)); then
    echo "Dry run: checks only; no .env is written and nothing is started."
fi

step "Checking Docker prerequisites"
require_command docker "Install Docker Engine and the Compose plugin: sudo apt update && sudo apt install -y docker.io docker-compose-v2 && sudo usermod -aG docker \"\$USER\", then log out and back in and rerun ./install.sh. See docs/install-linux.md."
docker --version
if ! docker compose version >/dev/null 2>&1; then
    fail "The Docker Compose plugin is missing. On Ubuntu: sudo apt update && sudo apt install -y docker-compose-v2, then rerun ./install.sh. See docs/install-linux.md."
fi
docker compose version
if ! docker info >/dev/null 2>&1; then
    fail "Docker daemon is not reachable. Start Docker (sudo systemctl start docker), make sure your user is in the docker group (log out and back in), then rerun ./install.sh."
fi

step "Preparing local environment file"
if [[ ! -f "$TEMPLATE_PATH" ]]; then
    fail "Missing $TEMPLATE_PATH. Reinstall or repair the Townlight Code package, then rerun this script."
fi
if [[ ! -e "$ENV_PATH" ]]; then
    if ((DRY_RUN)); then
        echo "Dry run: would create .env from docker.env.example with a generated database password."
    else
        if ! grep -qF "POSTGRES_PASSWORD=${PASSWORD_PLACEHOLDER}" "$TEMPLATE_PATH"; then
            fail "Missing POSTGRES_PASSWORD=${PASSWORD_PLACEHOLDER} in $TEMPLATE_PATH. Reinstall or repair the Townlight Code package, then rerun this script."
        fi
        secret="$(new_hex_secret)"
        if [[ ! "$secret" =~ ^[0-9a-f]{48}$ ]]; then
            fail "Could not generate a database password."
        fi
        tmp_env="$(mktemp "$ROOT_DIR/.env.XXXXXX")"
        trap 'rm -f "$tmp_env"' EXIT
        cp "$TEMPLATE_PATH" "$tmp_env"
        sed -i "s/${PASSWORD_PLACEHOLDER}/${secret}/g" "$tmp_env"
        if ! grep -q "^POSTGRES_PASSWORD=${secret}$" "$tmp_env" \
            || ! grep -q "^DATABASE_URL=.*://[^:]*:${secret}@" "$tmp_env" \
            || ! grep -q "^TOWNLIGHT_CODE_SOURCE_REGISTRY_DB_URL=.*://[^:]*:${secret}@" "$tmp_env"; then
            fail "Could not write the generated database password into the new .env. Check $TEMPLATE_PATH, then rerun ./install.sh."
        fi
        chmod 600 "$tmp_env"
        mv "$tmp_env" "$ENV_PATH"
        trap - EXIT
        echo "Created .env from docker.env.example with a generated database password."
    fi
else
    echo ".env already exists; preserving local settings."
fi

api_port="$(read_env_value "TOWNLIGHT_CODE_PORT" "8002")"
seed_mode="$(read_env_value "TOWNLIGHT_CODE_DEMO_SEED" "1")"

echo "Demo seed mode: $seed_mode"

if ((DRY_RUN)); then
    step "Building and starting Townlight Code (dry run)"
    echo "Dry run: would run: docker compose up -d --build"
    echo "Dry run: would check running services with: docker compose ps --status running --services"
    echo "Dry run: would require services: postgres api"
    step "Checking health endpoints (dry run)"
    echo "Dry run: would wait for http://127.0.0.1:${api_port}/health"
    echo
    echo "Dry run complete. Nothing was written or started."
    echo "Web app would be: http://127.0.0.1:${api_port}/townlight_code"
    echo "API health would be: http://127.0.0.1:${api_port}/health"
    exit 0
fi

step "Building and starting Townlight Code"
if ! docker compose up -d --build; then
    fail "Docker Compose did not start every Townlight Code service. Check for port conflicts or a Docker network subnet overlap (set TOWNLIGHT_CODE_DOCKER_SUBNET, TOWNLIGHT_CODE_DOCKER_GATEWAY, and TOWNLIGHT_CODE_TRUSTED_PROXIES together; see docs/install-linux.md Troubleshooting), then run 'docker compose ps' and 'docker compose logs api postgres' from $ROOT_DIR."
fi

running_services="$(docker compose ps --status running --services)" || \
    fail "Could not verify running Docker Compose services. Run 'docker compose ps' from $ROOT_DIR for details."
for required_service in postgres api; do
    if ! grep -qx "$required_service" <<<"$running_services"; then
        fail "Docker Compose service '$required_service' is not running. Check for port conflicts or a Docker network subnet overlap (set TOWNLIGHT_CODE_DOCKER_SUBNET, TOWNLIGHT_CODE_DOCKER_GATEWAY, and TOWNLIGHT_CODE_TRUSTED_PROXIES together; see docs/install-linux.md Troubleshooting), then run 'docker compose ps' and 'docker compose logs $required_service' from $ROOT_DIR."
    fi
done

step "Checking health endpoints"
if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
    fail "curl is needed to check health endpoints. On Ubuntu: sudo apt install curl, then rerun ./install.sh."
fi
wait_http "http://127.0.0.1:${api_port}/health" "Townlight Code API"

echo
echo "Townlight Code is running."
echo "Web app: http://127.0.0.1:${api_port}/townlight_code"
echo "API health: http://127.0.0.1:${api_port}/health"
echo "Stop later with: docker compose down"
