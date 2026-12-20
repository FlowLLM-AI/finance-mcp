#!/usr/bin/env bash
set -eu
exec bash "$(dirname "$0")/manage.sh" install "$@"
