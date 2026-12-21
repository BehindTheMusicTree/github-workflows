#!/usr/bin/env bash
# Runs check-api-contract.sh against fixtures. A curl shim serves each URL from a fixture; the real
# oasdiff binary (installed by install-oasdiff.sh) checks the OpenAPI documents.
set -euo pipefail

dir="$(cd "$(dirname "$0")" && pwd)"
script="$dir/../check-api-contract.sh"
fixtures="$dir/fixtures"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

mkdir "$tmp/bin"
cat >"$tmp/bin/curl" <<'EOF'
#!/usr/bin/env bash
# Serves fixtures like curl: -o writes the body, -w prints the HTTP code.
printf '%s\n' "$*" >>"${CURL_LOG:-/dev/null}"
out="" wrote=0 url=""
while (($#)); do
  case "$1" in
    -o) out="$2"; shift ;;
    -w | -H | --resolve | --noproxy | --max-time) shift ;;
    -*) ;;
    *) url="$1" ;;
  esac
  shift
done
if [ "${CURL_EXIT:-0}" != 0 ]; then
  exit "$CURL_EXIT"
fi
case "$url" in
  */health/) body="$HEALTH_FIXTURE"; code="$HEALTH_STATUS" ;;
  */compare/*) body="$COMPARE_FIXTURE"; code="$COMPARE_STATUS" ;;
  *"/$SOURCE_COMMIT/"*) body="$BASE_FIXTURE"; code="$RAW_STATUS" ;;
  *) body="$REVISION_FIXTURE"; code="$RAW_STATUS" ;;
esac
cp "$body" "$out"
printf '%s' "$code"
EOF
chmod +x "$tmp/bin/curl"

export PATH="$tmp/bin:$PATH"
export HEALTH_URL="https://grow.test/health/"
export SOURCE_COMMIT="04840754115a157411334afcd0049f91fef4f300"
export REPOSITORY="BehindTheMusicTree/grow-the-music-tree-api"
export API_TOKEN="test-token" OPENAPI_PATH="openapi.yaml" ORIGIN_IP=""
export GITHUB_API_URL="https://api.test" RAW_BASE_URL="https://raw.test"
export HEALTH_FIXTURE="$fixtures/health_ahead.json" COMPARE_FIXTURE="$fixtures/compare_ahead.json"
export BASE_FIXTURE="$fixtures/openapi_base.yaml" REVISION_FIXTURE="$fixtures/openapi_additive.yaml"
export HEALTH_STATUS=200 COMPARE_STATUS=200 RAW_STATUS=200 CURL_EXIT=0
export CURL_LOG="$tmp/curl.log"

# expect <label> <pass|fail> <text that the output must contain>
expect() {
  local label="$1" expected="$2" text="$3" output status
  output="$(bash "$script" 2>&1)" && status=pass || status=fail
  if [ "$status" != "$expected" ]; then
    echo "FAIL: $label: expected $expected, got $status"
    echo "$output"
    exit 1
  fi
  if [[ "$output" != *"$text"* ]]; then
    echo "FAIL: $label: output lacks '$text'"
    echo "$output"
    exit 1
  fi
  echo "ok: $label"
}

export HEALTH_FIXTURE="$fixtures/health_source.json" COMPARE_FIXTURE="$fixtures/compare_behind.json"
expect "identical commit needs no compare" pass "is the client source"
export HEALTH_FIXTURE="$fixtures/health_ahead.json" COMPARE_FIXTURE="$fixtures/compare_ahead.json"

expect "ahead with an additive change" pass "is compatible with client source"

export REVISION_FIXTURE="$fixtures/openapi_route_removed.yaml"
expect "ahead with a removed route" fail "api-path-removed-without-deprecation"
export REVISION_FIXTURE="$fixtures/openapi_additive.yaml"

export COMPARE_FIXTURE="$fixtures/compare_behind.json"
expect "server behind the client source" fail "does not contain client source"
export COMPARE_FIXTURE="$fixtures/compare_diverged.json"
expect "server diverged from the client source" fail "does not contain client source"
export COMPARE_FIXTURE="$fixtures/compare_ahead.json"

export HEALTH_STATUS=403
expect "health HTTP 403" fail "HTTP 403 received"
export HEALTH_STATUS=200

export HEALTH_FIXTURE="$fixtures/health_no_commit.json"
expect "health without commit" fail "reports no commit"
export HEALTH_FIXTURE="$fixtures/health_numeric_commit.json"
expect "health with a non-string commit" fail "reports no commit"
export HEALTH_FIXTURE="$fixtures/health_malformed_commit.json"
expect "health with a short commit" fail "reported a malformed commit"
export HEALTH_FIXTURE="$fixtures/health_malformed_newline.json"
expect "health commit with a newline" fail "reported a malformed commit"
# A raw newline in the value would start a second annotation; escaping keeps it on the same line.
output="$(bash "$script" 2>&1 || true)"
if [[ "$output" == *$'\n'"::error::injected"* ]]; then
  echo "FAIL: remote newline became a workflow command: $output"
  exit 1
fi
echo "ok: remote newline stays inside one annotation"
export HEALTH_FIXTURE="$fixtures/health_ahead.json"
export HEALTH_FIXTURE="$fixtures/health_ahead.json"

export COMPARE_STATUS=404
expect "compare HTTP 404" fail "HTTP 404 received"
export COMPARE_STATUS=200

export COMPARE_FIXTURE="$fixtures/compare_unknown.json"
expect "unexpected compare status" fail "unexpected compare status"
export COMPARE_FIXTURE="$fixtures/compare_no_status.json"
expect "compare without status" fail "has no status"
export COMPARE_FIXTURE="$fixtures/compare_numeric_status.json"
expect "compare with a non-string status" fail "has no status"
export COMPARE_FIXTURE="$fixtures/compare_identical.json"
expect "compare identical" pass "is compatible with client source"
export COMPARE_FIXTURE="$fixtures/compare_ahead.json"

export CURL_EXIT=6 HEALTH_STATUS=000
expect "health unreachable" fail "Could not reach"
export CURL_EXIT=0 HEALTH_STATUS=200

export RAW_STATUS=404
expect "raw openapi HTTP 404" fail "HTTP 404 received"
export RAW_STATUS=200

export ORIGIN_IP="192.0.2.10" HEALTH_URL="https://grow.test:8443/health/"
: >"$CURL_LOG"
expect "origin_ip with a port" pass "is compatible with client source"
health_call="$(sed -n 1p "$CURL_LOG")"
compare_call="$(sed -n 2p "$CURL_LOG")"
if [[ "$health_call" != *"--noproxy grow.test --resolve grow.test:8443:192.0.2.10"* || "$health_call" == *Authorization* ]]; then
  echo "FAIL: origin_ip: health call must pin the host without the token: $health_call"
  exit 1
fi
if [[ "$compare_call" != *"Authorization: Bearer test-token"* ]]; then
  echo "FAIL: origin_ip: compare call must carry the token: $compare_call"
  exit 1
fi
echo "ok: origin_ip pins the health host, and only GitHub calls carry the token"

export ORIGIN_IP="192.0.2.10" HEALTH_URL="https://grow.test/health/"
: >"$CURL_LOG"
expect "origin_ip defaults to port 443" pass "is compatible with client source"
[[ "$(sed -n 1p "$CURL_LOG")" == *"--resolve grow.test:443:192.0.2.10"* ]] || { echo "FAIL: origin_ip: no default port 443 in --resolve"; exit 1; }
export ORIGIN_IP="" HEALTH_URL="https://grow.test/health/"

export ORIGIN_IP="192.0.2.10" HEALTH_URL="http://grow.test/health/"
expect "origin_ip requires HTTPS" fail "origin_ip requires an HTTPS URL"
export ORIGIN_IP="" HEALTH_URL="https://grow.test/health/"

SOURCE_COMMIT="0484075" expect "short source commit" fail "40-character lowercase hex"
export SOURCE_COMMIT="04840754115a157411334afcd0049f91fef4f300"

echo "All check-api-contract checks passed."
