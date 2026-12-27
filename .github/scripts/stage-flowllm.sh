#!/usr/bin/env bash
# Build the pinned development dependency without publishing or installing it.
set -euo pipefail

FLOWLLM_REVISION=40918ba4308588fea3a115c207261a196d0a32dd
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git init -q "$work/flowllm"
git -C "$work/flowllm" fetch --depth=1 https://github.com/flowllm-ai/flowllm.git "$FLOWLLM_REVISION"
git -C "$work/flowllm" checkout -q --detach "$FLOWLLM_REVISION"

framework=$(cat "$work/flowllm/framework.lock")
[[ "$framework" =~ ^[0-9a-f]{40}$ ]]
git init -q "$work/reme"
git -C "$work/reme" fetch --depth=1 https://github.com/agentscope-ai/ReMe.git "$framework"
python "$work/flowllm/scripts/sync_framework.py" --source "$work/reme" --locked
python -m pip wheel --no-deps --wheel-dir "$1" "$work/flowllm"
