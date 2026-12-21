#!/usr/bin/env bash
# Exercises check-api-version.sh against file:// health payloads (curl reads them like an HTTP response).
set -euo pipefail

script="$(cd "$(dirname "$0")/.." && pwd)/check-api-version.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

check() {
  local payload="$1" min="$2" expect="$3" label="$4" url="file://${tmp}/health.json" actual
  if [ "$payload" = "__missing__" ]; then
    rm -f "${tmp}/health.json"
  else
    printf '%s' "$payload" >"${tmp}/health.json"
  fi
  if bash "$script" "$url" "$min" >/dev/null 2>&1; then
    actual=pass
  else
    actual=fail
  fi
  if [ "$actual" != "$expect" ]; then
    echo "FAIL: $label — expected $expect, got $actual"
    exit 1
  fi
  echo "ok: $label"
}

check '{"version":"14.5.0"}' 14.5.0 pass "equal"
check '{"version":"14.5.1"}' 14.5.0 pass "patch above"
check '{"version":"15.0.0"}' 14.5.0 pass "major above"
check '{"version":"14.10.0"}' 14.9.0 pass "numeric (not lexical) comparison"
check '{"version":"14.4.1"}' 14.5.0 fail "below"
check '{"version":"9.9.9"}' 14.5.0 fail "lower major with higher minor"
check '{"status":"ok"}' 14.5.0 fail "no version field"
check '{"version":"14.5"}' 14.5.0 fail "malformed API version"
check '{"version":14}' 14.5.0 fail "non-string version"
check 'not json' 14.5.0 fail "non-JSON payload"
check '{"version":"14.5.0"}' 14.5 fail "malformed min_version"
check __missing__ 14.5.0 fail "unreachable endpoint"
check '{"version":"19.0.0"}' 19.0.0 pass "SemVer: equal release"
check '{"version":"18.0.1"}' 19.0.0 fail "SemVer: previous major"
check '{"version":"19.0.0-dev.5aa05fa2"}' 19.0.0 fail "SemVer: prerelease below its release"
check '{"version":"19.0.0+dev.5aa05fa2"}' 19.0.0 pass "SemVer: build metadata ignored"
check '{"version":"19.1.0-dev.abc"}' 19.0.0 pass "SemVer: later minor prerelease"
check '{"version":"19.0.0-01"}' 19.0.0 fail "SemVer: numeric prerelease with leading zero"
check '{"version":"19.0.0-"}' 19.0.0 fail "SemVer: empty prerelease"
check '{"version":"19.0"}' 19.0.0 fail "SemVer: malformed core"
check '{"version":"19.0.0+01"}' 19.0.0 pass "SemVer: build identifiers may keep leading zeros"
check '{"version":"19.0.0+sha-01"}' 19.0.0 pass "SemVer: hyphen inside build metadata is not a prerelease"
check '{"version":"14.5.0"}' 14.05.0 fail "malformed min_version with leading zero"

mkdir "$tmp/bin"
cat > "$tmp/bin/curl" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$CURL_ARGS"
while (($#)); do
  if [[ "$1" == -o ]]; then
    printf '%s' '{"version":"14.7.0"}' > "$2"
    break
  fi
  shift
done
printf '%s' "$CURL_STATUS"
exit "$CURL_EXIT"
EOF
chmod +x "$tmp/bin/curl"
export PATH="$tmp/bin:$PATH" CURL_ARGS="$tmp/args" CURL_STATUS=200 CURL_EXIT=0
bash "$script" https://api.example.com/health/ 14.7.0 192.0.2.10 >/dev/null
grep -Fx -- '--resolve' "$CURL_ARGS" >/dev/null
grep -Fx -- 'api.example.com:443:192.0.2.10' "$CURL_ARGS" >/dev/null
grep -Fx -- 'https://api.example.com/health/' "$CURL_ARGS" >/dev/null
for code in 403 500; do
  export CURL_STATUS="$code"
  if output="$(bash "$script" https://api.example.com/health/ 14.7.0 192.0.2.10)"; then
    echo "FAIL: HTTP $code accepted"; exit 1
  fi
  [[ "$output" == *"HTTP $code received"* ]]
done
for code in 28 60; do
  export CURL_EXIT="$code" CURL_STATUS=000
  if output="$(bash "$script" https://api.example.com/health/ 14.7.0 192.0.2.10)"; then
    echo "FAIL: curl error $code accepted"; exit 1
  fi
  [[ "$output" == *"Could not reach"* ]]
done
echo "ok: origin routing and HTTP, timeout and TLS failures"

# min_version is always a release, so prerelease ordering is checked on the function itself.
eval "$(awk '/^compare_identifier\(\)/,/^}/; /^compare_semver\(\)/,/^}/' "$script")"
ordered=(1.0.0-alpha 1.0.0-alpha.1 1.0.0-alpha.beta 1.0.0-beta 1.0.0-beta.2 1.0.0-beta.11 1.0.0-rc.1 1.0.0)
for ((i = 0; i < ${#ordered[@]} - 1; i++)); do
  [ "$(compare_semver "${ordered[i]}" "${ordered[i + 1]}")" = -1 ] || { echo "FAIL: ${ordered[i]} not below ${ordered[i + 1]}"; exit 1; }
done
[ "$(compare_semver 1.0.0-2 1.0.0-10)" = -1 ] || { echo 'FAIL: numeric prerelease identifiers compared as text'; exit 1; }
[ "$(compare_semver 1.0.0+build.1 1.0.0+build.2)" = 0 ] || { echo 'FAIL: build metadata affects precedence'; exit 1; }
echo "ok: SemVer prerelease precedence"

echo "All check-api-version checks passed."
