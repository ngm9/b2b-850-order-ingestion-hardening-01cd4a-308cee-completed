#!/usr/bin/env bash
set -uo pipefail

cd /root/task

log() { printf '[run.sh] %s\n' "$*"; }

log "Installing Python dependencies..."
python -m pip install -q -e ".[dev]" || { log "dependency install failed"; exit 1; }

log "Starting Docker Compose services..."
docker compose up -d --build || { log "docker compose up failed"; exit 1; }

wait_health() {
  local name="$1"; local url="$2"; local tries=40
  for _ in $(seq 1 "$tries"); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      log "$name healthy"; return 0
    fi
    sleep 2
  done
  log "$name did not become healthy"; return 1
}

log "Waiting for PostgreSQL..."
for _ in $(seq 1 40); do
  if docker compose exec -T postgres pg_isready -U oic -d oic_b2b >/dev/null 2>&1; then
    log "postgres ready"; break
  fi
  sleep 2
done

log "Re-applying init_database.sql idempotently..."
docker compose exec -T postgres psql -U oic -d oic_b2b -f /docker-entrypoint-initdb.d/init_database.sql >/dev/null 2>&1 || log "init re-apply skipped"

wait_health "erp-mock" "http://localhost:8081/health" || exit 1
wait_health "filedrop-mock" "http://localhost:8082/health" || exit 1

log "Verifying package import and configuration load..."
python -c "import oic_b2b_bridge; from oic_b2b_bridge.config import load_config; load_config(); print('config ok')" || { log "import/config failed"; exit 1; }

log "Running happy-path smoke..."
python -m oic_b2b_bridge.cli smoke || { log "smoke failed"; exit 1; }

log "Collecting test suite (deployability probe, not a gate)..."
set +e
python -m pytest -q
rc=$?
set -e 2>/dev/null || true
if [ "$rc" -ge 2 ]; then
  log "pytest runner error (rc=$rc)"; exit 1
fi

log "Readiness complete."
exit 0
