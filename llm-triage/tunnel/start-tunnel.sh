#!/usr/bin/env bash
set -euo pipefail

PROXMOX_HOST="${1:-<PROXMOX_IP>}"
BACKEND_DB_IP="172.52.225.14"
LOCAL_PORT="11434"
REMOTE_PORT="11434"

if [[ "$PROXMOX_HOST" == "<PROXMOX_IP>" ]]; then
  echo "Kullanim: $0 <PROXMOX_IP>"
  exit 1
fi

echo "Ters SSH tuneli baslatiliyor: Backend-db (${BACKEND_DB_IP}:${REMOTE_PORT}) -> Fedora (127.0.0.1:${LOCAL_PORT})"
exec autossh -M 0 -N \
  -o "ServerAliveInterval 30" \
  -o "ServerAliveCountMax 3" \
  -o "ExitOnForwardFailure=yes" \
  -J "root@${PROXMOX_HOST}" \
  -R "${REMOTE_PORT}:127.0.0.1:${LOCAL_PORT}" \
  "root@${BACKEND_DB_IP}"
