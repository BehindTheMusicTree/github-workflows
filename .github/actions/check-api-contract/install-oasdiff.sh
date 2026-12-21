#!/usr/bin/env bash
# Installs the pinned oasdiff release into $RUNNER_TEMP/bin and adds it to the job PATH.
set -euo pipefail

version="1.46.0"
sha256="f426537c8798109d096d2b72e63b02bfcc1de03f3b732c215032b872f76b39c9"
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${GITHUB_PATH:?GITHUB_PATH is required}"

if [ "$(uname -sm)" != "Linux x86_64" ]; then
  echo "::error::oasdiff ${version} is pinned for Linux x86_64 only (got $(uname -sm))"
  exit 1
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
archive="oasdiff_${version}_linux_amd64.tar.gz"
curl -fsSL --max-time 120 -o "$work/$archive" \
  "https://github.com/oasdiff/oasdiff/releases/download/v${version}/${archive}"
echo "${sha256}  ${work}/${archive}" | sha256sum -c --quiet
tar -xzf "$work/$archive" -C "$work" oasdiff
mkdir -p "$RUNNER_TEMP/bin"
install -m 0755 "$work/oasdiff" "$RUNNER_TEMP/bin/oasdiff"
echo "$RUNNER_TEMP/bin" >>"$GITHUB_PATH"
echo "oasdiff ${version} installed"
