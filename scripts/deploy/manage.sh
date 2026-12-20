#!/usr/bin/env bash
# Only public deployment helpers and the upstream main commit cross SSH.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
action=${1:-}
usage() {
    echo 'Usage: bash scripts/deploy/manage.sh check|install|start|status|verify|restart|stop|update' >&2
    exit 2
}
[[ $# == 1 ]] || usage
case "$action" in
    check|install|start|status|verify|restart|stop|update) ;;
    *) usage ;;
esac

# Read literal settings only. Never execute or upload the local .env.
user='' host='' root='' port='' python=''
if [[ -f .env ]]; then
    while IFS= read -r line || [[ -n "$line" ]]; do
        line=${line%$'\r'}
        case "$line" in
            DEPLOY_USER=*) user=${line#*=} ;;
            DEPLOY_HOST=*) host=${line#*=} ;;
            DEPLOY_ROOT=*) root=${line#*=} ;;
            DEPLOY_PORT=*) port=${line#*=} ;;
            DEPLOY_PYTHON=*) python=${line#*=} ;;
        esac
    done < .env
fi
user=${DEPLOY_USER:-$user}
host=${DEPLOY_HOST:-$host}
root=${DEPLOY_ROOT:-${root:-HOME}}
port=${DEPLOY_PORT:-$port}
python=${DEPLOY_PYTHON:-${python:-python3}}
if [[ ! $user =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$ || ! $host =~ ^[a-zA-Z0-9][a-zA-Z0-9.:-]*$ ]]; then
    echo 'Set DEPLOY_USER and DEPLOY_HOST in the checkout .env' >&2
    exit 2
fi
[[ $root == HOME || $root =~ ^/[a-zA-Z0-9_./-]+$ ]] || usage
[[ $python =~ ^[a-zA-Z0-9_/][a-zA-Z0-9_./-]*$ ]] || usage
args=(-o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=15 -o ForwardAgent=no -o ClearAllForwardings=yes)
if [[ -n $port ]]; then
    [[ $port =~ ^[0-9]{1,5}$ ]] || usage
    ((10#$port > 0 && 10#$port < 65536)) || usage
    args+=(-p "$port")
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp scripts/deploy/{remote.py,verify.py,config.example.yaml,.env.example} "$tmp/"
case "$action" in
    install|update)
        git fetch --no-tags origin refs/heads/main:refs/remotes/origin/main
        git bundle create "$tmp/source.bundle" refs/remotes/origin/main
        git rev-parse refs/remotes/origin/main
        ;;
esac
# Restrict the remote command to the validated path, interpreter and action.
export COPYFILE_DISABLE=1
tar --format=ustar -C "$tmp" -cf - . | ssh "${args[@]}" -l "$user" "$host" \
    "set -eu; umask 077; d=\$(mktemp -d); trap 'rm -rf \"\$d\"' EXIT; tar -xf - -C \"\$d\"; \
     cd \"\$d\"; '$python' -I remote.py '$action' '$root'"
