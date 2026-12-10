import { ButtonHTMLAttributes, forwardRef, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, useId } from "react";
import { AlertTriangle, ChevronLeft, ChevronRight, Inbox, Loader2 } from "lucide-react";

const cx = (...c: (string | false | undefined)[]) => c.filter(Boolean).join(" ");

type Variant = "primary" | "secondary" | "danger" | "ghost";
const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-accent-fg hover:brightness-110 disabled:opacity-50",
  secondary: "bg-surface text-text border border-line hover:bg-paper disabled:opacity-50",
  danger: "bg-danger text-white hover:brightness-110 disabled:opacity-50",
  ghost: "text-muted hover:text-text hover:bg-line/50 disabled:opacity-50",
};
export function Button({ variant = "primary", loading, className, children, disabled, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean }) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={cx("inline-flex items-center justify-center gap-2 rounded px-3.5 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed", VARIANTS[variant], className)}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export function Field({ label, error, hint, children, htmlFor }: { label: string; error?: string; hint?: string; children: ReactNode; htmlFor: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-sm font-medium text-text">{label}</label>
      {children}
      {hint && !error && <p className="text-xs text-muted">{hint}</p>}
      {error && <p role="alert" className="text-xs text-danger">{error}</p>}
    </div>
  );
}
const inputCls = "w-full rounded border border-line bg-surface px-3 py-2 text-sm text-text placeholder:text-muted/70 focus:border-accent disabled:opacity-60";

export const TextInput = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; hint?: string }>(
  function TextInput({ label, error, hint, id, className, ...rest }, ref) {
    const auto = useId(); const fid = id ?? auto;
    return (
      <Field label={label} error={error} hint={hint} htmlFor={fid}>
        <input ref={ref} id={fid} aria-invalid={!!error} className={cx(inputCls, error && "border-danger", className)} {...rest} />
      </Field>
    );
  });

export const SelectInput = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement> & { label: string; error?: string; hint?: string }>(
  function SelectInput({ label, error, hint, id, children, className, ...rest }, ref) {
    const auto = useId(); const fid = id ?? auto;
    return (
      <Field label={label} error={error} hint={hint} htmlFor={fid}>
        <select ref={ref} id={fid} aria-invalid={!!error} className={cx(inputCls, className)} {...rest}>{children}</select>
      </Field>
    );
  });

const TONES = {
  neutral: "bg-line/60 text-muted", accent: "bg-accent/12 text-accent", ok: "bg-ok/12 text-ok",
  signal: "bg-signal/15 text-signal", danger: "bg-danger/12 text-danger",
};
export const Badge = ({ tone = "neutral", children }: { tone?: keyof typeof TONES; children: ReactNode }) => (
  <span className={cx("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium", TONES[tone])}>{children}</span>
);

export const Card = ({ className, children }: { className?: string; children: ReactNode }) => (
  <section className={cx("rounded-lg border border-line bg-surface", className)}>{children}</section>
);

export const PageHeader = ({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) => (
  <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
    <div>
      <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
      {description && <p className="mt-1 max-w-prose text-sm text-muted">{description}</p>}
    </div>
    {actions && <div className="flex gap-2">{actions}</div>}
  </div>
);

export const Skeleton = ({ className }: { className?: string }) => <div aria-hidden className={cx("skeleton", className)} />;

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="divide-y divide-line">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-4 px-4 py-3.5"><Skeleton className="h-4 w-1/4" /><Skeleton className="h-4 w-1/3" /><Skeleton className="ml-auto h-4 w-16" /></div>
      ))}
    </div>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <Inbox className="mb-3 h-8 w-8 text-muted" aria-hidden />
      <p className="font-medium">{title}</p>
      <p className="mt-1 max-w-sm text-sm text-muted">{body}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center px-6 py-12 text-center">
      <AlertTriangle className="mb-3 h-8 w-8 text-danger" aria-hidden />
      <p className="font-medium">We couldn’t load this</p>
      <p className="mt-1 max-w-sm text-sm text-muted">{message}</p>
      {onRetry && <Button variant="secondary" className="mt-4" onClick={onRetry}>Try again</Button>}
    </div>
  );
}

export function Pagination({ page, count, pageSize, onPage }: { page: number; count: number; pageSize: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (count <= pageSize) return null;
  return (
    <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm text-muted">
      <span>Page {page} of {pages} · {count} total</span>
      <div className="flex gap-1">
        <Button variant="ghost" aria-label="Previous page" disabled={page <= 1} onClick={() => onPage(page - 1)}><ChevronLeft className="h-4 w-4" /></Button>
        <Button variant="ghost" aria-label="Next page" disabled={page >= pages} onClick={() => onPage(page + 1)}><ChevronRight className="h-4 w-4" /></Button>
      </div>
    </div>
  );
}

export const Notice = ({ tone = "accent", children }: { tone?: "accent" | "signal" | "danger" | "ok"; children: ReactNode }) => (
  <div role={tone === "danger" ? "alert" : "status"} className={cx("rounded border px-3 py-2.5 text-sm",
    tone === "accent" && "border-accent/30 bg-accent/8", tone === "signal" && "border-signal/40 bg-signal/10",
    tone === "danger" && "border-danger/40 bg-danger/8", tone === "ok" && "border-ok/40 bg-ok/10")}>{children}</div>
);
