# Deploy Cantor now

This repository now includes deployment scripts, but the deployment itself requires secrets and target details that are not present in this container.

## Required values

Oracle:

- `ORACLE_HOST`, for example `ubuntu@203.0.113.10`.
- SSH key or agent access from the machine running `scripts/deploy_oracle.sh`.
- Production `.env` values: Telegram API ID/hash, Anthropic key, and `PUBLIC_BASE_URL=https://cantor.m-d-r-n.com`.
- Production `.env.suno` values: `SUNO_COOKIE` and `TWOCAPTCHA_KEY`.

Cloudflare:

- `CF_API_TOKEN` with DNS edit access for `m-d-r-n.com`.
- `CF_ZONE_ID` for the `m-d-r-n.com` zone.
- `CANTOR_DNS_CONTENT`, either the Oracle public IP for an `A` record or a canonical hostname for a `CNAME` record.

## Deploy Oracle

```bash
export ORACLE_HOST=ubuntu@YOUR_ORACLE_IP
./scripts/deploy_oracle.sh
```

The script copies this repository to `/opt/cantor`, installs the package, creates `.env` and `.env.suno` from examples if they are missing, starts the Suno gateway when Docker is available, and installs the systemd unit/timer.

After filling `/opt/cantor/.env` and `/opt/cantor/.env.suno` on Oracle, start a run:

```bash
sudo systemctl start cantor.service
sudo systemctl status cantor.service
sudo systemctl start cantor.timer
```

## Configure Cloudflare DNS

For an Oracle public IP:

```bash
export CF_API_TOKEN=...
export CF_ZONE_ID=...
export CANTOR_DNS_TYPE=A
export CANTOR_DNS_CONTENT=YOUR_ORACLE_IP
./scripts/configure_cloudflare_dns.sh
```

For a hostname target:

```bash
export CF_API_TOKEN=...
export CF_ZONE_ID=...
export CANTOR_DNS_TYPE=CNAME
export CANTOR_DNS_CONTENT=target.example.com
./scripts/configure_cloudflare_dns.sh
```

## Verify

```bash
curl -I https://cantor.m-d-r-n.com/feed.xml
systemctl status cantor.timer
journalctl -u cantor.service -n 100 --no-pager
```
