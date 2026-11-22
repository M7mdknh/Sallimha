#!/usr/bin/env bash
# Read-only smoke test of a deployed Sallimha (staging or production). It signs in as nobody, sends no message and
# writes nothing. Prints PASS / FAIL / INFO lines and never a secret; exits 0 only when every check passes.
#
#   scripts/smoke-deployed.sh https://valet.example.com --release <git sha> [--whatsapp configured]
#
#   --release   the git revision that was deployed: /healthz must report exactly this (the "exact released version")
#   --whatsapp  the WhatsApp status /readyz must report (production: configured)
#
# Local rehearsal against a process with no TLS proxy in front (docs/PRODUCTION_SETUP.md, "Smoke test"):
#   SMOKE_PROXY_HOST=staging.sallimha.test scripts/smoke-deployed.sh http://127.0.0.1:8188 --release unknown
# sends the Host and X-Forwarded-Proto headers a TLS proxy would add.
set -uo pipefail

BASE="${1:?usage: smoke-deployed.sh BASE_URL --release SHA [--whatsapp STATUS]}"; shift
BASE="${BASE%/}"
RELEASE="" WHATSAPP=""
while [ $# -gt 0 ]; do
  case "$1" in
    --release) RELEASE="${2:?}"; shift 2 ;;
    --whatsapp) WHATSAPP="${2:?}"; shift 2 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
[ -n "$RELEASE" ] || { echo "--release is required: name the revision you deployed"; exit 2; }

H=(-sS --max-time 15)
if [ -n "${SMOKE_PROXY_HOST:-}" ]; then
  H+=(-H "Host: $SMOKE_PROXY_HOST" -H "X-Forwarded-Proto: https")
fi
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
info() { echo "INFO $1"; }
status_of() { curl "${H[@]}" -o /dev/null -w "%{http_code}" "$@"; }
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# 1. Liveness and the exact release.
if curl "${H[@]}" -f "$BASE/healthz" -o "$TMP/health"; then
  got=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("release",""))' "$TMP/health")
  [ "$got" = "$RELEASE" ] && pass "healthz: release $got" || fail "healthz: release is '$got', expected '$RELEASE'"
else
  fail "healthz unreachable"
fi

# 2. Readiness: database and worker; WhatsApp as reported.
code=$(curl "${H[@]}" -o "$TMP/ready" -w "%{http_code}" "$BASE/readyz")
read -r db worker wa < <(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("db"), d.get("worker"), d.get("whatsapp"))' "$TMP/ready" 2>/dev/null || echo "? ? ?")
[ "$code" = "200" ] && [ "$db" = "ok" ] && [ "$worker" = "ok" ] && pass "readyz: database ok, worker ok" \
  || fail "readyz: HTTP $code, database $db, worker $worker"
if [ -n "$WHATSAPP" ]; then
  [ "$wa" = "$WHATSAPP" ] && pass "whatsapp: $wa" || fail "whatsapp: $wa, expected $WHATSAPP"
else
  info "whatsapp: $wa (not checked; production expects configured)"
fi

# 3. Plain HTTP is redirected to HTTPS.
if [ -n "${SMOKE_PROXY_HOST:-}" ]; then
  loc=$(curl -sS --max-time 15 -H "Host: $SMOKE_PROXY_HOST" -o /dev/null -w "%{http_code} %{redirect_url}" "$BASE/login")
else
  loc=$(curl -sS --max-time 15 -o /dev/null -w "%{http_code} %{redirect_url}" "http://${BASE#https://}/login")
fi
case "$loc" in 301\ https://*|308\ https://*) pass "plain HTTP redirected to HTTPS" ;; *) fail "HTTPS redirect: $loc" ;; esac

# 4. Security headers on the staff app.
curl "${H[@]}" -D "$TMP/headers" -o "$TMP/login.html" "$BASE/login"
hdr() { grep -i "^$1:" "$TMP/headers" | head -1 | tr -d '\r'; }
hdr strict-transport-security | grep -qi "max-age=[1-9]" && pass "HSTS: $(hdr strict-transport-security | cut -d: -f2-)" \
  || fail "HSTS header missing"
hdr x-frame-options | grep -qi deny && pass "X-Frame-Options DENY" || fail "X-Frame-Options"
hdr x-content-type-options | grep -qi nosniff && pass "X-Content-Type-Options nosniff" || fail "nosniff"
hdr referrer-policy | grep -qi "strict-origin-when-cross-origin" && pass "Referrer-Policy" || fail "Referrer-Policy"

# 5. The staff app at a client route, its assets, and no development tools in it.
curl "${H[@]}" "$BASE/events/1" -o "$TMP/route.html"
grep -q '<div id="root">' "$TMP/route.html" && pass "staff app served at a client route" || fail "staff app not served"
entry=$(grep -o '/assets/[^"]*\.js' "$TMP/route.html" | head -1)
if [ -n "$entry" ] && curl "${H[@]}" -f "$BASE$entry" -o "$TMP/entry.js"; then
  pass "built asset $entry"
  # Development tools would sit in lazily loaded chunks, so read every chunk the entry refers to (B13-03).
  cp "$TMP/entry.js" "$TMP/all.js"; : > "$TMP/seen"; chunks=0
  while true; do  # chunks refer to further chunks: follow them until nothing new appears
    new=$(grep -o 'assets/[A-Za-z0-9_.-]*\.js' "$TMP/all.js" | sort -u | grep -vxF -f "$TMP/seen" || true)
    [ -z "$new" ] && break
    for chunk in $new; do
      echo "$chunk" >> "$TMP/seen"
      curl "${H[@]}" -f "$BASE/$chunk" >> "$TMP/all.js" && chunks=$((chunks + 1)) || fail "chunk $chunk missing"
    done
  done
  # The staff app always has lazily loaded screens, so reading no chunk means the crawl could not follow the entry
  # and the check proved nothing (B14-01).
  if grep -q -e '/api/dev/sim' -e 'Simulator-' -e 'simOutage' "$TMP/all.js"; then fail "development tools in the bundle"
  elif [ "$chunks" -eq 0 ]; then fail "no lazily loaded chunk found from $entry: the bundle check could not run"
  else pass "no development tools in the bundle (entry and $chunks chunks)"; fi
else
  fail "built asset missing"
fi

# 6. Refusals that must hold for anyone who is not signed in.
c=$(status_of "$BASE/api/dev/sim/phones"); [ "$c" = "404" ] && pass "simulator absent (404)" || fail "simulator: HTTP $c"
c=$(status_of "$BASE/api/auth/me"); case "$c" in 401|403) pass "signed-out /api/auth/me refused ($c)" ;; *) fail "/api/auth/me: HTTP $c" ;; esac
c=$(status_of "$BASE/api/maps/config"); case "$c" in 401|403) pass "Maps key only for signed-in staff ($c)" ;; *) fail "/api/maps/config: HTTP $c" ;; esac
curl "${H[@]}" -D "$TMP/csrf" -o /dev/null "$BASE/api/auth/csrf"
grep -i '^set-cookie: csrftoken=' "$TMP/csrf" | grep -qi '; *secure' && pass "CSRF cookie Secure" || fail "CSRF cookie not Secure"

# 7. The WhatsApp webhook refuses a wrong verify token and an unsigned call (nothing is processed).
wrong="smoke-$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n')"
c=$(status_of "$BASE/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=$wrong&hub.challenge=12345")
[ "$c" = "403" ] && pass "webhook verification refuses a wrong token" || fail "webhook GET: HTTP $c"
c=$(status_of -X POST -H "Content-Type: application/json" --data '{"object":"whatsapp_business_account","entry":[]}' \
  "$BASE/webhooks/whatsapp")
[ "$c" = "403" ] && pass "webhook refuses an unsigned call" || fail "webhook POST: HTTP $c"

if [ "$failures" -eq 0 ]; then echo "SMOKE PASS ($BASE, release $RELEASE)"; else echo "SMOKE FAIL: $failures check(s)"; fi
[ "$failures" -eq 0 ]
