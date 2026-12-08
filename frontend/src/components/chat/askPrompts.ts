/** Questions built from what a card shows, for its "Ask AI" button. Pure, so tested. Each follows the wording of a
 * checked library prompt where one exists. */

import { promptText } from "./followUps";

const pctWord = (v: number) => `${Math.round(Math.abs(v - 1) * 100)}% ${v > 1 ? "higher" : "lower"}`;

const list = (items: readonly string[]) =>
  items.length <= 1 ? (items[0] ?? "") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;

export const forecastPrompt = (warehouse: string) => promptText("f_munich", warehouse) ?? `What does the forecast look like for ${warehouse}?`;

/** `setups` null means the card's default (the best run of each family). */
export function comparePrompt(setups: readonly string[] | null, breakdown: string, split: string): string {
  const who = setups === null ? "the best model of each family" : list(setups);
  return `Compare ${who} by ${breakdown.toLowerCase()} on the ${split} origins. Where is the biggest gap?`;
}

export function backtestPrompt(setups: readonly string[], origin: string, warehouse: string): string {
  const who = setups.length ? list(setups.slice(0, 4)) : "the best models";
  return `Show forecast vs actual for ${who} at the ${origin} origin in ${warehouse}. Where did they miss most?`;
}

export const explainPrompt = (warehouse: string, day: string) => `What drives ${warehouse}'s forecast on ${day}?`;

export const featurePrompt = (setup: string) => `Which features matter most to the ${setup} model?`;

export const rosterPrompt = (kind: string, warehouse: string) => `Show the ${kind} roster for ${warehouse} and explain its weekly pattern.`;

export interface WhatIfChange {
  key: string;
  value: number;
}

const PHRASE: Record<string, (v: number) => string> = {
  demand_multiplier: (v) => `demand is ${pctWord(v)}`,
  minutes_per_order_multiplier: (v) => `minutes per order are ${pctWord(v)}`,
  wage_multiplier: (v) => `wages are ${pctWord(v)}`,
  overtime_premium: (v) => `the overtime premium is ${v.toFixed(2)}× the wage`,
  temp_premium: (v) => `the temp premium is ${v.toFixed(2)}× the wage`,
  max_overtime_hours: (v) => `overtime is capped at ${v} hour${v === 1 ? "" : "s"} per shift`,
  temp_capacity_multiplier: (v) => `temp capacity is ${v.toFixed(1)}× the agency pool`,
};

/** The what-if card's current settings as a question; with nothing changed, the library's +10% demand example. */
export function whatIfPrompt(warehouses: readonly string[], changes: readonly WhatIfChange[]): string {
  const where = list(warehouses.length ? warehouses : ["Prague_1"]);
  const parts = changes.flatMap((c) => {
    const phrase = PHRASE[c.key];
    return phrase ? [phrase(c.value)] : [];
  });
  if (!parts.length) return `What happens to staffing cost if demand is 10% higher at ${where}?`;
  return `What happens to staffing cost at ${where} if ${list(parts)}?`;
}
