/** Model features as people read them, for SHAP drivers. Unknown names fall back to `humanize`. */

import { humanize } from "./format";

const NAMES: Record<string, string> = {
  horizon: "Days ahead",
  lvl7_ratio: "7-day level",
  lvl28_ratio: "28-day level",
  lvl91_ratio: "91-day level",
  cv28: "28-day volatility",
  trend28: "28-day trend",
  trend91: "91-day trend",
  last_ratio: "Last day's orders",
  sdow4_ratio: "Same weekday, last 4 weeks",
  sdow8_ratio: "Same weekday, last 8 weeks",
  origin_dow: "Cutoff weekday",
  yoy_ratio: "Same day last year",
  yoy_ratio_smooth: "Same days last year (smoothed)",
  yoy2_ratio: "Same day two years ago",
  yoy_growth: "Year-on-year growth",
  ua1_momentum: "User activity 1 momentum",
  ua2_momentum: "User activity 2 momentum",
  ua2_per_order: "User activity per order",
  dow: "Weekday",
  dom: "Day of month",
  month: "Month",
  week_of_year: "Week of year",
  days_to_month_end: "Days to month end",
  holiday: "Holiday",
  shops_closed: "Shops closed",
  winter_school_holidays: "Winter school holidays",
  school_holidays: "School holidays",
  holiday_group: "Holiday group",
  days_to_next_off: "Days to next day off",
  days_since_prev_off: "Days since last day off",
  off_next1: "Day off tomorrow",
  off_prev1: "Day off yesterday",
  off_next3: "Day off in the next 3 days",
  off_prev3: "Day off in the last 3 days",
  days_from_easter: "Days from Easter",
  days_from_xmas_eve: "Days from Christmas Eve",
  next_off_group: "Next day off (kind)",
  next_off_closed: "Next day off is a closure",
  days_to_next_closed: "Days to next closure",
  off_run_ahead: "Days off in a row ahead",
  event_ly_ratio: "Same event last year",
  wh_age_days: "Warehouse age (days)",
  warehouse: "Warehouse",
  country: "Country",
};

export function featureName(feature: string): string {
  if (NAMES[feature]) return NAMES[feature];
  if (/^year_(sin|cos)\d$/.test(feature)) return "Season (annual cycle)";
  return humanize(feature);
}
