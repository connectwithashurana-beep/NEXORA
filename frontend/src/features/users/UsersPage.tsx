import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Mail, Search, UserPlus } from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { usersApi } from "../../api/endpoints";
import { applyFieldErrors, errorMessage } from "../../api/client";
import type { Role, UserRecord } from "../../api/types";
import { Badge, Button, Card, EmptyState, ErrorState, Notice, PageHeader, Pagination, SelectInput, TableSkeleton, TextInput } from "../../components/ui";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { useDebounced } from "../../utils/hooks";
import { ROLE_LABEL, TENANT_ROLES, formatDate } from "../../utils/roles";

const inviteSchema = z.object({
  email: z.string().min(1, "Enter an email address").email("Enter a valid email address"),
  first_name: z.string().trim().min(1, "Enter a first name"),
  last_name: z.string().trim().optional(),
  role: z.string().min(1, "Choose a role"),
});
type InviteValues = z.infer<typeof inviteSchema>;

function InviteModal({ roles, onClose }: { roles: { value: Role; label: string }[]; onClose: () => void }) {
  const qc = useQueryClient(); const toast = useToast();
  const [problem, setProblem] = useState<string | null>(null);
  const { register, handleSubmit, setError, formState: { errors } } = useForm<InviteValues>({ resolver: zodResolver(inviteSchema), defaultValues: { role: "employee" } });
  const m = useMutation({
    mutationFn: (v: InviteValues) => usersApi.invite({ ...v, last_name: v.last_name ?? "", role: v.role as Role }),
    onSuccess: (u) => { qc.invalidateQueries({ queryKey: ["users"] }); qc.invalidateQueries({ queryKey: ["user-summary"] }); toast.success(`Invitation sent to ${u.email}.`); onClose(); },
    onError: (e) => { if (!applyFieldErrors(e, setError, ["email", "first_name", "last_name", "role"])) setProblem(errorMessage(e)); },
  });
  return (
    <Modal title="Invite a team member" onClose={onClose}
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" form="invite-form" loading={m.isPending}>Send invitation</Button></>}>
      <form id="invite-form" noValidate onSubmit={handleSubmit((v) => { setProblem(null); m.mutate(v); })} className="space-y-4">
        {problem && <Notice tone="danger">{problem}</Notice>}
        <p className="text-sm text-muted">They’ll get an email to set their own password. You never see or share it.</p>
        <TextInput label="Email" type="email" error={errors.email?.message} {...register("email")} />
        <div className="grid grid-cols-2 gap-3">
          <TextInput label="First name" error={errors.first_name?.message} {...register("first_name")} />
          <TextInput label="Last name" error={errors.last_name?.message} {...register("last_name")} />
        </div>
        <SelectInput label="Role" error={errors.role?.message} hint="You can grant roles below your own." {...register("role")}>
          {roles.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
        </SelectInput>
      </form>
    </Modal>
  );
}

function RoleModal({ user, roles, onClose }: { user: UserRecord; roles: { value: Role; label: string }[]; onClose: () => void }) {
  const qc = useQueryClient(); const toast = useToast();
  const [role, setRole] = useState<Role>(user.role);
  const m = useMutation({
    mutationFn: () => usersApi.changeRole(user.id, role),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["users"] }); qc.invalidateQueries({ queryKey: ["user-summary"] }); toast.success(`${user.full_name} is now ${ROLE_LABEL[role]}.`); onClose(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Modal title={`Change role for ${user.full_name}`} onClose={onClose}
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button loading={m.isPending} disabled={role === user.role} onClick={() => m.mutate()}>Save role</Button></>}>
      <div className="space-y-4">
        <SelectInput label="Role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
          {roles.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
        </SelectInput>
        <Notice tone="signal">The change applies on their next request. Their access will match the new role immediately.</Notice>
      </div>
    </Modal>
  );
}

export default function UsersPage() {
  const { user: me, can } = useAuth();
  const qc = useQueryClient(); const toast = useToast();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(""); const q = useDebounced(search);
  const [role, setRole] = useState(""); const [status, setStatus] = useState("");
  const [modal, setModal] = useState<{ kind: "invite" } | { kind: "role"; u: UserRecord } | { kind: "toggle"; u: UserRecord } | null>(null);

  const list = useQuery({ queryKey: ["users", page, q, role, status], queryFn: () => usersApi.list({ page, search: q || undefined, role: role || undefined, is_active: status || undefined }), placeholderData: (prev) => prev });
  const roles = useQuery({ queryKey: ["assignable-roles"], queryFn: usersApi.assignableRoles });
  const assignable = new Set((roles.data ?? []).map((r) => r.value));
  // A user may be managed iff the SERVER lists their role as one the caller can grant (i.e. strictly lower rank) and it isn't the caller.
  const manageable = (u: UserRecord) => u.id !== me!.id && assignable.has(u.role);

  const refreshAll = () => { qc.invalidateQueries({ queryKey: ["users"] }); qc.invalidateQueries({ queryKey: ["user-summary"] }); };
  const toggle = useMutation({
    mutationFn: (u: UserRecord) => (u.is_active ? usersApi.deactivate(u.id) : usersApi.activate(u.id)),
    onSuccess: (u) => { refreshAll(); toast.success(u.is_active ? `${u.full_name} was reactivated.` : `${u.full_name} was deactivated and signed out.`); setModal(null); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const resend = useMutation({
    mutationFn: (u: UserRecord) => usersApi.resendInvitation(u.id),
    onSuccess: (u) => toast.success(`Invitation resent to ${u.email}.`),
    onError: (e) => toast.error(errorMessage(e)),
  });

  const rows = list.data?.results ?? [];
  const filtered = !!(q || role || status);
  return (
    <>
      <PageHeader title="Users" description="People in your company. Only your company’s users ever appear here."
        actions={can("users.create") && <Button onClick={() => setModal({ kind: "invite" })} disabled={!roles.data?.length}><UserPlus className="h-4 w-4" aria-hidden />Invite user</Button>} />
      <Card>
        <div className="flex flex-wrap gap-3 border-b border-line p-4">
          <div className="relative min-w-52 flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" aria-hidden />
            <input aria-label="Search users" placeholder="Search by name or email" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              className="w-full rounded border border-line bg-surface py-2 pl-9 pr-3 text-sm placeholder:text-muted/70" />
          </div>
          <select aria-label="Filter by role" value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }} className="rounded border border-line bg-surface px-3 py-2 text-sm">
            <option value="">All roles</option>{TENANT_ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
          </select>
          <select aria-label="Filter by status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="rounded border border-line bg-surface px-3 py-2 text-sm">
            <option value="">Any status</option><option value="true">Active</option><option value="false">Deactivated</option>
          </select>
        </div>
        {list.isLoading ? <TableSkeleton /> : list.isError ? <ErrorState message={errorMessage(list.error)} onRetry={() => list.refetch()} /> :
          rows.length === 0 ? (
            <EmptyState title={filtered ? "No users match these filters" : "No users yet"} body={filtered ? "Try a different search or clear the filters." : "Invite your first team member to get started."}
              action={filtered ? <Button variant="secondary" onClick={() => { setSearch(""); setRole(""); setStatus(""); }}>Clear filters</Button> : undefined} />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <thead className="border-b border-line text-muted"><tr><th className="px-4 py-2.5 font-medium">Name</th><th className="px-4 py-2.5 font-medium">Role</th><th className="px-4 py-2.5 font-medium">Status</th><th className="px-4 py-2.5 font-medium">Last sign-in</th><th className="px-4 py-2.5"><span className="sr-only">Actions</span></th></tr></thead>
                <tbody className="divide-y divide-line">
                  {rows.map((u) => (
                    <tr key={u.id}>
                      <td className="px-4 py-3"><p className="font-medium">{u.full_name}{u.id === me!.id && <span className="ml-2 text-xs text-muted">(you)</span>}</p><p className="text-xs text-muted">{u.email}</p></td>
                      <td className="px-4 py-3">{u.role_display}</td>
                      <td className="px-4 py-3">{!u.is_active ? <Badge tone="danger">Deactivated</Badge> : u.invitation_pending ? <Badge tone="signal">Invite pending</Badge> : <Badge tone="ok">Active</Badge>}</td>
                      <td className="px-4 py-3 text-muted">{formatDate(u.last_login)}</td>
                      <td className="px-4 py-3">
                        {manageable(u) && (
                          <div className="flex justify-end gap-1">
                            {can("users.create") && u.invitation_pending && u.is_active && <Button variant="ghost" loading={resend.isPending && resend.variables?.id === u.id} onClick={() => resend.mutate(u)} aria-label={`Resend invitation to ${u.email}`}><Mail className="h-4 w-4" />Resend</Button>}
                            {can("users.change_role") && <Button variant="ghost" onClick={() => setModal({ kind: "role", u })}>Change role</Button>}
                            {can("users.deactivate") && <Button variant="ghost" onClick={() => setModal({ kind: "toggle", u })}>{u.is_active ? "Deactivate" : "Reactivate"}</Button>}
                          </div>)}
                      </td>
                    </tr>))}
                </tbody>
              </table>
            </div>)}
        {list.data && <Pagination page={page} count={list.data.count} pageSize={10} onPage={setPage} />}
      </Card>

      {modal?.kind === "invite" && roles.data && <InviteModal roles={roles.data} onClose={() => setModal(null)} />}
      {modal?.kind === "role" && roles.data && <RoleModal user={modal.u} roles={roles.data} onClose={() => setModal(null)} />}
      {modal?.kind === "toggle" && (
        <ConfirmDialog title={modal.u.is_active ? `Deactivate ${modal.u.full_name}?` : `Reactivate ${modal.u.full_name}?`}
          body={modal.u.is_active ? "They’ll be signed out everywhere immediately and won’t be able to sign in until reactivated. Their records are kept." : "They’ll be able to sign in again with their existing password."}
          confirmLabel={modal.u.is_active ? "Deactivate user" : "Reactivate user"} destructive={modal.u.is_active} loading={toggle.isPending}
          onConfirm={() => toggle.mutate(modal.u)} onClose={() => setModal(null)} />
      )}
    </>
  );
}
