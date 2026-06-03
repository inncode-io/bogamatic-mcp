#!/usr/bin/env bash
# Build + publish bogamatic-sac-mcp to PyPI.
#
# Reads the version from pyproject.toml, builds wheel + sdist via uv,
# then uploads to PyPI using the token in ./PyPI.token. Prompts before
# the upload because PyPI is append-only — once 0.X.Y is live it cannot
# be replaced, only superseded.
#
# Usage:
#   ./scripts/publish.sh

set -euo pipefail

cd "$(dirname "$0")/.."

TOKEN_FILE="PyPI.token"

if ! command -v uv >/dev/null 2>&1; then
  echo "error: uv not found. install: https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 1
fi

if [[ ! -f "$TOKEN_FILE" ]]; then
  echo "error: $TOKEN_FILE not found at $(pwd)/$TOKEN_FILE" >&2
  exit 1
fi

VERSION="$(awk -F'"' '/^version = /{print $2; exit}' pyproject.toml)"
if [[ -z "$VERSION" ]]; then
  echo "error: could not parse version from pyproject.toml" >&2
  exit 1
fi

echo "→ Cleaning dist/"
rm -rf dist/

echo "→ Building bogamatic-sac-mcp $VERSION"
uv build

echo
echo "Built artifacts:"
ls -1 dist/

if ! ls dist/ | grep -q "$VERSION"; then
  echo "error: dist/ does not contain a $VERSION artifact" >&2
  exit 1
fi

echo
read -r -p "Publish $VERSION to PyPI? Once uploaded it cannot be replaced. [y/N] " reply
if [[ ! "$reply" =~ ^[Yy]$ ]]; then
  echo "Aborted. Artifacts remain in dist/."
  exit 0
fi

echo "→ Publishing to PyPI"
uv publish --token "$(cat "$TOKEN_FILE")"

echo
echo "Done. Verify at: https://pypi.org/project/bogamatic-sac-mcp/$VERSION/"
