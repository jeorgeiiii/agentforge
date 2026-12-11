#!/usr/bin/env bash
# Start Hephaestus on a Mac with one command (development mode):
#   ./dev.sh          Docker services + API + worker + web; Ctrl+C stops the three apps
#   ./dev.sh stop     also stops the Docker services (data is kept)
#   ./dev.sh logs     follow the logs of a run started in another terminal
# Logs: .devkit/logs/{api,worker,web}.log. Settings: .env (repo root) and apps/web/.env.local.
set -u
cd "$(dirname "$0")"
ROOT="$PWD"
LOGS="$ROOT/.devkit/logs"
mkdir -p "$LOGS"

say()  { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[31m%s\033[0m\n' "$*"; exit 1; }

if [ "${1:-}" = "stop" ]; then
  (cd infra && docker compose stop postgres redis temporal helixdb 2>/dev/null)
  say "Docker services stopped (data kept)."; exit 0
fi
if [ "${1:-}" = "logs" ]; then
  exec tail -n 30 -f "$LOGS/api.log" "$LOGS/worker.log" "$LOGS/web.log"
fi

# --- checks that explain themselves
command -v docker >/dev/null || fail "Docker is not installed. Install Docker Desktop first."
docker info >/dev/null 2>&1 || fail "Docker is not running. Open Docker Desktop, wait until it says 'running', then run ./dev.sh again."
command -v uv  >/dev/null || fail "uv is missing: brew install uv"
command -v npm >/dev/null || fail "Node.js is missing: brew install node@22"
[ -f .env ] || fail "No .env in the repo root. Run: cp .env.example .env  and fill it in (see the Mac setup doc, section 2)."
[ -f apps/web/.env.local ] || say "Note: apps/web/.env.local is missing - the builder assistant in the editor won't work until GROQ_API_KEY is set there."
for port in 3000 8000; do
  if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1; then
    fail "Port $port is already in use (an old run?). See what holds it: lsof -nP -iTCP:$port -sTCP:LISTEN   then stop it, or close that terminal."
  fi
done

# --- packages (only when missing)
[ -d apps/api/.venv ]        || { say "Installing API packages..."; (cd apps/api && uv sync) || fail "uv sync failed in apps/api"; }
[ -d apps/worker/.venv ]     || { say "Installing worker packages..."; (cd apps/worker && uv sync) || fail "uv sync failed in apps/worker"; }
[ -d apps/web/node_modules ] || { say "Installing web packages..."; (cd apps/web && npm ci) || fail "npm ci failed in apps/web"; }

# --- Docker services
say "Starting Postgres, Redis and Temporal..."
PROFILE=""
grep -q '^HELIX_URL=http://localhost:6969' .env && PROFILE="--profile graph" && say "  (and HelixDB, because .env points HELIX_URL at it)"
(cd infra && docker compose $PROFILE up -d postgres redis temporal $( [ -n "$PROFILE" ] && echo helixdb )) || fail "docker compose failed; see the message above."
for i in $(seq 1 60); do
  (cd infra && docker compose exec -T postgres pg_isready -U agentforge -d agentforge >/dev/null 2>&1) && break
  [ "$i" = 60 ] && fail "Postgres did not become ready in 60 s: cd infra && docker compose logs postgres"
  sleep 1
done

# --- the three apps; Ctrl+C stops them all
PIDS=""
stop_all() {  # [exit code]
  echo; say "Stopping API, worker and web..."
  for pid in $PIDS; do pkill -TERM -P "$pid" 2>/dev/null; kill -TERM "$pid" 2>/dev/null; done
  wait 2>/dev/null
  say "Stopped. Docker services keep running; ./dev.sh stop stops them too."
  exit "${1:-0}"
}
trap 'stop_all 0' INT TERM

wait_for() {  # name url log seconds
  for i in $(seq 1 "$4"); do
    curl -fs --max-time 90 -o /dev/null "$2" && return 0
    sleep 1
  done
  printf '\033[31m%s did not start. Last lines of %s:\033[0m\n' "$1" "$3"; tail -n 25 "$3"; stop_all 1
}

say "Starting the API (first start creates the database tables)..."
(cd apps/api && exec uv run uvicorn app.main:app --reload --port 8000) > "$LOGS/api.log" 2>&1 &
PIDS="$PIDS $!"
wait_for "The API" "http://127.0.0.1:8000/health" "$LOGS/api.log" 120

say "Starting the worker..."
(cd apps/worker && exec uv run python main.py) > "$LOGS/worker.log" 2>&1 &
PIDS="$PIDS $!"

say "Starting the web app (the first page load compiles for a while)..."
(cd apps/web && exec npm run dev) > "$LOGS/web.log" 2>&1 &
PIDS="$PIDS $!"
wait_for "The web app" "http://127.0.0.1:3000/login" "$LOGS/web.log" 180

sleep 2
for name in api worker web; do
  set -- $PIDS; case $name in api) pid=$1;; worker) pid=$2;; web) pid=$3;; esac
  kill -0 "$pid" 2>/dev/null || { printf '\033[31mThe %s stopped right after starting. Last lines of .devkit/logs/%s.log:\033[0m\n' "$name" "$name"; tail -n 25 "$LOGS/$name.log"; stop_all 1; }
done

say ""
say "Hephaestus is running:  http://localhost:3000"
say "  API docs:     http://localhost:8000/docs"
say "  Temporal UI:  http://localhost:8233"
say "  Logs:         .devkit/logs/  (shown below; Ctrl+C stops everything)"
echo
tail -n 0 -f "$LOGS/api.log" "$LOGS/worker.log" "$LOGS/web.log" &
PIDS="$PIDS $!"
wait
