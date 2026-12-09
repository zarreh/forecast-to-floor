# VPS deployment: instructions for the deploying agent

Goal: serve Forecast-to-Floor at https://f2f.zarreh.ai from this VPS. Docker Compose runs the
app and Postgres, bound to `127.0.0.1:8095`; nginx and certbot sit in front. Nothing is trained
on the server: the database is restored from `data/seed/seed.sql.gz`, which is in the repo.

Rules: other sites already run on this VPS. Do not stop, restart or edit anything that is not
part of this project. Never print, log or commit secret values. Stop and ask the user if a check
below fails in a way these instructions do not cover.

## 0. Preconditions (verify, do not fix silently)

```bash
docker --version && docker compose version     # Docker with the compose plugin
nginx -v && certbot --version
ss -ltn | grep -E ':8095\b' || echo "8095 free"   # if taken, pick another APP_PORT AND edit the nginx file to match
dig +short f2f.zarreh.ai                         # must equal this VPS's public IP; if empty, ask the user to add the A record
```

## 1. Code

```bash
git clone https://github.com/zarreh/forecast-to-floor && cd forecast-to-floor
```

## 2. Secrets: `deploy/prod.env` (git-ignored; create it, never commit it)

Ask the user for the OpenAI key (a dedicated key with a spend limit is preferred). Generate the
DB password yourself.

```bash
umask 077
cat > deploy/prod.env <<EOF
POSTGRES_PASSWORD=$(openssl rand -hex 24)
OPENAI_API_KEY=<value from the user>
EOF
```

Optional lines: `F2F_LLM_MODEL` (default `gpt-4.1-mini`), `APP_PORT` (default `8095`),
`F2F_AGENT_DAILY_BUDGET` (default 800 runs/day), `F2F_THREAD_RETENTION_DAYS` (default 1),
`LANGSMITH_TRACING`/`LANGSMITH_API_KEY`/`LANGSMITH_PROJECT`.
Do not add quotes around values.

## 3. Start and seed (order matters)

```bash
deploy/deploy.sh          # git pull, build image (~1-2 min), start db + app, run migrations
deploy/seed.sh import     # restore core/forecast/optim from data/seed/seed.sql.gz
curl -s localhost:8095/api/health
```

Expected: the health call returns OK JSON, and `docker compose -f docker-compose.prod.yml
--env-file deploy/prod.env ps` shows `db` and `app` as healthy. Sanity-check the data:

```bash
docker compose -f docker-compose.prod.yml --env-file deploy/prod.env exec -T db \
  psql -U f2f -d f2f -c "select count(*) from core.daily_orders"    # expect 7340
```

## 4. nginx + TLS

```bash
sudo cp deploy/nginx-f2f.zarreh.ai.conf /etc/nginx/sites-available/f2f.zarreh.ai
sudo ln -s /etc/nginx/sites-available/f2f.zarreh.ai /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx     # only reload if nginx -t passes
sudo certbot --nginx -d f2f.zarreh.ai
```

## 5. Verify

```bash
curl -sI https://f2f.zarreh.ai/ | head -1            # HTTP/2 200
curl -s https://f2f.zarreh.ai/api/health
```

Then ask the user to open the site and send one prompt on the agent page (the first real
OpenAI call). If the agent errors, check `logs -f app` for an auth or quota message.

## Later updates

```bash
cd forecast-to-floor && deploy/deploy.sh
deploy/seed.sh import        # only if data/seed/seed.sql.gz changed
```

Logs: `docker compose -f docker-compose.prod.yml --env-file deploy/prod.env logs -f app`.
Roll back: `git checkout <previous-commit> && deploy/deploy.sh` (deploy.sh pulls with
`--ff-only`, so for a rollback run the compose `up -d --build` line from it by hand).
