#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/.."
python -m pytest -v 2>&1 | tee pytest-output.txt
