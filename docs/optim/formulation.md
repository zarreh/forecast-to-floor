---
title: "Formulation"
description: "From orders to required hours, the assumptions table and the two-stage mixed-integer model."
---

# Formulation

## From orders to hours

Required paid hours per warehouse *w*, day *d* and shift *s*:

$$
\text{req}_{w,d,s} = \text{orders}_{w,d} \cdot \frac{\text{minutes per order}_w}{60 \cdot \text{utilisation}} \cdot \text{share}_s
$$

## Assumptions

All values live in `configs/optim.yaml` (seed 7) and are written to `optim.warehouse_params` by
`f2f optim params`. They are **synthetic**.

| Assumption | Value |
| --- | --- |
| Minutes per order (pick + pack + dispatch) | 9–12, drawn per warehouse |
| Utilisation (productive share of paid time) | 85% |
| Shifts and workload share | early 40% · late 45% · night 15%, 8 hours each (starts 06:00, 14:00, 22:00) |
| Base wage (EUR/hour) | CZ 9.5 · HU 8.0 · DE 16.0 (±5% per warehouse) |
| Overtime / temp agency / unmet hour | 1.35× / 1.6× / 4× base wage |
| Overtime limit | 2 hours per rostered worker per shift |
| Temp capacity | 20% of average shift hours per warehouse; the three Prague warehouses share one agency pool capped at 60% of their combined caps |
| Maximum permanent headcount | 1.6× the workers needed on an average day (last 90 days) |
| Minimum staffing | 3 permanent workers per shift on open days |
| Roster patterns | 21 ways to work 5 of 7 days (named by days off, for example `off_sasu` = Saturday and Sunday off) |

## Two-stage model

**Stage 1, decided now:** a weekly roster. $y_{w,p,s} \in \mathbb{Z}_{\ge 0}$ is the number of
permanent workers on pattern *p* and shift *s*. The roster repeats over the whole 61-day horizon.
Workers present on a day:

$$
\text{present}_{w,d,s} = \sum_p \text{works}_{p,\text{weekday}(d)} \; y_{w,p,s}
$$

**Stage 2, decided each day once demand is known:** overtime $o$, temp hours $t$ and unmet hours
$u$ per demand scenario $\xi$ with probability $\pi_\xi$.

$$
\begin{aligned}
\min\; & \sum_{w,d,s} c_w H\,\text{present}_{w,d,s}
 + \sum_\xi \pi_\xi \sum_{w,d,s} c_w\big(1.35\,o_{\xi wds} + 1.6\,t_{\xi wds} + 4\,u_{\xi wds}\big) \\
\text{s.t. } & H\,\text{present}_{w,d,s} + o_{\xi wds} + t_{\xi wds} + u_{\xi wds} \ge \text{req}_{\xi wds} \\
& o_{\xi wds} \le 2\,\text{present}_{w,d,s} \qquad t_{\xi wds} \le \text{tempcap}_{w,s} \qquad \textstyle\sum_{w \in \text{pool}} t_{\xi wds} \le \text{poolcap}_s \\
& \text{present}_{w,d,s} \ge 3 \text{ on open days} \qquad \textstyle\sum_{p,s} y_{w,p,s} \le \text{maxheadcount}_w
\end{aligned}
$$

where $c_w$ is the base wage and $H = 8$ the shift length.

- **Deterministic plan:** one scenario, the point forecast.
- **Stochastic plan:** 30 scenarios sampled from the forecast error model
  ([Uncertainty](../forecast/uncertainty.md)), with equal probabilities.

### Decomposition and solving

Solved with **Pyomo + HiGHS**. Warehouses that share nothing are solved as independent
sub-problems (the Prague pool together, every other warehouse alone), which is an exact
decomposition. A 30-scenario stochastic plan solves to a 0.5% MIP gap in 13–21 seconds in total
(about 0.5 s for a deterministic plan), and the Prague pool is the largest block with about 50k
variables.

With the roster fixed, the model is an LP that prices a plan against any demand, which is exactly
what the out-of-sample evaluation does.

## Out-of-sample evaluation

A plan is only as good as its cost when reality arrives. Each roster is **frozen** and priced
against:

- `oos`: 200 fresh scenarios that the optimiser never saw (different seed), with recourse
  re-optimised per scenario;
- `actual`: the real orders, for backtest studies where actuals are known.

KPIs per plan: expected and P90 cost, the cost split (roster, overtime, temps, unmet), idle hours
and service level (share of required hours covered). The **VSS** is the expected out-of-sample
cost of the deterministic roster minus that of the stochastic roster.
