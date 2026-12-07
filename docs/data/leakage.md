# Leakage rules

A forecast made on day *t* can only use what is known on day *t*. The competition files mix
columns that are **known ahead** (they appear in the test set) with columns that are only
**observed after the fact** (they exist only in train).

| Column | Known ahead? | Allowed use |
| --- | :---: | --- |
| `holiday`, `holiday_name` | ✅ | Future covariate |
| `shops_closed` | ✅ | Future covariate |
| `school_holidays`, `winter_school_holidays` | ✅ | Future covariate |
| `user_activity_1`, `user_activity_2` | ❌ | Lagged, as of the forecast origin only |
| `shutdown`, `mini_shutdown`, `blackout`, `frankfurt_shutdown`, `warehouse_limited` | ❌ | Cleaning / outlier flags for history only |
| `mov_change` | ❌ | Lagged, as of the forecast origin only |
| `precipitation`, `snow` | ❌ | Lagged, as of the forecast origin only |

In `core.calendar`, train-only columns are `NULL` for future dates, so a feature that relies on
them fails loudly instead of leaking. The backtester enforces the same rule by cutting all
observed data at each origin.
