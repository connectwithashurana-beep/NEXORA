import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Check, Minus } from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { auditApi, companyApi, platformApi, usersApi } from "../../api/endpoints";
import { errorMessage } from "../../api/client";
import { Badge, Card, ErrorState, PageHeader, Skeleton } from "../../components/ui";
import { ROLE_LABEL, formatDate } from "../../utils/roles";
import { actionLabel } from "../../utils/audit";
import type { Role } from "../../api/types";

const PERMISSION_LABEL: Record<string, string> = {
  "company.view": "View company profile", "company.update": "Edit company settings", "users.view": "View team members",
  "users.create": "Invite users", "users.update": "Edit user details", "users.change_role": "Change roles",
  "users.deactivate": "Deactivate and reactivate users", "audit.view": "View the audit log",
};

function Stat({ label, value, loading }: { label: string; value?: number; loading?: boolean }) {
  return (
    <div className="px-5 py-4">
      <p className="text-sm text-muted">{label}</p>
      {loading ? <Skeleton className="mt-2 h-7 w-12" /> : <p className="mt-1 text-2xl font-semibold tabular-nums">{value ?? 0}</p>}
    </div>
  );
}

function TenantDashboard() {
  const { user, can } = useAuth();
  const summary = useQuery({ queryKey: ["user-summary"], queryFn: usersApi.summary, enabled: can("users.view") });
  const company = useQuery({ queryKey: ["company"], queryFn: companyApi.get });
  const activity = useQuery({ queryKey: ["audit-recent"], queryFn: () => auditApi.list({ page: 1 }), enabled: can("audit.view") });
  const granted = new Set(user!.permissions);

  return (
    <>
      <PageHeader title={`Welcome back, ${user!.first_name}`} description={`You’re signed in to ${user!.company?.name} as ${user!.role_display}.`} />
      {can("users.view") && (
        <Card className="mb-6">
          {summary.isError ? <ErrorState message={errorMessage(summary.error)} onRetry={() => summary.refetch()} /> : (
            <div className="grid grid-cols-2 divide-x divide-line md:grid-cols-4">
              <Stat label="Team members" value={summary.data?.total} loading={summary.isLoading} />
              <Stat label="Active" value={summary.data?.active} loading={summary.isLoading} />
              <Stat label="Invitations pending" value={summary.data?.invitations_pending} loading={summary.isLoading} />
              <Stat label="Deactivated" value={summary.data?.inactive} loading={summary.isLoading} />
            </div>
          )}
        </Card>
      )}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="border-b border-line px-5 py-3 font-semibold">Your access</h2>
          <ul className="divide-y divide-line">
            {Object.entries(PERMISSION_LABEL).map(([perm, label]) => (
              <li key={perm} className="flex items-center gap-3 px-5 py-2.5 text-sm">
                {granted.has(perm) ? <Check className="h-4 w-4 text-ok" aria-label="Allowed" /> : <Minus className="h-4 w-4 text-muted" aria-label="Not allowed" />}
                <span className={granted.has(perm) ? "" : "text-muted"}>{label}</span>
              </li>
            ))}
          </ul>
          <p className="border-t border-line px-5 py-3 text-xs text-muted">These permissions come from your role. The server checks them on every request.</p>
        </Card>
        <div className="space-y-6">
          <Card>
            <h2 className="border-b border-line px-5 py-3 font-semibold">Company</h2>
            {company.isLoading ? <div className="space-y-2 p-5"><Skeleton className="h-4 w-1/2" /><Skeleton className="h-4 w-2/3" /></div> :
              company.isError ? <ErrorState message={errorMessage(company.error)} onRetry={() => company.refetch()} /> : (
                <dl className="grid grid-cols-[8rem_1fr] gap-y-2 px-5 py-4 text-sm">
                  <dt className="text-muted">Name</dt><dd>{company.data?.name}</dd>
                  <dt className="text-muted">Currency</dt><dd>{company.data?.currency}</dd>
                  <dt className="text-muted">Time zone</dt><dd>{company.data?.timezone}</dd>
                  <dt className="text-muted">Status</dt><dd><Badge tone="ok">Active</Badge></dd>
                </dl>)}
          </Card>
          {can("users.view") && summary.data && (
            <Card>
              <h2 className="border-b border-line px-5 py-3 font-semibold">Team by role</h2>
              <ul className="divide-y divide-line">
                {Object.entries(summary.data.by_role).sort((a, b) => b[1] - a[1]).map(([r, n]) => (
                  <li key={r} className="flex items-center justify-between px-5 py-2.5 text-sm"><span>{ROLE_LABEL[r as Role]}</span><span className="tabular-nums text-muted">{n}</span></li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </div>
      {can("audit.view") && (
        <Card className="mt-6">
          <div className="flex items-center justify-between border-b border-line px-5 py-3"><h2 className="font-semibold">Recent activity</h2><Link to="/audit" className="text-sm text-accent hover:underline">View all</Link></div>
          {activity.isLoading ? <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-4 w-full" />)}</div> :
            activity.isError ? <ErrorState message={errorMessage(activity.error)} onRetry={() => activity.refetch()} /> : (
              <ul className="divide-y divide-line">
                {activity.data!.results.slice(0, 6).map((e) => (
                  <li key={e.id} className="flex flex-wrap items-baseline justify-between gap-2 px-5 py-2.5 text-sm">
                    <span><span className="font-medium">{actionLabel(e.action)}</span><span className="text-muted"> — {e.actor_email || "system"}</span></span>
                    <span className="text-xs text-muted">{formatDate(e.created_at)}</span>
                  </li>))}
              </ul>)}
        </Card>
      )}
    </>
  );
}

function PlatformDashboard() {
  const overview = useQuery({ queryKey: ["platform-overview"], queryFn: platformApi.overview });
  const recent = useQuery({ queryKey: ["platform-companies", "recent"], queryFn: () => platformApi.companies({ page: 1 }) });
  const o = overview.data;
  return (
    <>
      <PageHeader title="Platform overview" description="Live counts across every company on NEXORA." />
      <Card className="mb-6">
        {overview.isError ? <ErrorState message={errorMessage(overview.error)} onRetry={() => overview.refetch()} /> : (
          <div className="grid grid-cols-2 divide-x divide-y divide-line md:grid-cols-3 md:divide-y-0 lg:grid-cols-6">
            <Stat label="Companies" value={o?.companies_total} loading={overview.isLoading} />
            <Stat label="Active" value={o?.companies_active} loading={overview.isLoading} />
            <Stat label="Suspended" value={o?.companies_suspended} loading={overview.isLoading} />
            <Stat label="New in 30 days" value={o?.companies_new_30d} loading={overview.isLoading} />
            <Stat label="Users" value={o?.users_total} loading={overview.isLoading} />
            <Stat label="Active users" value={o?.users_active} loading={overview.isLoading} />
          </div>)}
      </Card>
      <Card>
        <div className="flex items-center justify-between border-b border-line px-5 py-3"><h2 className="font-semibold">Newest companies</h2><Link to="/platform/companies" className="text-sm text-accent hover:underline">Manage companies</Link></div>
        {recent.isLoading ? <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-4 w-full" />)}</div> :
          recent.isError ? <ErrorState message={errorMessage(recent.error)} onRetry={() => recent.refetch()} /> : (
            <ul className="divide-y divide-line">{recent.data!.results.slice(0, 5).map((c) => (
              <li key={c.id} className="flex items-center justify-between px-5 py-2.5 text-sm"><span>{c.name}</span>
                <span className="flex items-center gap-3"><span className="text-muted">{c.user_count} users</span><Badge tone={c.status === "active" ? "ok" : "signal"}>{c.status}</Badge></span></li>))}</ul>)}
      </Card>
    </>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  return user?.role === "super_admin" ? <PlatformDashboard /> : <TenantDashboard />;
}
