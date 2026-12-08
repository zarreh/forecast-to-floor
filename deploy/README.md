# Deploying Forecast-to-Floor to the VPS

The setup matches the other zarreh.ai demos: Docker Compose bound to localhost, nginx and certbot
in front. Nothing is trained on the server; it serves a database seed exported from the dev
machine.

## 1. On the dev machine

```bash
make up db                      # dev Postgres with the loaded data
# ... run the experiments, final forecast and staffing studies (see the root README)
deploy/seed.sh export           # -> artifacts/seed.sql.gz (a few MB)
scp artifacts/seed.sql.gz vps:~/forecast-to-floor/
```

## 2. On the VPS (first time)

1. **DNS:** add an `A` record `f2f.zarreh.ai → <VPS IP>`.
2. **Code:** `git clone https://github.com/zarreh/forecast-to-floor && cd forecast-to-floor`.
3. **Secrets:** create `deploy/prod.env` (git-ignored, never committed) with:

    | Variable | Value |
    | --- | --- |
    | `POSTGRES_PASSWORD` | a long random string |
    | `OPENAI_API_KEY` | your key (agent model) |
    | `F2F_LLM_MODEL` | optional, defaults to `gpt-4.1-mini` |
    | `APP_PORT` | optional, defaults to `8095` |
    | `F2F_AGENT_DAILY_BUDGET` | optional global cap on agent runs per day (default 800) |
    | `F2F_THREAD_RETENTION_DAYS` | optional; conversations idle this many days are deleted (default 1) |
    | `LANGSMITH_TRACING` | optional; `true` to trace agent runs to LangSmith (needs the key) |
    | `LANGSMITH_API_KEY` | optional; LangSmith API key |
    | `LANGSMITH_PROJECT` | optional; defaults to `forecast-to-floor` |

4. **Start and seed:**

    ```bash
    deploy/deploy.sh
    deploy/seed.sh import ~/forecast-to-floor/seed.sql.gz
    curl -s localhost:8095/api/health
    ```

5. **nginx + TLS:**

    ```bash
    sudo cp deploy/nginx-f2f.zarreh.ai.conf /etc/nginx/sites-available/f2f.zarreh.ai
    sudo ln -s /etc/nginx/sites-available/f2f.zarreh.ai /etc/nginx/sites-enabled/
    sudo nginx -t && sudo systemctl reload nginx
    sudo certbot --nginx -d f2f.zarreh.ai
    ```

## Updates

`deploy/deploy.sh` pulls, rebuilds and restarts. After new results, export a fresh seed and
run `deploy/seed.sh import` again.

**Logs:** `docker compose -f docker-compose.prod.yml --env-file deploy/prod.env logs -f app`
