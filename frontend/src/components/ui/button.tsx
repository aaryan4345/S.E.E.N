import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "quiet";

const variants: Record<Variant, string> = {
  primary: "bg-ink text-paper hover:bg-ink/85 disabled:bg-ink/30 disabled:text-paper/80",
  secondary:
    "border border-ink/25 text-ink hover:border-ink hover:bg-ink/[0.04] disabled:text-ink-faint disabled:border-line",
  danger: "border border-error/50 text-error hover:bg-error/[0.06] hover:border-error",
  quiet: "text-ink-muted hover:text-ink underline-offset-4 hover:underline px-0",
};

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant };

export function Button({ variant = "primary", className = "", type = "button", ...props }: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-full px-5 text-sm font-medium transition-colors disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...props}
    />
  );
}
