import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { platformApi } from "../../api/endpoints";
import { errorMessage } from "../../api/client";
import type { PlatformCompany } from "../../api/types";
import { Badge, Button, Card, EmptyState, ErrorState, Notice, PageHeader, Pagination, TableSkeleton } from "../../components/ui";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { useDebounced } from "../../utils/hooks";
import { formatDate } from "../../utils/roles";

export default function PlatformCompaniesPage() {
  const qc = useQueryClient(); const toast = useToast();
  const [page, setPage] = useState(1); const [search, setSearch] = useState(""); const q = useDebounced(search); const [status, setStatus] = useState("");
  const [target, setTarget] = useState<{ kind: "suspend" | "activate"; c: PlatformCompany } | null>(null);
  const [reason, setReason] = useState("");
  const list = useQuery({ queryKey: ["platform-companies", page, q, status], queryFn: () => platformApi.companies({ page, search: q || undefined, status: status || undefined }), placeholderData: (p) => p });
  const done = (msg: string) => { qc.invalidateQueries({ queryKey: ["platform-companies"] }); qc.invalidateQueries({ queryKey: ["platform-overview"] }); toast.success(msg); setTarget(null); setReason(""); };
  const suspend = useMutation({ mutationFn: (v: { id: string; reason: string }) => platformApi.suspend(v.id, v.reason), onSuccess: (c) => done(`${c.name} was suspended. Its users are locked out now.`), onError: (e) => toast.error(errorMessage(e)) });
  const activate = useMutation({ mutationFn: (id: string) => platformApi.activate(id), onSuccess: (c) => done(`${c.name} was reactivated.`), onError: (e) => toast.error(errorMessage(e)) });
  const rows = list.data?.results ?? [];
  return (
    <>
      <PageHeader title="Companies" description="Every company on the platform. Suspending a company locks all of its users out immediately." />
      <Card>
        <div className="flex flex-wrap gap-3 border-b border-line p-4">
          <div className="relative min-w-52 flex-1"><Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" aria-hidden />
            <input aria-label="Search companies" placeholder="Search by name or email" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} className="w-full rounded border border-line bg-surface py-2 pl-9 pr-3 text-sm placeholder:text-muted/70" /></div>
          <select aria-label="Filter by status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="rounded border border-line bg-surface px-3 py-2 text-sm"><option value="">Any status</option><option value="active">Active</option><option value="suspended">Suspended</option></select>
        </div>
        {list.isLoading ? <TableSkeleton /> : list.isError ? <ErrorState message={errorMessage(list.error)} onRetry={() => list.refetch()} /> :
          rows.length === 0 ? <EmptyState title="No companies found" body="Nothing matches these filters." /> : (
            <div className="overflow-x-auto"><table className="w-full min-w-[40rem] text-left text-sm">
              <thead className="border-b border-line text-muted"><tr><th className="px-4 py-2.5 font-medium">Company</th><th className="px-4 py-2.5 font-medium">Users</th><th className="px-4 py-2.5 font-medium">Status</th><th className="px-4 py-2.5 font-medium">Registered</th><th className="px-4 py-2.5"><span className="sr-only">Actions</span></th></tr></thead>
              <tbody className="divide-y divide-line">{rows.map((c) => (
                <tr key={c.id}><td className="px-4 py-3"><p className="font-medium">{c.name}</p><p className="text-xs text-muted">{c.email}</p></td>
                  <td className="px-4 py-3 tabular-nums">{c.user_count}</td>
                  <td className="px-4 py-3"><Badge tone={c.status === "active" ? "ok" : "signal"}>{c.status === "active" ? "Active" : "Suspended"}</Badge>{c.suspension_reason && <p className="mt-1 text-xs text-muted">{c.suspension_reason}</p>}</td>
                  <td className="px-4 py-3 text-muted">{formatDate(c.created_at)}</td>
                  <td className="px-4 py-3 text-right">{c.status === "active" ? <Button variant="ghost" onClick={() => setTarget({ kind: "suspend", c })}>Suspend</Button> : <Button variant="ghost" onClick={() => setTarget({ kind: "activate", c })}>Reactivate</Button>}</td></tr>))}</tbody></table></div>)}
        {list.data && <Pagination page={page} count={list.data.count} pageSize={10} onPage={setPage} />}
      </Card>
      {target?.kind === "suspend" && (
        <Modal title={`Suspend ${target.c.name}?`} onClose={() => { setTarget(null); setReason(""); }}
          footer={<><Button variant="secondary" onClick={() => { setTarget(null); setReason(""); }}>Cancel</Button><Button variant="danger" loading={suspend.isPending} disabled={!reason.trim()} onClick={() => suspend.mutate({ id: target.c.id, reason: reason.trim() })}>Suspend company</Button></>}>
          <div className="space-y-4"><Notice tone="signal">All {target.c.user_count} users lose access right away, including anyone currently signed in.</Notice>
            <label className="block text-sm font-medium" htmlFor="reason">Reason (recorded in the audit log)</label>
            <input id="reason" value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} className="w-full rounded border border-line bg-surface px-3 py-2 text-sm" /></div>
        </Modal>)}
      {target?.kind === "activate" && <ConfirmDialog title={`Reactivate ${target.c.name}?`} body="Its users will be able to sign in again." confirmLabel="Reactivate company" loading={activate.isPending} onConfirm={() => activate.mutate(target.c.id)} onClose={() => setTarget(null)} />}
    </>
  );
}
