# The dataset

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
- **Test:** 2024-03-16 to 2024-05-15 (61 days), 397 rows. Some warehouses skip days in the test
  set (Munich and Frankfurt have 48 rows and Budapest has 57), so closed days are not forecast.
- **Calendars:** a per-warehouse calendar covers 2019-01-01 to 2024-12-07, so known-ahead flags
  (holidays, school holidays, shops closed) are available for any forecast date.
- **Kaggle metric:** MAPE on the test rows. This project also reports WMAPE and bias, which are
  more stable when volumes differ a lot between warehouses (Frankfurt is about 6× smaller than
  Prague_1).

## Files

| File | Content |
| --- | --- |
| `train.csv` | Orders plus calendar, weather, operational flags and two user-activity signals |
| `test.csv` | Ids, warehouse, date and the known-ahead calendar flags |
| `train_calendar.csv` / `test_calendar.csv` | Calendar per warehouse and date |
| `solution_example.csv` | Submission format (`id, orders`) |
