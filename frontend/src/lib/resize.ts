/** Pure helpers behind the resizable chat panel (unit-tested; the hook lives in ChatPanel). */

export interface WidthLimits {
  min: number;
  max: number;
  def: number;
  step: number;
}

/** The chat column: at least 340 px, at most 760 px or half the viewport, whichever is smaller. */
export function chatLimits(viewport: number): WidthLimits {
  const max = Math.max(340, Math.min(760, Math.round(viewport * 0.5)));
  return { min: 340, max, def: Math.min(420, max), step: 24 };
}

export const clampWidth = (width: number, { min, max }: WidthLimits): number => Math.min(max, Math.max(min, Math.round(width)));

/** Next width for a key on a handle at the panel's *left* edge: ← widens, → narrows. `null` for other keys. */
export function widthForKey(key: string, width: number, limits: WidthLimits): number | null {
  const next: Record<string, number> = {
    ArrowLeft: width + limits.step,
    ArrowRight: width - limits.step,
    Home: limits.min,
    End: limits.max,
  };
  return key in next ? clampWidth(next[key] as number, limits) : null;
}
