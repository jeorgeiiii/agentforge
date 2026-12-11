#!/bin/bash
# usage: run_chapters.sh <model: stub|rehearsal|final> <seed|keep> <chapters...|all>
# One call = PostgreSQL + the one-process stack + the web app + recording; everything stops at the end
# (state stays in $DEMO_VIDEO_HOME). Needs: a Python with the API+worker deps (DEMO_PYTHON), PostgreSQL binaries
# (PG_BIN), Node with Playwright (PLAYWRIGHT_MODULE), and a production build of apps/web in .next-build.
REPO=$(cd "$(dirname "$0")/../.." && pwd); MODEL=$1; SEED=$2; shift 2
HOME_DIR=${DEMO_VIDEO_HOME:-$HOME/mo-video}; PY=${DEMO_PYTHON:-python3}; PG_BIN=${PG_BIN:-$(dirname "$(command -v pg_ctl)")}
export DEMO_VIDEO_HOME="$HOME_DIR"
pg() { LD_LIBRARY_PATH="${PG_LIB:-$LD_LIBRARY_PATH}" "$PG_BIN/$@"; }  # PG_LIB: only if your PostgreSQL needs it
trap 'pkill -P $$; pkill -f "python -m [d]emo[.]video[.]stack"; pkill -f "[n]ode_modules/.bin/next start -p 3100"; LD_LIBRARY_PATH="${PG_LIB:-$LD_LIBRARY_PATH}" "$PG_BIN/pg_ctl" -D "$HOME_DIR/pgdata" stop -m fast >/dev/null 2>&1' EXIT
mkdir -p "$HOME_DIR/clips"
[ "$SEED" = "seed" ] && rm -rf "$HOME_DIR/storage" "$HOME_DIR/ids.json" "$HOME_DIR/data" "$HOME_DIR/pgdata" "$HOME_DIR/heph.db"
if [ ! -d "$HOME_DIR/pgdata" ]; then pg initdb -D "$HOME_DIR/pgdata" -U postgres --auth=trust >/dev/null 2>&1; NEW_PG=1; fi
pg pg_ctl -D "$HOME_DIR/pgdata" -o "-p 55433 -k /tmp -c listen_addresses=127.0.0.1" -l /tmp/pgv.log start >/dev/null
for i in $(seq 1 20); do pg pg_isready -h 127.0.0.1 -p 55433 >/dev/null 2>&1 && break; sleep 0.5; done
[ -n "$NEW_PG" ] && pg psql -h 127.0.0.1 -p 55433 -U postgres -Atq -c "create database heph"
export DEMO_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:55433/heph"
cd "$REPO" && "$PY" -m demo.video.stack --home "$HOME_DIR" --model "$MODEL" \
  --stub-rules "$REPO/demo/video/stub_rules.json" $([ "$SEED" = "seed" ] && echo --seed) > /tmp/stack.log 2>&1 &
cd "$REPO/apps/web" && NEXT_DIST_DIR=.next-build API_PROXY_URL=http://127.0.0.1:8001 node_modules/.bin/next start -p 3100 > /tmp/web.log 2>&1 &
for i in $(seq 1 90); do grep -q "STACK READY" /tmp/stack.log && curl -sf -o /dev/null 127.0.0.1:3100/login && break; grep -q Traceback /tmp/stack.log && break; sleep 1; done
grep -q "STACK READY" /tmp/stack.log || { echo "STACK FAILED"; tail -20 /tmp/stack.log; exit 1; }
node "$REPO/demo/video/record.cjs" "$HOME_DIR/clips" "$@"
