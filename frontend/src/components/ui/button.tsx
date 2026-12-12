import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "quiet";

// Game-style 3D buttons (see .btn-3d in globals.css): pink for the main action, slate for the
// rest, red for destructive ones. "quiet" stays a plain text link.
const variants: Record<Variant, string> = {
  primary: "btn-3d bg-signal text-signal-ink",
  secondary: "btn-3d bg-[#6f6a8f] text-white",
  danger: "btn-3d bg-[#d9434f] text-white",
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
