#!/usr/bin/env bash
set -euo pipefail
# Byte-wise comparison of prerelease identifiers, independent of the runner's locale.
export LC_ALL=C

health_url="${1:?health_url required}"
min_version="${2:?min_version required}"
origin_ip="${3:-}"

min_re='^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'
# SemVer 2.0: X.Y.Z[-prerelease][+build], without numeric identifiers that have leading zeros.
semver_re='^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?(\+[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$'
leading_zero_re='(^|\.)0[0-9]+(\.|$)'

# Prints -1, 0 or 1: SemVer precedence of $1 against $2. Build metadata is ignored.
compare_semver() {
  local a="${1%%+*}" b="${2%%+*}" pa="" pb="" r i
  local -a na nb ia ib
  [[ "$a" == *-* ]] && pa="${a#*-}"
  [[ "$b" == *-* ]] && pb="${b#*-}"
  IFS=. read -ra na <<<"${a%%-*}"
  IFS=. read -ra nb <<<"${b%%-*}"
  for i in 0 1 2; do
    r="$(compare_identifier "${na[i]}" "${nb[i]}")"
    if [ "$r" != 0 ]; then echo "$r"; return; fi
  done
  if [ -z "$pa" ] || [ -z "$pb" ]; then
    if [ -z "$pa" ] && [ -z "$pb" ]; then echo 0; elif [ -z "$pa" ]; then echo 1; else echo -1; fi
    return
  fi
  IFS=. read -ra ia <<<"$pa"
  IFS=. read -ra ib <<<"$pb"
  for ((i = 0; i < ${#ia[@]} && i < ${#ib[@]}; i++)); do
    r="$(compare_identifier "${ia[i]}" "${ib[i]}")"
    if [ "$r" != 0 ]; then echo "$r"; return; fi
  done
  if ((${#ia[@]} == ${#ib[@]})); then echo 0; elif ((${#ia[@]} < ${#ib[@]})); then echo -1; else echo 1; fi
}

# Numeric identifiers compare as integers (length first, so arbitrary size works); numbers sort below text.
compare_identifier() {
  local x="$1" y="$2" xn=0 yn=0
  [[ "$x" =~ ^[0-9]+$ ]] && xn=1
  [[ "$y" =~ ^[0-9]+$ ]] && yn=1
  if ((xn && yn)); then
    if ((${#x} != ${#y})); then
      if ((${#x} < ${#y})); then echo -1; else echo 1; fi
      return
    fi
  elif ((xn)); then
    echo -1; return
  elif ((yn)); then
    echo 1; return
  fi
  if [[ "$x" < "$y" ]]; then echo -1; elif [[ "$x" > "$y" ]]; then echo 1; else echo 0; fi
}

if [[ ! "$min_version" =~ $min_re ]]; then
  echo "::error::min_version must be X.Y.Z (got '${min_version}')"
  exit 1
fi

resolve=()
if [[ -n "$origin_ip" ]]; then
  if [[ ! "$health_url" =~ ^https://([^/:?#]+)(:([0-9]+))?([/?#]|$) ]]; then
    echo "::error::origin_ip requires an HTTPS URL with a hostname"
    exit 1
  fi
  resolve=(--noproxy "${BASH_REMATCH[1]}" --resolve "${BASH_REMATCH[1]}:${BASH_REMATCH[3]:-443}:${origin_ip}")
fi

response_file="$(mktemp)"
trap 'rm -f "$response_file"' EXIT
if ! status="$(curl -sS --max-time 15 "${resolve[@]}" -o "$response_file" -w '%{http_code}' "$health_url")"; then
  echo "::error::Could not reach ${health_url}"
  exit 1
fi
if [[ ! "$status" =~ ^2[0-9][0-9]$ && ! ( "$status" == 000 && "$health_url" == file://* ) ]]; then
  echo "::error::HTTP ${status} received from ${health_url}"
  exit 1
fi
body="$(cat "$response_file")"

if ! actual="$(jq -er '.version' <<<"$body")"; then
  echo "::error::${health_url} returned no .version field"
  exit 1
fi

prerelease=""
core_and_prerelease="${actual%%+*}"
if [[ "$core_and_prerelease" == *-* ]]; then
  prerelease="${core_and_prerelease#*-}"
fi
if [[ ! "$actual" =~ $semver_re || "$prerelease" =~ $leading_zero_re ]]; then
  echo "::error::${health_url} reported a malformed version '${actual}'"
  exit 1
fi

if [ "$(compare_semver "$actual" "$min_version")" = -1 ]; then
  echo "::error::API at ${health_url} is ${actual}, below required ${min_version}. Release the API first."
  exit 1
fi

echo "API version ${actual} satisfies >= ${min_version}"
