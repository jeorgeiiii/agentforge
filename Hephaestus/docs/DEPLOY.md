# Deploying Hephaestus on one server

This is how staging (`hephaestus-staging.aavya.com`) runs, and how a single-server customer deployment runs. Everything runs in Docker on one Ubuntu machine. Caddy is the HTTPS front door. Postgres, Temporal, Redis, HelixDB, the API, the worker and the web app are reachable only inside Docker.

Staging runs in **production mode with synthetic data only**: no patient data until MFA, BAAs and a covered AI key are in place.

## 1. The server (once)

Requirements:
- Ubuntu 24.04;
- at least 4 vCPU, 8 GB RAM and 100 GB disk;
- SSH with a key, not a password.

```sh
sudo apt update && sudo apt -y upgrade && sudo apt -y install unattended-upgrades ufw git
sudo dpkg-reconfigure -plow unattended-upgrades          # automatic security updates
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw allow 443/udp && sudo ufw enable
curl -fsSL https://get.docker.com | sudo sh              # Docker Engine + the compose plugin
sudo usermod -aG docker $USER && newgrp docker
```

Docker publishes ports itself and bypasses ufw. Only Caddy publishes public ports: 80 and 443. The API (8000) and web (3000) listen on 127.0.0.1 only. Postgres, Redis, Temporal and HelixDB publish nothing.

DNS: an **A record** for the host name pointing at the server's IP. It has to resolve before the first start, or Caddy cannot get its certificate.

## 2. First start

```sh
sudo mkdir -p /opt/hephaestus && sudo chown $USER /opt/hephaestus
git clone git@github.com:<org>/hephaestus.git /opt/hephaestus && cd /opt/hephaestus/infra
cp staging.env.example production.env && chmod 600 production.env
nano production.env      # fill every empty secret (commands at the top of the file); never paste them anywhere else
```

```sh
COMPOSE="docker compose -f docker-compose.prod.yml --env-file production.env --profile graph"
$COMPOSE up -d --build                # first build takes several minutes
$COMPOSE ps                           # every service "running" / "healthy"
$COMPOSE logs api | grep -i -E "blocker|unsafe|error" || echo "no blockers"
```

The API refuses to start in production mode while a setting is unsafe, and its log names the variable to change.

Warm the knowledge model once (about 130 MB, kept in the `api-models` volume):

```sh
$COMPOSE exec api python -c "from app.services import embeddings; print(len(embeddings.embed(['warm up'])[0]))"   # prints 384
```

### First owner

Open `https://<host>` and sign up with your `@aavya.com` address. Until SMTP is set up, the verification link is written to the API log:

```sh
$COMPOSE logs api | grep -A12 "EMAIL (console"
```

The address listed in `AGENTFORGE_SUPERADMIN_EMAILS` is the super admin. Invite the rest from Admin › Members (their invite links appear in the same log until SMTP works).

## 3. Smoke test after every deploy

1. Sign in over https; the padlock shows a valid certificate.
2. Build a two-block agent, publish it, run it. The run finishes, which shows that the worker and Temporal work.
3. Knowledge: upload a text file, approve it, ask a question, and get a cited answer.
4. Company data: create a PostgreSQL store, import a CSV, and read it in an app table.
5. Ontology: map a type to that table and publish. Explore shows it after the sync, which shows that HelixDB works.
6. An app with an object table and an action that needs approval: run the action, then approve it from the Inbox.

HelixDB has never been tested against a real instance before this server, so step 5 is the first real check. If Explore stays empty or the API log shows HelixDB errors, stop and report them before going further.

## 4. Updating

```sh
cd /opt/hephaestus && git pull
cd infra && ./backup.sh                               # always back up first
$COMPOSE up -d --build                                # migrations run when the API starts
```

**Roll back:** `git checkout <previous commit>` and `$COMPOSE up -d --build`. If a migration already ran and the old code cannot read the database, restore the backup taken just before (section 5).

## 5. Backups and restore

`infra/backup.sh` dumps every Postgres database, including Temporal and the data-store schemas and roles, and archives the uploaded files, which include DuckDB stores. It keeps 7 days (`BACKUP_KEEP_DAYS`).

HelixDB is not backed up: Sync now rebuilds it from the sources.

**Also keep `production.env` somewhere safe and off the server.** Without `CREDENTIALS_MASTER_KEY`, the saved keys in a restored database cannot be read.

```sh
sudo mkdir -p /var/backups/hephaestus && sudo chown $USER /var/backups/hephaestus
(crontab -l 2>/dev/null; echo "30 2 * * * cd /opt/hephaestus/infra && ./backup.sh >> /var/backups/hephaestus/backup.log 2>&1") | crontab -
cd /opt/hephaestus/infra && ./backup.sh && ls -l /var/backups/hephaestus      # first run by hand
```

The script stops with an error (and keeps nothing) if the database dump is incomplete. Copy `/var/backups/hephaestus` off the server as well, **encrypted** (for example `gpg -c` or `age`) — the dumps hold all data and password hashes.

**Restore drill.** Do this once on staging, and time it:

```sh
$COMPOSE down                                          # stops everything; volumes stay
docker volume rm hephaestus_postgres-data hephaestus_api-storage   # only when restoring for real or on a drill machine
$COMPOSE up -d postgres && sleep 10
gunzip -c /var/backups/hephaestus/db-<stamp>.sql.gz | $COMPOSE exec -T postgres psql -U agentforge -d postgres
docker run --rm -v hephaestus_api-storage:/data -v /var/backups/hephaestus:/backup alpine \
  sh -c "cd /data && tar xzf /backup/files-<stamp>.tgz"
$COMPOSE up -d
```

Messages that the `agentforge` role "cannot be dropped" or "already exists" are expected: the restore runs as that role. Any other ERROR line means the restore is incomplete. Then sign in and check a knowledge answer, a store table and a past run.

## 6. Logs and everyday checks

```sh
$COMPOSE logs -f --tail=100 api worker caddy           # JSON logs
$COMPOSE ps                                            # health
df -h && docker system df                              # disk; `docker image prune` after updates
```

## Notes

- **PostgreSQL stores** use the `hephaestus_stores` login: it can create roles and schemas, but it is not a superuser and doesn't own the database. `postgres-init/10-stores-role.sh` creates it when the database volume is first created. On a server whose volume already exists, run the same script once:
  ```sh
  set -a; . ./production.env; set +a
  $COMPOSE exec -T -e STORES_DB_PASSWORD="$STORES_DB_PASSWORD" postgres sh -c 'POSTGRES_USER=agentforge POSTGRES_DB=agentforge . /docker-entrypoint-initdb.d/10-stores-role.sh'
  ```
- **Only Caddy is reachable from outside.** The API and web app publish no ports; `/api/internal/*` (worker-only) answers 404 through Caddy. Logs are capped at 5 × 20 MB per service.
- **Certificates** live in the `caddy-data` volume. Don't delete it: Let's Encrypt limits how often new certificates are issued.
- **Email:** with `MAIL_BACKEND=console`, invites and password resets appear only in the API log. Switch to `smtp` when Aavya's relay is ready.
- **Two deployments on one machine:** give each its own folder, `COMPOSE_PROJECT_NAME`, host name and network subnet (the compose file fixes 172.30.0.0/24 and Caddy at .10). Only one stack can own ports 80 and 443, so put the second one behind the first Caddy.
