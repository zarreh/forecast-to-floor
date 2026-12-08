import { CheckIcon, ChevronDownIcon } from "lucide-react";
import { type ReactNode, useEffect, useId, useRef, useState } from "react";

import { cn } from "@/lib/utils";

export interface Option<T extends string = string> {
  value: T;
  label: ReactNode;
  hint?: ReactNode;
  color?: string;
}

/** A segmented control (radio group) for 2-8 options. */
export function Segmented<T extends string>({
  value,
  onChange,
  options,
  size = "md",
  className,
  label,
}: {
  value: T;
  onChange: (v: T) => void;
  options: readonly Option<T>[];
  size?: "sm" | "md";
  className?: string;
  label: string;
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn("bg-muted inline-flex max-w-full flex-wrap items-center gap-0.5 rounded-lg p-0.5", className)}
    >
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.value)}
            className={cn(
              "inline-flex cursor-pointer items-center gap-1.5 rounded-md font-medium whitespace-nowrap transition-colors",
              size === "sm" ? "h-9 px-2.5 text-xs md:h-7" : "h-10 px-3 text-[13px] md:h-8",
              active ? "bg-card text-foreground shadow-card" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {o.color && <span className="size-2 rounded-full" style={{ background: o.color }} />}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

/** A styled native select: accessible and keyboard-friendly for free. */
export function Select<T extends string>({
  value,
  onChange,
  options,
  label,
  className,
  hideLabel = false,
}: {
  value: T;
  onChange: (v: T) => void;
  options: readonly { value: T; label: string; group?: string }[];
  label: string;
  className?: string;
  hideLabel?: boolean;
}) {
  const id = useId();
  const groups = [...new Set(options.map((o) => o.group ?? ""))];
  return (
    <label htmlFor={id} className={cn("inline-flex max-w-full min-w-0 items-center gap-2 text-[13px]", className)}>
      <span className={cn("text-muted-foreground whitespace-nowrap", hideLabel && "sr-only")}>{label}</span>
      <span className="relative inline-flex min-w-0">
        <select
          id={id}
          value={value}
          onChange={(e) => onChange(e.target.value as T)}
          className="bg-card border-input hover:border-border-strong h-10 max-w-full md:h-8 min-w-0 cursor-pointer appearance-none truncate rounded-md border py-0 ps-2.5 pe-8 text-base font-medium md:text-[13px] shadow-card"
        >
          {groups.length > 1
            ? groups.map((g) => (
                <optgroup key={g} label={g}>
                  {options
                    .filter((o) => (o.group ?? "") === g)
                    .map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                </optgroup>
              ))
            : options.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
        </select>
        <ChevronDownIcon className="text-muted-foreground pointer-events-none absolute end-2 top-1/2 size-4 -translate-y-1/2" />
      </span>
    </label>
  );
}

/** A dropdown with checkboxes, for picking several setups or warehouses. */
export function MultiSelect({
  values,
  onChange,
  options,
  label,
  max,
  className,
  summary,
}: {
  values: readonly string[];
  onChange: (v: string[]) => void;
  options: readonly Option[];
  label: string;
  max?: number;
  className?: string;
  summary?: (selected: readonly string[]) => ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const listId = useId();
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const toggle = (v: string) => {
    if (values.includes(v)) onChange(values.filter((x) => x !== v));
    else if (!max || values.length < max) onChange([...values, v]);
  };

  return (
    <div ref={ref} className={cn("relative inline-flex items-center gap-2 text-[13px]", className)}>
      <span className="text-muted-foreground whitespace-nowrap">{label}</span>
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen((o) => !o)}
        className="bg-card hover:border-border-strong inline-flex h-10 max-w-72 md:h-8 min-w-0 cursor-pointer items-center gap-2 rounded-md border ps-2.5 pe-2 font-medium shadow-card"
      >
        <span className="min-w-0 truncate">
          {summary ? summary(values) : values.length === 0 ? "None" : `${values.length} selected`}
        </span>
        <ChevronDownIcon className="text-muted-foreground size-4 shrink-0" />
      </button>
      {open && (
        <div
          id={listId}
          role="listbox"
          aria-multiselectable
          className="bg-popover shadow-pop animate-fade-in-up absolute top-full right-0 z-30 mt-1 max-h-80 w-max max-w-[min(26rem,90vw)] min-w-56 overflow-y-auto rounded-lg border p-1"
        >
          {max && (
            <p className="text-muted-foreground px-2 py-1.5 text-[11px]">
              Up to {max} · {values.length} selected
            </p>
          )}
          {options.map((o) => {
            const checked = values.includes(o.value);
            const disabled = !checked && !!max && values.length >= max;
            return (
              <button
                key={o.value}
                type="button"
                role="option"
                aria-selected={checked}
                disabled={disabled}
                onClick={() => toggle(o.value)}
                className="hover:bg-muted flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left text-[13px] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <span
                  className={cn(
                    "grid size-4 shrink-0 place-items-center rounded border",
                    checked && "bg-primary border-primary text-primary-foreground",
                  )}
                >
                  {checked && <CheckIcon className="size-3" strokeWidth={3} />}
                </span>
                {o.color && <span className="size-2 shrink-0 rounded-full" style={{ background: o.color }} />}
                <span className="min-w-0 flex-1 truncate">{o.label}</span>
                {o.hint && <span className="text-muted-foreground shrink-0 text-[11px]">{o.hint}</span>}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** Toggle chips (multi) — compact alternative to MultiSelect for a handful of options. */
export function Chips({
  values,
  onChange,
  options,
  label,
  min = 1,
}: {
  values: readonly string[];
  onChange: (v: string[]) => void;
  options: readonly Option[];
  label: string;
  min?: number;
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">
      {options.map((o) => {
        const on = values.includes(o.value);
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={on}
            onClick={() => {
              if (on && values.length <= min) return;
              onChange(on ? values.filter((v) => v !== o.value) : [...values, o.value]);
            }}
            className={cn(
              "inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full border px-2.5 text-xs font-medium transition-colors md:h-7",
              on
                ? "border-primary/40 bg-primary-soft text-brand"
                : "bg-card text-muted-foreground hover:text-foreground hover:border-border-strong",
            )}
          >
            {on && <CheckIcon className="size-3" strokeWidth={3} />}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

export function Switch({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
}) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2 text-[13px] select-none">
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full transition-colors",
          checked ? "bg-primary" : "bg-border-strong",
        )}
      >
        <span
          className={cn(
            "bg-card size-4 rounded-full shadow-card transition-transform",
            checked ? "translate-x-[18px]" : "translate-x-0.5",
          )}
        />
      </button>
      <span className="text-muted-foreground">{label}</span>
    </label>
  );
}

/** A labelled range slider with its value, bounds and default marked. */
export function Slider({
  label,
  value,
  onChange,
  min,
  max,
  step,
  defaultValue,
  format,
  hint,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min: number;
  max: number;
  step: number;
  defaultValue: number;
  format: (v: number) => string;
  hint?: string;
}) {
  const id = useId();
  const pctPos = ((value - min) / (max - min)) * 100;
  const defPos = ((defaultValue - min) / (max - min)) * 100;
  const changed = Math.abs(value - defaultValue) > 1e-9;
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="text-[13px] font-medium">
          {label}
        </label>
        <span className={cn("text-[13px] font-semibold tabular-nums", changed ? "text-brand" : "text-muted-foreground")}>
          {format(value)}
        </span>
      </div>
      <div className="relative h-5">
        <div className="bg-muted absolute inset-x-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full" />
        <div
          className="bg-primary/70 absolute top-1/2 h-1.5 -translate-y-1/2 rounded-full"
          style={{ left: `${Math.min(pctPos, defPos)}%`, width: `${Math.abs(pctPos - defPos)}%` }}
        />
        <div
          aria-hidden
          title={`Default ${format(defaultValue)}`}
          className="bg-border-strong absolute top-1/2 h-3 w-0.5 -translate-y-1/2 rounded"
          style={{ left: `calc(${defPos}% - 1px)` }}
        />
        <input
          id={id}
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => onChange(Number(e.target.value))}
          className="absolute inset-0 w-full cursor-pointer appearance-none bg-transparent [&::-moz-range-thumb]:size-4 [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-2 [&::-moz-range-thumb]:border-[var(--primary)] [&::-moz-range-thumb]:bg-[var(--card)] [&::-webkit-slider-thumb]:size-4 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:border-2 [&::-webkit-slider-thumb]:border-[var(--primary)] [&::-webkit-slider-thumb]:bg-[var(--card)] [&::-webkit-slider-thumb]:shadow"
        />
      </div>
      <div className="text-muted-foreground flex justify-between text-[11px] tabular-nums">
        <span>{format(min)}</span>
        {hint && <span className="truncate px-2">{hint}</span>}
        <span>{format(max)}</span>
      </div>
    </div>
  );
}
