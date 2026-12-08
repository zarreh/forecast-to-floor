---
title: "Engineering"
description: "Repository layout, tooling, quality gates and conventions."
---

# Engineering

The project is a single Python package plus a React app, built to be reproduced from a clean
clone. Conventions are written down in `AGENTS.md` and enforced by tooling.

## Repository layout

```text
forecast-to-floor/
├── src/forecast_to_floor/     # the package, one subpackage per concern
│   ├── data/                  #   Kaggle acquisition, raw/core loaders
│   ├── db/                    #   engine, SQLAlchemy models, Alembic migrations
│   ├── forecast/              #   panel, features, models, backtest, tuning, ensemble, final
│   ├── optim/                 #   parameters, MILP model, pipeline, what-if, store
│   ├── agent/                 #   LangGraph agent, tools, SQL guard, prompt
│   ├── api/                   #   FastAPI app, REST routes, AG-UI route, rate limits
│   ├── repository.py          #   read-side queries shared by API and agent
│   ├── settings.py            #   F2F_* settings
│   └── cli.py                 #   `f2f` command
├── configs/                   # YAML experiment, backtest and solver configs
├── tests/                     # unit tests; Postgres tests are marked @pytest.mark.db
├── evals/                     # live agent evaluation (question bank)
├── frontend/                  # React + Vite dashboard
├── data/                      # raw competition CSVs and the database seed (both committed)
├── deploy/                    # nginx, deploy and seed scripts (VPS)
├── docs/                      # this MkDocs site
├── scripts/                   # make_figures.py, vss_sensitivity.py
└── notebooks/                 # exploration only (jupytext); anything reused moves into the package
```

```mermaid
flowchart TB
    CLI["cli.py<br/>f2f"] --> DATA[data]
    CLI --> FORECAST[forecast]
    CLI --> OPTIM[optim]
    CLI --> DB[db]
    FORECAST --> DB
    OPTIM --> FORECAST
    OPTIM --> DB
    REPO[repository.py] --> DB
    AGENT[agent] --> REPO
    AGENT --> OPTIM
    API[api] --> REPO
    API --> AGENT
    API --> OPTIM
```

## Principles

- **No magic numbers in code.** Backtest origins, solver and labour assumptions, and experiment
  setups live in `configs/`.
- **One subpackage per concern**, with the database as the interface between stages.
- **Notebooks are for exploration only.** Reusable code moves into the package.
- **Docs change with behaviour.** The site is updated in the same commit as the behaviour.

## Tooling

| Concern | Tool | Gate |
| --- | --- | --- |
| Environment | **uv** (`uv sync`, `uv run`), Python 3.12; never raw `pip` | lockfile checked in |
| Lint and format | **ruff** (rules E, F, W, I, B, UP, SIM, RUF, N, PTH, PD) | `make lint` |
| Types | **mypy --strict** on `src/` with the pydantic plugin | `make typecheck` |
| Tests | **pytest** with markers `db`, `slow`, `eval` and `--strict-markers` | `make test` |
| Hooks | **pre-commit**: whitespace, YAML, large files, ruff, ruff-format, mypy | `make install` |
| CI | GitHub Actions: Python (lint, types, unit tests, strict docs build), frontend (check + build), Docker image build | on push and PR |
| Docs | **MkDocs Material** + mkdocstrings, built with `--strict` and deployed to GitHub Pages | `make docs-build` |

```bash
make check      # lint + typecheck + unit tests: everything CI runs, required before each commit
make test-db    # integration tests against the running Postgres (make up first)
make ui-check   # frontend typecheck + lint + Vitest
```

## Make targets

| Target | What it does |
| --- | --- |
| `make install` | `uv sync` and install git hooks |
| `make up` / `make down` | Start or stop Postgres and MLflow (Docker Compose; volumes persist) |
| `make seed` | Restore the dev database from the committed seed (`data/seed`): all results, no training |
| `make data` | Verify the committed raw data (re-fetch from Kaggle, or `DATA_FROM=<dir>`, if it's missing) |
| `make db` | Run migrations and load `raw` and `core` |
| `make serve` | Services, dashboard build, API and agent on <http://localhost:8090> |
| `make ui-install`, `ui-dev`, `ui-build`, `ui-check` | Frontend workflow |
| `make eval` | Live agent evaluation |
| `make figures` | Regenerate the documentation figures from the database |
| `make docs`, `make docs-build` | Serve the docs locally or build them strictly |

<div class="grid cards" markdown>

-   :material-cog-outline: **[Configuration](configuration.md)**

    Every `F2F_*` setting.

-   :material-console: **[Command line](cli.md)**

    The `f2f` command groups with their real `--help` output.

-   :material-database-cog-outline: **[Data platform](data-platform.md)**

    Migrations, MLflow and Optuna storage.

-   :material-server-outline: **[Deployment](deployment.md)**

    Docker, nginx and the seed-based VPS setup.

-   :material-test-tube: **[Testing](testing.md)**

    What is tested, where, and what is not.

</div>
