import { ReactNode } from "react";

/** The motif is the product promise: every company lives inside its own walled boundary. */
function TenantBoundaries() {
  return (
    <svg viewBox="0 0 360 260" className="w-full max-w-sm" role="img" aria-label="Three companies, each inside its own isolated boundary">
      {[{ x: 8, y: 20, c: "#7C9BFF" }, { x: 128, y: 70, c: "#9FB4FF" }, { x: 238, y: 8, c: "#D98E04" }].map((b, i) => (
        <g key={i} transform={`translate(${b.x} ${b.y})`}>
          <rect width="112" height="112" rx="10" fill="none" stroke={b.c} strokeWidth="1.5" strokeDasharray={i === 2 ? "4 4" : "0"} />
          <rect x="14" y="14" width="84" height="84" rx="6" fill="none" stroke={b.c} strokeOpacity=".45" />
          <rect x="30" y="34" width="52" height="6" rx="3" fill={b.c} fillOpacity=".8" />
          <rect x="30" y="50" width="36" height="6" rx="3" fill={b.c} fillOpacity=".5" />
          <rect x="30" y="66" width="44" height="6" rx="3" fill={b.c} fillOpacity=".3" />
        </g>
      ))}
      <path d="M120 76h8M232 126h6" stroke="#9FB4FF" strokeOpacity=".4" strokeDasharray="2 4" />
    </svg>
  );
}

export function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-full lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="hidden flex-col justify-between bg-nav p-10 text-nav-text lg:flex">
        <div className="flex items-center gap-2.5 text-white">
          <img src="/favicon.svg" alt="" className="h-7 w-7" /><span className="text-lg font-semibold tracking-tight">NEXORA</span>
        </div>
        <div>
          <TenantBoundaries />
          <h2 className="mt-8 max-w-sm text-2xl font-semibold leading-snug text-white">One platform. Every company’s data kept entirely its own.</h2>
          <p className="mt-3 max-w-sm text-sm leading-relaxed">
            Access is decided on the server from each person’s role and company. Nothing in the browser can widen it.
          </p>
        </div>
        <p className="text-xs">Enterprise business management for growing teams.</p>
      </aside>
      <main className="flex items-center justify-center px-5 py-10">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden"><img src="/favicon.svg" alt="" className="h-7 w-7" /><span className="text-lg font-semibold">NEXORA</span></div>
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          {subtitle && <p className="mt-1.5 text-sm text-muted">{subtitle}</p>}
          <div className="mt-7">{children}</div>
          {footer && <div className="mt-6 text-sm text-muted">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
