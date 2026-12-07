# Getting started

Requirements: [uv](https://docs.astral.sh/uv/), Docker with the compose plugin, Python 3.12.

```bash
make install   # Python deps + pre-commit hooks
make up        # Postgres (localhost:55433) and MLflow (http://localhost:5050)
make data      # download the competition files (see below)
make db        # migrate the schema and load raw + core tables
make check     # lint, type-check, unit tests
make test-db   # integration tests against Postgres
```

## Getting the data

`make data` uses the Kaggle API. It needs an API token in `~/.kaggle/kaggle.json` (Kaggle →
Settings → *Create New Token*), and you must accept the competition rules on the competition page.
If you already have the original CSVs, copy them instead:

```bash
make data DATA_FROM=/path/to/folder/with/csvs
```

Either way, every file is checked against the SHA-256 checksums in `configs/data_manifest.yaml`.

## Configuration

Settings are environment variables with the `F2F_` prefix
(`forecast_to_floor.settings.Settings`):

| Variable | Default |
| --- | --- |
| `F2F_DATABASE_URL` | `postgresql+psycopg://f2f:f2f@localhost:55433/f2f` |
| `F2F_MLFLOW_TRACKING_URI` | `http://localhost:5050` |
| `F2F_DATA_DIR` | `./data` |
