#!/usr/bin/env bash
# Live check for platform gap 1: reach a database through a REAL OpenSSH bastion (local Docker stack).
#   bash tests/manual/check_ssh_tunnel.sh        (from the Hephaestus folder, Git Bash)
# Starts a throw-away OpenSSH server on the Docker network, gives it Hephaestus's PUBLIC key, pins its host key, then
# connects to the clinic database THROUGH it via the API and runs a query. Cleans up at the end.
set -u
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/../.."
API=${API:-http://localhost:8000}
NET=${NET:-infra_default}
NAME=hephaestus-ssh-bastion
fail() { printf '\033[31mFAIL\033[0m %s\n' "$*"; docker rm -f $NAME >/dev/null 2>&1; exit 1; }
pass() { printf '\033[32mPASS\033[0m %s\n' "$*"; }
json() { sed -nE "s/.*\"$1\":\"([^\"]*)\".*/\1/p"; }

T=$(curl -s -X POST "$API/auth/login" -H 'Content-Type: application/json' \
      -d '{"email":"tester@aavya.com","password":"LocalTest-Pass-2026!"}' | json token)
[ -n "$T" ] || fail "cannot log in"
WS=$(curl -s "$API/workspaces" -H "Authorization: Bearer $T" | sed -nE 's/^\[\{"id":([0-9]+).*/\1/p')

# 1. Hephaestus makes its key; only the public half is ever shown
KEY=$(curl -s -X POST "$API/workspaces/$WS/data-sources/ssh-key" -H "Authorization: Bearer $T")
PUB=$(printf '%s' "$KEY" | json public_key); TOKEN=$(printf '%s' "$KEY" | json key_token)
[ -n "$PUB" ] && [ -n "$TOKEN" ] || fail "no key: $KEY"
printf '%s' "$KEY" | grep -q "PRIVATE" && fail "private key was returned"
pass "Hephaestus made an SSH key (public key only shown)"

# 2. 'IT' starts a bastion that trusts that public key (forwarding allowed, nothing else)
docker rm -f $NAME >/dev/null 2>&1
docker run -d --name $NAME --network "$NET" -e PUID=1000 -e PGID=1000 -e USER_NAME=hephaestus \
  -e PUBLIC_KEY="$PUB" lscr.io/linuxserver/openssh-server:latest >/dev/null || fail "bastion did not start"
for _ in $(seq 1 30); do docker exec $NAME test -f /config/sshd/sshd_config 2>/dev/null && break; sleep 2; done
docker exec $NAME sh -c "sed -i 's/^AllowTcpForwarding.*/AllowTcpForwarding yes/' /config/sshd/sshd_config; \
  grep -q '^AllowTcpForwarding' /config/sshd/sshd_config || echo 'AllowTcpForwarding yes' >> /config/sshd/sshd_config"
docker restart $NAME >/dev/null
for _ in $(seq 1 30); do docker exec $NAME sh -c "ls /config/ssh_host_keys/ssh_host_ed25519_key.pub" >/dev/null 2>&1 && break; sleep 2; done
sleep 3
FP=$(docker exec $NAME ssh-keygen -lf /config/ssh_host_keys/ssh_host_ed25519_key.pub | awk '{print $2}')
[ -n "$FP" ] || fail "no host key fingerprint"
pass "bastion running; host key $FP"

# 3. connect THROUGH the bastion to the clinic database (its address inside the 'company network')
ADDR="postgresql://clinic_reader:clinic-read-local@postgres:5432/clinic"
BODY="{\"name\":\"Clinic via SSH\",\"url\":\"$ADDR\",\"ssh\":{\"host\":\"$NAME\",\"port\":2222,\"user\":\"hephaestus\",\"host_key_fingerprint\":\"$FP\",\"key_token\":\"$TOKEN\"}}"
R=$(curl -s -w '\n%{http_code}' -X POST "$API/workspaces/$WS/data-sources" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d "$BODY")
CODE=${R##*$'\n'}; R=${R%$'\n'*}
[ "$CODE" = 201 ] || fail "create through SSH failed ($CODE): $(printf '%s' "$R" | head -c 300)"
SID=$(printf '%s' "$R" | sed -nE 's/^\{"id":([0-9]+).*/\1/p')
printf '%s' "$R" | grep -q '"ssh":{"host":"'"$NAME" && pass "database saved with the SSH route ($(printf '%s' "$R" | grep -oE '"table_count":[0-9]+'))"
printf '%s' "$R" | grep -q "PRIVATE KEY" && fail "private key in the response"
Q=$(curl -s -X POST "$API/data-sources/$SID/query" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' \
      -d '{"sql":"SELECT count(*) AS n FROM lab_res"}')
printf '%s' "$Q" | grep -q '"n":68' && pass "query through the tunnel: 68 lab results" || fail "query failed: $Q"

# 4. a changed bastion host key must be refused
WRONG="SHA256:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
PATCH="{\"ssh\":{\"host\":\"$NAME\",\"port\":2222,\"user\":\"hephaestus\",\"host_key_fingerprint\":\"$WRONG\"}}"
R=$(curl -s -X PATCH "$API/data-sources/$SID" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d "$PATCH")
printf '%s' "$R" | grep -q "host key does not match" && pass "a different bastion host key is refused" || fail "wrong fingerprint accepted: $R"

curl -s -o /dev/null -X DELETE "$API/data-sources/$SID" -H "Authorization: Bearer $T"
docker rm -f $NAME >/dev/null
pass "cleaned up"
