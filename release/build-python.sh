#!/usr/bin/env bash
set -euo pipefail

command=${1:?manifest command required}
case "$command" in
  manifest|manifest-prerelease) ;;
  *) printf 'Unsupported manifest command: %s\n' "$command" >&2; exit 1 ;;
esac
package=${2:?package name required}
version=${3:?version required}
package_directory=${4:?package directory required}
out=${RUNNER_TEMP:?runner temp directory required}/python-dist
helper=$(dirname -- "${BASH_SOURCE[0]}")/python-artifact.py

python3 -m pip install build twine
python3 -m build --outdir "$out" -- "$package_directory"
python3 -m twine check --strict "$out/"*
python3 "$helper" "$command" "$package" "$version" "$out"
