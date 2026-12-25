#!/usr/bin/env bash
# Install or update Cantor on a Linux server with systemd and nginx. Safe to run again.
#   ORACLE_HOST=ubuntu@203.0.113.10 ./scripts/deploy_oracle.sh
set -euo pipefail
cd "$(dirname "$0")/.."

: "${ORACLE_HOST:?Set ORACLE_HOST, for example ubuntu@203.0.113.10}"
: "${ORACLE_DEPLOY_PATH:=/opt/cantor}"
: "${CANTOR_HOSTNAME:=cantor.m-d-r-n.com}"
: "${ORACLE_SSH_OPTS:=}" # for example "-i ~/.ssh/oracle"

# shellcheck disable=SC2086 # several options are allowed
ssh ${ORACLE_SSH_OPTS} "${ORACLE_HOST}" \
  "sudo mkdir -p '${ORACLE_DEPLOY_PATH}' && sudo chown \"\$(id -un)\" '${ORACLE_DEPLOY_PATH}'"

# --delete removes code that left the repository. What lives only on the server is excluded.
rsync -az --delete -e "ssh ${ORACLE_SSH_OPTS}" \
  --include /.env.example --include /.env.suno.example --exclude '/.env*' \
  --exclude /.git --exclude /.venv --exclude /.cache \
  --exclude /inbox --exclude /public --exclude /state \
  --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache \
  ./ "${ORACLE_HOST}:${ORACLE_DEPLOY_PATH}/"

# shellcheck disable=SC2086
ssh ${ORACLE_SSH_OPTS} "${ORACLE_HOST}" \
  "DEPLOY_PATH='${ORACLE_DEPLOY_PATH}' SITE_HOST='${CANTOR_HOSTNAME}' bash -s" <<'REMOTE'
set -euo pipefail
cd "${DEPLOY_PATH}"
python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet .
mkdir -p inbox public state .cache
chmod 700 inbox state .cache

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created ${DEPLOY_PATH}/.env: fill it in."
fi
chmod 600 .env

fill() {
  sed -e "s|@USER@|$(id -un)|g" -e "s|@PATH@|${DEPLOY_PATH}|g" -e "s|@HOST@|${SITE_HOST}|g" "$1"
}
fill deploy/systemd/cantor.service | sudo tee /etc/systemd/system/cantor.service >/dev/null
sudo cp deploy/systemd/cantor.timer /etc/systemd/system/cantor.timer
sudo systemctl daemon-reload

site=/etc/nginx/sites-available/cantor.conf
if ! command -v nginx >/dev/null; then
  echo "nginx is missing: sudo apt install nginx certbot python3-certbot-nginx, then run this again."
elif [ ! -f "${site}" ]; then # certbot edits this file later: never overwrite it
  fill deploy/nginx/cantor.conf | sudo tee "${site}" >/dev/null
  sudo ln -sf "${site}" /etc/nginx/sites-enabled/cantor.conf
  sudo nginx -t
  sudo systemctl reload nginx
fi

if [ -f .cache/telegram.session ]; then
  sudo systemctl enable --now cantor.timer
  echo "Deployed. Cantor runs every hour."
else
  echo "Deployed. Now, on the server, in ${DEPLOY_PATH}:"
  echo "  1. fill in .env"
  echo "  2. .venv/bin/recipe-songcast login      # phone number and code, once"
  echo "  3. sudo systemctl enable --now cantor.timer"
fi
REMOTE
