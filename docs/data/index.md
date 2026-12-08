---
title: "Problem & data"
description: "The business question, the Rohlik dataset, data quality and how closures are handled."
---

# Problem & data

## The business problem

An e-grocery warehouse picks and packs every order for delivery the next day. Two decisions are
tied to the number of orders, and both are made weeks ahead:

1. **How many orders will arrive each day?** The next 61 days, per warehouse.
2. **How many people are needed on which shift?** Permanent workers are rostered for whole weeks;
   overtime, temp-agency hours and (costly) unmet work absorb the gap on the day.

A forecast that is a few points too low means overtime, late deliveries and unmet work; one that
is too high means paid idle hours. The project connects both questions end to end and, crucially,
carries the *uncertainty* of the forecast into the staffing decision.

```mermaid
flowchart LR
    H["History +<br/>calendar"] --> F["Forecast<br/>61 days"] --> U["Demand<br/>scenarios"] --> R["Roster<br/>(weeks ahead)"] --> D["Daily recourse<br/>OT · temps"] --> K["Cost +<br/>service level"]
```

## The dataset

Source: [Rohlik Orders Forecasting Challenge](https://www.kaggle.com/competitions/rohlik-orders-forecasting-challenge)
(Kaggle, 2024). The task is to predict **daily orders per warehouse**.

| Warehouse | Country | History starts | Days in train | Mean daily orders |
| --- | --- | --- | ---: | ---: |
| Prague_1 | CZ | 2020-12-05 | 1,193 | 8,535 |
| Brno_1 | CZ | 2020-12-05 | 1,193 | 7,275 |
| Budapest_1 | HU | 2020-12-05 | 1,154 | 5,556 |
| Prague_2 | CZ | 2020-12-05 | 1,193 | 5,142 |
| Prague_3 | CZ | 2020-12-05 | 1,193 | 4,706 |
| Munich_1 | DE | 2021-07-21 | 785 | 3,396 |
| Frankfurt_1 | DE | 2022-02-18 | 629 | 1,499 |

- **Train:** 2020-12-05 to 2024-03-15, 7,340 rows.
- **Test:** 2024-03-16 to 2024-05-15 (61 days), 397 rows. Warehouses skip days in the test set
  (Munich and Frankfurt have 48 rows, Budapest 57): closed days are not forecast.
- **Calendars:** a per-warehouse calendar covers 2019-01-01 to 2024-12-07, so holidays, school
  holidays and shop closures are known for any forecast date.
- **Scale:** Prague_1 is about six times Frankfurt_1, which is why [WMAPE](../forecast/methodology.md#metrics)
  is the main metric and the model target is scale-free.

| File | Content |
| --- | --- |
| `train.csv` | Orders plus calendar, weather, operational flags and two user-activity signals |
| `test.csv` | Ids, warehouse, date and the known-ahead calendar flags |
| `train_calendar.csv`, `test_calendar.csv` | Calendar per warehouse and date |
| `solution_example.csv` | Submission format (`id, orders`) |

Every file is checked against the SHA-256 checksums in `configs/data_manifest.yaml` when it is
fetched, and the data is never redistributed in the repository.

## Data quality and closures

- **Missing days are closures, not errors.** Public holidays and Sundays account for most gaps
  (table in [Exploratory analysis](eda.md#missing-days)). Models train only on open days, and
  look-back features are computed on the calendar, not on row offsets.
- **Disrupted days are cleaned from training targets.** `shutdown`, `mini_shutdown`, `blackout`
  and `frankfurt_shutdown` mark days with abnormal volume. They are observed after the fact, so
  they clean history but can never be used to predict the future
  ([Leakage rules](leakage.md)).
- **Young warehouses are handled explicitly.** A warehouse is scored at an origin only once it
  has 90 days of history, and Prophet switches off yearly seasonality below 400 days of history.
- **Growth is the rule.** Munich grew more than 50% in early 2024, which is why the target is
  [level-normalised](../forecast/features.md#target).

## What is in this section

<div class="grid cards" markdown>

-   :material-chart-line: **[Exploratory analysis](eda.md)**

    Levels, growth, weekly profile, holiday effects: the findings that shaped the design.

-   :material-shield-lock-outline: **[Leakage rules](leakage.md)**

    Which columns are known ahead, and what a model may see at a forecast origin.

-   :material-database-outline: **[Database](database.md)**

    Five Postgres schemas and an entity-relationship diagram of the tables.

</div>
