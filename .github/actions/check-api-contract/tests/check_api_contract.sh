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
  *"/$SOURCE_COMMIT/"*) body="$BASE_FIXTURE"; code=200 ;;
  *) body="$REVISION_FIXTURE"; code=200 ;;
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
export HEALTH_STATUS=200 COMPARE_STATUS=200 CURL_EXIT=0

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
expect "ahead with a removed route" fail "breaking OpenAPI changes"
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
export HEALTH_FIXTURE="$fixtures/health_ahead.json"

export COMPARE_STATUS=404
expect "compare HTTP 404" fail "HTTP 404 received"
export COMPARE_STATUS=200

export CURL_EXIT=6 HEALTH_STATUS=000
expect "health unreachable" fail "Could not reach"
export CURL_EXIT=0 HEALTH_STATUS=200

SOURCE_COMMIT="0484075" expect "short source commit" fail "40-character lowercase hex"
export SOURCE_COMMIT="04840754115a157411334afcd0049f91fef4f300"

echo "All check-api-contract checks passed."
