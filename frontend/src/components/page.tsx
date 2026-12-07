import type { ReactNode } from "react";

import { NAV } from "@/components/layout/nav";
import { useRouter } from "@/lib/router";
import { cn } from "@/lib/utils";

/** The page's heading: a small uppercase eyebrow, a big bold title and one grey intro sentence. */
export function PageHeader({ eyebrow, title, intro }: { eyebrow: string; title: ReactNode; intro?: ReactNode }) {
  return (
    <header className="space-y-1.5">
      <p className="text-brand text-[11px] font-bold tracking-[0.12em] uppercase">{eyebrow}</p>
      <h1 className="text-2xl font-bold tracking-tight md:text-[28px] md:leading-9">{title}</h1>
      {intro && <p className="text-muted-foreground max-w-3xl text-[14px] leading-relaxed">{intro}</p>}
    </header>
  );
}

/** A page's content column; it opens with the page header for the current route unless `title`/`intro` override it. */
export function PageContainer({
  children,
  className,
  title,
  intro,
}: {
  children: ReactNode;
  className?: string;
  title?: ReactNode;
  intro?: ReactNode;
}) {
  const { route } = useRouter();
  const page = NAV.find((n) => n.to === route) ?? NAV[0];
  return (
    <div className={cn("mx-auto w-full max-w-[1400px] space-y-6 px-4 py-6 md:px-6 lg:py-8", className)}>
      {page && <PageHeader eyebrow={page.eyebrow} title={title ?? page.title} intro={intro ?? page.description} />}
      {children}
    </div>
  );
}

export function SectionTitle({ title, description, actions }: { title: ReactNode; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 className="text-[17px] font-semibold tracking-tight">{title}</h2>
        {description && <p className="text-muted-foreground mt-0.5 text-[13px]">{description}</p>}
      </div>
      {actions}
    </div>
  );
}
