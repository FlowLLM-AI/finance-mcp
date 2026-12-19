#!/usr/bin/env bash
set -euo pipefail

# Only development CI may use the resource_dir implementation before its PyPI release.
if [[ "$GITHUB_EVENT_NAME" != release ]]; then
  status=$(curl -sS --retry 3 -o /dev/null -w '%{http_code}' https://pypi.org/pypi/flowllm/0.4.4/json)
  if [[ "$status" == 404 ]]; then
    set -- "$@" "flowllm @ https://github.com/FlowLLM-AI/flowllm/archive/2babff72138a0c46724025b02b5b8931f81fbe52.zip"
  fi
fi

python -m pip install "$@"
