/** The project's mark: a trend line rising out of a floor line, in the primary colour. */
export function LogoMark({ className = "size-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className}>
      <rect width="32" height="32" rx="8" fill="var(--primary)" />
      <path d="M7 20l5-6 4 3 7-9" fill="none" stroke="var(--primary-foreground)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M7 25h18" stroke="var(--primary-foreground)" strokeOpacity=".6" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}
