import { BrainCircuitIcon, DatabaseIcon, LayoutDashboardIcon, type LucideIcon, SparklesIcon, TrendingUpIcon, UsersIcon } from "lucide-react";

import type { Route } from "@/lib/router";

export interface NavItem {
  to: Route;
  label: string;
  /** Small uppercase label above the page title. */
  eyebrow: string;
  title: string;
  description: string;
  icon: LucideIcon;
}

export const NAV: readonly NavItem[] = [
  {
    to: "/",
    label: "Overview",
    eyebrow: "Overview",
    title: "Overview",
    description: "From a daily orders forecast to a warehouse staffing plan.",
    icon: LayoutDashboardIcon,
  },
  {
    to: "/forecast",
    label: "Forecast",
    eyebrow: "Forecast",
    title: "Forecast",
    description: "Daily orders for the test period (Mar 16 – May 15, 2024) with an 80% interval, by warehouse.",
    icon: TrendingUpIcon,
  },
  {
    to: "/models",
    label: "Model Lab",
    eyebrow: "Model lab",
    title: "Model Lab",
    description: "Rolling-origin backtests: leaderboard, breakdowns and single windows, never touching the test period.",
    icon: BrainCircuitIcon,
  },
  {
    to: "/staffing",
    label: "Staffing",
    eyebrow: "Staffing",
    title: "Staffing",
    description: "Two-stage MILP rosters, deterministic versus stochastic, plus an interactive what-if.",
    icon: UsersIcon,
  },
  {
    to: "/data",
    label: "Data",
    eyebrow: "Data",
    title: "Data",
    description: "Seven warehouses and their daily orders since December 2020.",
    icon: DatabaseIcon,
  },
];

/** The Floor Analyst's own page; shown apart from the dashboard pages so it stands out. */
export const ASK_AI: NavItem = {
  to: "/analyst",
  label: "Ask AI",
  eyebrow: "Ask AI",
  title: "Floor Analyst",
  description: "An AI agent that answers from the project database with tool calls.",
  icon: SparklesIcon,
};
