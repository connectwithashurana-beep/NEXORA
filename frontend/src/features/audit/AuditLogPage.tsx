import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { auditApi } from "../../api/endpoints";
import { errorMessage } from "../../api/client";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Pagination, TableSkeleton } from "../../components/ui";
import { actionLabel, describeEntry } from "../../utils/audit";
import { formatDate } from "../../utils/roles";
import { useDebounced } from "../../utils/hooks";

export default function AuditLogPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(""); const q = useDebounced(search);
  const [group, setGroup] = useState("");
  const list = useQuery({ queryKey: ["audit", page, q, group], queryFn: () => auditApi.list({ page, search: q || undefined, action_prefix: group || undefined }), placeholderData: (p) => p });
  const rows = list.data?.results ?? [];
  return (
    <>
      <PageHeader title="Audit log" description="A permanent record of sign-ins, user changes and company settings. Entries can’t be edited or deleted." />
      <Card>
        <div className="flex flex-wrap gap-3 border-b border-line p-4">
          <div className="relative min-w-52 flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" aria-hidden />
            <input aria-label="Search audit log" placeholder="Search by person or action" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              className="w-full rounded border border-line bg-surface py-2 pl-9 pr-3 text-sm placeholder:text-muted/70" />
          </div>
          <select aria-label="Filter by category" value={group} onChange={(e) => { setGroup(e.target.value); setPage(1); }} className="rounded border border-line bg-surface px-3 py-2 text-sm">
            <option value="">All activity</option><option value="auth.">Sign-in and security</option><option value="user.">User management</option><option value="company.">Company</option>
          </select>
        </div>
        {list.isLoading ? <TableSkeleton rows={6} /> : list.isError ? <ErrorState message={errorMessage(list.error)} onRetry={() => list.refetch()} /> :
          rows.length === 0 ? <EmptyState title="No activity found" body="Nothing matches these filters yet." /> : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[44rem] text-left text-sm">
                <thead className="border-b border-line text-muted"><tr><th className="px-4 py-2.5 font-medium">When</th><th className="px-4 py-2.5 font-medium">Event</th><th className="px-4 py-2.5 font-medium">By</th><th className="px-4 py-2.5 font-medium">Details</th><th className="px-4 py-2.5 font-medium">IP address</th></tr></thead>
                <tbody className="divide-y divide-line">
                  {rows.map((e) => (
                    <tr key={e.id}>
                      <td className="whitespace-nowrap px-4 py-3 text-muted">{formatDate(e.created_at)}</td>
                      <td className="px-4 py-3"><Badge tone={e.action.includes("failed") || e.action.includes("suspended") ? "signal" : "neutral"}>{actionLabel(e.action)}</Badge></td>
                      <td className="px-4 py-3">{e.actor_email || <span className="text-muted">System</span>}</td>
                      <td className="px-4 py-3 text-muted">{describeEntry(e)}</td>
                      <td className="px-4 py-3 text-muted">{e.ip_address ?? "—"}</td>
                    </tr>))}
                </tbody>
              </table>
            </div>)}
        {list.data && <Pagination page={page} count={list.data.count} pageSize={15} onPage={setPage} />}
      </Card>
    </>
  );
}
