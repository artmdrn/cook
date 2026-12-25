# Put Cantor on a server

You need a small Linux server (a free Oracle Cloud VM is enough) with Python 3.11 or newer, and SSH
access to it with `sudo`.

## 1. Point the name at the server

In Cloudflare DNS for `m-d-r-n.com`, add an `A` record `cantor` with the server's IP. Or:

```bash
export CF_API_TOKEN=...            # permission: Zone → DNS → Edit, for m-d-r-n.com only
export CF_ZONE_ID=...
export CANTOR_DNS_CONTENT=YOUR_SERVER_IP
export CANTOR_DNS_PROXIED=false    # so that certbot can get a certificate in step 3
./scripts/configure_cloudflare_dns.sh
```

## 2. Deploy

```bash
ssh ubuntu@YOUR_SERVER_IP sudo apt install -y python3-venv nginx certbot python3-certbot-nginx
ORACLE_HOST=ubuntu@YOUR_SERVER_IP ./scripts/deploy_oracle.sh
```

This copies the code to `/opt/cantor`, installs it, and adds a systemd timer and an nginx site. Run it
again to update. It never touches `.env`, `inbox/`, `public/` or `state/` on the server.

Oracle blocks ports 80 and 443 twice: open them in the VM's security list and in its own `iptables`.

## 3. Finish on the server

```bash
cd /opt/cantor
nano .env
.venv/bin/recipe-songcast login            # phone number and code, once
sudo certbot --nginx -d cantor.m-d-r-n.com
sudo systemctl start cantor.service        # first run
sudo systemctl enable --now cantor.timer   # from now on, every hour
```

## 4. Check

```bash
curl -I https://cantor.m-d-r-n.com/feed.xml
systemctl list-timers cantor.timer
journalctl -u cantor.service -n 50 --no-pager
```

Paste the feed address into a podcast app. When it looks right, submit it to
[Apple Podcasts](https://podcastsconnect.apple.com) and
[Spotify](https://creators.spotify.com). Both send a code to `PODCAST_OWNER_EMAIL`.

## Back up

Everything you cannot make again is in `/opt/cantor/state` and `/opt/cantor/public`.
`.cache/telegram.session` opens your Telegram account: do not copy it around.
