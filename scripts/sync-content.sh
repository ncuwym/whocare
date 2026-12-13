#!/usr/bin/env bash
# FR-16 / FR-17：拉取 Git 上游内容并刷新服务缓存
set -euo pipefail

cd "$(dirname "$0")/.."

git pull --ff-only
curl -sS -X POST http://127.0.0.1:8000/api/reload
