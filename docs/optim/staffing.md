# Staffing optimisation

The forecast says how many orders are coming. The staffing model decides **who works when** so
those orders get picked and packed at the lowest cost, and it does that knowing the forecast is
uncertain. Code: `forecast_to_floor.optim`.

!!! warning "Synthetic assumptions"
    Rohlik's labour data is not public. Productivity, wages, shift shares, premiums and capacities
    are plausible placeholders, all in `configs/optim.yaml` and generated with a fixed seed
    (`f2f optim params`). The method is the point; the euro amounts are illustrative.

## From orders to hours

Required paid hours per warehouse *w*, day *d* and shift *s*:

$$
\text{req}_{w,d,s} = \text{orders}_{w,d} \cdot \frac{\text{minutes per order}_w}{60 \cdot \text{utilisation}} \cdot \text{share}_s
$$

| Assumption | Value |
| --- | --- |
| Minutes per order (pick + pack + dispatch) | 9–12, per warehouse |
| Utilisation (productive share of paid time) | 85% |
| Shifts and workload share | early 40% · late 45% · night 15%, 8 hours each |
| Base wage (EUR/hour) | CZ 9.5 · HU 8.0 · DE 16.0 (±5% per warehouse) |
| Overtime / temp agency / unmet hour | 1.35× / 1.6× / 4× base wage |
| Overtime limit | 2 hours per rostered worker per shift |
| Temp capacity | 20% of average shift hours per warehouse; the three Prague warehouses share one agency pool capped at 60% of their combined caps |
| Minimum staffing | 3 permanent workers per shift on open days |

## Two-stage model

**Stage 1, decided now:** a weekly roster. $y_{w,p,s} \in \mathbb{Z}_{\ge 0}$ is the number of
permanent workers on pattern *p* (one of the 21 ways to work 5 of 7 days) and shift *s*. The
roster repeats over the whole 61-day horizon. Workers present on a day:

$$
\text{present}_{w,d,s} = \sum_p \text{works}_{p,\text{weekday}(d)} \; y_{w,p,s}
$$

**Stage 2, decided each day once demand is known:** overtime $o$, temp hours $t$ and unmet hours
$u$ per demand scenario $\xi$.

$$
\begin{aligned}
\min\; & \sum_{w,d,s} c_w H\,\text{present}_{w,d,s}
 + \sum_\xi \pi_\xi \sum_{w,d,s} c_w\big(1.35\,o_{\xi wds} + 1.6\,t_{\xi wds} + 4\,u_{\xi wds}\big) \\
\text{s.t. } & H\,\text{present}_{w,d,s} + o_{\xi wds} + t_{\xi wds} + u_{\xi wds} \ge \text{req}_{\xi wds} \\
& o_{\xi wds} \le 2\,\text{present}_{w,d,s} \qquad t_{\xi wds} \le \text{tempcap}_{w,s} \qquad \textstyle\sum_{w \in \text{pool}} t_{\xi wds} \le \text{poolcap}_s \\
& \text{present}_{w,d,s} \ge 3 \text{ on open days} \qquad \textstyle\sum_{p,s} y_{w,p,s} \le \text{maxheadcount}_w
\end{aligned}
$$

- **Deterministic plan:** one scenario, the point forecast.
- **Stochastic plan:** 30 scenarios sampled from the forecast error model
  ([Uncertainty](../forecast/uncertainty.md)), with equal probabilities.

Solved with **Pyomo + HiGHS**. Warehouses that share nothing are solved as independent
sub-problems (the Prague pool together, every other warehouse alone), which is an exact
decomposition. A 30-scenario plan for the Prague pool has about 50k variables and solves to a
0.5% gap in seconds.

## Out-of-sample evaluation

A plan is only as good as its cost when reality arrives. Each roster is **frozen** and priced
against:

- `oos`: 200 fresh scenarios that the optimiser never saw (different seed), with recourse
  re-optimised per scenario;
- `actual`: the real orders, for backtest studies where actuals are known.

The difference in expected out-of-sample cost between the deterministic and the stochastic
roster is the **value of the stochastic solution (VSS)**. KPIs per plan: expected and P90 cost,
cost split (roster, overtime, temps, unmet), idle hours and service level (share of required hours
covered).

## What-if analysis

`run_what_if` (API `POST /api/staffing/what-if`, agent tool `run_staffing_what_if`) re-plans the
test period with bounded overrides and compares the result with the baseline plan:

| Override | Range |
| --- | --- |
| Demand multiplier | 0.7–1.5 |
| Minutes-per-order multiplier (productivity) | 0.7–1.3 |
| Wage multiplier | 0.8–1.5 |
| Overtime premium | 1.0–2.5× |
| Temp premium | 1.0–3.0× |
| Max overtime hours per shift | 0–4 |
| Temp capacity multiplier | 0–3 |

The bounds keep the public demo fast and the answers meaningful.

## Results

Plans use the final forecast ensemble. Each study plans the 61 days after its origin;
deterministic and stochastic rosters are then priced against 200 out-of-sample scenarios and,
for backtest windows, against the actual orders. Reproduce with `f2f optim study`.

| Study | Headcount (det → stoch) | VSS out of sample | Stochastic vs deterministic on **actual** orders |
| --- | --- | ---: | ---: |
| Test period (2024-03-16 → 05-15) | 1,543 → 1,487 | €17k (0.3%) | n/a (actuals hidden) |
| Backtest 2023-03-15 | 1,255 → 1,211 | €9k (0.2%) | −€32k (stochastic 0.7% more expensive) |
| Backtest 2023-11-15 | 1,528 → 1,486 | €11k (0.2%) | −€16k (0.3% more expensive) |
| Backtest 2024-01-14 | 1,625 → 1,588 | €17k (0.3%) | **+€52k (0.9% cheaper)** |

The stochastic plan runs a leaner permanent roster and leans on overtime and temps when demand
comes in high. Its expected cost is consistently lower, but **only by 0.2–0.3%**, and on real
demand it won once and lost twice, depending on which way demand surprised. The deterministic
plan stays competitive because recourse is cheap and plentiful here.

### When does planning for uncertainty pay?

Shrinking the recourse options (test period, 100 evaluation scenarios;
`scripts/vss_sensitivity.py`):

| Flexibility | Headcount (det → stoch) | Det. cost | Stoch. cost | VSS |
| --- | --- | ---: | ---: | ---: |
| Base case (2 h overtime, full temp pool) | 1,543 → 1,487 | €5.90M | €5.89M | €10k (0.2%) |
| 1 h overtime per shift | 1,544 → 1,512 | €5.93M | €5.93M | €6k (0.1%) |
| 1 h overtime, half the temp pool | 1,546 → 1,531 | €5.98M | €5.97M | €7k (0.1%) |
| **No overtime, half the temp pool** | 1,560 → **1,599** | €6.21M | €6.18M | **€30k (0.5%)** |

With flexible recourse, the stochastic roster is *leaner* than the deterministic one. Once
overtime is gone, it flips to *more* permanent staff than the point-forecast plan, a hedge the
deterministic model can't make, and its value more than doubles. The value of a probabilistic
forecast depends on how much the operation can still adjust on the day.
