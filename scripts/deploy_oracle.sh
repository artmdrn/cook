#!/usr/bin/env bash
set -euo pipefail

: "${ORACLE_HOST:?Set ORACLE_HOST, for example ubuntu@203.0.113.10}"
: "${ORACLE_DEPLOY_PATH:=/opt/cantor}"
: "${ORACLE_SSH_OPTS:=}"

RSYNC_EXCLUDES=(
  --exclude .git
  --exclude .venv
  --exclude .env
  --exclude .env.suno
  --exclude .cache
  --exclude public
  --exclude state
  --exclude __pycache__
)

rsync -az --delete "${RSYNC_EXCLUDES[@]}" ${ORACLE_SSH_OPTS} ./ "${ORACLE_HOST}:${ORACLE_DEPLOY_PATH}/"

ssh ${ORACLE_SSH_OPTS} "${ORACLE_HOST}" "ORACLE_DEPLOY_PATH='${ORACLE_DEPLOY_PATH}' bash -s" <<'REMOTE'
set -euo pipefail
cd "${ORACLE_DEPLOY_PATH}"
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .

if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
  echo "Created ${ORACLE_DEPLOY_PATH}/.env; fill it with production secrets before enabling the timer." >&2
fi

if [ ! -f .env.suno ]; then
  cp .env.suno.example .env.suno
  chmod 600 .env.suno
  echo "Created ${ORACLE_DEPLOY_PATH}/.env.suno; fill SUNO_COOKIE/TWOCAPTCHA_KEY before starting the gateway." >&2
fi

if command -v docker >/dev/null 2>&1; then
  docker compose -f docker-compose.oracle.yml up -d
else
  echo "Docker is not installed on the Oracle host; install Docker before starting the Suno gateway." >&2
fi

sudo cp deploy/systemd/cantor.service /etc/systemd/system/cantor.service
sudo cp deploy/systemd/cantor.timer /etc/systemd/system/cantor.timer
sudo systemctl daemon-reload
sudo systemctl enable cantor.timer

echo "Cantor code deployed. After filling .env and .env.suno, run:"
echo "  sudo systemctl start cantor.timer"
echo "  sudo systemctl start cantor.service"
REMOTE
