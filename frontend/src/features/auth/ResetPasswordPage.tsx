import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useSearchParams } from "react-router-dom";
import { AuthLayout } from "../../layouts/AuthLayout";
import { Button, Notice, TextInput } from "../../components/ui";
import { authApi } from "../../api/endpoints";
import { applyFieldErrors, errorMessage } from "../../api/client";

const schema = z.object({ new_password: z.string().min(10, "Use at least 10 characters"), confirm: z.string() })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: "Passwords don’t match" });
type Values = z.infer<typeof schema>;

export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const uid = params.get("uid"), token = params.get("token"), invite = params.get("invite") === "1";
  const [done, setDone] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: Values) => {
    if (!uid || !token) return;
    setProblem(null);
    try { await authApi.confirmReset({ uid, token, new_password: v.new_password }); setDone(true); }
    catch (e) {
      if (!applyFieldErrors(e, setError, ["new_password"])) setProblem(errorMessage(e));
    }
  };

  const title = invite ? "Set your password" : "Choose a new password";
  if (!uid || !token) {
    return <AuthLayout title={title}><Notice tone="danger">This link is incomplete. <Link className="font-medium underline" to="/forgot-password">Request a new one</Link>.</Notice></AuthLayout>;
  }
  return (
    <AuthLayout title={title} subtitle={invite ? "Your company invited you to NEXORA. Choose a password to activate your account." : "Signing in elsewhere will be ended once you save."}>
      {done ? (
        <div className="space-y-4"><Notice tone="ok">{invite ? "Your account is ready." : "Password updated."} You can sign in now.</Notice><Link to="/login"><Button>Go to sign in</Button></Link></div>
      ) : (
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          {problem && <Notice tone="danger">{problem} <Link className="font-medium underline" to="/forgot-password">Request a new link</Link></Notice>}
          <TextInput label="New password" type="password" autoComplete="new-password" autoFocus error={errors.new_password?.message} {...register("new_password")} />
          <TextInput label="Confirm new password" type="password" autoComplete="new-password" error={errors.confirm?.message} {...register("confirm")} />
          <Button type="submit" className="w-full" loading={isSubmitting}>{invite ? "Activate account" : "Save password"}</Button>
        </form>
      )}
    </AuthLayout>
  );
}
