import { BrainCircuitIcon, DatabaseIcon, LayoutDashboardIcon, type LucideIcon, TrendingUpIcon, UsersIcon } from "lucide-react";

import type { Route } from "@/lib/router";

export interface NavItem {
  to: Route;
  label: string;
  title: string;
  description: string;
  icon: LucideIcon;
}

export const NAV: readonly NavItem[] = [
  {
    to: "/",
    label: "Overview",
    title: "Overview",
    description: "From a daily orders forecast to a warehouse staffing plan",
    icon: LayoutDashboardIcon,
  },
  {
    to: "/forecast",
    label: "Forecast",
    title: "Forecast",
    description: "Test-period forecast (Mar 16 – May 15, 2024) with an 80% interval",
    icon: TrendingUpIcon,
  },
  {
    to: "/models",
    label: "Model Lab",
    title: "Model Lab",
    description: "Rolling-origin backtests: leaderboard, breakdowns and windows",
    icon: BrainCircuitIcon,
  },
  {
    to: "/staffing",
    label: "Staffing",
    title: "Staffing",
    description: "Two-stage MILP plans: deterministic vs stochastic, plus what-if",
    icon: UsersIcon,
  },
  {
    to: "/data",
    label: "Data",
    title: "Data",
    description: "Seven warehouses, daily orders since December 2020",
    icon: DatabaseIcon,
  },
];
