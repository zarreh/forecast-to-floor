import { type ButtonHTMLAttributes, forwardRef } from "react";

import { cn } from "@/lib/utils";

type Variant = "default" | "outline" | "ghost" | "subtle" | "danger";
type Size = "sm" | "md" | "icon" | "icon-sm";

const VARIANTS: Record<Variant, string> = {
  default: "bg-primary text-primary-foreground shadow-card hover:bg-primary/90",
  outline: "border border-input bg-card text-foreground shadow-card hover:bg-accent",
  ghost: "text-muted-foreground hover:bg-accent hover:text-foreground",
  subtle: "bg-accent text-foreground hover:bg-border",
  danger: "bg-danger text-white hover:bg-danger/90",
};

/** Phones get 40 px touch targets; from `md` up the compact desktop sizes. */
const SIZES: Record<Size, string> = {
  sm: "h-10 gap-1.5 rounded-md px-2.5 text-[13px] md:h-8",
  md: "h-10 gap-2 rounded-md px-3.5 text-sm md:h-9",
  icon: "size-10 rounded-md md:size-9",
  "icon-sm": "size-10 rounded-md md:size-8",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant = "default", size = "md", type = "button", ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        "inline-flex shrink-0 cursor-pointer items-center justify-center font-medium whitespace-nowrap transition-colors select-none disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  );
});
