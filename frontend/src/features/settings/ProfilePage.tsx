import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate } from "react-router-dom";
import { authApi } from "../../api/endpoints";
import { applyFieldErrors, errorMessage } from "../../api/client";
import { tokens } from "../../api/tokens";
import { useAuth } from "../../contexts/AuthContext";
import { Button, Card, Notice, PageHeader, TextInput } from "../../components/ui";
import { ConfirmDialog } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { formatDate } from "../../utils/roles";

const profileSchema = z.object({ first_name: z.string().trim().min(1, "Enter your first name"), last_name: z.string().trim(), phone: z.string().trim().regex(/^(\+?[0-9\s\-()]{7,20})?$/, "Enter a valid phone number") });
const pwSchema = z.object({ old_password: z.string().min(1, "Enter your current password"), new_password: z.string().min(10, "Use at least 10 characters"), confirm: z.string() })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: "Passwords don’t match" });

export default function ProfilePage() {
  const { user, refreshUser, logout } = useAuth(); const toast = useToast(); const navigate = useNavigate();
  const [confirmAll, setConfirmAll] = useState(false); const [busy, setBusy] = useState(false);

  const prof = useForm<z.infer<typeof profileSchema>>({ resolver: zodResolver(profileSchema), defaultValues: { first_name: user!.first_name, last_name: user!.last_name, phone: user!.phone } });
  const pw = useForm<z.infer<typeof pwSchema>>({ resolver: zodResolver(pwSchema) });

  const saveProfile = prof.handleSubmit(async (v) => {
    try { await authApi.updateMe(v); await refreshUser(); prof.reset(v); toast.success("Profile saved."); }
    catch (e) { if (!applyFieldErrors(e, prof.setError, ["first_name", "last_name", "phone"])) toast.error(errorMessage(e)); }
  });
  const savePassword = pw.handleSubmit(async ({ old_password, new_password }) => {
    try {
      tokens.set(await authApi.changePassword({ old_password, new_password })); // this device stays signed in; others are signed out
      pw.reset(); toast.success("Password changed. Your other devices were signed out.");
    } catch (e) { if (!applyFieldErrors(e, pw.setError, ["old_password", "new_password"])) toast.error(errorMessage(e)); }
  });
  const signOutEverywhere = async () => {
    setBusy(true);
    try { await authApi.logoutAll(); await logout(); navigate("/login"); } catch (e) { toast.error(errorMessage(e)); setBusy(false); }
  };

  return (
    <>
      <PageHeader title="My account" description={`${user!.email} · ${user!.role_display} · last sign-in ${formatDate(user!.last_login)}`} />
      <div className="grid max-w-4xl gap-6 lg:grid-cols-2">
        <Card><h2 className="border-b border-line px-5 py-3 font-semibold">Profile</h2>
          <form noValidate onSubmit={saveProfile} className="space-y-4 p-5">
            <div className="grid grid-cols-2 gap-3"><TextInput label="First name" error={prof.formState.errors.first_name?.message} {...prof.register("first_name")} /><TextInput label="Last name" error={prof.formState.errors.last_name?.message} {...prof.register("last_name")} /></div>
            <TextInput label="Phone" type="tel" error={prof.formState.errors.phone?.message} {...prof.register("phone")} />
            <p className="text-xs text-muted">Your email and role are managed by your company admin.</p>
            <div className="flex justify-end"><Button type="submit" loading={prof.formState.isSubmitting} disabled={!prof.formState.isDirty}>Save profile</Button></div>
          </form></Card>
        <Card><h2 className="border-b border-line px-5 py-3 font-semibold">Password and sessions</h2>
          <form noValidate onSubmit={savePassword} className="space-y-4 p-5">
            <TextInput label="Current password" type="password" autoComplete="current-password" error={pw.formState.errors.old_password?.message} {...pw.register("old_password")} />
            <TextInput label="New password" type="password" autoComplete="new-password" error={pw.formState.errors.new_password?.message} {...pw.register("new_password")} />
            <TextInput label="Confirm new password" type="password" autoComplete="new-password" error={pw.formState.errors.confirm?.message} {...pw.register("confirm")} />
            <div className="flex justify-end"><Button type="submit" loading={pw.formState.isSubmitting}>Change password</Button></div>
          </form>
          <div className="space-y-3 border-t border-line p-5">
            <Notice tone="signal">Lost a device or left yourself signed in somewhere? Sign out everywhere, including this browser.</Notice>
            <Button variant="secondary" onClick={() => setConfirmAll(true)}>Sign out of all devices</Button>
          </div></Card>
      </div>
      {confirmAll && <ConfirmDialog title="Sign out of all devices?" body="Every session, including this one, will end. You’ll need to sign in again." confirmLabel="Sign out everywhere" destructive loading={busy} onConfirm={signOutEverywhere} onClose={() => setConfirmAll(false)} />}
    </>
  );
}
