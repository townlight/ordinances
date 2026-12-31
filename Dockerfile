FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl git \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md CHANGELOG.md USER-MANUAL.md LICENSE-CODE LICENSE-DOCS ./
COPY config/core-source.json ./config/core-source.json
COPY scripts/install-core-candidate.py ./scripts/install-core-candidate.py

RUN python -m pip install --upgrade pip build \
    && python scripts/install-core-candidate.py

COPY townlight_code ./townlight_code

RUN python -m pip install .

EXPOSE 8000

CMD ["sh", "-c", "python -m alembic -c townlight_code/migrations/alembic.ini upgrade head && exec python -m uvicorn townlight_code.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=\"${TOWNLIGHT_CODE_TRUSTED_PROXIES:-172.30.0.1}\""]
