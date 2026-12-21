#!/usr/bin/env bash
# Verifies that the API at HEALTH_URL contains the client's grow API source commit, and that its
# OpenAPI contract has no breaking change against that source. Inputs come from the environment.
set -euo pipefail
export LC_ALL=C

: "${HEALTH_URL:?HEALTH_URL is required}"
: "${SOURCE_COMMIT:?SOURCE_COMMIT is required}"
: "${REPOSITORY:?REPOSITORY is required}"
: "${API_TOKEN:?API_TOKEN is required}"
: "${OPENAPI_PATH:?OPENAPI_PATH is required}"
: "${GITHUB_API_URL:?GITHUB_API_URL is required}"
: "${RAW_BASE_URL:?RAW_BASE_URL is required}"
ORIGIN_IP="${ORIGIN_IP:-}"

hex40='^[0-9a-f]{40}$'
if [[ ! "$SOURCE_COMMIT" =~ $hex40 ]]; then
  echo "::error::source_commit must be a 40-character lowercase hex SHA (got $(printf '%q' "$SOURCE_COMMIT"))"
  exit 1
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

resolve=()
if [[ -n "$ORIGIN_IP" ]]; then
  if [[ ! "$HEALTH_URL" =~ ^https://([^/:?#]+)(:([0-9]+))?([/?#]|$) ]]; then
    echo "::error::origin_ip requires an HTTPS URL with a hostname"
    exit 1
  fi
  resolve=(--noproxy "${BASH_REMATCH[1]}" --resolve "${BASH_REMATCH[1]}:${BASH_REMATCH[3]:-443}:${ORIGIN_IP}")
fi

# Downloads $1 into $2 and sets $status to the HTTP code. Exits when the URL cannot be reached,
# so it is not called in a subshell.
fetch() {
  local url="$1" out="$2"
  shift 2
  if ! status="$(curl -sS --max-time 30 "$@" -o "$out" -w '%{http_code}' "$url")"; then
    echo "::error::Could not reach ${url}"
    exit 1
  fi
}

require_2xx() {
  if [[ ! "$status" =~ ^2[0-9][0-9]$ ]]; then
    echo "::error::HTTP ${status} received from ${1}"
    exit 1
  fi
}

github_auth=(-H "Authorization: Bearer ${API_TOKEN}" -H "X-GitHub-Api-Version: 2022-11-28")

fetch "$HEALTH_URL" "$work/health.json" "${resolve[@]}"
require_2xx "$HEALTH_URL"
if ! commit="$(jq -er '.commit | select(type == "string")' "$work/health.json")"; then
  echo "::error::${HEALTH_URL} reports no commit"
  exit 1
fi
if [[ ! "$commit" =~ $hex40 ]]; then
  echo "::error::${HEALTH_URL} reported a malformed commit $(printf '%q' "$commit")"
  exit 1
fi

if [ "$commit" = "$SOURCE_COMMIT" ]; then
  echo "grow API ${commit} is the client source"
  exit 0
fi

fetch "${GITHUB_API_URL}/repos/${REPOSITORY}/compare/${SOURCE_COMMIT}...${commit}" "$work/compare.json" \
  -H "Accept: application/vnd.github+json" "${github_auth[@]}"
require_2xx "compare ${SOURCE_COMMIT}...${commit}"
if ! relation="$(jq -er '.status | select(type == "string")' "$work/compare.json")"; then
  echo "::error::compare response for ${SOURCE_COMMIT}...${commit} has no status"
  exit 1
fi
case "$relation" in
  ahead | identical) ;;
  behind | diverged)
    echo "::error::server ${commit} does not contain client source ${SOURCE_COMMIT} (compare status: ${relation})"
    exit 1
    ;;
  *)
    echo "::error::unexpected compare status $(printf '%q' "$relation") between ${SOURCE_COMMIT} and ${commit}"
    exit 1
    ;;
esac

fetch "${RAW_BASE_URL}/${REPOSITORY}/${SOURCE_COMMIT}/${OPENAPI_PATH}" "$work/base.yaml" "${github_auth[@]}"
require_2xx "${SOURCE_COMMIT}/${OPENAPI_PATH}"
fetch "${RAW_BASE_URL}/${REPOSITORY}/${commit}/${OPENAPI_PATH}" "$work/revision.yaml" "${github_auth[@]}"
require_2xx "${commit}/${OPENAPI_PATH}"

if ! command -v oasdiff >/dev/null; then
  echo "::error::oasdiff is not on PATH; run install-oasdiff.sh first"
  exit 1
fi
if ! oasdiff breaking "$work/base.yaml" "$work/revision.yaml" --fail-on ERR; then
  echo "::error::grow API ${commit} has breaking OpenAPI changes, or oasdiff failed, against client source ${SOURCE_COMMIT}"
  exit 1
fi

echo "grow API ${commit} is compatible with client source ${SOURCE_COMMIT}"
