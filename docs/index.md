# Forecast-to-Floor

**From a daily orders forecast to a warehouse staffing plan, with an AI analyst on top.**

Rohlik Group runs e-grocery fulfilment warehouses across Central Europe. Every day each
warehouse has to know how many orders are coming and how many people it needs on the floor
to pick and pack them. This project connects those two questions end to end:

```mermaid
flowchart LR
    A[Daily orders history<br/>+ calendar] --> B[Forecast<br/>experiments & selection]
    B --> C[Point forecast<br/>+ scenarios]
    C --> D[Staffing MILP<br/>roster · overtime · temps]
    B --> E[(Postgres)]
    D --> E
    E --> F[AI analyst<br/>LangGraph agent]
    E --> G[Dashboard]
    F --> G
```

| Part | What it shows |
| --- | --- |
| **Forecast** | Rolling-origin backtests of LightGBM, XGBoost, AutoARIMA, Prophet and TFT, scored on WMAPE and bias with breakdowns and tracked in MLflow. |
| **Optimize** | A staff-scheduling MILP that turns the forecast and its uncertainty into a roster. |
| **Explain** | An agent that answers questions over forecasts, model comparisons and staffing plans, inside a dashboard. |

!!! note "Ground rule"
    The Kaggle test period is never used to tune or select models. Selection happens on
    backtests over the training period. The test period is used only for the final forecast,
    which is scored by a Kaggle late submission.
