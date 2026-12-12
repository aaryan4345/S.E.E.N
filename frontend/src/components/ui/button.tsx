import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "quiet";

// Pill buttons (see .btn-3d in globals.css): pink-to-violet gradient for the main action, a white
// outlined pill for the rest, red for destructive ones. "quiet" stays a plain text link.
const variants: Record<Variant, string> = {
  primary: "btn-3d btn-cta text-white",
  secondary: "btn-3d border border-edge bg-paper-raised text-ink",
  danger: "btn-3d bg-[#b42318] text-white",
  quiet: "text-ink-muted hover:text-ink underline-offset-4 hover:underline px-0",
};

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant };

export function Button({ variant = "primary", className = "", type = "button", ...props }: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex min-h-11 items-center justify-center gap-2 px-5 text-sm disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...props}
    />
  );
}
