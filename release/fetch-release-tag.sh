#!/usr/bin/env bash
# Fetches the release tag into the current checkout. Requires RELEASE_TAG and GITHUB_TOKEN (read-only).
set -euo pipefail
: "${RELEASE_TAG:?}" "${GITHUB_TOKEN:?}"
# The checkout drops credentials, so authenticate this one fetch instead of persisting them.
auth="$(printf 'x-access-token:%s' "$GITHUB_TOKEN" | base64 | tr -d '\n')"
echo "::add-mask::$auth"
# A tag just created through the API can take a moment to be served by git.
for attempt in 1 2 3 4 5 6; do
  if git -c "http.extraheader=AUTHORIZATION: basic $auth" fetch --no-tags origin "+refs/tags/$RELEASE_TAG:refs/tags/$RELEASE_TAG"; then
    exit 0
  fi
  echo "Tag $RELEASE_TAG not yet fetchable (attempt $attempt/6)" >&2
  sleep 5
done
echo "Tag $RELEASE_TAG could not be fetched" >&2
exit 1
