# Data

Everything needed to run the project is committed here, so a fresh clone needs no Kaggle access
and no training.

| Path | What | Size |
| --- | --- | ---: |
| `raw/` | The five original files of the [Rohlik Orders Forecasting Challenge](https://www.kaggle.com/competitions/rohlik-orders-forecasting-challenge) (`train`, `test`, the two calendars and `solution_example`), verified against the SHA-256 sums in `configs/data_manifest.yaml` | 1.4 MB |
| `seed/seed.sql.gz` | A dump of the `core`, `forecast` and `optim` schemas: curated data, every backtest, the final forecast with its SHAP explanation, the staffing parameters and plans | 5.9 MB |

```bash
make up && make seed     # restore the database from the seed: the dashboard and agent work at once
make up db               # or rebuild core from raw/ (the experiments are re-run separately)
deploy/seed.sh export    # refresh the seed after new results, then commit it
```

The competition data belongs to Rohlik Group and Kaggle and is shared under the competition's
terms; it is included only so this portfolio project is reproducible. Staffing costs and
productivity are synthetic.
