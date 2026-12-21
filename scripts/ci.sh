#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Running PharmaTrack Backend CI..."
(
  cd "${ROOT_DIR}/backend"
  ruff check .
  python manage.py check
  python manage.py migrate --noinput
  pytest
)

echo "Running PharmaTrack Frontend CI..."
(
  cd "${ROOT_DIR}/frontend"
  npm run format:check
  npm run lint
  npm run build
  npm test
)

echo "All CI stages succeeded."
